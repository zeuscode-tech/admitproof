"""Workspace and finance contract through the combined HTTP entrypoint, actual SQLite, no network."""
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import pytest

from admitproof_global.catalog import compile_catalog, DOMAINS
from admitproof_global.main import app
from admitproof_global.workspace import context, finance, store

UJS, BUAA, NWPU, JNU, SJTU = ("test:"+s for s in ("ujs-cst","buaa-cst","nwpu-cst","jnu-cst","sjtu-gc-cst"))
ETH, OXFORD, MIT = context.ROWS


@pytest.fixture(scope="module")
def catalog(tmp_path_factory):
    root = tmp_path_factory.mktemp("finance-catalog")
    rows = []
    def row(uid,name,cc,ctry,url):
        rows.append({"id":uid, "name":name,"country_code":cc,"country_name":ctry,"official_url":url,
                     "website_status":"official","rank":len(rows)+1,"ranking_value":100-len(rows)})
    for p in finance.seed()[0].values():
        row("test:"+p["id"],p["university"],"CN","China","https://"+DOMAINS[p["id"]])
    row(ETH,"ETH Zürich","CH","Switzerland","https://ethz.ch")
    row(OXFORD,"University of Oxford","GB","United Kingdom","https://www.ox.ac.uk")
    row(MIT,"Massachusetts Institute of Technology","US","United States","https://www.mit.edu")
    row("test:index","Unresearched fixture institution","US","United States",None)
    fixture = {"schema_version":1,"fixture":True,"ranking":{"edition":"synthetic test only","source_url":"https://example.org/",
            "license":"CC0","license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
            "indicator":"synthetic","period":"example","counting":"synthetic","observed_at_utc":"2026-12-24T00:00:00Z"},
            "universities":rows}
    seed = root/"fixture.json"; seed.write_text(json.dumps(fixture)); db=root/"catalog.sqlite3"
    compile_catalog(seed,db,allow_fixture=True)
    return db


@pytest.fixture
def api(catalog,tmp_path,monkeypatch):
    monkeypatch.setenv("ADMITPROOF_GLOBAL_CATALOG",str(catalog))
    monkeypatch.setenv("ADMITPROOF_ALLOW_GLOBAL_FIXTURE","1")
    monkeypatch.setenv("ADMITPROOF_WORKSPACE_DB",str(tmp_path/"private.sqlite3"))
    return TestClient(app,client=("planning-"+tmp_path.name,50000))


def new(api):
    r=api.post("/v3/workspace",json={})
    assert r.status_code==201,r.text
    body=r.json()
    return {"Authorization":"Bearer "+body["token"]}, body["workspace"]


def save(api,h,state,**fields):
    body={k:v for k,v in state.items() if k!="updated_at"}
    return api.put("/v3/workspace",headers=h,json={**body,**fields})


def finance_rows(api,profile=None,**kw):
    r=api.post("/v3/finance",json={"profile":profile or {},**kw})
    assert r.status_code==200,r.text
    return {i["program_id"]: i for i in r.json()["items"]}


def test_capabilities_isolated_no_raw_token_or_pii_in_db(api):
    ah,a=new(api); bh,b=new(api)
    assert ah!=bh
    ta=ah["Authorization"].split()[1]
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}",ta)
    updated=save(api,ah,a,saved=[UJS],notes=[{"university_id":UJS,"text":"Compare living costs before choosing."}])
    assert updated.status_code==200 and updated.json()["revision"]==2
    assert api.get("/v3/workspace",headers=bh).json()["saved"]==[]
    # Independent HTTP client simulates refresh using only the holder's capability.
    fresh=TestClient(app).get("/v3/workspace",headers=ah)
    assert fresh.json()==updated.json()
    assert "no-store" in fresh.headers["cache-control"]
    with closing(sqlite3.connect(store.db_path())) as db:
        rows=db.execute("select capability_digest,payload from applicant_workspace_v1").fetchall()
    assert all(len(d)==64 and ta not in d+data for d,data in rows)
    assert (store.db_path().stat().st_mode&0o077)==0
    assert ta not in api.get("/v3/workspace/export",headers=ah).text


def test_unscoped_school_never_fabricates_requirements(api):
    h,s=new(api)
    r=save(api,h,s,saved=["test:index"],applications=[{"university_id":"test:index","status":"preparing"}])
    assert r.status_code==200
    plan=api.get("/v3/workspace/plan",headers=h).json()
    school=plan["universities"][0]
    assert not plan["calendar"] and school["program_id"] is None
    assert all(d["category"]=="planning_task" and d["source_url"] is None for d in school["checklist"])
    assert school["finance"]["tuition"]["amount"] is None
    assert school["unresolved"] and school["next_actions"]


