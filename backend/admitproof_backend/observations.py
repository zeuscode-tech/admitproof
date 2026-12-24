"""Read-only, fail-closed association of independently produced source-observation metadata.
A reachable URL or byte-identical response is not a fresh attestation of an admissions claim.
"""
from __future__ import annotations
from datetime import datetime,timezone
import json,os,re
from pathlib import Path

DEFAULT=Path(__file__).resolve().parent.parent/"data"/"source-observations.json"
SHA=re.compile(r"[a-f0-9]{64}")
def utc(value):
    if not isinstance(value,str):return False
    try:
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        return dt.tzinfo is not None and dt.utcoffset().total_seconds()==0 and dt<=datetime.now(timezone.utc)
    except (ValueError,OverflowError):return False

def load_observations(cat_meta,sources):
    path=Path(os.environ.get("ADMITPROOF_SOURCE_OBSERVATIONS",str(DEFAULT)))
    try:
        if path.stat().st_size>262144: return {}
        raw=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw,dict) or raw.get("schema_version")!=1 or raw.get("catalog_version")!=cat_meta["catalog_version"] or raw.get("catalog_sha256")!=cat_meta["sha256"] or not utc(raw.get("created_at_utc")):return {}
        rows=raw.get("observations")
        if not isinstance(rows,list) or len(rows)>len(sources):return {}
        out={}
        for r in rows:
            if not isinstance(r,dict):return {}
            sid=r.get("source_id")
            if sid not in sources or sid in out or r.get("source_url")!=sources[sid]["url"] or not utc(r.get("observed_at_utc")):return {}
            http=r.get("http_status")
            if http is not None and (type(http) is not int or not 100<=http<=599):return {}
            access=r.get("access_status");content=r.get("content_status");body=r.get("body_sha256");prior=r.get("prior_observation_sha256")
            if any(x is not None and (not isinstance(x,str) or not SHA.fullmatch(x)) for x in (body,prior)):return {}
            if access not in ("accessible_matching_format","not_verified"):return {}
            if r.get("requires_human_review") is not True or r.get("factual_freshness")!="not_assessed":return {}
            if access=="accessible_matching_format":
                if http!=200 or body is None or content not in ("first_observation","byte_identical_to_prior_observation","body_bytes_changed"):return {}
                if content=="first_observation" and prior is not None:return {}
                if content=="byte_identical_to_prior_observation" and body!=prior:return {}
                if content=="body_bytes_changed" and (prior is None or body==prior):return {}
            elif content!="not_observed" or body is not None:return {}
            reason=r.get("reason")
            reason=reason if isinstance(reason,str) and re.fullmatch(r"[a-z0-9_]{1,80}",reason) else None
            out[sid]={"reason":reason,"observation_mode":"synthetic_test" if raw.get("fixture") is True else "operator_check","is_fixture":raw.get("fixture") is True,"observed_at_utc":r["observed_at_utc"],"http_status":http,"access_status":access,"content_status":content,"body_sha256":body,"prior_observation_sha256":prior}
        return out
    except (OSError,ValueError,TypeError,KeyError):return {}

def metadata(source_id,url,source,rows):
    return {
        "source_id":source_id,"source_url":url,
        "retrieved_at_utc":source.get("retrieved_at_utc"),"retrieved_via":source.get("retrieved_via"),
        "requires_human_review":True,"factual_freshness":"not_assessed",
        "observed_at_utc":None,"http_status":None,"access_status":"not_checked",
        "content_status":"not_observed","body_sha256":None,"prior_observation_sha256":None,"observation_mode":"not_checked","is_fixture":False,"reason":None,
        **rows.get(source_id,{})
    }
