# Frontend v2 browser evidence

These PNGs and browser manifests correspond to the production Next build of the frontend source fingerprint in verification.json. Each image SHA-256 was checked. There are 35 grouped behavioral records and 31 individual screenshots, not 35 independent evaluator cases.

- legacy-regression: 20 grouped behavioral records and 14 PNGs. The 7 fictional preview screens are explicitly named; the others use the actual local reviewed catalog and recorded evaluator.
- reviewed-catalog: 14 grouped v2 behavioral records, 15 PNGs. Actual FastAPI with real reviewed source pack and distinct operator transport observations. Applicant is synthetic, not a person’s records.
- synthetic-observations: one grouped behavior record, two PNGs from a separate actual backend process serving the intentionally synthetic observation overlay. They prove presentation, not real source changes or outages.

Reproduce using frontend/tests/browser_smoke.py and frontend/tests/browser_v2.py. Local build, TypeScript and 59 tests succeeded with no skips. Actual Future AGI benchmark metrics and per-assertion records are separately pinned in qa/eval-v2.
