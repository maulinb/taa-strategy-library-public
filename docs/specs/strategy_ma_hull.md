# Implementation Spec — Reduced-Lag Moving Averages (Hull / T3 / ZLEMA)

**File:** `strategy_ma_hull.py` (class `MAHull`)
**Source:** Alan Hull, "Hull Moving Average" — newsletter, 2005.
Tim Tillson, "Smoothing Techniques for More Accurate Signals",
Stocks & Commodities (TASC), January 1998 (the T3). ZLEMA is the
Ehlers-style lag-correction construction.
**Replication status:** LABELED RECONSTRUCTION — not an official
replication; Hull's 2005 newsletter is not publicly archived and
Tillson 1998 is paywalled. The formulas are the standard published
forms widely cited in the TASC literature. Neither author publishes a
systematic timing rule, so every mode is OUR timing rule (price-vs-MA
/ MA-cross trend filters over SPY with BIL as the cash leg). No source
performance claim; results reported as-is.

## 1. Modes

| Mode | Indicator | Rule |
|---|---|---|
| `hull16_trend` | HMA(16) | close > HMA(16) → 100% SPY else BIL |
| `hull_cross` | HMA(9) vs HMA(21) | HMA(9) > HMA(21) → 100% SPY else BIL |
| `hull_grad` | HMA(16) | graduated: w = (vote1 + vote2)/2; vote1 = close > HMA(16), vote2 = HMA(16) rising over 5 days |
| `t3_8_trend` | T3(8, 0.7) | close > T3(8) → 100% SPY else BIL |
| `zlema_cross` | ZLEMA(12) vs ZLEMA(26) | ZLEMA(12) > ZLEMA(26) → 100% SPY else BIL |
| `zlema_trend` | ZLEMA(21) | close > ZLEMA(21) → 100% SPY else BIL |

Comparisons are strict `>` (ties bearish). `hull_grad` yields weights
in {0, 0.5, 1.0} — partial exposure on split votes.

## 2. Universe (exact tickers and roles)

Every mode uses the identical roles dict:

- `equity`: `SPY`
- `cash`: `BIL`

`MODE_REGISTRY` = `MAHULL_MODE_REGISTRY`; each entry carries
`{"tickers": {"equity": "SPY", "cash": "BIL"}, "label", "citation"}`.
B[equity] = w, B[cash] = 1 − w; row sums enforced to 1.0 within
1e-10 (`RuntimeError` otherwise).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (standalone reads
  `data/taa_prices.csv`; runner passes its panel). `_compute_weights`
  takes `[equity, cash]`, drops all-NaN rows (calendar-day cache →
  **trading-day panel**), requires ≥ 201 rows.
- **Indicators (all causal):**
  - `wma(x, n)`: linearly-weighted MA, computed exactly via an O(1)
    cumsum trick — WMA(x,n)_t = (rolling_sum(k·x,n) + (n−t)·
    rolling_sum(x,n)) / (n(n+1)/2) with integer day index k;
    byte-identical to the weighted-sum definition.
  - `hma(x, n) = WMA(2·WMA(x, n//2) − WMA(x, n), max(int(sqrt(n)), 1))`
    (Hull 2005).
  - `t3(x, n=8, vfactor=0.7)`: six nested EMAs (alpha = 2/(n+1),
    adjust=False); T3 = −b³e6 + (3b²+3b³)e5 + (−6b²−3b−3b³)e4 +
    (1+3b+b³+3b²)e3, b = 1 − alpha (Tillson 1998, eq. 14).
  - `zlema(x, n)`: lag = (n−1)//2; dl = 2·x − x.shift(lag);
    EMA(dl, span=n, adjust=False).
  - Validity gates: `t3_8_trend` additionally requires
    `spy.rolling(8).count() >= 8` alongside T3 non-NaN; `hull_grad`
    requires HMA(16) and its 5-day lag both non-NaN.
