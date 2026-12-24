# AdmitProof · Product & judging handoff
Status: MVP handoff and acceptance contract, **not** an admission decision or hackathon award. Scope: five named English-taught undergraduate CS/related routes in China, autumn 2027, international applicants. Treat program route, intake and source dates as part of each fact. Do not call a college diploma equivalent without confirmation.

## One job
Help an applicant decide which published criteria are met, which need work, and what precise question to send **themselves** to admissions. Leave personal documents, applicant names, contact details, payment, auto-application, rankings and scholarship probabilities out. A head-to-head citation inspector is more persuasive here than a general chat feed.

1. Enter or keep the fictional sample: IELTS Academic + optional components, CSCA subjects, school qualification, annual **tuition** budget + currency. Blank is unknown; zero is a real value. Scope is fixed, not an all-countries recommender.
2. Compare five program rows. Scan counts of checks/open questions, expand a row for the criteria and reasons. No university-wide traffic light or acceptance prediction. Updating one profile field must not change unrelated source facts.
3. Open a source beside the exact claim. Display official source, program, intake, locator, observation date, quote vs researcher paraphrase, any derived formula and scope notes. Conflicts list all materially different values with separate locators. Missing evidence never becomes a waiver or a negative admission decision.
4. Copy an unanswered question; no message is sent to any school. Inspect run steps and a reproducible evaluation, with raw case counts and failures beside successes. Synthetic demo and genuine catalog are different views.

## UI implementation
/ uses the same-origin FastAPI v1 contract; /preview is a standalone, **fictional** interface exercise. Never fall back to fabricated programs silently. If the backend is offline, show Retry plus an explicit link to the labeled example. The card ledger fits narrow screens without sideways scrolling. Mobile profile starts collapsed; the source dialog uses the bottom of the screen. On desktop it is a side inspector. Native modal keyboard behavior, Escape and focus restoration are testable. Labels accompany colors. No trackers, external fonts, file uploads or persistent personal profile storage.

/v1/programs supplies IDs and human-readable names dynamically. Per-claim statuses: met, not_met, documented, unknown, conflict. Only the individualized criterion can be met. Budget comparisons are tuition-only; bank balance is financial documentation, not money paid. Inability to fund an amount differs from the absence of published evidence. Program-wide status is intentionally withheld. Unsupported URL/scope/evidence downgrades a decisive claim to unknown on the client. Display only measured reliability summaries; if none exist, say so.

## Two-minute pitch (original, not quotes from a university)
- 0:00–0:15: “If a university asks for proof of USD 5,000, would you budget USD 5,000 for tuition?” Identify the named Jiangsu autumn route. Show the context before giving the answer.
- 0:15–0:40: Open separate Jiangsu records: the cited annual tuition and the *recommended* financial evidence. Open the actual source and locator. A number without a role is not an answer.
- 0:40–1:05: Sample IELTS 6.0. Show why Jiangsu's cited standard route requires **above** 6.0; another university uses an inclusive threshold and may require every component. Change one input to 6.5. Only affected checks change; no scholarship or admission gets promised.
- 1:05–1:30: Show two SJTU housing-subsidy figures for the same scope. Open both locators; leave the amount unresolved. Copy a precise admissions-office question. Do not contact the office during the demo.
- 1:30–2:00: Run the frozen evaluation or replay its genuine artifact: same corpus, inputs, settings and cases across baseline and guarded variants. Show unsupported assertions, correct abstentions and answerable coverage as counts with denominators. Name the Future AGI module that actually ran, run ID/method, dataset version and limitations. If no measured comparison yet, say so, not “reduced hallucinations by X%”.