def test_roadmap_personalization_uses_distinct_scholarship_deadline(api):
    h,s=new(api)
    p={"degree":"bachelor","discipline":"computer_science","intake":"2027-autumn","scholarship_preference":"required",
       "budget":{"amount":"29000","currency":"CNY"}}
    a={"university_id":BUAA,"program_id":"buaa-cst","status":"preparing","completed":[]}
    w=save(api,h,s,profile=p,applications=[a]).json()
    plan=api.get("/v3/workspace/plan",headers=h).json()
    row=plan["universities"][0]
    assert all(d["evidence_id"] and d["source_url"].startswith("https://") for d in row["checklist"])
    assert any(d["category"]=="scholarship_document" for d in row["checklist"])
    assert any(x["date"]=="2027-04-30" and x["kind"]=="scholarship" for x in plan["calendar"])
    assert any(x["date"]=="2027-05-30" and x["kind"]=="application" for x in plan["calendar"])
    assert any("tuition gap" in s for s in row["next_actions"])
    a.update(completed=[row["checklist"][0]["id"]],status="submitted")
    w2=save(api,h,w,applications=[a],notes=[{"university_id":BUAA,"text":"Ask which financial documents are accepted."}]).json()
    export=api.get("/v3/workspace/export",headers=h)
    out=export.json(); r=out["universities"][0]
    assert "attachment" in export.headers["content-disposition"] and out["revision"]==w2["revision"]
    assert r["status"]=="submitted" and r["progress"]["completed"]==1 and r["notes"].startswith("Ask")
    assert r["sources"] and all(s["locator"] and s["url"].startswith("https://") for s in r["sources"])
    p["scholarship_preference"]="not_necessary"
    assert save(api,h,w2,profile=p).status_code==200
    assert not any(x["kind"]=="scholarship" for x in api.get("/v3/workspace/plan",headers=h).json()["calendar"])


def test_409_preserves_new_data_delete_revision_and_expiry(api,monkeypatch):
    h,s=new(api)
    neww=save(api,h,s,saved=[UJS])
    assert neww.status_code==200
    assert save(api,h,s,saved=[BUAA]).status_code==409
    assert api.delete("/v3/workspace?revision=1",headers=h).status_code==409
    assert api.get("/v3/workspace",headers=h).json()["saved"]==[UJS]
    assert api.delete("/v3/workspace?revision=2",headers=h).status_code==204
    assert api.get("/v3/workspace",headers=h).status_code==404
    h,s=new(api)
    with closing(sqlite3.connect(store.db_path())) as db:
        db.execute("UPDATE applicant_workspace_v1 SET updated=0"); db.commit()
    assert api.get("/v3/workspace",headers=h).status_code==404


@pytest.mark.parametrize("method,path", [("get","/v3/workspace"),("get","/v3/workspace/export"),("get","/v3/workspace/plan")])
def test_private_routes_require_capability(api,method,path):
    assert getattr(api,method)(path).status_code==401
    assert getattr(api,method)(path,headers={"Authorization":"Bearer "+"a"*43}).status_code==404


@pytest.mark.parametrize("change",[
    {"saved":[UJS,UJS]}, {"saved":["test:nonexistent"]},
    {"notes":[{"university_id":BUAA,"text":"synthetic@example.invalid"}]},
    {"profile":{"passport_number":"synthetic-private-identifier"}},
    {"applications":[{"university_id":BUAA,"program_id":"ujs-cst"}]},
    {"applications":[{"university_id":BUAA,"program_id":"buaa-cst","completed":["ujs.doc_passport"]}]},
])
def test_invalid_workspace_cannot_persist_or_reflect_private_input(api,change):
    h,s=new(api)
    r=save(api,h,s,**change)
    assert r.status_code==422 and "synthetic-private" not in r.text and "synthetic@example" not in r.text
    assert api.get("/v3/workspace",headers=h).json()["revision"]==1


def test_concurrent_updates_only_one_takes_effect(api):
    h,s=new(api); gate=threading.Barrier(2)
    def attempt(uid):
        gate.wait()
        return save(api,h,s,saved=[uid]).status_code
    with ThreadPoolExecutor(2) as ex:
        assert sorted(ex.map(attempt,[UJS,JNU]))==[200,409]
    assert api.get("/v3/workspace",headers=h).json()["revision"]==2


