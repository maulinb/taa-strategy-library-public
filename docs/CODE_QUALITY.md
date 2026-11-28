# Code quality tooling

All free and work on this private repo (GitHub Actions + Dependabot).

| Tool | Where | Blocking? |
|---|---|---|
| Ruff lint, changed files only | `.github/workflows/code-quality.yml` → `ruff-changed` | **Yes** |
| Ruff format check, changed files only | `.github/workflows/code-quality.yml` → `ruff-changed` | **Yes** (since the Oct 29, 2026 reformat merge) |
| Ruff full report + format check | `code-quality.yml` → `ruff-report` | No (report) |
| prices_daily scan (`tools/scan_prices_daily.py`) | `code-quality.yml` → `prices-daily-scan` | No (until the 89-method fix is done) |
| Gitleaks secret scan, pip-audit | `ci.yml` (unchanged) | as before |
| Test gates + coverage (feature-branch pushes) | `code-quality.yml` → `tests` | Yes (coverage: no threshold) |
| Regression test | `code-quality.yml` → `regression` | No (until H1 fixed) |
| Dependabot (pip + GitHub Actions, weekly) | `.github/dependabot.yml` | opens PRs |

Config: `ruff.toml` (Python 3.11, rules E, F, W, I, B; E501/E402/E731/E741 ignored).

## Pre-commit hooks (recommended)

```bash
pip install -r requirements-dev.txt && pre-commit install
```

On each commit this runs, on staged files only: Ruff lint, Ruff format **check**
(never rewrites), Gitleaks, `check-yaml`, `check-merge-conflict`, and
`check-added-large-files` (limit 15 MB, so literature PDFs pass).
`pre-commit run --all-files` shows the whole-repo picture (expect many legacy Ruff hits).

## Tests + coverage in CI

`ci.yml` runs the five README test gates + unit tests on main and PRs to main.
`code-quality.yml` → `tests` runs the same gates on pushes to every other branch,
with a coverage report (artifact `coverage`; no threshold). `regression` runs
`tests/test_regression.py` non-blocking until issue H1 (stale baselines) is fixed;
then drop its `continue-on-error`.

## Run locally

```bash
pip install -r requirements-dev.txt
ruff check path/to/file.py          # lint what you touched (what CI enforces)
ruff check --statistics --exit-zero . # whole-repo counts by rule
ruff format --check .               # formatting report (no changes)
```

`ruff check --fix file.py` auto-fixes safe issues -- only on files you're already
changing; don't mass-fix the repo in one commit.

## Tightening later

1. Clean up one rule at a time (start with F401 unused imports, F841 unused variables).
2. When the full report hits zero for the selected rules, remove `continue-on-error`
   from `ruff-report` and drop `--exit-zero`.
3. Once the prices_daily scan exits 0, remove `continue-on-error` from `prices-daily-scan`.
4. ~~Optionally add `ruff format --check` as blocking after a one-time reformat commit (agreed with Maulin).~~ Done Oct 29, 2026: after the repo-wide reformat merge (91deb242), `ruff-changed` blocks on `ruff format --check` for changed files.
5. Remove entries from `ignore` in `ruff.toml` as they become affordable.
