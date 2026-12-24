"""Integration of source observation, program scope, real local SDK and privacy. Synthetic inputs."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import threading
import time
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from admitproof_global.research import api
from admitproof_global.research.api import Request,Jobs
from admitproof_global.research.observation import Policy,PublicObserver
from admitproof_global.research.registry import seeds,source_plan,SEED,SEED_SHA
from admitproof_global.research.robots import permission
from admitproof_global.research.store import Snapshots
from admitproof_global.research.transport import Reply
from admitproof_global.research.workflow import run

UID='ror:000000001'
HOME='https://www.academy.edu/'
INST={'id':UID,'name':'Synthetic Example Academy','official_url':HOME,'website_status':'registry_website','website_source_url':'https://ror.org/000000001'}
def stub(tmp_path,source,**kw):
    return PublicObserver(Snapshots(tmp_path/'public.sqlite3'),policy=Policy(**kw),fetcher=source,online=True)
def no_get(*args,**kw):raise AssertionError('No origin request should run')
def research(tmp_path,uid,pid,question,profile=None):
    return run(Request(university_id=uid,program_id=pid,question=question,profile=profile or {}),{'id':uid},PublicObserver(Snapshots(tmp_path/'sources.sqlite3'),online=False))

def test_checked_seed_integrity_and_coverage():
    assert hashlib.sha256(SEED.read_bytes()).hexdigest()==SEED_SHA
    rows=[s for srcs in seeds().values() for s in srcs]
    assert len(rows)==13 and len({s['program_id'] for s in rows})==8
    assert all(sum(len(e['excerpt'].split()) for e in s['evidence'])<=25 for s in rows)

def test_registry_requires_per_university_attestation_and_secure_origin():
    assert source_plan(INST)[0]==[{'url':HOME,'authority':'ror_registry_website','discovery':True}]
    for replacement in ({'website_status':'unknown'},{'website_source_url':'https://ror.org/000000002'},{'official_url':'https://github.com/any-campus'},{'official_url':'https://www.example.invalid/'}):
        assert source_plan({**INST,**replacement})[0]==[]
    assert source_plan({**INST,'official_url':HOME.replace('https:','http:')})[0][0]['url']==HOME

@pytest.mark.parametrize('rules,route,result',[
 ('User-agent: *\nDisallow: /admissions','/admissions','robots_disallowed'),
 ('User-agent: *\nDisallow: /*private*\nAllow: /private/public$','/private/public','allowed'),
 ('User-agent: *\nDisallow: /*private*\nAllow: /private/public$','/private/public/more','robots_disallowed'),
 ('User-agent: *\nDisallow: /\nUser-agent: AdmitProofResearch\nAllow: /','/admissions','allowed'),
 ('User-agent: AdmitProofResearch\nDisallow: /admin\nUser-agent: AdmitProofResearch\nDisallow: /docs','/docs','robots_disallowed'),
 ('User-agent: *\nCrawl-delay: 10','/admissions','robots_rate_limit_requires_operator'),
 ('User-agent: *\nAllow: /foo\nDisallow: /foo','/foo','allowed'),
])
def test_crawler_permissions(rules,route,result):
    assert permission(rules,'https://www.academy.edu'+route)==result

def test_retry_only_transient_and_cache_public_url(tmp_path):
    calls=[]
    def get(url,allowed,robots,timeout):
        calls.append(url)
        if robots:return Reply(404)
        if calls.count(url)==1:return Reply(503,reason='http_non_200')
        return Reply(200,b'<p>Annual tuition: USD 32,000 per year.</p>')
    o=stub(tmp_path,get);d=time.monotonic()+5
    one,hit=o.observe(UID,HOME,'ror_registry_website',d);two,hit2=o.observe(UID,HOME,'ror_registry_website',d)
    assert not hit and hit2 and one==two and one['check']['attempts']==2 and len(calls)==3
    assert one['evidence'][0]['claim_type']=='tuition' and ' ' not in one['check']['snapshot_id']

def test_prior_change_warning_survives_unchanged_and_unavailable(tmp_path):
    pages=[Reply(200,b'<p>IELTS Academic 6.0.</p>'),Reply(200,b'<p>IELTS Academic 7.0.</p>'),Reply(200,b'<p>IELTS Academic 7.0.</p>'),Reply(403,reason='http_non_200')]
    def get(url,allowed,robots,timeout):return Reply(404) if robots else pages.pop(0)
    o=stub(tmp_path,get,success_ttl=0,failure_ttl=0);result=[o.observe(UID,HOME,'ror_registry_website',time.monotonic()+5)[0] for _ in range(4)]
    assert [r['check']['requires_review_after_change'] for r in result]==[False,True,True,True]
    assert result[3]['check']['snapshot_id'] is None and result[3]['check']['previous_snapshot_id']==result[2]['check']['snapshot_id']
    assert result[3]['evidence'][0]['status']=='prior_observation_unavailable_now'

def test_singleflight_and_global_get_quota(tmp_path):
    lock=threading.Lock();calls=[]
    def get(url,allowed,robots,timeout):
        with lock:calls.append(url)
        time.sleep(.025);return Reply(404) if robots else Reply(200,b'<p>IELTS Academic 6.5.</p>')
    o=stub(tmp_path,get,max_gets_per_hour=2)
    with ThreadPoolExecutor(max_workers=2) as workers:
        pairs=list(workers.map(lambda _:o.observe(UID,HOME,'ror_registry_website',time.monotonic()+5),[0,1]))
    assert sorted(p[1] for p in pairs)==[False,True] and len(calls)==2
    other,_=o.observe(UID,HOME+'admissions','official_same_origin_admissions_link',time.monotonic()+5)
    assert other['check']['status']=='free_fetch_quota_exhausted' and len(calls)==2

def test_robots_deny_never_fetches_content(tmp_path):
    calls=[]
    def get(url,allowed,robots,timeout):calls.append(url);return Reply(200,b'User-agent: *\nDisallow: /')
    o=stub(tmp_path,get);res,_=o.observe(UID,HOME,'ror_registry_website',time.monotonic()+4)
    assert calls==[HOME+'robots.txt'] and not res['evidence'] and res['check']['status']=='robots_disallowed'

def test_two_programs_same_university_never_mix(tmp_path):
    mit='ror:042nb2s44'
    r=research(tmp_path,mit,'mit-eecs-phd','What is the application deadline?')
    f=next(f for f in r['findings'] if f['topic']=='deadline')
    assert f['status']=='conflict' and len(f['evidence_ids'])==2 and r['status']=='partial'
    assert all(e['program_name'].startswith('EECS') for e in r['evidence'])
    assert r['evaluation']['passed']==5 and r['evaluation']['hosted'] is False
    missing=research(tmp_path,mit,None,'What is the application deadline?')
    assert not missing['evidence'] and not missing['source_checks'] and len(missing['program_options'])==2

def test_profile_contradiction_prevents_observation_and_no_pii_in_metrics(tmp_path):
    re=research(tmp_path,'ror:052gg0110','oxford-msc-advanced-cs','My IELTS is 8.5; which tuition applies?',{'exam_results':[{'exam':'IELTS','score':'6.0','test_type':'academic'}]})
    assert re['clarification_questions'] and not re['source_checks'] and not re['evidence']
    assert all('8.5' not in json.dumps(re[key]) and '6.0' not in json.dumps(re[key]) for key in ('trace','evaluation'))
    assert len(re['trace']['spans'])==9 and all(s['span_id'] in {t['span_id'] for t in re['trace']['spans']} for s in re['steps'])

def test_old_intake_live_quarantined_and_not_compared(tmp_path):
    def get(url,allowed,robots,timeout):return Reply(404) if robots else Reply(200,b'<p>2024 intake: IELTS Academic 6.5.</p>')
    r=run(Request(university_id=UID,question='IELTS minimum?',profile={'intake':'2027-autumn','exam_results':[{'exam':'IELTS','score':'8.0'}]}),INST,stub(tmp_path,get))
    assert r['findings'][0]['status']=='different_intake' and r['evidence'][0]['status']=='different_intake_observation'
    assert len(r['source_checks'])==1 and r['source_checks'][0]['span_id'] in {s['span_id'] for s in r['trace']['spans']}

def test_live_entrypoint_job_follow_link_snapshot_demo(tmp_path,monkeypatch):
    class C:
        def university(self,uid):return INST.copy() if uid==UID else None
        def university_ids(self):return {UID}
        def programs(self,uid):return []
    def get(url,allowed,robots,timeout):
        if robots:return Reply(404)
        if url==HOME:return Reply(200,b'<p>University</p><a href="/admissions">Admissions</a>')
        return Reply(200,b'<p>IELTS Academic 6.5.</p>')
    svc=Jobs(stub(tmp_path,get));monkeypatch.setattr(api,'catalog',C);monkeypatch.setattr(api,'service',lambda:svc)
    from admitproof_global.main import app
    client=TestClient(app,raise_server_exceptions=False)
    start=client.post('/v3/research/jobs',json={'university_id':UID,'question':'Which IELTS minimum applies?','profile':{'degree':'bachelor'}})
    assert start.status_code==202,start.text
    url=start.json()['status_url'];limit=time.monotonic()+30
    while time.monotonic()<limit:
        got=client.get(url);data=got.json()
        if data['status'] not in ('queued','running'):break
        time.sleep(.02)
    assert got.headers['cache-control'].startswith('no-store') and data['status']=='partial'
    assert data['findings'][0]['status']=='unreviewed_observation' and len(data['source_checks'])==2
    evidence=data['evidence'][0];snap=client.get('/v3/research/snapshots/'+evidence['snapshot_id'])
    assert snap.status_code==200 and snap.json()['url']==HOME+'admissions' and snap.json()['content_sha256']==hashlib.sha256(b'<p>IELTS Academic 6.5.</p>').hexdigest()
    assert not set(snap.json())&{'profile','question','job_id','trace'}
    assert api.partially_researched_ids()=={UID} and svc.get('wrong') is None
    svc.pool.shutdown()

def test_toefl_question_value_conflict_is_clarified(tmp_path):
    out=research(tmp_path,'ror:052gg0110','oxford-msc-advanced-cs','My TOEFL score is 95. What are the fees?',{'exam_results':[{'exam':'TOEFL','score':87,'scale':120}]})
    assert 'differs' in out['clarification_questions'][0] and not out['source_checks'] and not out['evidence']

def test_amount_differences_do_not_overwrite_or_mix_currencies(tmp_path):
    def fetch(url,allowed,robots,timeout):
        return Reply(404) if robots else Reply(200,b'<p>Annual tuition: USD 30,000 per year.</p><p>Annual tuition: USD 34,000 per year.</p><p>Annual tuition: CAD 30,000 per year.</p>')
    r=run(Request(university_id=UID,question='Annual tuition fees?'),INST,stub(tmp_path,fetch))
    f=next(f for f in r['findings'] if f['topic']=='tuition')
    assert f['status']=='possible_difference' and len(f['evidence_ids'])==3 and r['evaluation']['passed']==5
    def other(url,allowed,robots,timeout):
        return Reply(404) if robots else Reply(200,b'<p>Annual tuition: USD 30,000 per year.</p><p>Annual tuition: CAD 38,000 per year.</p>')
    r=run(Request(university_id=UID,question='Annual tuition fees?'),INST,stub(tmp_path/'second',other))
    assert r['findings'][0]['status']=='unreviewed_observation'

def test_registry_http_is_only_tried_as_https():
    row={**INST,'official_url':'http://www.academy.edu/','website_status':'registry_http'}
    assert source_plan(row)[0][0]['url']=='https://www.academy.edu/'

def test_out_of_range_ielts_half_band_is_not_extracted():
    from admitproof_global.research.extract import parse_html
    assert parse_html(HOME,b'<p>IELTS Academic 9.5.</p>')['candidates']==[]

def test_egress_defaults_disabled(tmp_path,monkeypatch):
    monkeypatch.delenv('ADMITPROOF_RESEARCH_NETWORK',raising=False)
    observer=PublicObserver(Snapshots(tmp_path/'public.sqlite3'),fetcher=no_get)
    assert not observer.online
    res,_=observer.observe(UID,HOME,'ror_registry_website',time.monotonic()+2)
    assert res['check']['status']=='network_disabled' and not res['evidence']

def test_guard_rejects_citation_from_other_program_scope():
    from admitproof_global.research.instrument import evaluate_output
    wrong={'id':'h_test','status':'human_reviewed_context','source_url':'https://www.academy.edu/admissions/program-b'}
    result=evaluate_output({'evidence':[wrong],'findings':[{'status':'reviewed_context','evidence_ids':['h_test'],'detail':'Historical context only.'}],'next_steps':[],'source_checks':[]},{'https://www.academy.edu/admissions/program-a'})
    assert result['passed']==4 and result['total']==5 and not next(r for r in result['checks'] if r['name']=='sources_are_approved')['passed']
