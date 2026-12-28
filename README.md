# AdmitProof — global, evidence-first admissions research

**Future AGI Hacks • Track 05 (Research and knowledge work)**

AdmitProof helps international applicants discover universities, inspect published evidence, and organize their own applications. The global catalogue is based on the CWTS Leiden Ranking Open Edition 2026, ordered by the selected research-output indicator: 1,000 ranked institutions, with 53 separately labelled geographic representatives beyond rank 1,000. It covers 122 territories in the source dataset, not every political entity. Ranking and official registry metadata do **not** establish admission eligibility, teaching quality, or scholarship likelihood.

- **Global discovery:** `/global` — directory, map, degree/discipline preferences, comparison, shortlist, source-checking research advisor, finance and anonymous application planning.
- **Original verified evidence desk:** `/` — the existing five reviewed China undergraduate CS-related programmes for autumn 2027, with the original locked evidence and evaluation. Eight additional programme contexts are scoped partial research, not complete eligibility checks.
- **Trust:** unsupported facts remain unknown; changed or unavailable sources never silently rewrite approved claims. Tuition, living estimates, funding evidence, application fees and scholarships are distinct.

## Get started (local, no paid provider)

Prerequisites: Python 3.12 and Node.js 24 (Next.js supports Node 20.9+) (tested on Linux Python 3.12.16 / Node 24.24.0). First installation needs internet access to public package registries. Default runtime research, evaluation, and tracing use local resources; separately opt into bounded public official-source checks with `ADMITPROOF_RESEARCH_NETWORK=on`. No identity, keys, bank statements or paid account required.

Terminal 1 — backend:
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.lock
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True
python -m admitproof_backend.catalog --seed data/catalog.json --output data/catalog.sqlite3
python -m admitproof_backend.benchmark --output data/reliability.json
python -m admitproof_global.catalog --seed data/global-universities.json --output data/global-catalog.sqlite3
export ADMITPROOF_RESEARCH_NETWORK=off
python -m pytest -q
# Exact expanded evaluation for this compiled database (temporary output, not submitted state)
qa_tmp=$(mktemp -d)
cp ../qa/eval-v2/run_eval.py ../qa/eval-v2/oracle-v2.json ../qa/eval-v2/observations-valid.json ../qa/eval-v2/observations-invalid.json ../qa/eval-v2/baseline-report.json "$qa_tmp/"
python -B "$qa_tmp/run_eval.py" --backend "$PWD" --db "$PWD/data/catalog.sqlite3" --label candidate
export ADMITPROOF_INDEPENDENT_EVAL_DIR="$qa_tmp"
export ADMITPROOF_SOURCE_OBSERVATIONS="$PWD/../qa/eval-v2/actual-source-observations-2026-12-24.json"
python -m uvicorn admitproof_global.main:app --host 127.0.0.1 --port 8000 --no-access-log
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
Visit http://127.0.0.1:3000/global to explore the global platform. The anonymous workspace stores a local device copy and a capability-protected server copy; use export and clear controls. Free hosting can lose server state on restart, and cross-device synchronization is not promised. The original `/` starts with a fictional sample profile; `/preview` is an explicitly fictional UI fixture, never an automatic fallback.

## What is real?
- 5 reviewed programmes, 10 official URLs, 113 scoped evidence entries in a versioned JSON catalogue compiled into read-only SQLite.
- A local ML intent classifier drives bounded research steps, source retrieval, typed checks and conflict/unknown handling. This is not a live LLM. The system compares selected verified rules, not all eligibility criteria.
- Actual Future AGI Agent Learning Kit 0.3.8 local `equals` eval, RegexScanner guard, and FITracer/OpenTelemetry in-memory traces. A one-case, isolated synthetic [Future AGI Cloud Observe readback](qa/futureagi-hosted/README.md) was verified on 28 December (1 span / 24 events / $0 reported trace cost). Hosted eval and Protect were not run; the public demo does not export traffic.
- An optional, operator-only source-observation CLI in `tools/source-observation` is restricted to exact registered sources, does not update facts, and has 22 offline tests. Its initial three-probe sample and later real ten-source transport attempt could not resolve DNS in this environment; no HTTP response, source outage or factual freshness is claimed. Source-observation status is read-only and separate from admitted facts.

