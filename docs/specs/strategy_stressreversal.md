# Implementation Spec — Short-Term Correlated Stress Reversal (Quantpedia / Dujava 2025)

**File:** `strategy_stressreversal.py` (class `StressReversal`,
`StressReversalResults` dataclass, `STRESSREV_MODE_REGISTRY`)
**Source:** Quantpedia original research, "Short-Term Correlated Stress
Reversal Trading" by Cyril Dujava, published April 2025
(https://quantpedia.com/short-term-correlated-stress-reversal-trading/);
saved snapshot `docs/literature/web/stressreversal-quantpedia/paper-page.pdf`.
**Replication status:** verified — rules and numbers read directly from the
article text + performance tables (Oct 2026).
**Spec scope:** all 7 modes. This strategy is DAILY and returns a bespoke
`StressReversalResults(B, X, equity)` dataclass rather than the standard
`AlgoResult`.

## 1. Modes (7)

Every mode declares the same role map:
`{"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"}`.
Modes differ only in their `legs` list — each leg is a
`(pair_kind, role_a, role_b, threshold)` tuple:

| Mode | Legs |
|---|---|
| `stressrev_composite` | 3 legs: (riskoff_risky, riskoff, gold, 0.0), (riskoff_risky, riskoff, oil, 0.0), (riskoff_risky, riskoff, long, 0.0) — the paper's final strategy |
| `stressrev_ief_spy` | (riskoff_risky, riskoff, long, 0.0) — IEF up + SPY down |
| `stressrev_ief_uso` | (riskoff_risky, riskoff, oil, 0.0) — IEF up + USO down |
| `stressrev_ief_gld` | (riskoff_risky, riskoff, gold, 0.0) — IEF up + GLD down |
| `stressrev_gld_spy` | (two_risky, gold, long, 0.0) — GLD down + SPY down |
| `stressrev_uso_spy` | (two_risky, oil, long, 0.0) — USO down + SPY down |
| `stressrev_uso_gld` | (two_risky, oil, gold, 0.005) — USO down + GLD down at -0.5% threshold |

Leg semantics (on daily total returns r, computed from the day's close):
- `riskoff_risky`: active iff `r[a] > 0.0 AND r[b] < -thr` (risk-off asset up,
  risk-on asset down). Note `a > 0` is strict and un-thresholded; only the
  risk-on leg carries the threshold.
- `two_risky`: active iff `r[a] < -thr AND r[b] < -thr` (both risk-on assets
  down together).

## 2. Universe (exact tickers and roles)

| Role (per-algorithm) | Ticker |
|---|---|
| `long` | SPY (the only asset ever held long) |
| `riskoff` | IEF |
| `gold` | GLD |
| `oil` | USO |

`required_tickers()` = sorted(set of role values) = [GLD, IEF, SPY, USO].
`DATA_SOURCES["yahoo"] = ["SPY", "IEF", "GLD", "USO"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`);
  `run(price_df)` takes the panel as an argument (note: signature is
  `run(self, price_df)`, NOT `run(self, S, n_jobs, log_progress)`).
- **Signal:** a "stress day" at close t is a leg whose daily return condition
  is satisfied by the return ON day t (`rets = prices.pct_change()`; signal
  at t uses t's return — no lookahead).
- **Entry:** on the close of a stress day, go long SPY; liquidate at the next
  day's close (1-day holding period). Implemented as weights at date t
  earning the t -> t+1 return via `w.shift(1)` — this is the runner's
  Convention A (weights at t computed from returns through t earn the next
  day's return), which is exactly the paper's "enter at the close of the
  stress day".
- **Composite weighting:** SPY weight = active_legs / n_legs (i.e. 0, 1/3,
  2/3, or 1 for the 3-leg composite); the uninvested remainder is implicit
  cash earning 0% (matches the paper's 0% cash rate). Single-leg modes are
  binary: 100% SPY on a stress day, else cash.
- **Warmup/gaps:** weights are trimmed to the first date where ALL signal
  inputs have valid data; rows where any signal input is NaN are zeroed
  (gaps -> cash). Class passes `min_history_days=5` to the base.

## 4. Signal computation (per day t)

```
r = daily pct-change of [SPY, IEF, GLD, USO] at t
for each leg (kind, a, b, thr):
    active = (r[a] > 0) and (r[b] < -thr)            # riskoff_risky
    active = (r[a] < -thr) and (r[b] < -thr)        # two_risky
w_SPY(t) = (# active legs) / (total legs)
# all other weights 0; cash is the implicit remainder
```

Thresholds are in return units (0.0 or 0.005). The docstring notes 0% is the
optimal threshold per the paper.

## 5. Rebalance schedule and execution timing

- **Frequency:** daily — every trading day is evaluated for a stress setup.
- **Execution:** enter at the close of the stress day (weights at t earn the
  t->t+1 return); exit at the next close (the leg deactivates, weight -> 0).
  Exactly a 1-day hold; no multi-day carry.

## 6. Warmup and panel contract

- `min_history_days=5` (constructor); plus the explicit first-valid-signal
  trim (no weights before all signal inputs have data).
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`; it
  consumes the runner's default price panel directly (`run(price_df)` subsets
  to its required tickers). Signals need only the current day's return, so
  the runner's pre-trim is benign.

## 7. Reference results (for validation, not for fitting)

From the docstring — ours (Yahoo adjusted closes) vs published (EODHD data):

- **Composite (`stressrev_composite`)**, 2006-04 -> 2025-12: **5.07% p.a. /
  7.66% vol / Sharpe 0.66 / MaxDD -20.38%** vs paper (2004 -> 2025): 6.48% /
  8.89% / 0.73 / -19.56%. Shape matches (Sharpe within 0.07, MaxDD within
  0.8pp); the ~1.4pp CAGR gap is attributed to vendor data + threshold edge
  differences.
- Individual legs, p.a. return (ours 2006 -> 2025 / paper):
  - IEF+SPY: 6.77% / 7.89%
  - IEF+USO: 5.13% / 6.54%
  - IEF+GLD: 3.45% / 4.68%
  - GLD+SPY: 4.23% / 4.72%
  - USO+SPY: 5.64% / 1.78%
  - USO+GLD (-0.5%): 3.91% / 5.55%
  (Paper published p.a. returns only; no per-leg Sharpe/MaxDD.)

## 8. Known deviations / assumptions

1. Entry at the close of the stress day is implemented via the runner's
   Convention A (weights at t earn t -> t+1) — matches the paper's entry.
2. Uninvested cash earns 0%, matching the paper's 0% cash rate.
3. The docstring flags the ~1.4pp CAGR gap as likely vendor-data and
   threshold-edge differences — not a logic discrepancy.
4. DRAWDOWN ANATOMY: paper composite MaxDD -19.56%; mechanism = consecutive
   stress days into a continuing crash (each new 1-day long loses).

## 9. Pseudocode

```
INPUT: daily adjusted closes for [SPY, IEF, GLD, USO]
r(t) = daily returns on day t
for each day t:
    n_active = count of legs whose condition holds on r(t)
    w_SPY(t) = n_active / n_legs          # 0, 1/3, 2/3, 1 for composite
    w_others(t) = 0                        # remainder = cash at 0%
# equity: port(t+1) = w_SPY(t) * (SPY(t+1)/SPY(t) - 1)
# trim to first date with all signal inputs valid; NaN inputs -> 0 weights
```
