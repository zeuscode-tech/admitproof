#!/usr/bin/env python3
"""Independent real-data v3 HTTP acceptance (ASGI entrypoint, real compiled catalogues).

Run after reconcile_catalog.py. No live network. Applicant data is non-identifying;
workspace and research state use temporary SQLite files, never the deployment DB.
This complements, does not replace, browser, synthetic research transport, and v2 regressions.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,os,re,sqlite3,sys,tempfile,unicodedata
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
UJS='ror:03jc41j30';NWPU='ror:01y0j0j86';BUAA='ror:00wk2mp56';SJTU='ror:0220qvk04';OX='ror:052gg0110'

def require(ok,description):
    if not ok:raise AssertionError(description)

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalized(s):return ' '.join(re.sub(r'[^\w]+',' ',''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))).split())

class Acceptance:
    def __init__(self,client,seed,workspace_db):
        self.client=client;self.seed=seed;self.workspace_db=workspace_db;self.records=[]
        self.primary=seed['universities'];self.all=seed['universities']+seed['country_supplement'];self.byid={u['id']:u for u in self.all}
        self.indexed=next(u['id'] for u in self.primary if not u['verified_program_ids'] and u['id'] not in ('ror:05a28rw58',OX,'ror:042nb2s44'))
        self.profile={'residence_country':'KG','education_country':'KG','educational_background':'high_school','degree':'bachelor','discipline':'computer_science','intake':'2027-autumn','exam_results':[{'exam':'IELTS','score':6,'test_type':'academic'},{'exam':'CSCA','subjects':['mathematics'],'official_report':False}],'budget':{'amount':'20000','currency':'CNY','period':'annual_tuition'},'target_countries':['CN'],'scholarship_preference':'preferred'}
    def request(self,method,path,code=200,**kwargs):
        res=self.client.request(method,path,**kwargs)
        require(res.status_code==code,f'{method} {path.split("?")[0]} expected HTTP {code}, got {res.status_code}')
        return res
    def get(self,path,**params):return self.request('GET',path,params=params).json()
    def post(self,path,body,code=200,**kwargs):return self.request('POST',path,code,json=body,**kwargs).json()
    def case(self,ids,fn):
        try: detail=fn() or {};status='PASS'
        except (AssertionError,KeyError,TypeError,ValueError,IndexError,AttributeError) as error:
            # Assertions deliberately state no private tokens/payloads; structural exceptions are generic.
            detail={'failure':str(error) if isinstance(error,AssertionError) else f'contract mismatch: {type(error).__name__}'};status='FAIL'
        self.records.append({'ids':ids,'status':status,'evidence':detail});print(status,','.join(ids),json.dumps(detail,ensure_ascii=False),flush=True)
    def source_summary(self):
        health=self.get('/v3/health');c=self.get('/v3/catalog');cv=c['coverage']
        require(health['status']=='ok' and all(health['components'].values()) and health['fixture'] is False,'real combined v3 health is not ready')
        require(c['total']==1000 and c['indexed_total']==1053 and c['supplementary_total']==53 and c['is_fixture'] is False,'wrong real catalogue scope')
        require(c['catalog_sha256']==health['catalog_sha256'] and cv['verified_program_count']==5 and cv['partial_program_count']>=8,'catalogue evidence coverage incorrect')
        require(sum(x['ranked_count'] for x in c['countries'])==1000 and sum(x['supplementary_count'] for x in c['countries'])==53 and len(c['countries'])==122,'country counts inconsistent')
        require(cv['official_websites']==sum(bool(u['official_url']) for u in self.all),'registry link coverage inconsistent')
        index=self.get('/v3/universities/'+self.indexed);require(index['research_status']=='indexed' and index['programs']==[] and index['evidence']=={},'indexed university falsely contains verified admissions evidence')
        for uid in (UJS,NWPU,BUAA,SJTU):
            d=self.get('/v3/universities/'+uid);require(d['research_status']=='verified_programs' and d['programs'] and d['evidence'],'verified legacy route missing')
        return {'ranked':c['total'],'supplementary':c['supplementary_total'],'countries':len(c['countries']),'verified_programs':5,'partial_programs':cv['partial_program_count'],'registry_websites':cv['official_websites']}
    def paginate(self):
        rows=[]
        for page in range(1,12):
            d=self.get('/v3/universities',page=page,page_size=97,sort='rank');require(d['total']==1000 and d['page']==page and d['page_size']==97,'pagination total/page mismatch')
            require(d['has_next']==(page*97<1000),'has_next inconsistent')
            rows.extend(d['items'])
        require(len(rows)==1000 and len({u['id'] for u in rows})==1000,'real directory missing or duplicate rows')
        require([(u['id'],u['rank'],u['name'],u['country_code']) for u in rows]==[(u['id'],u['rank'],u['name'],u['country_code']) for u in self.primary],'API ranks/identity disagree with independently reconciled seed')
        supplement=self.get('/v3/universities',include_supplementary='true',page=11,page_size=100)
        require(supplement['total']==1053 and len(supplement['items'])==53 and all(u['is_supplementary'] for u in supplement['items']),'supplement labelled pagination mismatch')
        beyond=self.get('/v3/universities',page=12,page_size=100);require(beyond['items']==[] and not beyond['has_next'],'beyond-last must be empty')
        for params in ({'page':0},{'page_size':101},{'sort':'bad'},{'rank_min':50,'rank_max':20}):self.request('GET','/v3/universities',422,params=params)
        return {'rows_reconciled':len(rows),'supplement':len(supplement['items']),'invalid_boundary_rejections':4}
    def search(self):
        country='GB';expected={u['id'] for u in self.all if u['country_code']==country};d=self.get('/v3/universities',country=country,page_size=100)
        require(d['total']==len(expected) and {u['id'] for u in d['items']}==expected,'country filter mismatch')
        # A real non-ASCII original CWTS name, not selected from candidate API output.
        sample=next(u for u in self.primary if any(ord(c)>127 for c in u['name']) and len(u['name'])<90)
        for q in (sample['name'],sample['name'].upper(),normalized(sample['name'])):
            result=self.get('/v3/universities',q=q,page_size=100);require(sample['id'] in {u['id'] for u in result['items']},'international normalized query did not find known identity')
        ranged=self.get('/v3/universities',rank_min=951,rank_max=1000,page_size=100)
        require([u['rank'] for u in ranged['items']]==list(range(951,1001)),'rank boundary incorrect')
        for sort in ('name','country'):
            one=self.get('/v3/universities',country=country,page_size=100,sort=sort);two=self.get('/v3/universities',country=country,page_size=100,sort=sort)
            require({u['id'] for u in one['items']}==expected and one['items']==two['items'],'sort unstable or changes membership')
        combined=self.get('/v3/universities',country='CN',rank_max=100,degree='bachelor',discipline='computer_science',status='verified_programs',page_size=100)
        require(UJS in {u['id'] for u in combined['items']} and all(u['country_code']=='CN' and u['rank']<=100 and u['research_status']=='verified_programs' for u in combined['items']),'combined country/degree/discipline/rank/status intersection failed')
        unknown=self.get('/v3/universities',country='ZZ');require(not unknown['items'] and unknown['total']==0,'unknown country must be empty')
        hostile=self.get('/v3/universities',q="' OR 1=1 --",page_size=100);require(hostile['total']!=1000,'adversarial search returned unfiltered set')
        self.request('GET','/v3/universities',422,params={'q':'x'*121})
        levels={}
        for deg in ('bachelor','master','phd'):
            req=self.get('/v3/universities',degree=deg,page_size=100);levels[deg]=req['total'];require(req['total']>0,'requested academic level has no documented catalogue entries')
            for item in req['items']:
                detail=self.get('/v3/universities/'+item['id']);require(any(p['degree']==deg for p in detail['programs']),'degree filter invented undocumented programme')
        return {'known_country_count':len(expected),'unicode_queries':3,'rank_range':50,'combined_results':combined['total'],'documented_level_university_counts':levels}
    def map_check(self):
        m=self.get('/v3/map',include_supplementary='true');n=self.get('/v3/map',include_supplementary='false')
        exp={u['id'] for u in self.all if u['latitude'] is not None and u['longitude'] is not None};exp_top={u['id'] for u in self.primary if u['latitude'] is not None and u['longitude'] is not None}
        require({u['id'] for u in m['markers']}==exp and m['total']==1053 and m['plotted']==len(exp),'full map/registry coordinate membership mismatch')
        require({u['id'] for u in n['markers']}==exp_top and n['total']==1000 and n['plotted']==len(exp_top),'ranked-only map membership mismatch')
        require(sum(x['ranked_count'] for x in m['countries'])==1000 and sum(x['supplementary_count'] for x in m['countries'])==53,'map country metadata disagreement')
        return {'map_all':len(exp),'map_top':len(exp_top),'missing_coordinates':m['missing_coordinates']}
    def compare(self):
        d=self.post('/v3/compare',{'university_ids':[UJS,NWPU,self.indexed],'profile':self.profile});rows={u['university']['id']:u for u in d['results']};require(set(rows)=={UJS,NWPU,self.indexed},'compare selection changed')
        a,b,c=(rows[x] for x in (UJS,NWPU,self.indexed))
        require(a['eligibility']=='unmet_requirements' and any(x['kind']=='ielts_overall_min' for x in a['eligibility_details']['unmet']),'Jiangsu strict >6.0 threshold lost')
        require(any(x['kind']=='ielts_overall_min' for x in b['eligibility_details']['confirmed']) and any(x['kind']=='ielts_component_min' for x in b['eligibility_details']['unknown']),'NWPU overall threshold or unknown components wrong')
        require(c['eligibility']=='insufficient_evidence' and c['index_only'] is True and c['legacy_checks'] is None,'indexed university eligibility fabricated')
        require(all(x['admission_probability'] is None and x['discretionary_admission']=='not_determined' for x in rows.values()),'admission probability or guarantee exposed')
        refs=0
        for uid,item in rows.items():
            evidence=self.get('/v3/universities/'+uid)['evidence']
            groups=[*item['reasons'],*(z for k in ('confirmed','unmet','unknown') for z in item['eligibility_details'][k])]
            for row in groups:
                for ref in row.get('evidence_ids',[])+row.get('context_evidence_ids',[]):
                    require(ref in evidence and evidence[ref]['source_url'].startswith('https://') and evidence[ref]['locator'] and evidence[ref]['checked_at'],'dangling/missing scoped evidence reference');refs+=1
        changed=copy.deepcopy(self.profile);changed['degree']='master';changed['intake']='2028-autumn'
        new=self.post('/v3/compare',{'university_ids':[UJS,NWPU],'profile':changed})
        require(all(r['eligibility']=='insufficient_evidence' and not r['scoped_program_ids'] and r['legacy_checks'] is None for r in new['results']),'old undergraduate verdict reused for new intake/degree')
        voc=copy.deepcopy(self.profile);voc['educational_background']='vocational_college'
        qualification=self.post('/v3/compare',{'university_ids':[UJS,NWPU],'profile':voc})
        require(all(any(x['kind']=='diploma_accepted' for x in item['eligibility_details']['unknown']) for item in qualification['results']),'unverified vocational equivalence promoted to known eligibility')
        return {'compared':3,'decisive_and_contextual_reference_checks':refs,'strict_threshold_and_scope_change':'passed','vocational_equivalence':'unknown'}
    def recommend_profile(self):
        d=self.post('/v3/recommend',{'profile':self.profile,'university_ids':[UJS,self.indexed],'limit':2});require(len(d['results'])==2,'recommendation selection lost')
        rows={x['university']['id']:x for x in d['results']};unknown=rows[self.indexed]
        require(unknown['eligibility']=='insufficient_evidence' and 'annual_tuition_budget' in unknown['preference_match']['unknown'] and unknown['admission_probability'] is None,'indexed budget/eligibility guessed')
        for p in ({'exam_results':[{'exam':'IELTS','score':9,'components':{'reading':5.5,'writing':5.5,'speaking':5.5,'listening':5.5}}]}, {'grades':[{'label':'Test grade','score':6,'scale':5}]},{'applicant_email':'independent-profile-fixture'+'@'+'example.invalid'}):
            r=self.request('POST','/v3/recommend',422,json={'profile':p,'limit':2});require('independent-profile-fixture' not in r.text,'validation echoed synthetic PII marker')
        z=self.post('/v3/recommend',{'profile':{'budget':{'amount':'0','currency':'CNY','period':'annual_tuition'},'exam_results':[{'exam':'CSCA','subjects':['mathematics'],'subject_scores':{'mathematics':0}}]},'university_ids':[UJS],'limit':1})
        require('annual_tuition_budget' in z['results'][0]['preference_match']['unmet'] or 'annual_tuition_budget' in z['results'][0]['preference_match']['unknown'],'legitimate zero budget was converted into sufficient funds')
        return {'recommendation_count':len(rows),'invalid_profile_rejections':3,'zero_budget_distinct':'passed'}
    def finance(self):
        req={'profile':self.profile,'university_ids':[UJS,NWPU,BUAA,SJTU,self.indexed,OX]}
        d=self.post('/v3/finance',req);items={x['program_id']:x for x in d['items']};a=items['ujs-cst'];s=items['sjtu-gc-cst'];x=items[None]
        require(a['tuition']['amount']=='20000' and a['tuition']['currency']=='CNY' and a['tuition']['period']=='academic_year','Jiangsu tuition source amount/period mismatch')
        require(a['proof_of_funds']['amount']=='5000' and a['proof_of_funds']['currency']=='USD' and a['proof_of_funds']['strength']=='recommended','separate recommended proof-of-funds lost')
        nw=items['nwpu-cst']['proof_of_funds'];be=items['buaa-cst']['proof_of_funds']
        require(nw['amount']=='5000' and nw['currency']=='USD' and nw['strength']=='mandatory' and nw['statement_months']==6 and nw['document_required'] is True,'NWPU mandatory balance and six month document scope lost')
        require(be['amount']=='120000' and be['currency']=='CNY' and be['strength']=='mandatory' and be['document_required'] is True and 'guarantor_bank_deposit_certificate' in be['accepted_documents'],'Beihang guarantor evidence conflated or omitted')
        require(a['budget_status']=='within_budget' and a['total_cost'] is None and a['exchange_rate_used'] is None,'tuition-only budget compared with invented total/FX')
        require(s['scholarship']['amount'] is None and s['scholarship']['status']=='conflict' and s['scholarship']['deducted_from_budget'] is False,'scholarship conflict silently resolved')
        require({c['amount'] for c in s['scholarship']['conflicts']}=={'1000','1100'},'source conflicting scholarship amounts not retained')
        require(x['tuition']['amount'] is None and x['proof_of_funds']['amount'] is None and x['budget_status']=='unknown','missing money treated as actual amount')
        ox=items['oxford-msc-advanced-cs'];require(ox['tuition']['status']=='conditional_rate' and ox['tuition']['amount'] is None and ox['living_expenses']['period']=='month' and ox['living_expenses']['status']=='estimate','conditional tuition/living estimate roles conflated')
        fx=copy.deepcopy(self.profile);fx['budget']['currency']='KGS';row=self.post('/v3/finance',{'profile':fx,'university_ids':[UJS]})['items'][0]
        require(row['budget_status']=='unknown' and row['exchange_rate_used'] is None,'unsourced currency conversion')
        within=self.post('/v3/finance',{'profile':self.profile,'university_ids':[UJS,NWPU,SJTU,self.indexed],'budget_filter':'within_budget'})
        require(all(x['budget_status']=='within_budget' for x in within['items']),'budget filter wrong')
        require(all(x['scholarship']['award_status']=='not_determined' for x in d['items']) and d['personal_awards_confirmed']==0,'unawarded scholarship presented as awarded')
        return {'typed_finance_rows':len(d['items']),'conflicting_allowances':2,'within_budget_rows':len(within['items']),'no_fx_or_total_cost':'passed'}
    def workspace(self):
        a=self.post('/v3/workspace',{},201);b=self.post('/v3/workspace',{},201)
        ta=a['token'];tb=b['token'];require(ta!=tb and len(ta)==43 and len(tb)==43,'workspace capability insufficient/duplicate')
        ha={'Authorization':'Bearer '+ta};hb={'Authorization':'Bearer '+tb};s=a['workspace']
        app={'university_id':BUAA,'program_id':'buaa-cst','status':'preparing','completed':[]}
        body={'revision':s['revision'],'profile':self.profile,'saved':[UJS,NWPU],'applications':[app],'notes':[{'university_id':BUAA,'text':'Verify the published document checklist and funding date.'}],'research':[]}
        w=self.request('PUT','/v3/workspace',headers=ha,json=body).json()
        require(w['revision']==2 and w['saved']==[UJS,NWPU] and w['profile']['target_countries']==['CN'],'stored real workspace profile/shortlist lost')
        other=self.request('GET','/v3/workspace',headers=hb).json();require(other['saved']==[] and other['applications']==[],'cross-capability workspace leak')
        fresh=self.request('GET','/v3/workspace',headers=ha);require(fresh.json()==w and 'no-store' in fresh.headers['cache-control'],'progress not durable across HTTP reload')
        for mutation in ({'saved':[UJS,UJS]},{'saved':['ror:zzzzzzzzz']},{'notes':[{'university_id':BUAA,'text':'private-workspace-fixture'+'@'+'example.invalid'}]}):
            r=self.request('PUT','/v3/workspace',422,headers=ha,json={**body,'revision':2,**mutation});require('private-workspace-fixture' not in r.text,'workspace reflected synthetic private value')
        require(self.request('GET','/v3/workspace',headers=ha).json()==w,'invalid update modified workspace')
        self.request('PUT','/v3/workspace',409,headers=ha,json=body)
        plan=self.request('GET','/v3/workspace/plan',headers=ha).json();row=next(u for u in plan['universities'] if u['university_id']==BUAA)
        require(row['checklist'] and row['next_actions'] and row['unresolved'] and row['status']=='preparing','source-based application roadmap incomplete')
        sourced=next(x for x in row['checklist'] if x.get('source_url'));require(sourced.get('evidence_id') and sourced['source_url'].startswith('https://'),'document source absent')
        require(any(x['university_id']==BUAA and x['date']=='2027-05-30' for x in plan['calendar']),'verified original application deadline missing')
        app=dict(app,status='submitted',completed=[sourced['id']]);w2=self.request('PUT','/v3/workspace',headers=ha,json={**body,'revision':2,'saved':[NWPU],'applications':[app]}).json()
        exported=self.request('GET','/v3/workspace/export',headers=ha);out=exported.json();row=next(u for u in out['universities'] if u['university_id']==BUAA)
        require('attachment' in exported.headers['content-disposition'] and out['revision']==w2['revision'] and row['status']=='submitted' and row['progress']['completed']>=1,'download deviates from saved tracker/checklist')
        require(ta not in exported.text and tb not in exported.text and row['sources'] and row['notes'],'export leaked capability or omitted source/note')
        with sqlite3.connect(self.workspace_db) as db:
            records=db.execute('SELECT capability_digest,payload FROM applicant_workspace_v1').fetchall()
            require(all(len(k)==64 and ta not in k+p and tb not in k+p for k,p in records),'private DB stored raw workspace capability')
        require(self.workspace_db.stat().st_mode&0o077==0,'workspace database mode not owner-only')
        self.request('GET','/v3/workspace',401);self.request('GET','/v3/workspace',404,headers={'Authorization':'Bearer '+'x'*43})
        self.request('DELETE','/v3/workspace',409,headers=ha,params={'revision':2});self.request('DELETE','/v3/workspace',204,headers=ha,params={'revision':w2['revision']});self.request('GET','/v3/workspace',404,headers=ha)
        require(self.request('GET','/v3/workspace',headers=hb).json()==other,'delete affected an unrelated workspace')
        return {'synthetic_sessions':2,'profile_persistence':'pass','source_checklist_progress':'pass','calendar_source_date':'pass','export':'pass','isolation_and_reset':'pass','manual_due_date':'not provided by backend contract; published dates only'}
    def adversarial(self):
        self.request('POST','/v3/workspace',403,headers={'Sec-Fetch-Site':'cross-site'},json={})
        self.request('POST','/v3/recommend',413,content=b'x'*(96*1024+1),headers={'Content-Type':'application/json'})
        self.request('GET','/v3/universities/test:nonexistent',404)
        self.request('POST','/v3/research/jobs',422,json={'university_id':UJS,'question':'What IELTS requirements?','url':'http://169.254.169.254/latest/meta-data/'})
        self.request('POST','/v3/recommend',422,content=b'{invalid json',headers={'Content-Type':'application/json'})
        return {'cross_site_mutation':'403','oversized_body':'413','unknown_university':'404','arbitrary_research_url':'422','malformed_json':'422'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=Path,default=ROOT/'backend/data/global-universities.json');p.add_argument('--global-db',type=Path,required=True);p.add_argument('--legacy-db',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args()
    seed=json.loads(a.seed.read_text());require(len(seed['universities'])==1000 and len(seed['country_supplement'])==53,'real seed required')
    # Do not let untrusted prior environment redirect these tests to a deployment database.
    with tempfile.TemporaryDirectory(prefix='admitproof-v3-independent-') as tmp:
        path=Path(tmp);workspace=path/'workspace.sqlite3';
        os.environ.update(ADMITPROOF_GLOBAL_CATALOG=str(a.global_db.resolve()),ADMITPROOF_ALLOW_GLOBAL_FIXTURE='0',ADMITPROOF_CATALOG=str(a.legacy_db.resolve()),ADMITPROOF_WORKSPACE_DB=str(workspace),ADMITPROOF_RESEARCH_DB=str(path/'research.sqlite3'),ADMITPROOF_RESEARCH_NETWORK='off',FI_AUTO_INSTRUMENT='0',LITELLM_LOCAL_MODEL_COST_MAP='True')
        attempts=[]
        def no_egress(event,args):
            if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):attempts.append(event);raise RuntimeError('Independent ASGI acceptance forbids network')
        sys.addaudithook(no_egress);sys.path.insert(0,str(ROOT/'backend'))
        from fastapi.testclient import TestClient
        from admitproof_global.main import app
        before=digest(a.global_db);legacy_before=digest(a.legacy_db)
        with TestClient(app) as client:
            r=Acceptance(client,seed,workspace)
            for ids,fn in [(['CAT-08'],r.source_summary),(['SEARCH-01','SEARCH-02'],r.paginate),(['CAT-09','SEARCH-03','SEARCH-04','SEARCH-05','SEARCH-06','SEARCH-07'],r.search),(['CAT-10'],r.map_check),(['MATCH-02','MATCH-03','MATCH-04','MATCH-05','PROFILE-04'],r.compare),(['PROFILE-02','PROFILE-03','MATCH-01'],r.recommend_profile),(['MONEY-01','MONEY-02','MONEY-03','MONEY-04','MONEY-05','MONEY-06'],r.finance),(['PROFILE-01','PROFILE-05','APP-01','APP-02','APP-03','APP-05','APP-06','APP-07','APP-08'],r.workspace),(['SEC-02'],r.adversarial)]:r.case(ids,fn)
        result={'scope':'independent live ASGI request handling on real indexed data + isolated synthetic applicant sessions; no external network or public deployment','oracle_sha256':digest(HERE/'oracle-v3.json'),'dataset_sha256':digest(a.seed),'compiled_global_sha256':before,'compiled_legacy_sha256':legacy_before,'utc':datetime.now(timezone.utc).isoformat(),'catalogues_unchanged':before==digest(a.global_db) and legacy_before==digest(a.legacy_db),'network_attempts':len(attempts),'groups_passed':sum(x['status']=='PASS' for x in r.records),'groups_total':len(r.records),'checks':r.records}
        if a.output:a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print('real data acceptance',result['groups_passed'],'/',result['groups_total'],'groups; network',result['network_attempts'],'immutable catalogues',result['catalogues_unchanged'])
        return 0 if result['groups_passed']==result['groups_total'] and result['network_attempts']==0 and result['catalogues_unchanged'] else 1

if __name__=='__main__':raise SystemExit(main())
