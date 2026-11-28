# Implementation Spec — AllocateSmartly Max Sharpe Portfolio ("Momentum and Markowitz")

**File:** `strategy_maxsharpe.py` (class `MaxSharpe`)
**Source:** AllocateSmartly, "Testing Popular Portfolio Optimization
Techniques" (chart write-up; rules, universe, 36m/12m averaging note —
https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/).
Referenced paper: "Momentum and Markowitz: A Gold Combination" (the
12-month tangency leg is inspired by it).
**Replication status:** verified replication on rules; the write-up is
chart-only from 1975 (with mutual-fund stand-ins) and publishes no
headline CAGR/Sharpe/MaxDD figures in text, so this implementation is
sanity-validated only.
**Spec scope:** the `MaxSharpe` class and its single registry mode.
Note: the mode registry is named **`MAXSHARPE_MODE_REGISTRY`** — there
is no module-level `MODE_REGISTRY` alias in this file (the runner
matches any module-level `*REGISTRY` dict to the class via
`registry_for_class`).

## 1. Modes

| Mode | Rule |
|---|---|
| `maxsharpe_standard` | Each month-end, average two long-only max-Sharpe (tangency) portfolios on SPY/IEF/LQD/VNQ: one on trailing 36-month month-end data, one on trailing 12-month data ("Momentum and Markowitz" leg). Long-only, no min/max per asset, weights sum to 100% (no cash, no leverage). Monthly rebalance. |

Registry parameters: `lookbacks = [36, 12]`; `universe = ["SPY", "IEF",
"LQD", "VNQ"]`.

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, original untouched:

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `maxsharpe_standard_ext` | VNQ ← VGSIX | 2004-09-29 | SPLICE (same MSCI US REIT index) |

Same parameters as `maxsharpe_standard` (`lookbacks = [36, 12]`;
`universe = ["SPY", "IEF", "LQD", "VNQ"]`). The `_ext` mode is NOT
auto-twinned with `_sahm` — it is added after the Sahm loop in the file.
Measured overlap cost VGSIX vs VNQ −0.10pp/yr (2004–2026, audit §3.2).
Earliest track start 2005-07-29 (runner-verified §10a).

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict:

| Role | Ticker |
|---|---|
| `equity` | SPY (US equities leg) |
| `govt_bonds` | IEF (government bonds leg) |
| `nongovt_bonds` | LQD (non-government bonds leg) |
| `realestate` | VNQ (real estate leg) |

