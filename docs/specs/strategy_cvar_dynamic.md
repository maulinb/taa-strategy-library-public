# Implementation Spec — Dynamic CVaR-Minimizing Allocation (CVaR-DA)

**File:** `strategy_cvar_dynamic.py` (class `CVaRDynamic`)
**Source:** V.C., P.W. & T.K. (2025), "Robustness of CVaR-Minimizing
Dynamic Allocation: Evidence from Multi-Asset Portfolios Through 2025",
Journal of Risk and Financial Management (MDPI), 19(9), 733
(open access, CC-BY). Universe B (multi-asset) is implemented here.
**Replication status:** VERIFIED RULES from the open-access full text
(validation vs paper Universe B: paper 5.58% return / 8.80% vol / 0.6339
Sharpe / −15.62% MaxDD for 2015–2025; ours in the same ballpark — §11).
**Spec scope:** the two registry modes `cvar_base` and `cvar_voltarget`.

## 1. Modes

| Mode | α (CVaR conf.) | window | vol_target | leverage_cap | Constraint set |
|---|---|---|---|---|---|
| `cvar_base` | 0.95 | 12 months | None | 1.0 | long-only, Σw = 1 |
| `cvar_voltarget` | 0.95 | 12 months | 0.10 | 3.0 | long-only, Σw = 1, then scaled |

Both modes solve the identical min-CVaR LP; the vol-targeted mode scales
the resulting mix afterwards (§4 Step 4). The objective is **pure CVaR
minimization** — no return target in the objective (distinguishes it from
mean-CVaR formulations).

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict (role → ticker), identical for both modes:

| Role | Ticker |
|---|---|
| us_equity | SPY |
| dm_equity | VEA |
| em_equity | VWO |
| lt_bond | TLT |
| it_bond | IEF |
| gold | GLD |
| commod | DBC |

Liquid-ETF proxies for the paper's Universe B. `DATA_SOURCES` yahoo:
`["DBC", "GLD", "IEF", "SPY", "TLT", "VEA", "VWO"]`. All 7 are equal
citizens in the optimizer; there is no separate cash leg (the min-CVaR mix
is always fully invested up to the leverage scale).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. Monthly observations are the **last
  row of each calendar month** among rows where at least one ticker is
  non-NaN (`groupby(period).tail(1)`); month-end gaps are **forward-filled**
  (paper: ffill then bfill; leading NaNs are already removed by the
  strip, so bfill never binds).
- **Returns:** **simple** monthly returns (`pct_change`) — same as the
  paper.
- **Estimation timing (no lookahead):** the weights decided at month-end t
  are estimated on the W = 12 monthly returns **ending WITH the decision
  month** (`rets_m.iloc[i−W+1 : i+1]` — information available up to t;
  positions held t+1). (An earlier build used `iloc[i−W:i]`, one month
  stale; fixed 2026-10-12.)
- **Signal → execution:** Convention A — decision-date monthly weights,
  ffilled to daily; the runner's `B.shift(1)` applies the one-day lag
  (a 2026-10-12 fix removed a double-lag from the daily expansion).

## 4. Signal computation (per signal month-end T, the i-th month-end)

**Step 1 — estimation window:** the 12 monthly simple returns ending with
T, for the 7 tickers in universe order → scenario matrix R (12 × 7).
Requires i ≥ 12 and no NaNs in the window; otherwise no weights are emitted
for that month.

**Step 2 — min-CVaR LP (Rockafellar & Uryasev 2000):**

minimize over (w ∈ ℝ⁷, γ ∈ ℝ, u ∈ ℝ¹²):

  CVaR_α(−R·w) = γ + (1 / (S(1−α))) · Σ_s u_s,   α = 0.95, S = 12

subject to:
- −r_s′w − γ − u_s ≤ 0   for s = 1..12   (u_s ≥ −r_s′w − γ)
- Σ_i w_i = 1
- w_i ≥ 0 (long-only), u_s ≥ 0, γ free

Solved with `scipy.optimize.linprog(method="highs")`. On solver failure,
**fall back to equal weights** (documented, never silent-NaN). The
solution is clipped at 0 and renormalized to sum 1.

**Step 3 — base variant:** the LP weights are the final weights
(`leverage_cap = 1.0`, no scaling).

**Step 4 — vol-targeted variant:** scale the min-CVaR mix to the vol
target:

port_rets = R @ w  (12 monthly portfolio returns of the unscaled mix)
ann_vol = std(port_rets, ddof=1) × √12
lev = min(3.0, 0.10 / ann_vol)   (if ann_vol ≤ 1e-9, lev = 1.0)
w_final = w × lev

Leverage is capped at 3×; the target is 10% annualized.

**Step 5 — monthly weight row:** weights are placed on the universe
tickers in `self.investable` = **alphabetically sorted** column order
(DBC, GLD, IEF, SPY, TLT, VEA, VWO). Non-signal months are zero rows.

## 5. Portfolio construction (per signal date T)

