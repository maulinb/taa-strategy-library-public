# Implementation Spec — Keltner Channel systems on SPY

**File:** `strategy_keltner.py` (class `KeltnerChannel`)
**Source:** fincell-xaviers/keltner-channels-indicator (GitHub, 2026)
(https://github.com/fincell-xaviers/keltner-channels-indicator) —
Chester Keltner's channel (EMA20 ± 2× ATR10): mean-reversion and
breakout variants.
**Replication status:** LABELED RECONSTRUCTION — faithful port of the
channel math and both signal philosophies to the library framework
with Convention-A close execution and a BIL cash leg. **No published
CAGR/Sharpe to validate against.**
**Spec scope:** the three registry modes of `KC_MODE_REGISTRY`.

## 1. Modes

| Mode | `ema` | `atr_mult` | `atr_len` | Rule |
|---|---|---|---|---|
| `kc_revert` | 20 | 2.0 | 10 | Mean-reversion: long SPY when close re-enters above the lower band (was below); exit to BIL when close re-enters below the upper band (was above) |
| `kc_breakout` | 20 | 2.0 | 10 | Breakout: long SPY on close above the upper band; exit to BIL on close below the lower band |
| `kc_mid` | 20 | 2.0 | 10 | Long SPY when close > channel midline (EMA20); else BIL |

All three share identical parameters (20, 2.0, 10); only the entry/
exit logic differs.

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (identical for all three modes):

| Role | Ticker |
|---|---|
| `equity` | SPY |
| `cash` | BIL |

OHLC data comes from `data/turtle_etf_ohlc.parquet` (SPY from
1993-01-29 → 2026-10-16, verified); closes for return accounting come
from `taa_prices.csv`. BIL before its 2007-05-30 inception earns 0%
via the `fillna(1.0)` gross-return convention (no explicit
pre-inception handling — the cash leg is simply flat before BIL
exists).

## 3. Data inputs and point-in-time timing

- **Channel inputs:** daily OHLC (High/Low/Close) from the parquet.
- **Channel math** (`_keltner`, all causal):
  - mid = EMA(20) of Close (`ewm(span=20, adjust=False)`);
  - TR = max(High−Low, |High−Close_prev|, |Low−Close_prev|);
  - ATR = EMA(10) of TR (`ewm(span=10, adjust=False)`);
  - upper = mid + 2.0×ATR; lower = mid − 2.0×ATR.
  - ATR-based bands (not std-dev): react to intraday range, not just
    close dispersion — wider in gap markets. EMA midline (not SMA):
    faster to adapt than Bollinger's SMA20.
- **Costs:** none modeled.
- **Execution:** Convention-A close — signals at close t, positions
  effective from the next trading day (runner shift).

## 4. Signal computation (per trading day t)

Let c = close, u/l = upper/lower band, m = midline.

**`kc_revert`** (re-entry, not touch — requires price to come back
inside, confirming the extreme is over): stateful loop.
- Enter long when `c[t−1] < l[t−1]` AND `c[t] ≥ l[t]`.
- Exit when `c[t−1] > u[t−1]` AND `c[t] ≤ u[t]`.

**`kc_breakout`:** stateful loop.
- Enter long when `c[t] > u[t]` (strict).
- Exit when `c[t] < l[t]` (strict).

**`kc_mid`:** vectorized. Long when `c[t] > m[t]` (strict); else BIL.

Rows where the midline is NaN (only possible with NaN closes) are set
to NaN weight and the frame is trimmed to start at the first valid
row — in practice the ewm never emits NaN on clean data, so the track
record starts at the first parquet row (1993-01-29).

## 5. Portfolio construction

- Binary: 100% SPY or 100% BIL. `B[cash] = 1.0 − B[equity]`.
- The revert/breakout modes are stateful (position persists until the
  opposite trigger); `kc_mid` is stateless per-day.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Revert entry | Strict `c[t−1] < l[t−1]` and `c[t] ≥ l[t]` (touching the band from inside does NOT enter) |
| Revert exit | Strict `c[t−1] > u[t−1]` and `c[t] ≤ u[t]` |
| Breakout entry/exit | Strict `>` / `<` (exact band touch = no trade) |
| Mid | Strict `c > m` |
| Oct 2026 timing fix | The old internal `w.shift(1)` was removed — the runner already applies the single execution shift `B.shift(1)`, so the extra shift had delayed every daily signal by one day. B[t] is now the position decided at close t. |

## 7. Warmup, validity, and start of track record

- No hard warmup: the EMAs (`adjust=False`) are defined from the first
  bar (early values are the standard ewm burn-in, not NaN).
- Effective start: first row of the OHLC parquet (1993-01-29). Empty
  weights → `RuntimeError` (fail loudly).

## 8. Panel contract

**De facto SELF-LOADING (flag not set — reviewer note below).**
`KeltnerChannel.run()` ignores its `S` argument entirely and calls
`run_daily_direct(None)`, which loads the OHLC parquet and
`taa_prices.csv` from `ensure_cache`. The runner's `prepare_panel`
still fires on the per-mode `[SPY, BIL]` panel, but its output is
discarded — the backtest always runs on the full self-loaded files
(1993-01-29 → present), so the BIL-inception trim that a default
contract would impose never happens, and the pre-2007 cash leg earns
0% via `fillna(1.0)`. **Reviewer: setting `SELF_LOADING=True` would
make the contract explicit and skip the pointless panel prep; behavior
is already equivalent.**

## 9. Rebalance schedule and execution timing

- **Frequency:** daily. Position re-evaluated every trading day;
  changes only on triggers.
- **Signal → execution:** Convention A — B[t] = position decided at
  close t; the runner's `B.shift(1)` puts it on from the next trading
  day (effective from the next trading day, per the source's spirit). No lookahead:
  all inputs (including `c[t−1]` comparisons) use closes through t.

## 10. Worked example

`kc_revert`. Day t−1: close 578.3, lower band 579.1 → close below the
band. Day t: close 581.0, lower band 579.4 → close re-enters above the
band → ENTER long at the close of t (position held from t+1). The
position persists until a day s where close[s−1] > upper[s−1] and
close[s] ≤ upper[s] → exit at close s.

## 11. Reference results (for validation, not for fitting)

LABELED RECONSTRUCTION — no published figures exist. Measured
(`data/keltner_validation_20261012.csv`, written by `main()`):

- `kc_revert`: **3.57% CAGR / 0.252 Sharpe / −58.93% MaxDD** —
  catches falling knives; the ATR bands ride downtrends and re-entry
  signals come too early in cascades. Worst of the three.
- `kc_breakout`: **5.36% / 0.496 / −29.11%** — respectable breakout
  system; halves buy-and-hold drawdown.
- `kc_mid`: **4.08% / 0.383 / −40.97%** — EMA20 cross is
  whipsaw-prone; the bands add little over a plain MA system.

## 12. Known deviations from the paper / write-up

1. **Convention-A close execution** (signals at close t, positions
   effective from the next trading day) — our convention; the source
   repo's execution is not precisely specified.
2. **BIL cash leg** (the source is an indicator repo, not a
   strategy with a defined cash asset).
3. **SPY only** (single-asset port).
4. Standard (20, 2.0, 10) parameters per the source.

## 13. Pseudocode

```
INPUT: SPY OHLC from turtle_etf_ohlc.parquet (1993-01-29 ->); SPY/BIL closes from taa_prices.csv
       # runner panel IGNORED (de facto self-loading)
mid = EMA20(Close); TR = max(H-L, |H-C_prev|, |L-C_prev|); ATR = EMA10(TR)
upper = mid + 2.0*ATR; lower = mid - 2.0*ATR
for each trading day t:
    kc_revert:   enter if c[t-1] < l[t-1] and c[t] >= l[t]
                 exit  if c[t-1] > u[t-1] and c[t] <= u[t]     # stateful
    kc_breakout: enter if c[t] > u[t]; exit if c[t] < l[t]     # stateful
    kc_mid:      long if c[t] > mid[t]                         # stateless
    w = 100% SPY if long else 100% BIL
    emit w as decision weights for t   # Convention A; runner shifts +1
```