The optimizer itself reads `self.universe` (the ordered list
`["SPY", "IEF", "LQD", "VNQ"]`); the `tickers` roles document the same
four assets. Declared in `DATA_SOURCES["yahoo"]`: IEF, LQD, SPY, VNQ.
Real ETF data only (no synthetics): VNQ starts Sep 2004, so the live
window starts ~3 trading years later.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
- **Optimization inputs:** trailing **month-end closes through the
  signal date, inclusive** — i.e. returns for the trailing 36 / 12
  calendar months ("previous 36 month-end values, as of that moment in
  time"), no lookahead.
- For lookback `lb`: take the trailing `lb+1` month-ends → `lb` monthly
  returns; `mu` = sample mean, `cov` = sample covariance + `1e-8·I`
  (ridge for numerical stability).
- **Assumption A1:** risk-free rate for the Sharpe tangency = 0 (the
  write-up does not state one; with rf = 0 the tangency weights are
  scale-free in mu).

## 4. Signal computation — long-only tangency (per month-end T)

Requires ≥ `max(lookbacks)+1 = 37` month-ends of history through T
(`compute_valid_start_date`); earlier month-ends emit no position
(warmup rows stay 0.0 and are excluded from the track record by the
start-date slice, §7).

For each `lb` in `[36, 12]` (`_tangency_weights`):

1. `window` = trailing `lb+1` month-ends through T; `rets` = monthly
   pct changes (need ≥ `lb` valid returns, else None).
2. `mu` = mean, `cov` = covariance + 1e-8·I.
3. If `max(mu) <= 0` → None (A3 fallback trigger: no positive expected
   return).
4. **Assumption A2 — tangency reformulation:** solve
   `min w′cov w` s.t. `w′mu = 1`, `w >= 0` (scipy SLSQP, x0 = 1/n,
   `tol=1e-10`, no upper bound), then normalize `w / sum(w)`. This is
   the standard long-only tangency reformulation, equivalent to
   maximizing `w′mu / sqrt(w′cov w)`. Optimizer failure or
   non-finite/zero solution → None.
5. If either leg is None → **A3 fallback: equal weight (1/4 each)** for
   that month; the month-end is recorded in `self.fallback_months`.
6. Otherwise `B.loc[T] = (w_36 + w_12) / 2`.

Monthly weight rows must sum to 1.0 (tolerance 1e-8 on non-zero rows,
else `RuntimeError`); no month may be all-zero after the start date.

## 5. Portfolio construction

- Each month holds the averaged tangency vector (or the equal-weight
  fallback). Long-only, fully invested, no per-asset min/max, no cash,
  no leverage.
- Daily execution: `B_d` = monthly weights forward-filled onto the
  daily trading index from the valid start date; active daily rows must
  sum to 1.0 (tolerance 1e-8, else `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| All trailing means ≤ 0 | Equal-weight fallback (A3), month flagged in `fallback_months` |
| SLSQP failure / non-finite weights | Equal-weight fallback (A3) |
| < 37 month-ends of history | No position (warmup; excluded from track record) |
| Tangency non-uniqueness | SLSQP from x0 = 1/n with tol=1e-10 (deterministic given inputs) |

## 7. Warmup, validity, start of track record, and panel contract

- `min_history_months = 37` (class-level) AND `compute_valid_start_date`
  returns the 37th month-end of the panel (`need = max(lookbacks)+1`).
- In the reference data the live window starts ~3 trading years after
  VNQ's Sep-2004 inception (36 monthly returns of history required).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")`). `run(S)` additionally
  calls `strip_until_all_tickers_valid(S)` (keyed off `S.columns`) —
  redundant under the runner, load-bearing standalone.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, full rebalance every month-end.
- **Signal → execution (Convention A):** `B[t]` = weights decided at
  month-end close t; the runner applies the single execution shift
  `B.shift(1)` — no internal shift in the strategy (the old internal
  shift was removed Oct 2026).

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (monthly four-asset re-optimization; turnover from tangency
  re-estimation is unmodeled).

## 10. Reference results (for validation, not for fitting)

**No headline figures exist** — neither the AllocateSmartly write-up
(chart-only) nor the code publishes CAGR/Sharpe/MaxDD for this
implementation. Validation is sanity-only per the file docstring: bond
tilt in stress years (2008, 2022), equity tilt in bull years (2019,
2021), no all-zero months, equal-weight fallback months flagged. Do not
present any numbers for this strategy without a fresh measured run.

### 10a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `maxsharpe_standard_ext`: **6.81% / 0.75 / −28.17% (−26.37% monthly)**
  (2005-07-29 → 2026-11-23). Proxy chain VNQ←VGSIX (SPLICE, seam
  2004-09-29). Overlap window reproduces the original to the digit
  (36m/12m windows fully post-seam at the original's Sep 2007 start;
  SLSQP deterministic).

## 11. Known deviations from the source

- **A1:** rf = 0 for the tangency (write-up unstated).
- **A2:** tangency solved via SLSQP as min w′cov w s.t. w′mu = 1, w ≥ 0
  (standard long-only reformulation).
- **A3:** equal-weight fallback when all trailing means ≤ 0 or the
  optimizer fails (flagged in `fallback_months`).
- Real ETF data only (VNQ from Sep 2004); the write-up's chart extends
  to 1975 with mutual-fund stand-ins.

## 12. Pseudocode

```
INPUT: daily closes for [SPY, IEF, LQD, VNQ] (default-trimmed panel)
M = last trading day of each calendar month  (panel already all-valid)
start = 37th month-end
for each month-end T in M with T >= start:
    legs = []
    for lb in [36, 12]:
        window = trailing lb+1 month-ends through T; rets = monthly pct changes
        if len(rets) < lb: legs.append(None); continue
        mu = mean(rets); cov = cov(rets) + 1e-8*I        # rf = 0
        if max(mu) <= 0: legs.append(None); continue
        w = argmin w'cov w  s.t. w'mu = 1, w >= 0        # SLSQP, x0=1/4, tol=1e-10
        legs.append(None if fail else w/sum(w))
    if any leg is None: B[T] = [0.25]*4; record T in fallback_months
    else:               B[T] = (w36 + w12)/2
    assert sum(B[T]) == 1.0 (tol 1e-8)
B_d = B forward-filled on trading days >= start
# runner applies B.shift(1): month-end-T weights effective from next trading day
portfolio daily return: r(d) = sum_i B_d[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_maxsharpe.py`; stale docs are worse than no docs — mark "needs
review" over wrong.
