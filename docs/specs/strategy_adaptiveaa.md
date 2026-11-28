# Implementation Spec — Adaptive Asset Allocation (ReSolve AAA)

**File:** `strategy_adaptiveaa.py` (class `AdaptiveAssetAllocation`)
**Source:** Adam Butler, Michael Philbrick, Rodrigo Gordillo & Jason Asbury
(ReSolve / GestaltU, 2012), "Adaptive Asset Allocation: A Primer"; rules
per AllocateSmartly's spec (worked out with the paper's authors) and the
PortfolioDB Technical Notes / strategy card.
**Replication status:** verified replication.
**Spec scope:** the single `adaptiveaa_standard` registry mode.

## 1. Modes

| Mode | funds (10) | top_n | mom_days | corr_days | vol_days |
|---|---|---|---|---|---|
| `adaptiveaa_standard` | SPY, VGK, EWJ, EEM, VNQ, RWX, IEF, TLT, DBC, GLD | 5 | 126 | 126 | 20 |

One mode only. Label: "Adaptive Asset Allocation (ReSolve AAA)".
`investable` = sorted(set(funds)).

## 2. Universe (exact tickers and roles)

The 10 global asset-class proxies (fixed order in the registry; order is
not load-bearing except for potential sort ties, §6):

| Ticker | Asset class |
|---|---|
| SPY | US equities |
| VGK | European equities (A1: card avg-allocation table; AllocateSmartly spec says EZU) |
| EWJ | Japanese equities |
| EEM | Emerging markets |
| VNQ | US REITs |
| RWX | International REITs |
| IEF | US 10-yr Treasuries |
| TLT | US 30-yr Treasuries |
| DBC | Commodities |
| GLD | Gold |

