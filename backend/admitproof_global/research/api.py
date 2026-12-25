"""Anonymous, capability-addressed jobs; no question in URL, logs, SQLite or trace."""
from __future__ import annotations
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
import re
import secrets
import threading
import time
from fastapi import APIRouter,HTTPException,Response
from pydantic import BaseModel,ConfigDict,Field
from admitproof_global.profile import ApplicantProfile
from .observation import PublicObserver,Policy
from .registry import source_plan
from .store import Snapshots,utc
from .workflow import run,base,options_for,norm

router=APIRouter(prefix='/research',tags=['official-source research'])

class Request(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    university_id:str=Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9:_-]{1,95}$')
    program_id:str|None=Field(default=None,pattern=r'^[a-zA-Z0-9][A-Za-z0-9:_-]{1,95}$')
    question:str=Field(min_length=3,max_length=480)
    profile:ApplicantProfile=Field(default_factory=ApplicantProfile)

class QueueFull(Exception):pass

class Jobs:
    def __init__(self,observer,runner=run):
        self.observer=observer;self.runner=runner;self.policy=observer.policy
        self.pool=ThreadPoolExecutor(max_workers=self.policy.max_workers,thread_name_prefix='public-research');self.lock=threading.RLock();self.recent=deque();self.records=OrderedDict()
    def _prune(self):
        now=time.monotonic()
        for key,(t,row) in list(self.records.items()):
            if row['status'] not in ('running','queued') and t+self.policy.job_ttl<=now:self.records.pop(key,None)
        while self.recent and self.recent[0]<=now-3600:self.recent.popleft()
    def start(self,req,inst,mismatch=False):
        with self.lock:
            self._prune();active=sum(r['status'] in ('running','queued') for _,r in self.records.values())
            if active>=self.policy.queue_slots or len(self.recent)>=self.policy.max_jobs_per_hour:raise QueueFull
            job=secrets.token_urlsafe(24);row=base(req.university_id,req.program_id);row.update(job_id=job,status='queued',status_url='/v3/research/jobs/'+job)
            self.records[job]=(time.monotonic(),row);self.recent.append(time.monotonic());self.pool.submit(self._execute,job,req,inst,mismatch)
        return {'job_id':job,'status':'queued','status_url':'/v3/research/jobs/'+job}
    def _execute(self,job,req,inst,mismatch):
        with self.lock:self.records[job][1]['status']='running'
        try:out=self.runner(req,inst,self.observer,entity_mismatch=mismatch)
        except Exception:
            # No exception messages or successful evaluator claim when a dependency fails.
            out=base(req.university_id,req.program_id);out.update(status='failed',limitations=['Research failed before verification. No unchecked answer or profile data was released.'])
        out.update(job_id=job,status_url='/v3/research/jobs/'+job,finished_at=utc())
        with self.lock:self.records[job]=(time.monotonic(),out)
        expiry=threading.Timer(max(0,self.policy.job_ttl),self._expire,args=(job,));expiry.daemon=True;expiry.start()
    def _expire(self,job):
        with self.lock:self.records.pop(job,None)
    def get(self,job):
        with self.lock:
            self._prune();row=self.records.get(job);return deepcopy(row[1]) if row else None

@lru_cache(maxsize=1)
def service():return Jobs(PublicObserver(Snapshots()))

def get_public_snapshot(snapshot_id):
    if not re.fullmatch(r's_[0-9a-f]{32}',snapshot_id or ''):return None
    return service().observer.store.get(snapshot_id)

def partially_researched_ids():return service().observer.store.covered_ids()

def latest_review_state(university_id):return service().observer.store.coverage(university_id)

def catalog():
    from admitproof_global.catalog import get_catalog
    return get_catalog()

@contextmanager
def opened_catalog():
    from admitproof_global.catalog import CatalogUnavailable
    try:cat=catalog()
    except CatalogUnavailable:raise HTTPException(503,detail='The approved university catalog is unavailable.') from None
    try:yield cat
    finally:
        if hasattr(cat,'close'):cat.close()

# A registry acronym can also be ordinary English or a currency. Never use the
# lower-cased word "must" (Macau) or the price "30,000 EUR" (Rotterdam) to
# override the explicitly selected university. Long names and ordinary aliases
# remain case-insensitive, including the curated MIT / ETH / SJTU abbreviations.
_WORDLIKE_ALIASES = frozenset("bit cup gut hit just kit mums must put sum sums tub units wit".split())
_CURRENCY_ALIASES = frozenset(("eur", "rub"))

def _unambiguous_alias(query, name, uppercase):
    if name in _CURRENCY_ALIASES:
        # ISO codes may be uppercase even when they are not institution names.
        # Require a school-specific cue. A numeric currency prefix does not qualify.
        pattern = (r"(?i:\b(?:at|attend(?:ing)?|apply(?:ing)? to|admission to)\s+)" +
                   name.upper() + r"\b(?!\s*[0-9])|\b" + name.upper() +
                   r"(?i:(?:['’]s)?\s+(?:university|campus|admissions|degree programmes?)\b)")
        return bool(re.search(pattern, query))
    if name in _WORDLIKE_ALIASES:
        if name.upper() not in uppercase:
            return False
        if name == "must":
            # An emphatic modal or all-caps question is not a university mention.
            return bool(re.search(r"(?i:\b(?:at|attend(?:ing)?|apply(?:ing)? to|does|about|versus)\s+)MUST\b|"
                                  r"\bMUST(?i:(?:['’]s)?\s+(?:university|campus|admissions|tuition|programmes?)\b)", query))
    return True

