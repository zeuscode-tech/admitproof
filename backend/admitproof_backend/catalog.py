"""Compile a versioned reviewer-authored catalog; runtime is read-only, with no networking."""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, os, re, sqlite3, tempfile
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote, urlsplit
from .models import SCOPE
from .observations import load_observations,metadata

KINDS = {
    "ielts_overall_min", "ielts_component_min", "csca_subject_required",
    "csca_score_min", "diploma_accepted", "diploma_required",
    "tuition", "proof_of_funds", "application_fee", "document_required",
    "deadline", "scholarship", "program_offered","scholarship_amount","age_limit","alternative_language_route","graduation_requirement","prior_academic_threshold"
}
VALUE_MULTI = {"document_required","diploma_accepted","diploma_required","csca_subject_required","scholarship"}
MONEY = {"tuition","proof_of_funds","application_fee"}
ID = re.compile(r"[a-z0-9][a-z0-9_.-]{0,95}")

def canon(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)

def _ident(value):
    if not isinstance(value,str) or not ID.fullmatch(value):
        raise ValueError("Invalid id")
    return value

def _url(url, hosts):
    u=urlsplit(url)
    if u.scheme!="https" or u.hostname not in hosts or u.username or u.password or u.port not in (None,443):
        raise ValueError(f"Nonapproved official source origin: {u.hostname}")
    return url

def _decimal(value,high=None):
    n=Decimal(str(value))
    if not n.is_finite() or n<0 or high is not None and n>high:
        raise ValueError("Invalid numeric fact")
    return n

OFFICIAL = {
    "ujs-cst":{"oec.ujs.edu.cn","phy.ujs.edu.cn"}, "nwpu-cst":{"studyat.nwpu.edu.cn"},
    "jnu-cst":{"zsb.jnu.edu.cn"}, "buaa-cst":{"is.buaa.edu.cn"},
    "sjtu-gc-cst":{"global.sjtu.edu.cn","gc.sjtu.edu.cn"},
}

def _prepare(c):
    """Normalizer is intentionally narrow. Only this reviewed edition + exact origins are accepted."""
    if c.get("fixture"): return c
    sources={s["id"]:s for s in c["sources"]}
    for p in c["programs"]:
        p["official_hosts"]=sorted(OFFICIAL[p["id"]])
        if p["url"]!=sources[p["source_id"]]["url"]:raise ValueError("Program source registry mismatch")
    for e in c["evidence"]:
        s=sources[e["source_id"]]
        if e["source_url"]!=s["url"]:raise ValueError("Evidence registry mismatch")
        e["source_title"]=s["title"];e["publisher"]=s["publisher"]
        e["additional_sources"]=[{"id":i,"title":sources[i]["title"],"source_url":sources[i]["url"]} for i in e.get("additional_source_ids",[])]
        status=e["status"]
        if status not in ("verified","conflicting","unknown_for_intake","not_stated_in_reviewed_sources"):raise ValueError("Unsupported review status")
        e["applicability"]="direct" if status in ("verified","conflicting") else "context_only"
        # Normalize machine-friendly attributes while retaining the source's original measurements.
        if e.get("conflict_id"):e["conflict_group"]=e["conflict_id"]
        if e.get("is_provisional"):e["estimated"]=True
        if e["id"] in ("nwpu.ielts","nwpu.components"):e["ielts_type"]="academic"
    return c

def _validate_catalog(c):
    required=("catalog_version","programs","evidence")
    if not isinstance(c,dict) or any(k not in c for k in required): raise ValueError("Invalid catalog")
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}",str(c["catalog_version"])): raise ValueError("Invalid version")
    if not isinstance(c["programs"],list) or not 1<=len(c["programs"])<=5: raise ValueError("Expected 1–5 program records")
    if not isinstance(c["evidence"],list) or len(c["evidence"])>1000:raise ValueError("Expected <=1000 evidence records")
    programs={}
    evid=set()
    for p in c["programs"]:
        pid=_ident(p["id"])
        if pid in programs: raise ValueError("Duplicate program")
        if p["cycle"]!=2027 or p.get("level") not in ("bachelor","undergraduate") or p.get("language") not in ("en","English"): raise ValueError("Unsupported comparison scope")
        if p.get("status") not in ("verified","candidate"):raise ValueError("Missing program verification status")
        if not p.get("university") or not p.get("name"):raise ValueError("Incomplete program")
        hosts=p.get("official_hosts") or []
        if not hosts or any(not isinstance(h,str) or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}",h) or h.endswith((".local",".localhost",".internal")) for h in hosts):raise ValueError("Expected explicitly reviewed exact official hosts per program")
        if p.get("url"): _url(p["url"],hosts)
        programs[pid]=p
    for e in c["evidence"]:
        eid=_ident(e["id"])
        if eid in evid:raise ValueError("Duplicate evidence")
        evid.add(eid)
        p=programs[e["program_id"]]
        _url(e["source_url"],p["official_hosts"])
        if e["kind"] not in KINDS or not e.get("locator") or not e.get("excerpt"):raise ValueError("Missing kind/locator/excerpt")
        if not isinstance(e.get("cycle"),int) or not 2000<=e["cycle"]<=2099:raise ValueError("Retain actual intake year")
        if date.fromisoformat(e["checked_at"])>date.today():raise ValueError("Review date is in the future")
        if e.get("applicability") not in ("direct","context_only"):raise ValueError("Signed-off scope required: direct or context_only")
        if e.get("qualifiers") is not None and not (isinstance(e["qualifiers"],list) and all(isinstance(x,str) for x in e["qualifiers"])):raise ValueError("Invalid qualifiers")
        if e["applicability"]=="context_only": continue  # retained only as qualified context; never compared.
        if e.get("value") is None or isinstance(e.get("value"),(bool,list,dict)) and e["kind"]!="program_offered":raise ValueError("Expected typed canonical scalar value")
        if e["kind"]=="program_offered" and not isinstance(e["value"],bool):raise ValueError("Expected bool program_offered")
        if e["kind"] in MONEY:
            _decimal(e["value"])
            if not re.fullmatch("[A-Z]{3}",e.get("currency","")) or not e.get("period"):raise ValueError("Money needs ISO currency and explicit time basis")
        if e["kind"].startswith("ielts_"):
            v=_decimal(e["value"],9)
            if v*2!=(v*2).to_integral_value():raise ValueError("Invalid IELTS band")
        if e["kind"]=="ielts_component_min" and e.get("unit") not in ("reading","speaking","listening","writing","each") and set(e.get("applies_to",[]))!={"reading","listening","writing","speaking"}:raise ValueError("Expected IELTS component unit")
        if e["kind"]=="csca_score_min":
            _decimal(e["value"],100)
            if not e.get("unit"): raise ValueError("Missing CSCA subject")
    return c

SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE meta (k TEXT PRIMARY KEY,v TEXT NOT NULL);
CREATE TABLE program (id TEXT PRIMARY KEY,data TEXT NOT NULL);
CREATE TABLE evidence (id TEXT PRIMARY KEY,program_id TEXT NOT NULL REFERENCES program(id),kind TEXT NOT NULL,cycle INT NOT NULL,applicability TEXT NOT NULL,data TEXT NOT NULL);
CREATE INDEX by_scope ON evidence(program_id,kind,cycle,applicability);
"""
def compile_catalog(seed,output):
    data=Path(seed).read_bytes()
    c=_validate_catalog(_prepare(json.loads(data)))
    target=Path(output);target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".catalog-",dir=target.parent,delete=False) as f: tmp=Path(f.name)
    try:
        with closing(sqlite3.connect(tmp)) as db:
            db.executescript(SCHEMA)
            db.executemany("INSERT INTO meta VALUES(?,?)", [("catalog_version",str(c["catalog_version"])),("scope",SCOPE),("sources",canon(c.get("sources",[]))),("issues",canon(c.get("source_issues",[]))),("limitations",canon(c.get("limitations",[]))),("fixture",str(c.get("fixture",False)).lower()),("sha256",hashlib.sha256(data).hexdigest())])
            for p in c["programs"]:
                db.execute("INSERT INTO program VALUES(?,?)",(p["id"],canon(p)))
            for e0 in c["evidence"]:
                e=dict(e0)
                e["excerpt_sha256"]=hashlib.sha256(e["excerpt"].encode()).hexdigest()
                db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?)",(e["id"],e["program_id"],e["kind"],e["cycle"],e["applicability"],canon(e)))
            db.commit()
        os.replace(tmp,target)
    finally:
        if tmp.exists():tmp.unlink()

class Catalog:
    def __init__(self,path):
        self.db=sqlite3.connect("file:"+quote(str(Path(path).resolve()),safe="/")+"?mode=ro&immutable=1",uri=True)
        self.db.execute("PRAGMA query_only=ON")
        self.meta=dict(self.db.execute("SELECT k,v FROM meta"))
        if self.meta["fixture"]=="true" and os.getenv("ADMITPROOF_ALLOW_FIXTURE")!="1":
            self.close()
            raise ValueError("Synthetic catalog cannot be served in reviewed mode")
        self.source_registry={s["id"]:s for s in json.loads(self.meta.get("sources","[]"))}
        self.observations=load_observations(self.meta,self.source_registry)
    def source_observation(self,sid,url):
        return metadata(sid,url,self.source_registry.get(sid,{}),self.observations)
    def sources(self):
        return [dict(s,source_observation=self.source_observation(s["id"],s["url"])) for s in self.source_registry.values()]
    def observation_summary(self):
        rows=[s["source_observation"] for s in self.sources()]
        return dict(total=len(rows),attempted=sum(r["observed_at_utc"] is not None and not r["is_fixture"] for r in rows),accessible=sum(r["access_status"]=="accessible_matching_format" and not r["is_fixture"] for r in rows),not_verified=sum(r["access_status"]=="not_verified" and not r["is_fixture"] for r in rows),not_checked=sum(r["access_status"]=="not_checked" for r in rows),synthetic_test_observations=sum(r["is_fixture"] for r in rows),last_operator_observation_at_utc=max((r["observed_at_utc"] for r in rows if r["observed_at_utc"] and not r["is_fixture"]),default=None),factual_freshness="not_assessed",requires_human_review=True)
    def project(self,e):
        e["source_observation"]=self.source_observation(e.get("source_id"),e["source_url"])
        for s in e.get("additional_sources",[]):
            s["source_observation"]=self.source_observation(s["id"],s["source_url"])
        return e
    def close(self):self.db.close()
    def programs(self):
        return [json.loads(x[0]) for x in self.db.execute("SELECT data FROM program ORDER BY id")]
    def evidence(self,eid):
        r=self.db.execute("SELECT data FROM evidence WHERE id=?",(eid,)).fetchone()
        return self.project(json.loads(r[0])) if r else None
    def rows(self,pid,kind,cycle=None):
        if cycle is None:
            q,p="SELECT data FROM evidence WHERE program_id=? AND kind=? ORDER BY id",(pid,kind)
        else:
            q,p="SELECT data FROM evidence WHERE program_id=? AND kind=? AND cycle=? AND applicability='direct' ORDER BY id",(pid,kind,cycle)
        return [self.project(json.loads(x[0])) for x in self.db.execute(q,p)]
    def __enter__(self):return self
    def __exit__(self,*a):self.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",required=True);ap.add_argument("--output",required=True)
    a=ap.parse_args();compile_catalog(a.seed,a.output)
