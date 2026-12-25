"""Authority comes only from pinned catalog/curated official URL seeds, never the user's query."""
from __future__ import annotations
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
import re
from .transport import origin,Refused

SEED=Path(__file__).resolve().parents[2]/'data'/'global-research-seeds.json'
LEGACY=Path(__file__).resolve().parents[2]/'data'/'catalog.json'
SEED_SHA='48db4fc9850a44bdb3d8bec788f4ce0a2f7c85fd64e3340af5847012b5d28ce3'
LEGACY_SHA='99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38'
LEGACY_PIDS={'ror:03jc41j30':'ujs-cst','ror:01y0j0j86':'nwpu-cst','ror:02xe5ns62':'jnu-cst','ror:00wk2mp56':'buaa-cst','ror:0220qvk04':'sjtu-gc-cst'}

@lru_cache(maxsize=1)
def legacy():
    b=LEGACY.read_bytes()
    if hashlib.sha256(b).hexdigest()!=LEGACY_SHA:raise ValueError('approved_catalog_digest_mismatch')
    return json.loads(b)

@lru_cache(maxsize=1)
def seeds():
    try:raw=SEED.read_bytes()
    except FileNotFoundError:return {}
    if len(raw)>256*1024 or hashlib.sha256(raw).hexdigest()!=SEED_SHA:raise ValueError('reviewed_seed_integrity_mismatch')
    doc=json.loads(raw)
    if doc['schema_version']!=1:raise ValueError('unrecognized_reviewed_seed')
    out={}
    for inst in doc['universities']:
        uid=inst['university_id']; rows=inst['sources']
        if not re.fullmatch(r'ror:[a-z0-9]{9}',uid) or uid in out or len(rows)>24: raise ValueError('invalid_reviewed_source_scope')
        for src in rows:
            origin(src['url'])
            if src['method'] not in ('official_page_review','official_search_cache') or len(src['evidence'])>12: raise ValueError('invalid_reviewed_method')
        out[uid]=rows
    return out


def source_plan(university):
    uid=university['id']; options=[]; seed_rows=seeds().get(uid,[])
    for s in seed_rows:options.append({'url':s['url'],'discovery':False,'authority':'human_reviewed_official_page'})
    if uid in LEGACY_PIDS:
        doc=legacy(); pid=LEGACY_PIDS[uid]
        approved={e['source_id'] for e in doc['evidence'] if e['program_id']==pid};program=next(p for p in doc['programs'] if p['id']==pid)
        primary=program['source_id']
        for s in sorted(doc['sources'],key=lambda x:x['id']!=primary):
            if s['id'] in approved and not s['url'].lower().endswith('.pdf'):options.append({'url':s['url'],'discovery':False,'authority':'reviewed_v2_official_page'})
    h=university.get('official_url'); ror=uid.removeprefix('ror:')
    if (h and re.fullmatch(r'ror:[a-z0-9]{9}',uid) and university.get('website_status') in ('registry_website','registry_http') and university.get('website_source_url')=='https://ror.org/'+ror):
        try:
            # Same ROR-registered endpoint only. An HTTP registry spelling may be upgraded to TLS;
            # no insecure fallback, guessed www variant, unowned subdomain or suffix wildcard.
            h='https://'+h[7:] if h.startswith('http://') else h
            o=origin(h); host=urlsplit(o).hostname
            # A platform/account page on a shared service is not an institution-owned origin.
            shared=('facebook.com','linkedin.com','twitter.com','x.com','wikipedia.org','github.com','github.io','wordpress.com','blogspot.com','google.com','webflow.io','notion.site','medium.com','youtube.com','ror.org')
            if not any(host==x or host.endswith('.'+x) for x in shared):
                options.append({'url':h,'discovery':True,'authority':'ror_registry_website'})
        except (ValueError,Refused):pass
    seen=set(); return [item for item in options if not (item['url'] in seen or seen.add(item['url']))],seed_rows
