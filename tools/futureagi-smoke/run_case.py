"""Internal, network-blocked worker. Only the repository's one frozen case is accepted."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORACLE_PIN = "0fb2982c933447adafe8b91b664c43ff7c167c3e256c86cb37ade41f40e105e9"
CASE = "V2-13"
STEPS = frozenset({"route_question", "resolve_programs", "plan", "retrieve_official", "check_context",
                   "verify_scope", "prepare_clarification", "ground_facts", "answer", "future_agi_local_guard"})


class NetworkBlock:
    def __init__(self):
        self.attempts = 0

    def __call__(self, event, args):
        # Allocating a socket, a local IPv6-capability bind and ASGI socketpairs
        # do not send traffic. Deny Python DNS, connect and datagram egress.
        if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyaddr",
                     "socket.gethostbyname", "socket.sendto", "socket.sendmsg"}:
            self.attempts += 1
            raise RuntimeError("Offline synthetic case cannot access a network.")


def project_span(span, sha, local_checks):
    """Construct a *projection* of the real FITracer span, never copy arbitrary SDK fields."""
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
    if (span.name != "AdmitProof.ask" or span.parent is not None or not span.context.is_valid or
            not 0 < span.start_time <= span.end_time or not 1 <= len(span.events) <= 64 or
            not re.fullmatch(r"[a-f0-9]{40}", sha)):
        raise ValueError("Unexpected source span")
    req = ExportTraceServiceRequest()
    rs = req.resource_spans.add()
    for k, v in {"project_name": "admitproof-synthetic-smoke", "project_type": "observe",
                 "service.name": "AdmitProof.synthetic"}.items():
        rs.resource.attributes.add(key=k).value.string_value = v
    scope = rs.scope_spans.add()
    scope.scope.name = "admitproof.redacted_source_span"
    s = scope.spans.add(name="AdmitProof.ask", kind=1, start_time_unix_nano=span.start_time,
                        end_time_unix_nano=span.end_time, trace_id=span.context.trace_id.to_bytes(16, "big"),
                        span_id=span.context.span_id.to_bytes(8, "big"))
    for k, v in {"admitproof.case_id": CASE, "admitproof.git_sha": sha,
                 "admitproof.eval_mode": "local_alk_equals"}.items():
        s.attributes.add(key=k).value.string_value = v
    s.attributes.add(key="admitproof.synthetic").value.bool_value = True
    s.attributes.add(key="admitproof.local_checks_passed").value.int_value = sum(local_checks.values())
    s.attributes.add(key="admitproof.local_checks_total").value.int_value = len(local_checks)
    for e in span.events:
        if e.name not in STEPS or not span.start_time <= e.timestamp <= span.end_time:
            raise ValueError("Unexpected event; do not export")
        s.events.add(name=e.name, time_unix_nano=e.timestamp)  # no event attributes, text, profiles or IDs
    payload = req.SerializeToString(deterministic=True)
    if len(payload) > 8192:
        raise ValueError("Packet exceeds 8 KiB bound")
    return payload


def run(sha, prepare, guard):
    # Lock immutable published inputs before importing local application code.
    data = ROOT / "backend" / "data"
    qa = ROOT / "qa" / "eval-v2"
    oracle_bytes = (qa / "oracle-v2.json").read_bytes()
    if hashlib.sha256(oracle_bytes).hexdigest() != ORACLE_PIN:
        return 3
    oracle = json.loads(oracle_bytes)
    seed_bytes = (data / "catalog.json").read_bytes()
    if hashlib.sha256(seed_bytes).hexdigest() != oracle["catalog_sha256"]:
        return 3
    case, = [r for r in oracle["cases"] if r["id"] == CASE]
    request = case["request"]
    if request["method"] != "POST" or request["path"] != "/v1/ask" or request["body"]["profile"] != {}:
        return 3
    versions = {k: version(k) for k in ("fi-instrumentation-otel", "agent-learning-kit")}
    if versions != {"fi-instrumentation-otel": "1.5.2", "agent-learning-kit": "0.3.8"}:
        return 3
    sys.path.insert(0, str(ROOT / "backend"))
    from fastapi.testclient import TestClient
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from fi.alk.evals import evaluate
    from admitproof_backend import tracing
    from admitproof_backend.catalog import compile_catalog
    from admitproof_backend.main import app

    spec = importlib.util.spec_from_file_location("fixed_oracle_helpers", qa / "run_eval.py")
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    os.environ["ADMITPROOF_CATALOG"] = str(Path.cwd() / "approved.sqlite3")
    os.environ["ADMITPROOF_SOURCE_OBSERVATIONS"] = str(Path.cwd() / "absent-observations.json")
    compile_catalog(data / "catalog.json", os.environ["ADMITPROOF_CATALOG"])
    exporter = InMemorySpanExporter()
    original = tracing.InMemorySpanExporter
    start = datetime.now(timezone.utc).isoformat()
    try:
        # Single request, isolated process: retain a reference to the SAME real exporter
        # used by the application. No mocked response, span, evaluator or guard.
        tracing.InMemorySpanExporter = lambda: exporter
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post("/v1/ask", json=request["body"])
    finally:
        tracing.InMemorySpanExporter = original
    answer = response.json()
    p = helpers.output_projection(answer)
    expected = case["expected"]
    checks = {}

    def check(key, actual, wanted):
        ev = evaluate("equals", output=helpers.canon(actual), expected_output=helpers.canon(wanted), engine="local")
        if ev.status != "completed" or type(ev.passed) is not bool:
            raise RuntimeError("Local evaluator unavailable")
        checks[key] = ev.passed

    check("http_status", response.status_code, expected["http_status"])
    check("program_ids", p["programs"], sorted(expected["program_ids"]))
    for a in expected["assertions"]:
        if a["operator"] != "eq":
            return 3
        check(a["path"], helpers.resolve(p, a["path"]), a["value"])
    for eid in expected["required_evidence"]:
        check("citation:" + eid, eid in p["linked_refs"] and eid in p["evidence"], True)
    seed = {r["id"]: r for r in json.loads(seed_bytes)["evidence"]}
    check("catalog_integrity_and_non_guarantees", helpers.provenance("POST", answer, seed), [])
    check("no_store", response.headers.get("cache-control"), "no-store")
    spans = exporter.get_finished_spans()
    inst = answer.get("trace", {}).get("instrumentation", {})
    records = inst.get("span_records", [])
    actual = (len(spans) == len(records) == inst.get("spans") == 1 and
              inst.get("hosted") is False and inst.get("wrapper") == "FITracer" and
              answer["trace"]["id"] == records[0]["trace_id"] == format(spans[0].context.trace_id, "032x") and
              records[0]["span_id"] == format(spans[0].context.span_id, "016x") and
              0 < len(spans[0].events) == inst.get("events"))
    check("real_local_fi_span", actual, True)
    if guard.attempts:
        return 5
    passed = len(checks) == 14 and all(checks.values())
    record = {"git_sha": sha, "case_id": CASE, "oracle_sha256": ORACLE_PIN, "catalog_sha256": oracle["catalog_sha256"],
              "started_at_utc": start, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
              "versions": versions, "local_checks": checks, "passed": passed, "network_attempts": guard.attempts,
              "trace": None, "selected_facts": None, "hosted_readback": "not_verified", "hosted_eval": "not_run"}
    if passed:
        span = spans[0]
        packet = project_span(span, sha, checks)
        record["trace"] = {"trace_id": format(span.context.trace_id, "032x"), "span_id": format(span.context.span_id, "016x"),
                           "spans": 1, "events": len(span.events), "mode": "local_fi_in_memory"}
        f = p["programs_by_id"]["sjtu-gc-cst"]["facets"]
        record["selected_facts"] = {"housing_subsidy_candidates": f["scholarship_amount"]["candidates_sorted"],
                                    "resolved": f["scholarship_amount"]["resolved"], "status": f["scholarship_amount"]["status"],
                                    "proof_of_funds": {k: f["bank_evidence"][k] for k in ("amount", "currency")}}
        if prepare:
            Path("one-trace.pb").write_bytes(packet)
    Path("result.json").write_text(json.dumps(record))
    return 0


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or not re.fullmatch(r"[a-f0-9]{40}", sys.argv[1]) or sys.argv[2:] not in ([], ["prepare-transfer"]):
        raise SystemExit(2)
    wd = Path.cwd()
    if not (sys.flags.isolated and wd.name.startswith("admitproof-one-case-") and
            str(wd) == os.environ.get("HOME") == os.environ.get("TMPDIR") and not any(wd.iterdir())):
        raise SystemExit(2)  # never overwrite a caller's database or result file
    guard = NetworkBlock()
    sys.addaudithook(guard)
    try:
        rc = run(sys.argv[1], bool(sys.argv[2:]), guard)
    except Exception:
        rc = 5 if guard.attempts else 4
    raise SystemExit(rc)
