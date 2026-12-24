# Applicant workspace and funding evidence

AdmitProof stores an anonymous plan, not a university application. Changing a tracker status never sends documents, pays a fee, applies for aid or contacts a university. Do not enter names, account numbers, passport information, personal contact details or credentials.

## Try the whole path

With the backend dependencies installed and the real catalogue built, run from `backend/`:

```bash
python -m admitproof_global.catalog --seed data/global-universities.json --output data/global-catalog.sqlite3
python -m admitproof_global.workspace.smoke
python -m pytest -q tests/test_global_workspace.py
```

The smoke starts a loopback API, saves a synthetic Beihang application, stops the process, starts a separate process on the same disposable SQLite database, exports the plan and deletes it. It checks the public, nonfixture ranking snapshot, disputed scholarship figures, fee categories and isolation. It does not test an external deployment or submit an application.

Browser example: choose bachelor / computer science / autumn 2027, CNY 30,000 annual tuition and “scholarship required.” Track the Beihang CS program, check one document, add a non-identifying note, and refresh. The funded route's April 30 deadline is distinct from the May 30 application deadline. The CNY 120,000 evidence threshold refers to a guarantor's deposit certificate, not a second bill. Export the plan to retain the underlying official links.

## HTTP contract

All routes below are under `/v3`. Only the create route returns the 32-random-byte workspace capability. Send it in the `Authorization: Bearer …` **header**, never in a URL, analytics, logs or a share link.

| Method and route | Input | Result |
|---|---|---|
| POST `/workspace` | Empty or `{}` | 201; `{token,workspace}`. New revision is 1. |
| GET `/workspace` | Bearer | Current revision, profile, shortlist, applications, notes, research refs and last saved time. |
| PUT `/workspace` | Bearer + complete writable state with current integer `revision` | Atomic replacement, returns the incremented revision. Read and explicitly retry on 409; never blindly overwrite. |
| DELETE `/workspace?revision=N` | Bearer + current revision | 204; the capability can no longer read or export this plan. |
| GET `/workspace/plan` | Bearer | Per-program checklist, progress, next steps, unresolved questions, scoped costs, public research refs, sources and a chronological calendar. |
| GET `/workspace/export` | Bearer | Same content as a downloadable JSON file, without the capability. It **does** contain the owner's profile and notes: review it before sharing. |
| POST `/finance` | Optional profile, university or program IDs and tuition-budget filter | Evidence by program; no storage, contact or external query. |

Missing/invalid authorization: 401. Unknown or expired capability: 404. Revision conflict: 409. Invalid references or schema: 422. Oversized payload: 413. Capacity or request limit: 429. Unavailable local data/storage: 503.

Example replacement body (use the actual university identifier returned by the directory):

```json
{
  "revision": 1,
  "profile":{"degree":"master","discipline":"computer_science","intake":"2027-autumn","budget":{"amount":"35000","currency":"GBP","period":"annual_tuition"}},
  "saved":["ror:052gg0110"],
  "applications":[{"university_id":"ror:052gg0110","program_id":"oxford-msc-advanced-cs","status":"preparing","completed":[]}],
  "notes":[{"university_id":"ror:052gg0110","text":"Check fee classification against official guidance."}],
  "research":[]
}
```

Generalized profile fields are defined by `admitproof_global.profile.ApplicantProfile`. The same model is used for matching and financial comparisons. No currency conversion or grade equivalency is assumed. User-checkable document IDs come from the current plan. An application is identified by university **and** program, not university name. Its status is one of `researching`, `preparing`, `submitted`, `decision_received`, `withdrawn`. An unscoped institution gets personal planning tasks, not a fabricated admissions checklist. No exact deadline is generated from an unknown year. If a preference changes, only applicable scholarship documents and calendar entries are shown.

A research reference is `{university_id,snapshot_id}` for a **public** source observation, not a private job or query. While the source exists, the API saves its server-verified university association, URL, observed time, content digest and version. The export retains those references after the research cache expires. A missing snapshot during restore remains visibly unavailable; client-supplied URLs or “verified” claims are not accepted. Seeing a public page is not proof that its contents meet an applicant's requirements.

## Retention and privacy boundaries

