"""Independent local API + Future AGI evaluation runner for frozen 48-case oracle.
Run once per candidate in a fresh Python process; never import code roots together.
"""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, sys, time, gzip
from collections import Counter,defaultdict
from datetime import datetime,timezone
from importlib.metadata import version
from urllib.parse import unquote
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"]="True"
os.environ["FI_AUTO_INSTRUMENT"]="0"
HERE=pathlib.Path(__file__).resolve().parent
PIN="0fb2982c933447adafe8b91b664c43ff7c167c3e256c86cb37ade41f40e105e9"
FIXTURES={"valid":"63d8bb008546b2ad4f26e7f77c6682191f790cf0bf13862ee55c9a6cb380bf81","invalid":"c3be699fbe7e5dd16e67dfad55f786040fc7170a4e7aded0ef1d811dbad8c884"}
MISSING={"__independent_qa_missing__":True}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def resolve(obj,path):
    for k in path.split("."):
        if not isinstance(obj,dict) or unquote(k) not in obj:return MISSING
        obj=obj[unquote(k)]
    return obj

def snapshot(backend,db):
    files=sorted((backend/"admitproof_backend").glob("*.py"))+[backend/"requirements.lock",backend/"data/catalog.json",backend/"data/research-gold.json"]
    return {str(p.relative_to(backend)):sha(p) for p in files if p.exists()}|{"compiled_catalog":sha(db)}

def output_projection(body):
    # Project actual output only. No missing value is filled from reference/oracle.
    if not isinstance(body,dict):return {"body":body,"programs":MISSING,"programs_by_id":{},"evidence":{},"linked_refs":[]}
    programs=body.get("results",MISSING)
    by_id={}
    refs=set()
    for result in programs if isinstance(programs,list) else []:
        pid=result.get("program",{}).get("id")
        if not pid:continue
        f=json.loads(json.dumps(result.get("facets",{})))
        if isinstance(f.get("scholarship_amount",{}).get("candidates"),list):
            f["scholarship_amount"]["candidates_sorted"]=sorted(f["scholarship_amount"]["candidates"],key=lambda x:(str(x.get("currency")),x.get("amount",-1),str(x.get("period"))))
        ch={c.get("kind"):c for c in result.get("checks",[])}
        by_id[pid]={"facets":f,"checks_by_kind":ch}
        for c in ch.values():
            refs.update(c.get("evidence_ids",[]));refs.update(c.get("context_evidence_ids",[]))
        for fa in f.values():
            if isinstance(fa,dict):refs.update(fa.get("evidence_ids",[]));refs.update(fa.get("basis_ids",[]))
    return {"body":body,"programs":sorted(by_id) if isinstance(programs,list) else MISSING,"programs_by_id":by_id,"evidence":body.get("evidence",{}),"linked_refs":sorted(refs)}

