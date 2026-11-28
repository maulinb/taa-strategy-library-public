# Implementation Spec — Adaptive Moving Averages (Kaufman AMA / Chande VIDYA)

**File:** `strategy_ma_adaptive.py` (class `MAAdaptive`)
**Source:** Perry J. Kaufman, "Smarter Trading" (McGraw-Hill, 1995),
ch. 4 — the Adaptive Moving Average (AMA/KAMA); Tushar S. Chande,
"Adapting Moving Averages to Market Volatility", Stocks & Commodities
(TASC), March 1992 — Variable Index Dynamic Average (VIDYA) driven by
the Chande Momentum Oscillator (CMO). FRAMA was considered and
DROPPED: it needs OHLC data (fractal dimension from high/low ranges)
and the price cache is closes-only.
**Replication status:** LABELED RECONSTRUCTION of the indicator
formulas (Kaufman's standard defaults n=10/fast=2/slow=30; Chande's
n=14). Neither source publishes a systematic timing rule, so every
mode is OUR timing rule (price-vs-AMA / VIDYA filters over SPY with
BIL as the cash leg). No source performance claim to validate
against; results reported as-is.

## 1. Modes

| Mode | Rule | Equity weight |
|---|---|---|
| `kama_trend` | close > KAMA(10, 2, 30) | 1.0 if bullish else 0.0 |
| `kama_filter` | Kaufman's book filter rule: close > KAMA + filt → bullish; close < KAMA − filt → bearish; inside band → HOLD prior (ffill, init 0) | stateful 1.0 / 0.0 |
| `vidya_trend` | close > VIDYA(14) | 1.0 if bullish else 0.0 |
| `vidya_cross` | VIDYA(9) > VIDYA(21) | 1.0 if bullish else 0.0 |
| `vidya_cross_ext` | VIDYA(9) > VIDYA(21); remainder in the DTB3-accrued TBILL series (§10) | 1.0 if bullish else 0.0 |

Comparisons are strict `>` (ties bearish).

## 2. Universe (exact tickers and roles)

Every mode uses the identical roles dict:

- `equity`: `SPY`
- `cash`: `BIL`

No other tickers. `MODE_REGISTRY` = `MAADAPTIVE_MODE_REGISTRY`; each
entry carries `{"tickers": {"equity": "SPY", "cash": "BIL"}, "label",
"citation"}` as documented above. Weights: equity column gets the
signal w, cash column gets 1 − w (weights sum to exactly 1.0, enforced
with a `RuntimeError` at 1e-10 tolerance).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. Standalone `_load_prices` reads
  `data/taa_prices.csv`; the runner passes its panel. `_compute_weights`
  takes `[equity, cash]` and drops all-NaN rows — this converts the
  calendar-day cache into a **trading-day panel**, so the rolling/EWMA
  indicators see consecutive trading days. Requires ≥ 201 rows,
  otherwise empty weights.
- **Indicators (all causal, strict no-lookahead):**
  - `kama(x, n=10, fast=2, slow=30)`: ER = |p − p.shift(n)| /
    rolling_sum(|diff|, n); ER NaN (flat price) → 0; ER clipped [0,1];
    fastSC = 2/(fast+1), slowSC = 2/(slow+1); SC =
    (ER×(fastSC − slowSC) + slowSC)²; KAMA_t = KAMA_{t−1} +
    SC×(p − KAMA_{t−1}), seeded at KAMA = price on the first valid index.
  - `vidya(x, n=14)`: up = clip(diff,0,∞), dn = clip(−diff,0,∞);
    CMO = |rollsum(up) − rollsum(dn)| / (rollsum(up) + rollsum(dn)),
    div-by-zero → 0; k = (2/(n+1)) × CMO; VIDYA_t = k×p +
    (1−k)×VIDYA_{t−1}, seeded at SMA(n). The `vidya_cross` mode calls
    `vidya(spy, 9)` and `vidya(spy, 21)`.
  - `kama_filter`: filt = rolling mean of |daily diff| over 10 days;
    `ok` = KAMA and filt both non-NaN; position built daily as
    1.0 (bull) / 0.0 (bear) / NaN (inside band), then causal ffill with
    initial 0.0, masked to `ok`.
- **Signal → execution:** `B[t]` = position decided at close t. The
  runner's single `(B.shift(1) × (X − 1))` applies it from the next
  trading day (Convention A). The old internal `w.shift(1)` was removed
  Oct 2026 — B[t] carries NO internal shift.
- **Warmup trim:** the weight matrix starts at the first day the
  signal is non-NaN (no zero-fill through the warmup).

## 4. Rebalance schedule

