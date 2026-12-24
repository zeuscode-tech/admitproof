#!/usr/bin/env python3
"""Actual no-op catalogue build + isolated synthetic edition update/rollback.
Never edits the approved real ranking source or a deployed database.
"""
from pathlib import Path
import argparse,copy,hashlib,json,sys,tempfile
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'backend'))
from admitproof_global.catalog import compile_catalog,GlobalCatalog,CatalogInvalid

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args()
 seed=ROOT/'backend/data/global-universities.json';before=sha(a.db);first=compile_catalog(seed,a.db);require_unchanged=first['status']=='unchanged' and sha(a.db)==before
 assert require_unchanged,'exact real catalogue rebuild was not a no-op'
 with tempfile.TemporaryDirectory() as t:
  t=Path(t);f=t/'old.json';g=t/'new.json';bad=t/'invalid.json';db=t/'isolated.sqlite3'
  def row(k,n,rank,value):return {'id':'test:'+k,'name':n,'country_code':'US','country_name':'United States','rank':rank,'ranking_value':value,'official_url':None,'website_status':'not_available'}
  dat={'schema_version':1,'fixture':True,'ranking':{'edition':'explicit synthetic old edition','source_url':'https://example.edu/ranking','license':'CC0','license_url':'https://creativecommons.org/publicdomain/zero/1.0/','indicator':'synthetic','period':'synthetic','counting':'synthetic','observed_at_utc':'2026-12-24T00:00:00Z'},'universities':[row('a','Fictional A',1,100),row('b','Fictional B',2,90)]}
  f.write_text(json.dumps(dat));a0=compile_catalog(f,db,allow_fixture=True);old_hash=sha(f);old_db=sha(db)
  newer=copy.deepcopy(dat);newer['ranking']['edition']='explicit synthetic new edition';newer['universities']=[row('b','Fictional B',1,110),row('a','Fictional A revised',2,100)];g.write_text(json.dumps(newer))
  a1=compile_catalog(g,db,allow_fixture=True)
  with GlobalCatalog(db,allow_fixture=True) as c:
   assert c.university_ids()=={'test:a','test:b'};assert c.university('test:a')['name']=='Fictional A revised';assert c.university('test:b')['rank']==1
   assert c.meta['catalog_sha256']==sha(g) and c.meta['ranking']['edition']=='explicit synthetic new edition'
  assert a1['updated']==2 and a1['added']==0 and a1['removed']==0 and sha(f)==old_hash and sha(db)!=old_db
  invalid=copy.deepcopy(newer);invalid['universities'][1]['id']='test:b';bad.write_text(json.dumps(invalid));new_db=sha(db)
  try:compile_catalog(bad,db,allow_fixture=True)
  except CatalogInvalid:pass
  else:raise AssertionError('duplicate ID import did not fail closed')
  assert sha(db)==new_db,'invalid edition overwrote prior valid runtime catalogue'
  report={'real_catalog_noop':True,'real_seed_sha256':sha(seed),'real_db_sha256':before,'synthetic_update':{'added':a1['added'],'removed':a1['removed'],'updated':a1['updated'],'stable_ids':True,'old_source_unchanged':True,'invalid_rollback_preserved_db':True,'old_source_sha256':old_hash,'new_source_sha256':sha(g)},'limitation':'Runtime DB stores current indexed edition. Original prior source bytes remain independently traceable through saved source artifacts/history, not a UI for browsing all past ranking editions. Official research snapshots have separate bounded revision retention.','statuses':{'CAT-06':'PASS','CAT-07':'PASS'}}
 text=json.dumps(report,indent=2)+'\n'
 if a.output:a.output.write_text(text)
 print(text,end='')
if __name__=='__main__':main()
