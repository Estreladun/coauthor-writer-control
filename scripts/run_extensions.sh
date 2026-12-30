#!/bin/bash
set -euo pipefail

EXPERIMENT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$EXPERIMENT_ROOT"

EXPERIMENT_PYTHON="${EXPERIMENT_PYTHON:-python3}"

if [ -d "$EXPERIMENT_ROOT/runtime/python" ]; then
  export PYTHONPATH="$EXPERIMENT_ROOT/runtime/python${PYTHONPATH:+:$PYTHONPATH}"
fi

export TMPDIR="$EXPERIMENT_ROOT/tmp"
export MPLCONFIGDIR="$EXPERIMENT_ROOT/runtime/matplotlib"
export XDG_CACHE_HOME="$EXPERIMENT_ROOT/runtime/cache"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
mkdir -p "$TMPDIR" "$MPLCONFIGDIR" "$XDG_CACHE_HOME" extensions/logs logs

"$EXPERIMENT_PYTHON" scripts/test_extensions.py > extensions/logs/unit_tests.log 2>&1
"$EXPERIMENT_PYTHON" scripts/extend_extract.py > extensions/logs/extraction.log 2>&1
"$EXPERIMENT_PYTHON" scripts/extension_stats.py > extensions/logs/retention_analysis.log 2>&1
"$EXPERIMENT_PYTHON" scripts/extend_choice.py > extensions/logs/choice_analysis.log 2>&1
"$EXPERIMENT_PYTHON" scripts/extend_render.py > extensions/logs/render.log 2>&1
"$EXPERIMENT_PYTHON" scripts/qa_browser.py > logs/browser_qa.log 2>&1
"$EXPERIMENT_PYTHON" scripts/qa_extensions.py > extensions/logs/browser_qa.log 2>&1
"$EXPERIMENT_PYTHON" scripts/verify_extensions.py > extensions/logs/final_verification.log 2>&1
"$EXPERIMENT_PYTHON" scripts/verify_outputs.py > logs/final_verification.log 2>&1
"$EXPERIMENT_PYTHON" scripts/package_handoff.py > extensions/logs/packaging.log 2>&1
printf 'Extension experiment and verification completed.\n'
