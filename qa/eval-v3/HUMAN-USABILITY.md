# Representative human study (required; not yet conducted)

**Entrant decision:** Human participant sessions explicitly deferred; current status **NOT_RUN (DEFERRED)**. Technical acceptance continues with synthetic automated checks; no human usability result is claimed.

**Do not count automated browser runs, subagents, simulated users, or AI-generated comments as human participants.** Recruit 3–5 consenting people who are plausibly considering international study (e.g. current students, college applicants, or graduates exploring postgraduate programmes). The entrant arranges actual people and invitations; this repository does not send recruitment messages. Participation is voluntary and can stop at any time. Ask for no real name, contact information, passport, academic transcript, bank details, actual test score or application record. Use synthetic example data below. Do not capture screen/audio unless the person specifically agrees; an observer may instead record anonymous task outcomes and paraphrased feedback.

## Facilitator invitation (draft to entrant, not sent)

“Could you spare about 12 minutes to try my university discovery app? You'll use one fictional applicant profile, not your own private information. I want to see where the app is clear or confusing; there are no right or wrong answers about using it. You may stop anytime. With your approval I’ll note anonymous completion times and feedback for the project, without your name or identifying details. No application or payment will be submitted.”

## Test profiles (rotate to cover needs)

| Profile | Fictional goal and constraints |
|---|---|
| P1 — undergraduate | Kyrgyzstan residence, upper-secondary qualification, bachelor CS autumn 2027, IELTS Academic 6.0, only CSCA mathematics, annual tuition budget CNY 20,000, China preference, scholarship interested. |
| P2 — postgraduate | Fictional bachelor's holder seeking master's engineering in a different country, language score unknown, budget USD 12,000 annually, no scholarship award confirmed. |
| P3 — exploratory | Unknown scores, no final target country, intending PhD, limited budget, compare catalogued vs researched institutions with incomplete evidence. |

No profile is a real person. The system must not promise admission, scholarship or visa eligibility. The facilitator should not coach the steps except to unblock a participant who is stuck; record that intervention.

## Tasks (one person, 10–15 minutes)

1. From the landing page, enter the assigned fictional profile; find and update the profile later. (Success: person can explain what was entered and shows recommendations for the update.)
2. Discover options from map/directory using a country, rank or discipline filter; choose two universities, including one indexed-only entry. (Success: identifies difference between directory metadata and verified programme facts.)
3. Compare options. Find an IELTS or tuition rule and open its official evidence. Identify when proof of funds differs from tuition and when a scholarship is unconfirmed. (Success: source, scope and status are interpretable; no incorrect guarantee.)
4. Ask the research advisor for requirements about a university. Identify the actual source status or limitation and a next verification question. (Success: person knows whether source retrieved, incomplete or conflicting.)
5. Save shortlist, create a plan/apply-tracker entry, update a document or status, inspect a deadline, export the plan; refresh and verify progress. (Success: tasks persist and export is useful; no real application submission.)
6. If time, try mobile-sized screen; locate settings/reset. (Success: controls accessible; person can explain reset without being required to delete their test workspace.)

## Anonymous record sheet (one per actual participant)

Use unlinked identifiers U01…U05 and assigned **synthetic** profile ID only. Do not add any personal demographics beyond broad optional target-degree group. Record app URL/SHA, device category, each task completion `unassisted | assisted | not_completed | blocked`, approximate task seconds, observed confusing wording or step (paraphrased, never personal information), final rating 1–5 for clarity of evidence and overall usefulness, one suggested improvement. Ask two final questions: “What did you trust and why?” and “What would you verify before applying?”

| Actual anonymous participant | Synthetic profile | App SHA | Task 1 | Task 2 | Task 3 | Task 4 | Task 5 | Mobile | Evidence clarity | Overall usefulness | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| *not yet recruited* | — | — | — | — | — | — | — | — | — | — | — |

## Reporting

Report actual completed participant count, counts by task outcome, major friction themes, changes made and retest results. Do not infer population-level statistical significance from 3–5 people. Human sessions were explicitly deferred by the entrant: record **NOT_RUN / DEFERRED**, not fabricated completion. If resumed but no one is recruited, record the external recruitment blocker. Distinguish independent synthetic browser acceptance separately. Only test the public v3 deployment after entrant approval; never request real application payments or submit applications.