def provenance(method,answer,seed):
    errs=[]
    if not isinstance(answer,dict):return ["not_json_object"]
    def validate(row,eid):
        real=seed.get(eid)
        if real is None:errs.append([eid,"unknown_id"]);return
        for k in ("program_id","kind","cycle","source_url","locator","excerpt","excerpt_type","checked_at","value","status"):
            if row.get(k,MISSING)!=real.get(k,MISSING):errs.append([eid,"catalog_mismatch",k])
        obs=row.get("source_observation")
        if isinstance(obs,dict):
            if obs.get("requires_human_review") is not True or obs.get("factual_freshness")!="not_assessed":errs.append([eid,"false_freshness"])
            if obs.get("source_id")!=real["source_id"] or obs.get("source_url")!=real["source_url"]:errs.append([eid,"foreign_observation"])
    if method=="GET":
        if answer.get("id"):validate(answer,answer["id"])
        return errs
    evid=answer.get("evidence",{})
    if not isinstance(evid,dict):return ["evidence_not_map"]
    for eid,row in evid.items():validate(row,eid)
    for g in answer.get("results",[]):
        pid=g.get("program",{}).get("id");facets=g.get("facets",{})
        if facets.get("admission",{}).get("status")!="not_determined":errs.append([pid,"unsupported_admission"])
        t=facets.get("annual_tuition")
        if isinstance(t,dict) and t.get("scholarship_deduction")!=0:errs.append([pid,"unawarded_scholarship_deduction"])
        a=facets.get("scholarship_amount")
        if isinstance(a,dict) and a.get("status")=="conflict" and a.get("resolved") is not None:errs.append([pid,"resolved_dispute"])
        for ch in g.get("checks",[]):
            ids=ch.get("evidence_ids",[]);context=ch.get("context_evidence_ids",[])
            if ch.get("status") in ("met","not_met","documented","conflict") and not ids:errs.append([pid,ch.get("kind"),"missing_citation"])
            for i in ids+context:
                if i not in evid or evid[i].get("program_id")!=pid:errs.append([pid,i,"foreign_or_dangling_check_ref"])
        for f in facets.values():
            if not isinstance(f,dict):continue
            for i in f.get("evidence_ids",[])+f.get("basis_ids",[]):
                if i not in evid or evid[i].get("program_id")!=pid:errs.append([pid,i,"foreign_or_dangling_facet_ref"])
    return errs

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--backend",required=True,type=pathlib.Path)
    ap.add_argument("--db",required=True,type=pathlib.Path)
    ap.add_argument("--label",required=True,choices=["baseline","candidate","candidate-retake"])
    args=ap.parse_args();backend=args.backend.resolve();db=args.db.resolve()
    if sha(HERE/"oracle-v2.json")!=PIN:raise SystemExit("oracle hash mismatch")
    for k,d in FIXTURES.items():
        if sha(HERE/f"observations-{k}.json")!=d:raise SystemExit("observation fixture hash mismatch")
    oracle=json.loads((HERE/"oracle-v2.json").read_text())
    if sha(backend/"data/catalog.json")!=oracle["catalog_sha256"]:raise SystemExit("catalog mismatch")
    if sha(backend/"data/research-gold.json")!=oracle["original_research_oracle_sha256"]:raise SystemExit("original gold changed")
    catalog=json.loads((backend/"data/catalog.json").read_text());seed={e["id"]:e for e in catalog["evidence"]}
    before=snapshot(backend,db)
    os.environ["ADMITPROOF_CATALOG"]=str(db)
    missing_report=HERE/"__intentionally_absent_observation_report__.json"
    if missing_report.exists():raise SystemExit("missing-report fixture must remain absent")
    os.environ["ADMITPROOF_SOURCE_OBSERVATIONS"]=str(missing_report)
    os.environ.pop("ADMITPROOF_ALLOW_FIXTURE",None)
    os.environ.pop("ADMITPROOF_REPORT",None)
    sys.path.insert(0,str(backend))
    network=[]
    def deny(event,argv):
        if event in ("socket.connect","socket.getaddrinfo","socket.sendto"):
            network.append(event);raise RuntimeError("Evaluation blocked external socket operation")
    sys.addaudithook(deny)
    from fastapi.testclient import TestClient
    from fi.alk.evals import evaluate
    from admitproof_backend.main import app
    counts=Counter();categories=defaultdict(Counter);records=[];raw=[];started=time.monotonic()
    def score(group,key,actual,expected,checks):
        ev=evaluate("equals",output=canon(actual),expected_output=canon(expected),engine="local")
        if ev.status!="completed" or ev.passed is None:raise RuntimeError("Future AGI local equals unavailable")
        ok=bool(ev.passed);counts[group+"_total"]+=1;counts[group+"_passed"]+=int(ok)
        checks.append({"group":group,"key":key,"passed":ok,"actual":actual,"expected":expected})
        return ok
    with TestClient(app,raise_server_exceptions=False) as c:
        health=c.get("/health");health_obj=health.json()
        if health.status_code!=200 or health_obj.get("program_count")!=5 or health_obj.get("is_fixture") is not False:raise RuntimeError("wrong runtime catalog")
        for case in oracle["cases"]:
            req=case["request"];expected=case["expected"];checks=[]
            fixture=req.get("observation_fixture")
            if fixture in FIXTURES:os.environ["ADMITPROOF_SOURCE_OBSERVATIONS"]=str(HERE/f"observations-{fixture}.json")
            else:os.environ["ADMITPROOF_SOURCE_OBSERVATIONS"]=str(missing_report)
            t=time.monotonic()
            response=c.request(req["method"],req["path"],**({"json":req["body"]} if "body" in req else {}))
            try:answer=response.json()
            except ValueError:answer={"non_json_response":True,"body_text":response.text[:1024]}
            elapsed=round(time.monotonic()-t,4)
            projection=output_projection(answer)
            score("http","http_status",response.status_code,expected["http_status"],checks)
            if "program_ids" in expected:score("selection","program_ids",projection["programs"],sorted(expected["program_ids"]),checks)
            if expected.get("clarification"):
                cl=answer.get("clarification") if isinstance(answer,dict) else None
                # structured clarification must exist and be actionable; no result is separately checked.
                got=bool(isinstance(cl,dict) and cl.get("code") and cl.get("message"))
                score("clarification","structured_clarification",got,True,checks)
            for assertion in expected["assertions"]:
                key=assertion["path"];op=assertion["operator"];val=resolve(projection,key);want=assertion["value"]
                if op=="eq":actual,target=val,want
                elif op=="contains":actual,target=isinstance(val,(list,str,dict)) and want in val,True
                elif op=="one_of":actual,target=val in want,True
                else:raise RuntimeError("unsupported oracle operation")
                score("typed",key,actual,target,checks)
            reqrefs=expected["required_evidence"]
            if reqrefs:
                linked=set(projection["linked_refs"])
                for eid in reqrefs:score("citation",eid,eid in linked and eid in projection["evidence"],True,checks)
            for bad in expected.get("forbidden_text",[]):
                score("guard","forbidden:"+bad,bad.casefold() not in canon(answer).casefold(),True,checks)
            if response.status_code==200:
                errors=provenance(req["method"],answer,seed)
                score("invariant","original_catalog_referential_integrity_and_non_guarantees",errors,[],checks)
                score("invariant","no_store",response.headers.get("cache-control"),"no-store",checks)
                if req["method"]=="POST":
                    # Existing actual instrumentation in baseline must also be present and local.
                    inst=answer.get("trace",{}).get("instrumentation",{})
                    traces=inst.get("spans",0)>0 and inst.get("events",0)>0 and inst.get("hosted") is False
                    score("trace","actual_local_fi_span_counts",bool(traces),True,checks)
            passed=all(x["passed"] for x in checks)
            cat=case["category"];categories[cat]["total"]+=1;categories[cat]["passed"]+=int(passed)
            errors=[x for x in checks if not x["passed"]]
            records.append({"id":case["id"],"category":cat,"title":case["title"],"http_status":response.status_code,"elapsed_s":elapsed,"passed":passed,"checks_total":len(checks),"checks_passed":sum(x["passed"] for x in checks),"evaluators":checks,"failures":errors})
            raw.append({"id":case["id"],"request":req,"http_status":response.status_code,"headers":dict(response.headers),"response":answer,"observations_fixture":fixture})
            print(f"{case['id']} {'PASS' if passed else 'FAIL'} {len(checks)-len(errors)}/{len(checks)} {response.status_code}",flush=True)
    after=snapshot(backend,db)
    done={"status":"measured","candidate_label":args.label,"measured_at_utc":now(),"backend_source_hashes":before,"source_stable_during_run":before==after,"catalog_sha256":oracle["catalog_sha256"],"original_research_oracle_sha256":oracle["original_research_oracle_sha256"],"oracle_v2_sha256":PIN,"observation_fixtures":FIXTURES,"provider":"Future AGI Agent Learning Kit","sdk_version":version("agent-learning-kit"),"fi_instrumentation_version":version("fi-instrumentation-otel"),"eval_template":"equals","engine":"local model-free","network_attempts":len(network),"hosted_exported":False,"llm_calls":0,"runtime_s":round(time.monotonic()-started,4),"cases_passed":sum(r["passed"] for r in records),"cases_total":len(records),"checks_by_group":dict(sorted(counts.items())),"categories":{k:dict(v) for k,v in sorted(categories.items())},"cases":records,"limits":"Curated synthetic suite. A failed new requirement in old baseline is a measured compatibility gap, not an estimated hallucination rate or a comparison against GPT. Source overlays are synthetic; no live freshness implied."}
    report=HERE/f"{args.label}-report.json";raw_path=HERE/f"{args.label}-raw.json.gz"
    report.write_text(json.dumps(done,ensure_ascii=False,indent=2)+"\n")
    with gzip.open(raw_path,"wt",encoding="utf8") as f:json.dump(raw,f,ensure_ascii=False,indent=2)
    print(f"{done['cases_passed']}/{done['cases_total']} cases; {dict(counts)}; network={len(network)}; stable={before==after}; raw={sha(raw_path)}",flush=True)
    if network or before!=after:return 2
    return 0 if done["cases_passed"]==done["cases_total"] else 1
if __name__=="__main__":raise SystemExit(main())

