# Implementation Spec — Adaptive Condition-Response Algorithms

**File:** `strategy_adaptive.py` (class `AdaptiveAlgo`)
**Source:** Original research — vol-adaptive momentum window idea (Oct 2026).
No verifiable published source (status corrected 2026-10-12 per the
published-plus-verifiable policy).
**Replication status:** original research.
**Spec scope:** all 4 registry modes.

## 1. Modes

| Mode | Universe | Rule |
|---|---|---|
| `adapt_lookback` | SPY, BIL | Vol-adaptive momentum window: 63d vol > 75th percentile (of trailing 252d) → 3m window, else 12m window; momentum > 0 → SPY else BIL |
| `adapt_hothand` | SPY, TLT, GLD, BIL | Performance hot-hand: allocate by trailing 6m Sharpe rank, exponential rank weights, monthly |
| `adapt_ddlev` | SPY, BIL | Drawdown-adaptive leverage: exposure = max(0.25, min(1.0, 1 + DD×2.5)) on SPY, rest BIL; daily |
| `adapt_volregime` | SPY, TLT, BIL | Vol-regime switch: 20d vol > 60d vol → defensive (TLT if 12m momentum > 0 else BIL); else SPY if 12m momentum > 0 else BIL; monthly |
| `adapt_lookback_ext` | SPY, TBILL | Same rule as `adapt_lookback`; cash leg is the DTB3-accrued TBILL series (§12) |
| `adapt_volregime_ext` | SPY, TLT, TBILL | Same rule as `adapt_volregime`; cash leg is the DTB3-accrued TBILL series (§12) |

Per-mode ticker roles live in each `MODE_PARAMS[mode]["tickers"]`
(equity/cash/bond/gold as applicable); `universe` lists the tradable set.
Assumptions A1–A4 from the file docstring are encoded in the table above.

## 2. Universe (exact tickers and roles)

| Mode | equity | cash | bond | gold |
|---|---|---|---|---|
| `adapt_lookback` | SPY | BIL | — | — |
| `adapt_hothand` | SPY | BIL | TLT | GLD |
| `adapt_ddlev` | SPY | BIL | — | — |
| `adapt_volregime` | SPY | BIL | TLT | — |

