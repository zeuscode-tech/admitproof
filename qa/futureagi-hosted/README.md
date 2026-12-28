# Future AGI Cloud Observe — measured synthetic operator smoke

**28 December 2026, independently read back in the actual Future AGI dashboard and downloaded using the trace's Download raw data control.**

| Evidence | Result |
| --- | --- |
| Application revision that produced the trace | `28fd1e5027ef5fbf914b1976cf72cebbf067afa8` |
| Exact main CI | [2 of 2 successful jobs](https://github.com/zeuscode-tech/admitproof/actions/runs/51735475973) |
| Case | V2-13, empty fictional applicant profile |
| Local Future AGI ALK equality checks | 14/14 |
| Cloud Observe | One `AdmitProof.ask` span, 24 workflow events, 104 ms |
| Hosted trace ID / span ID | `a4e9466448824d58f09043f6eb7a94b8` / `e1d83901d1caa602` |
| Cloud provider tokens / recorded trace cost | 0 / $0.00 |
| Hosted evaluation | Not run; no hosted eval scores |

The application selected neither conflicting published housing subsidy amount (CNY 1,000/month and CNY 1,100/month). It kept the separate CNY 100,000 financial-proof requirement. The synthetic trace retains event names and timing, not the question, raw applicant profile, response, source text, account or credentials. A `retrieve_official` event refers to retrieving scoped reviewed evidence from the local catalogue; it does **not** establish a fresh request to the university website.

The unchanged [local case report](local-case.json) and [pre-transfer manifest](manifest.json) retain their original `not_verified`/`prepared_not_sent` fields: they describe the local preparation only. The distinct [redacted hosted readback receipt](hosted-readback.json) describes the later cloud export. It was produced by [an offline verifier](../../tools/futureagi-smoke/verify_hosted_export.py) that checked both file hashes, exact trace and span IDs, the complete 24-event sequence, allowlisted case/SHA/evaluation attributes, absence of applicant input/output, absence of hosted eval scores and zero recorded model cost. The corresponding raw JSON remains private; this public projection is not a signed attestation from the provider. A judge may request a live read-only demonstration from the entrant or independently rehearse using the documented local workflow. Do not publish a private workspace URL or raw export.

## Reproduce the safe workflow

Follow [one-case preparation and optional hosted transfer](../../tools/futureagi-smoke/README.md) in a clean checkout on the exact revision being tested, and read the trace back from the approved, isolated free workspace. With the local manifest, prepared packet and the private downloaded raw trace available, use `verify_hosted_export.py --local-case PATH --manifest PATH --packet PATH --export PATH --out NEW_PATH`. Never commit raw cloud identifiers, applicant inputs or credentials. Code regression tests use explicitly synthetic control fixtures, not additional hosted traces.

## Scope and limitations

Cloud Observe is demonstrated once on the stated application revision. Production traffic does not export to Future AGI. The independent 48-case baseline 22/48 → 48/48 and 525/525 candidate assertions remain **local** results, not provider-side hosted evaluation or a general LLM accuracy estimate. No paid model calls, no applicant records, and no automatic application submissions. The public demo is a free-hosted research prototype. The current trace is subject to provider retention; if needed, the entrant can verify a fresh isolated synthetic trace after checking free coverage before judging.