- `cvar_base`: long-only min-95%-CVaR mix, Σw = 1, monthly rebalanced.
- `cvar_voltarget`: same mix scaled by lev ∈ (0, 3] toward 10% vol.
- Between signals the mix is held constant (ffill to daily).
- No cash asset, no shorting, no turnover control (the paper reports
  ~0.34/yr turnover drag in choppy markets).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| LP solver failure | Equal weights (1/7), never NaN |
| LP weights slightly negative | Clipped at 0, renormalized |
| Window with any NaN | Skip month (zero row) |
| Zero portfolio vol in vol-target scale | lev = 1.0 (no scaling) |

## 7. Gates/filters

None. No momentum gate, no drawdown brake, no regime filter. Tail-risk
minimization is the entire defense.

## 8. Warmup, validity, and start of track record

- `min_history_months = window_months + 1 = 13` (class-level).
- First live signal: the first month-end with 12 valid trailing monthly
  returns for all 7 tickers. The binding ticker is **VEA**
  (inception Jul 2007); reference start **2008-07-31**.
- The track record starts at that first signal month-end
  (`run_daily_direct` trims `px` to `first_sig`); positions effective the
  next trading day via the runner's shift.
- **Panel contract:** DEFAULT — the runner trims to the first common-valid
  date. Benign here: VEA has no pre-trim history, so the 12-month
  estimation window loses nothing to the trim. No override needed.

## 9. Rebalance schedule and execution timing

- **Monthly, full rebalance:** the LP is re-solved every month-end on the
  rolling 12-month window, whether or not weights changed.
- **Convention A:** `run_daily_direct` returns decision-date monthly
  weights ffilled to daily; the runner applies `B.shift(1)` for the
  one-day execution lag. (Standalone `main()` documents this explicitly:
  using unshifted equity would be a 1-day lookahead — fixed 2026-10-12.)
- `run()` strips to first-all-valid, then delegates to
  `run_daily_direct`.

## 10. Worked example (illustrative, not backtest output)

At month-end T the 12-month window R (12×7) is assembled. Suppose the LP
returns w = [SPY 0.10, VEA 0.05, VWO 0.05, TLT 0.25, IEF 0.30, GLD 0.15,
DBC 0.10] (long-only, sums to 1).

- Mode `cvar_base`: these are the month's weights, held until next
  month-end.
- Mode `cvar_voltarget`: port_rets = R@w has monthly std 2.2% →
  ann_vol = 0.022×√12 ≈ 7.6% → lev = min(3, 0.10/0.076) = 1.31.
  Final weights = w × 1.31 (e.g. IEF 0.30 → 0.394), Σw = 1.31.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `cvar_base`: **6.13% CAGR / 0.69 Sharpe / −22.62% MaxDD**
  (2008-07-31 → 2026-10-16).
- `cvar_voltarget`: **11.25% CAGR / 0.73 Sharpe / −32.21% MaxDD**
  (2008-07-31 → 2026-10-16).

Paper's Universe B CVaR-DA (2015–2025): 5.58% annual return, 8.80% vol,
0.6339 Sharpe, −15.62% MaxDD — replication confirmed in the same
ballpark (differences: data source, LP solver). Standalone validation
(detail): `data/cvar_dynamic_validation.csv`.

## 12. Known deviations

1. **Window:** paper's reported window is Jan 2015–Jan 2025 (monthly);
   ours is data-dependent (from VEA inception).
2. **Vol-targeted variant:** the paper's variant is implemented as
   described (10% target, 3× cap — Table 1 footnote); the "compute
   unscaled min-CVaR weights, then scale" two-step is the paper's own
   construction, not a post-hoc invention.
3. **Estimation timing:** the paper says "weights at time t estimated
   using information available up to t−1"; this implementation uses
   signal-at-t on data through t, held t+1 — the same no-lookahead
   timing expressed in the library's Convention A.
4. Ticker proxies (SPY/VEA/VWO/TLT/IEF/GLD/DBC) stand in for the paper's
   Universe B asset classes.

## 13. Pseudocode

```
INPUT: daily adjusted closes for the 7 tickers (runner pre-trimmed to first all-valid date)
M = last row of each calendar month; ffill month-end gaps
R_m = simple monthly returns of M
W = 12; alpha = 0.95
for i, T in enumerate(M):
    if i < W: emit zero row; continue
    R = R_m.iloc[i-W+1 : i+1]            # 12 monthly returns ENDING WITH T
    if R has any NaN: emit zero row; continue
    w = argmin_w CVaR_0.95(-R w) s.t. w >= 0, sum w = 1     # Rockafellar-Uryasev LP via linprog(HiGHS)
    if solver fails: w = equal weights
    if mode == cvar_voltarget:
        ann_vol = std(R @ w, ddof=1) * sqrt(12)
        lev = min(3.0, 0.10 / ann_vol) if ann_vol > 1e-9 else 1.0
        w = w * lev
    emit w on T (columns alphabetical: DBC, GLD, IEF, SPY, TLT, VEA, VWO)
# daily: monthly weights ffilled; first non-zero signal trims the track record start
# consumer applies B.shift(1): positions effective next trading day
```
