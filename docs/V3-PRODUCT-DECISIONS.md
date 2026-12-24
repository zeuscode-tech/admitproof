# AdmitProof v3 — product and acceptance decisions

**Goal:** Global discovery and evidence-based application planning. This is not a predictive admissions model, rankings of teaching quality, or an admissions service that submits applications on students' behalf.

## Release discipline
- The v2 public hackathon release `4719a63903d317372ed59d3fa9a7df7313afeaaf` remains available while v3 is developed. Original research catalogue, verified claims, benchmark and regression fixtures are frozen. The new experience is under `/global`, and the original evidence desk remains accessible at `/`. Update the public demo only after exact integration CI passes. No automatic paid-provider traffic, no deployment on a paid tier.
- Use the actual public website for a final synthetic smoke test alongside local tests and CI. Measure each acceptance scope separately. Do not count screenshots as tests, or generated sample profiles as real human usability participants.

## Trust and catalogue coverage
- The catalogue index holds real institutional identities and the exact selected ranking indicator/edition. Global research-output ranks from CWTS Leiden Ranking Open Edition describe publication performance, not teaching reputation, admission odds, program quality, student fit or eligibility. See the publisher's own [ranking guidance](https://open.leidenranking.com/information/general).
- Show the top 1,000 under the pinned indicator separately from any additional highest-ranked country/territory representatives required to provide geography coverage. Never label supplemental entries as top 1,000. Give the exact ranking denominator, settings and rank/tie convention from the ingestion report.
- Institution/website indexing, partial on-demand or manually reviewed facts and program-level verified evidence are distinct. Index coverage does not imply a given subject, degree, language, intake, deadline, fee, scholarship or admission condition is known. Filters and recommendations identify preferences and supported matches, not offers or probabilities; unsupported attributes are unknown.
- Preserve the five approved China Fall 2027 program snapshots as the only original verified rule pack. New reviewed examples carry their own program, degree, intake, exact official location, short quote and retrieval method. Historical official search-cache evidence is explicitly not a current direct HTTP observation. Live retrieval may update observation/snapshot status but cannot auto-promote extracted claims to fully verified admission rules.
- A changed page or conflict requires human review. Unknown and unavailable are acceptable outcomes. Source snippets are short and attributed; no protected ranking data is republished without a reusable license.

## Applicant journey and privacy
- Generalized applicant profile only. No names, phone, address, real document upload, ID, personal statement or secret keys needed. User-provided text is not exported to telemetry. Never submit forms, contact universities, pay fees or move money.
- Saved shortlist, program-specific documents, application statuses, notes, dates and export must survive refresh. Make the storage boundary clear; free hosting may lose ephemeral server state. Same-device browser-local data and a portable export provide recovery, not cross-device account sync. Clear/reset controls must be visible. The calendar is limited to documented official dates; do not turn free-text notes into official calendar deadlines.
- Currency stays original unless an explicit dated/source-backed conversion exists. A foreign fee classification cannot be inferred from residence alone. Tuition, application fee, living estimate, required evidence of funds, and potential scholarship are separate; a scholarship is never automatically deducted. Preserve uncertainty.
- A checklist is an application planning aid, not proof of acceptance or completeness; distinguish sourced items from generic planning tasks.

## Human usability
The requested 3–5 human testers are a separate acceptance gate. The project must use voluntarily supplied, non-identifying synthetic profiles and report actual participant completion and issues. No agent may invent participation. Use the protocol in `qa/eval-v3/HUMAN-USABILITY.md` after the public candidate is ready.

## Definition of release
A working global discovery and planning workflow, independently verified source/import/license integrity, functional responsive screens, frozen original regressions plus new tests, exact source/CI/release artifact, and explicitly reported open limits. Hosted Future AGI is conditional on actual workspace access and free quota; the local genuine SDK remains active. Submission itself requires the entrant's explicit approval.