# Build the public entity-name lookup once, not one database query per university on every request.
_NAMES=();_CAT_KEY=None;_NAME_LOCK=threading.Lock()
def named_mismatch(cat,selected,question):
    global _NAMES,_CAT_KEY
    known={'ror:042nb2s44':['MIT'],'ror:052gg0110':['Oxford','Oxford University'],'ror:05a28rw58':['ETH Zurich','ETH Zürich','ETH'],'ror:03jc41j30':['Jiangsu University','UJS'],'ror:01y0j0j86':['Northwestern Polytechnical University','NWPU'],'ror:02xe5ns62':['Jinan University','JNU'],'ror:00wk2mp56':['Beihang','BUAA'],'ror:0220qvk04':['Shanghai Jiao Tong','SJTU']}
    key=(str(getattr(cat,'path','')),getattr(cat,'meta',{}).get('source_sha256') or getattr(cat,'meta',{}).get('catalog_sha256') or id(cat))
    with _NAME_LOCK:
        if key!=_CAT_KEY:
            names=[]
            rows=cat.all_universities() if hasattr(cat,'all_universities') else [cat.university(i) for i in cat.university_ids()]
            for row in rows:
                if not row:continue
                ident=row['id'];alts=row.get('aliases') or []
                for name in [row.get('name')]+list(alts if isinstance(alts,list) else []):
                    if isinstance(name,str) and (len(norm(name))>=7 or re.fullmatch('[A-Z]{3,5}',name)):names.append((norm(name),ident))
                names.extend((norm(alias),ident) for alias in known.get(ident,[]))
            _NAMES=tuple(sorted(set(names),key=lambda x:(-len(x[0]),x[0],x[1])));_CAT_KEY=key
    q=' '+norm(question)+' ';found=set();uppercase=set(re.findall(r'\b[A-Z]{3,5}\b',question))
    for name,ident in _NAMES:
        if ' '+name+' ' in q and _unambiguous_alias(question,name,uppercase):
            found.add(ident);q=q.replace(' '+name+' ',' ')
    return bool(found-{selected})

@router.get('/status')
def research_status(response:Response):
    response.headers['Cache-Control']='no-store';manager=service();o=manager.observer;p=o.policy
    return {'mode':'local_free','hosted_tracing':'not_verified','hosted_evaluations':'not_verified','hosted':False,'local_trace':'fi-instrumentation-otel/FITracer in-memory','local_evaluation':'agent-learning-kit local equals + RegexScanner','live_source_requests':o.online,'paid_provider_calls':False,'limits':{'workers':p.max_workers,'active_and_queued':p.queue_slots,'jobs_per_hour':p.max_jobs_per_hour,'official_gets_per_hour':p.max_gets_per_hour,'pages_per_job':p.max_pages,'retrieval_wall_seconds':p.wall_seconds,'success_cache_seconds':p.success_ttl,'failure_cache_seconds':p.failure_ttl,'job_retention_seconds':p.job_ttl,'snapshot_retention_days':Snapshots.MAX_AGE//86400,'versions_per_source':Snapshots.VERSIONS,'max_snapshots':Snapshots.MAX_TOTAL},'limitations':['Limits apply per server process; deploy one worker or enforce shared limits before horizontal scaling.','Actual hosted traces and evaluations are not exported in this build. No credentials or personal profile data leave the backend for telemetry.']}

@router.post('/jobs',status_code=202)
def create_job(req:Request,response:Response):
    with opened_catalog() as cat:
        inst=cat.university(req.university_id)
        if not inst:raise HTTPException(404,detail='University not found in the approved registry.')
        if req.program_id:
            try:_,s=source_plan(inst); opts={p['id'] for p in options_for(req.university_id,s)}|{p['id'] for p in cat.programs(req.university_id)}
            except (ValueError,KeyError,OSError):raise HTTPException(503,detail='The approved source register is unavailable.') from None
            if req.program_id not in opts:raise HTTPException(404,detail='Program not found for this university.')
        mismatch=named_mismatch(cat,req.university_id,req.question)
    response.headers['Cache-Control']='no-store';response.headers['Referrer-Policy']='no-referrer'
    try:return service().start(req,inst,mismatch)
    except QueueFull:raise HTTPException(429,detail='Research capacity reached. Retry later.',headers={'Retry-After':'60'}) from None

@router.get('/jobs/{job_id}')
def read_job(job_id:str,response:Response):
    row=service().get(job_id) if re.fullmatch(r'[A-Za-z0-9_-]{32}',job_id) else None
    if row is None:raise HTTPException(404,detail='Research job expired or not found.')
    response.headers['Cache-Control']='no-store, private';response.headers['Referrer-Policy']='no-referrer';response.headers['X-Robots-Tag']='noindex, nofollow';return row

@router.get('/snapshots/{snapshot_id}')
def read_snapshot(snapshot_id:str,response:Response):
    snap=get_public_snapshot(snapshot_id)
    if snap is None:raise HTTPException(404,detail='Public observation expired or not found.')
    response.headers['Cache-Control']='no-store';return snap

@router.get('/programs/{university_id}')
def researched_programs(university_id:str):
    with opened_catalog() as cat:row=cat.university(university_id)
    if not row:raise HTTPException(404,detail='University not found.')
    try:_,s=source_plan(row);options=options_for(university_id,s)
    except (ValueError,KeyError,OSError):raise HTTPException(503,detail='The approved source register is unavailable.') from None
    return {'programs':options,'scope':'Known reviewed contexts only; not a complete program directory.'}
