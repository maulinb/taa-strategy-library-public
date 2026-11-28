# Implementation Spec — Donchian Channel / Turtle Trading System (SPY)

**File:** `strategy_donchian.py` (class `DonchianTurtle`)
**Source:** Turtle Trading rules — Richard Dennis / William Eckhardt
(1980s), documented in Curtis Faith, *Way of the Turtle* (McGraw-Hill,
2007). No URL (book).
**Replication status:** labeled reconstruction. Validation vs published
Turtle figures is NOT yet done (status corrected Oct 12, 2026).
**Spec scope:** the `DonchianTurtle` implementation and its 5 registry
modes. (Deliberately separate from `strategy_donchian_ma.py`, which is
the multi-asset equal-weight breakout variant.)

## 1. Modes

| Mode | System | Entry / Exit | Direction | Skip rule |
|---|---|---|---|---|
| `turtle_s1` | System 1 | 20-day breakout entry / 10-day breakout exit | Long/flat | Yes |
| `turtle_s2` | System 2 | 55-day breakout entry / 20-day breakout exit | Long/flat | No |
| `turtle_s1_ls` | System 1 | 20-day / 10-day | Long/short | Yes |
| `turtle_s2_ls` | System 2 | 55-day / 20-day | Long/short | No |
| `donchian_channel_regime` | — (not a Turtle rule) | 55-day channel position | Long-only, 0–100% | n/a |

All four Turtle modes share the N-based sizing, 2N stops, and pyramiding;
the regime mode is a separate channel-position filter included for
comparison. Parameters per mode:

| Mode | `system` | `long_short` |
|---|---|---|
| `turtle_s1` | 1 | False |
| `turtle_s2` | 2 | False |
| `turtle_s1_ls` | 1 | True |
| `turtle_s2_ls` | 2 | True |
| `donchian_channel_regime` | 0 | False |

## 2. Universe (exact tickers and roles)

