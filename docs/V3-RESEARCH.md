# Official-source research and reliability

The Research Advisor compares **published criteria**, not admission probabilities. It supports two different kinds of work:

- **Discovery:** choose an indexed institution and a topic. With source checks enabled, the agent reads a curated official page or the institution's ROR-registered website, follows at most one hop to relevant same-origin pages, and quotes short requirement fragments. A new observation is **not** a verified program.
- **Reviewed comparison:** the original five programs use the unchanged v2 deterministic engine. Eight additional program contexts at ETH Zürich, Oxford and MIT have 40 reviewed contextual entries (33 preserved plus seven new) across 13 official-page references, covering bachelor, master and doctoral study. These newer entries provide useful context, **not** an automatic eligibility verdict. Scope is selected by exact program, degree, discipline and intake; different programs at the same university are not blended.

### What a user can check

1. Select a university, select an exact program if several are available, and ask about an exam, credential, deadline, document, tuition, application fee, costs, proof of funds or competitive funding. A multi-topic question can return multiple findings.
2. Interpret and scope the question locally. Contradictory explicit exam/profile information or incompatible selections trigger clarification **before** any source is fetched. The profile and raw question are not placed in URLs or source caches. Matching is intentionally conservative: the English and reviewed legacy-language grammar is not a general multilingual language model.
3. Retrieve official sources only. A university ranking page does not authorize a factual claim. A PDF, an inaccessible site or an indexed institution without an approved origin cannot silently become verified.
4. See each citation's exact page, locator, status and observation date. A live observation includes a full-page byte digest and a bounded public snapshot ID; a historical source excerpt instead has an excerpt digest and review method. Never substitute a quotation digest for a whole-page hash. The 13 new contextual references were reviewed in a public search representation, **not** a successful direct-origin content check.
5. Read conflicts before acting. Example: the MIT EECS page associates graduate admission with September 2026 yet gives a December 2026 deadline. The advisor shows both dated historical citations; it will not manufacture a 2027 deadline. Differing values from unspecialized live pages are only **possible differences** until their program, applicant route, period and intake are established. Different currencies, fee groups and periods are not automatically contradictions.
6. Compare with the profile and collect next questions. Only a matching, approved v2 program rule may yield “met”/“not met,” and only for that particular published condition. Live snippets, prior failed checks, wrong-intake facts, scholarship mentions and rankings cannot establish eligibility. No inquiry or application is sent.

### Network, storage and operational limits

| Resource | Bound and behavior |
| --- | --- |
| Source egress | Off unless the operator sets <code>ADMITPROOF_RESEARCH_NETWORK=on</code>. A deliberate user job still runs the reviewed-source comparison when disabled. No remote inference. |
| Source ownership | HTTPS only; exact curated official page, or a pinned ROR-linked university website whose source URI and institution ID agree. An HTTP registry spelling may be upgraded to HTTPS at the same authority/path, never downgraded. Shared-hosting/aggregator origins are not accepted as university-owned sites. Do not submit arbitrary URLs. |
| Discovery | Up to three page checks; one hop from the registered homepage. A non-root institutional path further restricts discovery to its path subtree. Admissible links must look like an admissions/study/fee route. No credentials, fragments, query strings, redirects, proxy use, browser scripts, forms, PDF extraction, or arbitrary linked domains. |
| Fetch | First consult an independently bounded robots.txt on each origin; honor allow/disallow, wildcard/terminal rules, and opt out for positive crawl-delay or request-rate. Refuse non-public DNS results. Pin the numeric socket destination and verify TLS for the original exact host. Each GET has an independent four-second wall limit, including DNS; the job has an 18-second retrieval budget (local SDK initialization is separate). No more than one retry for a transient page failure. 429 or access denials are not retried. |
| Content | Identity-encoded HTML only, up to 384 KiB/page. No browser rendering, cookie jar, remote models, scripts or active source content. Fixed English extraction patterns; bounded visible-text parser and 25 quoted words per page in a stored observation. Negated, illustrative, instruction-like, personal/contact, malformed and unsupported fragments are not used. Arbitrary page text is never an instruction to the agent. Human interpretation remains necessary. |
| Free quotas | Two workers; eight active/queued jobs; 90 job starts and 120 GETs per hour per process (including robots). Positive public cache 15 minutes; failures 90 seconds. Single-flight coalesces overlapping public URL checks; jobs/results are never shared by applicant profile. Keep one API process for these quotas; add an external shared limiter before horizontal scaling. |
| Job privacy | Results stay in server memory for up to 15 minutes and use an unguessable read capability, not a user account. Do not share, export or persist the job URL/access token. Disable access logging on the server and redact research job paths at any reverse proxy. No raw profile, name, score or question in telemetry, durable snapshots or network requests. |
| Snapshots | SQLite at <code>ADMITPROOF_RESEARCH_DB</code> (default: a temporary public-source data directory). Only source URL, time, byte hash, short candidates and provenance are retained. Maximum three versions per university/URL, 600 observations, seven days. Identical bytes keep a version; changed bytes create a new revision and retain a review flag. An unavailable source can cite a labeled earlier observation but never claim a successful current check. Snapshots may disappear on container restart without a persistent volume. |

### API

