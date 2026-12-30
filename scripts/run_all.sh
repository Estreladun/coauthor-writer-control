#!/bin/bash
set -euo pipefail

EXPERIMENT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$EXPERIMENT_ROOT"

EXPERIMENT_PYTHON="${EXPERIMENT_PYTHON:-python3}"
EXPERIMENT_NODE="${EXPERIMENT_NODE:-node}"

if [ -d "$EXPERIMENT_ROOT/runtime/python" ]; then
  export PYTHONPATH="$EXPERIMENT_ROOT/runtime/python${PYTHONPATH:+:$PYTHONPATH}"
fi

export TMPDIR="$EXPERIMENT_ROOT/tmp"
export MPLCONFIGDIR="$EXPERIMENT_ROOT/runtime/matplotlib"
export XDG_CACHE_HOME="$EXPERIMENT_ROOT/runtime/cache"
mkdir -p "$TMPDIR" "$MPLCONFIGDIR" "$XDG_CACHE_HOME" logs results/audit

"$EXPERIMENT_PYTHON" scripts/test_parser.py > logs/parser_tests.log 2>&1
"$EXPERIMENT_PYTHON" scripts/preprocess.py > logs/preprocess.log 2>&1
"$EXPERIMENT_PYTHON" scripts/analyze.py > logs/analysis.log 2>&1
"$EXPERIMENT_PYTHON" scripts/render_results.py > logs/render.log 2>&1
"$EXPERIMENT_PYTHON" scripts/finalize_report.py > logs/report.log 2>&1
"$EXPERIMENT_PYTHON" -c 'import pandas as pd, json; from pathlib import Path; s=pd.read_csv("data/processed/sessions.csv"); Path("results/audit/replay_reference.json").write_text(json.dumps(dict(zip(s.session_id, s.final_text)), ensure_ascii=False))'
"$EXPERIMENT_NODE" scripts/verify_replay.mjs > logs/independent_replay.log 2>&1
"$EXPERIMENT_PYTHON" scripts/qa_browser.py > logs/browser_qa.log 2>&1
"$EXPERIMENT_PYTHON" scripts/verify_outputs.py > logs/final_verification.log 2>&1
printf 'Base experiment completed. See reports/ and results/.\n'

bash scripts/run_extensions.sh
