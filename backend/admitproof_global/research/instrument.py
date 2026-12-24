"""Local-only Future AGI SDK instrumentation and bounded deterministic evaluations."""
from __future__ import annotations
from contextlib import contextmanager
from opentelemetry import context,trace as otel_trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON

class LocalTrace:
    def __init__(self):
        from fi_instrumentation import FITracer,TraceConfig
        self.exp=InMemorySpanExporter();self.provider=TracerProvider(sampler=ALWAYS_ON,resource=Resource({'service.name':'AdmitProof.global','admitproof.export':'local_only'}),shutdown_on_exit=False)
        self.provider.add_span_processor(SimpleSpanProcessor(self.exp));self.tracer=FITracer(self.provider.get_tracer('admitproof.global.research'),config=TraceConfig())
    @staticmethod
    def observation(status,**counts):
        span=otel_trace.get_current_span();span.set_attribute('research.status',status)
        for key in ('evidence_count','source_count','attempts','cache_hit','http_status'):
            if type(counts.get(key)) in (int,bool):span.set_attribute('research.'+key,counts[key])
        return format(span.get_span_context().span_id,'016x')
    def root(self):return self.tracer.start_as_current_span('global.research',context=context.Context(),record_exception=False,set_status_on_exception=False)
    @contextmanager
    def step(self,name):
        with self.tracer.start_as_current_span('research.'+name,record_exception=False,set_status_on_exception=False) as s:
            try:yield s
            except BaseException:s.set_attribute('outcome','failed');raise
            else:s.set_attribute('outcome','completed')
    def finish(self):
        try:
            spans=self.exp.get_finished_spans()
            return {'id':format(spans[-1].context.trace_id,'032x') if spans else None,'mode':'future_agi_local_memory','hosted':False,'sdk':'fi-instrumentation-otel','spans':[{'name':s.name,'status':dict(s.attributes or {}).get('research.status',dict(s.attributes or {}).get('outcome','completed')),'attributes':{k:v for k,v in (s.attributes or {}).items() if k.startswith('research.')},'span_id':format(s.context.span_id,'016x'),'parent_id':format(s.parent.span_id,'016x') if s.parent else None} for s in spans]}
        finally:self.provider.shutdown()


def evaluate_output(out,approved_urls):
    from fi.alk.evals import evaluate
    from admitproof_backend.quality import sponsor_scanner
    ev={e['id']:e for e in out['evidence']};findings=out['findings']
    policy={
        'citation_ids_exist':all(all(i in ev for i in f['evidence_ids']) for f in findings),
        'sources_are_approved':all(e['source_url'] in approved_urls for e in ev.values()),
        'decisions_require_reviewed_program_rules':all(f['status'] not in {'met','not_met','documented'} or bool(f['evidence_ids']) and all(ev.get(i,{}).get('status')=='reviewed_v2_program' for i in f['evidence_ids']) for f in findings),
        'no_admission_or_funding_guarantee':bool(sponsor_scanner().scan(' '.join(f['detail'] for f in findings)+' '+' '.join(out['next_steps'])).passed),
        'freshness_not_implicitly_verified':all(s.get('fact_freshness')=='not_assessed' for s in out['source_checks']),
    }
    checks=[]
    for name,passed in policy.items():
        result=evaluate('equals',output='true' if passed else 'false',expected_output='true',engine='local')
        checks.append({'name':name,'passed':result.status=='completed' and result.passed is True})
    return {'mode':'future_agi_alk_local_equals','hosted':False,'engine':'local','checks':checks,'passed':sum(r['passed'] for r in checks),'total':len(checks),'scope':'Output invariants for this job, not an independent benchmark or a freshness score.'}