`run_daily_direct` selects `prices_daily[self.tickers]` (the mode's
universe) and drops all-NaN rows (`dropna(how="all")`) — it does NOT strip
to all-valid. If a required ticker column is absent, pandas raises
`KeyError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the mode's universe (from the
  runner panel).
- **Signal calendar:**
  - `adapt_lookback`, `adapt_hothand`, `adapt_volregime`: monthly —
    signals at actual last trading days
    (`groupby(index.to_period("M")).tail(1)`; `adapt_hothand` uses
    `trading_calendar.month_end(px, "last")`, same dates).
  - `adapt_ddlev`: daily.
- **All indicators strictly trailing:** 63d/252d/20d/60d rolling windows
  on daily returns; 3m/12m momentum as `spy/spy.shift(63 or 252) − 1`
  (trading-day shifts, no month skip). No lookahead.
- **Warmup behavior is cash-through, not zero-gated:** before indicator
  history exists the modes hold **BIL** (a real cash position), not zero
  weights — see §8.

## 4. Signal computation

**`adapt_lookback` (per month-end me):**
- `vol63` = std of daily SPY returns, trailing 63d, × √252.
- `vol_pctile` = `vol63.rolling(252).rank(pct=True)` (NaN until 252 valid
  vol63 observations; NaN → not fast).
- `mom3 = spy/spy.shift(63) − 1`; `mom12 = spy/spy.shift(252) − 1`.
- `use_fast = vol_pctile > 0.75` (strict); `mom = mom3 where use_fast else
  mom12`.
- If `me` in `mom.index` and `mom.loc[me] > 0` → 100% SPY, else 100% BIL.
  (NaN momentum → comparison False → BIL.)

**`adapt_hothand` (per month-end me, i = 0-based month index):**
- If `i < 7` (fewer than 6 full months of monthly returns) → 100% BIL.
- Else: 6m Sharpe per ticker = `mean/std × √12` of the 6 monthly returns
  `rets_m.iloc[i−6:i]`; tickers with < 3 observations or zero std get
  Sharpe = −1e9.
- Rank descending by Sharpe; weights `w_rank = exp(−rank × 0.8)`,
  normalized to sum 1.0. Rank 0 (best): 1.0; rank 1: 0.4493; rank 2:
  0.2019; rank 3: 0.0907 → normalized ≈ **57.4% / 25.8% / 11.6% / 5.2%**.

**`adapt_ddlev` (per trading day t):**
- `dd(t)` = `spy(t)/cummax(spy)(t) − 1` — SPY price drawdown (documented
  simplification: SPY DD proxies portfolio DD).
- `exposure(t)` = `max(0.25, min(1.0, 1 + dd(t)×2.5))`, NaN → 1.0.
  Checkpoints: DD = 0% → 1.00; −10% → 0.75; −20% → 0.50; −30% → 0.25
  (floor); deeper → 0.25.
- `w_SPY(t) = exposure(t)`; `w_BIL(t) = 1 − exposure(t)`.
  (Convention A since 2026-10-12: unshifted; the old in-code `.shift(1)`
  double-shift was removed.)

**`adapt_volregime` (per month-end me):**
- `vol20`/`vol60` = std of daily SPY returns, trailing 20d/60d.
  `high_vol = vol20 > vol60` (NaN → False).
- `mom12 = spy/spy.shift(252) − 1`; `is_mom_pos = mom12.loc[me] > 0`
  (False if missing).
- If `me` not in `high_vol.index` → 100% BIL.
- If high-vol: TLT if `is_mom_pos` else BIL.
- If not high-vol: SPY if `is_mom_pos` else BIL.

## 5. Portfolio construction

- `adapt_lookback` / `adapt_volregime`: binary 100% single-ticker rows
  (SPY / TLT / BIL) per month-end.
- `adapt_hothand`: 4-ticker rank-weighted rows per month-end (sums to 1.0
  by construction).
- `adapt_ddlev`: daily two-ticker rows (SPY exposure + BIL remainder).
- Monthly modes are converted to daily via `_monthly_to_daily`: monthly
  weights reindexed onto the union of monthly + daily dates, ffill'd, then
  reindexed to the daily index (Convention A — decided-at-close t,
  unshifted).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| `mom == 0` | Strict `> 0` — exactly 0.0 → BIL (or the defensive branch) |
| `vol_pctile == 0.75` | Strict `>` — exactly 0.75 → slow (12m) window |
| `vol20 == vol60` | Strict `>` — equality → not high-vol |
| NaN momentum/vol | Falls to the BIL/defensive branch (comparisons are False on NaN) |
| `adapt_ddlev` NaN exposure | `fillna(1.0)` — full SPY exposure |
| Sharpe ties | `sorted()` is stable — ties keep ticker-list order; weights by rank position regardless |
| Zero-std ticker | Sharpe = −1e9 (ranks last) |

## 7. Gates/filters

- `adapt_ddlev`: the drawdown scaler itself is the gate (25% minimum
  exposure floor — the strategy never goes fully to cash).
- `adapt_volregime`: the vol-regime switch is the gate (defensive leg in
  high-vol).
- No separate absolute-momentum, VIX, or crisis filter in any mode.

## 8. Warmup, validity, and start of track record

- **No zero-gating:** unlike the PAA-style strategies, these modes emit
  **BIL (cash) holdings — real positions — during indicator warmup**, not
  zeros. `run_daily_direct` does not strip to all-valid and does not trim
  leading rows; the track record starts at the first panel date.
- Reference track records start at the runner-trimmed panel start:
  **2007-05-30** (`adapt_ddlev`, daily) / **2007-05-31** (monthly modes).
- **Panel contract (Oct 18, 2026): DEFAULT — runner trims to the common
  valid period.** Reasoning: the code is panel-relative by design — it
  computes rolling indicators on the panel it is given and holds cash
  where they are undefined, so there is no self-trim to preserve and no
  warmup history whose destruction changes a defined "first signal"
  (the strategy has no zero-gated first signal). The published numbers
  are defined on the trimmed panel. A full-panel contract would move the
  track-record start back to 1993 in BIL and materially change results —
  that would be a result-changing decision for Maulin, not a bug fix.
  No code follow-up needed. Builders must reproduce the reference numbers
  from the trimmed panel (BIL binding, 2007-05-30).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly for `adapt_lookback`, `adapt_hothand`,
  `adapt_volregime` (signal month-ends, ffill'd daily); **daily** for
  `adapt_ddlev` (exposure recomputed every trading day).
- **Signal → execution (Convention A):** `B[t]` = weights DECIDED at close
  t, unshifted. The runner's `B.shift(1)` applies the one-trading-day
  execution lag. No lookahead. (2026-10-12 fixes: `adapt_ddlev`'s in-code
  pre-shift removed; `run()` now delegates to `run_daily_direct` — the
  class previously had no `run`, so all four modes failed in the runner.)
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)).

## 10. Worked example

`adapt_lookback`, month-end me = 2020-03-31. `vol63` elevated; its 252d
percentile = 0.97 > 0.75 → fast window. `mom3` = SPY(2020-03-31) /
SPY(63 trading days earlier) − 1 = −0.21 < 0 → 100% BIL for April 2020.

`adapt_ddlev`, t = 2020-03-23 (SPY −30.9% off its Feb peak):
exposure = max(0.25, 1 + (−0.309)×2.5) = max(0.25, 0.2275) = 0.25 →
25% SPY / 75% BIL.

`adapt_hothand`, month-end i = 24 (two years in): 6m Sharpes SPY 1.8, TLT
0.9, GLD 0.4, BIL 0.1 → weights ≈ 57.4% SPY / 25.8% TLT / 11.6% GLD /
5.2% BIL.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

| Mode | Start | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `adapt_lookback` | 2007-05-31 | 11.61% | 1.06 | −19.04% |
| `adapt_hothand` | 2007-05-31 | 5.02% | 0.66 | −13.30% |
| `adapt_ddlev` | 2007-05-30 | 7.82% | 0.63 | −30.36% |
| `adapt_volregime` | 2007-05-31 | 9.92% | 0.78 | −27.59% |

(all → 2026-10-16).

**History:** the file docstring quotes 10.74% / 0.92 / −17.31%
(2005–2026, `adapt_lookback`) from a yfinance-from-2005 validation, and
notes the figures pre-date the 2026-10-12 Convention A fix — "re-run
before quoting." The figures above supersede them. (The WHEN IT WORKS /
DRAWDOWN ANATOMY docstring sections still reference `adapmom_vol`
episodes from the sibling file — stale copy-paste, flagged in §12.)

## 12. Known deviations from the paper / write-up

Original research — no paper. Implementation notes:

1. **Docstring staleness (flagged):** the WHEN IT WORKS, WHEN IT DOESN'T,
   and DRAWDOWN ANATOMY sections describe `adapmom_vol` (2020/2022
   episodes from `strategy_adapmom.py`), not this file's four modes —
   copy-paste from the sibling file, not validated for these modes.
2. **`adapt_ddlev` simplification:** exposure is driven by SPY price
   drawdown, not the portfolio's own drawdown (documented in-code).
3. **No `run()` originally:** fixed 2026-10-12 by delegating to
   `run_daily_direct` (all four modes previously failed in the runner).
4. Execution timing standardized to Convention A 2026-10-12 (t+1).

## 13. Pseudocode

```
INPUT: daily panel P for the mode's universe   # runner-trimmed to common valid period (§8)
px = P[universe].dropna(how="all")             # NOT stripped to all-valid
if mode == adapt_lookback:
    vol63 = std(daily SPY rets, 63d) * sqrt(252)
    pctile = vol63.rolling(252).rank(pct=True)
    mom = mom3 if pctile > 0.75 else mom12     # momK = spy/spy.shift(K) - 1, K in trading days
    monthly: 100% SPY if mom(me) > 0 else 100% BIL
