# Implementation Spec — Flexible Asset Allocation, BestFolio 7-ETF variant (FAA)

**File:** `strategy_faabestfolio.py` (class `FAABestFolio`)
**Source:** Wouter J. Keller & Hugo van Putten (2012), "Flexible Asset Allocation"
(SSRN, December 2012), via the BestFolio strategy card
(https://bestfolio.app/strategies/faa, verified Oct 8 2026; batch post
https://bestfolio.app/blog/five-new-strategies-october-2026). Local PDF:
`docs/literature/priority/bestfolio-faa.pdf`.
**Replication status:** verified replication.
**Spec scope:** the single-mode `FAABestFolio` implementation. (The repo also
contains `strategy_faa2.py` — a DIFFERENT FAA parameterization, top-4 by
12-month return/volatility — which is untouched by this file and out of scope.)

## 1. Modes

| Mode | Rule |
|---|---|
| `faa_bestfolio_top3` | L = rank(4m return) + 0.5·rank(4m vol) + 0.5·rank(4m corr); hold top 3; any pick with negative 4-month return → SHY |
| `faa_bestfolio_top3_ext` | Same rule; funds VEA→EFA, BND→AGG |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`faa_bestfolio_top3_ext` is the same rule with two fund swaps: VEA→EFA
(developed ex-US; EFA tracks MSCI EAFE vs VEA's FTSE Developed All Cap
ex US — a labeled PROXY) and BND→AGG (both Bloomberg US Aggregate — a
same-index splice). Seam: EFA first valid 2001-08-27, AGG 2003-09-29;
window starts 2006-11-30 (GSG 2006-07-21 + 4m window). Measured overlap
costs (total-return legs): EFA trails VEA by 0.45pp/yr CAGR
(2007-07-26→2026-11-23, monthly-return corr 0.996); AGG vs BND 0.00pp/yr
(2007-04-10→2026-11-23). Stress throttle 0.5 inherited from the
original (Oct-10 test IMPROVED; see `throttle_additions_E2.csv`).
Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79
runs, 0 omitted): 2006-11-30→2026-11-23, 6.34%/0.83/MaxDD-d −14.68%
(MaxDD-m −13.61%), monthly leg. Overlap vs `faa_bestfolio_top3`
(2007-11-30→2026-11-23) +0.06pp CAGR — PASS (bar 0.30pp). MaxDD caveat
(disclose per mode, T1 precedent): the `_ext` MaxDD is 1.22pp deeper
daily / 1.53pp deeper monthly — same 2015–16 episode, ext trough
2016-11-18 vs orig 2016-11-14 (EFA vs VEA in the developed selloff).

## 2. Universe (exact tickers and roles)

**Ranked funds (7):** `VTI, VEA, BND, GSG, VWO, VNQ, SHY`
(`investable = sorted(set(funds))`; sorted order used for column layout).

**Cash role:** `SHY` — `tickers: {"cash": "SHY"}`. SHY plays a double role: it is
both one of the 7 ranked funds (scored on R/V/C like the others) AND the
parking asset that receives the 1/3 slice of any pick with a negative 4-month
return. If SHY itself is picked with a negative R, its slice goes to SHY —
identical.

**Commodity proxy note:** the BestFolio card's stand-in list is "GSG: DBC before
Jul 21, 2006"; this implementation uses GSG as the paper's commodity fund.

Full traded universe = the 7 tickers above. If any of the 7 is missing from
the input price panel, the implementation raises `ValueError` (fail loudly —
never silently drops a ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted; e.g. Yahoo
  Finance `auto_adjust=True` closes). All signals and returns are computed from
  these adjusted closes.
- **Signal calendar:** month-end closes, taken as the last observed daily row
  within each calendar month (`groupby(index.to_period("M")).tail(1)`) — actual
  last trading day, NOT `resample("ME")`.
- **R (4-month total return):** `prices_m.pct_change(window_months)` with
  `window_months = 4` on the month-end panel — the return from month-end T−4 to
  month-end T.
