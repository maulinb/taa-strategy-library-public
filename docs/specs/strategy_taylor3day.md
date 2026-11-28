# Implementation Spec — George Douglass Taylor Three-Day Trading Cycle

**File:** `strategy_taylor3day.py` (class `Taylor3Day`)
**Source:** George Douglass Taylor, "The Taylor Trading Technique"
(1950), the "Book Method" 3-day cycle; method summaries:
SMB Training (https://www.smbtraining.com/blog/the-taylor-rhythm),
tradersmastermind.com, and Linda Raschke's slide deck on the method.
**Replication status:** labeled reconstruction. Taylor's book is
discretionary tape-reading, not a mechanical system, and there is no
published backtest to replicate. The file implements the mechanical
core of the 3-day cycle (Buy Day / Sell Day / Sell Short Day) as
described by Raschke and others, on SPY with 1-day holds.
**Spec scope:** both registry modes (`taylor_long`, `taylor_longshort`).

## 1. Modes

| Mode | `long_short` | Description |
|---|---|---|
| `taylor_long` | False | Buy-Day longs only (long at open after a 3-day decline, exit at next open); flat otherwise |
| `taylor_longshort` | True | Full cycle: Buy-Day longs + Sell-Short-Day shorts (short after a Buy Day whose close rallied above the trigger day's close) |

Mode parameters are in `TAYLOR_MODE_REGISTRY` (per-mode `tickers`,
`long_short`, label, citation).

## 2. Universe (exact tickers and roles)

**Roles** (per-algorithm, declared in the registry):
`{"risky": "SPY", "cash": "RF"}`.

- **Risky leg:** `SPY`.
- **Cash leg:** `RF` — this is the **French daily risk-free rate
  series** (`french_rf_daily.parquet`, column `RF`), NOT a traded
  ticker. The `B` frame's second column is literally named `"RF"`;
  `X["RF"] = 1 + rf` (see §11 note 2).

## 3. Data inputs and point-in-time timing

- **SPY OHLC:** `turtle_etf_ohlc.parquet` via `data.ensure_cache`
  (MultiIndex columns `(ticker, field)`; uses `Close` and `Open`),
  self-loaded in `_load_ohlc()` (cached in-process).
- **Risk-free rate:** `french_rf_daily.parquet` via
  `taa_common.loaders.read_french_rf` (column `RF`), reindexed to the
  SPY index, NaN → 0.
- `DATA_SOURCES` declares `yahoo: ["SPY"]` and
  `parquet: ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"]`;
  the price data actually used is the self-loaded parquet.

## 4. Signal computation (daily state machine on SPY)

`DECLINE_N = 3`. Let `cl[t]` be the close on trading day t.

- **Buy Day trigger** (known at close t): `cl[t] < cl[t−3]`
  (a 3-day decline).
- The position state machine scans the index; when the trigger fires
  at day i:
  - **Buy Day:** `pos[i+1] = +1.0` (long during day i+1). `n_long += 1`.
  - **Sell Day:** day i+2 is the exit — the long is NOT held past
    day i+1 (exit at the open of day i+2, i.e. flat).
  - **Sell Short Day** (long-short mode only): evaluated at the close
    of the buy day — if `cl[i+1] > cl[i]` (the buy day closed above
    the trigger day's close), then `pos[i+2] = −1.0` (short during
    day i+2). `n_short += 1`.
  - The scan then resumes at i+3 unconditionally (i+2 only applies near
    series end, when the remaining window is too short for a full cycle).
- Non-triggered days: `pos = 0` (flat).

Positions are always 1-day holds — the cycle is a daily-rhythm method,
not a position-trading method.

## 5. Portfolio construction (per trading day)

- `pos[d]` = position held during day d (open→close), decided at close
  d−1.
- **Intraday execution adjustment:** execution is at the open, so
  close-to-close relatives would overstate day-trade returns by the
  overnight gap. On days where the position is non-zero (every
  position day is an entry day — all holds are 1 day), the risky leg's
  relative is **open-to-close** (`cl/op`); flat days use close-to-close.
  `X["RF"] = 1 + rf` always.
- `B` uses Convention A (library standard): `B[t]` is the target
  **decided** at close t, so `decide = pos.shift(−1)`; the runner /
  `main()` applies the single `B.shift(1)` for execution.
  `B["RF"] = 1 − |decide|`. (Fixed Oct 12 2026: `B` was previously
  holdings, which the runner's blanket shift misaligned by a day —
  the runner recorded 0.51%/0.07/−32.21% garbage while `main()` showed
  3.35%; both agree at 3.35%/0.46/−15.42% after the fix.)

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Buy-Day trigger | Strict `close_t < close_{t−3}` (3-day decline) |
| Sell-Short trigger | Only after a Buy Day, and only if the buy day closed above the trigger day's close (`cl[i+1] > cl[i]`) — see §11 note 1 |
| Holds | Exactly 1 trading day; exit at the next open |
| Return measurement | Open-to-close on every non-zero position day (no overnight-gap credit) |

## 7. Warmup, validity, and start of track record

- The trigger needs 3 prior closes; the state machine scans from the
  start of the index (no explicit warmup constant; no
  `min_history_months` is passed to `Algo`).
- `main()` reports the full window (1993 → 2026 on the SPY panel).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily (the state machine evaluates every
  trading day; positions exist only on signal days).
- **Signal → execution:** trigger known at close t → long at open t+1
  (modeled as open-to-close returns on the holding day); exit at the
  next open.

## 9. Reference results (for validation, not for fitting)

From the code docstring (1993 → 2026, runner convention,
open-to-close day-trade returns):

- `taylor_long`: **3.35% CAGR / 0.46 Sharpe / −15.42% MaxDD**
- `taylor_longshort`: **2.30% CAGR / 0.29 Sharpe / −25.70% MaxDD**
  (1552 longs, 471 shorts; corrected Nov 2026 — see §10 item 5 and §11
  note 1. The pre-correction 1-day-rally rule gave 3.06% / 0.35 /
  −20.81%.)

No published figures exist (discretionary method); the honest test
per the docstring is trade stats and cycle-day hit rates (`main()`
also prints #longs, #shorts, and % days invested).

## 10. Known deviations from the source

1. **Mechanical triggers replace Taylor's tape reading** (disclosed —
   the book has no mechanical spec).
2. **SPY instead of grains.**
3. **No "penetration"/objective-level projections** (Taylor's
   downside/upside objectives from prior high/low/close) — trades are
   taken at the open, not at levels.
4. **Fixed 1-day holds**, not Taylor's discretionary exits.
5. Sell-Short trigger is the strict 2-day rally of variant B (see §11
   note 1): short on the Sell Short Day (third day of the cycle) only
   if the Buy Day closed up AND the Sell Day closed up.

## 11. Notes and ambiguity flags

1. **Sell-Short trigger (CORRECTED Nov 2026):** the docstring
   describes the Sell Short trigger as "2-day rally after a Buy Day",
   and the code now implements it literally as variant B: short on the
   Sell Short Day (day 3 of the cycle) only if the Buy Day closed up
   AND the Sell Day closed up (`cl[i+1] > cl[i]` and `cl[i+2] >
   cl[i+1]`). Before Nov 2026 the code shorted on the Sell Day itself
   after a 1-day rally (`cl[i+1] > cl[i]`), contradicting Raschke's
   three-consecutive-day-types taxonomy (Buy Day, Sell Day, Sell Short
   Day) and the docstring. The correction lowers longshort CAGR
   3.06% -> 2.30%; per the Oct 29 paper-results rule the code was
   fixed toward the source even though numbers fell.
2. **The cash column is a rate series, not a ticker:** `CASH_ANN =
   "RF"` and the `B`/`X` cash column is named `"RF"`, sourced from
   `french_rf_daily.parquet`. The registry's `"cash": "RF"` role must
   be read as "the French RF rate", not Yahoo ticker RF/META-like
   equity. `B["RF"] = 1 − |decide|` so the book is always fully
   invested (long or flat with RF accrual).
3. **No module-level `MODE_REGISTRY` alias.** The file defines only
   `TAYLOR_MODE_REGISTRY` (line 155) and never assigns a plain
   `MODE_REGISTRY`. If the runner discovers modes via a module-level
   `MODE_REGISTRY` name, these modes would be invisible to it (same
   pattern as `strategy_tacticalpp.py` / `strategy_tacticalyield.py`).

## 12. Panel contract

**No `prepare_panel` override — and effectively moot.** `run(S)`
calls `run_daily_direct()` with no arguments, which self-loads the
SPY OHLC panel and the RF series; the runner's panel is ignored.
The runner's default trim therefore has no effect on this strategy.

## 13. Pseudocode

```
INPUT: SPY OHLC panel (self-loaded), French RF daily series
buy_trig[t] = (close[t] < close[t-3])
pos = 0 vector; scan i = 0..n-2:
    if buy_trig[i]:
        pos[i+1] = +1                                  # Buy Day
        if i+2 < n:
            if mode == longshort and close[i+1] > close[i]:
                pos[i+2] = -1                          # Sell Short Day
            i += 3; continue
        i += 2; continue
    i += 1
X_risky[d] = close[d]/open[d]  on days pos[d] != 0      # open-to-close
             close[d]/close[d-1] otherwise
X_RF[d] = 1 + rf[d]
B_risky = pos.shift(-1)   # Convention A: decision-date weights
B_RF = 1 - |B_risky|
portfolio return (main): (B.shift(1) * (X-1)).sum(axis=1)
```
