# AdmitProof v3 — Global index and profile API

The combined entrypoint is `admitproof_global.main:app`. It mounts the global catalogue, workspace and research routers on the existing v2 FastAPI application without editing audited `admitproof_backend/*.py`. Existing `/v1/*`, `/health`, exact v2 evidence, and the frozen 48-case report retain their original implementation fingerprint.

## Offline build / start

From `backend` in the repository, using the pinned requirements:

    python -m admitproof_backend.catalog --seed data/catalog.json --output data/catalog.sqlite3
    python -m admitproof_global.catalog --seed data/global-universities.json --output data/global-catalog.sqlite3
    FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True python -m uvicorn admitproof_global.main:app --host 127.0.0.1 --port 8000 --no-access-log

The global compiler verifies the exact approved workbook projection (the publisher workbook is optionally checked locally), captured official top-1000 and supplemental ranking table snapshots, and the exact ROR subset hashes, then replays the repository's deterministic offline ingestion into a temporary file and compares the input with the reproduced data. It validates uniqueness, ranking positions, research-output order, country supplement scope, URL shape, registry identity, and exact five-program links. Contextual official seed programs are imported separately with their evidence/source IDs and cannot be promoted to verified. The read-only SQLite index is built atomically, integrity-checked, and reused if the ranking, context and compiler fingerprints match. An update reports added/removed/changed IDs; a new publisher edition requires a reviewed artifact update, not a silent auto-promotion. No scraping or registration happens in the compiler or normal discovery endpoints.

An existing approved compiled DB can be selected with `ADMITPROOF_GLOBAL_CATALOG` (the original v2 DB is selected separately by `ADMITPROOF_CATALOG`). An absent/unapproved global DB returns 503, never a fallback synthetic ranking. Explicit unit-test fixtures are only loadable with `ADMITPROOF_ALLOW_GLOBAL_FIXTURE=1`; production configuration must not allow that. `GET /v3/health` is 503 until the approved global database, workspace and research routers are present.

## Public read-only discovery contract

- `GET /v3/catalog` → ranked `total` (exactly 1,000), `supplementary_total`, `indexed_total`, `ranking` (edition, research-indicator, source, license, counting, period), `provenance`, `coverage`, countries `[{code,name,count,ranked_count,supplementary_count}]`, known degree/discipline counts and limits. Global research-output ordinal is not teaching quality, overall prestige, student fit, or admission rank. The highest-ranked institution in each otherwise missing territory is in an explicitly marked separate supplement beyond rank 1,000; this does not change the top 1,000.
- `GET /v3/universities?q=...&country=...&degree=bachelor&discipline=computer_science&rank_min=1&rank_max=1000&status=verified_programs&sort=rank&page=1&page_size=24` → `{items,total,page,page_size,has_next,supplementary_included,coverage_note}`. Maximum 100 rows/page; sort `rank|name|country`, stable ID tie-break. Search Unicode-folds names/registry aliases/country; SQL parameters escape wildcard syntax. Explicit search or country selection includes supplement, or request `include_supplementary=true`. Optional `budget_max` and `budget_currency` must be supplied together; only confirmed non-provisional annual tuition in the same currency passes. No inferred degree, subject, cost or program existence from research-output ranking.
- `GET /v3/map` → markers from actual registry coordinates, missing-coordinate count, country counts; `is_supplementary` distinguishes coverage entries; coordinates are approximate registry locations, not proof of a campus location.
- `GET /v3/universities/{id}` → institution properties plus `university,programs,evidence,sources,ranking,research_gaps,research_observation`. ID namespace is stable ROR identifier. `research_status` is indexed, partially_researched, verified_programs; the last means **selected documented program(s)**, not complete verification of the university. Actual recent source observations may update partial status in memory; they do not auto-create a program or rewrite the ranking index. Source data projected from cached official research remains explicitly contextual.
- `GET /v3/verified-programs` → the five original, independently reviewed English-taught Chinese bachelor CS-related programs for autumn 2027. Every one has distinct official evidence, and these remain the only fully reviewed legacy routes. Actual contextual Bachelor/Master/PhD entries for ETH, Oxford, MIT have `verification_status=partially_researched`. No admission guarantee.

## Applicant and recommendations

Every profile field is optional; no person name, address, email, passport, application ID, document upload or secret is collected. An applicant's profile is only read in the current recommendation request. Separate capability-protected workspace persistence is in the workspace router.

```json
{
  "profile": {
    "residence_country": "KG",
    "education_country": "KG",
    "educational_background": "vocational_college",
    "degree": "bachelor",
    "discipline": "computer_science",
    "intake": "2027-autumn",
    "exam_results": [
      {"exam": "IELTS", "score": 6, "test_type": "academic"},
      {"exam": "CSCA", "subjects": ["mathematics"]}
    ],
    "grades": [{"label": "School mathematics", "score": "4", "scale": "5"}],
    "budget": {"amount": "20000", "currency": "CNY", "period": "annual_tuition"},
    "target_countries": ["CN"],
    "scholarship_preference": "preferred"
  },
  "university_ids": ["ror:03jc41j30", "ror:0220qvk04"],
  "limit": 24
}
```

`POST /v3/recommend` supports optional selection (up to 100 IDs), limit 1–50; `POST /v3/compare` accepts two to five unique university IDs and preserves requested order. Degree bachelor/master/phd; disciplines enumerated by /v3/catalog; intake YYYY-autumn/spring/summer/winter. Exam types IELTS, TOEFL, SAT, CSCA, GRE, GMAT, OTHER; only documented, applicable exam criteria can decide a scoped check. The audited v2 scorer validates IELTS rounding and minimums; CSCA scores and subjects remain separate, absent data unknown. Grade and score scales are explicit, never guessed or converted.

Response `results[]` includes university, actual known programs, scoped_program_ids, `preference_match:{matched,unknown,unmet}`, `eligibility:confirmed_criteria|unmet_requirements|insufficient_evidence`, `eligibility_details` (each scoped criterion and evidence IDs), reasons, missing_fields, exact `legacy_checks` when an applicable reviewed route exists, and `discretionary_admission=not_determined`. Ranking is only a stable tie-break after explicit preferences; no admission probability, no fake scholarship deduction. Partially researched or indexed institutions cannot receive a fabricated eligibility verdict.

Money role fields preserve tuition, application fee, living expenses, financial evidence and competitive scholarship separately. Unknowns are null; a different currency is not comparable. Conflicting scholarship amounts remain separate contextual/direct evidence, not a single award or net tuition. Dates are source-specific. Other degrees, disciplines and intakes are discoverable as index/context only until the research lane establishes them from official evidence.

## Privacy and bounded use

V3 same-origin requests have a streamed 96 KiB mutation cap, process-local bounded ephemeral keyed request windows (300 reads or 120 mutations/min), 429 Retry-After, no-store responses, and explicit cross-site mutation rejection. HTTP 422 includes static error text/type and schema-only location; no submitted values, arbitrary dictionary keys or profile are echoed. These are free-tier limits, not distributed abuse protection. Frontend uses same-origin proxy. No profile upload to telemetry; local verification trace only, no paid model calls. Research service has additional official-origin/retry/cache/job bounds and separate source provenance; workspace service owns persisted applicant state and deletion.

## Test commands

    python -m pytest -q tests/test_global_catalog.py tests/test_global_real_catalog.py
    python -m pytest -q

The first module uses explicitly labeled synthetic ranking ordinals to test behavior; the second requires and compiles the actual licensed release dataset. Both preserve the original 69 backend v2 tests and frozen v2 independent benchmark, not alternatives to independent QA.
