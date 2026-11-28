# Implementation Spec — Valuation-Boundary Time-Series Momentum (Suominen & Hjalmarsson 2026)

**File:** `strategy_tsmboundaries.py` (class `TSMBoundaries`)
**Source:** Matti Suominen & Erik Hjalmarsson, "Boundaries of Time
Series Momentum", SSRN 6867878, posted June 2026 (49 pp). Read via the
Quantpedia article "Boundaries of Time Series Momentum" (28 Aug 2026)
and the SSRN abstract page — the SSRN full-text PDF is download-gated,
so the exact "Boundaries" variable construction was NOT independently
verified from the paper text.
**Replication status:** LABELED RECONSTRUCTION. Paper finding: equity
TSM performs well in mid-valuation regimes but breaks down near
historical valuation extremes; controlling for 12-month equity return
reversals when valuation measures are near 10-/20-year extremes raises
the R² of a predictive regression of TSM returns by ~550%. Valuation
anchors: Shiller's CAPE, aggregate dividend yield, government bond
yield-curve slope (term spread), each vs 10-/20-year extremes.
**Spec scope:** the `TSMBoundaries` class and its 4 registry modes
(`tsm_base`, `boundaries_cash`, `boundaries_reversal`,
`boundaries2_cash`).

## 1. Modes

| Mode | Base | Boundary overlay |
|---|---|---|
| `tsm_base` | 12m TSM on SPY (long if 12m return > 0, else BIL) | None |
| `boundaries_cash` | Same TSM | Boundary HIGH → exit to BIL |
| `boundaries_reversal` | Same TSM | Boundary HIGH → flip the TSM position (contrarian) |
| `boundaries2_cash` | Same TSM | Boundary HIGH on CAPE\|spread only (drops the dividend-yield anchor, so the test starts ~2008 and covers the GFC) → exit to BIL |
| `boundaries_cash_ext` | Same TSM | Boundary HIGH → exit to TBILL (DTB3-accrued) |
| `boundaries_reversal_ext` | Same TSM | Boundary HIGH → flip the TSM position (contrarian); cash leg TBILL (DTB3-accrued) |

Boundary HIGH = any anchor in the top/bottom decile of its trailing
window (see §4). The flip in `boundaries_reversal` implements the
paper's documented "12-month equity return reversals in extreme
valuation regimes".

## 2. Universe (exact tickers and roles)

- **Equity:** `SPY` (role `"equity"`).
- **Cash:** `BIL` (role `"cash"`).
- **Valuation anchors (local CSVs, NOT FRED-live):**
  `data/cape_monthly.csv` (`CAPE` column), `data/carry_divyields.csv`
  (`SPY` column = SPY TTM dividend yield), `data/yieldcurve_spread.csv`
  (`spread_10y2y` column). `DATA_SOURCES` also lists `taa_prices.csv`
  (price fallback) and the validation CSV.
- `investable` = [SPY, BIL]. Every mode is binary-ish: the equity
  weight is 0 or 1 (see the reversal truth table in §4).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (`run(S)` passes S
  straight to `run_daily_direct`; `main()` calls `run(None)` which
  falls back to `_load_prices()` reading `data/taa_prices.csv` with
  `on_bad_lines="skip"`, a corrupt-row coercion/drop, date dedupe,
  and `.dropna()` on [SPY, BIL]).
- **Signal calendar:** last trading day of each calendar month
  (`px[px.notna().any(axis=1)].groupby(...).tail(1)`), with the
  **trailing incomplete month dropped**: if the last month-end label
  is not a business-month-end (`last != last + BMonthEnd(0)`), the
  final row is removed (no partial-month signal).
- **Anchors:** monthly series, each with a **1-month publication lag**
  (`.shift(1)`) applied in `_load_anchors`. The term spread enters as a
  **12-month moving average** (`SPREAD_MA = 12`) of the 10y–2y spread
  (the paper uses moving averages of the term spread), then lagged.
- All percentile ranks are trailing (causal) — see §4.

## 4. Signal computation (per month-end T)

**Step 1 — base 12m TSM:**

`tsm_ret(T) = P_SPY(T)/P_SPY(T−12m) − 1` (`pct_change(12)` on monthly
closes — the 12-month return **including** the most recent month, no
skip). `tsm_long(T) = tsm_ret(T) > 0` (strict).

**Step 2 — trailing percentile ranks:**

For each anchor, the causal trailing percentile rank of the value at
T within its window, inclusive of T:

- CAPE: 240-month (20y) window → `r_cape`
- SPY TTM dividend yield: 120-month (10y) window → `r_dy`
- 12m-MA of the 10y–2y spread: 240-month (20y) window → `r_spr`

`rank(pct=True)` of the last element within the rolling window,
mapped to [0,1]; requires a full window (`min_periods=window`).

**Step 3 — extreme flag:**

