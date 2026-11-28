# Implementation Spec — Heikin-Ashi Marubozu-Reversal System

**File:** `strategy_heikinashi.py` (class `HeikinAshi`)
**Source:** je-suis-tm/quant-trading, "Heikin-Ashi backtest.py"
(https://github.com/je-suis-tm/quant-trading), 2018 — community
implementation of the Heikin-Ashi candlestick technique (Investopedia /
quantiacs.com "Intro to Algorithmic Trading with Heikin-Ashi").
**Replication status:** LABELED RECONSTRUCTION — faithful port of the
repo's signal rules to this framework (daily SPY, Convention-A close execution,
BIL cash leg). The original backtests 2015–2018 SPY with same-day
execution; **no published CAGR/Sharpe to validate against.**
**Spec scope:** both registry modes (`ha_maru3`, `ha_maru1`). The class is
self-loading for OHLC (via `ensure_cache`) but takes close prices from
the runner panel for returns.

## 1. Modes

| Mode | `max_pos` | Behavior |
|---|---|---|
| `ha_maru3` | 3 | Up to 3 concurrent unit positions (1/3 each); repeated long signals accumulate; exit clears all |
| `ha_maru1` | 1 | Single unit — all-in on first signal, no accumulation |

Both modes carry `tickers = {"equity": "SPY", "cash": "BIL"}`. (Note: the
registry entries have no `label` key, unlike most other strategies.)

## 2. Universe (exact tickers and roles)

- `equity` → SPY
- `cash` → BIL

OHLC for SPY is self-loaded: `data/turtle_etf_ohlc.parquet` via
`ensure_cache` (`DATA_SOURCES` parquet entry), sliced by
`taa_common.ohlc._ticker_ohlc_v2`. Daily gross returns use close prices
from the runner's price panel if provided, else
`data/taa_prices.csv` via `ensure_cache`. The weights index and the
returns index are intersected before `AlgoResult` is built (raises
`RuntimeError` on empty overlap).

## 3. Data inputs and point-in-time timing

