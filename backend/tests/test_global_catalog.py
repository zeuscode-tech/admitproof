"""Global tests use clearly synthetic ranking ordinals; exact real import is an independent gate."""
from __future__ import annotations
import copy,datetime,json,sqlite3
from pathlib import Path
from typing import Any
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from admitproof_global.catalog import GlobalCatalog,compile_catalog,validate_catalog,CatalogInvalid,CatalogUnavailable
from admitproof_global.profile import ApplicantProfile,legacy_profile
from admitproof_global.recommendations import match_catalog
from admitproof_backend.catalog import compile_catalog as compile_legacy
from admitproof_backend.version import implementation_sha256
BASE=Path(__file__).resolve().parents[1]
UJS="ror:03jc41j30";ETH="ror:05a28rw58";OX="ror:052gg0110";MIT="ror:042nb2s44";EMPTY="fixture:unknown";SUP="fixture:extra"

@pytest.fixture(scope="module")
def seed_doc():
    # Only test ordinals/coordinates; never passed off as the actual ranking.
    rows=[
        (UJS,"Jiangsu University","CN","China","https://ujs.edu.cn",["江苏大学"]),
        (ETH,"ETH Zürich","CH","Switzerland","https://ethz.ch",["Eidgenössische Technische Hochschule Zürich"]),
        (OX,"University of Oxford","GB","United Kingdom","https://ox.ac.uk",[]),
        (MIT,"Massachusetts Institute of Technology","US","United States","https://mit.edu",["MIT"]),
        (EMPTY,"Fixture Unknown Institute","ES","Spain",None,["Instituto ficticio"]),
    ]
    def row(r,idx):
        i,n,c,cn,site,aliases=r
        return dict(id=i,name=n,country_code=c,country_name=cn,rank=idx,ranking_value=100-idx,official_url=site,website_status="fixture" if site else "not_available",aliases=aliases,latitude=None,longitude=None)
    data={"schema_version":1,"fixture":True,"ranking":{"edition":"UNIT-TEST synthetic ordinals","source_url":"https://example.org/ranking","license":"CC0-1.0","license_url":"https://creativecommons.org/publicdomain/zero/1.0/","indicator":"P","period":"unit-test","counting":"test","observed_at_utc":"2026-12-24T01:00:00Z"},"universities":[row(r,i) for i,r in enumerate(rows,1)],"country_supplement":[row((SUP,"Fixture Supplement","NP","Nepal",None,[]),8)]}
    return data
@pytest.fixture(scope="module")
def db(tmp_path_factory,seed_doc):
    d=tmp_path_factory.mktemp("global-catalog");p=d/"seed.json";target=d/"global.sqlite3"
    p.write_text(json.dumps(seed_doc,ensure_ascii=False))
    status=compile_catalog(p,target,allow_fixture=True)
    assert status["total"]==5 and status["supplementary_total"]==1
    assert compile_catalog(p,target,allow_fixture=True)["status"]=="unchanged"
    return target
@pytest.fixture(scope="module")
def legacy_db(tmp_path_factory):
    d=tmp_path_factory.mktemp("legacy-v3");path=d/"catalog.sqlite3"
    compile_legacy(BASE/"data/catalog.json",path);return path
@pytest.fixture
def api(db,legacy_db,monkeypatch):
    monkeypatch.setenv("ADMITPROOF_GLOBAL_CATALOG",str(db));monkeypatch.setenv("ADMITPROOF_ALLOW_GLOBAL_FIXTURE","1")
    monkeypatch.setenv("ADMITPROOF_CATALOG",str(legacy_db))
    from admitproof_global.main import app
    with TestClient(app) as client:yield client

def test_legacy_fingerprint_unchanged():
    assert implementation_sha256()=="b486904e4463b3fe5f572d4b1d7b3ceee16cf1a6c7e92cd7c33dd885d4640e5d"

def test_fixture_never_served_implicitly(db):
    with pytest.raises(CatalogUnavailable):GlobalCatalog(db)
    with GlobalCatalog(db,allow_fixture=True) as cat:
        with pytest.raises(sqlite3.OperationalError):cat.db.execute("DELETE FROM universities")
        s=cat.summary();assert s["total"]==5 and s["indexed_total"]==6 and s["supplementary_total"]==1 and s["is_fixture"]
        assert len(s["countries"])==6
        assert len(cat.verified_programs())==5
        assert cat.programs(EMPTY)==[] and cat.university(EMPTY)["status"]=="indexed"

