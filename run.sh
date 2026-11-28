#!/bin/bash
# One-click runner (Mac/Linux): double-click or run ./run.sh
# Fails loudly: any step that exits non-zero stops the script (no dashboard
# from a failed/partial run). Requires Python 3.11 (matches CI).
set -euo pipefail
cd "$(dirname "$0")"

PYVER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
if [ "$PYVER" != "3.11" ]; then
  echo "ERROR: python3 is $PYVER; this library requires Python 3.11 (CI-pinned)." >&2
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi
source .venv/bin/activate
echo "Installing requirements..."
pip install -q -r requirements.txt
echo "Running full strategy library (this takes a while — hours for 1,500+ modes)..."
python3 run_all_strategies.py
echo "Building dashboard..."
python3 tools/generate_dashboard.py
echo "Done. See data/final_summary_report.csv and taa_library_dashboard.html"
