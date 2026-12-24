import sys,hashlib,json,datetime,pathlib,importlib.metadata
from fastapi.testclient import TestClient
from admitproof_backend.main import app
def deny(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):raise RuntimeError("network blocked")
sys.addaudithook(deny)
files=sorted(pathlib.Path('admitproof_backend').glob('*.py'))+[pathlib.Path('data/catalog.json'),pathlib.Path('data/catalog.sqlite3')]
digest=lambda : {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
before=digest()
body={'program_ids':['nwpu-cst'],'profile':{'ielts_type':'academic','ielts_overall':9,'ielts_components':{k:5.5 for k in ['reading','writing','speaking','listening']}},'cycle':2027}
r=TestClient(app).post('/v1/compare',json=body)
a=r.json(); g=a['results'][0] if r.status_code==200 else {}
result={'recorded_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'request':{'path':'/v1/compare','method':'POST','body':body},'response':{'http':r.status_code,'headers':dict(r.headers),'catalog_version':a.get('catalog_version'),'catalog_sha256':a.get('catalog_sha256'),'trace_id':a.get('trace',{}).get('id'),'trace_tail':a.get('trace',{}).get('steps',[])[-2:],'ielts_checks':[x for x in g.get('checks',[]) if x['kind'].startswith('ielts')],'reported_ielts_facet':g.get('facets',{}).get('ielts'),'evidence':{k:v for k,v in a.get('evidence',{}).items() if k in ('nwpu.ielts','nwpu.components')},'error':a.get('detail')},'source_snapshot_sha256':before,'source_stable_for_request':before==digest(),'runtime':{p:importlib.metadata.version(p) for p in ['fastapi','pydantic','httpx','agent-learning-kit']},'expectation':'reject or unknown; no positive IELTS threshold conclusion with incompatible complete-band aggregate','network_observed':'no attempted connect/sendto/getaddrinfo'}
print(json.dumps(result,ensure_ascii=False,indent=2))
