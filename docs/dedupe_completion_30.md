# Dedupe completion record — issue #30 (2026-11-14)

Stage-1 + RF0–RF4 landed Oct 15–16, 2026 (taa_common/ with loaders, metrics,
ohlc, signals; 87 strategy files import it). This record closes #30: the
remaining byte-identical helpers were found by an AST scan, extracted, and
verified behavior-preserving. What is left is documented below with reasons.

## Method

AST scan of all 548 root `strategy_*.py` files (2026-11-14): 1,572
module-level functions, grouped by normalized AST (body + args,
name-insensitive). 46 byte-identical groups (≥2 files) found. A group was
extracted only if the function is self-contained: its only free names are
imports (`np`/`pd`/`yf`/stdlib) or callees already in `taa_common`, or
fixed-literal cache paths. Anything closing over per-file module state
stayed put.

## Extracted (19 groups, 43 files)

| Shared function | `taa_common` home | Source files |
|---|---|---|
| `_fmt` | metrics | eomspread, eomtreas, preelection, preholcomm, prerefund |
| `stats_daily_252` (as `_stats`) | metrics | eomspread, eomtreas, preelection, preholcomm, prerefund |
| `stats_monthly_excess` (as `_stats`) | metrics | prometheustrend, robustmarkowitz |
| `stats_monthly_dd` (as `_stats`) | metrics | stackedtrend, trinitypub |
| `build_equity_and_returns` | metrics | eaa, vmm |
| `load_broad_prices` | loaders | sector_bcm, sector_dns, sector_finimize, sector_rbi |
| `load_stock_panel` | loaders | divstreak, goldencross, qvm |
| `_load_holidays` | loaders | jetsholiday, preholiday |
| `load_ohlcv` | loaders | oshaughnessy_mlv, weinstein |
| `load_prices_with_fallback` | loaders | dmdualroc, freefincal_dmma |
| `load_kmeans_inputs` (as `_load_inputs`) | loaders | kmeansregime, macroregime_taa |
| `_composite_momentum` | signals | gtaa_agg3, gtaa_agg6 |
| `_last_tradable_day_index` | signals | huatai_sync, nrtz |
| `_month_end` | signals | adaptive_canary, sentinel |
| `month_ends_from_index` (as `_month_ends`) | signals | hestonsadka, sbg, trendfactor |
| `month_ends_from_panel` (as `_month_ends`) | signals | madistance, msci_condrebal |
| `_num` | signals | piotroski, stockpick |
| `_pit_members` | signals | alphaengineer, grjmom |
| `_min_variance_weights` | optimize (new module) | aaacashfilter, adaptiveaa |

Three `_stats` variants and two `_month_ends` variants have different bodies,
so they got distinct descriptive names and are imported under the original
name (`as _stats` / `as _month_ends`) — call sites are untouched.
`load_prices_with_fallback` here is the strategy-local Yahoo-fallback variant,
distinct from `data_loader.load_prices_with_fallback` (different signature).

## Adaptations (intentional, behavior-preserving — not verbatim moves)

- `loaders.load_prices_with_fallback` carries `import yfinance as yf`
  inside the body. Both source files relied on a module-level yfinance
  import; the shared copy must be self-contained. Everything else in the
  body is byte-identical (verified by `equiv_check30.py`, which allowlists
  exactly this one line).
- `taa_common/loaders.py` gained `from data.ensure_cache import ensure_cache`
  (the form 6 of the 7 loader-source files use) so `load_stock_panel`,
  `_load_holidays`, and `load_ohlcv` resolve it.
