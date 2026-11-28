# Implementation Spec — Kalman-Filter Trend (QuanterLab 2026)

**File:** `strategy_kalmantrend.py` (class `KalmanTrend`)
**Source:** Serhat Girgin, QuanterLab, "A Stochastic Model Against a
Geometric Rule: the Kalman Filter and the 200-Day Line" (Sep 2026)
(https://quanterlab.com/research/a-stochastic-model-against-a-geometric-rule-the-kalman-filter-and-the-200-day).
**Replication status:** LABELED RECONSTRUCTION. The article's rule is
fully specified in its methodology section (read at build time); it is
"labeled" because our sampling/execution/data conventions differ (see
deviations), not because the rule is unknown.
**Spec scope:** the four registry modes of `KALMANTREND_MODE_REGISTRY`
— the two paper-faithful zero-cash modes plus the two `_tbill`
library-principle variants added Nov 20, 2026 (same rules, cash
earns the 3-month T-bill rate via a synthetic TBILL series from
FRED DTB3).

## 1. Modes

| Mode | `rule` | Rule |
|---|---|---|
| `kalmantrend` | `kalman` | Hold SPY while the Kalman filter's estimated slope ("heading") > 0; else cash at 0% (paper-faithful) |
| `kalmantrend_200d` | `ma200` | The article's yardstick: hold SPY while close > 200-day SMA; else cash at 0% (paper-faithful). Identical execution/data — the method is the only difference |
| `kalmantrend_tbill` | `kalman` | Same Kalman rule; cash earns the 3-month T-bill rate (synthetic TBILL from FRED DTB3) |
| `kalmantrend_200d_tbill` | `ma200` | Same 200-day rule; cash earns the 3-month T-bill rate (synthetic TBILL from FRED DTB3) |

## 2. Universe (exact tickers and roles)

Per-mode ticker roles. The zero-cash modes share `_TICKERS`; the
`_tbill` modes share `_TICKERS_TBILL`:

| Role | Ticker (zero-cash modes) | Ticker (`_tbill` modes) |
|---|---|---|
| `equity` | SPY | SPY |
| `cash` | CASH — pseudo-asset earning exactly nothing (the article: "cash earns nothing"), NOT the library's usual BIL. Required to match the article's arithmetic. | TBILL — synthetic T-bill total-return series from FRED DTB3 (same PIT-fixed construction as `strategy_ivy.py` / `strategy_shu_jump.py`: monthly simple return = DTB3/12, spread geometrically across the month's trading days, accruing at the rate observed at the end of month m−1). BIL the fund starts 2007-05-30 and would truncate the 2000 start, so the synthetic series preserves the full window. |

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY total-return closes (`taa_prices.csv`).
- **Cash leg (`_tbill` modes):** FRED DTB3 (daily 3-month T-bill
  rate, annualized %) from `fred_cache.csv`, via
  `load_fred_with_fallback(..., force_local=True)` — fails loudly
  if the series is missing, never silently degrades to zero-yield
  cash. Built into a synthetic total-return price series by
  `_synthetic_tbill_prices` (see §2).
- **Filter:** local-linear-trend Kalman filter on LOG prices. State =
  level + slope. **Noise fixed once, never refitted** (the article's
  published tuned values, used verbatim): Q_level = Q_slope = 1e-4,
  R_obs = 300. Steady-state gain from the converged Riccati iteration
  (20,000 iterations, tol 1e-12). Verified horizon match: the slope
  estimate's move-weight center of mass is ~59 sessions (≈ the
  article's stated 66; the 200-day line's is exactly 66.0 by the same
  math), peak weight at lag ~46 sessions, first ten sessions near-zero
  weight. No re-tuning, no MLE fit.
- **Causal FILTER only** — never a smoother; at signal time only closes
  up to and including the signal day enter the estimate. Initialized
  level = first observation, slope = 0.
- **Costs:** none modeled (the article's 0.02%/trade is not modeled;
  negligible at ~18 exits / 26 yrs).
- **Self-load path:** `run(None)` reads `taa_prices.csv` via
  `ensure_cache`.

## 4. Signal computation (per trading day t)

- `kalmantrend`: slope(t) = Kalman-estimated slope of log(SPY) using
  closes through t. **In market iff slope(t) > 0** — strict, no entry
  threshold band (the article's fitted twin explored one; the headline
  rule uses zero).
- `kalmantrend_200d`: in market iff close(t) > 200-day SMA(t)
  (`rolling(200).mean()`).
- NaN signal rows (only possible with NaN prices) → out of market
  (`fillna(False)`); then weights are binary 1.0/0.0.
- **Daily signals** (like the article), NOT month-end — a month-end
  sampling would not be comparable to the article's published figures.
  (Library daily-signal precedent: `strategy_rsi2.py`.)

## 5. Portfolio construction

- Binary: 100% SPY or 100% cash. No partial positions. Cash is
  CASH (0% yield) in the paper-faithful modes and TBILL (3-month
  T-bill total return) in the `_tbill` modes; the weights are
  identical across each pair — only the cash leg's return differs.
- **Warmup cut:** all weights before `TEST_START = "2000-01-03"` are
  set to zero (filter burn-in + MA warmup from SPY inception
  1993-01-29); the daily frame is then trimmed to the first active
  day. No signal is emitted before 2000-01-03.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Slope exactly 0 | Out of market (strict `> 0`) |
| Close exactly = 200d SMA | Out (strict `>`) |
| NaN signal | Out of market |
| Article's walk-forward "fitted twin" | NOT implemented (headline "set once" rule only) |

## 7. Warmup, validity, and start of track record

- Filter burn-in: 1993-01-29 → 2000-01-02 (hardcoded `TEST_START`).
- 200d MA needs 200 trading days — covered by the same burn-in.
- `min_history_months=0` (the class-level value is nominal; the real
  gate is `TEST_START`).

## 8. Panel contract

**DEFAULT trim** (no `prepare_panel` override). The runner's per-mode
panel is SPY-only (per-run tickers from the registry; TBILL is a
synthetic series built inside the strategy, not a panel ticker), so
`dropna(how="any")` is effectively a no-op on the shared panel — the
full 1993+ history reaches the strategy and the filter burns in on
real data. `run()` passes S straight through to `run_daily_direct`.
This is the correct contract: the strategy manages its own warmup via
`TEST_START`, and trimming would only matter if the panel carried
extra tickers (it doesn't). Standalone `main()` calls `run(None)`,
which self-loads the same CSV — `_load_prices` filters to weekdays
and forward-fills, mirroring the runner's panel exactly
(`load_prices_with_fallback` returns `prices.ffill()`); without
this, standalone main() read 6.02% vs the runner's 6.78% (Monday
returns wiped by `pct_change` across weekend NaNs), and dropping
holidays instead of filling them reads 7.28%/−29.18% because the
filter then misses the flat holiday closes the runner's panel
carries (see §12.7).

## 9. Rebalance schedule and execution timing

- **Frequency:** daily. Position re-evaluated every trading day;
  changes only on slope-sign flips (~16 exits over 2000–2026 for the
  Kalman mode).
- **Signal → execution:** Convention A — weights decided at close t
  apply at open t+1 via the runner's `B.shift(1)`. The article trades
  at the signal close, so our 1-day lag is conservative. (Deviation
  from the article, documented in-file.)
- **Data deviation:** total-return-adjusted SPY closes instead of the
  article's price-only series — our absolute CAGRs run higher by the
  dividend yield. **Compare Sharpe/MaxDD/exit counts, not raw CAGR.**

## 10. Worked example

2020-02-19 (pre-crash peak): Kalman slope still > 0 → 100% SPY.
The slope state needs sustained negative fixes to turn; the filter
exits 2020-03-18 (~20 sessions after the peak, −29.1% down — matching
the article's 20 sessions). The 200-day line was out 2020-02-28
(article: 7 sessions at −12.4%). Re-entry only when the slope turns
positive again — late by construction after V-bottoms.

## 11. Reference results (for validation, not for fitting)

Article's SPY row (2000–2025, DAILY signals, price-only, 0.02%/trade,
cash earns nothing):

| | Total / CAGR | Sharpe | Worst drop | Exits |
|---|---|---|---|---|
| Kalman | +336.0% / 5.83%/yr | 0.53 | −29.1% | 18 |
| 200-day line | +187.1% / 4.14%/yr | 0.42 | −25.7% | 92 |
| Buy-and-hold | +322.4% / 5.70%/yr | 0.38 | −58.0% | — |

Ours (total-return data, 2000-01-03 → 2026-11-10, runner panel):
**19 exits / 73.4% invested (Kalman) vs 99 exits / 74.2% invested
(200-day)** — the article's 18 vs 92 reproduced closely (the
extra exits vs the earlier 16/92 count are flat holiday closes in
the runner's ffilled panel shifting the filter path slightly; see
§12.7). Exit dates verified against the article: filter exited
2000-10-12 (~140 sessions after the Mar-2000 peak), 2007-11-23
(~30 sessions after the Oct-2007 peak), 2020-03-17; the 200-day
line exited 11 times in 2000 alone. Strategy-specific:
`data/kalmantrend_validation.csv`.

Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-10 panel,
2000-01-03 → 2026-11-10; 4 ran, 0 omitted): zero-cash modes
bit-identical to the pre-change trial — kalmantrend 6.78%/0.55/
−31.99%, kalmantrend_200d 5.97%/0.53/−30.33%. TBILL variants:
kalmantrend_tbill 7.33%/0.60/−29.11% (+0.55pp CAGR), cash 26.6%
of days (1,863 days), realized T-bill yield on cash days 1.88%/yr;
kalmantrend_200d_tbill 6.52%/0.58/−25.10% (+0.55pp CAGR), cash
25.8% of days (1,805 days), realized yield 1.95%/yr. The earning
leg moves this strategy ~5.5× the "10bps" expectation — the delta
is cash share × T-bill rate (~26% × ~1.9% ≈ 0.50pp).

