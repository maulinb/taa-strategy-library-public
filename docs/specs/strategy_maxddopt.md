# Implementation Spec — Constrained Max Drawdown (Dorador 2024, Model 5 epigraph LP)

**File:** `strategy_maxddopt.py` (class `MaxDDOpt`)
**Source:** Albert Dorador, "Constrained Max Drawdown: a Fast and Robust
Portfolio Optimization Approach," Univ. of Wisconsin-Madison,
arXiv:2401.02601 (Jan 2024)
(https://export.arxiv.org/pdf/2401.02601).
**Replication status:** LABELED RECONSTRUCTION — faithful implementation
of the paper's Model 5 ("Maximum Drawdown portfolio optimization"),
solved EXACTLY as a linear program (the paper's own formulation), run
walk-forward on ETFs.
**Spec scope:** the `MaxDDOpt` class and its single registry mode.

## 1. Modes

| Mode | Rule |
|---|---|
| `maxddopt` | Monthly walk-forward: at each month-end solve the Model 5 epigraph LP on trailing 252 trading days — maximize the worst daily portfolio return subject to mean ≥ rho, fully invested, 50% per-asset ceiling. |

Registry parameters: `lookback = 252` (trailing trading days per LP),
`rho = 0.0` (min expected daily return), `max_w = 0.5` (per-asset
ceiling).

**Distinct from `strategy_cdaropt.py`** (Chekhlov/Uryasev/Zabarankin
2005): CDaR minimizes the AVERAGE of drawdowns exceeding the
alpha-quantile (CVaR of the drawdown distribution, with auxiliary
drawdown-path variables). Dorador is MINIMAX: it maximizes the single
worst daily portfolio return via an epigraph LP with only T+2
functional constraints and no drawdown-path variables. Different risk
functional (worst-day vs tail-average), different LP, different
behavior. Same 4-ETF universe on purpose — the optimizer is what
differs.

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict:

| Role | Ticker(s) |
|---|---|
| `universe` | `["SPY", "IEF", "GLD", "BIL"]` |

Note the shape: a **single role `universe` mapping to a LIST** of four
tickers (not the usual role → single-ticker mapping). The class reads
`self.universe = list(self.tickers["universe"])`. Declared in
`DATA_SOURCES["yahoo"]`: BIL, GLD, IEF, SPY.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the 4-asset universe. In the
  runner path the panel arrives via `run(S)` → `run_daily_direct(S)`;
  standalone (`prices_daily=None`) the strategy loads the
  `taa_prices.csv` cache via `ensure_cache` itself.
- **LP inputs:** trailing `lookback = 252` trading days of daily
  **returns** (`pct_change`) ending at (and including) the signal
  month-end: `R = dret.iloc[loc−251 : loc+1]`. If any NaN in the window,
  the month is skipped (weights stay NaN → previous month's weights
  persist via ffill, §8).
- **Signal calendar:** month-ends = `groupby(index.to_period("M")).
  tail(1)` on the (internally trimmed) panel.

## 4. Signal computation — the Model 5 epigraph LP (per month-end)

For month-end `me` with position `loc` in the daily-return frame,
require `loc >= 252` (252 daily-return rows available); else the month
is skipped. Let `R` be the (252 × 4) matrix of trailing daily returns,
`mu` = column means.

Solve exactly (`scipy.optimize.linprog`, HiGHS):

```
max  y
s.t. y <= sum_i R[t,i] * x_i   for t = 1..252   (worst-day return)
     sum_i mu_i * x_i >= rho    (= 0.0)          (min expected daily return)
     sum_i x_i = 1                               (fully invested)
     0 <= x_i <= max_w (= 0.5)                   (50% ceiling kills the
                                                 trivial 100%-in-one-asset solution)
```

i.e. maximize the minimum daily portfolio return over the trailing
window — the paper's linearization of "minimize maximum drawdown."
Variables: n+1 = 5 (x₁..x₄, y); constraints: T+2 = 254.

**[D5] Fallback chain:** if the LP is infeasible/unbounded or the
solver raises (e.g. every asset has negative trailing mean, so no
feasible x satisfies `mu·x >= 0` with the ceiling) → use **previous
month's weights** (initialized to 1/4 each); a warning is logged. The
solved vector is clipped to [0, 0.5] and renormalized to sum 1.

**Honest caveat (the paper's own):** the LP maximizes the worst DAILY
return — a proxy for peak-to-trough max drawdown, not the drawdown
itself.

## 5. Portfolio construction

- Monthly weight rows `Wm` on signal month-ends; daily `B_d` =
  `Wm.reindex(daily_index).ffill()`. Leading NaN rows stay NaN (no
  zero-fill through warmup), then the frame is trimmed to the first
  fully-valid row.
- Long-only, fully invested, ≤50% per asset by construction (LP
  bounds). No cash sleeve beyond BIL as a universe member.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| LP infeasible / solver failure | Previous month's weights (then 1/4 equal weight at inception) |
| NaN anywhere in the 252-day return window | Month skipped (prior weights persist via ffill) |
| Fewer than 252 daily-return rows before a month-end | Month skipped |
| LP solution | Clipped to [0, 0.5], renormalized to sum 1 |

## 7. Warmup, validity, start of track record, and panel contract

- `min_history_months = 12` (class-level); the binding warmup is the
  **252-trading-day lookback** — first LP signal ≈ 252 trading days
  after the first all-4-valid date.
- In the reference data: track record starts **2008-05-30** (BIL
  inception 2007-05-30 + 252 trading days).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")`). `run(S)` does **not**
  strip; instead `run_daily_direct` re-trims internally:
  `px[tickers].dropna(how="all")` then `px.loc[first all-valid:]` —
  the effective panel starts at the first date all 4 tickers have
  data, mirroring the default contract.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The LP is re-solved at each
  month-end on the trailing 252-day window (walk-forward).
- **Signal → execution (Convention A):** `Bm[t]` = weights decided at
  month-end close t, forward-filled daily; the runner applies the
  single execution shift `B.shift(1)` — no internal shift. (The file
  docstring's "next-close" phrasing refers to this same `B.shift(1)`
  close-to-close application, not to next-open execution.)

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (monthly LP re-solve; turnover from allocation changes is
  unmodeled). The paper's Model 6 MILP refinement (3.7% vs 47.1%
  allocation perturbation under shocks) is documented but NOT
  implemented — no MILP solver in the environment.

## 10. Reference results (for validation, not for fitting)

From `data/maxddopt_validation_20261013.csv` (measured 2026-10-13,
2008-05-30 → 2026-10-13):

- `maxddopt`: **2.82% CAGR / 0.845 Sharpe / −14.58% MaxDD**.
- Average mix: BIL 0.50 (at the ceiling) / IEF 0.36 / SPY 0.09 /
  GLD 0.05 — minimax on worst daily return pins the lowest-worst-day
  asset.

Drawdown anatomy (observed; see file docstring §5):
- Worst −14.58%: peak 2020-08-06 → trough 2022-10-20 → recovered
  2024-09-10. The 2022 rate shock: IEF drew down ~−18%; the 50% BIL
  ceiling capped the hedge. Mechanism: minimax protects against the
  worst DAY, not a grinding multi-month repricing.
- Second −5.37%: GFC (peak 2008-08-28 → trough 2008-10-27) — shallow
  by construction (sat in BIL/IEF going in).
- Third −4.37%: COVID (peak 2020-02-21 → trough 2020-03-18) — the
  objective's home turf; dodged the March gap days.

**Status:** figures dated 2026-10-13, consistent with the Convention-A
execution the code documents. Quote with the date; re-verify after any
runner change (the Oct-18 panel-contract change is default-trim, which
matches this strategy's internal re-trim, so no behavior change is
expected).

The paper's Table 2 (OOS COVID window: MD 9.4% 3-month return / −3.3%
MaxDD vs Markowitz 5.7% / −6.1%) is a short-window result, not a
long-horizon CAGR table — no long-horizon paper figures exist to match.

## 11. Known deviations from the paper

- **[D1]** Universe: 4 ETFs instead of the paper's ~400 S&P 500 stocks.
- **[D2]** `rho = 0.0` (require non-negative expected daily return);
  the paper's rho is a per-day minimum-return parameter.
- **[D3]** Walk-forward monthly (paper: one 3-month train / 3-month
  test split, Feb–May 2020 → May–Aug 2020).
- **[D4]** Model 6 MILP not implemented (documented, §9).
- **[D5]** Fallback: previous month's weights, then equal weight, if
  the LP is infeasible.

## 12. Pseudocode

```
INPUT: daily closes for [SPY, IEF, GLD, BIL]
px = panel, trimmed to first all-4-valid date
dret = daily pct changes
for each month-end me (loc = position in dret):
    if loc < 252: skip
    R = dret.iloc[loc-251 : loc+1]          # 252 x 4, causal
    if R has NaN: skip
    mu = R.mean(axis=0)
    solve LP: max y
              s.t. y - R[t]·x <= 0  for t=1..252
                   -mu·x <= -rho
                   sum(x) = 1,  0 <= x <= 0.5        # scipy linprog, HiGHS
    if infeasible/solver error: w = previous month's w (init 1/4 each)
    else: w = clip(x, 0, 0.5); w = w / sum(w)
    Wm[me] = w
B_d = Wm forward-filled on trading days, trimmed to first valid row
# runner applies B.shift(1): month-end weights effective from next trading day
portfolio daily return: r(d) = sum_i B_d[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_maxddopt.py`; stale docs are worse than no docs — mark "needs
review" over wrong.
