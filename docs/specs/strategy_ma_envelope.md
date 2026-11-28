# Implementation Spec — Moving-Average Envelopes (Murphy 1999 textbook)

**File:** `strategy_ma_envelope.py` (class `MAEnvelope`)
**Source:** TEXTBOOK — moving-average envelopes, Murphy (1999),
"Technical Analysis of the Financial Markets", Chapter 9 (envelopes
around a moving average). No single paper to replicate; the four-rule
comparison on the same SMA(50) envelope is the file's original
contribution.
**Replication status:** N/A (textbook construction, not a paper
replication) — original research, results as-is.

## 1. Modes

| Mode | Envelope | Rule | Equity weight |
|---|---|---|---|
| `envelope_hyst` | SMA(50) ±3% | trend breakout: close > upper → SPY; close < lower → BIL; inside → HOLD prior (ffill, init 0) | stateful 1.0 / 0.0 |
| `envelope_revert` | SMA(50) ±3% | contrarian: close < lower → SPY (oversold bounce); close > upper → BIL (overbought fade); inside → HOLD prior (init 0) | stateful 1.0 / 0.0 |
| `envelope_grad` | SMA(50) ±3% | graduated: w = clip((close − lower)/(upper − lower), 0, 1) | continuous [0, 1] |
| `envelope_wide` | SMA(50) ±5% | same as `envelope_hyst` with wider band | stateful 1.0 / 0.0 |

Mode parameters in the registry: `k` = 0.03 (hyst/revert/grad), 0.05
(wide); `rule` ∈ {"hyst", "revert", "graduated"}. k = 3%/5% are
Murphy's textbook-standard envelope widths; SMA length fixed at 50
trading days (~2.5 months).

## 2. Universe (exact tickers and roles)

Every mode uses the identical roles dict:

- `equity`: `SPY`
- `cash`: `BIL`

`MODE_REGISTRY` = `ENVELOPE_MODE_REGISTRY`; each entry carries
`{"tickers": {"equity": "SPY", "cash": "BIL"}, "label", "k", "rule",
"citation"}`. B[equity] = w, B[cash] = 1 − w; row sums enforced to
1.0 within 1e-10 (`RuntimeError` otherwise).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (standalone reads
  `data/taa_prices.csv`; runner passes its panel). `_compute_weights`
  takes `[equity, cash]`, drops all-NaN rows (calendar-day cache →
  **trading-day panel**), and requires ≥ `MA_WINDOW + 1` = 51 rows.
- **Bands (causal):** sma = 50-day rolling mean of the SPY close;
  upper = sma × (1 + k); lower = sma × (1 − k). `valid` = sma non-NaN.
- **Stateful rules (hyst/revert/wide):** the position series is built
  daily — 1.0 on the entry-band break, 0.0 on the exit-band break —
  then **ffill'ed to hold the last decision through in-band days**,
  initialized at 0.0 (starts in cash), and masked to `valid`. The
  ffill happens BEFORE any execution shift (causal — only past
  decisions carried forward).
- **Graduated rule:** non-stateful; w clipped to [0,1], NaN where the
  SMA is unavailable.
- **Signal → execution:** `B[t]` = position decided at close t; the
  runner's `(B.shift(1) × (X − 1))` executes from the next trading day
  (Convention A). The old internal `w.shift(1)` was removed Oct 2026 —
  B[t] carries NO internal shift.
- **Warmup trim:** the weight matrix starts at the first day with a
  valid SMA (no zero-fill through the 50-day warmup).

## 4. Rebalance schedule

Continuous daily signal evaluation; the graduated mode rebalances the
weight smoothly every day (position = band-relative location); the
stateful modes trade only on band breaks (plus the daily hold).

## 5. Costs

No transaction-cost model in the code. Results are gross of costs.

## 6. Panel contract

DEFAULT — the strategy does **not** override `Algo.prepare_panel`, so
the runner trims to the common valid period (`dropna(how="any")`)
before `run()`. The 50-day SMA is computed on the trimmed panel and
the track record is trimmed internally at the first valid signal.
Pre-trim history (SPY before BIL's 2007-05-30 inception) is not used —
a 50-day warmup, so no override is needed.

## 7. Reference results (for validation, not for fitting)

Standalone `__main__` validation runs (B shifted one day = Convention
A), written to `data/ma_envelope_validation_20261012.csv`. Re-run
before quoting:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `envelope_hyst` | 2007-08-09 → 2026-10-12 | 6.33% | 0.55 | −20.98% |
| `envelope_revert` | 2007-08-09 → 2026-10-12 | 5.96% | 0.37 | −47.46% |
| `envelope_grad` | 2007-08-09 → 2026-10-12 | 6.68% | 0.67 | −29.15% |
| `envelope_wide` | 2007-08-09 → 2026-10-12 | 7.16% | 0.60 | −30.31% |

SPY buy-hold over the same window (in-file): 11.16% / 0.57 / −55.19%.
The graduated rule is the only mode beating buy-hold on Sharpe; the
contrarian rule is the failure case (−47.46% — buying lower-band
breaks in the 2008/2022 grinds while exiting only on upper-band
breaks). Per-episode peak/trough dates for non-hyst modes are marked
NEEDS REVIEW in-file (price-cache incident mid-session); only depths
above are firm.

## 8. Known deviations from the textbook

1. The four-way rule comparison (trend-hysteresis vs contrarian vs
   graduated vs wide-band) is original to this file.
2. Initial position 0% equity (starts in cash) is a choice — Murphy's
   envelopes are charting constructions, not entry rules.
3. Execution is next-trading-day (Convention A), not "at the close".
4. Graduated position sizing is band-relative, a contrast with the
   vote-counting of `mavote`.

## 9. Pseudocode

```
INPUT: daily adjusted-close panel P (common-period trimmed), cols SPY, BIL
px = P[[SPY, BIL]] with all-NaN rows dropped     # trading-day panel
sma = rolling_mean(px[SPY], 50); upper = sma*1.03 (or 1.05); lower = sma*0.97 (or 0.95)
valid = sma.notna()
per mode:
  hyst:  pos = 1.0 where close > upper, 0.0 where close < lower; ffill (init 0); mask to valid
  revert:pos = 1.0 where close < lower, 0.0 where close > upper; ffill (init 0); mask to valid
  grad:  w = clip((close - lower)/(upper - lower), 0, 1); mask to valid
B[SPY] = w (from first valid day); B[BIL] = 1 - w
assert row sums == 1.0 (1e-10)
# Runner applies B.shift(1) for next-day execution.
```
