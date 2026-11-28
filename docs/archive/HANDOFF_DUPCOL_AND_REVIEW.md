> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Handoff: duplicate-column fix + review findings (2026-10-15)

For the dev team's agent. Nothing here is merged, and the main study (/workspace/clean-build) was not touched.
Per docs/AGENT_PROCEDURES.md, merging to main needs Maulin's approval.

## 1. Duplicate-column bug (fixed on branch `fix-duplicate-columns`, commit 2fc2438)

**Symptom:** `ValueError: Data must be 1-dimensional, got ndarray of shape (8600, 2|3)`. Ten strategies crashed with it:
CAA, Carry, CommodityValue, Conover, CrisisAlpha, DMS Triad, DMSBlends, DMSGlobalNav, FXSafeHaven and HYMom.
Some earlier variants also SKIPped silently, with errors like "ambiguous truth value", "duplicate labels" or "identically-labeled Series".

**Root cause:** two pieces of code combine to cause it.
- `data_loader.py::load_prices_with_fallback`: after a successful Yahoo download, it merges the download into the whole cache file and returns the **entire cache** (plus CASH) instead of just the tickers that were requested.
- `run_all_strategies.py::main()` (the on-demand download loop, around line 759): `pd.concat([prices, new_data], axis=1)` appends that whole frame again. The result is two copies of every column, so `prices["SPY"]` becomes a DataFrame and the SPY benchmark `record()` crashes.

The bug only triggers when a download succeeds. When Yahoo returns a 429 rate-limit error, the offline fallback returns only the requested tickers, so later strategies may or may not hit it.

**Fix:** two small changes.
- `data_loader.py` returns only the requested tickers.
- The runner drops any column in `new_data` that is already in `prices` before the concat.
- Strict Ruff passes on both files; 19 existing findings in them were fixed.

**Proof:** see the side copy at `/workspace/dupcol-fix`, with logs in `side_logs/` on Grok Bot's computer.
- All 10 strategies exit 0 on the fixed tree.
- CAA's n8 variants, which run before any download, match the main study exactly: 7.12% CAGR / 0.78 Sharpe and 5.57% / 1.04.
- The SPY benchmark is 10.82% CAGR in every run.

## 2. Proposed tickets (NOT filed in docs/problem_reports.db; Maulin reviews them first)

They're in `docs/DUPCOL_PROPOSED_TICKETS.csv` on this branch:
1. **High:** rerun the 10 strategies in the main study after the merge and replace their rows.
2. **Medium:** DMSBlends shows Sharpe 1.8 to 2.55 on only 1 to 3 years of history. Check inception dates and lookahead.
3. **Medium:** `load_prices_with_fallback` rewrites the shared `data/taa_prices.csv` in the middle of runs. Use a temp file plus an atomic rename under a lock.
4. **Low:** a formatting-only `ruff format` commit for the two touched files.

## 3. Where everything else lives

- **Paper-vs-code review** (all 517 strategies): `docs/PAPER_CODE_REVIEW.md`, `docs/paper_code_review_inventory.csv`, and 35 proposed tickets with suggested fixes in `docs/paper_code_review_tickets.csv`. All are on branch `paper-code-review`.
- **The 44-item blind review checklist:** `docs/BLIND_REVIEW.md` on branch `blind-review`. It includes the check of validation numbers in docstrings against the paper's claims.
- **Onboarding issues table:** `docs/NEW_TEAM_ONBOARDING.md` on `docs-new-team-onboarding`.
- **Map consistency:** `data/paper_algorithm_map.csv` on main has 1019 data rows. Check that `docs/PAPER_ALGORITHM_MAP.md` lists the same set, since a raw count of its table lines gives 1023 including headers and separators. The two must agree.

## How to review

```bash
git fetch origin fix-duplicate-columns paper-code-review blind-review
git checkout fix-duplicate-columns
git diff origin/main...fix-duplicate-columns -- data_loader.py run_all_strategies.py
column -s, -t < docs/DUPCOL_PROPOSED_TICKETS.csv | less -S
git show origin/paper-code-review:docs/paper_code_review_tickets.csv
```

## Verify before merging

- [ ] `ruff check data_loader.py run_all_strategies.py` passes using main's ruff.toml.
- [ ] With a working (not rate-limited) download, run `SKIP_PLOTS=1 python run_all_strategies.py --strategy strategy_caa`. It must exit 0, and the SPY benchmark must be 10.82%.
- [ ] Repeat for the other 9 strategies. No variant should SKIP with duplicate-label errors.
- [ ] CAA's n8 variants are unchanged: 7.12%/0.78 and 5.57%/1.04.
- [ ] `prices.columns.is_unique` is True after the on-demand download loop.
- [ ] No other caller relies on `load_prices_with_fallback` returning the whole cache. The standalone `__main__` blocks don't.
- [ ] Maulin approves the merge.
