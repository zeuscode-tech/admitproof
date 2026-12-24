#!/usr/bin/env bash
# Exact production Next build + combined v3 API; isolated synthetic workspaces and local eval.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
out=${1:?usage: bash tools/release/global_browser.sh /absolute/evidence-output}
[[ "$out" = /* ]] || { echo 'Use absolute evidence output' >&2; exit 2; }
mkdir -p "$out"
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True NEXT_TELEMETRY_DISABLED=1 ADMITPROOF_RESEARCH_NETWORK=off
export ADMITPROOF_CATALOG=${ADMITPROOF_CATALOG:-"$repo/backend/data/catalog.sqlite3"}
export ADMITPROOF_GLOBAL_CATALOG=${ADMITPROOF_GLOBAL_CATALOG:-"$repo/backend/data/global-catalog.sqlite3"}
export ADMITPROOF_REPORT=${ADMITPROOF_REPORT:-"$repo/backend/data/reliability.json"}
export ADMITPROOF_API_ORIGIN=http://127.0.0.1:8000
export CHROMIUM=${CHROMIUM:-$(python -c 'from playwright.sync_api import sync_playwright; p=sync_playwright().start(); print(p.chromium.executable_path); p.stop()')}
# No reuse of an existing deployed user's database. Keep capability state private and untracked.
state=$(mktemp -d); chmod 700 "$state"
export ADMITPROOF_WORKSPACE_DB="$state/workspace.sqlite3" ADMITPROOF_RESEARCH_DB="$state/research.sqlite3" ADMITPROOF_ALLOW_GLOBAL_FIXTURE=0
backend_pid='';frontend_pid=''
cleanup(){
  [[ -z "$frontend_pid" ]] || kill "$frontend_pid" 2>/dev/null || true
  [[ -z "$backend_pid" ]] || kill "$backend_pid" 2>/dev/null || true
  [[ -z "$frontend_pid" ]] || wait "$frontend_pid" 2>/dev/null || true
  [[ -z "$backend_pid" ]] || wait "$backend_pid" 2>/dev/null || true
  # Only delete this script's temporary private test data; never include DB or access logs in artifacts.
  rm -f -- "$state/backend.log" "$state/frontend.log" "$state/workspace.sqlite3" "$state/workspace.sqlite3-wal" "$state/workspace.sqlite3-shm" "$state/research.sqlite3" "$state/research.sqlite3-wal" "$state/research.sqlite3-shm"
  rmdir -- "$state" 2>/dev/null || true
}
trap cleanup EXIT
if curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:8000/v3/health >/dev/null 2>&1 || curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:3000/ >/dev/null 2>&1; then
  echo 'Expected local production-test ports already in use' >&2; exit 2
fi
(cd "$repo/backend"; exec python -m uvicorn admitproof_global.main:app --host 127.0.0.1 --port 8000 --no-access-log) >"$state/backend.log" 2>&1 & backend_pid=$!
(cd "$repo/frontend"; exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000) >"$state/frontend.log" 2>&1 & frontend_pid=$!
wait_http(){
  local url=$1 pid=$2
  for _ in $(seq 1 60); do
    kill -0 "$pid" 2>/dev/null || { echo "Local service exited: $url" >&2; return 1; }
    if curl --noproxy '*' -fsS --max-time 2 "$url" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  echo "Local service did not become ready: $url" >&2; return 1
}
wait_http http://127.0.0.1:8000/v3/health "$backend_pid"
wait_http http://127.0.0.1:3000/global "$frontend_pid"
python -B "$repo/frontend/tests/browser_global.py" --base http://127.0.0.1:3000 --out "$out/browser-v3"
