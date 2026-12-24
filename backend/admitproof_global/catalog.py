"""Read-only, versioned ranking index + exact legacy evidence projections.

Ranking is a discovery index of research output, not teaching quality/admission probability.
No official program rows are created from a ranking record or its disciplinary research output.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,sqlite3,tempfile,unicodedata
from pathlib import Path
from typing import Any
from datetime import datetime
from urllib.parse import quote,urlsplit
from decimal import Decimal,InvalidOperation
from .profile import DEGREES,DISCIPLINES,DISCIPLINE_LABEL

ROOT=Path(__file__).resolve().parent.parent
SEED=ROOT/"data/global-universities.json"
LEGACY=ROOT/"data/catalog.json"
DB=ROOT/"data/global-catalog.sqlite3"
CONTEXT=ROOT/"data/global-research-seeds.json"
LEGACY_SHA="99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38"
APPROVED_ARTIFACTS={"cwts-2026-universities.json":"af605368ce30a46ae796b2c2d49a5dbb8bab5fc03d0446d1edc100301bf25349","cwts-visible-top1000.txt":"243e48bde0137339129b700f6c82fc2e0c0be0399990c5fc18ad8fbdc38ba94a","cwts-visible-country-supplement.txt":"a066eadfe3f97a557b6106d96990aefb271a307fb36bba23be7344b21915a06b","ror-v2.15-subset.json":"550abcf3026c62571cb890f31a4b2487a4f8bd77d98ef597ee5b699a73149158"}
ID_RE=re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9:_.-]{0,119}$")
DOMAINS={"ujs-cst":"ujs.edu.cn","nwpu-cst":"nwpu.edu.cn","jnu-cst":"jnu.edu.cn","buaa-cst":"buaa.edu.cn","sjtu-gc-cst":"sjtu.edu.cn"}
STATUSES=("indexed","partially_researched","verified_programs")
class CatalogUnavailable(RuntimeError):pass
class CatalogInvalid(ValueError):pass
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def sha(data:bytes):return hashlib.sha256(data).hexdigest()
def norm(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",s or "").casefold() if not unicodedata.combining(c)).split())
def id_valid(s):return isinstance(s,str) and bool(ID_RE.fullmatch(s))
def safe_http(url,*,required=False):
    if url is None and not required:return None
    if not isinstance(url,str) or len(url)>2000 or any(c.isspace() or ord(c)<32 for c in url):raise CatalogInvalid("Unsafe or missing source URL")
    try:
        p=urlsplit(url);host=p.hostname
        if p.scheme not in ("https","http") or not host or p.username or p.password or p.port not in (None,443,80) or "\\" in url or "." not in host or host.endswith((".localhost",".local",".internal")) or host=="localhost":raise CatalogInvalid("Unsafe source URL")
        import ipaddress
        try:ipaddress.ip_address(host)
        except ValueError:pass
        else:raise CatalogInvalid("IP-literal source URL not allowed")
    except (ValueError,UnicodeError) as ex:raise CatalogInvalid("Unsafe source URL") from ex
    return url
def finite_numeric(v):
    try:n=Decimal(str(v))
    except (InvalidOperation,ValueError,TypeError) as ex:raise CatalogInvalid("Invalid ranking measure") from ex
    if not n.is_finite() or n<0:raise CatalogInvalid("Invalid ranking measure")
    return n
def source_metadata(raw):
    if not isinstance(raw,dict):raise CatalogInvalid("Ranking metadata missing")
    for k in ("edition","source_url","license","license_url","indicator","period","counting","observed_at_utc"):
        if not raw.get(k):raise CatalogInvalid(f"Ranking metadata missing {k}")
    safe_http(raw["source_url"],required=True);safe_http(raw["license_url"],required=True)
    if raw.get("methodology_url"):safe_http(raw["methodology_url"],required=True)
    if not re.search(r"\bCC0(?:[- ]?1\.0)?\b",str(raw["license"]),re.I):raise CatalogInvalid("Unapproved ranking-data license; require documented reusable ranking data")
    try:
        t=datetime.fromisoformat(str(raw["observed_at_utc"]).replace("Z","+00:00"))
        if t.tzinfo is None:raise ValueError()
    except ValueError as ex:raise CatalogInvalid("Ranking observation time requires timezone") from ex
    return raw

def validate_catalog(seed,*,allow_fixture=False):
    if not isinstance(seed,dict) or seed.get("schema_version")!=1:raise CatalogInvalid("Unknown global catalog schema")
    fixture=seed.get("fixture") is True
    if fixture and not allow_fixture:raise CatalogInvalid("Synthetic catalogs require explicit test-only opt in")
    ranking=source_metadata(seed.get("ranking"))
    rows=seed.get("universities")
    if not isinstance(rows,list) or (not fixture and len(rows)!=1000) or len(rows)>1000 or not rows:raise CatalogInvalid("Expected exactly 1,000 real ranking rows (smaller only for explicit fixtures)")
    supplements=seed.get("country_supplement",[])
    if not isinstance(supplements,list) or len(supplements)>250:raise CatalogInvalid("Invalid country coverage supplement")
    primary_count=len(rows)
    records=[(row,False) for row in rows]+[(row,True) for row in supplements]
    used=set();ranks=set();identities=set();country_names={}
    validated=[]
    for raw,supplementary in records:
        if not isinstance(raw,dict):raise CatalogInvalid("Invalid university record")
        u=dict(raw);u["is_supplementary"]=supplementary
        if not id_valid(u.get("id")) or u["id"] in used:raise CatalogInvalid("Invalid or duplicate stable university ID")
        used.add(u["id"])
        if type(u.get("rank")) is not int or u["rank"] in ranks or (supplementary and not primary_count<u["rank"]<=100000) or (not supplementary and not 1<=u["rank"]<=primary_count):raise CatalogInvalid("Duplicate or invalid derived rank")
        ranks.add(u["rank"])
        name=u.get("name")
        if not isinstance(name,str) or not name.strip() or len(name)>300:raise CatalogInvalid("Invalid university name")
        country=u.get("country_code");cn=u.get("country_name")
        if not isinstance(country,str) or not re.fullmatch(r"[A-Z]{2}",country) or not isinstance(cn,str) or not cn.strip():raise CatalogInvalid("Invalid country metadata")
        if country in country_names and country_names[country]!=cn:raise CatalogInvalid("Conflicting country label")
        country_names[country]=cn
        ident=u.get("ror_id")
        if ident:
            if not isinstance(ident,str) or len(ident)>120 or ident in identities:raise CatalogInvalid("Duplicate registry identity")
            identities.add(ident)
        aliases=u.get("aliases") or []
        if not isinstance(aliases,list) or len(aliases)>200 or any(not isinstance(a,str) or not a.strip() or len(a)>400 for a in aliases):raise CatalogInvalid("Invalid aliases")
        u["aliases"]=list(dict.fromkeys(aliases))
        u["official_url"]=safe_http(u.get("official_url"))
        if u.get("website_source_url"):safe_http(u["website_source_url"],required=True)
        if u["official_url"] and not u.get("website_status"):raise CatalogInvalid("Website provenance status required")
        if not u["official_url"]:u["website_status"]=u.get("website_status") or "not_available"
        lat=u.get("latitude");lng=u.get("longitude")
        if (lat is None)!=(lng is None):raise CatalogInvalid("Coordinates must be complete or absent")
        if lat is not None:
            try:la=float(lat);lo=float(lng)
            except (TypeError,ValueError):raise CatalogInvalid("Invalid coordinates")
            if not -90<=la<=90 or not -180<=lo<=180:raise CatalogInvalid("Invalid coordinates")
            u["latitude"]=la;u["longitude"]=lo
        else:u["latitude"]=None;u["longitude"]=None
        ids=u.get("verified_program_ids") or []
        if not isinstance(ids,list) or len(ids)!=len(set(ids)) or any(i not in DOMAINS for i in ids):raise CatalogInvalid("Unknown linked official evidence program")
        u["verified_program_ids"]=ids
        # Ranking value must correspond to the claimed metric. Do not invent ties or missing values.
        if u.get("ranking_value") is None:raise CatalogInvalid("Ranking measure missing")
        finite_numeric(u["ranking_value"])
        u["research_status"]="indexed"  # later derived exclusively from reviewed program mapping
        u["status"]="indexed"
        validated.append(u)
    if len({u["country_code"] for u in validated if u["is_supplementary"]})!=len(supplements) or {u["country_code"] for u in validated if u["is_supplementary"]}&{u["country_code"] for u in validated if not u["is_supplementary"]}:raise CatalogInvalid("Supplement must cover distinct territories missing from the top ranking")
    ordered=sorted(validated,key=lambda u:u["rank"])
    if any(finite_numeric(a["ranking_value"])<finite_numeric(b["ranking_value"]) for a,b in zip(ordered,ordered[1:])):raise CatalogInvalid("Ordinal must reflect descending declared research-output measure")
    return ranking,ordered

def verify_source_artifacts(seed,seed_path):
    """Production release gate: reproduce the exact seed using pinned local publisher artifacts.
    Source review is required to change artifacts; missing bytes never become synthetic metadata.
    The shared ingestion script is repo-local, stdlib-only, and does not use network.
    """
    if seed.get("fixture") is True:return
    source_dir=Path(seed_path).resolve().parent/"global-sources"
    ingestor=ROOT.parent/"tools/global-catalogue/ingest.py"
    import importlib.util
    try:
        for name,want in APPROVED_ARTIFACTS.items():
            if sha((source_dir/name).read_bytes())!=want:raise CatalogInvalid("Approved ranking source artifact changed: "+name)
        workbook=source_dir/"cwts-2026-universities.xlsx"
        if workbook.exists() and sha(workbook.read_bytes())!="7a849143d8c24f58ecdfe0562cc521c0e81b7297a11679a6719f24930ef7bed9":raise CatalogInvalid("Optional original workbook changed")
        spec=importlib.util.spec_from_file_location("_admitproof_global_reviewed_ingest",ingestor)
        if not spec or not spec.loader:raise CatalogInvalid("Approved local ranking ingestion is missing")
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(prefix="admitproof-ranking-replay-") as tmp:
            actual=module.build(source=source_dir,output=Path(tmp)/"replayed.json")
            if canon(actual)!=canon(seed):raise CatalogInvalid("Ranking seed differs from reproducible approved source ingestion")
    except (OSError,ValueError,KeyError,ImportError) as exc:
        if isinstance(exc,CatalogInvalid):raise
        raise CatalogInvalid("Ranking source reproduction failed") from exc

def load_legacy(path=LEGACY):
    raw=Path(path).read_bytes()
    if sha(raw)!=LEGACY_SHA:raise CatalogInvalid("Legacy reviewed catalog is not the accepted source SHA")
    return json.loads(raw)

def link_legacy(rows,legacy):
    programs={p["id"]:p for p in legacy["programs"]}
    linked={}
    for u in rows:
        exact_names={norm(u["name"]),*(norm(x) for x in u["aliases"])}
        host=urlsplit(u["official_url"]).hostname if u.get("official_url") else None
        matched=[]
        for pid,p in programs.items():
            if p.get("jurisdiction")!=u["country_code"]:continue
            domain=DOMAINS[pid];same_host=bool(host and (host==domain or host.endswith("."+domain)))
            same_name=norm(p["university"]) in exact_names
            explicit=pid in u["verified_program_ids"]
            # Explicit registry-to-program association must be consistent with the known institution.
            if explicit and not (same_host or same_name):raise CatalogInvalid("Program linked to an unrelated institution")
            if same_host or same_name and (not host or explicit):
                if pid in linked:raise CatalogInvalid("Ambiguous duplicated legacy program linkage")
                linked[pid]=u["id"];matched.append(pid)
        if set(u["verified_program_ids"])-set(matched):raise CatalogInvalid("Unresolved verified program linkage")
        u["verified_program_ids"]=matched;u["program_count"]=len(matched);u["verified_program_count"]=len(matched)
        if matched:u["status"]=u["research_status"]="verified_programs"
    return linked

def normalize_program(p,records,university_id):
    """Lossless fact roles from the original evidence, not ranking rows."""
    by={}
    for r in records:by.setdefault(r["kind"],[]).append(r)
    def details(r):
        return {**r,"evidence_ids":[r["id"]]}
    def money(kind):
        lst=by.get(kind,[])
        valid=[r for r in lst if r.get("status")=="verified" and r.get("value") is not None]
        if len(valid)!=1:return None
        r=valid[0]
        return {"value":r["value"],"amount":r["value"],"currency":r["currency"],"period":r["period"],"provisional":bool(r.get("is_provisional")),
                "strength":r.get("strength"),"derived":bool(r.get("value_is_derived")),"formula":r.get("formula"),"source_url":r["source_url"],"evidence_ids":[r["id"]]+r.get("backing_evidence_ids",[]),
                "statement_coverage_months":r.get("statement_coverage_months"),"allowed_documents":r.get("allowed_documents",[]),"scope_note":r.get("scope_note"),"status":r["status"]}
    return {"id":p["id"],"legacy_program_id":p["id"],"university_id":university_id,"university_name":p["university"],"name":p["name"],"degree":"bachelor","discipline":"computer_science",
            "language":p["language"],"intake":p["intake"],"cycle":p["cycle"],"status":"verified","verification_status":"verified","source_url":p["url"],"route":p.get("route"),
            "tuition":money("tuition"),"application_fee":money("application_fee"),"financial_evidence":money("proof_of_funds"),"living_expenses":None,
            "scholarships":[details(r) for r in by.get("scholarship",[])+by.get("scholarship_amount",[])],
            "deadlines":[details(r) for r in by.get("deadline",[])],"documents":[details(r) for r in by.get("document_required",[])],
            "requirements":[details(r) for k in ("ielts_overall_min","ielts_component_min","csca_subject_required","csca_score_min","diploma_accepted","diploma_required","prior_academic_threshold","age_limit","alternative_language_route") for r in by.get(k,[])],
            "evidence_ids":[e["id"] for e in records],"source_ids":sorted({r["source_id"] for r in records}),"admission_decision":"not_determined"}

DDL="""
PRAGMA foreign_keys=ON;
CREATE TABLE meta(key TEXT PRIMARY KEY,data TEXT NOT NULL);
CREATE TABLE universities(id TEXT PRIMARY KEY,rank INTEGER NOT NULL UNIQUE,name_key TEXT NOT NULL,country_code TEXT NOT NULL,country_key TEXT NOT NULL,search_key TEXT NOT NULL,status TEXT NOT NULL,supplementary INTEGER NOT NULL CHECK(supplementary IN (0,1)),data TEXT NOT NULL);
CREATE INDEX by_country_rank ON universities(country_code,rank,id);
CREATE INDEX by_name ON universities(name_key,id);
CREATE INDEX by_status ON universities(status,rank);
CREATE TABLE programs(id TEXT PRIMARY KEY,university_id TEXT REFERENCES universities(id),degree TEXT NOT NULL,discipline TEXT NOT NULL,intake TEXT,verification_status TEXT NOT NULL,data TEXT NOT NULL);
CREATE INDEX program_scope ON programs(university_id,degree,discipline,intake);
CREATE TABLE evidence(id TEXT PRIMARY KEY,program_id TEXT NOT NULL REFERENCES programs(id),data TEXT NOT NULL);
CREATE TABLE sources(id TEXT PRIMARY KEY,data TEXT NOT NULL);
"""
def compile_catalog(seed=SEED,output=DB,*,legacy_path=LEGACY,allow_fixture=False):
    source=Path(seed).read_bytes();doc=json.loads(source);ranking,rows=validate_catalog(doc,allow_fixture=allow_fixture)
    verify_source_artifacts(doc,seed)
    legacy=load_legacy(legacy_path);linked=link_legacy(rows,legacy);target=Path(output)
    context_records=[];context_sources={};context_hash=None
    if CONTEXT.exists():
        context_raw=CONTEXT.read_bytes();context_hash=sha(context_raw)
        context_seed=json.loads(context_raw)
        rows_by_id={u["id"]:u for u in rows}
        included=[u["university_id"] for u in context_seed["universities"] if u["university_id"] in rows_by_id]
        if included:
            from .workspace.context import programs_for,reviewed
            reviewed.cache_clear()
            for uid in included:
                u=rows_by_id[uid]
                contexts=programs_for(uid)
                for p0 in contexts:
                    p=dict(p0)
                    if p.get("university_id")!=uid or p.get("verification_status")!="partially_researched" or p.get("legacy_program_id") is not None or not id_valid(p.get("id")) or p["degree"] not in DEGREES or p["discipline"] not in DISCIPLINES:raise CatalogInvalid("Unreviewed contextual program linkage")
                    safe_http(p["source_url"],required=True)
                    facts=p.pop("evidence",[])
                    for fact in facts:
                        if fact["program_id"]!=p["id"] or fact["status"]=="verified":raise CatalogInvalid("Context promoted to verified fact")
                        safe_http(fact["source_url"],required=True)
                    for s in p.pop("sources",[]):
                        safe_http(s["url"],required=True)
                        if s["id"] in context_sources and s!=context_sources[s["id"]]:raise CatalogInvalid("Conflicting contextual source identifier")
                        context_sources[s["id"]]=s
                    if not facts:raise CatalogInvalid("Partial program lacks reviewed context")
                    if any(f["source_id"] not in context_sources or context_sources[f["source_id"]]["url"]!=f["source_url"] or not id_valid(f.get("id")) for f in facts):raise CatalogInvalid("Context citation source mismatch")
                    p["status"]="partially_researched";p["admission_decision"]="not_determined";p.setdefault("living_expenses",None)
                    p["requirements"]=[f for f in facts if f.get("kind") not in ("tuition","deadline","document")]
                    p["evidence_ids"]=[f["id"] for f in facts]
                    p["source_ids"]=sorted({f["source_id"] for f in facts})
                    context_records.append((p,facts))
                u["program_count"]+=len(contexts);u["partial_program_count"]=len(contexts)
                if contexts and u["status"]=="indexed":
                    u["status"]=u["research_status"]="partially_researched"
    # Invalidate a prior compiled DB when code, ranking bytes or contextual source projection changes.
    context_module=ROOT/"admitproof_global/workspace/context.py"
    context_code=context_module.read_bytes() if context_module.exists() else b""
    fingerprint=sha(source+b"\0"+LEGACY_SHA.encode()+b"\0"+Path(__file__).read_bytes()+b"\0"+(context_hash or "").encode()+b"\0"+context_code)
    prior={}
    if target.exists():
        try:
            with GlobalCatalog(target,allow_fixture=allow_fixture) as old:
                if old.meta["fingerprint"]==fingerprint:
                    return {"status":"unchanged","catalog_sha256":sha(source),"total":len(doc["universities"]),"supplementary_total":len(doc.get("country_supplement",[])),"linked_programs":len(linked)}
                prior={u["id"]:sha(canon(u).encode()) for u in old.all_universities()}
        except (CatalogUnavailable,sqlite3.Error,ValueError):pass
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".global-catalog-",dir=target.parent,delete=False) as fp:temp=Path(fp.name)
    try:
        with sqlite3.connect(temp) as db:
            db.executescript(DDL)
            meta={"schema_version":1,"fingerprint":fingerprint,"catalog_sha256":sha(source),"legacy_catalog_sha256":LEGACY_SHA,"ranking":ranking,
                  "coverage":doc.get("coverage",{}),"provenance":doc.get("provenance",{}),"fixture":doc.get("fixture") is True,"source_count":len(rows),"primary_count":len(doc["universities"]),"supplementary_count":len(doc.get("country_supplement",[])),"linked_programs":len(linked),"partial_program_count":len(context_records),"context_source_sha256":context_hash,"legacy_program_count":len(legacy["programs"])}
            db.executemany("INSERT INTO meta VALUES(?,?)",[(k,canon(v)) for k,v in meta.items()])
            for u in rows:
                search=norm(" ".join([u["name"],u["country_name"],u["country_code"],u["id"],*u["aliases"]]))
                db.execute("INSERT INTO universities VALUES(?,?,?,?,?,?,?,?,?)",(u["id"],u["rank"],norm(u["name"]),u["country_code"],norm(u["country_name"]),search,u["research_status"],int(u["is_supplementary"]),canon(u)))
            for p in legacy["programs"]:
                facts=[e for e in legacy["evidence"] if e["program_id"]==p["id"]]
                row=normalize_program(p,facts,linked.get(p["id"]))
                db.execute("INSERT INTO programs VALUES(?,?,?,?,?,?,?)",(row["id"],row["university_id"],row["degree"],row["discipline"],row["intake"],row["verification_status"],canon(row)))
                db.executemany("INSERT INTO evidence VALUES(?,?,?)",[(r["id"],p["id"],canon(r)) for r in facts])
            for p,facts in context_records:
                db.execute("INSERT INTO programs VALUES(?,?,?,?,?,?,?)",(p["id"],p["university_id"],p["degree"],p["discipline"],p.get("intake"),p["verification_status"],canon(p)))
                db.executemany("INSERT INTO evidence VALUES(?,?,?)",[(r["id"],p["id"],canon(r)) for r in facts])
            db.executemany("INSERT INTO sources VALUES(?,?)",[(s["id"],canon(s)) for s in legacy["sources"]]+[(i,canon(s)) for i,s in context_sources.items()]);db.commit()
            if db.execute("PRAGMA quick_check").fetchone()[0]!="ok" or db.execute("PRAGMA foreign_key_check").fetchone() is not None:raise CatalogInvalid("Global catalogue integrity check failed")
        db.close()
        os.replace(temp,target)
    finally:
        if temp.exists():temp.unlink()
    now={u["id"]:sha(canon(u).encode()) for u in rows}
    return {"status":"compiled","catalog_sha256":sha(source),"total":len(doc["universities"]),"supplementary_total":len(doc.get("country_supplement",[])),"linked_programs":len(linked),"added":len(set(now)-set(prior)),"removed":len(set(prior)-set(now)),"updated":sum(now[k]!=prior[k] for k in set(now)&set(prior))}

class GlobalCatalog:
    def __init__(self,path=DB,*,allow_fixture=False):
        self.path=Path(path).resolve()
        self.partial_overlay=set()
        try:
            self.db=sqlite3.connect("file:"+quote(str(self.path),safe="/")+"?mode=ro&immutable=1",uri=True)
            self.db.execute("PRAGMA query_only=ON")
            self.meta={k:json.loads(v) for k,v in self.db.execute("SELECT key,data FROM meta")}
            if self.meta["schema_version"]!=1 or self.meta["legacy_catalog_sha256"]!=LEGACY_SHA or self.meta["fixture"] and not allow_fixture:
                self.close();raise CatalogUnavailable("Global catalog is not approved for this mode")
            if self.db.execute("SELECT COUNT(*) FROM universities").fetchone()[0]!=self.meta["source_count"] or (not self.meta["fixture"] and self.meta["primary_count"]!=1000):
                self.close();raise CatalogUnavailable("Global catalog count mismatch")
        except (sqlite3.Error,ValueError,KeyError) as e:raise CatalogUnavailable("Global catalog unavailable; import an approved dataset first") from e
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def set_partial_overlay(self,ids):
        # Only actually observed and current research states may alter the presentation status;
        # never mutate the index or promote to verified.
        self.partial_overlay={i for i in ids if id_valid(i)} & {r[0] for r in self.db.execute("SELECT id FROM universities WHERE status='indexed'")}
    def _jsonrows(self,q,args=()):
        rows=[json.loads(r[0]) for r in self.db.execute(q,args)]
        for row in rows:
            if row.get("status")=="indexed" and row.get("id") in self.partial_overlay:
                row["status"]=row["research_status"]="partially_researched"
        return rows
    def university(self,id):
        u=self._jsonrows("SELECT data FROM universities WHERE id=?",(id,));return u[0] if u else None
    def university_ids(self):return {r[0] for r in self.db.execute("SELECT id FROM universities")}
    def all_universities(self):return self._jsonrows("SELECT data FROM universities ORDER BY rank,id")
    def programs(self,id):return self._jsonrows("SELECT data FROM programs WHERE university_id=? ORDER BY id",(id,))
    def verified_programs(self):return self._jsonrows("SELECT data FROM programs WHERE verification_status='verified' ORDER BY id")
    def all_programs(self):return self._jsonrows("SELECT data FROM programs ORDER BY id")
    def evidence(self,program_id):return self._jsonrows("SELECT data FROM evidence WHERE program_id=? ORDER BY id",(program_id,))
    def sources(self,ids):
        if not ids:return []
        return self._jsonrows("SELECT data FROM sources WHERE id IN ("+",".join("?" for _ in ids)+") ORDER BY id",tuple(ids))
    def summary(self):
        counts={status:count for status,count in self.db.execute("SELECT status,COUNT(*) FROM universities GROUP BY status")}
        if self.partial_overlay:
            counts["indexed"]=counts.get("indexed",0)-len(self.partial_overlay)
            counts["partially_researched"]=counts.get("partially_researched",0)+len(self.partial_overlay)
        countries=[{"code":code,"name":name,"count":count,"ranked_count":count-extra,"supplementary_count":extra} for code,name,count,extra in self.db.execute("SELECT country_code,json_extract(data,'$.country_name'),COUNT(*),SUM(supplementary) FROM universities GROUP BY country_code ORDER BY country_key,country_code")]
        sites,points=self.db.execute("SELECT SUM(json_extract(data,'$.official_url') IS NOT NULL), SUM(json_extract(data,'$.latitude') IS NOT NULL) FROM universities").fetchone()
        levels={x:c for x,c in self.db.execute("SELECT degree,COUNT(*) FROM programs WHERE university_id IS NOT NULL GROUP BY degree")}
        disciplines={x:c for x,c in self.db.execute("SELECT discipline,COUNT(*) FROM programs WHERE university_id IS NOT NULL GROUP BY discipline")}
        return {"ranking":self.meta["ranking"],"provenance":self.meta.get("provenance",{}),"catalog_sha256":self.meta["catalog_sha256"],"total":self.meta["primary_count"],"indexed_total":self.meta["source_count"],"supplementary_total":self.meta["supplementary_count"],"is_fixture":self.meta["fixture"],"coverage":{**self.meta.get("coverage",{}),**{k:counts.get(k,0) for k in STATUSES},"indexed_top_1000":self.meta["primary_count"],"supplementary_records":self.meta["supplementary_count"],"verified_program_count":self.meta["linked_programs"],"legacy_verified_program_count":self.meta["legacy_program_count"],"partial_program_count":self.meta.get("partial_program_count",0),"official_websites":sites or 0,"missing_official_websites":self.meta["source_count"]-(sites or 0),"map_coordinates":points or 0,"unlinked_legacy_programs":self.meta["legacy_program_count"]-self.meta["linked_programs"]},"countries":countries,
                "degrees":[{"id":x,"label":x.title(),"count":levels.get(x,0)} for x in DEGREES],
                "disciplines":[{"id":x,"label":DISCIPLINE_LABEL[x],"count":disciplines.get(x,0)} for x in DISCIPLINES],
                "limits":{"ranking_is_research_output":True,"admission_not_predicted":True,"unknown_programs_not_invented":True,"page_size_max":100},
                "coverage_note":"Ranking index only; a listed institution does not imply a specific admissions route. Research-output ordinal is not teaching quality, student fit, or a league-table admissions recommendation."}
    def search(self,*,q=None,country=None,degree=None,discipline=None,rank_min=None,rank_max=None,status=None,sort="rank",page=1,page_size=24,include_supplementary=False,budget_max=None,budget_currency=None):
        clauses=[];args=[]
        if not (include_supplementary or country or q or rank_min is not None and rank_min>self.meta["primary_count"] or rank_max is not None and rank_max>self.meta["primary_count"]):clauses.append("u.supplementary=0")
        if q:
            for token in norm(q).split():
                if not token:continue
                clauses.append("u.search_key LIKE ? ESCAPE '\\'");args.append("%"+token.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%")
        if country:clauses.append("u.country_code=?");args.append(country)
        if rank_min is not None:clauses.append("u.rank>=?");args.append(rank_min)
        if rank_max is not None:clauses.append("u.rank<=?");args.append(rank_max)
        if status:
            overlay=sorted(self.partial_overlay)
            if overlay and status in ("indexed","partially_researched"):
                marks=",".join("?" for _ in overlay)
                if status=="indexed":clauses.append("(u.status='indexed' AND u.id NOT IN ("+marks+"))")
                else:clauses.append("(u.status='partially_researched' OR u.id IN ("+marks+"))")
                args.extend(overlay)
            else:clauses.append("u.status=?");args.append(status)
        if degree or discipline or budget_max is not None:
            sub=["p.university_id=u.id"]
            if degree:sub.append("p.degree=?");args.append(degree)
            if discipline:sub.append("p.discipline=?");args.append(discipline)
            if budget_max is not None:
                sub.extend(["p.verification_status='verified'","json_extract(p.data,'$.tuition.currency')=?","json_extract(p.data,'$.tuition.period')='academic_year'","json_extract(p.data,'$.tuition.provisional')=0","CAST(json_extract(p.data,'$.tuition.value') AS INTEGER)<=?"])
                args.extend([budget_currency,int(budget_max)])
            clauses.append("EXISTS(SELECT 1 FROM programs p WHERE "+" AND ".join(sub)+")")
        where=" WHERE "+" AND ".join(clauses) if clauses else ""
        sorts={"rank":"u.rank,u.id","name":"u.name_key,u.id","country":"u.country_key,u.rank,u.id"}
        if sort not in sorts:raise ValueError("Invalid sorting")
        base="FROM universities u"+where
        total=self.db.execute("SELECT COUNT(*) "+base,args).fetchone()[0]
        data=self._jsonrows("SELECT u.data "+base+" ORDER BY "+sorts[sort]+" LIMIT ? OFFSET ?",[*args,page_size,(page-1)*page_size])
        return {"items":data,"total":total,"page":page,"page_size":page_size,"has_next":page*page_size<total,"supplementary_included":not "u.supplementary=0" in clauses,"coverage_note":"Degree and discipline filters match only documented programs; budget filters require known non-provisional annual tuition in the same currency. Unknown coverage is not a negative admission decision. Supplementary records covering missing territories retain their original rank beyond the top 1000."}
    def detail(self,identifier):
        u=self.university(identifier)
        if not u:return None
        programs=self.programs(identifier)
        evidence={e["id"]:e for p in programs for e in self.evidence(p["id"])}
        sources=self.sources(sorted({r["source_id"] for r in evidence.values()}))
        return {"university":u,**u,"programs":programs,"evidence":evidence,"sources":sources,"ranking":self.meta["ranking"],
                "research_gaps":["Other degrees, disciplines and intakes have not been comprehensively reviewed.","Institution-specific decisions and scholarships are not guaranteed."] if programs else ["No verified admissions program is linked to this ranking record. Use official research on demand; missing evidence is not a rejection."],
                "coverage_note":"Official source observations and verified program reviews are distinct; indexed universities do not imply known admissions requirements."}

def get_catalog():
    return GlobalCatalog(os.getenv("ADMITPROOF_GLOBAL_CATALOG",str(DB)),allow_fixture=os.getenv("ADMITPROOF_ALLOW_GLOBAL_FIXTURE")=="1")
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--seed",default=SEED,type=Path);parser.add_argument("--output",default=DB,type=Path);parser.add_argument("--allow-fixture",action="store_true")
    a=parser.parse_args();print(json.dumps(compile_catalog(a.seed,a.output,allow_fixture=a.allow_fixture),ensure_ascii=False))
if __name__=="__main__":main()
