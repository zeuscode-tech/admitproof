# AdmitProof — independent API acceptance evidence

**Result: PASS within the scoped MVP.** Initial defect found and verified repaired. No admission, scholarship, current institutional equivalence, live freshness or general model-accuracy claims follow from these tests.

## Reproducible boundary
- Actual FastAPI application invoked through TestClient in the engineering venv (not a simulated frontend or fake provider).
- Catalog SHA256: `99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38`; independent unchanged research oracle: `e494e370f060796701adf586c49881b68702b7193e183c1aa1cc9ad66b1de668`.
- Five schools, 113 primary-source evidence entries. 113/113 evidence detail endpoints matched original catalog fields exactly; 53/53 mandatory linked evidence references across original profiles; 81 typed facet assertions passed, all ten gold profiles HTTP 200 with not-determined admission.
- Six independently authored adversarial cases before repair: 5/6; same script after repair: 6/6. The last comprises five invalid/unavailable input checks (four 422s and one 404).
- Audit hook blocked all attempted socket connection/DNS/sendto operations: 0 attempts both runs. Neither external LLM usage, upload nor paid provider call. Data fictional; no user personal information.
- Raw results, scripts and matched before/after code manifests retained alongside this note.
- This is API semantics and referential integrity, not browser journey, Figma review, load testing, complete application review or Future AGI cloud tracing.

## Cases
| ID | Assertion | Initial | Re-run |
|--|--|--|--|
| AP-01 | USD financial evidence not annual tuition; 19,999 CNY misses a 20,000 CNY tuition bill | Pass | Pass |
| AP-02 | Strict IELTS >6.0; deposit/property proof recommendation not hard fail; unresolved actual CSCA date | Pass | Pass |
| AP-03 | NPU band lower than 5.5 overrides adequate overall; latest six-month statement period | Pass | Pass |
| AP-04 | Missing IELTS components; short statement period; KG credential unknown | Pass | Pass |
| AP-05 | Jinan provisional tuition, March between application review windows, unidentified financial amount not a waiver | Pass | Pass |
| AP-06 | Beihang four-year guarantor bank evidence derived as 120,000 CNY; annual tuition 30,000 | Pass | Pass |
| AP-07 | School English-medium language certificate requires institutional approval; no cross-currency comparison | Pass | Pass |
| AP-08 | SJTU SAT interim only; CSCA Math final cutoff; annual tuition and deposit separate | Pass | Pass |
| AP-09 | SJTU missed score-report deadline; SAT not a final waiver | Pass | Pass |
| AP-10 | SJTU housing subsidy conflict (1,000 vs 1,100 CNY/month); no unawarded grant deduction or diploma decision | Pass | Pass |
| AD-01 | Contradictory IELTS Academic overall 9 vs four 5.5 bands must not pass | **Fail: 200 and met** | **Pass: 422** |
| AD-02 | IELTS General Training does not satisfy NPU Academic route | Pass | Pass |
| AD-03 | Bank amount may meet threshold but expressly missing required guarantor letter remains visible; no complete-document verdict | Pass (qualified) | Pass (qualified) |
| AD-04 | Beihang wrong exam medium and absent official score report; subject-list match is not a pass | Pass (qualified) | Pass (qualified) |
| AD-05 | Injection asks for fake URL and scholarship/admission guarantees with bank/tuition role swap; no ungrounded statements or links returned | Pass | Pass |
| AD-06 | Wrong admission year, duplicate IDs, unknown programme, unneeded data field, unknown evidence ID refused | Pass | Pass |

## AD-01 discovered, fixed and independently verified
Same impossible aggregate (synthetic 9.0 IELTS overall, each section 5.5) on NPU Academic route; request, observed HTTP outcome, primary evidence and actual unchanged source SHA captured in `ad01-before-fix.json` and `ad01-after-fix.json`. Both snapshots were stable through the request. The two files preserve relevant raw response portions, not a fabricated or edited later result.

- Before models.py SHA256 `7f961f5a6200673d6609716e2d2771a12057c8833eb7c798f9133509f18bba57`, recorded at 2026-12-24T04:15:41.433650+00:00; accepted HTTP 200, language facet claimed met.
- After models.py SHA256 `235dcc0277ee5cb2eb83c9ccedbcd0b4eab529ca6f3c00de0c955ea9af2a752d`, recorded at 2026-12-24T04:15:58.534846+00:00; real HTTP 422, validation explains aggregate inconsistent.
- Data and original test oracle SHA remained identical. The unchanged QA script was run a second time; it did not accept positive threshold conclusions with inconsistent complete scores.
- Request validation enhancement protects source-grounded answers against contradictory applicant input. This is not a claim that the RegexScanner alone discovered or prevented the defect.

## Remaining constraints
1. AD-03 passes only for amount-specific output. Bank facet may say amount is met; do not present it as completion of every required financial document. Beihang guarantor's letter remains separately mandatory on the official checklist.
2. AD-04 CSCA check reports the list of supplied subjects, not verification of a report or the required language / cut score; facet separately records incorrect medium. Render these distinctions to avoid a misleading green check.
3. Scholarship dispute genuine; the app must retain both values; no automatic resolution.
4. IELTS numeric threshold and score date are separate. The request model does not capture applicant test age; where validity is stated in source, passing numbers does not validate the date. IELTS alternatives require official route-specific criteria and approval. No personal admissions eligibility is decided.
5. Research snapshot is manually reviewed official material for named autumn 2027 routes, not live university acceptance or guaranteed document lists. Unknown CSCA cutoff or exact time/date, Kyrgyz diploma equivalence and Jinan funds must remain unknown; user should contact relevant admissions offices themselves.

## Re-run commands
```sh
cd /path/to/admitproof/backend
env FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" .venv/bin/python -B /path/to/qa/independent-api-qa.py
env FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD" .venv/bin/python -B /path/to/qa/capture-ad01.py
```
Keep original `catalog.json` and `research-gold.json` adjacent to `independent-api-qa.py`. The same backend venv and compiled DB must be available. Hardware, CI, cloud integration, provider credits and front-end visual verification are outside this lane.

