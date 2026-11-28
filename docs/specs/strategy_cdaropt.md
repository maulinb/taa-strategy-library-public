# Implementation Spec — CDaR Portfolio Optimization (Chekhlov–Uryasev–Zabarankin)

**File:** `strategy_cdaropt.py` (class `CDaROptimizer`, LP helper `_cdar_lp`)
**Source:** Chekhlov, Uryasev & Zabarankin (2005), "Portfolio Optimization
with Drawdown Constraints" (SSRN 223323 / Journal of Risk).
**Replication status:** LABELED RECONSTRUCTION — walk-forward
implementation; the paper has no clean CAGR/Sharpe/MaxDD backtest table for
a specific strategy, so published performance comparison is incomplete.
**Spec scope:** the `CDaROptimizer` class and its 2 registry modes
(`cdar_90`, `cdar_95`).

## 1. Modes

| Mode | CDaR confidence α | Annual return target |
|---|---|---|
| `cdar_90` | 0.90 (mean of worst 10% drawdowns) | 6% |
| `cdar_95` | 0.95 (mean of worst 5% drawdowns — deeper tail) | 6% |

Both modes: universe SPY/IEF/GLD/BIL, 36-month estimation lookback,
monthly rebalance, long-only, fully invested, solved via `scipy.linprog`
(HiGHS).

## 2. Universe (exact tickers and roles)

**`SPY`** (equity), **`IEF`** (intermediate Treasury), **`GLD`** (gold),
**`BIL`** (T-bill cash). No per-mode role overrides; `TICKERS =
["SPY", "IEF", "GLD", "BIL"]` is the single place tickers live.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel
  (`run(S)` → `run_daily_direct(S)`; `px = prices_daily[tickers]`).
- **Estimation calendar:** monthly returns from `month_end(px, "last")`
  month-end closes: `rets_m = px_m.pct_change().dropna()`.
- **Lookback:** up to `LOOKBACK = 36` monthly returns ending at the
  previous month-end (`hist = rets_m.loc[:T].tail(36)`), then `dropna()`
  (months with any NaN — e.g. GLD pre-2004 — are removed); a signal needs
  **≥ 24 clean months**, else the month is skipped.

## 4. Signal computation (per signal date T = month-end)

Solve the LP **minimize CDaR_α subject to annualized return ≥ 6%**:

Decision variables (T = window length, n = 4 assets):
`w(n)` weights, `V(T)` implied wealth path, `h(T)` running high-water mark,
`zeta(1)` VaR-like drawdown threshold, `u(T)` exceedance auxiliaries.

```
minimize  zeta + (1 / (T·(1−α))) · Σ_t u_t
s.t.      V_t = 1 + Σ_{s≤t} R_s·w            for all t   (linear — path is linear in w)
          h_0 ≥ 1;  h_t ≥ h_{t−1}             for t ≥ 1
          h_t ≥ V_t                            for all t   (h = running max of V)
          u_t ≥ (h_t − V_t) − zeta ;  u_t ≥ 0  for all t   (drawdown exceedance)
          Σ_i w_i = 1 ;  w_i ≥ 0
          −mean(R)·w ≤ −0.06                            (annualized return ≥ 6%)
bounds:   w ≥ 0;  V, h, zeta free;  u ≥ 0
```

- `mean(R)` is the monthly mean × 12 (annualized).
- Solved with `scipy.optimize.linprog(..., method='highs')`. On success:
  `w = clip(w, 0, None)`, renormalized to sum 1 if the sum > 1e-12.
