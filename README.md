> Historical baseline, preserved for the independent evaluation. Run the current main for the latest product; this archived version is not a deployed service.

# AdmitProof — evidence-first admissions research

**Future AGI Hacks • Track 05 (Research and knowledge work)**

AdmitProof helps international applicants compare published university requirements, document needs, tuition, financial proof and scholarship information. It checks five English-taught undergraduate Computer Science programmes in China for autumn 2027. Every material conclusion links to reviewed official evidence, or explains why verification is still needed. It neither predicts admission nor promises scholarships or visas.

## Get started (local, no paid provider)

Prerequisites: Python 3.12 and Node.js 20.9+ (tested on Linux Python 3.12.16 / Node 24.24.0). First installation needs internet access to public package registries. The API's runtime research, evaluation, and trace use local resources only. No identity, keys, bank statements or paid account required.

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
python -m uvicorn admitproof_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```
On Windows PowerShell, set `$env:FI_AUTO_INSTRUMENT='0'` and `$env:LITELLM_LOCAL_MODEL_COST_MAP='True'` instead of `export`. Dependency lock tested on Linux; other platforms may require compatible wheels and are not yet verified.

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
- An optional, operator-only source-observation CLI in `tools/source-observation` is restricted to exact registered sources, does not update facts, and has 22 offline tests. Its 3-probe live sample could not resolve DNS in this environment; no HTTP observation, source outage or factual freshness is claimed.

## Verification
- Backend: 45 pytest tests. On independent synthetic gold profiles, 10/10 cases, 61/61 semantic field groups, 53/53 reference appearances, 4/4 deliberately invalid response controls. 10 local FITracer spans/388 events, 0 network attempts in benchmark.
- Independent API: 81 typed assertions, 113/113 evidence GET and 53/53 required refs; 10/10 original + 6/6 adversarial after a real repair. The exact same inconsistent IELTS profile (9.0 overall with four 5.5 components) was accepted before (HTTP 200), rejected after (HTTP 422). Before/after evidence and scripts in `qa/`.
- Frontend: production build, TypeScript, 43/43 unit tests. Browser evidence `qa/browser-agent/` documents 20 behavioral checks (13 explicitly illustrative, 1 injected outage, 6 real local integration) and 14 SHA-256 verified PNGs (7 illustrative, 7 actual local catalogue/eval); responsive real checks at 1440/1280/768/390. 320 was checked in preview. Separate artifact counts from test counts.
- Source observation: 22/22 offline tests, 0/3 live DNS-resolved; not part of the live backend path.
- These are a curated mini-suite and synthetic fixtures, **not** a measure of general hallucination rate or live admission correctness. No competitor or simulated GPT baseline has been measured.

Re-run independent QA from `backend/` after catalogue creation:
```bash
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONPATH="$PWD"
python -B ../qa/independent-api-qa.py
```
See frontend README for browser script. Use a working Chromium executable, e.g. set `CHROMIUM` to its path; add `--live` only against genuine Next + FastAPI. Keep fixture results separate from real catalogue tests.

## Documentation
- `docs/PRODUCT.md` — scope, acceptance and demo plan.
- `docs/ARCHITECTURE-AND-EVAL.md` — architecture and 22 scenario prompts (not all are executed test cases).
- `docs/PITCH.md` and `docs/CONTEST.md` — submission prep and jury Q&A; final application not submitted yet.
- `backend/CONTRACT.md`, `frontend/README.md`, `qa/Independent-QA.md` — API, run details and independent QA.

Reviewed source dates and citations are stored in the catalogue. The source snapshot is not a live admissions guarantee. AI coding assistance was used in development; no AI agents are registered as human teammates. No applicant identity or real data is included.
