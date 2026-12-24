#!/usr/bin/env bash
# Explicit build command for an approved free Render service. No paid APIs.
set -euo pipefail
cd "$(dirname "$0")/../.."
export FI_AUTO_INSTRUMENT=0 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONDONTWRITEBYTECODE=1
cd backend
python -m pip install -r requirements.lock
python -m admitproof_backend.catalog --seed data/catalog.json --output data/catalog.sqlite3
python -m admitproof_backend.benchmark --output data/reliability.json
# Exact v2 oracle is regenerated against the identical compiled catalogue used by
# the runtime; the original baseline, gold cases and module sources stay unchanged.
python -B ../qa/eval-v2/run_eval.py --backend "$PWD" --db "$PWD/data/catalog.sqlite3" --label candidate
# This local deterministic import consumes the pinned, legally reusable compact data
# fixture; it does not fetch large external ranking files during the service build.
python -m admitproof_global.catalog --seed data/global-universities.json --output data/global-catalog.sqlite3
