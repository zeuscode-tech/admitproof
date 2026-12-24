# AdmitProof: local evidence API
Scope: five English-taught undergraduate computer-science routes in China for Fall 2027. No admission or scholarship predictions. Uses curated source snapshots, not live crawling; differences and missing evidence remain visible. No external model, credits, keys, accounts, scraping of arbitrary URLs, applicant-data upload, registration, or network is required at runtime.

## First run
Python 3.12. In this directory:
```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python -m admitproof_backend.catalog --seed data/catalog.json --output data/catalog.sqlite3
FI_AUTO_INSTRUMENT=0 python -m admitproof_backend.benchmark --catalog data/catalog.sqlite3 --gold data/research-gold.json --output data/reliability.json
python -m pytest -q
FI_AUTO_INSTRUMENT=0 python -m uvicorn admitproof_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```
The first installation needs public PyPI or an existing cached wheelhouse. None of the above uses a paid provider. `requirements.lock` is the exact installed, tested Linux/Python 3.12 package snapshot; `requirements.txt` documents direct dependencies. For the independent Next UI use its README and `ADMITPROOF_API_ORIGIN=http://127.0.0.1:8000`. See [wire contract](CONTRACT.md) or /docs. To copy only data and source, do not include .venv or caches.

**Judge demo:** Compare all five with IELTS Academic 6.0, Math CSCA alone, a vocational diploma and annual tuition budget CNY 20,000. Open Jiangsu verification: IELTS >6, not ≥6; separate CNY tuition from recommended USD bank evidence. Compare NWPU's mandatory bank amount plus six months of statements. Open SJTU scholarship support: official pages disagree on the monthly accommodation subsidy; no tuition deduction or single resolved value. Ask “Does IELTS guarantee a scholarship?” and inspect the source/guard trace. Open reliability for measured, corpus-specific results.

## What actually runs
- Locally fitted bilingual supervised Naive Bayes classifier selects an intent; never decides admission. A bounded research loop retrieves program- and intake-scoped rows from read-only SQLite; when facts are absent or conflict it retrieves context or asks for clarification. Unknown intents request clarification, not a forced answer. This is an offline ML-assisted system, **not an LLM**.
- Financial and score comparisons are deterministic. No silent FX, annualization, scholarship deduction or diploma equivalence. Applicant information is held in memory for this request only. External source links open the official institution pages if the user clicks; text explicitly distinguishes quotes and paraphrases.
- **Future AGI:** pinned Agent Learning Kit 0.3.8, real local `evaluate("equals", …, engine="local")` over an independently authored mini-suite, plus `RegexScanner` in every response gate. Typed amount/scope/citation verification is additional AdmitProof logic. A genuine `fi_instrumentation.FITracer` wraps a request span and bounded step events, using a per-request OpenTelemetry **in-memory** exporter; only enum labels, program IDs and counts enter spans. No hosted Observe/Protect dashboard, no remote exports, no cloud judge, no charge. If OTEL_SDK_DISABLED=true is set, the API explicitly marks any zero-span trace as disabled and the benchmark refuses full acceptance.
- Benchmark blocks socket connect/sendto/DNS calls and refuses to publish if attempted. It checks all independent semantic expectations and required references plus four deliberate invalid-output controls; controls are not a competitor/LLM baseline, and this is not a production-wide hallucination rate.
- Missing DB: 503 rather than serving a mock. Missing/mismatched report: `measured:false`. No open write or training endpoint.
- Information can change. Last observed dates and scope are on each independently curated item. No complete, authoritative eligibility claim.

## Sources and sponsor docs
[Agent Learning Kit evaluations](https://docs.futureagi.com/docs/agent-learning-kit/evals), [Future AGI guardrails](https://docs.futureagi.com/docs/evaluation/guides/guardrails), [tracing](https://docs.futureagi.com/docs/sdk/tracing/set-up-tracing), [pricing/credits](https://docs.futureagi.com/docs/billing). `data/catalog.json` has all reviewed admissions sources; `research-gold.json` is the independent profile oracle. No institutions were contacted on behalf of applicants.
