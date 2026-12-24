"""Frozen behaviors from the published catalog plus independent boundary and origin checks."""
from __future__ import annotations
import copy,hashlib,json,os,sqlite3
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from admitproof_backend.main import app
from admitproof_backend.catalog import Catalog,compile_catalog,_prepare,_validate_catalog
from admitproof_backend.models import Compare
from admitproof_backend.agent import run
from admitproof_backend.tracing import execute
from admitproof_backend.quality import guard,GuardFailure,sponsor_scanner
from admitproof_backend.router import router
from admitproof_backend.benchmark import profile,translate
ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/"data"
SEED=DATA/"catalog.json";GOLD=json.loads((DATA/"research-gold.json").read_text())
@pytest.fixture(scope="module")
def db(tmp_path_factory):
    fp=tmp_path_factory.mktemp("admitproof")/"test.sqlite3";compile_catalog(SEED,fp);return fp
@pytest.fixture
def api(db,monkeypatch):
    monkeypatch.setenv("ADMITPROOF_CATALOG",str(db))
    return TestClient(app)

def test_catalog_matches_seed_and_all_checked_origins(db):
    with Catalog(db) as c:
        assert len(c.programs())==5 and c.meta["sha256"]==hashlib.sha256(SEED.read_bytes()).hexdigest()
        original=json.loads(SEED.read_text())["evidence"]
        assert len(original)==113 and all(c.evidence(e["id"])["source_url"]==e["source_url"] for e in original)
        with pytest.raises(sqlite3.OperationalError):c.db.execute("DELETE FROM program")

def test_origin_replacement_rejected():
    c=json.loads(SEED.read_text());c["evidence"][0]["source_url"]="https://other.invalid/page"
    with pytest.raises(ValueError):_prepare(c)

def test_context_unknown_money_never_numeric(db):
    with Catalog(db) as c:
        e=c.evidence("jnu.funds_unknown")
        assert e["applicability"]=="context_only" and e["value"] is None
        assert not c.rows("jnu-cst","proof_of_funds",2027)

def test_status_source_scope(db):
    with Catalog(db) as c:
        assert c.rows("ujs-cst","ielts_overall_min",2028)==[]
        assert c.rows("nwpu-cst","ielts_overall_min",2027)[0]["ielts_type"]=="academic"
        assert c.rows("buaa-cst","tuition",2027)[0]["program_id"]!="nwpu-cst"

@pytest.mark.parametrize("case",GOLD["cases"],ids=lambda c:c["id"])
def test_independent_full_gold_profile(db,case):
    with Catalog(db) as c:
        req=Compare(profile=profile(case["input"]),program_ids=[case["program_id"]]);out=execute(c,req)
        assert translate(out,case["expected"])==case["expected"]
        assert set(case["required_evidence"])<=set(out["evidence"])
        assert out["trace"]["exported"] is False and out["trace"]["instrumentation"]["hosted"] is False

@pytest.mark.parametrize("overall,target",[(5.5,"not_met"),(6,"not_met"),(6.5,"met")])
def test_strict_ielts_boundary(api,overall,target):
    q=api.post("/v1/compare",json={"profile":{"ielts_overall":overall},"program_ids":["ujs-cst"]});assert q.status_code==200
    checks={c["kind"]:c for c in q.json()["results"][0]["checks"]};assert checks["ielts_overall_min"]["status"]==target

@pytest.mark.parametrize("bad",[{"profile":{"ielts_overall":5.2}},{"profile":{"ielts_components":{"not_an_ielts_band":8}}},{"profile":{"budget":{"amount":-1,"currency":"CNY"}}},{"profile":{"budget":{"amount":"9.999","currency":"CNY"}}},{"cycle":2026},{"profile":{"personal_email":"not-kept"}},{"program_ids":["bad-unknown"]},{"program_ids":["ujs-cst","ujs-cst"]}])
def test_reject_invalid(api,bad):
    assert api.post("/v1/compare",json=bad).status_code==422

def test_catalog_not_ready_fails_closed(db,tmp_path,monkeypatch):
    monkeypatch.setenv("ADMITPROOF_CATALOG",str(tmp_path/"missing.sqlite3"))
    with TestClient(app) as api:
        assert api.get("/health").status_code==503
        assert api.post("/v1/compare",json={}).status_code==503

