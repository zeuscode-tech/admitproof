# AdmitProof — evidence-first admissions research

**Future AGI Hacks • Track 05 (Research and knowledge work)**

AdmitProof helps international applicants compare published university requirements, document needs, tuition, financial proof and scholarship information. It checks five English-taught undergraduate Computer Science programmes in China for autumn 2027. Every material conclusion links to reviewed official evidence, or explains why verification is still needed. It neither predicts admission nor promises scholarships or visas.

## Get started (local, no paid provider)

Prerequisites: Python 3.12 and Node.js 24 (Next.js supports Node 20.9+) (tested on Linux Python 3.12.16 / Node 24.24.0). First installation needs internet access to public package registries. The API's runtime research, evaluation, and trace use local resources only. No identity, keys, bank statements or paid account required.

Terminal 1 — backend:
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.lock
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True
python -m admitproof_backend.catalog --seed data/catalog.json --output data/catalog.sqlite3
python -m admitproof_backend.benchmark --output data/reliability.json
python -m pytest -q
# Exact expanded evaluation for this compiled database (temporary output, not submitted state)
qa_tmp=$(mktemp -d)
cp ../qa/eval-v2/run_eval.py ../qa/eval-v2/oracle-v2.json ../qa/eval-v2/observations-valid.json ../qa/eval-v2/observations-invalid.json ../qa/eval-v2/baseline-report.json "$qa_tmp/"
python -B "$qa_tmp/run_eval.py" --backend "$PWD" --db "$PWD/data/catalog.sqlite3" --label candidate
export ADMITPROOF_INDEPENDENT_EVAL_DIR="$qa_tmp"
export ADMITPROOF_SOURCE_OBSERVATIONS="$PWD/../qa/eval-v2/actual-source-observations-2026-12-24.json"
python -m uvicorn admitproof_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```
On Windows PowerShell, set `$env:FI_AUTO_INSTRUMENT='0'` and `$env:LITELLM_LOCAL_MODEL_COST_MAP='True'` instead of `export`. The additional expanded-eval commands use Bash syntax; Windows PowerShell users can create a temporary folder, copy the five runner/oracle/fixture/baseline files, run with absolute paths, then assign the two environment variables with `$env:`. Dependency lock tested on Linux; other platforms may require compatible wheels and are not yet verified.

Terminal 2 — frontend:
```bash
cd frontend
npm ci
export NEXT_TELEMETRY_DISABLED=1 ADMITPROOF_API_ORIGIN=http://127.0.0.1:8000
npm test
npm run typecheck
npm run build
npm start -- --hostname 127.0.0.1 --port 3000
```
Visit http://127.0.0.1:3000. The UI starts with a fictional sample profile. Use the comparison and inspect sources; `/preview` is an explicitly fictional UI fixture, never an automatic fallback.

## What is real?
- 5 reviewed programmes, 10 official URLs, 113 scoped evidence entries in a versioned JSON catalogue compiled into read-only SQLite.
- A local ML intent classifier drives bounded research steps, source retrieval, typed checks and conflict/unknown handling. This is not a live LLM. The system compares selected verified rules, not all eligibility criteria.
- Actual Future AGI Agent Learning Kit 0.3.8 local `equals` eval, RegexScanner guard, and FITracer/OpenTelemetry in-memory traces. No hosted Observe/Protect cloud claim, paid calls or external export. Hosted workspace access is pending.
- An optional, operator-only source-observation CLI in `tools/source-observation` is restricted to exact registered sources, does not update facts, and has 22 offline tests. Its initial three-probe sample and later real ten-source transport attempt could not resolve DNS in this environment; no HTTP response, source outage or factual freshness is claimed. Source-observation status is read-only and separate from admitted facts.

## Verification
- Backend: 69/69 pytest tests (45 original + 24 new). Original frozen Future AGI suite: 10/10 cases, 61/61 semantic field groups, 53/53 reference appearances, 4/4 intentionally invalid response controls; 10 local FITracer spans and 588 events, 0 network attempts. Independent API: 10/10 original + 6/6 adversarial, 113/113 evidence lookups and 53/53 required references. Separate independent safety: 246 assertions, including sanitized HTTP 422, source cross-checks, no-store and zero egress.
- **Expanded frozen independent Future AGI local evaluation:** actual historical software baseline 22/48 cases, 438/525 evaluator assertions; final local guarded candidate 48/48 cases, 525/525 assertions, including 212/212 typed fields and 96/96 references. The same unchanged 48-case oracle and approved catalogue were used in both. See [reproduction and exact source hashes](qa/eval-v2/README.md), [baseline](qa/eval-v2/baseline-report.json), [candidate](qa/eval-v2/candidate-report.json). Six separate supplementary local checks passed, including raw trace count consistency, source-state/fixture labels and privacy; 1,642 raw FI span events verified. No host calls, LLM calls, or network attempts in expanded evaluation.
- Frontend: **59/59** unit tests (43 preserved), TypeScript and production build. [Final mobile CI repair](qa/mobile-ci-fix/README.md): 23 legacy (including 3 new fallback-font regressions), 14 expanded real local, and 1 explicitly synthetic observation behavioural record; 31 generated PNG hashes verified, four current mobile diagnostic images retained. Actual widths 1440/1280/768/390/320 plus controlled 280/300/320 font-width diagnostics (33 combinations). The earlier [v2 evidence](qa/frontend-v2/README.md) and historical `qa/browser-agent/` and `qa/root-browser/` remain prior evidence, not current or independent unique screenshot counts.
- Source observation: 22/22 offline tests. A separately recorded real 10-source attempt had zero HTTP responses because local DNS could not resolve them. This does not assert a university outage or factual freshness; the app shows dated reviewed evidence, distinct observation state and human-review requirement. [Actual attempt](qa/eval-v2/actual-source-observations-2026-12-24.json).
- This is a curated synthetic benchmark against a previous software revision, **not** a general hallucination reduction, an admission outcome prediction, or comparison against GPT. Hosted access is pending. The local release evidence does not assert successful GitHub CI until both workflow jobs pass on the exact final main SHA.

Re-run independent QA from `backend/` after catalogue creation:
```bash
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONPATH="$PWD"
python -B ../qa/independent-api-qa.py
```
See frontend README for browser script. Use a working Chromium executable, e.g. set `CHROMIUM` to its path; add `--live` only against genuine Next + FastAPI. Keep fixture results separate from real catalogue tests.

## Public release and judge demo
- `docs/RELEASE.md` — clean-checkout CI, release manifest, security/QA evidence boundaries and publication checklist.
- `docs/DEMO-RECORDING.md` — 2:40 target recording plan using actual working application, local SDK traces and verified benchmark.
- `THIRD_PARTY_NOTICES.md` — upstream software and university content attribution; original-code MIT license and third-party exclusions.

## Documentation
- `docs/PRODUCT.md` — scope, acceptance and demo plan.
- `docs/ARCHITECTURE-AND-EVAL.md` — architecture and 22 scenario prompts (not all are executed test cases).
- `docs/PITCH.md` and `docs/CONTEST.md` — submission prep and jury Q&A; final application not submitted yet.
- `backend/CONTRACT.md`, `frontend/README.md`, `qa/Independent-QA.md` — API, run details and independent QA.

Reviewed source dates and citations are stored in the catalogue. The source snapshot is not a live admissions guarantee. AI coding assistance was used in development; no AI agents are registered as human teammates. No applicant identity or real data is included.