**Risky (traded):** `SPY`. **Cash (safe remainder):** `BIL`.
Per-mode registry entries reference the shared `_TICKERS`
`{"risky": "SPY", "cash": "BIL"}`; the strategy logic reads tickers from
`self.config["tickers"]`, never from literals. There is no
`required_tickers()` override — the runner discovers `["BIL", "SPY"]` from
`DATA_SOURCES["yahoo"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of SPY and BIL from the runner's panel
  (Yahoo, `auto_adjust=True` semantics).
- **OHLC (Turtle modes):** daily Open/High/Low/Close for SPY from
  `data/donchian_ohlc_SPY.csv` — a local disk cache, downloaded ONCE via
  yfinance (from 1990-01-01) and re-read on subsequent runs; re-downloaded
  only if the cache is missing or does not cover `[X.index[0],
  X.index[-1]]`. A failed download raises loudly (2026-10-13 audit fix:
  the old per-run `yf.download` was slow, non-reproducible, and fatal
  offline).
- High/Low are reindexed to the runner panel's index and forward-filled;
  `close` is the panel's SPY column.
- **Signal calendar:** daily. Breakout channels use the PRIOR N days only
  (`shift(1)` — today's bar is not in today's channel). Position weights
  are shifted by one day before return (`pos_weight.shift(1)`), so a
  signal computed from close t is effective from t+1 (no lookahead).

## 4. Signal computation (per trading day t, Turtle modes)

Constants: `RISK_PCT = 0.01` (1% equity risk per unit at 1N),
`STOP_N = 2.0`, `PYRAMID_STEP = 0.5`, `MAX_UNITS = 4`.

**N (volatility):** 20-day exponential moving average (adjust=False) of the
True Range, `TR = max(H−L, |H−C_prev|, |L−C_prev|)`.

**Channels:** entry channel = rolling max/min of High/Low over
`entry_n` (20 for S1, 55 for S2); exit channel = rolling max/min over
`exit_n` (10 for S1, 20 for S2).

**State machine** (state carried day to day; `units` signed unit count,
`entry_px` first-unit entry price, `stop_px` current stop):

1. **Exits/stops (open position):** a long is stopped if `px ≤ stop_px`
   (short: `px ≥ stop_px`); a long breaks out-down if `px < lo_exit.shift(1)`
   (short: `px > hi_exit.shift(1)`). On exit, for System 1 the trade P&L
   `(px − entry_px) × direction` sets `last_s1_profitable`.
2. **Pyramiding:** if in a position and price has moved
   `|units| × 0.5 × N` from the entry price in the position's favor and
   `|units| < 4`, add one unit (`units += direction`). After the first add
   (`|units| == 2`) the stop is ratcheted to breakeven (`stop_px =
   entry_px`).
3. **Entries (flat):** long if `close > hi_entry.shift(1)`; short if
   `close < lo_entry.shift(1)` (shorts only in `long_short` modes).
   **System 1 skip rule:** an entry is skipped if the last completed S1
   breakout was profitable (`last_s1_profitable`); skipped breakouts are
   shadow-tracked (see §7) until the shadow trade resolves.
4. **Units → weight:** `w = units × 0.01 × px / N`, clipped to `[0, 1]`
   (long/flat) or `[-1, 1]` (long/short). Futures leverage is NOT used —
   capped at 100% per side (ETF adaptation A2).

**Regime mode** (`system == 0`, NOT a Turtle rule): channel position
`pct = (close − lo55) / (hi55 − lo55)`, clipped to [0,1], shifted 1 day.
`w_spy = 0.5` default; `1.0` if `pct > 0.8`; `0.0` if `pct < 0.2`;
NaN → 0.5.

## 5. Portfolio construction (per day t)

- **Turtle modes:** `B[SPY] = w_spy` (the shifted unit weight);
  `B[BIL] = (1 − |w_spy|)` clipped at 0 — the uninvested remainder sits
  in T-bills. Weights are signal-date weights (Convention A); the runner
  applies the one-day execution lag.
- **Regime mode:** same construction with the regime `w_spy`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Breakout comparison | Strict: long iff `close >` prior channel high; short iff `close <` prior channel low. Equality = no trigger |
| Stop comparison | Long stopped iff `px ≤ stop_px`; short iff `px ≥ stop_px` (touch = stopped) |
| Pyramid add level | Add iff price moved at least `|units| × 0.5 × N` from entry in the favorable direction |
| NaN px or N ≤ 0 | Hold the prior day's weight (no forced exit) |
| S1 profitable-trade flag | Strictly `pnl > 0` counts as profitable (zero P&L does not block the next entry) |

## 7. System 1 skip rule and shadow tracking

- The last completed S1 breakout's P&L gates the next entry: if it was
  profitable, the next breakout signal is skipped (both long and short
  signals in `long_short` modes).
- A skipped breakout is shadow-tracked as a paper trade (`shadow_entry`,
  `shadow_dir`): it resolves when the shadow trade hits the opposite
  breakout exit or a 2N adverse move, at which point
  `last_s1_profitable = (shadow P&L > 0)`.
- Taking a real entry clears the shadow state and resets
  `last_s1_profitable = False`.
- System 2 has no skip rule.

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative:** the 55-day entry channel, 20-day exit
  channel, and 20-day TR-EMA are all computed on the panel as handed to
  `weights()`. At the panel's start they are NaN and comparisons are
  False, so the strategy sits flat until the channels form (~55 trading
  days for S2, ~20 for S1). OHLC history is loaded only for the handed
  panel's span.
- The track record therefore starts at the first handed date (positions
  begin only once channels are computable).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  **full untrimmed panel** (untrimmed across its declared tickers) so the
  55/20-day channels and the 20-day TR-EMA warm up on real history.
  Per pretrim_analysis.md bucket (b): a 55-day rolling lookback is
  present AND pre-trim history exists (SPY back to 1993; the trim is
  driven by BIL starting 2007-05-30) — the default trim destroys the
  warmup and delays the first valid signal by up to 55 trading days,
  changing early signals that reach into the trimmed region.
  **Code follow-up pending:** no `prepare_panel` override exists; the
  code currently implements default behavior (computes on the handed
  trimmed panel, and `_load_ohlc_cached` sizes the OHLC cache to the
  handed span). Do NOT change results until the override lands.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. Positions are re-evaluated every trading
  day from that day's close; pyramiding/stops can add or exit units on any
  day.
- **Signal → execution:** the state decided from close t's data takes
  effect from t+1 (`weights()` returns signal-date weights per
  Convention A; the runner applies the single execution lag). Fills are
  assumed at the close (ETF adaptation A1); there is no intraday modeling.
  (Before fix #228, Nov 19 2026, an inner `.shift(1)` on both weights
  paths stacked a second lag, so positions took effect at t+2.)
- **Between signals:** n/a (daily).
- **Costs:** none modeled (no commissions, no slippage, no borrow costs
  on the short leg).

## 10. Worked example

System 2 long/flat, SPY at $600, N (20-day TR-EMA) = $9, flat, no skip
flag. The 55-day prior high is $595.

- Day t: close $601 > $595 → breakout. Enter 1 unit at $601; stop =
  $601 − 2×$9 = $583. Weight = 1 × 0.01 × 601/9 = 0.668 → 66.8% SPY,
  33.2% BIL, effective t+1.
- Day t+5: close $606.5 ≥ 601 + 1×0.5×9 = $605.5 → add unit (now 2),
  stop ratcheted to breakeven $601. Weight = 2 × 0.01 × 606.5/9 = 1.348
  → clipped to 1.0 (no leverage).
- Later: close breaks below the prior 20-day low → exit to flat.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `turtle_s1`: **4.78% CAGR / 0.70 Sharpe / −10.42% MaxDD**
  (2007-05-30 → 2026-10-16).
- `turtle_s2`: **4.32% CAGR / 0.58 Sharpe / −12.72% MaxDD**
  (2007-05-30 → 2026-10-16).
- `turtle_s1_ls`: **−0.02% CAGR / −0.00 Sharpe / −21.88% MaxDD**
  (2007-05-30 → 2026-10-16).
- `turtle_s2_ls`: **1.10% CAGR / 0.12 Sharpe / −20.52% MaxDD**
  (2007-05-30 → 2026-10-16).
- `donchian_channel_regime`: **7.92% CAGR / 0.74 Sharpe / −23.04% MaxDD**
  (2007-05-30 → 2026-10-16).

The start date (2007-05-30) is the first all-valid date of BIL+SPY
(the runner's default pre-trim). Not yet validated against published
Turtle figures (labeled reconstruction).

### Post-fix #228 (Nov 19, 2026 runner trial, data through 2026-11-10)

Fix #228 removed the inner `.shift(1)` double execution lag from both
weights paths. Before → after on the identical harness (the trial's own
before figures differ slightly from the Oct 17 run above by data vintage):

- `turtle_s1`: 4.88% / 0.72 / −10.42% → **4.14% / 0.63 / −12.76%**
- `turtle_s2`: 4.32% / 0.59 / −12.72% → **3.53% / 0.49 / −17.84%**
- `turtle_s1_ls`: 0.11% / 0.01 / −19.93% → **−0.60% / −0.07 / −25.58%**
- `turtle_s2_ls`: 1.08% / 0.12 / −20.41% → **0.39% / 0.04 / −23.97%**
- `donchian_channel_regime`: 7.87% / 0.73 / −23.04% → **5.64% / 0.53 / −31.13%**

Every mode falls. That is the honest direction: the accidental extra day
was acting as a confirmation filter. Per the paper-vs-code rule the code
must match the spec (signal-date weights + single runner lag), and the
lower numbers are the accepted cost — the same principle as the smad
determinism fix.

## 12. Known deviations from the source

1. **ETF adaptation (A1):** breakout signals use close vs the prior
   channel; fills assumed at close t+1. No futures, no contract sizing.
2. **No leverage (A2):** weight capped at 1.0 per side; the Turtles used
   futures leverage.
3. **`donchian_channel_regime` (A3):** NOT a Turtle rule — a
   channel-position regime filter included for comparison.
4. **OHLC source:** local cache (`data/donchian_ohlc_SPY.csv`) instead of
   a live download per run; Yahoo revisions can silently change history.

## 13. Pseudocode

```
INPUT: daily panel X (SPY, BIL closes); OHLC cache for SPY
N  = EMA20(TrueRange)                                    # 20d EMA, adjust=False
hiE, loE = rolling max/min of High/Low over entry_n      # 20 (S1) / 55 (S2)
hiX, loX = rolling max/min of High/Low over exit_n       # 10 (S1) / 20 (S2)
state: units=0, entry_px=NaN, stop_px=NaN, last_s1_profitable=False,
       shadow_dir=0, shadow_entry=NaN
for each day t in X.index (chronological):
    if units != 0:
        if stopped (2N) or breakout-exit vs shifted exit channel:
            if S1: last_s1_profitable = (exit_px - entry_px)*dir > 0
            units = 0
        elif price moved |units|*0.5*N favorably and |units| < 4:
            units += dir; if |units| == 2: stop_px = entry_px   # breakeven
    if units == 0:
        resolve shadow trade if pending (opposite breakout or 2N adverse)
        le = close > hiE.shift(1); se = close < loE.shift(1)
        if le and not (S1 and last_s1_profitable): enter long, stop = px - 2N
        elif se and long_short and not (S1 and last_s1_profitable): enter short
        elif S1 and (le or se): shadow-track the skipped breakout
    w = clip(units * 0.01 * px / N, 0..1 or -1..1)
    B[SPY] = w.shift(1);  B[BIL] = 1 - |w|
    # regime mode: pct = (close-lo55)/(hi55-lo55) shifted 1 day;
    #              w_spy = 1.0 if pct>0.8 else 0.0 if pct<0.2 else 0.5
```
