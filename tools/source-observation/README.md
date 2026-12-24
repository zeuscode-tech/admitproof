# AdmitProof — operator-triggered source observation tool (Track 05)

**Status: standalone candidate, 22/22 offline tests passed; live connectivity unverified.** This is not part of the release/backend and does not change reviewed admissions evidence. Standard Python 3.10+ only, no dependencies, account, credentials, applicant information, AI/provider, or billing.

## Run (explicit operator command)
```sh
python -B -m unittest -v
python -B source_freshness.py --source js_prog --source sj_gcfees --source bh_subjects > observation-first.json
python -B source_freshness.py --source js_prog --source sj_gcfees --source bh_subjects --baseline observation-first.json > observation-next.json
```
The CLI accepts only ten source IDs for this exact reviewed catalog edition (defaults to all ten). No caller-supplied URL, HTTP body, arbitrary headers, API endpoint, scheduler, redirect following, applicant data or cookie/session input. Local catalog is verified by SHA256 `99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38`; ten exact URLs are independently hardcoded and checked. Bundled `catalog.json` is an unchanged duplicate. If the catalog changes, review the new edition and update this tool explicitly; do not bypass the pin. `--baseline` compares with a prior same-catalog observation file, not a factual approval.

## What results mean
- `accessible_matching_format`: transport reached an HTTP 200 of the expected bounded structure, not proof of an authoritative current fact. It can still be stale or a challenge/notice page.
- `first_observation`: first actual local body digest; no known historical byte baseline. The existing web-researched catalog has no body digest, so do not invent one.
- `byte_identical_to_prior_observation`: matching bytes only, not school verification. `body_bytes_changed`: any changed bytes; navigation, dynamic markup or real source updates could cause it.
- `literal_fragment_found` or `literal_fragment_not_found`: diagnostic limited HTML text matching for the reviewed short excerpts. Parser does not determine visible content in every layout or interpret qualifications. PDF is raw-byte digest and magic/type only; no PDF claim verification or score extraction.
- `not_verified`: DNS, HTTP, policy, format, size, timeout or transport failure. In particular, a redirect is reported without following it. Never infer that a university or program is unavailable from a probe failure in this environment.
- Every outcome retains `requires_human_review=true` and `factual_freshness=not_assessed`. No auto-update to evidence, no automatic approval; even an exact source match can contain conflicting values (SJTU housing subsidy case) or a different intake/campus scope.

## Protective controls
Exact ten source URL/HTTPS checks, no query, fragment, userinfo, alternate port or off-path request, public DNS only, rejection of any non-public answer, numeric IP connection with peer equality, validated system-CA TLS hostname/SNI, no unattended credentials, no redirects or environment proxies. Up to two resolved public address attempts for connection/TLS failures only; no status retry on 403/429 or CAPTCHA. Response identity only, expected HTML/PDF content type, byte limits HTML 1 MiB / PDF 5 MiB, announced body size validation, per-socket timeout 3s; one isolated child per source with 10s receive deadline and bounded termination. Total scheduling budget 75s plus bounded process teardown; not a guaranteed 75s completion SLA. Baseline local JSON limited to 128 KiB. No raw HTML/PDF, redirect target, headers, exception body or IPs in reports. STDOUT only; no data writes by checker. Exit 2 if any probe is not verified, 0 only means selected transport observations matched expected structure, never factual freshness.

## Measured test results
22/22 offline test cases passed, including actual separate-process wall timeout against a sleeping fixture, exact pinned local catalog, tampered catalog, wrong path on allowed host, mixed public/private DNS, IPv4-mapped private IPv6, peer/TLS SNI mock, blocked direct redirects, size/encoding, type/magic checks, unchanged/changed bytes, first observation, script-omitted anchor, conflicting SJTU anchor fragments, bad/missing prior, and total budget. These do not establish live TLS or server response success.

Final candidate's bounded real attempt at 2026-12-24T04:19:30.470553Z, IDs js_prog (Jiangsu HTML), sj_gcfees (SJTU HTML) and bh_subjects (Beihang PDF): all three fail closed at DNS in this environment, without HTTP response or body digest. Earlier normal and elevated bounded attempt also returned the same observed blocker. No actual university outage is inferred. `live-sample.json` contains exact final candidate output. Non-zero process exit expected and verified. Re-run from an operator's normal authorized internet-enabled environment before any live transport claim. Use only official browser/manual sources for decisions until then.

No backend/release changes, no applicant state mutation, no paid services. Do not present this candidate as live browsing in the hackathon demo. 

