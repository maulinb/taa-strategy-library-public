# Implementation Spec — Minimum CVaR Concentration (Boudt, Carl & Peterson 2012)

**File:** `strategy_cvarconc.py` (class `CVaRConcentration`)
**Source:** Boudt, Carl & Peterson (2012), "Asset Allocation with
Conditional Value-at-Risk Budgets" (SSRN 1885293);
local PDF `docs/literature/ssrn-1885293-cvar-budgets.pdf`.
**Replication status:** verified replication.
**Spec scope:** the two modes `cvar_conc` and `cvar_conc_erc`.
(Assumptions A1–A4 are documented in the file: 95% CVaR, quarterly
rebalance, 60-month window, SPY/AGG/DBC/VNQ universe.)

## 1. Modes

| Mode | Objective | Rebalance |
|---|---|---|
| `cvar_conc` | Minimize the **maximum** CVaR contribution across assets | Quarterly |
| `cvar_conc_erc` | Minimize the **maximum deviation from the equal** CVaR contribution (CVaR risk parity) | Quarterly |

`MODE_REGISTRY` maps both keys to the `CVaRConcentration` class;
`from_registry(mode)` constructs with no extra parameters. The ERC
objective was implemented 2026-10-15 (previously the erc mode was
byte-identical to `cvar_conc`).

## 2. Universe (exact tickers and roles)

| Ticker | Role (paper asset class) |
|---|---|
| SPY | Equities |
| AGG | Bonds |
| DBC | Commodities |
| VNQ | Real Estate |

The paper's four asset classes (bonds, commodities, equities, real
estate). Both modes use the identical 4-ticker universe
(`MODE_PARAMS[mode]["tickers"]`). `DATA_SOURCES` yahoo:
`["AGG", "DBC", "SPY", "VNQ"]`. Fully-invested sleeve — no cash leg.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (adjusted). Estimation uses **monthly simple
  returns**: `px_m = month_end(px, "last")` (last observation of each
  calendar month), `rets_m = px_m.pct_change().dropna()`.
- **No forward-fill before the monthly conversion** in
  `run_daily_direct` (`px.dropna(how="all")` only); monthly returns are
  computed on actual observations.
- **Estimation window ends WITH the decision (rebalance) month**
  (fixed 2026-10-12 — previously one month stale; measured weight impact
  < 3e-4 because the SLSQP optimum sits at its bounds).
- **Signal → execution:** Convention A — the consumer applies `B.shift(1)`
  (fixed 2026-10-12; previously a 1-day lookahead).

## 4. Signal computation (per quarterly rebalance date T)

Rebalance months: **March, June, September, December** (calendar).

**Step 1 — estimation window:** the 60 monthly returns ending with T.
Implementation detail: T is a trading-day month-end label; it is rolled to
the calendar month-end label carried by `rets_m`
(`me_cal = T + MonthEnd(0)`; if missing, the latest `rets_m` date ≤ me_cal
is used) and the window is `rets_m.iloc[end_idx−60 : end_idx+1]`.
If fewer than 24 monthly returns are available → **equal weights**
(1/4 each) for that quarter.

**Step 2 — CVaR contributions.** For candidate weights w and window
returns R (T×4):

port_rets = R @ w  (monthly portfolio returns)
VaR = quantile(port_rets, 0.05)          # 95% CVaR ⇒ α = 0.05 tail
tail = months with port_rets ≤ VaR
cond_exp_i = mean of R[tail, i]           # E[r_i | portfolio loss > VaR]
C_i = − w_i × cond_exp_i                  # CVaR contribution, signed positive for losses

(If the tail is empty — cannot happen with 24+ observations — contributions
are zeros.)

**Step 3 — optimize (SLSQP, `scipy.optimize.minimize`):**

- `cvar_conc`: minimize **max_i C_i** — minimize the largest CVaR
  contribution (forces tail-risk diversification: no single asset may
  dominate the downside).
- `cvar_conc_erc`: minimize **max_i |C_i − mean(C)|** — minimize the
  largest absolute deviation from the mean contribution (CVaR risk parity:
  equalize tail-risk contributions).

