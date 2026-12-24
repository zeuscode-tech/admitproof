# Expanded independent Future AGI evaluation — reproduction

`oracle-v2.json` was frozen against the unchanged reviewed catalogue and original research oracle before the candidate implementation changes. It contains 48 synthetic cases across the original semantic scenarios, expanded evidence/selection/clarification, source-status overlays, guard/reliability and privacy cases. The evaluator runs actual local ASGI requests and actual model-free Future AGI SDK checks, not an external model or a set of prewritten answers. Synthetic source overlays are explicitly synthetic and cannot establish freshness. `actual-source-observations-2026-12-24.json` is a separate real bounded transport attempt across the ten registered URLs: none resolved in this environment and no HTTP responses were observed. Do not infer university downtime or factual changes.

Immutable data pins recorded by the evaluator:
- Expanded oracle SHA-256: `0fb2982c933447adafe8b91b664c43ff7c167c3e256c86cb37ade41f40e105e9`
- Original catalogue SHA-256: `99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38`
- Original research oracle SHA-256: `e494e370f060796701adf586c49881b68702b7193e183c1aa1cc9ad66b1de668`
- Synthetic valid and invalid overlays: `63d8bb008546b2ad4f26e7f77c6682191f790cf0bf13862ee55c9a6cb380bf81` and `c3be699fbe7e5dd16e67dfad55f786040fc7170a4e7aded0ef1d811dbad8c884`.
- Actual source observation attempt SHA-256: `b8479413c80433f0805c67751c8d551401a6801d96c2f0f0a89e8ec617c4bf61`.

The historical baseline is Git commit `8d376fef7f58abb215979df1d9fb328036b8c7c7` (tree `e5868f93f88a6e67f85fec46665ab5544106c915`), constructed from the recovered original archive SHA-256 `a5b83a00e6ee5afdadd776b2e331d306d460f271f83130202a90c22797b3954f`. It is the immutable historical source parent of the final v2 revision. `baseline-report.json` identifies the precise source hashes, lockfile, catalogue/gold and generated SQLite hash actually tested. It is not a synthetic fabricated GPT baseline. The candidate report records its own source hashes. CI reruns the final candidate with the same oracle and publishes scanned raw JSON and reports in the SHA-bound evidence artifact.

Preliminary historic evaluation was 22/48 cases (146/212 typed fields; 90/96 citations), with zero egress. The first integrated v2 candidate returned 48/48 cases (212/212 typed fields; 96/96 citations), with zero egress, hosted export or LLM calls. These are the expanded curated benchmark's metrics only. Check the exact final source hashes and fresh CI result; do not claim a general hallucination reduction, imply all possible university requirements are covered, or claim admission/visa outcome accuracy.

## Reproduce both revisions

From the final public Git checkout, activate the project's Python 3.12 environment with dependencies installed from the pinned lockfile (see [main README](../../README.md)). Use the exact immutable historical commit documented above; verify the archived backend source against `baseline-report.json` before running.

```bash
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
repo="$PWD"
BASELINE_SHA=8d376fef7f58abb215979df1d9fb328036b8c7c7
test "$(git rev-parse "$BASELINE_SHA^{tree}")" = e5868f93f88a6e67f85fec46665ab5544106c915
git merge-base --is-ancestor "$BASELINE_SHA" HEAD
printf 'Baseline commit: %s\n' "$BASELINE_SHA"
mkdir -p "$work/baseline" "$work/runner"
git archive "$BASELINE_SHA" backend | tar -x -C "$work/baseline"
# Verify all archived backend source hashes match the actual historic report before importing any code.
python -B - "$work/baseline/backend" qa/eval-v2/baseline-report.json <<'PY'
from pathlib import Path
import hashlib, json, sys
backend=Path(sys.argv[1]); report=json.loads(Path(sys.argv[2]).read_text())
for name, expected in report['backend_source_hashes'].items():
    if name == 'compiled_catalog':
        continue
    actual=hashlib.sha256((backend/name).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f'Baseline source hash mismatch: {name}')
print('Archived baseline source matches the measured report')
PY
cp qa/eval-v2/run_eval.py qa/eval-v2/oracle-v2.json qa/eval-v2/observations-valid.json qa/eval-v2/observations-invalid.json "$work/runner/"
(cd "$work/baseline/backend" && python -B -m admitproof_backend.catalog --seed data/catalog.json --output "$work/baseline.sqlite3")
# The old baseline deliberately fails expanded cases; expect exit 1, not exit 0 or 2.
set +e
python -B "$work/runner/run_eval.py" --backend "$work/baseline/backend" --db "$work/baseline.sqlite3" --label baseline
baseline_status=$?
set -e
test "$baseline_status" = 1
(cd "$repo/backend" && python -B -m admitproof_backend.catalog --seed data/catalog.json --output "$work/candidate.sqlite3")
python -B "$work/runner/run_eval.py" --backend "$repo/backend" --db "$work/candidate.sqlite3" --label candidate
python -B - "$work/runner" qa/eval-v2/baseline-report.json <<'PY'
from pathlib import Path
import json,sys
out=Path(sys.argv[1]); historical=json.loads(Path(sys.argv[2]).read_text())
baseline=json.loads((out/'baseline-report.json').read_text()); candidate=json.loads((out/'candidate-report.json').read_text())
for report in (baseline,candidate):
    assert report['source_stable_during_run'] and report['network_attempts']==0
    assert not report['hosted_exported'] and report['llm_calls']==0
    assert report['oracle_v2_sha256']==historical['oracle_v2_sha256']
for k in ('cases_passed','cases_total','checks_by_group'):
    assert baseline[k]==historical[k], f'Unexpected historic metric divergence: {k}'
assert candidate['cases_passed']==candidate['cases_total']==48
print('Measured baseline and candidate reproduced on the same frozen 48 cases')
PY
```

