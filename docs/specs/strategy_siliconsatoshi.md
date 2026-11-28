# Implementation Spec — Silicon vs. Satoshi (Donchian Rotation, QQQ/BTC)

**File:** `strategy_siliconsatoshi.py` (class `SiliconSatoshi`)
**Source:** Cyril Dujava (Quantpedia), "Silicon vs. Satoshi: Tactical Asset
Rotation Between NASDAQ-100 and Bitcoin" (2 July 2026);
https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/;
saved PDF snapshot at `docs/literature/web/siliconsatoshi-quantpedia/paper-page.pdf`
(captured 2026-10-17).
**Replication status:** labeled reconstruction of a practitioner research
note (not a peer-reviewed paper); implemented from the public rules as
stated in the article.
**Spec scope:** all 7 modes of `SILICON_SATOSHI_MODE_REGISTRY`.

## 1. Modes

| Mode | Variant | Lookback(s) |
|---|---|---|
| `ss_a_w20` | A (QQQ priority) | 20-day Donchian |
| `ss_a_w10` | A | 10-day |
| `ss_a_w30` | A | 30-day |
| `ss_a_ens1030` | A | 10/20/30-day signal-average ensemble (the paper's recommended diversification across horizons) |
| `ss_b_w05` | B (BTC priority) | 5-day |
| `ss_b_w25` | B | 25-day |
| `ss_b_ens1030` | B | 10/20/30-day ensemble |

Variant A: QQQ > BTC > cash. Variant B: BTC > QQQ > cash.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Leg |
|---|---|---|
| `equity` | QQQ | "silicon" — Nasdaq-100 leg |
| `crypto` | BTC-USD | "satoshi" — Bitcoin leg |
| `cash` | CASH | fallback state — the implicit remainder, earns **0%** (matching the paper's 0% risk-free assumption) |

**Note:** `CASH` is not a tradable ticker; it is the implied uninvested
remainder (B only carries the QQQ and BTC columns). `required_tickers()`
returns `[QQQ, BTC-USD]` only.

## 3. Data inputs and point-in-time timing

- **Prices:** daily QQQ and BTC-USD closes from Yahoo Finance.
- **Deviations D1–D2:** the paper uses Bitfinex hourly BTC resampled to daily
  bars (we use Yahoo daily closes); the paper's backtest keeps BTC's weekend
  bars, but the library runner uses a weekday-only calendar, so weekend
  breakouts/resolution are missed.
- **No transaction costs** (D4; the paper also reports gross of costs).

## 4. Signal computation (per date t)

For each lookback w: breakout indicator
`bo_t(w) = 1 iff close_t > max(close_{t−w} … close_{t−1})` — **strict**:
a close exactly equal to the channel high is NOT a breakout.

- **Variant A:** `in_QQQ = bo_QQQ`; `in_BTC = (~bo_QQQ) & bo_BTC`; else cash.
- **Variant B:** `in_BTC = bo_BTC`; `in_QQQ = (~bo_BTC) & bo_QQQ`; else cash.
- **Ensembles:** the per-lookback target allocations are averaged
  (fractional positions allowed), matching the paper's "averaging signals
  from the 10, 20, and 30-day variants".

Weights are never emitted before the signal is defined for all lookbacks
(each leg needs w+1 valid observations per lookback).

## 5. Execution timing

**Convention A:** the signal computed on date t's close is a decision for
t; the runner applies weights with a 1-day shift, so positions take effect
at t+1 (no lookahead).

## 6. Warmup

`min_history_days = max(lookbacks) + 10` (e.g. 40 for the 30-day modes).
Plus the per-lookback full-window requirement in §4.

## 7. Panel contract

**Runner default panel (no `prepare_panel` override).** `run()` reads QQQ
and BTC-USD from the supplied price frame (raises if either is missing),
dedupes the index, forward-fills, and computes. No self-loading.

## 8. Reference results (for validation, not for fitting)

**No own measured numbers are recorded in the docstring** — validation
pointers are the paper map (`data/paper_algorithm_map.csv`) and the full
library run. Re-run before quoting own results.

Published figures from the article (2019–2025 window; these are the
**paper's** numbers, not ours):

- Variant A 20-day: 39.5% CAGR / 1.68 Sharpe / −17.6% MaxDD.
- Variant B 5-day: 47.06% CAGR / 1.422 Sharpe / −23.94% MaxDD (worst
  published drawdown; mechanism: simultaneous breakdown of both legs forces
  cash only AFTER both channels fail; re-entry whipsaws on failed
  breakouts).
- Variant B 25-day: 34.48% CAGR / 1.302 Sharpe / −17.98% MaxDD (best
  drawdown).
- Benchmark context (2019–2025): 50/50 QQQ/BTC −59.03%; 100% BTC −76.63%;
  100% QQQ −35.62%.

## 9. Known deviations / ambiguity flags

1. **Lookback-set mismatch:** the module docstring header says "lookbacks
   5/10/15/20/25/30/40/50 days", but the registry implements only
   5, 10, 20, 25, 30 (plus the 10/20/30 ensembles). Follow the CODE
   (the registry) in case of conflict; the docstring list is aspirational.
2. Yahoo BTC-USD daily closes instead of Bitfinex hourly bars (D1).
3. Weekday-only calendar misses weekend BTC breakouts (D2).
4. Cash earns 0% (D3, matches the paper); no transaction costs (D4).
5. `CASH` is the implied remainder, not a ticker column — backtest code
   must account for it as 1 − invested.

## 10. Pseudocode

```
INPUT: daily QQQ, BTC-USD closes (runner panel)
for each lookback w:
    bo_eq[t]  = close_t(QQQ) > max(close_{t-w}..close_{t-1}(QQQ))
    bo_cr[t]  = close_t(BTC) > max(close_{t-w}..close_{t-1}(BTC))
    if variant A: in_eq = bo_eq;        in_cr = (~bo_eq) & bo_cr
    if variant B: in_cr = bo_cr;        in_eq = (~bo_cr) & bo_eq
w_eq = mean(in_eq over lookbacks); w_cr = mean(in_cr over lookbacks)
# cash = 1 - w_eq - w_cr (implicit, earns 0%)
# Runner B.shift(1): positions take effect t+1.
```
