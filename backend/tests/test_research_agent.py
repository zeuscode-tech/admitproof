from __future__ import annotations
from datetime import datetime,timezone
import copy,hashlib,json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from admitproof_backend.main import app
from admitproof_backend.catalog import Catalog,compile_catalog
from admitproof_backend.models import Ask
from admitproof_backend.agent import run
from admitproof_backend.quality import guard,GuardFailure
from admitproof_backend.version import implementation_sha256

DATA=Path(__file__).resolve().parents[1]/"data"
@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path=tmp_path_factory.mktemp("agent-research")/"catalog.sqlite3";compile_catalog(DATA/"catalog.json",path);return path
@pytest.fixture
def api(db,tmp_path,monkeypatch):
    monkeypatch.setenv("ADMITPROOF_CATALOG",str(db))
    monkeypatch.setenv("ADMITPROOF_SOURCE_OBSERVATIONS",str(tmp_path/"not-configured.json"))
    with TestClient(app) as client:yield client

def ask(api,question,profile=None,ids=None):
    body={"question":question,"profile":profile or {}}
    if ids is not None:body["program_ids"]=ids
    response=api.post("/v1/ask",json=body)
    assert response.status_code==200,response.text
    return response.json()

@pytest.mark.parametrize("q,ids",[
    ("Does Jiangsu University require physics for CSCA?",["ujs-cst"]),
    ("How much is NWPU tuition?",["nwpu-cst"]),
    ("IELTS and tuition at Jinan University",["jnu-cst"]),
    ("Beihang University application documents",["buaa-cst"]),
    ("Shanghai Jiao Tong University scholarship",["sjtu-gc-cst"]),
    ("Сколько стоит обучение в Цзянсу и Бэйхан?",["ujs-cst","buaa-cst"]),
])
def test_named_queries(api,q,ids):
    out=ask(api,q)
    assert not out["clarification"] and out["plan"]["selection"]=="named"
    assert set(out["plan"]["program_ids"])==set(ids)
    assert {p["program"]["id"] for p in out["results"]}==set(ids)
    assert all(e["program_id"] in ids for e in out["evidence"].values())

def test_union_plan_and_cited_narrative(api):
    j=ask(api,"For Jiangsu University compare IELTS, CSCA, tuition, bank statements and documents",{"ielts_overall":6})
    assert set(j["intents"])>={"language","entrance","fees","funds","documents"}
    kinds=set(j["plan"]["fields"]);assert {"ielts_overall_min","csca_subject_required","tuition","proof_of_funds","document_required"}<=kinds
    assert len(kinds)==len(j["plan"]["fields"])
    for s in j["answer"]["statements"]:
        assert set(s["evidence_ids"])<=set(j["evidence"])
        if s["status"]!="unknown":assert s["evidence_ids"]
    statement={x["kind"]:x["text"] for x in j["answer"]["statements"]}
    assert "20000 CNY" in statement["tuition"] and "5000 USD" in statement["proof_of_funds"] and "not tuition" in statement["proof_of_funds"]

@pytest.mark.parametrize("question,ids,code",[
    ("Jinan University tuition",["ujs-cst"],"university_selection_conflict"),
    ("Compare Fudan University and JNU tuition",None,"unsupported_university"),
    ("Atlantis University fees",None,"unsupported_university"),
    ("Scholarships for spring 2027 at Jiangsu?",None,"unsupported_intake"),
    ("What is this university's tuition?",None,"ambiguous_university"),
    ("Why?",None,"unclear_intent"),
])
def test_scoped_clarifications(api,question,ids,code):
    r=ask(api,question,ids=ids)
    assert r["clarification"]["code"]==code
    assert r["results"]==[] and r["evidence"]=={} and r["answer"]["statements"]==[]

@pytest.mark.parametrize("question,profile,field",[
    ("My IELTS is 7.5 for JNU",{"ielts_overall":6},"ielts_overall"),
    ("My budget is 30,000 CNY at Beihang University",{"budget":{"amount":20000,"currency":"CNY"}},"budget"),
    ("My CSCA subjects are mathematics and physics, can I apply?",{"csca_subjects":["mathematics"]},"csca_subjects"),
    ("My diploma is a vocational college diploma",{"diploma_type":"upper_secondary_school_leaving_diploma"},"diploma_type"),
])
def test_question_profile_contradiction(api,question,profile,field):
    j=ask(api,question,profile=profile)
    assert j["clarification"]["code"]=="question_profile_conflict"
    assert field in j["clarification"]["fields"] and j["results"]==[]

def test_nothing_is_filled_from_question_without_profile_confirmation(api):
    r=ask(api,"I have IELTS 7.5. NWPU language requirements?")
    assert r["clarification"]["code"]=="confirm_profile_details"
    assert r["clarification"]["fields"]==["ielts_overall"] and r["results"]==[]

