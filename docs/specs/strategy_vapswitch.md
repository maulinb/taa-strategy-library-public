# Implementation Spec — Volatility-Amplified Pessimism Switch (Ghazi, Schneider & Strauss 2025)

**File:** `strategy_vapswitch.py` (class `VAPSwitch`)
**Source:** Ghazi, M.A., Schneider, M. & Strauss, J. (2025),
"Volatility-amplified pessimism and the momentum anomaly", Journal of
Empirical Finance 84: 101653. DOI: 10.1016/j.jempfin.2025.101653.
**Replication status:** LABELED RECONSTRUCTION — built from the paper's
abstract/headline claims only (full text not available). Do NOT attribute
specific thresholds or results to Ghazi et al.
**Spec scope:** the `VAPSwitch` class and its 2 registry modes. The
standalone validation `main()` is documented in §8 (with a flagged
discrepancy).

## 1. Modes

| Mode | `use_rv` | VAP definition |
|---|---|---|
| `vapswitch_base` | True | VAP(t) = RV_21d(t) × VIX(t) |
| `vapswitch_vixonly` | False | VAP(t) = VIX(t) (sensitivity: drops the vol amplification) |

Both modes share the rule, threshold, universe, and execution; they differ
only in the VAP index construction. Ticker roles per mode:
`{"market": "SPY", "momentum": "MTUM"}`.

## 2. Universe (exact tickers and roles)

- **market:** `SPY` (held when VAP is high).
- **momentum:** `MTUM` (iShares MSCI USA Momentum Factor ETF; held when
  VAP is low) — an ETF proxy for the paper's cross-sectional momentum
  portfolio.
- **Pessimism proxy:** `^VIX` close, loaded from the registered
  `data/vix_cache.csv` (not from the runner panel).
- The strategy is always 100% in exactly one of SPY/MTUM; no cash leg.

## 3. Data inputs and point-in-time timing

- **Self-loaded panel (ignores the runner panel):** `_load_data()` reads
  `data/taa_prices.csv` for SPY/MTUM closes, keeps weekday<5 rows, and
  `dropna()`s to the common valid history. VIX comes from
  `ensure_cache("vix_cache.csv")` (first column), also filtered to
  weekdays. `run(S=None)` ignores its argument entirely.
- **Realized vol:** RV_21d(t) = trailing-21-trading-day std of SPY daily
  returns × √252, `min_periods=21`, strictly trailing (PIT, no shift).
- **VIX alignment:** `vix.reindex(spy.index).ffill()` — the VIX value used
  at day t is the latest available at/before t.
- **Threshold:** trailing-252-trading-day rolling median of the DAILY VAP
  index, `min_periods=252`, evaluated from values ≤ T (PIT).
- **Signal dates:** month-ends from `trading_calendar.month_end(spy,
  "last")`, restricted to dates present in the median index (pre-warmup
  month-ends dropped).
- **Panel contract:** effectively self-loading (PIT_MANAGED_UNIVERSE-style
  behavior without the flag): reads its own CSV caches; does not declare
  `prepare_panel` and does not consume the runner's price panel.

## 4. Signal computation (per month-end T)

1. Compute daily VAP(t): `rv(t) × vix(t)` (base) or `vix(t)` (vixonly).
2. Compute med_252(T) = median of VAP over the 252 trading days ending at T
   (inclusive); if NaN → no signal (warmup row dropped).
3. Rule (strict `>`):
   - VAP(T) > med_252(T) → 100% **SPY** next month (high pessimism → sit
     out momentum).
   - else → 100% **MTUM** (ties → MTUM).
4. Leading all-zero (warmup) rows are dropped from the monthly book.

## 5. Portfolio construction

- Monthly book B_m: one row per signal month-end, exactly one 1.0
  (SPY or MTUM), the other 0.0.
- Daily book: B_m unioned with the daily index, forward-filled, restricted
  to `[market, momentum]` columns.
- No costs charged (turnover 2–6×/yr; labeled).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| VAP vs median | strict `>`; VAP == median → MTUM (low-VAP leg) |
| VIX alignment | reindex+ffill (latest VIX at/before t) |
| Weekend rows | filtered on the tickers used only (SPY, MTUM), not the full panel |