- **Signal → execution:** `B[t]` = position decided at close t; the
  runner's `(B.shift(1) × (X − 1))` executes from the next trading day
  (Convention A). The old internal `w.shift(1)` was removed Oct 2026 —
  B[t] carries NO internal shift.
- **Warmup trim:** the weight matrix starts at the first day the
  signal is non-NaN (no zero-fill through the warmup).

## 4. Rebalance schedule

Daily signal evaluation; binary modes flip only on signal changes;
the graduated mode steps among {0, 0.5, 1.0}.

## 5. Costs

No transaction-cost model in the code. Results are gross of costs.

## 6. Panel contract

DEFAULT — the strategy does **not** override `Algo.prepare_panel`, so
the runner trims to the common valid period (`dropna(how="any")`)
before `run()`. Indicators are computed on the trimmed panel and the
track record is trimmed internally at the first valid signal. The
indicator warmups are short (≤ 21-day HMA legs; 8-day T3; 26-day
ZLEMA), so no override is needed.

## 7. Reference results (for validation, not for fitting)

Standalone `__main__` validation runs (B shifted one day = Convention
A), written to `data/ma_hull_validation_20261012.csv`. Re-run before
quoting:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `hull16_trend` | 2007-06-26 → 2026-10-12 | −0.31% | −0.03 | −63.75% |
| `hull_cross` | 2007-07-03 → 2026-10-12 | 1.75% | 0.14 | −50.83% |
| `hull_grad` | 2007-07-03 → 2026-10-12 | 1.93% | 0.19 | −52.00% |
| `t3_8_trend` | 2007-06-11 → 2026-10-12 | 2.98% | 0.24 | −52.98% |
| `zlema_cross` | 2007-06-18 → 2026-10-12 | 3.67% | 0.31 | −36.85% |
| `zlema_trend` | 2007-06-14 → 2026-10-12 | 3.07% | 0.26 | −57.42% |

**This file is a documented negative for fast/low-lag MAs as
standalone SPY timing signals (2007–2026):** `hull16_trend` (−0.31%
CAGR, −63.75% MaxDD, never recovered its 2007 peak) whipsawed
long/short through the GFC waterfall, compounding losses worse than
buy-hold; the slower classic MAs (`mavote`, `triple_20_50_200`) did
far better. Observed drawdown anatomy per mode is in the file
docstring (peak/trough/recovery dates recorded there).

## 8. Known deviations from the sources

1. **Timing rules are ours** — Hull/Tillson publish indicators, not
   timing rules.
2. Execution is next-trading-day (Convention A); ties bearish.
3. The `hull_grad` second vote (HMA(16) rising over 5 days) and the
   T3 validity gate (`rolling(8).count() >= 8`) are implementation
   choices, not source rules.

## 9. Pseudocode

```
INPUT: daily adjusted-close panel P (common-period trimmed), cols SPY, BIL
px = P[[SPY, BIL]] with all-NaN rows dropped   # trading-day panel
spy = px[SPY]
per mode:
  hull16_trend: h = HMA(spy,16);            w = (spy > h)            where h valid
  hull_cross:   f = HMA(spy,9), s = HMA(spy,21); w = (f > s)         where both valid
  hull_grad:    h = HMA(spy,16); v1 = (spy > h); v2 = (h > h.shift(5))
                w = (v1 + v2)/2                                    where h and h.shift(5) valid
  t3_8_trend:   t = T3(spy,8,0.7);           w = (spy > t)            where t valid and 8 closes exist
  zlema_cross:  f = ZLEMA(spy,12), s = ZLEMA(spy,26); w = (f > s)    where both valid
  zlema_trend:  z = ZLEMA(spy,21);           w = (spy > z)            where z valid
B[SPY] = w (from first valid day); B[BIL] = 1 - w
assert row sums == 1.0 (1e-10)
# Runner applies B.shift(1) for next-day execution.
```