def test_real_span_events_and_privacy(api):
    q="What is the tuition at Beihang University? private-test@example.invalid"
    r=ask(api,q,profile={"budget":{"amount":12345,"currency":"CNY"}})
    i=r["trace"]["instrumentation"];assert i["sdk"]=="fi-instrumentation-otel" and i["hosted"] is False
    assert i["spans"]==len(i["span_records"])==1
    span=i["span_records"][0];assert i["events"]==span["event_count"]==len(span["events"])
    assert {"plan","retrieve_official","verify_scope","answer","future_agi_local_guard"}<={a["name"] for a in span["events"]}
    assert span["trace_id"]==r["trace"]["id"] and len(span["span_id"])==16
    alljson=json.dumps(r["trace"])
    assert q not in alljson and "12345" not in alljson and "private-test@example.invalid" not in alljson

def test_validation_response_never_echoes_private_values(api):
    for body in [
        {"profile":{"applicant_email":"privacy-check@example.invalid","ielts_overall":"raw-token-value"}},
        {"profile":{"ielts_components":{"secret-key@example.invalid":7}}},
        {"profile":{"ielts_overall":8,"ielts_components":{"reading":6,"writing":6,"listening":6,"speaking":6}}},
    ]:
        r=api.post("/v1/compare",json=body)
        assert r.status_code==422 and r.headers["cache-control"]=="no-store"
        assert "privacy-check" not in r.text and "raw-token-value" not in r.text and "secret-key" not in r.text
        assert all(set(e)=={"type","loc","msg"} for e in r.json()["detail"])

def test_funds_document_gate_and_report_status_visible(api):
    j=ask(api,"Beihang University bank deposit and tuition",{"budget":{"amount":30000,"currency":"CNY"},"financial_evidence":{"document":"guarantor_bank_deposit_certificate","balance":{"amount":120000,"currency":"CNY"},"guarantor_letter":False}})
    p=j["results"][0]["facets"]["bank_evidence"]
    assert p["status"]=="meets_listed_amount" and p["documents_complete"]=="reported_missing"
    assert p["guarantor_letter_required"] is True and p["guarantor_letter_as_reported"] is False
    j=ask(api,"Beihang University CSCA",{"csca_subjects":["mathematics","physics"],"csca_exam_language":"en","csca_official_report":False})
    f=j["results"][0]["facets"]["csca"];assert f["official_report_as_reported"] is False and f["paper_list_status"]=="met"

def test_source_observations_preserve_snapshot_and_factual_scope(api,db,monkeypatch,tmp_path):
    t=datetime.now(timezone.utc).isoformat()
    with Catalog(db) as cat:src=cat.source_registry["js_prog"];meta=cat.meta
    d={"schema_version":1,"catalog_version":meta["catalog_version"],"catalog_sha256":meta["sha256"],"created_at_utc":t,"fixture":True,"observations":[{"source_id":"js_prog","source_url":src["url"],"observed_at_utc":t,"http_status":200,"access_status":"accessible_matching_format","content_status":"body_bytes_changed","body_sha256":"1"*64,"prior_observation_sha256":"2"*64,"requires_human_review":True,"factual_freshness":"not_assessed"}]}
    path=tmp_path/"observation.json";path.write_text(json.dumps(d));monkeypatch.setenv("ADMITPROOF_SOURCE_OBSERVATIONS",str(path))
    f=api.get("/v1/evidence/ujs.tuition").json();assert f["value"]==20000
    s=f["source_observation"];assert s["content_status"]=="body_bytes_changed" and s["factual_freshness"]=="not_assessed" and s["requires_human_review"] is True and s["is_fixture"] is True
    assert s["retrieved_at_utc"]==src["retrieved_at_utc"]
    result=ask(api,"Jiangsu University tuition",{"budget":{"amount":20000,"currency":"CNY"}})
    assert result["evidence"]["ujs.tuition"]["source_observation"]==s
    # Reject arbitrary URLs and a changed source digest without proof of the former digest.
    for change in ({"source_url":"https://outside.invalid/"},{"prior_observation_sha256":"1"*64}):
        bad=copy.deepcopy(d);bad["observations"][0].update(change);path.write_text(json.dumps(bad))
        assert api.get("/v1/evidence/ujs.tuition").json()["source_observation"]["access_status"]=="not_checked"

def test_reliability_fingerprint_required(api,db,monkeypatch,tmp_path):
    with Catalog(db) as cat:h=cat.meta["sha256"]
    path=tmp_path/"measured.json";monkeypatch.setenv("ADMITPROOF_REPORT",str(path))
    report={"measured":True,"catalog_sha256":h}
    path.write_text(json.dumps(report));assert api.get("/v1/reliability").json()["measured"] is False
    report["implementation_sha256"]=implementation_sha256();path.write_text(json.dumps(report))
    assert api.get("/v1/reliability").json()["measured"] is True

def test_guard_rejects_made_up_claim_with_real_evidence_id(db):
    with Catalog(db) as cat:
        r=run(cat,Ask(question="Jiangsu University tuition",program_ids=["ujs-cst"]),"Jiangsu University tuition")
        r["answer"]["statements"][0]["text"]="A new fact not in the source."
        with pytest.raises(GuardFailure,match="unverified_synthesis"):guard(r,cat)