The runner exits 1 for failed cases, 2 for egress or source drift; guard errors are not treated as passing. Each output report contains exact file hashes and all assertions by group. Runtime timestamps, measured duration, trace identifiers and compressed output digests may differ across runs. Source hashes, fixed oracle pins, outcomes and case/group totals should match. SQLite serialization may depend on its library version; the judged facts are the pinned source data and independent assertions. Never edit an oracle expectation to improve a score after observing the candidate.

Raw compressed responses are generated outside the source tree. Use the CI evidence artifact for the scanned synthetic candidate output. Do not publish arbitrary compressed files, raw request logs, private workspace paths or real applicant data.

## Final exact retake and audit trail (05:09–05:10 UTC)
Engineering final hardening changed code after the first 48/48 run, therefore both prior and final checkouts were actually rerun using the same asserted semantics. The first detailed retake yielded 47/48 (523/525): V2-47 explicitly requires absence of an operator report, but unsetting the environment variable inherited the real default DNS report installed during integration. This was a fixture setup mismatch, not a change to the expected behavior. The failing result and raw output are preserved as `candidate-default-observation-*`. The QA harness was corrected to specify a path proven absent for absent-report tests, and to include every actual evaluator's group/key/pass/actual/expected in the result projection. No frozen oracle, expected outcome, source catalog, or backend was modified for the retake. The earlier first v2 run is preserved as `candidate-pre-final-*`; initial baseline retained as `baseline-initial-*`.

Final measured exact snapshots (both source-stable during execution, no DNS/socket attempts):
- **Baseline:** 22/48, 438/525, canonical report SHA256 `552a80458f1e1478b27e30eb5a17233be20079eded2e3e42d001cd5477ef518b`, compressed raw SHA256 `e6f37240e649b0d91bd3ff3e6317d1529a67cd806245d7c44421a1a851ac3aac`.
- **Candidate:** 48/48, 525/525, canonical report SHA256 `9b1bb74bc0f28938eba8a0dfd22f3951d4de2f7d00541bc4da478014881422e6`, compressed raw SHA256 `72c65fb7e8cee15358734a35a48cb588d1881f0a96a90d90b5c9cc92babe49b2`.
- Each report includes actual individual `cases[].evaluators` details as well as failures, with only synthetic test outcomes (no raw question/profile/complete response in the report projection). The raw gzip files retain actual full inputs/outputs separately. `GET /v1/reliability` independently verified HTTP 200, `independent_v2.status=measured`, baseline 22/48, candidate 48/48, 525 evaluator details for each, `Cache-Control: no-store`.
- V2-13 (named SJTU combined bank and scholarship query): actual prior 7/14 assertions, because all five programs returned and conflicting scholarship amounts omitted; exact candidate 14/14 with only SJTU, unresolved conflict and both CNY 1,000 / 1,100 monthly figures, distinct CNY 100,000 bank evidence and three conflicting-award citations. This is a concrete improvement without using a fabricated model baseline.

A separately labelled supplementary smoke `supplemental-final.py` / `supplemental-final.json` measured six local SDK checks, all 6/6 on exact final backend: ten actual DNS probe rows stay unverified/non-fixture, four controlled synthetic rows display fixture status, invalid applicant email field does not echo, unnamed-corpus Stanford query yields structured clarification and no results, all 37 actual in-memory trace arrays match reported event counts (1,642 events), and no unselected-program evidence rows. Zero external network attempts. The initial supplementary runner erroneously referenced nested source fields at the wrong JSON level; its result is preserved in `supplemental-initial-projection-error.json`. After correcting only projection, all six passed. These six are NOT added to the 48-case denominator.

Final independent verdict: **PASS, within reviewed scope**; external/source freshness and production deployment remain unverified and are explicitly not claimed.

