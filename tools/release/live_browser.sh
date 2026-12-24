#!/usr/bin/env bash
# Run only against real localhost production Next and API; dependencies/build already installed.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
out=${1:?usage: bash tools/release/live_browser.sh /absolute/output-directory}
[[ "$out" = /* ]] || { echo 'Use an absolute output path' >&2; exit 2; }
mkdir -p "$out"
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True NEXT_TELEMETRY_DISABLED=1
export ADMITPROOF_API_ORIGIN=http://127.0.0.1:8000
export ADMITPROOF_CATALOG="$repo/backend/data/catalog.sqlite3" ADMITPROOF_REPORT="$repo/backend/data/reliability.json"
export ADMITPROOF_INDEPENDENT_EVAL_DIR=${ADMITPROOF_INDEPENDENT_EVAL_DIR:-"$repo/qa/eval-v2"}
export CHROMIUM=${CHROMIUM:-$(python -c 'from playwright.sync_api import sync_playwright; p=sync_playwright().start(); print(p.chromium.executable_path); p.stop()')}
backend_pid=''
frontend_pid=''
logs=$(mktemp -d)
cleanup() {
  [[ -z "$frontend_pid" ]] || kill "$frontend_pid" 2>/dev/null || true
  [[ -z "$backend_pid" ]] || kill "$backend_pid" 2>/dev/null || true
  wait "$frontend_pid" 2>/dev/null || true
  wait "$backend_pid" 2>/dev/null || true
  # Server logs stay temporary. Do not publish request data, internal paths or startup environment.
  rm -f -- "$logs/backend.log" "$logs/frontend.log"
  rmdir -- "$logs" 2>/dev/null || true
}
trap cleanup EXIT
# Refuse to test an unrelated service occupying either expected port.
if curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:8000/health >/dev/null 2>&1 || curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:3000/ >/dev/null 2>&1; then
  echo 'Port already in use: stop the intended existing demo processes before running integration CI' >&2; exit 2
fi
start_backend() {
  local observation=$1
  (cd "$repo/backend"; export ADMITPROOF_SOURCE_OBSERVATIONS="$observation"; exec python -m uvicorn admitproof_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log) >"$logs/backend.log" 2>&1 & backend_pid=$!
}
start_backend "$repo/qa/eval-v2/actual-source-observations-2026-12-24.json"
(cd "$repo/frontend"; exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000) >"$logs/frontend.log" 2>&1 & frontend_pid=$!
wait_http() {
  local url=$1 pid=$2
  for _ in $(seq 1 45); do
    kill -0 "$pid" 2>/dev/null || { echo "Local service exited: $url" >&2; return 1; }
    if curl --noproxy '*' -fsS --max-time 2 "$url" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  echo "Local service did not become ready: $url" >&2; return 1
}
wait_http http://127.0.0.1:8000/health "$backend_pid"
wait_http http://127.0.0.1:3000/ "$frontend_pid"
# Ensure the measured expanded report matches this exact runtime database and implementation.
curl --noproxy '*' -fsS --max-time 10 http://127.0.0.1:8000/v1/reliability | python -c 'import json,sys; x=json.load(sys.stdin); y=x["independent_v2"]; assert x["measured"] is True and y["status"]=="measured" and y["baseline"]["cases_passed"]==22 and y["baseline"]["cases_total"]==48 and y["candidate"]["cases_passed"]==y["candidate"]["cases_total"]==48, "Exact source-bound local evaluation unavailable"'
python -B "$repo/frontend/tests/browser_smoke.py" --base http://127.0.0.1:3000 --out "$out/browser" --live
python -B "$repo/frontend/tests/browser_v2.py" --base http://127.0.0.1:3000 --out "$out/browser-v2" --expect-evaluation
# Exercise separately identified synthetic observation states via a distinct backend process.
kill "$backend_pid"; wait "$backend_pid" || true; backend_pid=''
start_backend "$repo/qa/eval-v2/observations-valid.json"
wait_http http://127.0.0.1:8000/health "$backend_pid"
python -B "$repo/frontend/tests/browser_v2.py" --base http://127.0.0.1:3000 --out "$out/browser-v2-synthetic" --synthetic-source-observations

