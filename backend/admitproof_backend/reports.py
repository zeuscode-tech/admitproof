"""Display only actual independent QA results matching the frozen oracle and exact code.
The baseline is the previous local candidate, not an LLM baseline; no report is synthesized.
"""
import hashlib,json,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
DEFAULT=ROOT.parent/"qa"/"eval-v2"
ORACLE_SHA="0fb2982c933447adafe8b91b664c43ff7c167c3e256c86cb37ade41f40e105e9"
BASELINE_MAP_SHA="4c8257b6c302f6765003dca724e962f3d6d599c2199b5792fa1fabd7413cbe5b"
FIXTURES={"valid":"63d8bb008546b2ad4f26e7f77c6682191f790cf0bf13862ee55c9a6cb380bf81","invalid":"c3be699fbe7e5dd16e67dfad55f786040fc7170a4e7aded0ef1d811dbad8c884"}
def sha_file(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def checked_report(path,label,cat,oracle):
    if path.stat().st_size>524288:return None
    d=json.loads(path.read_text(encoding="utf-8"))
    if (d.get("status")!="measured" or d.get("candidate_label")!=label or d.get("source_stable_during_run") is not True
        or d.get("catalog_sha256")!=cat.meta["sha256"] or d.get("oracle_v2_sha256")!=ORACLE_SHA
        or d.get("observation_fixtures")!=FIXTURES or d.get("network_attempts")!=0 or d.get("llm_calls")!=0
        or d.get("hosted_exported") is not False or d.get("engine")!="local model-free"):return None
    if d.get("original_research_oracle_sha256")!=sha_file(ROOT/"data"/"research-gold.json"):return None
    hashes=d.get("backend_source_hashes")
    if not isinstance(hashes,dict):return None
    if label=="baseline":
        if hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest()!=BASELINE_MAP_SHA:return None
    else:
        files=sorted((ROOT/"admitproof_backend").glob("*.py"))+[ROOT/"requirements.lock",ROOT/"data/catalog.json",ROOT/"data/research-gold.json"]
        current={str(p.relative_to(ROOT)):sha_file(p) for p in files}
        sqlite_path=Path(cat.db.execute("PRAGMA database_list").fetchone()[2]);current["compiled_catalog"]=sha_file(sqlite_path)
        if current!=hashes:return None
    cases=d.get("cases")
    ids=[c["id"] for c in oracle["cases"]]
    if not isinstance(cases,list) or [c.get("id") for c in cases]!=ids or d.get("cases_total")!=len(ids):return None
    if any(type(c.get("passed")) is not bool for c in cases) or d.get("cases_passed")!=sum(c["passed"] for c in cases):return None
    return d

def independent_reports(cat):
    result={"status":"not_run","baseline":None,"candidate":None}
    path=Path(os.environ.get("ADMITPROOF_INDEPENDENT_EVAL_DIR",str(DEFAULT)))
    try:
        p=path/"oracle-v2.json"
        if p.stat().st_size>524288 or sha_file(p)!=ORACLE_SHA:return result
        oracle=json.loads(p.read_text(encoding="utf-8"))
        for name,digest in FIXTURES.items():
            if sha_file(path/f"observations-{name}.json")!=digest:return result
        for label in ("baseline","candidate"):
            try:result[label]=checked_report(path/f"{label}-report.json",label,cat,oracle)
            except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
        if result["candidate"] is not None and result["baseline"] is not None:result["status"]="measured"
    except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
    return result