def test_annual_budget_zero_boundary_and_currency_are_not_total_costs(api):
    exact=finance_rows(api,{"budget":{"amount":"20000","currency":"CNY"}},program_ids=["ujs-cst"])["ujs-cst"]
    assert exact["budget_status"]=="within_budget" and exact["annual_tuition_budget_difference"]=="0"
    assert exact["tuition"]["amount"]=="20000" and exact["application_fee"]["amount"]=="200"
    assert exact["living_expenses"]["amount"]=="1000" and exact["living_expenses"]["period"]=="month"
    assert exact["proof_of_funds"]["amount"]=="5000" and exact["proof_of_funds"]["currency"]=="USD"
    assert exact["scholarship"]["deducted_from_budget"] is False and exact["total_cost"] is None
    usd=finance_rows(api,{"budget":{"amount":"5000","currency":"USD"}},program_ids=["ujs-cst"])["ujs-cst"]
    assert usd["budget_status"]=="unknown" and usd["exchange_rate_used"] is None
    for amt in ("0","19999.99"):
        r=finance_rows(api,{"budget":{"amount":amt,"currency":"CNY"}},budget_filter="above_budget")
        assert "ujs-cst" in r and r["ujs-cst"]["budget_status"]=="above_budget"


def test_conflicting_subsidy_not_a_fee_or_personal_award(api):
    r=finance_rows(api,program_ids=["sjtu-gc-cst"])["sjtu-gc-cst"]
    assert r["tuition"]["amount"]=="150000" and r["tuition"]["status"]=="provisional"
    assert r["application_fee"]["amount"]=="75" and r["application_fee"]["currency"]=="USD"
    assert r["living_expenses"]["amount"]=="3000" and r["living_expenses"]["period"]=="month"
    assert r["scholarship"]["amount"] is None and r["scholarship"]["status"]=="conflict"
    assert {c["amount"] for c in r["scholarship"]["conflicts"]}=={"1000","1100"}
    assert all(o["award_status"]=="not_determined" for o in r["scholarship"]["opportunities"])


def test_verified_funding_disqualifiers_and_discretion(api):
    rows=finance_rows(api,{"scholarship_preference":"required"},program_ids=["buaa-cst","nwpu-cst","jnu-cst"])
    for pid in ("buaa-cst","nwpu-cst"):
        aid=rows[pid]["scholarship"]
        csc=next(o for o in aid["opportunities"] if o["id"]=="csc-bilateral")
        assert csc["eligibility_status"]=="ineligible_for_reviewed_route" and csc["sources"][0]["url"].startswith("https://")
        assert csc["checks"][0]["status"]=="not_met"
    assert rows["buaa-cst"]["proof_of_funds"]["amount"]=="120000"
    j=rows["jnu-cst"]
    assert j["proof_of_funds"]["amount"] is None
    g=j["scholarship"]["opportunities"][0]
    assert g["published_benefits"]==[{"amount":"10000","currency":"CNY","period":"first_academic_year","guaranteed":False}]
    assert j["tuition"]["amount"]=="30000" and g["deadline"] is None


def test_profile_reassessment_never_guesses_international_fee_status(api):
    rows=finance_rows(api,{"residence_country":"GB","degree":"master","intake":"2027-autumn","budget":{"amount":"34000","currency":"GBP"}})
    ox=rows["oxford-msc-advanced-cs"];econ=rows["oxford-msc-economics-development"]
    assert ox["tuition"]["amount"] is None and ox["budget_status"]=="unknown"
    assert {a["amount"] for a in ox["tuition"]["alternatives"]}=={"20100","46350"}
    assert {a["amount"] for a in econ["tuition"]["alternatives"]}=={"33940","43150"}
    assert ox["living_expenses"]["range"]=={"min":"1475","max":"2175","currency":"GBP","period":"month"}
    assert econ["living_expenses"]["amount"] is None and "range" not in econ["living_expenses"]
    assert rows["mit-eecs-phd"]["application_fee"]["amount"]=="90"
    assert rows["mit-be-phd"]["scholarship"]["status"]=="unknown"
    assert rows["mit-eecs-phd"]["scholarship"]["status"]=="conditional_support"
    assert rows["ethz-bsc-cs"]["tuition"]["period"]=="semester"
    assert all(r["award_status"]=="not_determined" for r in (o["scholarship"] for o in rows.values()))


