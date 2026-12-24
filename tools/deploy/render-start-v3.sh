#!/usr/bin/env bash
# Free-tier, single process, no request access logs. May cold-start. The workspace
# and dynamic observation cache are ephemeral on a free instance. Browser backup
# and export are the user-controlled recovery path, not a claim of permanent hosting.
set -euo pipefail
cd "$(dirname "$0")/../.."
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONDONTWRITEBYTECODE=1
umask 077
state="${ADMITPROOF_STATE_DIR:-/tmp/admitproof-v3-public}"
mkdir -p "$state"
chmod 700 "$state"
export ADMITPROOF_WORKSPACE_DB="${ADMITPROOF_WORKSPACE_DB:-$state/workspace.sqlite3}"
export ADMITPROOF_RESEARCH_DB="${ADMITPROOF_RESEARCH_DB:-$state/research-v1.sqlite3}"
# Network mode only enables the bounded allowlisted official-source tool, not a paid AI provider.
export ADMITPROOF_RESEARCH_NETWORK="${ADMITPROOF_RESEARCH_NETWORK:-on}"
export ADMITPROOF_SOURCE_OBSERVATIONS="${ADMITPROOF_SOURCE_OBSERVATIONS:-$PWD/qa/eval-v2/actual-source-observations-2026-12-24.json}"
export ADMITPROOF_INDEPENDENT_EVAL_DIR="${ADMITPROOF_INDEPENDENT_EVAL_DIR:-$PWD/qa/eval-v2}"
cd backend
exec python -m uvicorn admitproof_global.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1 --no-access-log --limit-concurrency 12 --timeout-keep-alive 5