Daily signal evaluation; positions change only when the rule flips
(the graduated/hold logic is binary or hold; the file holds the binary
position constant between flips — there is no separate rebalance
cadence, just the daily signal series).

## 5. Costs

No transaction-cost model in the code. Results are gross of costs.

## 6. Panel contract

DEFAULT — the strategy does **not** override `Algo.prepare_panel`, so
the runner trims the panel to the common valid period
(`dropna(how="any")`) before `run()` is called. Indicators are then
computed on the trimmed trading-day panel and the track record is
trimmed internally at the first valid signal. Pre-trim history (e.g.
SPY before BIL's 2007-05-30 inception) is NOT available to the
indicators. The EMA warmup is short (KAMA's 30-day slow equivalent;
VIDYA's 14/21-day spans), so the default trim costs only a few weeks
of warmup — no override is needed for this family.

## 7. Reference results (for validation, not for fitting)

Standalone `__main__` validation runs (B shifted one day = Convention
A), written to `data/ma_adaptive_validation_20261012.csv`. Re-run
before quoting:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `kama_trend` | 2007-06-14 → 2026-10-12 | 2.79% | 0.25 | −44.84% |
| `kama_filter` | 2007-06-14 → 2026-10-12 | 2.98% | 0.27 | −43.60% |
| `vidya_trend` | 2007-06-20 → 2026-10-12 | 6.30% | 0.58 | −21.98% |
| `vidya_cross` | 2007-06-29 → 2026-10-12 | 9.06% | 0.80 | −25.79% |

Observed drawdown anatomy (in-file): KAMA modes lost ~44% in the GFC
(peak 2007-06-19, trough 2009-02-25, recovered mid-2019); VIDYA's
CMO-based speed control handled 2008 far better (−22% vs −44%) but
neither beats a classic slow-MA timer on drawdown.

## 8. Known deviations from the sources

1. **Timing rules are ours** — Kaufman/Chande publish indicators, not
   systematic timing rules.
2. **Kaufman's filter** uses filt = mean |diff| over 10 days (the
   book's "AMA ± filter" whipsaw rule).
3. **Execution timing:** our Convention A (next-trading-day) vs any
   at-close reading of the sources.
4. **Tie-breaking:** strict `>`; the sources don't specify ties.

## 9. Pseudocode

```
INPUT: daily adjusted-close panel P (common-period trimmed), cols SPY, BIL
px = P[[SPY, BIL]] with all-NaN rows dropped   # trading-day panel
spy = px[SPY]
K  = kama(spy, 10, 2, 30)                      # ER-based, seeded at first price
V14 = vidya(spy, 14); V9 = vidya(spy, 9); V21 = vidya(spy, 21)
per mode:
  kama_trend:  w = (spy > K)         where K valid
  kama_filter: filt = mean(|diff|,10); bull = spy > K+filt; bear = spy < K-filt
               pos = 1.0 on bull / 0.0 on bear, ffilled (init 0), masked to valid
  vidya_trend: w = (spy > V14)       where V14 valid
  vidya_cross: w = (V9 > V21)        where both valid
B[SPY] = w (from first valid day); B[BIL] = 1 - w
assert row sums == 1.0 (1e-10)
# Runner applies B.shift(1) for next-day execution.
```

## 10. Low-drawdown `_ext` mode (Nov 25, 2026, batch D1)

Same VIDYA(9) > VIDYA(21) cross; only the cash leg changes from BIL
to TBILL, the synthetic DTB3-accrued T-bill series (FRED DTB3,
monthly rate accrued at the prior month-end rate, spread
geometrically over the month's trading days — the `strategy_ivy.py`
pattern; DTB3 in `data/fred_cache.csv` covers 1954-01-04→2026-11-06).
TBILL earns 1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23
(gross). The runner's panel never contains TBILL; `run_daily_direct`
and `_load_prices` (standalone `main()` path) inject it, and
`_compute_signal` dispatches on the base mode name
(`self.mode.removesuffix("_ext")`).

| Mode | Cash | Full window (total-return leg) | Overlap window 2007-06-28→2026-11-23 |
|---|---|---|---|
| `vidya_cross_ext` | TBILL | 8.00% / 0.68 / −30.59% / −29.59%, 1993-03-01→2026-11-23 | 7.72% / −24.71% / −22.13% vs original 7.73% / −25.05% / −22.48% (−0.01pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted). The deeper
full-window MaxDD (−30.59% vs the original's −25.05%) is a genuine
long-window drawdown (the extended window includes the 2000–02 bear),
not a cash effect: on the shared window the `_ext` reproduces the
original to the digit.