## 12. Known deviations from the paper / write-up

1. **1-day execution lag** (Convention A) vs the article's
   signal-close trading — conservative.
2. **Total-return SPY** vs price-only — compare Sharpe/MaxDD/exits,
   not raw CAGR.
3. **CASH pseudo-asset at 0%** (matches the article exactly; deviates
   from the library's usual BIL) — in the paper-faithful modes.
   The `_tbill` modes earn the 3-month T-bill rate instead, by
   design (library cash principle, Nov 20, 2026); they are NOT
   the article's arithmetic.
4. **No 0.02%/trade cost** modeled.
5. **"Fitted twin" not implemented** — headline set-once rule only.
6. Backtest window 2000-01-03 → present (article: 2000–2025 walks).
7. **Flat holiday closes in the runner's panel:** the runner
   forward-fills the price panel, so the Kalman filter sees a flat
   close on every US holiday (309 of them, 1993–2026). The
   article's walk used trading-day closes only. Measured effect:
   trading-day-only panel reads 7.28%/−29.18% (MaxDD matching the
   article's −29.1%) with 16/92 exits; the runner's ffilled panel
   reads 6.78%/−31.99% with 19/99 exits. Standalone `main()` now
   mirrors the runner's panel so the two agree exactly.

## 13. Pseudocode

```
INPUT: daily SPY closes, full history from 1993-01-29 (trim is a no-op on SPY-only panel)
# steady-state gain (computed once):
F = [[1,1],[0,1]]; H = [[1,0]]; Q = diag(1e-4, 1e-4); R = 300
iterate Riccati to convergence -> steady-state K
# causal filter on log prices:
x = [log(P0), 0]
for each trading day t:
    x = F@x + K * (log(P[t]) - H@F@x)      # only closes through t
    slope[t] = x[1]
for each trading day t >= 2000-01-03:
    kalmantrend:      w = 100% SPY if slope[t] > 0 else 100% CASH
    kalmantrend_200d: w = 100% SPY if P[t] > mean(P[t-199..t]) else 100% CASH
    kalmantrend_tbill / kalmantrend_200d_tbill: same rules, cash leg = TBILL
        (synthetic total-return series from FRED DTB3; X[TBILL] =
        pct_change of the synthetic series, built on the run's index)
    emit w as decision weights for t   # Convention A; runner shifts +1
# (numpy 2.x note, Oct 17 2026: .item() used instead of float() on ndim>0 arrays)
```
