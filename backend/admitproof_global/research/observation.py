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

class PublicObserver:
    def __init__(self,store,policy=None,fetcher=transport.fetch,online=None,clock=time.monotonic):
        self.store=store; self.policy=policy or Policy(); self.fetcher=fetcher; self.clock=clock
        self.online=(os.getenv('ADMITPROOF_RESEARCH_NETWORK','off').lower()=='on') if online is None else online
        self.lock=threading.RLock(); self.cache=OrderedDict(); self.flight={}; self.calls=deque()
    def _get(self,url,allowed,robots,deadline):
        rem=deadline-self.clock()
        if not self.online:return transport.Reply(0,reason='network_disabled')
        if rem<=0:return transport.Reply(0,reason='time_budget_exhausted')
        with self.lock:
            now=self.clock()
            while self.calls and self.calls[0]<now-3600:self.calls.popleft()
            if len(self.calls)>=self.policy.max_gets_per_hour:return transport.Reply(0,reason='free_fetch_quota_exhausted')
            self.calls.append(now)
        return self.fetcher(url,allowed,robots=robots,timeout=min(rem,transport.WALL_SECONDS))
    def _once(self,key,work,deadline):
        with self.lock:
            entry=self.cache.get(key)
            if entry and self.clock()<entry[0]:self.cache.move_to_end(key);return deepcopy(entry[1]),True
            pending=self.flight.get(key);owner=pending is None
            if owner:pending=threading.Event();self.flight[key]=pending
        if not owner:
            if pending.wait(max(0,deadline-self.clock())):
                with self.lock:
                    entry=self.cache.get(key)
                    if entry and self.clock()<entry[0]:return deepcopy(entry[1]),True
            return None,False
        try:
            value,ttl=work()
            with self.lock:
                self.cache[key]=(self.clock()+ttl,deepcopy(value));self.cache.move_to_end(key)
                while len(self.cache)>384:self.cache.popitem(last=False)
            return value,False
        finally:
            with self.lock:self.flight.pop(key,None);pending.set()
    def robots(self,allowed,deadline):
        def work():
            r=self._get(allowed+'/robots.txt',allowed,True,deadline)
            if r.status in (404,410):return ('allowed',None),self.policy.success_ttl
            if r.status!=200 or r.reason:return (r.reason if r.status==0 and r.reason else 'robots_unavailable',None),self.policy.failure_ttl
            try:txt=r.body.decode('utf-8-sig','strict')
            except UnicodeError:return ('robots_unreadable',None),self.policy.failure_ttl
            return ('parsed',txt),self.policy.success_ttl
        value,_=self._once(('robots',allowed),work,deadline);return value or ('time_budget_exhausted',None)
    def observe(self,uid,url,authority,deadline):
        def failure(reason,attempts=0,http_status=None):
            prior=self.store.latest(uid,url)
            check={'url':url,'authority':authority,'checked_at':utc(),'status':reason,'attempts':attempts,'http_status':http_status,'version':None,'snapshot_id':None,'fact_freshness':'not_assessed','requires_review_after_change':bool(prior and prior['version']>1)}
            if prior:check.update(previous_snapshot_id=prior['snapshot_id'],previous_checked_at=prior['checked_at'],previous_version=prior['version'])
            historic=[dict(e,status='prior_observation_unavailable_now') for e in prior['observed_evidence']] if prior else []
            return {'check':check,'evidence':historic,'links':[]}
        try:allowed=transport.origin(url)
        except transport.Refused as e:return failure(str(e)),False
        def work():
            robots,txt=self.robots(allowed,deadline)
            if robots not in ('allowed','parsed'):return failure(robots),self.policy.failure_ttl
            if txt is not None:
                decision=permission(txt,url)
                if decision!='allowed':return failure(decision),self.policy.success_ttl
            attempts=0
            while True:
                r=self._get(url,allowed,False,deadline); attempts+=1
                # At most one bounded retry for a transient server response/transport error; never retry access denial, robots or 429.
                if attempts==1 and (r.status in (502,503,504) or r.reason=='network_unavailable') and self.clock()+.15<deadline:
                    time.sleep(.1);continue
                break
            if r.status!=200 or r.reason:return failure(r.reason or 'http_non_200',attempts,r.status or None),self.policy.failure_ttl
            try:parsed=parse_html(url,r.body)
            except transport.Refused as e:return failure(str(e),attempts,200),self.policy.failure_ttl
            snap,state=self.store.save(uid,url,parsed)
            return dict(check={'url':url,'authority':authority,'checked_at':snap['checked_at'],'status':state,'attempts':attempts,'http_status':200,'version':snap['version'],'snapshot_id':snap['snapshot_id'],'content_sha256':snap['content_sha256'],'requires_review_after_change':snap['version']>1,'fact_freshness':'not_assessed'},evidence=snap['observed_evidence'],links=parsed['links']),self.policy.success_ttl
        value,hit=self._once(('page',uid,url,authority),work,deadline)
        return value or failure('time_budget_exhausted'),hit