- **Failures:** `linprog` failure/exception (logged) → no weights
  (`None`); the month's Bm row stays NaN so the forward-fill carries the
  prior month's weights — never a silent equal-weight month. Failures are
  counted (`res.opt_failures` / `res.opt_failure_dates`); the run raises
  if the first attempted rebalance fails or >25% of rebalances fail
  (`OPT_FAIL_MAX_RATE`, issue #26 / QF-04). A weight vector is therefore
  emitted for every month with ≥ 24 clean history months except counted
  failure months, which carry prior weights.

## 5. Portfolio construction (per signal date T)

- Long-only, fully invested: `Σw = 1`, `w ≥ 0` (renormalized after
  clipping).
- Monthly weights forward-filled to daily; leading NaN months (before the
  first valid solve) are forward-filled then masked: rows whose weights sum
  < 1e-12 are masked and ffilled, then `fillna(0.0)` — no mid-series return
  to zero.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| LP non-convergence | No weights; prior month's weights carried via ffill, counted; raise if first rebalance fails or >25% fail |
| Weight renormalization | `w / w.sum()` after clipping at 0 |
| Short history | Month skipped (< 24 clean months) — no partial solve |

The LP optimum itself is deterministic given the inputs (HiGHS).

## 7. Gates/filters

The 6% annualized return target is the binding constraint/gate: the
optimizer minimizes tail drawdown subject to `mean(w)·12 ≥ 0.06`. No other
gates.

## 8. Warmup, validity, and start of track record

- **Warmup:** ≥ 24 clean monthly returns (up to 36 used). The binding asset
  is BIL (inception 2007-05-30), so the first signal is **2009-05-29**
  (matches the published Start exactly).
- **Panel contract:** DEFAULT — benign. The runner trims to the common
  valid period (BIL 2007-05-30 binds). The strategy's own `hist.dropna()`
  removes pre-BIL months anyway, so the trim destroys **no usable history**:
  for any signal date the effective estimation window is identical with or
  without the trim (bucket (a)). No `prepare_panel` override needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the LP is re-solved every month-end on
  the trailing window (walk-forward).
- **Signal → execution:** Convention A — monthly signal-date weights,
  forward-filled daily; the runner's `B.shift(1)` executes from the next
  trading day. (Execution was standardized to Convention A/t+1 on
  2026-10-12; the file's older figures pre-date it — see §11.)
- **Cost note:** solving a ~150-variable LP per month per mode; no
  transaction costs modeled.

## 10. Worked example

At month-end T with 36 clean monthly returns for SPY/IEF/GLD/BIL: the LP
minimizes the average of the worst 10% of path drawdowns (`cdar_90`) over
the trailing 3 years subject to the portfolio's annualized mean return ≥
6%. Suppose the solution is w = [0.35 SPY, 0.45 IEF, 0.10 GLD, 0.10 BIL] —
the optimizer favors IEF/GLD/BIL because their joint path drawdowns in the
window were shallow, holding just enough SPY to clear the 6% bar. These
weights take effect the next trading day and are held until next month's
re-solve. If `linprog` failed that month, the month carries the prior
month's weights (counted failure — never a silent equal-weight month).

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`,
2009-05-29 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `cdar_90` | **5.51%** | **1.38** | **−11.81%** |
| `cdar_95` | 5.51% | 1.37 | −10.84% |

The two modes are near-identical (the 6% return target binds harder than
the α choice on this universe). The file's older validation (6.05% / 1.30 /
−12.36%, 2009–2026) pre-dates the 2026-10-12 Convention-A timing fix —
"re-run before quoting"; the table above is canonical. Paper context: the
paper proves the CDaR frontier result but publishes no strategy backtest
table to validate against.

## 12. Known deviations from the source

1. **Walk-forward backtest** is ours — the paper has no backtest table.
2. **6% return target / 90%/95% levels / 36m lookback / monthly rebalance**
   are our documented choices (file assumptions A1–A4).
3. The CDaR LP is the standard path-linearized formulation documented in
   the code comments (drawdown is path-dependent; the V/h/u construction
   makes it linear in w).

## 13. Pseudocode

```
INPUT: daily closes for SPY, IEF, GLD, BIL (runner panel; trimmed to common valid period)
px_m   = month-end closes;  rets_m = pct_change(px_m).dropna()
M      = month-ends of px with M >= rets_m.index[0]
Bm     = empty monthly weight frame
for each T in M:
    hist = rets_m.loc[:T].tail(36).dropna()     # up to 36m, NaN months removed
    if len(hist) < 24:  continue                 # insufficient history: no weights
    try:
        w = linprog_min_CDaR(hist, alpha, target=0.06)   # §4 LP via HiGHS
    except Exception:
        w = None                                  # counted failure: row stays NaN -> ffill carries prior weights; raise if first rebalance fails or >25% fail
    Bm[T] = w / sum(w)
B_d = Bm ffilled to daily; mask rows with sum < 1e-12, ffill, fillna(0)
# Convention A: runner's B.shift(1) executes from the next trading day

function linprog_min_CDaR(R, alpha, target):
    T, n = R.shape
    # variables: w(n), V(T), h(T), zeta(1), u(T)
    min  zeta + Σu / (T·(1−α))
    s.t. V_t − Σ_{s≤t} R_s·w = 1            ∀t
         −h_0 ≤ −1;  −h_t + h_{t−1} ≤ 0      t≥1
         −h_t + V_t ≤ 0                       ∀t
         −u_t + h_t − V_t − zeta ≤ 0          ∀t
         Σw = 1;  −mean(R)·w ≤ −target
         w ≥ 0; u ≥ 0; V, h, zeta free
    return clip(w, 0, None), renormalized
```
