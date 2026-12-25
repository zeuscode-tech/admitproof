"""Per-process single flight and bounded public-source cache. No paid or model providers."""
from __future__ import annotations
from collections import OrderedDict, deque
from copy import deepcopy
from dataclasses import dataclass
import os
import threading
import time

from .robots import permission
from . import transport
from .extract import parse_html
from .store import utc


@dataclass
class Policy:
    max_pages:int=3
    max_workers:int=2
    queue_slots:int=8
    max_jobs_per_hour:int=90
    max_gets_per_hour:int=120
    success_ttl:int=900
    failure_ttl:int=90
    job_ttl:int=900
    wall_seconds:float=18.


@dataclass(frozen=True)
class _Fetch:
    reply: transport.Reply
    dispatched: bool
    detail: str

    @property
    def shareable(self):
        # A caller's shrinking budget, disabled network or exhausted allowance is
        # not evidence about the university. The next job may have a fresh budget.
        return self.dispatched and self.detail != 'job_deadline'


@dataclass(frozen=True)
class _Robots:
    decision: str
    text: str | None = None
    phase: str = 'robots'
    detail: str = 'ok'
    http_status: int | None = None
    shareable: bool = True
    checked_at: str | None = None


class PublicObserver:
    def __init__(self,store,policy=None,fetcher=transport.fetch,online=None,clock=time.monotonic):
        self.store=store; self.policy=policy or Policy(); self.fetcher=fetcher; self.clock=clock
        self.online=(os.getenv('ADMITPROOF_RESEARCH_NETWORK','off').lower()=='on') if online is None else online
        self.lock=threading.RLock(); self.cache=OrderedDict(); self.flight={}; self.calls=deque()

    def _get(self,url,allowed,robots,deadline):
        if not self.online:
            return _Fetch(transport.Reply(0,reason='network_disabled'),False,'network_disabled')
        with self.lock:
            now=self.clock()
            remaining=deadline-now
            if remaining<=0:
                return _Fetch(transport.Reply(0,reason='time_budget_exhausted'),False,'job_deadline')
            while self.calls and self.calls[0]<=now-3600:self.calls.popleft()
            if len(self.calls)>=self.policy.max_gets_per_hour:
                return _Fetch(transport.Reply(0,reason='free_fetch_quota_exhausted'),False,'free_fetch_quota_exhausted')
            self.calls.append(now)
        timeout=min(remaining,transport.WALL_SECONDS)
        reply=self.fetcher(url,allowed,robots=robots,timeout=timeout)
        if reply.reason=='time_budget_exhausted':
            detail='job_deadline' if remaining < transport.WALL_SECONDS else 'request_timeout'
        else:
            detail=reply.reason or ('ok' if reply.status==200 else 'http_non_200')
        return _Fetch(reply,True,detail)

    def _once(self,key,work,deadline):
        # Only one caller owns each public key at a time. If its deadline cuts
        # the GET short, a waiter can take over with *its own* remaining budget.
        while True:
            with self.lock:
                entry=self.cache.get(key)
                if entry and self.clock()<entry[0]:
                    self.cache.move_to_end(key)
                    return deepcopy(entry[1]),True
                pending=self.flight.get(key)
                if pending is None:
                    pending=threading.Event()
                    self.flight[key]=pending
                    break
            rem=deadline-self.clock()
            if rem<=0 or not pending.wait(rem):
                return None,False
        try:
            value,ttl=work()
            if ttl>0:
                with self.lock:
                    self.cache[key]=(self.clock()+ttl,deepcopy(value));self.cache.move_to_end(key)
                    while len(self.cache)>384:self.cache.popitem(last=False)
            return value,False
        finally:
            with self.lock:self.flight.pop(key,None);pending.set()

    def robots(self,allowed,deadline):
        def work():
            outcome=self._get(allowed+'/robots.txt',allowed,True,deadline)
            r=outcome.reply
            checked_at=utc() if outcome.dispatched else None
            if r.status in (404,410):
                return _Robots('allowed',http_status=r.status,checked_at=checked_at),self.policy.success_ttl
            if r.status!=200 or r.reason:
                decision=r.reason if r.status==0 and r.reason else 'robots_unavailable'
                return (_Robots(decision,detail=outcome.detail,http_status=r.status or None,shareable=outcome.shareable,checked_at=checked_at),
                        self.policy.failure_ttl if outcome.shareable else 0)
            try:txt=r.body.decode('utf-8-sig','strict')
            except UnicodeError:
                return _Robots('robots_unreadable',detail='robots_unreadable',http_status=200,checked_at=checked_at),self.policy.failure_ttl
            return _Robots('parsed',text=txt,http_status=200,checked_at=checked_at),self.policy.success_ttl
        value,hit=self._once(('robots',allowed),work,deadline)
        return value or _Robots('time_budget_exhausted',phase='shared_wait',detail='shared_wait_deadline',shareable=False),hit

    def observe(self,uid,url,authority,deadline):
        began=self.clock()

        def diagnostic(phase,reason,http_status=None):
            return {'phase':phase,'reason':reason,'http_status':http_status,
                    'elapsed_ms':max(0,round((self.clock()-began)*1000))}

        def failure(reason,phase,attempts=0,page_http_status=None,*,detail=None,diagnostic_http_status=None):
            prior=self.store.latest(uid,url)
            check={'url':url,'authority':authority,'checked_at':utc(),'status':reason,'attempts':attempts,
                   'http_status':page_http_status,'version':None,'snapshot_id':None,'fact_freshness':'not_assessed',
                   'requires_review_after_change':bool(prior and prior['version']>1),
                   'diagnostic':diagnostic(phase,detail or reason,diagnostic_http_status if diagnostic_http_status is not None else page_http_status)}
            if prior:check.update(previous_snapshot_id=prior['snapshot_id'],previous_checked_at=prior['checked_at'],previous_version=prior['version'])
            historic=[dict(e,status='prior_observation_unavailable_now') for e in prior['observed_evidence']] if prior else []
            return {'check':check,'evidence':historic,'links':[]}

        try:allowed=transport.origin(url)
        except transport.Refused as e:return failure(str(e),'source_policy'),False

        def work():
            robots,robots_hit=self.robots(allowed,deadline)

            def robots_failure(status,detail,ttl):
                result=failure(status,robots.phase,detail=detail,diagnostic_http_status=robots.http_status)
                if robots_hit:
                    # A new URL may consult the same origin's earlier robots decision.
                    # Do not invent a new request time or extend its cache lifetime.
                    result['check']['diagnostic'].update(robots_cache_hit=True,robots_checked_at=robots.checked_at)
                return result,ttl if robots.shareable and not robots_hit else 0

            if robots.decision not in ('allowed','parsed'):
                return robots_failure(robots.decision,robots.detail,self.policy.failure_ttl)
            if robots.text is not None:
                decision=permission(robots.text,url)
                if decision!='allowed':
                    return robots_failure(decision,decision,self.policy.success_ttl)
            attempts=0
            while True:
                outcome=self._get(url,allowed,False,deadline)
                r=outcome.reply
                attempts+=int(outcome.dispatched)
                # At most one bounded retry for a transient page reply; 429, access denials
                # and robots failures are never retried. Local refusals do not count as GETs.
                if attempts==1 and (r.status in (502,503,504) or r.reason=='network_unavailable') and self.clock()+.15<deadline:
                    time.sleep(.1);continue
                break
            if r.status!=200 or r.reason:
                return (failure(r.reason or 'http_non_200','page',attempts,r.status or None,detail=outcome.detail),
                        self.policy.failure_ttl if outcome.shareable else 0)
            try:parsed=parse_html(url,r.body)
            except transport.Refused as e:
                return failure(str(e),'extraction',attempts,200),self.policy.failure_ttl
            snap,state=self.store.save(uid,url,parsed)
            return dict(check={'url':url,'authority':authority,'checked_at':snap['checked_at'],'status':state,'attempts':attempts,'http_status':200,'version':snap['version'],'snapshot_id':snap['snapshot_id'],'content_sha256':snap['content_sha256'],'requires_review_after_change':snap['version']>1,'fact_freshness':'not_assessed','diagnostic':diagnostic('page','ok',200)},evidence=snap['observed_evidence'],links=parsed['links']),self.policy.success_ttl

        value,hit=self._once(('page',uid,url,authority),work,deadline)
        return value or failure('time_budget_exhausted','shared_wait',detail='shared_wait_deadline'),hit