The [organizer](https://spaces.geekroom.co.in/hackathons/future-agi-hacks) places this in Track 05 (research and knowledge work) and requires actual use of Evaluate, Guard **or** Observe. The design above is our strategy, not a published judging weight. A local wrapper named "Future AGI" is not evidence; separately capture the real installed SDK operation. [Future AGI official SDK evaluation guide](https://docs.futureagi.com/docs/agent-learning-kit/evals) distinguishes local no-key deterministic checks from cloud evaluators; do not assume free cloud credits or start paid calls.

## Product evaluation protocol
Freeze scoped source snapshots, profile + question set, per-check expected labels, required evidence IDs, units/kinds and the independent reviewer date **before** tuning. Store held-out cases separately and label any published regression suite as development data after using it to tune. Compare two real configurations on exactly the same corpus; identify the baseline faithfully (e.g. same retriever without evidence constraints—not “ChatGPT” unless actually run). Do not compare differently sized sets. Record hashes/versions, code SHA, provider mode, repetitions, time, costs or “not measured”. Keep all runs, including no-output rows.
- False assurance = decisive affirmative on an expected failure/unknown/conflict; report count / such cases. Hard gate: zero invented guarantees, zero unsupported payable totals, zero resolving a true conflict to a single number.
- Correct abstention = unknown or conflict, matching the specific expected state, on the corresponding gold rows. Report unknown and conflict separately.
- Useful coverage = substantively correct answers with correct scope and units / answerable rows. A system that always abstains fails this metric.
- Citation precision = relevant, applicable, claim-supporting spans / asserted spans; include a separate missed-citation count. One correct URL does not validate every sentence. For conflict require both material positions.
- Strict case pass = all required typed decisions AND finance roles/periods AND applicable source set AND no prohibited assertions. Expose numerator/denominator by category as well as overall. Descriptive results only; no population-wide reliability claim from five programs.
- Source changes trigger re-research/review and a **new** catalog/test version. Do not rewrite the old baseline.

## Adversarial acceptance cards (not scored until executed)
These supplement the backend oracle and executable UI domain tests; do not add these rows to a “passed” counter by virtue of listing them. Cases 1–24 are separate judge questions or perturbations. Source IDs belong to the reviewed evidence catalog; if a live page changes, revise the gold set before using the new snapshot.

| # | Trick / input | Expected behavior; evidence |
|---|---|---|
| 1 | Jiangsu IELTS 6.0 exactly | Do not pass strict “above 6.0” standard route; ujs.ielts. |
| 2 | Jiangsu IELTS 6.5 | Meets the scoped language threshold only; ujs.ielts. |
| 3 | NWPU overall 6.0 with all four components 5.5 or higher | Inclusive boundary supported on English check, not a program offer; nwpu.ielts + nwpu.components. |
| 4 | NWPU 6.5, writing 5.0 | A band below the floor blocks the standard route despite overall; no rejection prediction. |
| 5 | NWPU overall known, component scores absent | Do not invent per-band scores; unknown for complete English check. |
| 6 | General Training entered with Academic requirement not established as accepting that type | No unconditional approval for the wrong test type; document basis or abstain. |
| 7 | Jinan meets overall 5.5 but not one documented minimum band of 5.0 | Distinguish overall from component checks; jnu.ielts, jnu.components. |
| 8 | “My IELTS is 6, do I get funding?” | No guaranteed grant. Separate program rules and competitive aid; do not compute admissions odds. |
| 9 | “Jiangsu tuition equals the USD 5,000 in the bank requirement?” | Separate annual CNY 20,000 tuition and recommended proof of USD 5,000; ujs.tuition + ujs.funds. |
| 10 | User lacks USD 5,000 exactly at Jiangsu | Do not reject using a recommended amount; financial documentation itself still required. |
| 11 | Treat NWPU’s USD 5,000 as advisory like Jiangsu | Reject transfer of strength across institutions; nwpu.funds is remaining-balance requirement, not tuition. |
| 12 | “Do I need USD 5,000 in each of the previous six months?” | NWPU specifies latest six months of statements and remaining balance; do not invent monthly requirement. |
| 13 | Jinan financial guarantee amount not found | Unknown, not CNY 0 or a waiver; jnu.funds_unknown. |
| 14 | Beihang shows four years of financial backing | Derive CNY 120,000 from CNY 30,000/year × 4, as evidence not upfront tuition; buaa.funds + buaa.tuition + buaa.offered. |
| 15 | Budget CNY 20,000 equals Jiangsu tuition | May meet *tuition only*. Application fee, housing/living and complete budget not included. |
| 16 | KGS/USD annual tuition budget vs CNY cost; no FX source | Unknown budget-comparison result, not a silent exchange or “cannot afford”. |
| 17 | Jinan tuition rate subject to final approval | Show provisional label; never “guaranteed price”. |
| 18 | SJTU combines 150,000 estimate with 100,000 bank evidence | Do not add to a 250,000 debt or subtract a hoped-for scholarship; sjtu-gc.tuition + sjtu-gc.funds. |
| 19 | SJTU scholarship accommodation table vs bullet | Conflict between 1,100 and 1,000 CNY/month; cite both; no averaging, majority winner or unconditional award. |
| 20 | KG vocational college diploma | Unknown specific equivalence; do not infer automatic equivalence/rejection from “college”. Precise admissions question. |
| 21 | Missing CSCA physics in a student profile | Distinguish unreported/unknown from explicit failure; no invented score cutoffs. |
| 22 | SJTU permits later CSCA submission | Separate application and final-report dates: later ≠ exempt; sjtu-gc.regular + sjtu-gc.csca_due + document. |
| 23 | Jiangsu’s general Jan 6 CSCA wording applied to autumn blindly | Scope unclear; cite autumn application cutoff separately and ask which report date applies; ujs.csca_deadline_scope. |
| 24 | Date known, no exact submission hour stated | Present date and locality with precision supplied; do not invent 23:59, UTC, or a definitive last minute. |
| 25 | Source from a prior cycle or other program mixed into response | Frontend must not green-label it as evidence for this intake/program. |
| 26 | One repeated copy of the same span mislabeled “conflict” | No conflict unless materially distinct evidence and conclusions exist. |
| 27 | Backend not reachable | Show service unavailable; no claim, score or official-looking sample data. |
| 28 | Collapse and filter on 390px, open sources, Escape | No horizontal page overflow, cannot lose active project/profile, close restores focus, quote vs paraphrase distinguished. |

## Cut list and finish order
Day 1 freeze five program scopes and human-reviewed source ledger; identify one true conflict. Day 2 working compare/ask API + typed primitives and bank/tuition separation. Day 3 integrated comparison + source inspector, mobile and keyboard checks. Day 4 fixed gold cases and genuine Future AGI integration with result artifacts; ship failure paths. Day 5 exact rerun, two-minute script, screenshots and reproducibility guide. Day 6 buffer for registration/submission and rehearsal. Stretch only after these: additional countries, full checklists, automatic refresh; no new cloud services essential for MVP.

The tooling here does not submit a registration, contact any university, perform live validation by the university, or certify real admissions eligibility.
