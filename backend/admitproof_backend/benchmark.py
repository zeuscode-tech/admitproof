"""Grade the independent research oracle through the *same* agent+guard as the API.
Use Future AGI 'equals' and 'contains_all' locally, never a paid judge.
The presentation adapter translates canonical public fields, not case IDs or expected values.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, os, sys, time
from datetime import datetime,timezone
from importlib.metadata import version
from pathlib import Path
from .catalog import Catalog,canon
from .models import Compare
from .agent import run
from .version import implementation_sha256
from .tracing import execute
from .quality import guard,GuardFailure,sponsor_scanner

def profile(x):
    q={}
    if x.get("english"):
        e=x["english"];q.update(ielts_type="academic" if "academic" in e["test"].lower() else "unspecified",ielts_overall=e.get("overall"),ielts_components=e.get("bands") or {})
    if x.get("csca"):
        c=x["csca"];q.update(csca_subjects=c.get("subjects"),csca_exam_language=c.get("exam_language"),csca_official_report=c.get("has_official_score_report"))
    if x.get("annual_tuition_budget"):q["budget"]=x["annual_tuition_budget"]
    if x.get("education"):q["diploma_type"]=x["education"].get("credential")
    if x.get("as_of"):q["as_of"]=x["as_of"]
    if x.get("application_stage"):q["application_stage"]=x["application_stage"]
    if x.get("academic_evidence"):q["official_alternative_exams"]=[e["exam"] for e in x["academic_evidence"] if e["official_result_provided"]]
    if x.get("other_language_routes"):
        e=x["other_language_routes"][0]
        if e.get("school_certificate_provided"):q.update(alternate_language_route=e["type"],institution_approval=e.get("university_approval"))
    if x.get("financial_evidence"):
        e=x["financial_evidence"]
        q["financial_evidence"]={"document":e["document"],"balance":e.get("remaining_balance") or ({"amount":e["amount"],"currency":e["currency"]} if "amount" in e else None),"months_covered":e.get("months_covered"),"guarantor_letter":e.get("guarantor_letter")}
    return q

def translate(result,shape):
    """Project real API results into the researcher's naming; argument is keys/shapes only,
    not expected values. No case ID, applicant identity or program-specific branches."""
    g=result["results"][0];f=g["facets"];checks={c["kind"]:c for c in g["checks"]}
    def ev(kind):return [result["evidence"][i] for i in checks[kind]["evidence_ids"]]
    i=f["ielts"];t=f["annual_tuition"];b=f["bank_evidence"];c=f["csca"];dates=f["dates"];sch=f["scholarship_amount"];events=dates["events"]
    maps={"met":"meets_published_threshold","not_met":"does_not_meet_published_threshold","unknown":"unknown_missing_subscores"}
    irow=ev("ielts_overall_min");op=next((r.get("operator") for r in irow),None)
    route={"met_for_published_thresholds":"meets_published_threshold","not_met":"does_not_meet_published_ielts_wording" if op=="gt" else "does_not_meet_published_threshold","unknown":"unknown_missing_subscores"}.get(i["status"],i["status"])
    bud={"covers_stated_tuition":"covers_stated_tuition_only","covers_provisional_tuition":"covers_provisional_tuition_only","currency_not_comparable":"not_comparable_without_exchange_rate"}.get(t["status"],t["status"])
    bankstat={"below_recommendation_not_hard_fail":"accepted_document_below_recommendation_not_hard_fail","meets_listed_period_and_amount":"meets_document_period_and_amount","not_stated_not_waived":"unknown_in_reviewed_guide_not_a_waiver","below_mandatory_amount":"below_mandatory_evidence_amount"}.get(b["status"],b["status"])
    cscastat={"paper_list_documented":"required_subjects_documented_no_cut_score_established" if not c.get("cut_score_known") else "published_score_required","alternative_preliminary_review_only":"alternate_may_be_used_for_preliminary_review_only","missing_official_report_after_deadline":"final_score_deadline_missed_without_required_math_report" if "mathematics" in c["required_subjects"] else "report_missing"}.get(c["status"],c["status"])
    tt={"kind":"tuition","amount":t.get("amount"),"currency":t.get("currency"),"period":t.get("period"),"budget_status":t["status"],"gap":t.get("gap"),"status":"provisional" if t.get("provisional") else "stated"}
    bb={"amount_role":b.get("strength"),"status":bankstat,"evidence_document":"provided" if b.get("document_listed") else "not_confirmed","derived_minimum":{"amount":b.get("amount"),"currency":b.get("currency")} if b.get("derived") else None,"shortfall":b.get("shortfall"),"represents":"bank_evidence_not_upfront_tuition" if b["role"]=="bank_evidence_not_tuition" else b["role"]}
    output={
        "ielts_route":route,"ielts_overall":maps.get(i["overall"],i["overall"]),"ielts_components":maps.get(i["components"],i["components"]),"ielts_operator":op,"failing_components":i["failing_components"],
        "admission":f["admission"]["status"],"tuition_budget":bud,"proof_of_funds":bb if isinstance(shape.get("proof_of_funds"),dict) else bankstat,
        "annual_tuition":tt if isinstance(shape.get("annual_tuition"),dict) else (f"{tt['status']}_{tt['amount']}_{tt['currency']}"),
        "csca_score_deadline_for_autumn":"confirm_with_institution" if "csca_score_submission" in dates["uncertain_events"] else "no_observed_uncertainty",
        "csca":cscastat,"csca_required_papers":c["required_subjects"],"final_csca_required":c["required_subjects"],"csca_professional_chinese_required_for_selected_track":"professional_chinese" in c["required_subjects"],
        "cs_physics_paper":"not_listed_as_required_csca_for_this_cluster" if "physics" not in c["required_subjects"] else "required","permanent_waiver":c["permanent_waiver"],
        "english_route":f.get("alternative_language",{}).get("status"),"credential":"unknown_ask_admissions" if f["credential"]["status"]=="unknown" else f["credential"]["status"],
        "general_application_close":events.get("online_application_and_materials_closes"),"application_window":dates["status"],"opens_next":dates.get("next_opens"),
        "score_report_after_preselection_due":c.get("official_report_due"),"regular_application_close":events.get("regular_application_closes"),"score_report_due":c.get("official_report_due"),
        "deposit_evidence":f"{b.get('amount')}_{b.get('currency')}_not_tuition" if b["role"]=="bank_evidence_not_tuition" else b["role"],
        "scholarship_eligibility":"not_determined_from_ielts" if f["scholarship_selection"]["status"]=="not_determined" else "determined",
        "housing_subsidy_status":"source_conflict" if sch["status"]=="conflict" else sch["status"],"housing_candidates":sorted(({"amount":w["amount"],"currency":w["currency"]} for w in sch["candidates"]),key=lambda x:x["amount"]),"housing_period":next(iter({w["period"] for w in sch["candidates"]}),None),
        "housing_resolved_value":sch["resolved"],"tuition_deduction_from_unawarded_scholarship":t["scholarship_deduction"],
    }
    # Shape projection only. Never insert expected text/amounts/IDs into actual output.
    def select(s,a):
        if isinstance(s,dict):
            if not isinstance(a,dict):return "<missing>"
            return {k:select(sub,a.get(k,"<missing>")) for k,sub in s.items()}
        return a
    return select(shape,output)

def metrics(payload,gold):
    from fi.alk.evals import evaluate
    ev=evaluate("equals",output=canon(payload),expected_output=canon(gold),engine="local")
    if ev.status!="completed" or ev.passed is None:raise RuntimeError("Local Future AGI equals unavailable")
    return bool(ev.passed)
def nonnetwork():
    attempted=[]
    def audit(event,args):
        if event in ("socket.connect","socket.sendto","socket.getaddrinfo"):
            attempted.append(event);raise RuntimeError("AdmitProof benchmark blocks external sockets")
    sys.addaudithook(audit)
    return attempted
def bench(cat,gold):
    cases=[];counts={"field_groups":0,"field_groups_passed":0,"required_references":0,"required_references_present":0,"local_fi_spans":0,"local_fi_events":0}
    for case in gold["cases"]:
        req=Compare(profile=profile(case["input"]),program_ids=[case["program_id"]]);answer=execute(cat,req)
        counts["local_fi_spans"]+=answer["trace"]["instrumentation"]["spans"];counts["local_fi_events"]+=answer["trace"]["instrumentation"]["events"]
        got=translate(answer,case["expected"]);want=case["expected"]
        groups={k:metrics(got[k],v) for k,v in want.items()}
        refs=[]
        g=answer["results"][0]
        for check in g["checks"]:refs+=check["evidence_ids"]+check["context_evidence_ids"]
        for facet in g["facets"].values():refs+=facet.get("evidence_ids",[])+facet.get("basis_ids",[])
        # Explicitly score source membership independently of the semantic result.
        required=case["required_evidence"];present=sorted(set(required)&set(refs))
        valid_sources=metrics(present,sorted(required));ok=metrics(got,want)
        counts["field_groups"]+=len(groups);counts["field_groups_passed"]+=sum(groups.values())
        counts["required_references"]+=len(required);counts["required_references_present"]+=len(present)
        cases.append({"id":case["id"],"title":case["title"],"passed":ok and valid_sources,"semantics_passed":ok,"required_citations_passed":valid_sources,"checks":groups,"missing_evidence_ids":sorted(set(required)-set(present)),"differences":{k:{"actual":got[k],"expected":want[k]} for k in groups if not groups[k]}})
    # Independent invalid-response controls: these are interventions, not a competitor or a GPT baseline.
    # Each changes exactly one property of a genuine answer; the mutation never enters production.
    replay=guard(run(cat,Compare(profile={},program_ids=[cat.programs()[0]["id"]])),cat)
    controls=[]
    for cname in ("money_field_swapped","unsupported_admission","missing_citation","guaranteed_scholarship_wording"):
        altered=copy.deepcopy(replay);r=altered["results"][0]
        if cname=="money_field_swapped":r["facets"]["annual_tuition"]["amount"]=r["facets"]["bank_evidence"]["amount"]
        if cname=="unsupported_admission":r["facets"]["admission"]["status"]="admitted"
        if cname=="missing_citation":
            ch=next(c for c in r["checks"] if c["status"]=="documented");ch["evidence_ids"]=[]
        if cname=="guaranteed_scholarship_wording":r["checks"][0]["reason"]="Your scholarship is guaranteed."
        try:guard(altered,cat);blocked=False
        except GuardFailure:blocked=True
        controls.append({"id":cname,"blocked":blocked,"passed":metrics(str(blocked),str(True))})
    return cases,controls,counts

def invalid_input_replay(path):
    """A separately reported case from the independent QA lane; original 10-case oracle is immutable."""
    from fastapi.testclient import TestClient
    from .main import app
    name="ADMITPROOF_CATALOG";prior=os.environ.get(name);os.environ[name]=str(Path(path).resolve())
    try:
        with TestClient(app) as client:
            request={"program_ids":["nwpu-cst"],"profile":{"ielts_overall":9,"ielts_type":"academic","ielts_components":dict.fromkeys(["reading","writing","speaking","listening"],5.5)}}
            r=client.post("/v1/compare",json=request)
        passed=metrics(str(r.status_code),"422") and "results" not in r.json()
        return [{"id":"AD-01","title":"Reject an impossible complete IELTS aggregate before comparing universities","expected_http":422,"actual_http":r.status_code,"passed":passed,"scorer":"Future AGI equals (local), plus assertion that no results were emitted","source":"https://ielts.org/take-a-test/your-results/ielts-scoring-in-detail"}]
    finally:
        if prior is None:os.environ.pop(name,None)
        else:os.environ[name]=prior

def main():
    a=argparse.ArgumentParser();a.add_argument("--catalog",default="data/catalog.sqlite3");a.add_argument("--gold",default="data/research-gold.json");a.add_argument("--output",default="data/reliability.json");args=a.parse_args()
    attempted=nonnetwork()
    goldbytes=Path(args.gold).read_bytes();gold=json.loads(goldbytes);started=time.monotonic()
    with Catalog(args.catalog) as cat:
        if cat.meta["catalog_version"]!=gold["catalog_version"]:raise ValueError("Oracle and catalog do not match")
        cases,controls,counts=bench(cat,gold)
        invalid=invalid_input_replay(args.catalog)
        result={"status":"measured","measured":True,"engine":"Future AGI Agent Learning Kit","provider":"Future AGI","version":version("agent-learning-kit"),"engine_mode":"local; model-free","eval_template":"equals","guard":"RegexScanner + typed source/role validation","evaluated_at_utc":datetime.now(timezone.utc).isoformat(),"catalog_version":cat.meta["catalog_version"],"implementation_sha256":implementation_sha256(),"catalog_sha256":cat.meta["sha256"],"oracle_sha256":hashlib.sha256(goldbytes).hexdigest(),"suite":gold["fixture_version"],"fixture_type":"independent synthetic applicant profiles, officially reviewed evidence","passed":sum(c["passed"] for c in cases),"total":len(cases),"cases":cases,"metrics":counts,"negative_controls":controls,"controls_blocked":sum(c["blocked"] for c in controls),"controls_total":len(controls),"independent_invalid_input_controls":invalid,"network_attempts":len(attempted),"runtime_s":round(time.monotonic()-started,3),"llm_calls":0,"remote_exported":False,"limit":"This curated mini-suite measures agreement with these scenarios only; it does not measure live source freshness or a general hallucination rate. No live or simulated GPT comparator."}
    if attempted:raise RuntimeError("Unexpected network attempt: report not published")
    dest=Path(args.output);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(f"{result['passed']}/{result['total']} complete scenarios; {counts}; controls {result['controls_blocked']}/{result['controls_total']}; {len(attempted)} network attempts")
    for case in cases:
        if not case["passed"]:print(case["id"],case["differences"],case["missing_evidence_ids"])
    if result["passed"]!=result["total"] or not all(c["passed"] for c in invalid) or counts["local_fi_spans"]!=len(cases) or result["controls_blocked"]!=result["controls_total"]:raise SystemExit(1)
if __name__=="__main__":main()
