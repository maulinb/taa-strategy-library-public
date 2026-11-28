# Implementation Spec — Raschke Holy Grail Pullback Setup

**File:** `strategy_holygrail.py` (class `HolyGrail`)
**Source:** Linda Bradford Raschke & Larry Connors, *Street Smarts: High
Probability Short-Term Trading Strategies* (M. Gordon Publishing,
1995), chapter "The Holy Grail"; rules summarized at
tradersmastermind.com/linda-raschke-trading-strategy.
**Replication status:** RULE ADAPTATION (the book's intraday buy-stop
trigger is adapted to daily next-open entry; the ADX<20 exhaustion exit
is added from the TradingView community implementation — all disclosed
in the code). Raschke never published aggregate backtest figures, so
there is no published number to replicate; the honest test is
trade-level expectancy.
**Spec scope:** the `HolyGrail` class and its 2 registry modes.

## 1. Modes

| Mode | Direction | Rule |
|---|---|---|
| `holygrail_long` | Long-only | ADX(14) > 30 and rising, close > 20 EMA (uptrend); first pullback touching the 20 EMA → long at next open. Exit: close < 20 EMA or ADX < 20. |
| `holygrail_longshort` | Long + mirror short | Adds the short: ADX(14) > 30 and rising, close < 20 EMA; rally touching the 20 EMA → short at next open. Cover: close > 20 EMA or ADX < 20. |

Both modes: `tickers = {"risky": "SPY", "cash": "RF"}` (`"RF"` = French
daily risk-free series; see §3).

## 2. Universe (exact tickers and roles)

- `risky`: **SPY** — the only traded instrument (the setup was designed
  for individual stocks/futures; SPY is our adaptation).
- `cash`: **"RF"** — the French data library daily risk-free rate
  series. Cash earns `1 + rf` each day. The strategy is otherwise
  all-or-nothing: position +1 (long-only) or ±1 (long/short mode), cash
  = `1 − |pos|`.

## 3. Data inputs and point-in-time timing