- **OHLC:** daily Open/High/Low/Close for SPY from the local parquet
  cache (self-loaded, independent of the runner's price panel).
- **Returns:** daily adjusted closes for SPY + BIL.
- **Heikin-Ashi construction** (sequential by construction):
  - `HA close = (O + H + L + C) / 4`
  - `HA open[0] = O[0]`; `HA open[i] = (HA open[i−1] + HA close[i−1]) / 2`
  - `HA high = max(HA open, HA close, High)` — uses the **raw** High
    (not HA-transformed), matching the source repo exactly
  - `HA low = min(HA open, HA close, Low)` — raw Low likewise
- **Causal:** every signal at bar i uses HA values ≤ i only. The loop
  starts at i=1 (bar 0 only seeds the HA open).

## 4. Signal computation (per bar i)

Let `ho, hc, hh, hl` = HA open/close/high/low; `body[i] = |ho[i] − hc[i]|`.

**LONG trigger (all four must hold):**
1. `ho[i] > hc[i]` — bearish HA candle (open above close)
2. `ho[i] == hh[i]` — no upper wick beyond the HA open. Since
   `hh = max(ho, hc, High)`, this holds exactly when the day's raw High
   ≤ HA open (gap-down / open-at-high marubozu) — float equality is
   exact here because `hh` *is* `ho` when `ho` is the max
3. `body[i] > body[i−1]` — expanding body vs the prior bar
4. `ho[i−1] > hc[i−1]` — prior bar also bearish

**EXIT trigger (three conditions — no expansion requirement):**
1. `ho[i] < hc[i]` — bullish HA candle
2. `ho[i] == hl[i]` — no lower wick beyond the HA open (raw Low ≥ HA open)
3. `ho[i−1] < hc[i−1]` — prior bar also bullish

**Position state machine:**
- `cur` units held (integer, 0 ≤ cur ≤ max_pos).
- On long trigger with `cur < max_pos`: `cur += 1`.
- On exit trigger: `cur = 0` (clears all accumulated units).
- Weight in SPY at bar i: `w[i] = cur / max_pos` ∈ {0, 1/3, 2/3, 1} for
  `ha_maru3`; ∈ {0, 1} for `ha_maru1`. Cash leg = 1 − w.

Note the asymmetry: entry needs the expansion filter, exit does not —
exits are faster than entries. There is no stop-loss in the base rule;
the `max_pos` cap is the only brake.

## 5. Portfolio construction / position sizing

Unit-position accumulation: each unit = `1/max_pos` of the portfolio.
Counter-trend by design: buys into bearish marubozu capitulation prints,
flattens on bullish marubozu. Weights always sum to 1.0 (SPY + BIL).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Marubozu upper-wick test | exact float equality `ho[i] == hh[i]` (true iff raw High ≤ HA open) |
| Marubozu lower-wick test | exact float equality `ho[i] == hl[i]` (true iff raw Low ≥ HA open) |
| Body expansion | strict `body[i] > body[i−1]`; at equality → no trigger |
| Long at cap | signal ignored when `cur == max_pos` |
| Simultaneous long+exit | impossible by construction (long needs bearish bar, exit needs bullish bar) |

## 7. Warmup, validity, and start of track record

- `min_history_months=12` is declared but **not enforced anywhere in the
  signal code** — documentation-only. `_compute_weights` runs from the
  first OHLC row; the "warmup" filter `ok = B[equity].notna()` is a no-op
  (`w` is never NaN), so the track record starts at the first row of the
  OHLC cache with the strategy in cash until the first long trigger.
- The first bar only seeds the HA open (loop starts at i=1).
- Under the runner, the effective start is the intersection of the OHLC
  cache and the (default-trimmed) price panel.

## 8. Rebalance schedule and execution timing

- **Daily** signals; positions change only on trigger bars.
- **Convention A (fixed Oct 2026):** `B[t]` is the position **decided at
  close t**; the internal `w.shift(1)` was removed because the runner
  (and `Algo.compute_daily_returns()`) already applies the single
  execution shift. The standalone `main()` applies `B.shift(1)`
  explicitly (same-day execution would be a lookahead vs the original
  repo, which the docstring lists as a deliberate deviation — Convention-A
  close execution here).
- The source repo used same-day-close execution; this implementation
  uses Convention-A close execution (B[t] decided at close t; the
  runner's single shift applies it the next trading day; no lookahead).

## 9. Costs

No transaction costs, slippage, or fees modeled. Accumulation up to 3
units means entries can trade on consecutive trigger days — turnover
costs in live trading are not modeled.

## 10. Panel contract

`HeikinAshi` does **not** override `Algo.prepare_panel` — **default
contract** (runner trims to the common valid period). The class is
effectively self-sufficient: OHLC comes from its own cache and returns
from the panel/`taa_prices.csv`, intersected on shared dates. `run()`
ignores the runner's panel for signal purposes entirely (it is only used
for close returns). No pre-trim warmup concern — the HA recursion seeds
from the cache's first bar.

## 11. Reference results (for validation, not for fitting)

- No published figures from the source (original backtests 2015–2018
  SPY, same-day execution). Standalone validation CSV:
  `data/heikinashi_validation_20261012.csv` (written by `main()`).
- Expected character: clustered dip-buying into waterfall declines
  (2008, 2020, 2022) with exits lagging the turn; sits in cash through
  strong straight-up trends.
- Paper-map row 979 marks it `labeled-reconstruction`.

## 12. Known deviations from the source

1. **Convention-A close execution** (original: same-day close).
2. **BIL cash leg** (original: unspecified cash).
3. SPY only (original also SPY).
4. Vectorized where possible, but the signal loop is inherently
   sequential (kept faithful).
5. HA high/low use **raw** High/Low — matches the repo exactly
   (documented as a paper-unique item, not a deviation).

## 13. Pseudocode

```
INPUT: daily OHLC for SPY (self-loaded parquet cache); daily closes for SPY, BIL
ha_close = (O+H+L+C)/4
ha_open[0] = O[0];  ha_open[i] = (ha_open[i-1] + ha_close[i-1])/2
ha_high = max(ha_open, ha_close, High);  ha_low = min(ha_open, ha_close, Low)
cur = 0
for i in 1..n-1:
    body = |ha_open[i] - ha_close[i]|;  pbody = |ha_open[i-1] - ha_close[i-1]|
    long  = (ho[i] > hc[i]) and (ho[i] == hh[i]) and (body > pbody) and (ho[i-1] > hc[i-1])
    exit_ = (ho[i] < hc[i]) and (ho[i] == hl[i]) and (ho[i-1] < hc[i-1])
    if long and cur < max_pos:  cur += 1
    elif exit_:                 cur = 0
    w[i] = cur / max_pos
B[SPY] = w;  B[BIL] = 1 - w        # decision at close i (Convention A)
# runner applies the single T+1 execution shift
```