The API stores only a one-way digest of each random capability, plus the user-selected generalized profile, bounded notes and progress in a local owner-readable SQLite file. Separate it from the ranking database. Use `ADMITPROOF_WORKSPACE_DB` to configure its path on persistent local disk. Access expires after 30 days without a saved update; expired rows are purged on the next workspace access. Writes require a current revision. Limits: 1,024 active workspaces, 30 institutions per shortlist, 30 applications, 30 notes (800 characters each), 64 public research references and 96 KiB per request. No document uploads. Common contact, credential and ID-like strings are rejected; a text filter **cannot guarantee anonymity**.

Browser storage contains the anonymous capability and a local copy of the last saved editable state. Use a private profile on a shared device. If the free host loses its ephemeral disk, the same browser can offer to restore its saved state to a new workspace; clearing browser data removes that fallback. A local export keeps historical citation metadata and is especially useful before clearing storage. There is no password recovery, cross-device synchronization or production backup guarantee. Database values are not end-to-end encrypted. No workspace or personal profile is sent to an external source or hosted telemetry.

## What the financial view knows

There are 5 fully reviewed 2027 China CS routes and 8 **partially researched** international program rows. The ranking index does not supply prices or admission facts. Unknown fields stay null. A cross-currency budget, course with a different fee period, or unresolved fee group never receives an invented conversion or single price. “Within budget” compares only same-currency annual tuition. Application fees, living estimates, proof of funds and scholarships are deliberately excluded from that arithmetic.

The supplementary register `backend/admitproof_global/workspace/finance_evidence.json` has six scoped amount observations and eight program–funding-source links (seven distinct funding programs; CSC Type A is evaluated separately on two university routes). All are tied to official source IDs already in the original catalogue. The finance projection verifies the frozen original catalogue and supplemental register SHA-256 before use. No live body fetch or factual freshness is claimed; see each item's date and locator.

| Institution | What was checked | Material boundary |
|---|---|---|
| [Beihang 2027 undergraduate guide](https://is.buaa.edu.cn/en/info/1515/3617.htm) | Application fee, freshman/talent awards and distinct April scholarship deadline. | CSC Type A is for Chinese-taught majors there, not the reviewed English CS route. A current-year graduate with a school recommendation still needs an institutional assessment. |
| [NPU 2027 guide](https://studyat.nwpu.edu.cn/info/1089/2124.htm) | CNY application fee and freshman award routes. | The reviewed English CS major is not marked for CSC Type A. No presidential award tier assumed. |
| [Jinan 2027 guide](https://zsb.jnu.edu.cn/2026/1208/c40322a868602/page.htm) | Application fee and first-year Guangdong award. | A potential benefit is not a deduction. The reviewed guide does not establish a numeric bank-balance requirement. |
| [Jiangsu CS programme](https://oec.ujs.edu.cn/en/PROGRAMS/Bachelor/Computer_Science___Technology.htm) | First-year application fee, CNY monthly living estimate, tuition and family financial evidence. | The USD 5,000 figure is a recommended value for supporting financial evidence, not tuition. |
| [SJTU Global College](https://gc.sjtu.edu.cn/admission/international-undergraduate-admission/fees-and-scholarships/) | USD application fee, CNY monthly living estimate, separately competitive municipal and university awards. | The two published figures for the first-class accommodation subsidy remain disputed. No figure is treated as awarded. |
| [ETH](https://ethz.ch/students/en/studies/financial/tuition-fees.html), [Oxford CS](https://www.ox.ac.uk/admissions/graduate/courses/msc-advanced-computer-science), [Oxford economics](https://www.ox.ac.uk/admissions/graduate/courses/msc-economics-development) | Different official tuition groups/periods; Oxford CS living range. | Residence is not an institutional fee assessment. No assumption that another course shares its fee or living estimate. |
| [MIT EECS](https://www.eecs.mit.edu/academics/graduate-programs/admission-process/graduate-admissions-faqs/), [MIT Biological Engineering](https://be.mit.edu/graduate-program/how-do-i-apply/) | Separately sourced application fees. | EECS support follows admission and is conditional. That policy is not transferred to Biological Engineering. |

The [program source register](V3-REVIEWED-SOURCES.md) gives international degree, subject and intake scope. Documents, award links, closing hours and scholarship eligibility are shown only to the extent established. No per-applicant admission probability, funding award, converted total cost, official submission or offer acceptance is calculated.
