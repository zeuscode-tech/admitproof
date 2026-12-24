# Public repository and reproducible release gate

This document describes a candidate workflow, not an assertion that GitHub CI or the hackathon submission has succeeded. The repository must be owned by the actual entrant, publicly visible for judging, and approved for publication and original-code licensing. The standalone demo uses no live credentials, paid providers or applicant information. Do not publish the shared parent workspace, unrelated repositories, or local application state.

## Clean local setup and verification

From a fresh release checkout, follow [README](../README.md) for Python 3.12 / Node 24 with locked dependencies. Python/Node package installation and Chromium installation require public package distribution access; runtime research, evaluation and tracing use only local resources. Keep both services bound to `127.0.0.1` and keep hosted telemetry disabled.

The release CI workflow is [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). It runs with read-only repository permissions, explicitly pins actions to upstream commits, never uses `pull_request_target`, has no repository/provider secrets, and disables persistent checkout credentials. Actual local evaluation and trace tests enforce zero network/provider activity. CI also runs all original pytest and npm tests, TypeScript, production Next build, the independent API and safety scripts, the expanded frozen evaluation, the offline source-observation tests, and real Chromium against loopback Next and FastAPI. A public GitHub Actions run is not evidence until it is green on the exact final SHA.

Run the additional checks after the local installation and build. `python` means the active backend environment, and existing demo services must be stopped before the integration smoke test.

```bash
# From the source checkout
python -B tools/release/public_manifest.py verify
python -B -m unittest discover -s tools/release -p 'test_*.py' -v
(cd tools/source-observation && python -B -m unittest -v)
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True NEXT_TELEMETRY_DISABLED=1
(cd backend && PYTHONPATH="$PWD" python -B ../qa/root-safety-check.py)
# Original independent API QA; explicit gate, not just an output file
(cd backend && PYTHONPATH="$PWD" python -B ../qa/independent-api-qa.py > /tmp/admitproof-independent-api.json)
python -B tools/release/assert_qa.py --report /tmp/admitproof-independent-api.json --reliability backend/data/reliability.json
# Expand the same independent, frozen oracle; keep its generated reports outside source
qa_tmp=$(mktemp -d)
cp qa/eval-v2/run_eval.py qa/eval-v2/oracle-v2.json qa/eval-v2/observations-valid.json qa/eval-v2/observations-invalid.json qa/eval-v2/baseline-report.json "$qa_tmp/"
python -B "$qa_tmp/run_eval.py" --backend "$PWD/backend" --db "$PWD/backend/data/catalog.sqlite3" --label candidate
export ADMITPROOF_INDEPENDENT_EVAL_DIR="$qa_tmp"
# Actual browser exercise, not preview-only
python -m pip install playwright==1.62.0
python -m playwright install chromium
bash tools/release/live_browser.sh /tmp/admitproof-live-evidence
```

If Chromium system libraries are missing, the official Linux Playwright command is `python -m playwright install --with-deps chromium` (may require system install permission); alternatively use a compatible already installed Chromium by setting `CHROMIUM` to its executable. CI installation is isolated and credential-free.

The expanded candidate evaluator runs against the exact same compiled SQLite bytes used by the server, not an independently compiled database that may differ across SQLite versions. All fresh reports, frozen oracle and synthetic overlays are isolated in one directory and the live server receives `ADMITPROOF_INDEPENDENT_EVAL_DIR`. The browser runner exercises the original smoke suite, expanded real local UI, and separately labeled synthetic source status via a newly started backend process.

The CI success artifact names the tested checkout: `admitproof-evidence-<full-git-sha>`. `manifest.json` records exact SHA and SHA-256 of independent API QA, independent safety QA, original and expanded Future AGI local evaluation reports/raw traces, and browser screenshots. The browser manifest distinguishes the explicitly fictional preview, injected failure, real local catalogue and measured local QA; do not misreport these as one test count, a live official source fetch or a hosted vendor dashboard. Raw server logs are intentionally excluded. The manifest checks exact SHA against `git rev-parse HEAD`; it cannot authenticate an old screenshot with a new SHA.

## Publication inventory

The public manifest contains only allowlisted source, documentation and small synthetic QA artifacts. Build caches, dependency directories, `.env` variants other than the verified frontend example, private key/credential files, machine-specific state, runtime database files, archives and videos are excluded. The compressed v2 raw output is scanned and included in the dedicated CI artifact, not the source tree. Never add an unreviewed `.gz`, `.zip`, `.mp4` or `.sqlite3` to Git. Source and raw artifact scans report only path, line and signature type; they cannot establish absence of arbitrary credentials or hidden PII. Manually review the actual video and screenshots, and confirm attribution rights before publication.

When changes stop, regenerate and verify the source manifest:

```bash
python -B tools/release/public_manifest.py write
python -B tools/release/public_manifest.py verify
```

If the release owner approves Git publication, stage only the manifest allowlist in the dedicated repository checkout (not its parent). Use `git add -f --pathspec-from-file=- --pathspec-file-nul` with the validated NUL-separated inventory, not `git add .`, because a few intentionally reviewed QA logs are otherwise ignored. First execute the `paths` command successfully to a fresh file outside the repository; verify that file matches the manifest and feed it to Git. After staging, run `python -B tools/release/public_manifest.py verify --tracked`. A tracked disallowed file, unknown file, path traversal, symlink, digest drift, signature match or PNG metadata fails the gate. If a scan fails, examine the named file locally, redact or omit private content, then rerun checks. Do not weaken checks or print a credential to a log.

Reproduce the exact historic baseline using the immutable source snapshot and the same evaluator as documented in [expanded oracle reproduction](../qa/eval-v2/README.md). Never compare different oracle revisions or treat previously passing original tests as failures merely because the expanded suite covers more requirements.

The manifest excludes its own hash to avoid self-reference. The Git commit and CI artifact bind all tracked files, including the manifest, to an immutable SHA. Historical baseline and candidate evidence retained in `qa/` are evidence for their labelled code/data revisions, not proof of the final SHA. Duplicate historical PNGs in separate directories are not separate unique screenshots or independent runs merely because their paths differ.

The entrant-approved [MIT license](../LICENSE) covers original code; it does not license linked university or vendor material. [Third-party notices](../THIRD_PARTY_NOTICES.md) preserve upstream and university rights. No publication, repository creation, deployment, external signup, or contest submission is executed by these scripts.

## Release verdict (manual, before submission)

- [ ] Entrant has approved public repository owner/name and original-code license.
- [ ] Complete repository and all changed artifacts verified, secret scanner clean with human review; public-view links open without edit permissions.
- [ ] Latest GitHub Actions run succeeds on exact final main SHA; attach exact CI link and artifact manifest.
- [ ] Real judge demo recorded against that same build; reviewed duration 2–3 minutes and no identifying UI/account data or credentials appear.
- [ ] Pitch and form accurately describe actual local Future AGI SDK modes, measured suite, source snapshot and limitations; no unconfirmed live hosted integration.
- [ ] Submission and links verified in the entrant's official dashboard, after owner approval. Confirm prize discrepancies separately; never assume winnings.
