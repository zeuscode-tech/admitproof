# Future AGI: rehearse one judge case without a hosted workspace

Run the real AdmitProof `POST /v1/ask` endpoint in-process using the frozen synthetic **V2-13** request. The profile is empty. The published SJTU housing-subsidy figures are **CNY 1,000 and 1,100 per month**; the agent must select neither. **CNY 100,000 is proof of funds**, not a subsidy, fee or tuition.

This is **one local rehearsal**, not a new benchmark or a hosted test. It uses the unchanged case and catalogue, actual FITracer span, ALK guard in the application, and 14 local ALK equality checks against the oracle. Check the `local_checks` map for individual outcomes. The separate historical [22/48 → 48/48 benchmark](../../qa/eval-v2/README.md) stays local.

## Run now: no keys, network or model call

Use a **clean Git checkout**, Git and the pinned Python 3.12 backend environment. No server, seeded database, Node or website deployment is needed. From the repository root, with that environment active:

```sh
PARENT=$(mktemp -d)
python -B tools/futureagi-smoke/rehearse.py --out "$PARENT/dry-run"
python -m json.tool "$PARENT/dry-run/manifest.json"
python -m json.tool "$PARENT/dry-run/local-case.json"
python -B -m unittest discover -s tools/futureagi-smoke -p 'test_*.py'
```

The output directory must be new, outside the checkout, and in an existing parent. The CLI refuses a dirty tree, unknown arguments, arbitrary questions/URLs and existing output. In CI, run before regenerating the tracked v2 reliability report. The isolated subprocess compiles approved data into a disposable SQLite, runs the case through FastAPI, and discards the question, full response and database. A Python audit hook denies DNS lookup, connect and datagram send APIs; the subprocess does not inherit API keys, custom provider settings or proxy variables. This is not a general-purpose process sandbox. Run only trusted, reviewed repository code and dependencies.

Outputs: exact Git SHA, UTC run times, oracle/catalogue hashes, SDK versions, actual selected facts on success, local span/trace IDs, counts and per-check pass/fail. `manifest.json` binds the case report by SHA-256. Only the privacy-projected **public** case facts survive, not raw spans, questions, applicant profiles or machine environment. A semantic failure returns exit 1, writes its boolean checks and produces no packet. A setup, pin, privacy or execution error exits nonzero without accepting a result.

## Optional hosted transfer (operator only)

1. Independently check the workspace identity in the Future AGI dashboard, remaining **free Observe allowance**, spend limit, retention, and an existing isolated Observe project named **admitproof-synthetic-smoke**. Confirm all online evaluations, Error Feed, model/insight tasks and other metered automations for this project are off. A wrong project name can create a project automatically. **Stop** if the project, permissions or no-charge coverage is uncertain. Do not add a card, change plan, change a shared project, or run hosted evaluation under an unverified allowance.
2. Only after these checks, rehearse again from the intended clean release and explicitly request **local** packet preparation:

   ```sh
   python -B tools/futureagi-smoke/rehearse.py --out "$PARENT/ready" \
     --prepare-transfer --confirmed-free-isolated-observe
   ```

   Even these flags **do not transmit**. A passing case additionally writes `one-trace.pb`: one standard OTLP Protobuf trace, maximum 8 KiB. The actual application span's ID, trace ID, timing and allowlisted workflow event names/timestamps are preserved. Raw attributes, request text, outputs, scores from other cases, SDK resource/host data, user/session IDs and auth fields are omitted. Git SHA, case ID and **local** check counts are explicitly labeled. The capture uses the same real in-memory exporter as the application, retaining a reference only for this one isolated request. Verify the packet hash against `manifest.json` before transferring. The public demo has no hosted exporter.
3. Only in the approved workspace, send this **single** prepared packet via the [official OTLP/HTTP ingestion contract](https://docs.futureagi.com/docs/integrations/opentelemetry), to the documented Future AGI HTTPS host. Use a locally provisioned, owner-only temporary headers file on a trusted machine; never put key values in chat, command-line arguments, screenshots or the repository. For example, for a pre-provisioned `$FI_HEADER_FILE` with the two provider-specified headers, permission 0600, and `$PARENT/ready` from step 2:

   ```sh
   (
     umask 077
     cd "$PARENT/ready" || exit 1
     curl -q --proto '=https' --noproxy '*' --connect-timeout 5 --max-time 12 --retry 0 \
       --header "@${FI_HEADER_FILE:?private headers file required}" \
       --header 'Content-Type: application/x-protobuf' --data-binary @one-trace.pb \
       --output collector-response.private --silent --show-error --write-out 'HTTP %{http_code}\n' \
       'https://api.futureagi.com/tracer/v1/traces'
   )
   ```

   No redirects, verbose logging, custom endpoint, retries or bulk exports. Never publish the headers file or raw response. A timeout is ambiguous: **do not resend automatically**. Check the trace ID in Observe first; a collector success alone is not proof of persistence. No hosted eval or model call belongs to this command.
4. In the isolated project's Observe view, select the UTC time range and look up **exactly the trace ID from local-case.json**. Confirm the one span and span ID, Git SHA, case ID, event counts and local-eval label match. Only after **reading the trace back** record “hosted Observe readback verified” alongside UTC verification time, tested SHA and mode. If not found, report not verified. Do not upgrade `manifest.json` (local evidence) into an assertion of hosted success.
5. Save a minimal note documenting what the operator observed. Where available, download the individual raw trace JSON using the trace drawer and validate it with `verify_hosted_export.py` against the local packet; publish only the strict redacted receipt. [Actual one-case receipt](../../qa/futureagi-hosted/README.md). Keep org/account details, credentials, private project URLs, browser profile and other traces out of any judge artifact. Future AGI's current [export documentation](https://docs.futureagi.com/docs/observe/reference/export-formats) says the explorer's exact CSV control is disabled; **do not fabricate a CSV, enable recurring exports, or claim local output came from the dashboard.** Archive privately first, review before public release.
6. [Published Developer pricing](https://docs.futureagi.com/docs/billing/reference/pricing) lists 14-day Observe retention; sponsor limits may differ. If the first trace would expire before judging, one fresh free synthetic check on January 5–6 can cover the January 9–10/16 rounds. Check actual remaining quota first. Hosted eval is a different meter: only verify it separately with explicit free coverage, synthetic data, and no paid provider. Until then report local ALK evaluation and hosted Observe status separately.
