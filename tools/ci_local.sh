#!/usr/bin/env bash
# tools/ci_local.sh — Local CI-equivalent gate.
#
# Mirrors .github/workflows/ci.yml + code-quality.yml for use while GitHub
# Actions billing is unresolved. Run from the repo root before merging any
# PR to main; paste the PASS/FAIL summary into the PR as the merge record.
#
# Usage: bash tools/ci_local.sh [BASE_SHA]
#   BASE_SHA defaults to the merge-base with origin/main (for the
#   ruff-changed job). Exit code 0 = all blocking jobs passed.

set -u
cd "$(dirname "$0")/.."

PASS=0; FAIL=0
job() { # job <name> <command...>
  local name="$1"; shift
  echo "=== $name ==="
  if "$@" > /tmp/ci_local_job.log 2>&1; then
    echo "PASS: $name"; PASS=$((PASS+1))
  else
    echo "FAIL: $name (see /tmp/ci_local_job.log)"; FAIL=$((FAIL+1))
    tail -20 /tmp/ci_local_job.log
  fi
}

BASE_SHA="${1:-$(git merge-base origin/main HEAD 2>/dev/null || git rev-parse HEAD~1)}"

# 0. Python version — 3.11 or 3.12 per AGENT_PROCEDURES §6.5.
# 3.13 has no numpy/scipy wheels (source build fails); reject it and anything older.
job "python-version" bash -c 'v=$(python3 --version 2>&1); echo "$v"; case "$v" in "Python 3.11."*|"Python 3.12."*) exit 0;; *) exit 1;; esac'

# §7.6 pre-push checks (always)
job "diff-check" git diff --check
if command -v rg >/dev/null 2>&1; then
  # NOTE: rg exits 1 when nothing matches — that is the PASS case, not a failure.
  job "conflict-markers" bash -c 'rg -n "^<<<<<<< |^>>>>>>> " --glob "!*.png" --glob "!*.pdf" --glob "!*.parquet" . > /tmp/ci_local_markers.txt 2>&1; rc=$?; if [ $rc -eq 1 ]; then exit 0; elif [ $rc -eq 0 ]; then cat /tmp/ci_local_markers.txt; exit 1; else exit $rc; fi'
else
  job "conflict-markers" bash -c '! grep -rn "^<<<<<<< \|^>>>>>>> " --include="*.py" . | grep -v Binary'
fi

# ci.yml: syntax
job "syntax-compile" python3 -m compileall -q strategy_*.py data/*.py *.py

# ci.yml: smoke
job "smoke-import" python3 tests/test_smoke.py
job "smoke-docs" python3 tests/test_docs.py
job "smoke-registry" python3 tests/test_registry.py

# ci.yml: tier2
job "tier2-smoke" python3 tests/test_tier2_smoke.py

# ci.yml: import gate
job "import-gate" python3 tests/test_import_gate.py

# ci.yml: unit
job "unit-indicators" python3 -m pytest tests/test_indicators.py -q

# code-quality.yml: ruff on changed files (blocking in CI).
# NOTE: use python3 -m ruff — the bare `ruff` binary is not on PATH on every box.
CHANGED=$(git diff --name-only --diff-filter=ACMR "$BASE_SHA" HEAD -- '*.py' 2>/dev/null)
if [ -z "$CHANGED" ]; then
  echo "=== ruff-changed === (no changed Python files, skipping)"
else
  # shellcheck disable=SC2086
  job "ruff-changed" python3 -m ruff check $CHANGED
fi

# ci.yml: secrets (best-effort locally)
if command -v gitleaks >/dev/null 2>&1; then
  job "gitleaks" gitleaks detect --source . --config .gitleaks.toml --no-git -v
else
  echo "=== gitleaks === (not installed locally, skipping — CI will catch on billing restore)"
fi

echo ""
echo "----------------------------------------"
echo "LOCAL CI: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