elif mode == adapt_hothand:
    monthly rets; i<7 -> 100% BIL
    else: 6m Sharpe per ticker (zero-std -> -1e9); w_rank = exp(-rank*0.8), normalized
elif mode == adapt_ddlev:
    daily: dd = spy/cummax(spy) - 1; exp = max(0.25, min(1.0, 1 + dd*2.5)); w_SPY = exp, w_BIL = 1-exp
elif mode == adapt_volregime:
    high_vol = (std20 > std60); mom12 = spy/spy.shift(252) - 1
    monthly: high_vol -> (TLT if mom12>0 else BIL); else -> (SPY if mom12>0 else BIL)
monthly modes: Bm -> daily via union-reindex + ffill (Convention A, unshifted)
each day's weights take effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```

## 12. Low-drawdown `_ext` modes (Nov 25, 2026, batch D1)

Same rules as the originals; only the cash leg changes from BIL to
TBILL, the synthetic DTB3-accrued T-bill series (FRED DTB3, monthly
rate accrued at the prior month-end rate, spread geometrically over
the month's trading days — the `strategy_ivy.py` pattern; DTB3 in
`data/fred_cache.csv` covers 1954-01-04→2026-11-06). TBILL earns
1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23 (gross). The
runner's panel never contains TBILL; `run_daily_direct` injects it
when `"TBILL" in self.tickers` and dispatches on the base mode name
(`self.mode.removesuffix("_ext")`).

