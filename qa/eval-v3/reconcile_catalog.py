#!/usr/bin/env python3
"""Independent all-row ranking and ROR reconciliation from CC0 source extracts.

Does not import the production ingestion code, read a runtime DB as an oracle, or
contact 1,053 university sites. Original workbook optionally cross-checks extracted
metadata exactly; public CI can use the separately verified CC0 factual extract.
"""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import datetime,hashlib,json,re,unicodedata,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'backend/data/global-sources'
WORKBOOK_SHA='7a849143d8c24f58ecdfe0562cc521c0e81b7297a11679a6719f24930ef7bed9'
WORKBOOK_MD5='2af98924cd2b5372866776a81f12389f'
TOP_SHA='243e48bde0137339129b700f6c82fc2e0c0be0399990c5fc18ad8fbdc38ba94a'
SUP_SHA='a066eadfe3f97a557b6106d96990aefb271a307fb36bba23be7344b21915a06b'
ROR_MD5='5522990688eb1b94811a8145e131b41e'
XML={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
# Publisher's tooltip attributes truncate quoted names. Independently verified
# primary institutional ranking pages: /433, /976, /32054, plus workbook exact IDs.
EXCEPTIONS={
 433:('University of Campania "Luigi Vanvitelli"','02kqnpp86','Italy','1aclnwu'),
 976:('University of Medicine and Pharmacy "Carol Davila" Bucharest','04fm87419','Romania','1bjwy4s'),
 32054:('University of Prishtina "Hasan Prishtina"','05t3p2g92','Kosovo','1hwc4eq'),
}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise AssertionError(message)

def key(name):
    normalized=' '.join(unicodedata.normalize('NFKC',name).split())
    result=2166136261
    for value in normalized.encode('utf-8'):result=((result^value)*16777619)%2**32
    return result

def workbook_rows(path):
    require(sha(path)==WORKBOOK_SHA,'official workbook SHA mismatch')
    require(hashlib.md5(path.read_bytes()).hexdigest()==WORKBOOK_MD5,'publisher workbook MD5 mismatch')
    with zipfile.ZipFile(path) as book:
        require(sum(x.file_size for x in book.infolist())<2*1024*1024,'unexpected workbook size')
        strings=[''.join(t.text or '' for t in row.findall('.//x:t',XML)) for row in ET.fromstring(book.read('xl/sharedStrings.xml')).findall('x:si',XML)]
        rows=[]
        for row in ET.fromstring(book.read('xl/worksheets/sheet1.xml')).findall('.//x:sheetData/x:row',XML):
            cells=[]
            for cell in row.findall('x:c',XML):
                val=cell.findtext('x:v',None,XML);cells.append(strings[int(val)] if cell.get('t')=='s' and val is not None else val)
            rows.append(cells)
    require(rows[0]==['University','ROR ID','Country'],'unexpected workbook header')
    return rows[1:]

def extract_rows(path):
    doc=json.loads(path.read_text())
    if isinstance(doc,list):rows=doc
    else:
        require(doc.get('workbook_sha256')==WORKBOOK_SHA or doc.get('source_workbook_sha256')==WORKBOOK_SHA,'metadata extract does not identify exact workbook')
        rows=doc.get('rows') or doc.get('universities')
    require(isinstance(rows,list),'invalid metadata extract')
    if rows and isinstance(rows[0],dict):rows=[[r.get('name') or r.get('university'),r.get('ror_id') or r.get('ror'),r.get('country') or r.get('country_name')] for r in rows]
    return rows

def reconcile(source,seed,metadata=None):
    book=source/'cwts-2026-universities.xlsx';metadata=metadata or source/'cwts-2026-universities.json'
    original=workbook_rows(book) if book.exists() else None
    extracted=extract_rows(metadata) if metadata.exists() else None
    require(original is not None or extracted is not None,'official workbook or factual metadata extract required')
    if original is not None and extracted is not None:require(original==extracted,'extracted metadata differs from original workbook')
    rows=original if original is not None else extracted
    require(len(rows)==3049 and all(len(r)==3 for r in rows),'official ranking workbook universe count/columns drift')
    require(len({tuple(r) for r in rows})==3049 and len({r[1] for r in rows})==3049,'workbook contains duplicate identity')
    byhash=defaultdict(list)
    for row in rows:byhash[key(row[0])].append(tuple(row))
    top=source/'cwts-visible-top1000.txt';supp=source/'cwts-visible-country-supplement.txt'
    require(sha(top)==TOP_SHA and sha(supp)==SUP_SHA,'pinned publisher table capture changed')
    primary=[(n,*r.split(':')) for n,r in enumerate(top.read_text().strip().split(','),1)]
    extra=[tuple(r.split(':')) for r in supp.read_text().strip().split(',')]
    require(len(primary)==1000 and len(extra)==53,'source selection counts changed')
    expected=[]
    for rank,ident,amount,h,cc in primary+extra:
        rank,ident,amount=int(rank),int(ident),int(amount)
        matches=byhash[int(h,36)]
        if len(matches)==1:identity=matches[0]
        else:
            require(ident in EXCEPTIONS,'unmatched/ambiguous original visible row '+str(ident))
            n,ror,country,want=EXCEPTIONS[ident]
            require(want==h and [n,ror,country] in rows,'manual publisher exception mismatch '+str(ident))
            identity=n,ror,country
        name,ror,country=identity
        expected.append({'rank':rank,'cwts_id':ident,'ranking_value':amount,'ror_id':ror,'id':'ror:'+ror,'name':name,'country_name':country,'country_code':cc,'is_supplementary':rank>1000})
    require(len({x['id'] for x in expected})==1053 and len({x['cwts_id'] for x in expected})==1053,'duplicate real ranking IDs')
    require([x['rank'] for x in expected[:1000]]==list(range(1,1001)) and all(a['ranking_value']>=b['ranking_value'] for a,b in zip(expected,expected[1:])),'rank ordering drift')
    topcountries={x['country_code'] for x in expected[:1000]};suppcountries={x['country_code'] for x in expected[1000:]}
    require(len(topcountries)==69 and len(suppcountries)==53 and not topcountries&suppcountries,'country supplement selection changed')
    require({r[2] for r in rows}=={x['country_name'] for x in expected},'not all publisher countries represented')
    registry_path=source/'ror-v2.15-subset.json';registry=json.loads(registry_path.read_text())
    require(registry['source_archive_md5']==ROR_MD5 and '23500708' in registry['source_doi'] and registry['source_license']=='CC0-1.0','ROR version/license provenance changed')
    registry_rows=registry['rows'];lookup={r['id'].removeprefix('https://ror.org/'):r for r in registry_rows}
    require(len(lookup)==len(registry_rows)==1053 and set(lookup)=={r['ror_id'] for r in expected},'registry exact ID union mismatch')
    normalized=json.loads(seed.read_text());ranking=normalized['ranking'];prov=normalized['provenance']
    require(ranking['license']=='CC0-1.0' and ranking['year']==2026 and ranking['dataset_url']=='https://doi.org/10.5281/zenodo.23598718','CWTS edition/license mismatch')
    require(prov['workbook_sha256']==WORKBOOK_SHA and prov['workbook_md5']==WORKBOOK_MD5 and prov['ranking_table_snapshot_sha256']==TOP_SHA and prov['supplement_snapshot_sha256']==SUP_SHA,'catalog provenance hash mismatch')
    require(prov['ror']['subset_sha256']==sha(registry_path) and prov['ror']['source_archive_sha256']==registry['source_archive_sha256'] and prov['ror']['source_archive_md5']==ROR_MD5,'ROR subset/archive pin mismatch')
    actual=normalized['universities']+normalized['country_supplement']
    require(len(normalized['universities'])==1000 and len(normalized['country_supplement'])==53 and len(actual)==len(expected),'candidate source row count mismatch')
    differences=[];missing=[];historical=[];nonregistry=[]
    for a,e in zip(actual,expected):
        for field,want in e.items():
            if a.get(field)!=want:differences.append({'rank':e['rank'],'field':field})
        rid=e['ror_id'];r=lookup[rid]
        if a.get('ror_record_status')!=r['status'] or a.get('ror_country_code')!=(r['locations.geonames_details.country_code'] or None):differences.append({'rank':e['rank'],'field':'registry identity/status'})
        if a.get('ranking_source_url')!='https://open.leidenranking.com/ranking/2026/university/'+str(e['cwts_id']):differences.append({'rank':e['rank'],'field':'ranking source URL'})
        url=a.get('official_url')
        if not url:
            missing.append({'rank':e['rank'],'id':e['id'],'name':e['name'],'registry_status':r['status'],'supplementary':e['is_supplementary']})
        else:
            sites={s.strip() for s in re.split(r'[;|]',r['links.type.website']) if s.strip()}
            if url in sites:
                if a.get('website_source_url')!='https://ror.org/'+rid:differences.append({'rank':e['rank'],'field':'registry URL provenance'})
                if r['status']!='active':historical.append(e['id'])
            else:
                nonregistry.append({'rank':e['rank'],'id':e['id'],'source_url':a.get('website_source_url'),'status':a.get('website_status')})
                # Only the actual institution and documented primary source may be a manual override.
                # Explicit separately reviewed Zulia institutional publisher is the only known case.
                if not (rid=='04vy5s568' and url in ('http://www.luz.edu.ve/','http://www.luz.edu.ve','https://www.luz.edu.ve/','https://www.luz.edu.ve') and a.get('website_source_url','').startswith(('https://produccioncientificaluz.org/','https://www.ci2.cgai.udg.mx/','https://www.luz.edu.ve','https://luz.edu.ve'))):differences.append({'rank':e['rank'],'field':'unreviewed nonregistry website'})
        for field,column in [('latitude','locations.geonames_details.lat'),('longitude','locations.geonames_details.lng')]:
            try:want=float(r[column]);got=float(a[field]);matches=abs(got-want)<1e-7
            except (ValueError,TypeError,KeyError):matches=a.get(field) is None and not r.get(column)
            if not matches:differences.append({'rank':e['rank'],'field':field})
    require(not differences,'all-row detected mismatches: '+json.dumps(differences[:15]))
    missing_ranked=sum(not r['supplementary'] for r in missing)
    coverage=normalized['coverage']
    require(coverage['top1000_with_website']==1000-missing_ranked and coverage['all_with_website']==1053-len(missing),'website coverage count mismatch')
    report={'oracle_sha256':'79cfea564ab70c48ea37080398fb4ea9e21202955fb6155cb1c3b8fe6e16a991','dataset_sha256':sha(seed),'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'verification':'Independent local source mapping; no network/live reachability claim','workbook_original_verified':original is not None,'metadata_extract_bytes_match_original':True if original is not None and extracted is not None else None,'workbook_entries':len(rows),'ranked_entries':1000,'supplementary_entries':53,'distinct_institution_ids':len({r['id'] for r in actual}),'ranked_countries':len(topcountries),'all_countries':len(topcountries|suppcountries),'ranked_publications_first_last':[expected[0]['ranking_value'],expected[999]['ranking_value']],'source_hashes':{'workbook_sha256':WORKBOOK_SHA,'top_snapshot_sha256':TOP_SHA,'supplement_sha256':SUP_SHA,'ror_subset_sha256':sha(registry_path)},'all_row_rank_identity_country_coordinate_checks':'PASS','website_coverage':{'ranked_non_null':1000-missing_ranked,'all_non_null':1053-len(missing),'missing':missing,'inactive_historical_links':historical,'manually_reviewed_nonregistry':nonregistry,'live_reachability_not_verified':True},'statuses':{'CAT-01':'PASS','CAT-02':'PASS','CAT-03':'PASS','CAT-04':'PASS','CAT-05':'PASS' if not missing_ranked and not historical else 'BLOCKED_EXTERNAL'},'limitations':'Rank by published research indicator, not teaching or admission quality. ROR links and locations are metadata rather than live admissions evidence. Inactive historical or missing registry URLs remain explicit; separate primary-source/manual provenance for any override. GeoNames coordinate attribution CC BY 4.0.'}
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=SRC);p.add_argument('--seed',type=Path,default=ROOT/'backend/data/global-universities.json');p.add_argument('--metadata',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    r=reconcile(a.source,a.seed,a.metadata)
    out=json.dumps(r,ensure_ascii=False,indent=2)+'\n'
    if a.output:a.output.write_text(out)
    print(out,end='')

if __name__=='__main__':main()
