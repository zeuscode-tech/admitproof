# AdmitProof — evidence desk (frontend)
Next.js frontend for the 2027 China CS admissions demo. This is not an admissions authority or a scholarship predictor. Real comparison results come from the separate FastAPI backend; this UI includes no model, payment or application submission service.

## Run
Requires Node 20.9+ (tested here on Node 24), npm and the compatible FastAPI v1 backend. Install using the lockfile. The backend origin is configured when Next starts/builds; browser requests stay on the same origin. Never put provider keys in this frontend. Set the origin to a loopback or a trusted deployment under your control, not a URL supplied by an applicant.
```sh
npm ci
export NEXT_TELEMETRY_DISABLED=1
export ADMITPROOF_API_ORIGIN=http://127.0.0.1:8000
npm run dev -- -H 127.0.0.1 -p 3000
```
- `/`: calls GET /v1/programs, POST /v1/compare, POST /v1/ask and GET /v1/reliability. Starts with a clearly labeled fictional applicant. Real data only from the backend; if unavailable, an error is shown.
- `/preview`: independent UI walkthrough using deliberately fictional schools and passages, prominently labeled. No external agents, official data or evaluator runs are simulated as real.
- Closed source inspector restores focus. Links open an explicit official HTTPS host associated with the selected program; each conclusion must retain source scope, locator and passage. The approved source-host table lives in lib/domain.mjs. Update alongside a reviewed catalog revision.
- Budget comparisons are annual tuition only. User edits do not silently refresh the previously shown result; choose “Update comparison”. Do not type any personal identifying information in the follow-up field.
- Source dates are research observation dates, not an assertion that the URL was just contacted. Reviewer paraphrases are labeled; approval and award probabilities are omitted.

## Verify
```sh
npm test
NEXT_TELEMETRY_DISABLED=1 npm run build
npm start -- -H 127.0.0.1 -p 4197
```
From a second terminal with Python Playwright and Chromium installed:
```sh
python tests/browser_smoke.py --base http://127.0.0.1:4197 --out /tmp/admitproof-ui-smoke
# Add --live only when the actual FastAPI process is configured and running.
```
Set `CHROMIUM` to the browser executable if not /usr/bin/chromium. The ordinary test touches the explicit illustrative UI plus one injected service outage; it is not live admissions accuracy evidence. Use `--live` for the separate local FastAPI/catalog source path. The source release does not require Playwright to serve the app.

See [product handoff and 28 acceptance scenarios](docs/product-qa.md). Source checks/UI regression counts are not mixed with Future AGI gold evaluation counts. Only release an evaluation claim after the actual backend run, dataset and metrics are verified.