`extreme(r) = (r ≥ 0.90) | (r ≤ 0.10)` — top/bottom decile, **both
tails** (extremes on either side kill momentum per the paper).
`b3(T) = extreme(r_cape) | extreme(r_dy) | extreme(r_spr)`;
`b2(T) = extreme(r_cape) | extreme(r_spr)`. Reindexed onto the price
month-ends; NaN (pre-window) → False.

**Step 4 — equity weight by mode** (NaN TSM → no weight that month):

| Mode | `w_SPY(T)` |
|---|---|
| `tsm_base` | 1 if `tsm_long`, else 0 |
| `boundaries_cash` | 1 if `tsm_long AND NOT b3`, else 0 |
| `boundaries_reversal` | 1 if `tsm_long XOR b3`, else 0 |
| `boundaries2_cash` | 1 if `tsm_long AND NOT b2`, else 0 |

`w_BIL(T) = 1 − w_SPY(T)`. Reversal truth table: (long, HIGH) → 0;
(short, HIGH) → **1** — i.e. when the boundary flag is HIGH and base
TSM would be in cash, the reversal mode goes LONG equities
(contrarian). When the flag is HIGH and base TSM is long, the reversal
mode goes to cash.

**Step 5 — warmup trim:** `B` is trimmed to start at the first month
with a valid (non-NaN) equity weight; every kept row sums to exactly
1.0 (checked to 1e-10; violation raises `RuntimeError`). If no valid
month exists, returns an empty frame and `run_daily_direct` raises
`RuntimeError`.

## 5. Portfolio construction (per month-end T)

Binary: `w_SPY ∈ {0, 1}`, `w_BIL = 1 − w_SPY`. No partial positions.
The boundary overlay either zeroes the equity weight (cash modes) or
flips it (reversal mode) — it never scales it.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| TSM signal | Strict `tsm_ret > 0`; exactly 0.0 → cash |
| Extreme flag | Inclusive: `r ≥ 0.90` or `r ≤ 0.10` (boundary values count as extreme) |
| Pre-window anchors | Rank NaN → flag False (no boundary) |
| Reversal XOR | Boolean XOR on (`tsm_long`, flag) — see truth table in §4 |
| Trailing partial month | Dropped entirely (no signal emitted) |

## 7. Boundary overlay mechanics

