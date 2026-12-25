"""A deadline is a property of a job, not the university. All source bytes are synthetic."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import threading
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from admitproof_global.research import api, transport
from admitproof_global.research.observation import Policy, PublicObserver
from admitproof_global.research.store import Snapshots

UID = 'ror:000000001'
ORIGIN = 'https://www.academy.edu'
URL = ORIGIN + '/admissions'
AUTH = 'ror_registry_website'
HTML = b'<p>IELTS Academic 6.5.</p>'


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_zero_budget_does_not_poison_shared_robots_or_pages(tmp_path):
    clock, calls = Clock(), []

    def get(url, _origin, *, robots, timeout):
        calls.append((robots, timeout))
        return transport.Reply(404) if robots else transport.Reply(200, HTML)

    o = PublicObserver(Snapshots(tmp_path/'sources.sqlite3'), clock=clock, fetcher=get, online=True)
    first, hit = o.observe(UID, URL, AUTH, clock())
    assert not hit and first['check']['status'] == 'time_budget_exhausted'
    assert first['check']['diagnostic'] == dict(phase='robots', reason='job_deadline', http_status=None, elapsed_ms=0)
    assert first['check']['attempts'] == 0 and calls == [] and not o.calls
    # A second page must not inherit the first page's origin-level failure.
    second, _ = o.observe(UID, URL + '/other', AUTH, clock()+18)
    assert second['check']['status'] == 'first_observation'
    # Neither should the original page inherit its own cached failure.
    recovered, hit = o.observe(UID, URL, AUTH, clock()+18)
    assert not hit and recovered['check']['status'] == 'first_observation'
    assert recovered['check']['content_sha256'] == hashlib.sha256(HTML).hexdigest()
    assert calls == [(True, 4.0), (False, 4.0), (False, 4.0)]


@pytest.mark.parametrize('status', [403, 429, 503])
def test_robots_denials_explain_phase_without_claiming_a_page_response(tmp_path,status):
    class Fetch:
        count=0
        def __call__(self, url, _origin, *, robots, timeout):
            assert robots and url == ORIGIN + '/robots.txt'
            self.count += 1
            return transport.Reply(status,reason='http_non_200')
    f=Fetch()
    o=PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),clock=Clock(),fetcher=f,online=True)
    result,hit=o.observe(UID,URL,AUTH,118)
    c=result['check']
    assert not hit and c['status']=='robots_unavailable'
    assert c['diagnostic']==dict(phase='robots',reason='http_non_200',http_status=status,elapsed_ms=0)
    assert c['http_status'] is None and c['attempts']==0 and c['snapshot_id'] is None
    assert not result['evidence'] and f.count==1 and c['fact_freshness']=='not_assessed'
    same,hit=o.observe(UID,URL,AUTH,118)
    assert hit and same==result and f.count==1


def test_full_request_timeout_is_not_a_job_deadline_and_is_cached(tmp_path):
    clock,calls=Clock(),[]
    def get(_url,_origin,*,robots,timeout):
        calls.append((robots,timeout))
        if robots:return transport.Reply(404)
        clock.now+=timeout
        return transport.Reply(0,reason='time_budget_exhausted')
    o=PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),clock=clock,fetcher=get,online=True)
    original,_=o.observe(UID,URL,AUTH,clock()+18)
    c=original['check']
    assert c['diagnostic']==dict(phase='page',reason='request_timeout',http_status=None,elapsed_ms=4000)
    assert c['attempts']==1 and c['fact_freshness']=='not_assessed'
    clock.now+=12
    reused,hit=o.observe(UID,URL,AUTH,clock()+18)
    assert hit and reused==original and calls==[(True,4.0),(False,4.0)]


def test_local_quota_does_not_count_as_page_get_or_delay_recovery(tmp_path):
    clock,calls=Clock(),[]
    def get(_url,_origin,*,robots,timeout):
        calls.append(robots)
        return transport.Reply(404) if robots else transport.Reply(200,HTML)
    o=PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),
                     Policy(max_gets_per_hour=1,success_ttl=4000),clock=clock,fetcher=get,online=True)
    c=o.observe(UID,URL,AUTH,clock()+18)[0]['check']
    assert c['attempts']==0 and c['diagnostic']['reason']=='free_fetch_quota_exhausted'
    clock.now+=3590
    last,hit=o.observe(UID,URL,AUTH,clock()+18)
    assert not hit and last['check']['attempts']==0 and calls==[True]
    clock.now+=11
    recovered,hit=o.observe(UID,URL,AUTH,clock()+18)
    assert not hit and recovered['check']['status']=='first_observation' and calls==[True,False]


def test_singleflight_waiter_with_time_can_recover_from_short_budget(tmp_path,monkeypatch):
    entered=threading.Event();release=threading.Event();waiting=threading.Event();calls=[]
    def get(_url,_origin,*,robots,timeout):
        calls.append(robots)
        if robots:return transport.Reply(404)
        if calls.count(False)==1:
            entered.set()
            assert release.wait(3)
            return transport.Reply(0,reason='time_budget_exhausted')
        return transport.Reply(200,HTML)
    o=PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),fetcher=get,online=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first=pool.submit(o.observe,UID,URL,AUTH,o.clock()+1)
        try:
            assert entered.wait(3)
            # Record the moment the second job joins the first existing flight.
            pending=o.flight[('page',UID,URL,AUTH)]
            wait=pending.wait
            def wait_signal(timeout):
                waiting.set()
                return wait(timeout)
            monkeypatch.setattr(pending,'wait',wait_signal)
            # A zero-budget third caller waiting on the leader does not affect it.
            blocked,hit=o.observe(UID,URL,AUTH,o.clock())
            assert not hit and blocked['check']['diagnostic']['reason']=='shared_wait_deadline'
            second=pool.submit(o.observe,UID,URL,AUTH,o.clock()+12)
            assert waiting.wait(3)
        finally:
            release.set()
        failed,first_hit=first.result(timeout=3)
        fresh,second_hit=second.result(timeout=3)
    assert not first_hit and not second_hit
    assert failed['check']['diagnostic']['reason']=='job_deadline'
    assert fresh['check']['status']=='first_observation'
    assert calls==[True,False,False] and len(o.calls)==3


def test_caller_deadline_keeps_prior_snapshot_but_never_promotes_it(tmp_path):
    clock,calls=Clock(),[]
    def get(_url,_origin,*,robots,timeout):
        if robots:return transport.Reply(404)
        calls.append(timeout)
        if len(calls)==2:return transport.Reply(0,reason='time_budget_exhausted')
        return transport.Reply(200,HTML if len(calls)==1 else b'<p>IELTS Academic 7.5.</p>')
    store=Snapshots(tmp_path/'sources.sqlite3')
    o=PublicObserver(store,Policy(success_ttl=1),clock=clock,fetcher=get,online=True)
    first=o.observe(UID,URL,AUTH,clock()+18)[0]['check']
    clock.now+=2
    failed,hit=o.observe(UID,URL,AUTH,clock()+.5)
    assert not hit and failed['check']['diagnostic']['reason']=='job_deadline'
    assert failed['check']['previous_snapshot_id']==first['snapshot_id'] and failed['check']['snapshot_id'] is None
    assert failed['evidence'][0]['status']=='prior_observation_unavailable_now'
    restored,hit=o.observe(UID,URL,AUTH,clock()+18)
    assert not hit and restored['check']['status']=='changed_bytes'
    assert restored['check']['requires_review_after_change'] and restored['check']['version']==2
    assert store.get(first['snapshot_id'])['content_sha256']==hashlib.sha256(HTML).hexdigest()
    assert restored['evidence'][0]['status']=='unreviewed_observation'


def test_api_fresh_job_recovers_after_other_job_gets_truncated_budget(tmp_path,monkeypatch):
    """Actual ASGI POST/poll, scoped registry, real local tracer/guard, zero network."""
    clock,calls=Clock(),[]
    def get(_url,_origin,*,robots,timeout):
        calls.append((robots,timeout))
        if robots:
            clock.now+=3
            return transport.Reply(404)
        if len(calls)==2:
            clock.now+=timeout
            return transport.Reply(0,reason='time_budget_exhausted')
        return transport.Reply(200,HTML)
    class Catalog:
        meta={'catalog_sha256':'synthetic-budget-fixture'}
        row=dict(id=UID,name='Synthetic Budget Academy',official_url=URL,
                 website_status='registry_website',website_source_url='https://ror.org/'+UID[4:])
        def university(self,uid):return self.row if uid==UID else None
        def all_universities(self):return [self.row]
    cat=Catalog()
    ob=PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),Policy(wall_seconds=4),fetcher=get,online=True,clock=clock)
    manager=api.Jobs(ob)
    monkeypatch.setattr(api,'service',lambda:manager)
    monkeypatch.setattr(api,'catalog',lambda:cat)
    app=FastAPI();app.include_router(api.router,prefix='/v3')
    root=Path(__file__).resolve().parents[1]/'data'
    def frozen_hashes():return [hashlib.sha256((root/n).read_bytes()).digest() for n in ('catalog.json','global-research-seeds.json')]
    before=frozen_hashes()
    def run(client):
        made=client.post('/v3/research/jobs',json={'university_id':UID,'question':'What are the IELTS requirements?'})
        assert made.status_code==202
        for _ in range(1000):
            response=client.get(made.json()['status_url'])
            assert response.status_code==200 and response.headers['cache-control']=='no-store, private'
            row=response.json()
            if row['status'] not in ('queued','running'):return row
            time.sleep(.01)
        pytest.fail('local API budget scenario did not finish')
    try:
        with TestClient(app) as client:
            one=run(client);two=run(client)
    finally:
        manager.pool.shutdown(wait=True,cancel_futures=True)
    assert one['status']=='partial' and one['findings'][0]['status']=='unknown'
    assert one['source_checks'][0]['diagnostic']==dict(phase='page',reason='job_deadline',http_status=None,elapsed_ms=4000)
    c=two['source_checks'][0]
    assert not c['cache_hit'] and c['status']=='first_observation' and c['diagnostic']['phase']=='page'
    assert two['findings'][0]['status']=='unreviewed_observation' and c['fact_freshness']=='not_assessed'
    assert two['evaluation']['passed']==two['evaluation']['total']==5 and two['trace']['hosted'] is False
    assert calls==[(True,4),(False,1),(False,4)] and frozen_hashes()==before


def test_second_page_does_not_extend_origin_failure_or_imply_second_get(tmp_path):
    clock,calls=Clock(),[]
    def get(_url,_origin,*,robots,timeout):
        calls.append(robots)
        if len(calls)==1:return transport.Reply(429,reason='http_non_200')
        return transport.Reply(404) if robots else transport.Reply(200,HTML)
    o=PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),Policy(failure_ttl=90),clock=clock,fetcher=get,online=True)
    o.observe(UID,URL,AUTH,clock()+18)
    clock.now+=80
    other,hit=o.observe(UID,URL+'/other',AUTH,clock()+18)
    diag=other['check']['diagnostic']
    assert not hit and diag['robots_cache_hit'] and diag['http_status']==429
    assert diag['robots_checked_at'] and diag['phase']=='robots' and calls==[True]
    clock.now+=11
    recovered,hit=o.observe(UID,URL+'/other',AUTH,clock()+18)
    assert not hit and recovered['check']['status']=='first_observation'
    assert calls==[True,True,False]