@pytest.mark.parametrize("mutation",["duplicate_id","duplicate_rank","bad_url","false_license","country_collision","mislinked_program","malformed_coordinate"])
def test_import_rejects_invalid_source(tmp_path,seed_doc,mutation):
    x=copy.deepcopy(seed_doc)
    if mutation=="duplicate_id":x["universities"][1]["id"]=x["universities"][0]["id"]
    if mutation=="duplicate_rank":x["universities"][1]["rank"]=1
    if mutation=="bad_url":x["universities"][0]["official_url"]="https://127.0.0.1/admin"
    if mutation=="false_license":x["ranking"]["license"]="all rights reserved"
    if mutation=="country_collision":x["country_supplement"][0]["country_code"]="CN";x["country_supplement"][0]["country_name"]="China"
    if mutation=="mislinked_program":x["universities"][0]["verified_program_ids"]=["sjtu-gc-cst"]
    if mutation=="malformed_coordinate":x["universities"][0]["latitude"]=91;x["universities"][0]["longitude"]=0
    p=tmp_path/"seed.json";p.write_text(json.dumps(x))
    with pytest.raises(CatalogInvalid):compile_catalog(p,tmp_path/"bad.sqlite3",allow_fixture=True)

def test_import_refuses_short_real_catalog(seed_doc):
    x=copy.deepcopy(seed_doc);x["fixture"]=False
    with pytest.raises(CatalogInvalid):validate_catalog(x)

def test_pagination_primary_and_supplement(api):
    a=api.get("/v3/universities?page=1&page_size=2").json();b=api.get("/v3/universities?page=2&page_size=2").json()
    assert a["total"]==b["total"]==5 and a["has_next"] and set(u["id"] for u in a["items"]).isdisjoint(u["id"] for u in b["items"])
    c=api.get("/v3/universities?country=NP").json()
    assert c["total"]==1 and c["items"][0]["is_supplementary"]
    assert api.get("/v3/universities?include_supplementary=true").json()["total"]==6

@pytest.mark.parametrize("query,expected",[("Zurich",ETH),("Zürich",ETH),("江苏大学",UJS),("MIT",MIT),("instituto ficticio",EMPTY)])
def test_multilingual_search(api,query,expected):
    r=api.get("/v3/universities",params={"q":query}).json()
    assert expected in {u["id"] for u in r["items"]}

def test_literal_search_and_rank_bounds(api):
    assert api.get("/v3/universities",params={"q":"%' OR 1=1 --"}).json()["total"]==0
    assert api.get("/v3/universities?rank_min=4&rank_max=2").status_code==422
    assert api.get("/v3/universities?page_size=101").status_code==422
    assert api.get("/v3/universities?rank_min=8&include_supplementary=true").json()["total"]==1

def test_documented_program_filters_do_not_imply_coverage(api):
    d=api.get(f"/v3/universities/{OX}").json()
    assert d["research_status"]=="partially_researched"
    assert all(p["verification_status"]=="partially_researched" for p in d["programs"])
    assert len(d["programs"])==3 and d["evidence"]
    masters=api.get("/v3/universities?degree=master&discipline=computer_science").json()
    assert {r["id"] for r in masters["items"]}=={OX}
    phds=api.get("/v3/universities?degree=phd").json()
    assert {r["id"] for r in phds["items"]}=={MIT}
    unknown=api.get(f"/v3/universities/{EMPTY}").json()
    assert unknown["programs"]==[] and unknown["research_gaps"]

def test_budget_filter_only_exact_known_annual_tuition(api):
    matches=api.get("/v3/universities?budget_max=20000&budget_currency=CNY").json()
    assert {r["id"] for r in matches["items"]}=={UJS}
    assert api.get("/v3/universities?budget_max=19999.99&budget_currency=CNY").json()["total"]==0
    assert api.get("/v3/universities?budget_max=20000&budget_currency=USD").json()["total"]==0
    assert api.get("/v3/universities?budget_max=20000").status_code==422

def test_explicit_scope_and_partial_recommendations(api):
    profile={"degree":"master","discipline":"computer_science","intake":"2027-autumn","target_countries":["GB"],"budget":{"amount":"40000","currency":"GBP"}}
    j=api.post("/v3/recommend",json={"profile":profile,"limit":3}).json()
    assert j["results"][0]["university"]["id"]==OX
    assert j["results"][0]["eligibility"]=="insufficient_evidence" and j["results"][0]["legacy_checks"] is None
    assert all(r["discretionary_admission"]=="not_determined" and r["admission_probability"] is None for r in j["results"])
    j=api.post("/v3/compare",json={"profile":profile,"university_ids":[OX,EMPTY]}).json()
    assert [r["university"]["id"] for r in j["results"]]==[OX,EMPTY]
    assert j["results"][1]["index_only"] and j["results"][1]["eligibility"]=="insufficient_evidence"

