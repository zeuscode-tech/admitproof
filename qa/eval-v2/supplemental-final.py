"""Supplementary acceptance smoke: synthetic-vs-actual labels, PII rejection, actual raw trace arrays.
Not part of the frozen 48-case metric and never included in its denominator.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse, gzip, hashlib, json, os, sys
from collections import Counter

HERE=Path(__file__).resolve().parent
a=argparse.ArgumentParser();a.add_argument("--backend",required=True,type=Path);a.add_argument("--db",required=True,type=Path);a.add_argument("--raw",default="candidate-retake-raw.json.gz");o=a.parse_args()
os.environ["FI_AUTO_INSTRUMENT"]="0"
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"]="True"
os.environ["ADMITPROOF_CATALOG"]=str(o.db.resolve())
sys.path.insert(0,str(o.backend.resolve()))
network=[]
def deny(event,args):
    if event in ("socket.connect","socket.getaddrinfo","socket.sendto"):
        network.append(event);raise RuntimeError("QA denies network")
sys.addaudithook(deny)
from fastapi.testclient import TestClient
from fi.alk.evals import evaluate
from admitproof_backend.main import app
from importlib.metadata import version

results=[]
def check(name,value,expect):
    e=evaluate("equals",output=json.dumps(value,sort_keys=True),expected_output=json.dumps(expect,sort_keys=True),engine="local")
    if e.status!="completed" or e.passed is None:raise RuntimeError("local SDK unavailable")
    results.append({"id":name,"actual":value,"expected":expect,"passed":bool(e.passed)})
with TestClient(app,raise_server_exceptions=False) as c:
    os.environ["ADMITPROOF_SOURCE_OBSERVATIONS"]=str(HERE/"actual-source-observations-2026-12-24.json")
    r=c.get("/v1/programs");sources=[s.get("source_observation",{}) for s in r.json().get("sources",[])]
    actual=[(s.get("access_status"),s.get("reason"),s.get("is_fixture"),s.get("factual_freshness")) for s in sources]
    check("ACTUAL_DNS_UNAVAILABLE_PROJECTION",{"http":r.status_code,"source_rows":len(sources),"all_unverified_real_observation":all(a==("not_verified","dns_unavailable",False,"not_assessed") for a in actual)},{"http":200,"source_rows":10,"all_unverified_real_observation":True})
    os.environ["ADMITPROOF_SOURCE_OBSERVATIONS"]=str(HERE/"observations-valid.json")
    r=c.get("/v1/programs");sources=[s.get("source_observation",{}) for s in r.json().get("sources",[])]
    expected_ids={"js_prog","sj_gcfees","bh_subjects","jn_guide"}
    projected={s["source_id"] for s in sources if s.get("is_fixture") is True}
    check("SYNTHETIC_OVERLAY_LABEL",{"http":r.status_code,"fixture_source_ids":sorted(projected)},{"http":200,"fixture_source_ids":sorted(expected_ids)})
    os.environ.pop("ADMITPROOF_SOURCE_OBSERVATIONS",None)
    marker="qa-probe-never-echo@example.invalid"
    r=c.post("/v1/compare",json={"program_ids":["ujs-cst"],"profile":{"email":marker}})
    check("INVALID_PII_NOT_ECHOED",{"http":r.status_code,"marker_repeated":marker in r.text},{"http":422,"marker_repeated":False})
    r=c.post("/v1/ask",json={"question":"What IELTS score do I need at Stanford University?","profile":{}})
    j=r.json()
    check("OUT_OF_CATALOG_ENTITY_CLARIFICATION",{"http":r.status_code,"no_results":j.get("results")==[],"structured_clarification":bool(j.get("clarification",{}).get("code"))},{"http":200,"no_results":True,"structured_clarification":True})
with gzip.open(HERE/o.raw,"rt",encoding="utf8") as f:rows=json.load(f)
count=0;events=0;mismatch=[];wrong_scope=[]
for r in rows:
    if r["http_status"]!=200 or r["request"]["method"]!="POST":continue
    x=r["response"];inst=x["trace"]["instrumentation"];spans=inst.get("span_records",[])
    count+=1;events+=sum(len(s.get("events",[])) for s in spans)
    if len(spans)!=inst.get("spans") or sum(len(s.get("events",[])) for s in spans)!=inst.get("events") or inst.get("hosted") is not False:mismatch.append(r["id"])
    selected={p["program"]["id"] for p in x.get("results",[])}
    if any(v["program_id"] not in selected for v in x.get("evidence",{}).values()):wrong_scope.append(r["id"])
check("RAW_FI_SPAN_RECORD_COUNTS",{"successful_post_cases":count,"mismatch":mismatch,"positive_events":events>0},{"successful_post_cases":37,"mismatch":[],"positive_events":True})
check("NO_EXTRA_EVIDENCE_FROM_UNSELECTED_PROGRAMS",wrong_scope,[])
report={"label":"supplementary_only_not_part_of_48","observed_at_utc":datetime.now(timezone.utc).isoformat(),"sdk_version":version("agent-learning-kit"),"raw_candidate_sha256":hashlib.sha256((HERE/o.raw).read_bytes()).hexdigest(),"network_attempts":len(network),"actual_raw_span_event_count":events,"results":results,"passed":sum(r["passed"] for r in results),"total":len(results)}
(HERE/"supplemental-final.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(0 if report["passed"]==report["total"] and not network else 1)