## 7. Warmup, validity, and start of track record

- `min_history_days = rv_window + med_window + 5 = 278`.
- Effective warmup ≈ 252 trading days of VAP history for the median plus
  21 days for RV; MTUM inception (2013-04) binds harder → effective track
  record starts ≈ 2014-05.
- `run_daily_direct` starts the daily book at the first signal month-end.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly. The book flips between 100% SPY and 100% MTUM
  only when the median-split rule changes state.
- **Signal → execution:** Convention A — B_m[T] is the decision at T's
  close; the daily book carries no inner shift (the pre-#139 inner
  `.shift(1)` that caused a two-day double lag was removed 2026-10-15);
  the runner's `B.shift(1)` applies the t+1 lag, so the new position earns
  from the next trading day's close (close-to-close).
- **FLAGGED — validation/execution discrepancy (not a signal bug):**
  the validation `main()` computes equity as
  `(1 + (res.B * (res.X - 1)).sum(axis=1)).cumprod()` — WITHOUT the
  runner's `B.shift(1)`. The figures in
  `data/vapswitch_validation_20261014.csv` therefore reflect
  same-day-close execution, contradicting the documented "close+1"
  convention the runner applies. Do not mix those figures with
  runner-produced results without noting the one-day difference.

## 9. Worked example

At month-end T: trailing-21d SPY realized vol = 18% (annualized), VIX
close = 24 → VAP = 0.18 × 24 = 4.32. Trailing-252d median of VAP = 3.10.
4.32 > 3.10 → 100% SPY for the next month. If VAP had been 2.80 (≤
median) → 100% MTUM. (`vapswitch_vixonly`: VAP = 24 vs median of VIX,
e.g. 19.5 → SPY.)

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-14 (`data/vapswitch_validation_20261014.csv`), with the
§8 caveat (same-day execution in the validation script):

- Both modes: **MaxDD −33.72%**, peak 2020-02-19 → trough 2020-03-23
  (COVID crash; the strategy was IN SPY — VAP spiked in Feb-2020 so the
  rule exited MTUM into the market, but the market itself fell ~34%).
- Honest verdict (docstring): over 2014–2026 the switch ≈ buy-and-hold
  MTUM (15.13% CAGR) on return, slightly better Sharpe (0.83 vs 0.79),
  SPY-like MaxDD. In momentum ~50% of days — the median split is a weak
  discriminator in this sample.
- No paper numbers exist (abstract only); validation is directional.

## 11. Known deviations from the paper (all labeled; abstract-only source)

1. Pessimism proxy = VIX level (paper's measure unknown from abstract).
2. Realized vol = trailing-21d SPY std (paper's window unknown).
3. VAP = multiplicative RV × VIX (additive vs multiplicative unknown —
   multiplicative is our reading of "volatility-amplified").
4. Momentum portfolio = MTUM ETF, not a cross-sectional 12-1 stock
   portfolio.
5. Monthly rebalance with t+1 close-to-close execution (paper's cadence
   unknown; next-open execution impossible without MTUM open data).
6. Median (not top-tercile) split — chosen for simplicity; labeled.

## 12. Pseudocode

```
INPUT: self-loaded daily closes for SPY, MTUM; daily VIX from vix_cache.csv
r = SPY.pct_change();  RV = r.rolling(21, min_periods=21).std() * sqrt(252)
vix_a = VIX.reindex(SPY.index).ffill()
VAP = RV * vix_a                      # base; vixonly: VAP = vix_a
MED = VAP.rolling(252, min_periods=252).median()
for each month-end T with MED(T) valid:
    B[T] = 100% SPY   if VAP(T) > MED(T)
           100% MTUM  otherwise
drop leading all-zero rows
# daily: union month-ends with trading days, ffill; NO inner shift; runner B.shift(1) => t+1
```

## 13. Panel contract and data dependencies

- **Self-loading; ignores the runner panel** (`run(S=None)` argument
  unused). No `prepare_panel`.
- **csv:** `taa_prices.csv` (SPY/MTUM), `vix_cache.csv` (VIX),
  `vapswitch_validation_20261014.csv` (validation output).
- **yahoo** (declared): MTUM, SPY — used by standalone tooling, not by
  the runner path.
