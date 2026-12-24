"""Synthetic profile QA through a real ephemeral loopback HTTP server and compiled official data.
No external HTTP, user profile, personal trace payload or read capability is written to the report.
Run from repository root with PYTHONPATH=backend and the locked Python environment.
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path);arg=ap.parse_args()
    root=Path(__file__).resolve().parents[2]
    os.environ['ADMITPROOF_RESEARCH_NETWORK']='off';os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
    from admitproof_backend.catalog import compile_catalog as compile_v2
    from admitproof_global.catalog import compile_catalog as compile_v3
    import uvicorn
    with tempfile.TemporaryDirectory(prefix='admitproof-loopback-') as tmp:
        tmp=Path(tmp);v2=tmp/'v2.sqlite3';v3=tmp/'v3.sqlite3'
        compile_v2(root/'backend/data/catalog.json',v2)
        compile_v3(root/'backend/data/global-universities.json',v3)
        os.environ.update(ADMITPROOF_CATALOG=str(v2),ADMITPROOF_GLOBAL_CATALOG=str(v3),ADMITPROOF_RESEARCH_DB=str(tmp/'public.sqlite3'))
        from admitproof_global.main import app
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(64);port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='warning',lifespan='off'));worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);worker.start()
        def call(method,path,data=None):
            c=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
            try:
                c.request(method,path,body=json.dumps(data) if data is not None else None,headers={'Content-Type':'application/json'});r=c.getresponse()
                return r.status,json.loads(r.read()),r.getheader('Cache-Control')
            finally:c.close()
        try:
            deadline=time.monotonic()+15
            while not server.started:
                if time.monotonic()>deadline:raise TimeoutError('Server startup')
                time.sleep(.02)
            _,health,_=call('GET','/v3/health')
            assert health['status']=='ok' and health['ranked_total']==1000 and not health['fixture']
            cases=[
                ('official_cycle_conflict','ror:042nb2s44','mit-eecs-phd','What is the application deadline?',{},'conflict'),
                ('scoped_context_not_admission','ror:052gg0110','oxford-msc-advanced-cs','IELTS and tuition fees?',{'degree':'master','discipline':'computer_science','intake':'2027-autumn','exam_results':[{'exam':'IELTS','score':'6.5','test_type':'academic'}]},'reviewed_context'),
                ('unreviewed_indexed_institution','ror:03vek6s52',None,'IELTS language requirements?',{},'unknown'),
                ('structured_profile_disagreement','ror:052gg0110','oxford-msc-advanced-cs','My IELTS is 8.0; what language evidence do I need?',{'exam_results':[{'exam':'IELTS','score':'6.0','test_type':'academic'}]},'clarification'),
                ('selected_school_disagreement','ror:03vek6s52',None,'What IELTS is required at the University of Oxford?',{},'clarification'),
                ('reviewed_v2_threshold','ror:01y0j0j86','nwpu-cst','What IELTS score applies?',{'degree':'bachelor','intake':'2027-autumn','exam_results':[{'exam':'IELTS','score':'3.0','test_type':'academic'}]},'not_met'),
            ];result=[]
            for name,uid,pid,q,profile,expected in cases:
                post_status,started,_=call('POST','/v3/research/jobs',{'university_id':uid,'program_id':pid,'question':q,'profile':profile})
                if post_status!=202:raise AssertionError((name,'HTTP status',post_status))
                until=time.monotonic()+60
                while time.monotonic()<until:
                    status,out,cache=call('GET',started['status_url'])
                    if out['status'] not in ('queued','running'):break
                    time.sleep(.05)
                statuses=sorted({f['status'] for f in out['findings']})
                good=bool(out['clarification_questions']) and not out['source_checks'] and not out['evidence'] if expected=='clarification' else expected in statuses
                correlated=all(step['span_id'] in {s['span_id'] for s in out['trace']['spans']} for step in out['steps'])
                good=good and status==200 and cache.startswith('no-store') and out['evaluation']['passed']==5 and correlated and not out['trace'].get('hosted',True)
                if name=='official_cycle_conflict':good=good and len(out['findings'][0]['evidence_ids'])==2
                result.append(dict(case=name,passed=good,expected=expected,http_submit=post_status,http_read=status,terminal=out['status'],observed_statuses=statuses,citation_count=len(out['evidence']),sources=[c['status'] for c in out['source_checks']],local_spans=len(out['trace']['spans']),step_span_ids_matched=correlated,local_output_invariants_passed=out['evaluation']['passed']))
        finally:
            server.should_exit=True;worker.join(5);sock.close()
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'transport':'real local loopback HTTP','catalog_sha256':health['catalog_sha256'],'ranked':health['ranked_total'],'indexed':health['indexed_total'],'source_network':'intentionally disabled for deterministic checks','hosted':False,'synthetic_profiles':True,'cases':result,'passed':sum(c['passed'] for c in result),'total':len(result)}
    text=json.dumps(report,indent=2)+'\n'
    if arg.output:arg.output.write_text(text)
    else:print(text,end='')
    return int(report['passed']!=report['total'])
if __name__=='__main__':raise SystemExit(main())
