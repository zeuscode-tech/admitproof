"""Genuine Future AGI FITracer on a private, per-request OpenTelemetry memory exporter.
Only enums and counts enter the span. No raw question, scores, name or applicant ID.
Neither credentials nor a hosted collector are configured. Exporter and provider are discarded.
"""
from contextvars import ContextVar
from opentelemetry import context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider,SpanLimits
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

_ACTIVE=ContextVar("admitproof_local_span",default=None)
def observe(action,outcome,**attrs):
    span=_ACTIVE.get()
    if span is not None:
        public={"outcome":str(outcome)}
        for k in ("program_id","kind","evidence_count","program_count","used_sources"):
            if isinstance(attrs.get(k),(str,int)):public[k]=attrs[k]
        span.add_event(action,attributes=public)

def execute(cat,req,question=None):
    from fi_instrumentation import FITracer,TraceConfig
    from .agent import run
    from .quality import guard
    exp=InMemorySpanExporter()
    provider=TracerProvider(sampler=ALWAYS_ON,resource=Resource({"service.name":"AdmitProof","admitproof.export":"in_memory_only"}),shutdown_on_exit=False,span_limits=SpanLimits(max_events=512))
    provider.add_span_processor(SimpleSpanProcessor(exp))
    tracer=FITracer(provider.get_tracer("AdmitProof.agent"),config=TraceConfig())
    try:
        with tracer.start_as_current_span("AdmitProof.compare" if question is None else "AdmitProof.ask",context=context.Context(),record_exception=False,set_status_on_exception=False) as span:
            token=_ACTIVE.set(span)
            try:
                result=guard(run(cat,req,question),cat)
                observe("future_agi_local_guard","passed")
            finally:_ACTIVE.reset(token)
        captured=exp.get_finished_spans()
        if captured:
            s=captured[-1]
            result["trace"]["id"]=format(s.context.trace_id,"032x")
            records=[{"name":sp.name,"trace_id":format(sp.context.trace_id,"032x"),"span_id":format(sp.context.span_id,"016x"),"event_count":len(sp.events),"events":[{"name":e.name,"time_unix_ns":str(e.timestamp),"attributes":dict(e.attributes or {})} for e in sp.events]} for sp in captured]
            result["trace"]["instrumentation"]={"sdk":"fi-instrumentation-otel","wrapper":"FITracer","exporter":"per-request OpenTelemetry in-memory","hosted":False,"spans":len(captured),"events":sum(len(x.events) for x in captured),"attributes":["outcome","program_id","kind","evidence_count","program_count","used_sources"],"span_records":records}
        else:
            result["trace"]["instrumentation"]={"sdk":"fi-instrumentation-otel","hosted":False,"spans":0,"events":0,"status":"disabled_by_runtime","span_records":[]}
        return result
    finally:provider.shutdown()