- **V (volatility):** trailing 84 trading days of daily returns
  (`TRADING_DAYS_4M = 84` ≈ 4 months), `rolling(84).std() * sqrt(252)`,
  annualized; sampled at month-end (last available V value on or before the
  signal date).
- **C (average pairwise correlation):** trailing 84 trading days of daily
  returns; `corr = win.corr()`; per-asset average pairwise correlation =
  `(corr.sum(axis=1) − 1.0) / (n_funds − 1)` = mean correlation with the other
  6 funds. The window is `daily_ret.loc[:date].tail(84)` — backward-looking,
  no lookahead; a month needs ≥ 20 daily observations in the window
  (`len(win) < 20` → no signal).
- **Sampling assumption (documented in code):** V and C are computed on DAILY
  total returns over the trailing 84 trading days; R on month-end closes. The
  BestFolio card says "over a 4-month window" without specifying daily vs
  monthly sampling — the 84-day daily choice is the implementation's
  assumption.

## 4. Signal computation (per signal date T)

Let R_i(T), V_i(T), C_i(T) be the three measures for fund i at month-end T.

**Step 1 — ranks (pandas `rank`, default `method="average"`):**

- `rank_R` = rank of R descending (highest 4m return = 1)
- `rank_V` = rank of V ascending (lowest vol = 1)
- `rank_C` = rank of C ascending (lowest avg correlation = 1)

Any fund with a NaN in any of R/V/C at T is dropped from the frame that month
(`frame.dropna()`); a month with an empty frame emits 100% SHY (warmup rows —
discarded by the valid-start truncation, §8).

**Step 2 — composite score:**

L_i(T) = rank_R_i + 0.5 × rank_V_i + 0.5 × rank_C_i, lower is better.

**Step 3 — picks:** the 3 funds with the smallest L (`L.sort_values().index[:3]`).

**Step 4 — negative-return filter:** each pick receives a 1/3 slice. If the
pick's 4-month return R_i(T) < 0 (strict), its slice is reallocated to SHY
(`row[cash] += slice_w`); otherwise the pick is held.

**Step 5 — weight invariant:** monthly weights sum to exactly 1.0 (verified to
1e-10 on every month-end; violation is a hard `RuntimeError`, not a silent
renormalize).

## 5. Portfolio construction (per signal date T)

- **Risk sleeve:** the top-3 funds by L, each 1/3, subject to the negative-R
  filter.
- **Cash leg:** SHY receives the slices of any filtered-out picks (plus SHY's
  own slice if SHY is picked — identical).
- Weights across all 7 tickers sum to exactly 1.0 on every signal date.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Rank ties | pandas default `method="average"` (tied funds share the mean rank) |
| Composite-score ties | Not contractually specified — `L.sort_values()` order decides; exact float ties are improbable but the tie-break is implementation-defined [minor ambiguity, flagged for reviewer] |
| Negative-return filter | Strict `R < 0`; exactly 0.0 is held |
| Warmup/insufficient history | 100% SHY (rows discarded by valid-start truncation) |

## 7. Warmup, validity, and start of track record

- **Warmup is panel-relative:** `compute_valid_start_date` requires
  `window_months + 1 = 5` valid monthly observations per fund and returns the
  latest across funds of the 5th valid month-end — the first month-end T at
  which the 4-month return R is computable for every fund.
- Class-level `min_history_months = window_months + 2 = 6`.
- Daily execution (`run_daily_direct`) is computed on the panel, then the
  frame is sliced to `start_date:`; daily weights are the monthly weights
  forward-filled (Convention A: `B_d[t]` = weights decided at close t; the
  runner applies the one-day execution lag). The V/C 84-day windows are
  likewise panel-relative.
- **Panel contract:** DEFAULT — `Algo.prepare_panel` is NOT overridden; the
  runner hands this strategy the standard trimmed panel (common valid period
  across the 7 tickers). This is correct for FAA: every signal (4-month R,
  84-day V/C) is a trailing window defined relative to the panel it receives,
  and the strategy's own `run()` additionally calls
  `strip_until_all_tickers_valid` before computing. The runner must NOT pass a
  ragged panel with leading NaNs for some tickers — `compute_valid_start_date`
  raises on missing tickers, and `R.loc[date].dropna()` per month handles
  only incidental gaps, not structural ones.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The portfolio is fully rebalanced every
  month-end on the signal schedule, whether or not positions changed.