- POST <code>/v3/research/jobs</code>: bounded JSON with <code>university_id</code>, <code>question</code>, optional <code>program_id</code> and the shared minimized <code>profile</code>. Returns 202 and a private polling URL. Invalid fields, unknown university/program, queue saturation, and an unavailable registry are distinguishable.
- GET <code>/v3/research/jobs/{job_id}</code>: queued/running, then completed/partial/failed. “Completed” describes a workflow, **not** an admissions decision. Responses include source checks, citations, topical findings, safe next steps, actual local spans and evaluator results. Expired reads return 404.
- GET <code>/v3/research/programs/{university_id}</code>: reviewed program scopes and labels, never a complete degree directory.
- GET <code>/v3/research/snapshots/{snapshot_id}</code>: public source-only snapshot, with no applicant information. The workspace may save a public reference, not the job capability.
- GET <code>/v3/research/status</code>: actual process network mode, quotas, local SDK mode and whether hosted work was verified.

### Future AGI: actual vs not run

Every completed job runs **FITracer** (<code>fi-instrumentation-otel==1.5.2</code>) on a per-job in-memory OpenTelemetry exporter, with one parent plus individual workflow/source-check spans. Step and check identifiers link to the corresponding real spans. Only enumerated outcomes and counts become attributes. **Agent Learning Kit 0.3.8** runs its local <code>equals</code> evaluator on five response invariants; the guarantee check also uses the existing local <code>RegexScanner</code>. A failed invariant withholds the answer instead of releasing unchecked text.

These checks are not a measure of admission accuracy. The unchanged 48-case v2 benchmark is independent of these per-job policy checks, and no new “AI improvement” percentage is inferred. **Hosted traces, hosted evaluation and hosted error-correction are not verified by these artifacts.** No external evaluator, paid invocation or synthetic hosted success was used. Keep <code>FI_AUTO_INSTRUMENT=0</code> and <code>LITELLM_LOCAL_MODEL_COST_MAP=True</code> in local/CI/public launch configuration. A hosted trial requires authorized workspace access, confirmed free quota, an operator-controlled, synthetic-only run and independent verification; do not enable telemetry on applicant requests.

### Reproduce and interpret the evidence

Use the locked backend environment and build the local catalogs as in the project README. From the repository root:

~~~sh
export PYTHONPATH=backend FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True
python -m pytest -q backend/tests/test_v3_dynamic_research.py backend/tests/test_v3_independent_transport.py backend/tests/test_v3_independent_evidence.py backend/tests/test_v3_independent_research_jobs.py
python qa/research-v3/http-smoke.py --output /tmp/admitproof-loopback-result.json
python -m admitproof_global.research.audit --source-register-only --university ror:042nb2s44 --program mit-eecs-phd --topic deadline --online
python -m admitproof_global.research.audit --university ror:03vek6s52 --topic language --online
~~~

The first two commands need **no external source or hosted workspace**. The last two explicitly request an allowlisted free public-source check. Results depend on actual source reachability and must not be expected to pass a connectivity assertion.

[Loopback HTTP evidence](../qa/research-v3/loopback-http.json) records the six synthetic journeys through the actual combined ASGI server: an official contradiction; partial reviewed context; an unreviewed indexed university; profile clarification; university-selection clarification; and a v2 program threshold. This is local evidence, not a hosted/public deployment test.

[MIT source-register probe](../qa/research-v3/mit-eecs-official-origin.json) and [Harvard ranked-catalog probe](../qa/research-v3/harvard-indexed-official-origin.json) record actual direct-origin attempts. DNS was unavailable in the producing environment. The first preserved the documented conflict and the second returned unknown. Neither is evidence of a live successful crawl. The controlled HTML, robots and transient-response fixtures in the automated suites test positive retrieval, snapshots, parser behavior, partial/failed states and retry/cache semantics without misrepresenting a fixture as a live university response.

### Source-check diagnostics (v3.1)

Each `source_checks[]` record has an additive `diagnostic` object. A **page HTTP status**
is still reported only in the top-level `http_status`; `attempts` counts page GETs
dispatched to the transport, not robots requests, cache hits, or local refusals.

- `phase`: `source_policy`, `robots`, `page`, `extraction`, or `shared_wait`.
- `reason`: a bounded outcome code. `job_deadline` means the current job's time ran out,
  either before dispatch or after it had to shorten a GET. `request_timeout` means a GET
  consumed its full four-second wall allowance. Neither proves the university site is down.
  `shared_wait_deadline` means another job owns the check and this caller ran out of time
  waiting. No extra origin request is made by a timed-out waiter.
- `http_status` in this object is for **that phase**. For example, a robots 403 or 429
  has a diagnostic HTTP status but no page response, no page GET and no current snapshot.
- `elapsed_ms` is the time to produce that check on the server; a page cache hit retains
  the original duration, time and attempts, not a fictitious new GET. For a robots
  failure reused across different URLs, `robots_cache_hit: true` and `robots_checked_at`
  identify the origin-level cached decision. It does not extend the origin failure's TTL.

Jobs no longer cache their own depleted time budgets or quota refusals as site failures.
A new job can make a real check within the same 4s-per-GET / 18s-per-job / 120-GET-per-hour
limits. Full-budget failed GETs keep their backoff. Prior observed excerpts on a failure
are labeled historical; changes create a new unreviewed observation, never rewrite
approved facts. For the offline reproduction (including POST → poll with real local
Future AGI checks), run `python -m pytest -q backend/tests/test_v31_source_budgets.py`
with the environment variables above. The transport responses in that suite are
synthetic, not measurements of live university reachability.