The flag is sparse, not surgical: active 31.6% of months since 2007,
firing only 5 months in the 2007–2009 GFC window (May/Jul/Aug 2007
pre-crash; Nov–Dec 2009 after) and flickering through 2020. All four
modes share the same trough date, 2020-03-23. Net effect
(2007-06-01 → 2026-10-12): the overlays pay a steady cost — sitting in
cash (or contrarian) through bull months when the flag fires early,
late, or on a non-crisis extreme — while catching only part of real
crashes. The flag was active Dec 2019–Jan 2020 (term-spread extreme),
so the cash/reversal overlays entered the COVID crash flat and
re-entered late — a partial dodge, not an escape.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12m TSM + up to 240m anchor windows + 1m publication lag.
  The dividend-yield anchor (2000+ history, 10y window) gates
  `boundaries_cash`/`boundaries_reversal`; `boundaries2_cash` drops it
  so the test starts ~2008 and covers the GFC. Validation start:
  2007-06-01.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)` hands S directly to `run_daily_direct` (no strip call —
  `_load_prices` path does `.dropna()` on [SPY, BIL]). The daily track
  record starts at the first monthly signal (`B_d.loc[B_m.index[0]:]`,
  NaN-filled with 0.0).
- **Execution-timing convention:** the file documents Convention A
  explicitly (2026-10-15 #138 fix): `B[t]` = weights DECIDED at close
  t; the runner's `B.shift(1)` applies the one-trading-day execution
  lag. The code does NOT pre-shift (an inner `.shift(1)` that used to
  bake the lag in was removed because the runner double-lagged by two
  days).
- `min_history_months = 15` (base-class attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly. The binary position is re-evaluated every
  month-end from that month-end's TSM signal and boundary flags.
- **Signal → execution:** signal at month-end T's close is
  decision-recorded at T; effective the next trading day via the
  runner's shift (Convention A). Between signals the position is held
  constant (forward-filled daily).
- **Daily returns accounting:** `X_d =
  px.pct_change().add(1).fillna(1)`; `B_d` ffilled from monthly rows.

## 10. Worked example

At month-end T: SPY's 12m return is +14% → `tsm_long = True`. CAPE's
trailing-20y percentile rank is 0.93 (top decile) → `b3 = True`
(also suppose dividend yield and spread are mid-range). Then:
`tsm_base` → 100% SPY; `boundaries_cash` → 100% BIL (`tsm_long AND NOT
b3` = False); `boundaries_reversal` → 100% BIL (`True XOR True` =
False); `boundaries2_cash` → 100% BIL (CAPE alone sets `b2`). Next
month the flags and TSM are recomputed from scratch. If instead the
12m return were −5% (`tsm_long = False`) with the same CAPE extreme:
`tsm_base` → BIL; `boundaries_reversal` → 100% SPY (`False XOR True`
= True — contrarian long into the extreme).

## 11. Reference results (for validation, not for fitting)

From the docstring (observed, 2007-06-01 → 2026-10-12; per-mode CSV at
`data/tsmboundaries_validation_20261012.csv`, gitignored,
regenerable via `python3 strategy_tsmboundaries.py`):

- `tsm_base`: **10.60% CAGR / 0.72 Sharpe / −33.72% MaxDD**
- `boundaries_cash`: **6.86% / 0.60 / −28.32%**
- `boundaries_reversal`: MaxDD **−28.32%** (same trough 2020-03-23)
- `boundaries2_cash`: MaxDD **−33.72%**

Net: the boundary overlay cuts MaxDD by ~5pp (cash/reversal) at a cost
of ~3.7pp CAGR vs base. The paper's headline (R² +~550% in the
predictive regression) is a statistical claim, not a portfolio
backtest — no paper portfolio figures exist for comparison.

## 12. Known deviations from the paper / write-up

1. **Decile tails, window lengths (20y/10y/20y), the 1-month
   publication lag, the 12m MA smoothing of the term spread, and the
   exact overlay actions (exit vs flip) are OUR SPEC** — the paper's
   "Boundaries" parametrization could not be read from the open
   summary (full-text PDF download-gated).
2. **Universe:** SPY-only from real tickers; the paper backtests to
   ~1927 on index data and 20 international markets.
3. **TSM definition:** SPY raw 12m return (no skip month); the paper's
   TSM is on the equity market generally.
4. **The reversal mode is more aggressive than the paper implies:**
   the paper documents return reversals via R² regressions; we
   implement it as a literal position flip.

## 13. Pseudocode

```
INPUT: daily closes P[SPY], P[BIL]; monthly CAPE, SPY div yield, 10y-2y spread (CSVs)
M = last trading day of each calendar month in P; drop trailing partial month
tsm_ret = M[SPY].pct_change(12);  tsm_long = tsm_ret > 0
cape1 = CAPE.shift(1); dy1 = DIVYIELD.shift(1); spr1 = spread.rolling(12).mean().shift(1)
r_cape = trailing-240m pct-rank(cape1); r_dy = trailing-120m pct-rank(dy1)
r_spr = trailing-240m pct-rank(spr1)
extreme(r) = (r ≥ .90) | (r ≤ .10)
b3 = extreme(r_cape)|extreme(r_dy)|extreme(r_spr);  b2 = extreme(r_cape)|extreme(r_spr)
reindex (b3, b2) onto M; NaN → False
for each month-end T with tsm_long valid:
    tsm_base:           w_SPY = tsm_long
    boundaries_cash:    w_SPY = tsm_long & ~b3
    boundaries_reversal:w_SPY = tsm_long ^ b3
    boundaries2_cash:   w_SPY = tsm_long & ~b2
    w_BIL = 1 − w_SPY
trim B to first valid month; assert rows sum to 1.0 (tol 1e-10)
ffill monthly rows onto daily index from first signal month   # Convention A: no pre-shift
returns: r(d) = w_SPY(d-1)×(P_SPY(d)/P_SPY(d-1) − 1) + w_BIL(d-1)×(P_BIL(d)/P_BIL(d-1) − 1)
```

## 14. Known code quirks / bugs (as-is behavior)

1. **`X_d` may carry the full input panel's columns while `B_d`
   carries only [SPY, BIL]:** `run_daily_direct` computes `X_d =
   px.pct_change()...` on the whole passed panel and only restricts
   `B_d` to `self.investable`; `AlgoResult(X_d,
   B_d[self.investable])` relies on AlgoResult to align columns. A
   builder must not assume X and B have identical columns on entry.
2. **`main()` does NOT shift B** (`(res.B * (res.X - 1))`) while the
   sibling strategies' smoke tests use `B.shift(1)` — this file's
   convention matches the runner's Convention-A shift; the siblings'
   mains double-shift in their printed output. Inconsistent
   smoke-test conventions across the library (see also
   strategy_trendfactor.md §14).
3. **`_load_anchors` reads the three CSVs from disk on every
   `_boundaries_flag` call** (no caching) — slow but PIT-correct.
4. **The corrupt-row handling in `_load_prices`** (`on_bad_lines=
   "skip"`, the "7676" date row, date dedupe) documents a dirty
   `taa_prices.csv`; the fallback path is only used by `main()`.

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `boundaries_cash_ext` | 1993-01-29->2026-11-23 | 8.56% / 0.7117 / -28.32% | -0.76pp (+0.06pp post-warmup) | KNOWN DISCREPANCY: original warmup is 100% cash by construction (NaN>0 is False); _ext is the honest series. |
| `boundaries_reversal_ext` | 1993-01-29->2026-11-23 | 8.59% / 0.6695 / -28.32% | -0.90pp (+0.06pp post-warmup) | KNOWN DISCREPANCY: same warmup-cash artifact as boundaries_cash_ext. |