Constraints: Σw = 1, 0 ≤ w_i ≤ 1 (long-only). Start: equal weights.
`maxiter = 100`. On success the solution is clipped at 0 and renormalized;
on failure (exception or unsuccessful) **no weights are returned**
(`None`); the caller counts the failure, leaves the month to carry the
prior month's weights via the ffill below, and raises if the first
rebalance fails or >25% of rebalances fail (`OPT_FAIL_MAX_RATE`,
issue #23). The pre-first-rebalance / <24-observation equal weights are
a data condition, not a failure, and are not counted.

**Step 4 — between rebalances:** `Bm` holds weights only on rebalance
months; non-rebalance month-ends are 0 → `replace(0, NaN).ffill()` carries
the last rebalance forward; leading NaNs (before the first rebalance)
→ **equal weights** (`fillna(1/4)`); every row renormalized to sum 1.

## 5. Portfolio construction

- Quarterly rebalanced 4-asset portfolio, always fully invested (Σw = 1).
- Pre-first-rebalance and any <24-observation quarter: equal weight.
- No cash, no leverage, no shorting.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Optimizer failure / non-convergence | Prior month's weights via ffill, counted (`res.opt_failures`); raise if first rebalance fails or >25% fail |
| < 24 monthly observations in the 60m window | Equal weights for that quarter |
| Pre-first-rebalance months | Equal weights (ffill seed) |
| Weekend/non-trading month-end label | Rolled to calendar month-end for window lookup |

## 7. Gates/filters

None. No momentum gate, no drawdown brake, no regime filter.

## 8. Warmup, validity, and start of track record

- No explicit `min_history_months` (base-class default applies).
- The track record starts at the **first month-end of the price panel**
  (the binding ticker is **DBC**, inception Feb 2006 → reference start
  **2006-02-28**), initially at equal weights; the optimizer takes over
  once 24+ monthly observations exist, with the full 60-month window
  effective later.
- **Panel contract:** DEFAULT — the runner trims to the first common-valid
  date. Benign: DBC has no pre-trim history, and the 60-month estimation
  window only looks backward from each rebalance date, so nothing the
  signal needs is destroyed. (The class defines no `run()` override; the
  base `Algo.run` delegates to `run_daily_direct` on the runner-trimmed
  panel.)
- Note the 60-month window means the strategy is in "equal-weight /
  short-window" mode for its first ~2–5 years — the reference track record
  includes that phase.

## 9. Rebalance schedule and execution timing

- **Quarterly:** signals computed at the last trading day of Mar / Jun /
  Sep / Dec; the new mix is held (ffill) through the next quarter.
- **Convention A:** `run_daily_direct` returns decision-date weights
  (monthly grid ffilled to daily); the runner's `B.shift(1)` applies the
  one-day execution lag. (The 2026-10-12 fix removed an inner shift that
  had double-lagged signals to t+2 under the runner.)

## 10. Worked example (illustrative, not backtest output)

At the December rebalance, the 60-month window gives tail contributions
for w = [0.25, 0.25, 0.25, 0.25] (SPY, AGG, DBC, VNQ) of
C = [0.018, 0.004, 0.012, 0.009] (monthly CVaR units). max C = 0.018
(SPY dominates the tail). SLSQP moves weight from SPY toward AGG until
no single asset dominates, e.g. w ≈ [0.10, 0.45, 0.25, 0.20] with
max C ≈ 0.010. In `cvar_conc_erc` mode the optimizer instead equalizes
the four C_i (CVaR risk parity). These weights are held Jan–Mar.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `cvar_conc`: **4.87% CAGR / 0.61 Sharpe / −28.36% MaxDD**
  (2006-02-28 → 2026-10-16).
- `cvar_conc_erc`: **4.91% CAGR / 0.62 Sharpe / −30.90% MaxDD**
  (2006-02-28 → 2026-10-16).

The file header cites 4.73%/0.58/−28.36% (2006-02-28→2026-10-14,
Convention-A runner convention) — consistent with the library run.

## 12. Known deviations

1. **None material** — implemented per the source spec (A1–A4 document
   the paper's own choices: 95% CVaR, quarterly, 60m window, 4-asset
   universe). Replication status: verified.
2. The `cvar_conc_erc` risk-parity variant is a library extension of the
   paper's framework (the paper's objective is min-max contribution).
3. Execution timing: Convention A (t+1) per library convention.

## 13. Pseudocode

```
INPUT: daily closes for SPY, AGG, DBC, VNQ (runner pre-trimmed to first all-valid date)
px_m = last observation of each calendar month;  R = pct_change(px_m).dropna()
Bm = zeros(month_ends x 4)
for each month-end T (trading-day label):
    if T.month not in {3,6,9,12}: continue          # hold previous quarter
    me_cal = T rolled to calendar month-end
    window = R.iloc[end_idx-60 : end_idx+1]          # 60 monthly returns ENDING WITH T
    if len(window) < 24:  Bm[T] = [1/4]*4; continue
    w = argmin_w  max_i C_i(w)        # cvar_conc  (SLSQP, w>=0, sum w=1, start 1/4)
        or argmin_w  max_i |C_i(w) - mean(C(w))|    # cvar_conc_erc
    on failure: w = None (counted; the month carries prior weights via
    ffill; raise if the first rebalance fails or >25% of rebalances fail)
    Bm[T] = w / sum(w)
Bm = Bm.replace(0, nan).ffill().fillna(1/4);  normalize each row to sum 1
B_d = Bm ffilled to daily
X_d = daily gross returns (pct_change + 1, fillna 1)
# consumer: B.shift(1) — rebalance effective next trading day
```
