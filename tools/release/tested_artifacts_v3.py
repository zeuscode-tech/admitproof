#!/usr/bin/env python3
"""Bind v3 actual real-catalogue/browser synthetic acceptance to exact tested Git source."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
from public_manifest import scan_file


def main():
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--sha',required=True);a=p.parse_args()
    repo=Path(__file__).resolve().parents[2];actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    if not re.fullmatch('[0-9a-f]{40}',a.sha) or actual!=a.sha:raise SystemExit('Exact tested SHA required')
    out=a.directory.resolve(strict=True);required={'catalog-reconciliation.json','real-api.json','research-loopback.json','catalog-update.json','browser-v3/manifest.json'};files=[]
    for path in sorted(out.rglob('*')):
        if path.is_symlink():raise SystemExit('Symlink in v3 evidence artifact')
        if not path.is_file():continue
        rel=path.relative_to(out).as_posix()
        if rel=='manifest.json':continue
        if rel not in required and not (Path(rel).parent.as_posix()=='browser-v3' and path.suffix=='.png'):raise SystemExit(f'Unexpected v3 artifact {rel}')
        findings=scan_file(path,rel)
        if findings:raise SystemExit('V3 artifact scan: '+', '.join(findings))
        files.append({'path':rel,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    if not required.issubset({e['path'] for e in files}):raise SystemExit('V3 acceptance evidence missing')
    c=json.loads((out/'catalog-reconciliation.json').read_text());r=json.loads((out/'real-api.json').read_text());b=json.loads((out/'browser-v3/manifest.json').read_text())
    if not(c['all_row_rank_identity_country_coordinate_checks']=='PASS' and c['ranked_entries']==1000 and c['distinct_institution_ids']==1053 and c['all_countries']==122 and c['dataset_sha256']==r['dataset_sha256']):raise SystemExit('Wrong/unreconciled actual global ranking')
    if not(r['groups_passed']==r['groups_total']>=9 and r['catalogues_unchanged'] is True and r['network_attempts']==0):raise SystemExit('Real API acceptance failed')
    update=json.loads((out/'catalog-update.json').read_text())
    if not(update['real_catalog_noop'] and update['real_seed_sha256']==c['dataset_sha256'] and update['synthetic_update']['stable_ids'] and update['synthetic_update']['invalid_rollback_preserved_db']):raise SystemExit('Catalog update/rollback gate failed')
    loopback=json.loads((out/'research-loopback.json').read_text())
    if not(loopback['passed']==loopback['total']==6 and loopback['catalog_sha256']==r['dataset_sha256'] and loopback['hosted'] is False):raise SystemExit('Research loopback workflow acceptance failed')
    if b.get('public') is not False or b['kind']!='frontend-global-v3-independent' or not all(x['result']=='pass' for x in b['results']):raise SystemExit('Missing real combined browser pass')
    shots={r['check'].removeprefix('screenshot ')+'.png':r['sha256'] for r in b['results'] if r.get('sha256')};pngs={Path(e['path']).name:e['sha256'] for e in files if e['path'].endswith('.png')}
    width_checks=[x for x in b['results'] if 'actual responsive heading and no page overflow' in x['check']]
    if len(width_checks)!=14*4 or len(pngs)<36 or shots!=pngs:raise SystemExit('Incomplete responsive/evidence screenshot manifest')
    (out/'manifest.json').write_text(json.dumps({'git_sha':actual,'scope':'actual local combined app and reconciled index; synthetic applicant/browser tests, no human study, public deployment or hosted service attestation','website_coverage':c['website_coverage'],'files':files},ensure_ascii=False,indent=2)+'\n')
    print(f'Exact SHA {actual}: real API {r["groups_passed"]}/{r["groups_total"]}, {len(width_checks)} screen-size checks, {len(pngs)} scanned screenshot hashes, {len(files)} evidence files')
if __name__=='__main__':main()