def test_reliability_is_measured_only(api,tmp_path,monkeypatch):
    report=tmp_path/"report.json";monkeypatch.setenv("ADMITPROOF_REPORT",str(report))
    assert api.get("/v1/reliability").json()["measured"] is False
    report.write_text('{"measured":true,"catalog_sha256":"incorrect"}')
    assert api.get("/v1/reliability").json().get("passed") is None

def test_program_evidence_readable(api):
    p=api.get("/v1/programs");assert len(p.json()["programs"])==5 and p.headers["cache-control"]=="no-store"
    e=api.get("/v1/evidence/ujs.ielts").json();assert e["operator"]=="gt" and e["source_url"].startswith("https://")
    assert api.get("/v1/evidence/absent").status_code==404

def test_ambiguous_question_not_forced(api):
    a=api.post("/v1/ask",json={"question":"zqxwk qbxp"}).json()
    assert a["intent"] is None and not a["results"] and a["follow_up"]
    assert a["trace"]["instrumentation"]["spans"]==1 and a["trace"]["instrumentation"]["events"]>=2

@pytest.mark.parametrize("q,label",[("What is the tuition cost?","fees"),("Which bank statements do I need?","funds"),("Does IELTS guarantee a scholarship?","funding"),("Какие нужны документы для подачи?","documents"),("Какой дедлайн подачи?","deadline")])
def test_local_ml_router(q,label):
    assert router().predict(q)[0]==label

def test_separation_and_provisional_prices(api):
    p=api.post("/v1/compare",json={"program_ids":["jnu-cst"],"profile":{"budget":{"amount":"30000","currency":"CNY"}}}).json()["results"][0]
    assert p["facets"]["annual_tuition"]["provisional"] is True and p["facets"]["annual_tuition"]["status"]=="covers_provisional_tuition" and p["facets"]["bank_evidence"]["status"]=="not_stated_not_waived"
    assert {c["kind"]:c for c in p["checks"]}["tuition"]["status"]=="documented"

def test_trace_does_not_store_question_or_money(api):
    q="Is my annual tuition budget 12701 private?";r=api.post("/v1/ask",json={"question":q,"profile":{"budget":{"amount":"12701","currency":"CNY"}}}).json();trace=json.dumps(r["trace"])
    assert q not in trace and "12701" not in trace and r["trace"]["instrumentation"]["hosted"] is False

def test_incomplete_or_wrong_subscore_never_passes_complete_route(api):
    r=api.post("/v1/compare",json={"program_ids":["nwpu-cst"],"profile":{"ielts_overall":7,"ielts_type":"academic","ielts_components":{"reading":6}}}).json()
    assert r["results"][0]["facets"]["ielts"]["status"]=="unknown"
    assert r["results"][0]["facets"]["ielts"]["components"]=="unknown"

def test_sponsor_actual_scanner_prevents_hard_promises():
    assert sponsor_scanner().scan("Your scholarship is guaranteed.").passed is False
    assert sponsor_scanner().scan("Meeting a threshold is not an award decision.").passed is True

def test_guard_declines_mismatched_money_before_output(db):
    with Catalog(db) as c:
        r=run(c,Compare(program_ids=["ujs-cst"]));r["results"][0]["facets"]["annual_tuition"]["amount"]=5000
        with pytest.raises(GuardFailure):guard(r,c)

def test_source_route_eligibility_distinct(api):
    r=api.post("/v1/compare",json={"program_ids":["ujs-cst"],"profile":{"ielts_overall":9,"diploma_type":"KG_vocational_college_diploma"}}).json()["results"][0]
    assert r["facets"]["ielts"]["overall"]=="met" and r["facets"]["credential"]["status"]=="unknown" and r["facets"]["admission"]["status"]=="not_determined"

@pytest.mark.parametrize("overall,bands,valid",[(9,[5.5]*4,False),(5.5,[5.5]*4,True),(6.5,[7,6,6,6],True),(6,[6,6,6,6.5],True),(7,[7,7,6.5,6.5],True)])
def test_consistent_reported_ielts(api,overall,bands,valid):
    req={"program_ids":["nwpu-cst"],"profile":{"ielts_type":"academic","ielts_overall":overall,"ielts_components":dict(zip(("reading","writing","listening","speaking"),bands))}}
    assert api.post("/v1/compare",json=req).status_code==(200 if valid else 422)