- `taa_common/signals.py` gained `import numpy as np` (for
  `_composite_momentum`'s `np.nan`) and
  `from trading_calendar import last_trading_days, month_end_by_period`
  (for `_month_end` / `month_ends_from_index` / `month_ends_from_panel`).
- New module `taa_common/optimize.py` holds `_min_variance_weights`
  (imports `numpy`, `pandas`, `scipy.optimize.minimize` itself).

## Apply-script defect found and fixed during this work

The one-off apply script emitted two edits on the same import line whenever
a removed name lived on a `taa_common.*` line that it also extended: a
delete plus an extend on the identical span. The second edit then landed
on the FOLLOWING line. It ate `from trading_calendar import month_end` in
`strategy_qvm.py` (caught by `ruff check` F821 — `month_end` is used at
line 248) and one blank line each in `strategy_divstreak.py` /
`strategy_goldencross.py`. All three were repaired by hand, and the full
diff was audited line-by-line afterward: every removed line is a helper-def
body, a listed import removal, or a blank line; every added line is a
`taa_common` import (plus the restored `month_end` imports).

## Remaining duplicated groups (27) — why not extracted

**Close over per-file module-level mutable caches or path constants**
(shared state would change caching identity; the per-file dicts are the file's
own memo). `_load_ohlc` ×3 (`_cache`, `_ohlc_cache`), `_load_rf` ×2
(`_cache`, `CASH_ANN`), `_load_prices` (`CASH_ANN`, `_px_cache`), `_load_cash`
(`CASH`, `CASH_FALLBACK`, `_px_cache`), `load_fund_panel` ×2 (`FUND_CACHE`),
`load_sector_panel` ×3 (`PANEL_11`, `SECTOR_ETFS_11`), `load_broad_prices`
(sector_compass/varadi, `_BROAD_CACHE`), `load_divyield` (`DIVY_CACHE`),
`load_prices` (`PRICES_CSV`), `load_ff5` (`FF5_PATH`), `_load_rf` /
`load_ff_rf` (`FF5_PATH`), `load_french48_vw` / `load_industry_vw`
(`PANEL_PATH`), `_load_spy_ohlc` (`DATA`), `_load_cash_rate` (`DATA`),
`build_cape_series` (`FULL_CAPE`), `_with_sector_panel` (`SECTOR_ETFS_11`).

**Close over module constants whose values may differ per file:**
`_vix_pctl` (`VIX_PCTL_WIN`, `w`) — bodies identical, constants unverified.

**Call a sibling module-level function that differs per file
(near-duplicate, not byte-identical):** `_load_curve`
(`load_fred_with_fallback`), `build_daily_prices` (`load_factor_panel`).
Unifying these needs a judgment call on the difference, not a move.

**Would resolve to the wrong path:** `_repo_data_path` uses `__file__`,
which would point at `taa_common/` after a move.

**Depend on test-only modules:** `_fred_series` (`pdr`, `taa_testdata`).

## Out of scope (not byte-identical, deliberately not touched)

- Method groups (`run_daily_direct` ×11, etc.) — need a base-class refactor,
  per the Oct 16 triage.
- Near-duplicates: 65 hand-written stats variants (`docs/STATS_VARIANTS.md`).
  Unifying them changes numbers; that is issue #34, not this one. The three
  `_stats` variants extracted here were moved verbatim, not unified.
- `strategy_minervini.py` / `strategy_tutor_student_keller.py` — not
  reproducible run-to-run; left out of RF2/RF3 for the same reason.

## Contract note (`taa_common/loaders.py`)

The FX-RF2 docstring said strategy files keep their own `ensure_cache(...)`
calls so the data contract stays visible. Exception, recorded here:
`load_stock_panel`, `_load_holidays`, `load_ohlcv`, `load_kmeans_inputs`
take fixed literal cache paths identical in every caller, so no per-strategy
data choice is hidden by sharing them. Per-strategy paths still stay in the
strategy files.

## Verification (2026-11-14)

- Equivalence vs `git show HEAD` originals (`equiv_check30.py`): 48/48
  source functions AST-identical (args + body + decorators; the one
  allowlisted deviation is the lazy yfinance import in
  `load_prices_with_fallback`, see Adaptations). Behavioural spot-checks on
  synthetic inputs passed for all 8 pure-function groups
  (`stats_daily_252`+`_fmt`, `stats_monthly_excess`, `stats_monthly_dd`,
  `build_equity_and_returns`, `_num`+`_pit_members`, `_composite_momentum`,
  the `month_end` family, `_min_variance_weights`). Loaders are AST-checked
  only; the runner trial below is their behavioural check.
- `python3 -m ruff check` + `ruff format --check` on all 48 touched files:
  pass (0 errors). `py_compile` on all 48: pass. All 43 strategy modules
  import cleanly.
- Runner trial, `FILE_FILTER` over all 43 touched files, before and after
  the move. Before: 41-file trial (97 planned modes, 0 omitted, 105 CSV
  rows) + 2-file trial for kmeansregime/macroregime_taa (4 planned modes,
  0 omitted, 12 CSV rows), both Nov 14, data as-of 2026-11-13. After:
  43-file trial (101 planned modes, 0 omitted, 109 CSV rows). Comparison
  (`compare_trials.py`): 109/109 rows present, no missing/extra rows.
  92 of 109 rows are bit-identical (max abs diff 0). 17 modes in 10 files
  moved — see the live-data note below; the dedupe itself is exonerated.

## Live-data drift during the after-trial (not a dedupe regression)

The 17 moved modes are exactly the strategies whose runner-path data comes
from LIVE Yahoo downloads/top-ups (`yf.download` or
`load_prices_with_fallback`'s Yahoo fallback): aaacashfilter (2 modes),
adaptiveaa, adaptive_canary, dmdualroc, eaa, freefincal_dmma, gtaa_agg3,
gtaa_agg6, huatai_sync (2 modes), nrtz (4 modes). All 33 files reading only
frozen local caches are bit-identical. The signature is Yahoo's overnight
revision of adjusted closes: CAGR nearly identical, Vol/Sharpe shifted
(~0.002–0.13), and aaacashfilter's Start moved 2007-12-03 → 2007-11-30
(a data-window change, impossible from an AST-identical extraction).
Proof by control experiment (same day, same machine): re-running gtaa_agg3
+ aaacashfilter with the DEDUPED code reproduces the AFTER values exactly,
  and re-running them with the ORIGINAL code (via `git stash`) on current
  data ALSO reproduces the AFTER values exactly — including the Start shift.
  Original code + old data = baseline; either code + new data = after.
  The baseline was Nov 14 22:54 UTC, the after-trial Nov 15 00:30 UTC;
  Yahoo revised adjusted closes in between. Evidence CSVs:
  `~/workspace/prop3032-evidence/` (`baseline_41file_`, `baseline_2file_`,
  `after_43file_`, `retest_2file_`, `control_2file_2026-11-14.csv`).
  Consequence: the library has no frozen data snapshot (known §5.5
  blocker) — any trial spanning a Yahoo revision will show this. The
  dedupe is behavior-preserving; the 17 moves are data, not code.