- **Signal → execution:** the signal computed from month-end T's close is
  decision-aligned (recorded at T) and becomes effective on the **next
  trading day** (T+1) via the runner's standard one-day lag (Convention A —
  no pre-shift inside this file). No lookahead.
- **Between signals:** target weights are held constant (forward-filled) on
  each daily trading day until the next signal date. No intra-month trading.
- **Costs:** none modeled (matches the source card's gross presentation;
  deviation from the library's 2bps convention is documented here, not in
  code).

## 9. Worked example

Suppose at month-end T the ranks are:

| Fund | rank_R | rank_V | rank_C | L = R + 0.5V + 0.5C |
|---|---|---|---|---|
| VTI | 2 | 3 | 4 | 2 + 1.5 + 2.0 = 5.5 |
| GSG | 1 | 6 | 2 | 1 + 3.0 + 1.0 = 5.0 |
| VNQ | 3 | 5 | 1 | 3 + 2.5 + 0.5 = 6.0 |
| VEA | 4 | 2 | 5 | 4 + 1.0 + 2.5 = 7.5 |
| VWO | 5 | 4 | 3 | 5 + 2.0 + 1.5 = 8.5 |
| BND | 6 | 1 | 6 | 6 + 0.5 + 3.0 = 9.5 |
| SHY | 7 | 7 | 7 | 7 + 3.5 + 3.5 = 14.0 |

Top-3 by L: GSG (5.0), VTI (5.5), VNQ (6.0). If VNQ's 4-month return is
negative, its 1/3 slice goes to SHY: weights = GSG 1/3, VTI 1/3, SHY 1/3.
Otherwise GSG/VTI/VNQ at 1/3 each.

## 10. Reference results (for validation, not for fitting)

- `faa_bestfolio_top3`: **8.00% CAGR / 0.8959 Sharpe / −18.09% MaxDD**
  (2000-01-03 → 2026-10-08, mutual-fund proxies pre-ETF-inception).
- Source (BestFolio card): 10.00% / 1.06 / −24.40% from 1985. The gap is
  window-driven: 2013–2026 was much weaker for cross-asset rotation than
  1998–2012. Direction and drawdown profile replicate; the card's level is
  not recoverable from the post-2000 window.

## 11. Known deviations from the source

1. **V and C sampling:** computed on trailing 84 daily trading days (assumed;
   the card says "4-month window" without specifying).
2. **Commodity proxy:** GSG (the paper's commodity fund); the card's stand-in
   list is "GSG: DBC before Jul 21, 2006".
3. **Execution timing:** the card's convention is unstated; this implementation
   applies the month-end signal from the next trading day (library-wide
   no-lookahead convention).
4. **Tie-breaking:** the card does not specify; pandas average-ranks are used.

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for the 7 funds, calendar trading days
M = actual last trading day of each calendar month in P
R = month-end closes pct_change(4)                       # 4-month total return
V = daily_ret.rolling(84).std()*sqrt(252), sampled at month-ends
for each signal date T in M (chronological):
    win = daily_ret.loc[:T].tail(84)                     # trailing 84 trading days
    if R row empty or len(win) < 20:  emit 100% SHY; continue   # warmup
    C[i] = mean pairwise correlation of fund i with the other 6 over win
    frame = {R, V, C} inner-joined (drop any fund with NaN)
    if frame empty:  emit 100% SHY; continue
    L = rank(R, desc) + 0.5*rank(V, asc) + 0.5*rank(C, asc)     # average-rank ties
    picks = 3 smallest L
    w = zeros(7)
    for p in picks:
        w[SHY if R[p] < 0 else p] += 1/3
    assert sum(w) == 1.0  (tolerance 1e-10)
    emit w for signal date T
# Truncate BEFORE track record (panel-relative warmup):
S = first month-end with >= 5 valid monthly observations on every fund
daily track record = dates >= S; monthly weights forward-filled (Convention A:
runner applies the one-day execution lag); held constant intra-month
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