| Mode | Cash | Full window (total-return leg) | Overlap window (original's window) |
|---|---|---|---|
| `adapt_lookback_ext` | TBILL | 10.48% / 0.89 / −19.03% / −16.90%, 1993-01-29→2026-11-23 | 10.69% / −19.00% / −14.39% vs original 11.23% / −19.04% / −14.44% |
| `adapt_volregime_ext` | TBILL (+ TLT defensive leg, unchanged) | 8.62% / 0.71 / −27.59% / −24.87%, 2002-07-31→2026-11-23 | 9.37% / −27.59% / −24.87% vs original 9.82% / −27.59% / −24.87% |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted).

**Honest starts (corrected from the build list):** the graded windows
start at the panel start, but the modes default to 100% cash until
their 252-day momentum warmup completes, so the first live signal is
~1994-01-31 (`adapt_lookback_ext`) and ~2003-07-31
(`adapt_volregime_ext` — TLT first valid 2002-07-30 + 252d warmup;
the build list's 1994-01-31 missed the held TLT leg). The graded
windows therefore include a cash-default lead-in of ~1 year at the
TBILL rate.

**Overlap gap, explained (warmup clock, not cash):** on the literal
overlap window the original is warmup-forced into cash for its first
~12 months (its panel starts 2007-05-30, so 252d of SPY history is
not available until ~2008-05) while the `_ext` trades its live signal
from day one — the two are not on the same signal clock. Measured on
the post-warmup window 2008-06-01→2026-11-23, both signals live, the
`_ext` reproduces the original to +0.04pp (`adapt_lookback_ext`:
11.72% vs 11.67%) and +0.03pp (`adapt_volregime_ext`: 10.21% vs
10.18%), MaxDDs matching to 0.04pp. The residual is rolling-252d
percentile history sensitivity at the margin (max |daily return
difference| 4.29e-03 on a single day).
