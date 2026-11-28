# Implementation Spec — TrendFolios (Lu, Rojas, Yeung & Convery 2025)

**File:** `strategy_trendfolios.py` (class `TrendFolios`)
**Source:** Lu, Rojas, Yeung & Convery (2025), "TrendFolios: A Portfolio
Construction Framework for Utilizing Momentum and Trend-Following in a
Multi-Asset Portfolio," arXiv:2506.09330
(https://arxiv.org/abs/2506.09330).
**Replication status:** labeled reconstruction (ETF implementation;
some parameters approximated).
**Spec scope:** the `TrendFolios` class and its single registry mode
`trendfolios_fusion`.

## 1. Modes

| Mode | Rule |
|---|---|
| `trendfolios_fusion` | Majority-vote fusion: include an asset only when BOTH 12-1 momentum AND price > 10-month SMA agree (bullish); included assets weighted by inverse 36-month tracking error to the 60/40 benchmark; excluded sleeves go to BIL |

## 2. Universe (exact tickers and roles)

- **Risk universe (6 funds):** `SPY, EFA, TLT, IEF, GLD, DBC` (in this
  fixed order).
- **Cash:** `BIL` (role `"cash"` in the registry tickers).
- **Benchmark:** 60% `SPY` + 40% `AGG` (roles `"bench_equity"` /
  `"bench_bond"`), monthly-rebalanced reference for the tracking-error
  computation. `AGG` is a benchmark-only ticker: it is in `self.required`
  (must be present in the input panel) but never held (`investable` =
  the 6 funds + `BIL`).
- Missing any of `self.required` (funds + BIL + AGG) raises
  `ValueError` in `compute_valid_start_date` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (yahoo: the 6 funds +
  `BIL` + `AGG`; `DATA_SOURCES` declares exactly these 8).
- **Signal calendar:** month-end closes = last row of each calendar
  month in the daily panel (`groupby(index.to_period("M")).tail(1)` —
  the actual last trading day with any valid data, NOT calendar
  month-end).
- **Momentum (12-1):** `mom = P.pct_change(11).shift(1)` on monthly
  closes — i.e. the 11-month return ending one month ago = the return
  from T−12 to T−1. No skip-month ambiguity: the shift(1) bakes it in.
- **Trend (Faber):** `P > P.rolling(10).mean()` on monthly closes
  (10-month SMA, inclusive of T).
- **Tracking error:** 36-month rolling stdev of (asset monthly return
  − benchmark monthly return), where benchmark monthly return =
  0.6·r_SPY + 0.4·r_AGG. Monthly returns are `prices_m.pct_change()`.
- All inputs are causal (trailing windows ending at T).

## 4. Signal computation (per month-end T)

Let P(T) be the month-end close vector of the 6 funds.

**Step 1 — the two votes:**

- Momentum vote: `mom_i(T) > 0` (strict), where `mom_i(T)` is the
  12-1 return defined above.
- Trend vote: `P_i(T) > SMA10_i(T)` (strict; `SMA10` = 10-month SMA of
  month-end closes).

**Step 2 — majority-vote fusion:**

`included(T) = { i : mom_i(T) > 0 AND trend_i(T) }`.

**Step 3 — inverse-tracking-error weights:**

For each included asset: `inv_te_i = 1 / TE_i(T)`, where `TE_i(T)` =
36-month stdev of (r_i − r_bench). Guards: ±inf → NaN → 0.0; if the
sum of inverse TEs ≤ 0, the whole portfolio goes to cash. Otherwise
`w_i = inv_te_i / Σ inv_te`.

If any of `mom`, `te`, `trend` is NaN at T → **warmup: no position**
(the month's row stays all-zero; see §8 for how the track record is
trimmed).

## 5. Portfolio construction (per month-end T)

- `included` non-empty and weights valid: `w_i` as in §4 Step 3 across
  the 6 funds; `BIL` = 0.
- `included` empty, or all inverse-TEs ≤ 0: `BIL` = 1.0.
- Weight invariant: every non-zero monthly row sums to exactly 1.0
  (checked to 1e-10; violation raises `RuntimeError`).
- `B` is initialized all-zero over all month-ends; only decided months
  are written.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum vote | Strict `mom > 0`; exactly 0.0 → excluded |
| Trend vote | Strict `P > SMA10`; price exactly on the SMA → excluded (not bullish) |
| TE = 0 | `1/0` → ±inf → NaN → 0.0 (asset gets no weight, no crash) |
| All inverse-TEs ≤ 0 | 100% BIL |
| NaN in any signal at T | No position that month (row stays zero) |

## 7. Mode-specific gates / overlays

None — the fusion rule itself is the whole strategy. (The benchmark
roles exist only to compute tracking error.)

## 8. Warmup, validity, and start of track record

- **Valid start:** `compute_valid_start_date` requires
  `te_months + 2 = 38` monthly observations per required asset and
  returns the max over assets of the 38th monthly observation date.
  (Needs: 12m momentum + 36m tracking error + 1m buffer.) Raises
  `ValueError` if any asset is missing or short.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)` strips leading rows until all required tickers are valid
  (`strip_until_all_tickers_valid`), then `run_daily_direct` computes
  monthly weights on the stripped panel and trims the daily track
  record to `start_date`.
- **Warmup rows:** months where any signal is NaN keep a zero row;
  the daily panel starts at `start_date`, and `B_d` is the ffill of
  monthly rows (leading zeros filled with 0.0). Months fully in warmup
  contribute zero weight → zero return contribution.
- `min_history_months = te_months + 2 = 38` (base-class attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly. Positions are recomputed every month-end
  from that month-end's close.
- **Signal → execution:** signals on month-end closes; positions
  applied to the NEXT month (no lookahead). In `run_daily_direct` the
  monthly weights are reindexed onto the daily calendar and
  forward-filled; the daily return uses the previous day's weights
  (`X_d = pct_change().add(1).fillna(1)`; the smoke test applies
  `B.shift(1)` — Convention A, the runner applies the t+1 lag).
- **Between signals:** buy-and-hold — weights are forward-filled
  constant on each daily trading day until the next month-end row.

## 10. Worked example

At month-end T, suppose 12-1 momentum is positive for SPY, EFA, GLD
and negative for TLT, IEF, DBC; and price > 10m SMA for SPY, GLD, TLT
only. Fusion: included = {SPY, GLD} (both votes agree). Suppose
36m tracking errors: SPY 4.0%, GLD 8.0% → inverse TEs 25 and 12.5 →
weights SPY 25/37.5 = 66.7%, GLD 33.3%. TLT fails the momentum vote,
IEF/EFA/DBC fail at least one vote → 0. BIL = 0. Next month-end the
votes are recomputed from scratch.

## 11. Reference results (for validation, not for fitting)

From the docstring SOURCE/validation section (re-run 2026-10-12 after
the Convention-A timing fix):

- `trendfolios_fusion`: **7.29% CAGR / 0.67 Sharpe / −29.10% MaxDD**
  (2010-06-30 → 2026-10-12), **−2.46pp/yr vs 60/40**.
- Paper claims (1997–2023, combined 60/30/10 portfolio): +3.14%/yr
  excess vs 60/40, information ratios 0.28–0.34 — **not replicated**
  (negative excess on our window).
- Paper result vs ours are both stated in
  `data/paper_algorithm_map.csv` (search "trendfolios").

## 12. Known deviations from the paper / write-up

1. **Universe:** fixed to SPY/EFA/TLT/IEF/GLD/DBC + BIL (our ETF
   implementation; the paper tests sleeves).
2. **Benchmark:** 60/40 SPY/AGG monthly-rebalanced (our choice of the
   paper's 60/40 reference).
3. **Trend signal:** the paper's "short-term return vs rolling mean
   scaled by vol" is implemented as the classic Faber rule
   (price > 10m SMA) — the docstring asserts this "reduces to the same
   bullish/bearish vote" (an assumption, not verified from the paper
   text).
4. **Some parameters approximated** (labeled reconstruction).

## 13. Pseudocode

```
INPUT: daily close panel P for {SPY,EFA,TLT,IEF,GLD,DBC,BIL,AGG}
M = last trading day of each calendar month in P   (groupby tail(1))
rM = M.pct_change()                                  # monthly returns
mom = M[funds].pct_change(11).shift(1)               # 12-1 momentum
sma10 = M[funds].rolling(10).mean()
trend = M[funds] > sma10
bench_r = 0.6*rM[SPY] + 0.4*rM[AGG]
TE = (rM[funds] − bench_r).rolling(36).std()         # 36m tracking error
for each month-end T in M:
    if any NaN in (mom, TE, trend) at T: emit zero row; continue
    included = {i : mom[i,T] > 0 and trend[i,T]}
    if included empty: w[BIL] = 1.0; continue
    inv = {i: 1/TE[i,T] for i in included}; ±inf→NaN→0
    if sum(inv) ≤ 0: w[BIL] = 1.0; continue
    w[i] = inv[i]/sum(inv) for i in included
    assert sum(w) == 1.0 (tol 1e-10)
ffill monthly rows onto daily index from valid start date
returns: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)   # t+1 execution
```

## 14. Known code quirks / bugs (as-is behavior)

1. **`from_registry` ignores a passed `tickers` override for the
   benchmark roles:** the constructor signature accepts only
   `(funds, benchmark, mom_lookback, sma_months, te_months, mode,
   config)`; extra kwargs are swallowed by `**kwargs` into the base
   class. The benchmark role→ticker resolution
   (`{tickers[r]: w ...}`) always uses the registry's tickers dict.
2. **The 12-1 momentum is exactly `pct_change(11).shift(1)`** — an
   11-month return ending one month ago (T−12 → T−1). Correct per the
   docstring, but a builder must not "fix" it to `pct_change(12)`.
3. **Warmup months emit zero rows inside `_compute_monthly_weights`**
   but `compute_valid_start_date` independently trims the track
   record; the two trims agree by construction (38 months) but are
   computed in different places.
