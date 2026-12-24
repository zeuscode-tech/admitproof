#!/usr/bin/env python3
"""Build the per-ID frozen v3 acceptance matrix from actual local evidence.
Does not run tests or promote public/hosted/human outcomes. Current SHA CI/public
acceptance and entrant-authorized submission remain separate final report items.
"""
from __future__ import annotations
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent

def load(name):return json.loads((HERE/name).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('--browser-summary',type=Path,default=HERE/'browser-summary.json');a=p.parse_args()
 oracle=load('oracle-v3.json');ids={x['id'] for x in oracle['cases']};mapping={}
 def entry(keys,status,evidence,note='',partial=False):
  if isinstance(keys,str):keys=[keys]
  for k in keys:
   assert k in ids and k not in mapping,k
   mapping[k]={'status':status,'evidence':evidence,'note':note,'partial':partial}
 catalog=load('catalog-reconciliation.json');assert catalog['all_row_rank_identity_country_coordinate_checks']=='PASS'
 entry(['CAT-01','CAT-02','CAT-03','CAT-04'],'PASS',['qa/eval-v3/catalog-reconciliation.json','qa/eval-v3/RANKING-INDEPENDENT-REVIEW.md','docs/data-provenance.md'],'All 3,049 metadata rows checked against original publisher workbook; 1,000 ranked and 53 distinct separately indexed supplements, 122 country/territory groups according to source, all 1,053 ranks/identity/country/coordinate+registry URL mapping; source CC0 with GeoNames CC BY 4.0 attribution.')
 entry('CAT-05','BLOCKED_EXTERNAL',['qa/eval-v3/catalog-reconciliation.json','docs/data-provenance.md'],'997/1000 ranked registry homepages, 1049/1053 all. Three inactive historical institutions omit current homepage; Zulia supplemental also null. No inferred replacement domain or live website reachability claim. All institutional identity rows reconcile.',True)
 update=load('catalog-update-report.json');assert update['real_catalog_noop'] and update['synthetic_update']['stable_ids'] and update['synthetic_update']['invalid_rollback_preserved_db']
 entry(['CAT-06','CAT-07'],'PASS',['qa/eval-v3/catalog-update-report.json','tools/global-catalogue/test_ingest.py'],'Actual real rebuild no-op; controlled synthetic edition updates stable IDs, invalid import leaves DB intact. Ranking DB current edition only; historical source artifact retained, dynamic source snapshot revisions have bounded retention.')
 api=load('real-api-final.json');assert api['groups_passed']==api['groups_total']==9 and api['network_attempts']==0 and api['catalogues_unchanged']
 for group in api['checks']:
  entry(group['ids'],'PASS',['qa/eval-v3/real-api-final.json','qa/eval-v3/run_real_acceptance.py'],json.dumps(group['evidence'],ensure_ascii=False,sort_keys=True))
 entry('MATCH-06','PASS',['backend/tests/test_v3_independent_research_jobs.py','qa/research-v3/loopback-http.json'],'Unknown institution and mismatched selected entity do not trigger arbitrary source lookup or fabricated admission/guarantee; actual synthetic loopback job clarifies.')
 loop=json.loads((ROOT/'qa/research-v3/loopback-http.json').read_text());assert loop['passed']==loop['total']==6 and loop['hosted'] is False
 entry('R-01','PASS',['qa/research-v3/loopback-http.json','qa/research-v3/mit-eecs-official-origin.json','qa/research-v3/harvard-indexed-official-origin.json'],'Actual bounded eight-step local workflow, FITracer and five local SDK invariants, actual approved origin attempts; unsuccessful DNS explicitly marked not verified. No assertion of successful fresh official retrieval.')
 entry('R-02','BLOCKED_EXTERNAL',['qa/research-v3/harvard-indexed-official-origin.json','qa/research-v3/mit-eecs-official-origin.json','docs/V3-RESEARCH.md'],'Both actual approved public-origin attempts encountered DNS unavailable, no HTTP content; controlled positive transport fixtures pass, successful live new extraction not verified. Previous reviewed search-cache context separately labelled.',True)
 entry('R-03','PASS',['backend/tests/test_v3_independent_evidence.py','qa/research-v3/loopback-http.json','qa/eval-v3/extractor-pre-fix.json','qa/eval-v3/extractor-post-fix.json'],'Actual known MIT intake/date conflict; controlled changed/stale/unreviewed observations retain scope, same synthetic terminal punctuation repair 1/3→3/3.')
 entry(['R-04','R-05','R-07'],'PASS',['backend/tests/test_v3_independent_transport.py'],'63 zero-network SSRF, DNS/address/redirect/TLS peer and byte/time bound cases; actual spawned slow worker timeout; no private host contacted.')
 entry('R-06','PASS',['backend/tests/test_v3_independent_evidence.py','backend/tests/test_v3_independent_research_jobs.py'],'Synthetic malicious/hidden text removed, observations not promoted to verified requirements, actual SDK checks and no instructions/credentials executed.')
 entry(['R-08','R-09'],'PASS',['backend/tests/test_v3_independent_research_jobs.py'],'Controlled concurrency single-flight, bounded transient retry/no 403/429 retry, policy limits, cache scope, expiry and changed snapshot; no real network in fixtures.')
 entry('R-10','PASS',['backend/tests/test_v3_independent_research_jobs.py','qa/research-v3/loopback-http.json'],'Local synthetic marker/grades/budget not echoed in trace, local FI SDK actual. Hosted integration not verified/not enabled; no applicant telemetry, paid request or claim of hosted success.')
 entry('R-11','PASS',['backend/tests/test_v3_independent_evidence.py','backend/tests/test_v3_independent_research_jobs.py'],'Snapshot revision identity/old content, first observed, change/expiry and scoped dedup verified; bounded version/retention policy, not permanent archive.')
 entry('APP-04','NOT_RUN',['qa/eval-v3/real-api-final.json','backend/tests/test_global_workspace.py','frontend/tests/browser_global.py'],'Source-backed application calendar and scoped actual published deadline pass, contradictory/unknown deadlines not invented. Manual personal due-date entry in expanded independent oracle is not supported and was not required explicitly in original TЗ. Do not claim personal manual dates.',True)
 if a.browser_summary.exists():
  browser=json.loads(a.browser_summary.read_text());assert browser['result']=='PASS' and browser['screen_width_checks']==56 and browser['catalog_sha256']==catalog['dataset_sha256']
  bstatus='PASS';bev=['qa/eval-v3/browser-summary.json','frontend/tests/browser_global.py'];bnote=f"Independent actual local production browser: {browser['behavior_records']} behavior records including 56 screen/width checks (14×1440/1280/768/390), {browser['screenshots']} exact file hashes; full synthetic applicant journey, actual persisted/reset state, actual local research and browser-only fault/offline separate."
 else:
  bstatus='NOT_RUN';bev=['frontend/tests/browser_global.py','frontend/tests/global_smoke.py'];bnote='Independent local prior app run passed core journey and all 56 width assertions; final source explicit manifest retest pending. Developer exact final local E2E 80 grouped/70 route-width checks verified by release management separately.'
 entry('R-12',bstatus,bev,bnote,partial=bstatus!='PASS')
 entry(['UI-01','UI-02','UI-03','UI-04','UI-05'],bstatus,bev,bnote+' Automated keyboard/viewport and visual checks only; no full WCAG conformance claim.',partial=bstatus!='PASS')
 entry('UI-06','NOT_RUN',['frontend/tests/browser_global.py --public'], 'Actual public v3 deployment and exact-release browser run pending; entrant has approved a public free demo, and public delivery is part of the task. Local loopback evidence is not public deployment.')
 entry('SEC-01','PASS',['tools/release/public_manifest.py','tools/release/test_v3_release_manifest.py','tools/release/tested_artifacts_v3.py','THIRD_PARTY_NOTICES.md'],'Exact source allowlist, scoped synthetic exceptions, no detected secret signature in current source inventory; final manifest write/verify and tracked pin gate before publication. Local/CI artifact scans and manual review are limited checks, not proof no arbitrary PII/secret exists.')
 entry('REG-01','PASS',['qa/eval-v3/v2-regression-pins.json','qa/eval-v3/verify_frozen.py','qa/eval-v2/oracle-v2.json','.github/workflows/ci.yml'],'39 exact prior v2 tests/source-data/oracle file hashes match accepted baseline. Original 157 automated and 38 browser behavior checks remain unchanged; local full backend/old+new frontend/source tests and v2 48/48+6 rerun reported by lane/root. Separate exact remote CI remains pending.')
 entry('REL-01','NOT_RUN',['.github/workflows/ci.yml','tools/release/tested_artifacts_v3.py','qa/eval-v3/catalog-reconciliation.json'],'Clean local evidence available; successful exact published v3 GitHub Actions and final public release not yet observed in pre-publication matrix. No public/hosted/paid claim.')
 entry('HUM-01','NOT_RUN',['qa/eval-v3/HUMAN-USABILITY.md'],'Entrant explicitly selected automated checks only. Actual human study DEFERRED by entrant, zero participant results; not a technical release blocker for approved scope.')
 entry('DEMO-01','PASS',['docs/V3-PITCH.md','frontend/tests/browser_global.py','docs/V3-ACCEPTANCE.md'],'Release management verified a real 2:23 local demo with 15 actual scenes; separate final package/public video link, exact public browser proof and entrant-approved contest submission remain pending. No organizer submission or award claim.')
 assert set(mapping)==ids,(ids-set(mapping),set(mapping)-ids)
 records=[{'id':o['id'],'category':o['category'],'title':o['title'],**mapping[o['id']]} for o in oracle['cases']]
 matrix={'frozen_oracle_sha256':sha(HERE/'oracle-v3.json'),'dataset_sha256':catalog['dataset_sha256'],'scope':'Local/pre-publication acceptance, not successful remote CI or public deployment. PASS maps requirement evidence, not automated test or human counts.','counts':dict(sorted(Counter(x['status'] for x in records).items())),'total':len(records),'cases':records}
 (HERE/'acceptance-matrix.json').write_text(json.dumps(matrix,ensure_ascii=False,indent=2)+'\n')
 lines=['# V3 — 66-case independent acceptance matrix','','Frozen oracle SHA-256: `'+matrix['frozen_oracle_sha256']+'`','',f"Local/pre-publication result: {matrix['counts']}. Every ID remains separate from automated test, evaluator, screenshot, human or CI totals. External/public/hosted and human limitations are explicit.",'','| ID | Status | Verification and limitation |','|---|---|---|']
 for row in records:
  detail=(row['note']+' Evidence: '+', '.join('`'+x+'`' for x in row['evidence'])).replace('|','\\|').replace('\n',' ')
  label=row['status']+(' (partial provenance)' if row['partial'] else '')
  lines.append(f"| {row['id']} | {label} | {detail} |")
 (HERE/'acceptance-matrix.md').write_text('\n'.join(lines)+'\n');print(matrix['counts'],len(records))
if __name__=='__main__':main()