- **OHLC:** SPY daily bars from the self-loaded
  `data/turtle_etf_ohlc.parquet` (via `ensure_cache`). `run()` ignores
  its argument entirely (`run(S)` → `run_daily_direct()`, which loads
  the parquet when called with `ohlc=None`) — the strategy is
  **functionally self-loading** (the class does not set `SELF_LOADING =
  True`, but the runner's panel never reaches the engine). When
  `run_daily_direct(prices_daily)` is given closes, synthetic OHLC is
  built via `taa_common.ohlc._ohlc_from_closes`.
- **Cash leg:** French daily RF series
  (`data/french_rf_daily.parquet` via
  `taa_common.loaders.read_french_rf(..., "RF")`), reindexed to the SPY
  index, NaN → 0.0.
- **Signal calendar:** daily — this is a daily-bar system, not a
  month-end system.
- **Panel contract (Oct 18, 2026):** effectively **self-loaded** — the
  runner's `prepare_panel` trim has no effect on this strategy's data
  path. Track-record start is set by indicator warmup (§7).

## 4. Signal computation (per daily bar d)

Constants: `ADX_N = 14`, `ADX_THRESH = 30`, `ADX_EXIT = 20`, `EMA_N = 20`.

**Step 1 — ADX (Wilder's):** `+DM/-DM` from high/low diffs, true range
as the max of the three standard components; all smoothings are
`ewm(alpha = 1/14, adjust=False)`; ADX = Wilder-smoothed DX. All series
aligned to the input index (fully causal — only current and past bars).

**Step 2 — ADX gate:** `adx_ok(d)` iff `ADX(d) > 30` **and** ADX was
rising on at least one of the last 5 bars (`adx > adx.shift(1)` OR'd
over k=1..5). Rationale (code comment): requiring ADX to rise on the
exact touch bar is too strict because ADX naturally falls during
pullbacks — Raschke notes this explicitly. The rising-within-5-bars
condition is an implementation choice.

**Step 3 — trend and touch:**
- `uptrend(d)`: close > 20-EMA (EMA: `ewm(span=20, adjust=False)` on closes).
- `touch_dn(d)`: low ≤ EMA (price pulled back down to the MA).
- `touch_up(d)`: high ≥ EMA (price rallied up to the MA).
- **First pullback only:** `first_dn(d)` = `touch_dn(d)` AND prior bar
  did not touch (`~touch_dn.shift(1)`); likewise `first_up(d)`. This
  prevents repeated entries on every touch in a sideways grind along
  the MA.
- `long_entry(d)` = `adx_ok & uptrend & first_dn`;
  `short_entry(d)` = `adx_ok & dntrend & first_up` (long/short mode only).
- `long_exit(d)` = `(close < EMA) | (ADX < 20)`;
  `short_exit(d)` = `(close > EMA) | (ADX < 20)`.

## 5. Portfolio construction (state machine, next-open execution)

- Entry signal on day d → position from the **open of d+1**
  (`pos.iloc[i+1] = cur`); exit signal on day d → flat from open d+1.
  The machine is binary: 0 → ±1 on entry, back to 0 on exit; while in a
  position, opposite-direction entries are not taken (checked only from
  flat).
- **Price relatives:** close-to-close baseline, except on entry days
  (0 → ±1), where the **open-to-close** return is used — the overnight
  gap from the signal close to the entry open is NOT earned.
- **Convention-A alignment (Oct 2026 fix):** the state machine builds
  "position held during day t"; `B` is then `B.shift(-1)` so that B[t]
  = position decided at close t. The runner's `B.shift(1)` then pairs
  each position with the correct day's return (entry at open t+1 earns
  day t+1, matching the open-to-close construction). Without this, every
  trade was credited one day late.
- Cash column = `1 − |pos|`; the RF leg earns `1 + rf`.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Entry vs exit on the same bar | Entries are only evaluated from flat; in a position only the exit leg is checked — no same-bar flip |
| ADX rising | Rising on ≥1 of last 5 bars (OR over k=1..5) |
| First-touch | Prior-bar non-touch required (strict) |
| Entry trigger | Next open (adaptation of the book's buy-stop above the touch bar's high) |
| Entry-day return | Open-to-close (gap not earned); continuation days close-to-close |

## 7. Warmup, validity, and start of track record

- Warmup is indicator-driven: EMA(20), ADX(14) (several Wilder smoothings),
  and the 5-bar rising lookback need ~30–40 daily bars. Rows with NaN
  cloud/indicator values are trimmed (`B` starts at the first row with a
  valid equity weight); the pre-valid period is NaN, not zero.
- `res.n_trades` records the trade count (18 long setups in 33 years on
  SPY — the strategy is invested only ~2% of days).

## 8. Rebalance schedule and execution timing

- **Event-driven, not calendar:** positions change only on Holy Grail
  setups / exits. No scheduled rebalance.
- **Signal → execution:** signal at close d → position from **open d+1**;
  B is Convention-A shifted so the runner's T+1 shift credits correctly.
  No lookahead.

## 9. Costs

- **None modeled.** ~18 trades in 33 years make costs immaterial to the
  long mode; the long/short mode trades more but is still sparse.

## 10. Reference results (for validation, not for fitting)

Per the paper map / docstring (SPY 1993 → 2026, next-open execution,
exit-day gap credited Nov 2026):

- `holygrail_long`: **2.68% CAGR / 1.65 Sharpe / −3.79% MaxDD** — but
  only 18 trades in 33 years (2.0% of days invested). The ADX > 30
  filter almost never fires on the index.
- `holygrail_longshort`: **1.76% / 0.49 / −13.42%** — the short leg
  loses to the market's upward drift and sharp bear-market rallies.

Key structural finding (docstring): the Holy Grail is a stock/futures
setup, not an index-timing setup — SPY's trends are too smooth to push
14-day ADX above 30 often. (Docstring DRAWDOWN ANATOMY quotes
−3.79% for the long mode with peak 1996-02-22; consistent.)

## 11. Known deviations from the source

1. **Entry:** next-open instead of the book's intraday buy-stop above
   the touch bar's high (no intraday data). Slightly worse fill when the
   open gaps above the trigger, slightly better when it doesn't.
2. **First-pullback enforcement** via the prior-bar touch check (ours).
3. **SPY** instead of the stocks/futures Raschke traded.
4. **ADX < 20 exhaustion exit** added (from the TradingView community
   implementation; Raschke used discretion/trailing stops).
5. **Entry-day open-to-close returns** (overnight gap not earned);
   **last-holding-day open-to-next-open returns** (the exit-day
   overnight gap IS credited — the position is exited at the next
   open, so it earns the gap; fixed Nov 2026, previously dropped).
   The exit-day credit is the exact mirror of the entry-day
   treatment. On a 1-day hold the open-to-next-open return applies
   (entered at open d, exited at open d+1).
6. Cash earns the French daily RF rate (a modeling choice; the book is
   silent on cash).

## 12. Pseudocode

```
INPUT: SPY daily OHLC (self-loaded parquet), French daily RF series
compute Wilder ADX(14), EMA20
for each bar d (in order):
    adx_ok = (ADX(d) > 30) and (ADX rising on ≥1 of last 5 bars)
    uptrend = close(d) > EMA20(d);  dntrend = close(d) < EMA20(d)
    first_dn = (low(d) ≤ EMA20(d)) and not (low(d-1) ≤ EMA20(d-1))
    first_up = (high(d) ≥ EMA20(d)) and not (high(d-1) ≥ EMA20(d-1))
    entries/exits per §4
state machine: signal(d) → position from open(d+1); binary 0/±1
X[risky]: close-to-close, except entry days use open-to-close and
last holding days use open-to-next-open (exit-day gap credited,
Nov 2026 fix)
X[cash] = 1 + rf
B[risky] = pos; B[cash] = 1 − |pos|;  B = B.shift(-1)   # Convention A (Oct 2026 fix)
# runner applies B.shift(1); each position earns the correct day
```