def test_exact_legacy_verification_reused(api):
    p={"degree":"bachelor","discipline":"computer_science","intake":"2027-autumn","exam_results":[{"exam":"IELTS","score":6,"test_type":"academic"},{"exam":"CSCA","subjects":["mathematics"]}],"budget":{"amount":"19999","currency":"CNY"},"educational_background":"vocational_college","education_country":"KG"}
    r=api.post("/v3/compare",json={"profile":p,"university_ids":[UJS,EMPTY]})
    assert r.status_code==200,r.text
    a,b=r.json()["results"]
    assert a["eligibility"]=="unmet_requirements" and a["legacy_checks"]["facets"]["ielts"]["overall"]=="not_met"
    assert a["programs"][0]["tuition"]["value"]==20000 and a["programs"][0]["financial_evidence"]["value"]==5000
    assert "annual_tuition_budget" in a["preference_match"]["unmet"]
    assert a["programs"][0]["tuition"]["currency"]!=a["programs"][0]["financial_evidence"]["currency"]
    assert b["eligibility"]=="insufficient_evidence" and not b["programs"] and b["legacy_checks"] is None

def test_profile_validation_and_private_errors(api):
    bad={"profile":{"residence_country":"KG","applicant_email":"private-v3-check@example.invalid","exam_results":[{"exam":"IELTS","score":9,"components":{"reading":6,"writing":6,"speaking":6,"listening":6}}]},"limit":2}
    r=api.post("/v3/recommend",json=bad)
    assert r.status_code==422 and "private-v3-check" not in r.text and "applicant_email" not in r.text and r.headers["cache-control"]=="no-store"
    with pytest.raises(ValidationError):ApplicantProfile.model_validate({"exam_results":[{"exam":"CSCA","subject_scores":{"mathematics":80},"subjects":["physics"]}]})
    with pytest.raises(ValidationError):ApplicantProfile.model_validate({"grades":[{"label":"Grade","score":6,"scale":5}]})

def test_v3_request_size_and_cross_site(api):
    assert api.post("/v3/recommend",content=b' '*100000,headers={"Content-Type":"application/json"}).status_code==413
    assert api.post("/v3/recommend",json={},headers={"Sec-Fetch-Site":"cross-site"}).status_code==403
    assert api.post("/v3/compare",json={"university_ids":[UJS,"fixture:missing"]}).status_code==404
    assert api.get("/v3/universities/fixture:missing").status_code==404

def test_stream_bound_even_without_content_length():
    import asyncio
    from admitproof_global.security import V3Safety,BODY_LIMIT
    called=[];sent=[]
    async def underlying(scope,receive,send):called.append(True)
    msgs=iter([{"type":"http.request","body":b"x"*(BODY_LIMIT//2),"more_body":True},{"type":"http.request","body":b"x"*(BODY_LIMIT//2+1),"more_body":False}])
    async def receive():return next(msgs)
    async def send(m):sent.append(m)
    asyncio.run(V3Safety(underlying)({"type":"http","path":"/v3/recommend","method":"POST","headers":[],"client":("127.0.0.1",0)},receive,send))
    assert not called and sent[0]["status"]==413

def test_rate_limit_capped_token_window(monkeypatch):
    from admitproof_global.security import V3Safety
    import admitproof_global.security as sec
    monkeypatch.setattr(sec,"WRITE_LIMIT",2)
    x=V3Safety(None);scope={"client":("127.0.0.1",1)}
    assert x.allowed(scope,True) and x.allowed(scope,True) and not x.allowed(scope,True)
    assert x.allowed({"client":("127.0.0.2",1)},True)

def test_known_program_unknown_intake_is_not_full_scope_match(api):
    profile={"degree":"phd","discipline":"computer_science","intake":"2027-autumn","budget":{"amount":"100000","currency":"USD"}}
    j=api.post("/v3/compare",json={"profile":profile,"university_ids":[MIT,EMPTY]}).json()["results"][0]
    assert set(j["preference_match"]["matched"])=={"degree","discipline"}
    assert set(j["preference_match"]["unknown"])>={"intake","annual_tuition_budget"} and j["eligibility"]=="insufficient_evidence"
    assert all("intake remains unconfirmed" in r["message"] for r in j["reasons"] if r["field"] in ("degree","discipline"))
    assert j["legacy_checks"] is None