No cash ticker — the top 5 are always held (no cash filter). If any of the
10 is missing from the panel, `compute_valid_start_date` raises
`ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 10 funds (from the runner
  panel).
- **Signal calendar:** month-ends = actual last trading days
  (`px.dropna(how="all").groupby(index.to_period("M")).tail(1)`).
- **All inputs strictly trailing:** 126-trading-day momentum
  (`P(t)/P(t−126) − 1` on daily closes), 126d correlations and 20d
  volatilities of daily returns ending at the signal month-end.
  No lookahead.
- **Warmup gating:** `compute_valid_start_date` requires
  `max(126, 126, 20) + 5 = 131` valid daily observations per fund.

## 4. Signal computation (per month-end T)

Let `hist` = daily closes of the 10 funds through T.

**Step 1 — momentum ranking.** For each fund:
`mom_i(T) = P_i(T) / P_i(T−126) − 1` (126-trading-day total return).
Requires ≥ 127 rows of history (`len(hist) < mom_days + 1` → skip the
month). Drop NaN; requires ≥ 5 valid momenta. Select the **top 5** by
`mom` descending.

**Step 2 — weighted covariance.** On daily returns `rets_d` of the
selected 5 through T:

- `corr` = 126-trading-day correlation matrix (`rets_sel.tail(126).corr()`)
- `vols` = 20-trading-day per-asset std (`rets_sel.tail(20).std()`)
- `S = outer(vols, vols) × corr` (S_ij = σ_i(20d)·σ_j(20d)·corr_ij(126d))

**Step 3 — minimum-variance weights.** Solve
minimize `w′Sw` subject to `Σw = 1`, `0 ≤ w ≤ 1` via scipy SLSQP
(x0 = equal weights, maxiter 1000, ftol 1e-12); clip to [0,1] and
renormalize. **Fallback:** if `S` has any NaN, any `vol ≤ 0`, or the
optimizer fails to converge → equal weights (`1/5` each); the month is
appended to `fallback_months` (logged, not silent).

## 5. Portfolio construction (per month-end T)

The selected top-5 funds at their min-variance (or fallback equal)
weights; the other 5 funds get 0. Fully invested, long-only — no cash
sleeve. Leading months with no signal are dropped
(`B = B.loc[B.sum(axis=1) > 1e-12]`). Active rows sum to 1.0 (verified
to 1e-10; violation raises `RuntimeError`).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Momentum tie for 5th place | `mom.sort_values(ascending=False).index[:5]` — pandas `sort_values` default quicksort is **not stable**, so exact-tie order is not pinned by the code. **Flagged as a minor code ambiguity** (exact float ties are rare; consider `kind="stable"` or a secondary key) |
| Optimizer non-convergence / NaN cov / zero vol | Equal-weight fallback, month logged in `fallback_months` |
| < 127 daily rows at T | Month skipped (no signal) |
| < 5 valid momenta | Month skipped |

## 7. Gates/filters

None — no cash filter, no absolute-momentum gate, no volatility filter.
The top 5 are always held, whatever their momentum sign.

## 8. Warmup, validity, and start of track record

- `run()` applies `strip_until_all_tickers_valid` to the panel it receives
  (all 10 columns; RWX's 2006-12-19 inception binds).
- `compute_valid_start_date` = the 131st valid daily observation of the
  slowest fund → **2007-06-29**.
- `run_daily_direct` forward-fills monthly weights to daily from that
  start date.
- **Panel contract (Oct 18, 2026): DEFAULT — runner trims to the common
  valid period (benign).** The strategy self-strips to first-all-valid and
  gates its first signal on the 131-day warmup; the runner's pre-trim
  binds on the same ticker (RWX), so the trim destroys no history the
  126d momentum/correlation legs need. Results are identical on the full
  vs trimmed panel for all dates ≥ 2007-06-29. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The top-5 selection and min-variance
  weights are recomputed at each month-end; the full portfolio is
  rebalanced every month.
- **Signal → execution (Convention A, standardized 2026-10-12):**
  `B_d[t]` = weights DECIDED at close t (the old in-code
  `.ffill().shift(1)` double-shift was removed — this file was missed by
  the earlier batches). The runner's `B.shift(1)` applies the one-trading-
  day execution lag. No lookahead.
- **Between signals:** target weights held constant (ffill) on each daily
  trading day.

## 10. Worked example

Month-end T = 2021-12-31. 126d momenta: DBC +0.31, GLD +0.12, VNQ +0.09,
SPY +0.07, EEM +0.05, VGK +0.03, EWJ +0.01, IEF −0.04, TLT −0.09,
RWX −0.02. Top 5: DBC, GLD, VNQ, SPY, EEM. 20d vols and 126d correlations
give S; SLSQP yields (say) DBC 0.14 / GLD 0.31 / VNQ 0.12 / SPY 0.28 /
EEM 0.15. Held through January 2022, effective the next trading day.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `adaptiveaa_standard`: **9.29% CAGR / 0.98 Sharpe / −24.10% MaxDD**
  (2007-06-29 → 2026-10-16).

**History:** the file docstring's post-Convention-A validation reported
10.40% / 1.07 / −19.46% (2007-06-29 → 2026-10-12) — the window differs by
4 days but the figures differ by more than window noise would suggest;
**flagged for review** (possible monthly-vs-daily or stats-convention
difference). Pre-fix (Oct 9): 9.46% / 0.96 / −21.2% (daily; −16.8%
monthly). Published targets (PortfolioDB card, 38y): 10.96% / 0.65 /
−15.6%; trailing 1Y (Aug 2026): ours +27.5% vs published +30.9%.

## 12. Known deviations from the paper

1. **A1 — European equities = VGK** (per the card's average-allocation
   table); AllocateSmartly's spec uses EZU. Near-identical exposures.
2. **Execution timing:** next-trading-day application (library-wide
   no-lookahead convention).
3. **Optimizer-failure fallback** to equal weights is the implementer's
   choice (logged in `fallback_months`, not silent).
4. **Top-5 tie order** is not pinned by the code (§6).

## 13. Pseudocode

```
INPUT: daily panel P for the 10 funds   # runner-trimmed to common valid period (§8)
STRIP P to first all-valid date (RWX binds: 2006-12-19)
M = actual last trading day of each month in P
rets_d = P.pct_change()
for each month-end T in M:
    hist = P.loc[:T]
    if len(hist) < 127: continue
    mom = hist.iloc[-1] / hist.iloc[-127] - 1; drop NaN
    if len(mom) < 5: continue
    selected = top 5 by mom descending          # tie order not pinned (§6)
    corr = rets_d[selected].loc[:T].tail(126).corr()
    vols = rets_d[selected].loc[:T].tail(20).std()
    S = outer(vols, vols) * corr
    if S has NaN or any vol <= 0: w = equal weights; log fallback
    else:
        w = SLSQP min-variance (long-only, fully invested); on failure -> equal weights + log
    emit w on selected (0 elsewhere) as target weights decided at close T
drop leading months with no signal
start = 131st valid daily observation (2007-06-29)
ffill monthly weights to daily from start; each month's weights take effect next trading day
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