## Original v2 verification (frozen historical results)
- Backend: 69/69 pytest tests (45 original + 24 new). Original frozen Future AGI suite: 10/10 cases, 61/61 semantic field groups, 53/53 reference appearances, 4/4 intentionally invalid response controls; 10 local FITracer spans and 588 events, 0 network attempts. Independent API: 10/10 original + 6/6 adversarial, 113/113 evidence lookups and 53/53 required references. Separate independent safety: 246 assertions, including sanitized HTTP 422, source cross-checks, no-store and zero egress.
- **Expanded frozen independent Future AGI local evaluation:** actual historical software baseline 22/48 cases, 438/525 evaluator assertions; final local guarded candidate 48/48 cases, 525/525 assertions, including 212/212 typed fields and 96/96 references. The same unchanged 48-case oracle and approved catalogue were used in both. See [reproduction and exact source hashes](qa/eval-v2/README.md), [baseline](qa/eval-v2/baseline-report.json), [candidate](qa/eval-v2/candidate-report.json). Six separate supplementary local checks passed, including raw trace count consistency, source-state/fixture labels and privacy; 1,642 raw FI span events verified. No host calls, LLM calls, or network attempts in expanded evaluation.
- Frontend: **59/59** unit tests (43 preserved), TypeScript and production build. [Final mobile CI repair](qa/mobile-ci-fix/README.md): 23 legacy (including 3 new fallback-font regressions), 14 expanded real local, and 1 explicitly synthetic observation behavioural record; 31 generated PNG hashes verified, four current mobile diagnostic images retained. Actual widths 1440/1280/768/390/320 plus controlled 280/300/320 font-width diagnostics (33 combinations). The earlier [v2 evidence](qa/frontend-v2/README.md) and historical `qa/browser-agent/` and `qa/root-browser/` remain prior evidence, not current or independent unique screenshot counts.
- Source observation: 22/22 offline tests. A separately recorded real 10-source attempt had zero HTTP responses because local DNS could not resolve them. This does not assert a university outage or factual freshness; the app shows dated reviewed evidence, distinct observation state and human-review requirement. [Actual attempt](qa/eval-v2/actual-source-observations-2026-12-24.json).
- This is a curated synthetic benchmark against a previous software revision, **not** a general hallucination reduction, an admission outcome prediction, or comparison against GPT. The independent curated benchmark remains local. The separate one-case hosted Observe proof is documented above. The local release evidence does not assert successful GitHub CI until both workflow jobs pass on the exact final main SHA.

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

## Global v3 documentation
- [v3.1 reliability and judge verification](docs/V3.1-RELIABILITY.md): explicit source-check diagnostics, evidence boundaries and hosted-check preparation; see the [verified synthetic cloud readback](qa/futureagi-hosted/README.md).
- [Product decisions and limitations](docs/V3-PRODUCT-DECISIONS.md), [acceptance boundaries](docs/V3-ACCEPTANCE.md) and [global API contract](backend/GLOBAL-CONTRACT.md).
- [Ranking data provenance](docs/data-provenance.md), [reviewed programme contexts](docs/V3-REVIEWED-SOURCES.md), [research agent operations](docs/V3-RESEARCH.md) and [workspace/finance contract](docs/V3-WORKSPACE-AND-FINANCE.md).
- [Pitch and real demonstration plan](docs/V3-PITCH.md).
- [Independent v3 test oracle](qa/eval-v3/README.md), [66-case local acceptance results](qa/eval-v3/acceptance-matrix.md) and [human usability protocol](qa/eval-v3/HUMAN-USABILITY.md). Human participants are explicitly deferred; automated synthetic tests are not human sessions.

## Original documentation
- `docs/PRODUCT.md` — scope, acceptance and demo plan.
- `docs/ARCHITECTURE-AND-EVAL.md` — architecture and 22 scenario prompts (not all are executed test cases).
- `docs/PITCH.md` and `docs/CONTEST.md` — submission prep and jury Q&A; final application not submitted yet.
- `backend/CONTRACT.md`, `frontend/README.md`, `qa/Independent-QA.md` — API, run details and independent QA.

Reviewed source dates and citations are stored in the catalogue. The source snapshot is not a live admissions guarantee. AI coding assistance was used in development; no AI agents are registered as human teammates. No applicant identity or real data is included.