def test_context_calendar_dates_fixed_only_to_exact_program(api):
    h,s=new(api)
    apps=[{"university_id":OXFORD,"program_id":pid} for pid in context.ROWS[OXFORD]]+[
        {"university_id":MIT,"program_id":"mit-eecs-phd"}]
    assert save(api,h,s,applications=apps).status_code==200
    p=api.get("/v3/workspace/plan",headers=h).json()
    dates={d["program_id"]:d["date"] for d in p["calendar"]}
    assert dates=={"oxford-msc-advanced-cs":"2027-01-06","oxford-msc-economics-development":"2027-01-26","oxford-mst-ancient-history":"2027-01-05"}
    assert all(d["timezone"]=="Europe/London" and d["time_local"]=="12:00" for d in p["calendar"])
    mit=next(x for x in p["universities"] if x["university_id"]==MIT)
    assert not mit["deadlines"] and any("conflict" in q for q in mit["unresolved"])


def test_index_only_and_scope_selection_fail_closed(api):
    r=finance_rows(api,university_ids=["test:index"])[None]
    assert r["proof_of_funds"]["amount"] is None and r["scholarship"]["status"]=="unknown" and r["budget_status"]=="unknown"
    assert api.post("/v3/finance",json={"university_ids":[BUAA],"program_ids":["ujs-cst"]}).status_code==422
    assert not finance_rows(api,university_ids=[])


@pytest.mark.parametrize("text",["Call +1 (555) 010-9876","github_pat_"+"z"*19,"api_key = synthetic-private","sk-"+"q"*18])
def test_sensitive_note_rejected_before_save_without_echo(api,text):
    h,s=new(api)
    r=save(api,h,s,notes=[{"university_id":UJS,"text":text}])
    assert r.status_code==422 and text not in r.text and api.get("/v3/workspace",headers=h).json()["notes"]==[]


def test_saved_public_snapshot_persists_without_private_job_or_article(api,tmp_path,monkeypatch):
    from admitproof_global.research import api as research_api
    from admitproof_global.research.store import Snapshots
    official=Snapshots(tmp_path/"public-snapshots.sqlite3")
    snap,_=official.save(UJS,"https://oec.ujs.edu.cn/en/",{"content_sha256":"f"*64,"candidates":[]})
    monkeypatch.setattr(research_api,"get_public_snapshot",official.get)
    h,s=new(api)
    wrong=save(api,h,s,research=[{"university_id":JNU,"snapshot_id":snap["snapshot_id"]}])
    assert wrong.status_code==422
    w=save(api,h,s,research=[{"university_id":UJS,"snapshot_id":snap["snapshot_id"]}])
    assert w.status_code==200
    with closing(sqlite3.connect(official.path)) as db:
        db.execute("DELETE FROM snapshots");db.commit()
    plan=api.get("/v3/workspace/export",headers=h).json()
    exported=plan["universities"][0]["research_sources"][0]
    assert exported["url"]=="https://oec.ujs.edu.cn/en/" and exported["checked_at"]==snap["checked_at"]
    assert exported["content_sha256"]=="f"*64 and "not_reviewed" in exported["fact_verification"]
    assert "observed_evidence" not in exported and "job_id" not in exported
    assert save(api,h,w.json()).status_code==200


def test_expired_reference_never_becomes_an_authoritative_citation(api,monkeypatch):
    from admitproof_global.research import api as research_api
    monkeypatch.setattr(research_api,"get_public_snapshot",lambda sid:None)
    h,s=new(api);ref={"university_id":UJS,"snapshot_id":"s_"+"1"*32}
    assert save(api,h,s,research=[{**ref,"source_url":"https://example.invalid"}]).status_code==422
    assert save(api,h,s,research=[ref]).status_code==200
    r=api.get("/v3/workspace/plan",headers=h).json()["universities"][0]["research_sources"][0]
    assert r["status"]=="unavailable" and r["url"] is None and r["checked_at"] is None


def test_empty_profile_does_not_require_a_working_catalog_or_leak_signup_fields(api,monkeypatch,tmp_path):
    monkeypatch.setenv("ADMITPROOF_GLOBAL_CATALOG",str(tmp_path/"missing.sqlite"))
    h,s=new(api)
    w=save(api,h,s,profile={"education_country":"KG","degree":"phd"})
    assert w.status_code==200 and w.json()["profile"]["degree"]=="phd"
    assert api.get("/v3/workspace/plan",headers=h).json()["universities"]==[]
    assert api.get("/v3/workspace/export",headers=h).status_code==200
    assert save(api,h,w.json(),saved=[UJS]).status_code==503
    other=api.post("/v3/workspace",json={"email":"synthetic@example.invalid"})
    assert other.status_code==422 and "synthetic@example" not in other.text
