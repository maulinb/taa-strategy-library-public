# Implementation Spec — Crabel NR7 Breakout (daily-bar adaptation)

**File:** `strategy_nr7.py` (class `NR7Breakout`)
**Source:** Toby Crabel, "Day Trading with Short Term Price Patterns"
(1990) — the NR7 (narrowest range of the last 7 days) pattern; plus his
Stocks & Commodities articles on the Opening Range Breakout (V. 6:9,
1988). Rules cross-checked against public summaries
(e.g. therobusttrader.com NR7 page, timcodes/strategyvisualizer 038-nr7).
**Replication status:** labeled reconstruction / daily-bar adaptation of
an intraday futures pattern.
**Spec scope:** the two modes in `MODE_REGISTRY`: `nr7_daytrade`,
`nr7_swing`.

## 1. Modes

| Mode | Entry | Exit |
|---|---|---|
| `nr7_daytrade` | Next-day OCO bracket, long break only | Same-day close |
| `nr7_swing` | Next-day OCO bracket, long break only | Stop at NR7 low, or 5-trading-day time stop |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `equity` | SPY — bracket and position instrument |
| `cash` | BIL — cash held on flat days |

Roles are per-algorithm: each mode in `MODE_PARAMS` carries a `tickers`
dict (`{"equity": "SPY", "cash": "BIL"}`), passed through `from_registry`;
`MODE_REGISTRY` maps mode name → class. OHLC bars come from the
self-loaded parquet (see §3); the runner panel supplies BIL closes for
the cash leg. `required_tickers` is not defined (defaults apply); note
the file declares `DATA_SOURCES["yahoo"] = ["BIL", "SPY"]`.

## 3. Data inputs and point-in-time timing

- **SPY daily OHLC:** `data/spy_ohlc_daily.parquet` via
  `taa_common.loaders.read_ohlc_parquet` (self-loaded inside
  `run()`/`_load_spy_ohlc` — the strategy ignores the runner's price
  panel for SPY bars).
- **Cash rate:** T-bill rate `TB3MS` from `data/fred_cache.csv`, via
  `taa_common.loaders.tb3ms_daily`, forward-filled to daily. Flat days
  earn this rate (A5).
- **PIT:** the NR7 flag and bracket levels are computed from day t's
  closed bar; the bracket is live only on day t+1.

## 4. Signal computation (per trading day)

**NR7 detection (`NR_WINDOW = 7`):** `is_nr7(t)` iff
`range(t) ≤ min(range(t−6..t)) + 1e-12` — the day's high−low range is
the narrowest of the last 7 trading days (ties count, via the +1e-12
tolerance).

**Bracket (live next session only, OCO):**

- Buy stop at NR7 high; sell stop at NR7 low (mirrored but SKIPPED —
  long-only, A4).
- Fill logic on day t+1's bar: if `open ≥ NR7 high` → filled at the open
  (gap-through); elif `high ≥ NR7 high` → filled at NR7 high (stop
  price). If neither extreme is touched → no trade that day (the
  bracket lapses; A2).

**Position accounting (clean event replay `_replay`):**

- `nr7_daytrade`: exit at day t+1's close. Equity multiplies by
  `close / fill` on the entry day.
- `nr7_swing`: hold up to `SWING_HOLD = 5` trading days; stop out if
  `close < NR7 low` (checked at the close, same-day execution at the
  close); time exit at the t+5 close. Marked to market close-to-close
  on holding days.
- Open swing positions are closed at the final close of the series.
- Warmup days (first 7) are flat and accrue the T-bill rate.

**Fill-aware entry-day returns (Oct 15, 2026 fix):** the strategy
records each entry day's exact `fill → close` relative
(`entry_rel = close / fill`) and overrides `X_d["SPY"]` on entry days
with it, so the runner credits `fill → close` rather than the full
close-to-close (the pre-entry overnight gap no longer inflates daytrade
returns). Holding/exit days keep close-to-close, matching the replay's
mark-to-market; runner-convention equity equals `res.equity_` exactly.

## 5. Per-mode parameter table

| Parameter | `nr7_daytrade` | `nr7_swing` |
|---|---|---|
| NR window | 7 | 7 |
| Long entry | break of NR7 high (next day) | break of NR7 high (next day) |
| Fill | stop price, or open on gap-through | same |
| Exit | same-day close | stop at NR7 low (close < low) OR 5-day time stop |
| Short side | skipped (long-only) | skipped (long-only) |
| Flat days | T-bill rate (TB3MS daily) | same |
| Transaction costs | none modeled (A6) | none modeled |

## 6. Rebalance schedule and execution timing

- **Rebalance:** event-driven, not calendar-driven. Positions exist
  only on days with a live bracket fill; all other days are 100% BIL.
- **Signal → execution:** signal computed at close t; bracket fills
  intraday on day t+1 (fill = NR7 high stop price, or open on
  gap-through). This is an intraday-entry simulation on daily bars,
  not a close-to-close signal.
- **Weight-matrix convention:** the replay marks held days
  (`w_spy = 1` on entry→exit days). The returned `B_d` is shifted back
  one day (`w_aligned = w.shift(-1)`, Oct 13, 2026 fix) so the runner's
  `B.shift(1)` credits each held day's return; `B_d["BIL"] = 1 − w`.

## 7. Warmup and start of track record

The replay needs `NR_WINDOW = 7` bars before NR7 detection begins;
the first 7 days accrue T-bill. There is no class-level
`min_history_months` gate beyond this (the constructor sets no
warmup); the strategy is fully invested-or-cash from the start of the
OHLC panel.

## 8. Panel contract

The strategy does **not** override `Algo.prepare_panel`. Its contract
is effectively moot for SPY: `run()` self-loads SPY OHLC from
`data/spy_ohlc_daily.parquet` and builds its own signals — the runner's
price panel is not used for the entry/exit logic (only BIL closes are
consumed via the panel's `X_d` construction... in fact `run()` ignores
its `S` argument entirely and loads the parquet). Warmup = 7 trading
days of OHLC, handled inside the replay.

## 9. Reference results (for validation, not for fitting)

Our own measured numbers: **not recorded in the docstring — re-run
before quoting.** Run `main()` for the current numbers; it prints
CAGR/Sharpe/MaxDD, trade count, and win rate per mode and writes
`data/nr7_validation.csv`. Crabel published pattern statistics
(expansion tendency after NR7), not a single backtested CAGR — there
is no published number to match.

## 10. Known deviations from the source

1. Crabel's original is an **intraday day-trade on futures** (enter on
   the break, exit at the session close, often with a stop at the
   opposite extreme). This is a daily-bar adaptation on SPY.
2. Fills at the NR7 extreme (or the open on gap-throughs); exits are
   same-day close (daytrade) or a 5-day time stop with the opposite
   extreme as the stop (swing).
3. Long-only — Crabel traded both sides; the short side is skipped.
4. No transaction costs modeled (A6).

## 11. Honest ambiguity flags

- The Oct-13 timing note in the docstring (`B[t] = w[t+1]`) plus the
  Oct-15 fill-aware entry-day fix changed return accounting twice;
  the current code's `res.equity_` (replay) is the timing-safe equity
  and the docstring asserts runner-convention equity equals it exactly.
  Any reimplementation must reproduce BOTH the `shift(-1)` weight shift
  AND the entry-day `X_d["SPY"]` override to match.
- `main()` reads the frozen price file from `TAA_PRICES_FROZEN` env or
  `/tmp/taa_prices_frozen.csv` — note this path is outside the repo,
  an environment dependency worth flagging.

## 12. Pseudocode

```
INPUT: daily SPY OHLC (open, high, low, close), daily T-bill rate cr
for i in 7..n-1 (chronological):
    if in a swing position:
        held += 1
        if close[i] < NR7_low or held >= 5: exit at close (record trade); flat
        else: keep; equity *= close[i]/close[i-1]
        continue
    if range[i-1] is narrowest of last 7:
        nr7_hi, nr7_lo = high[i-1], low[i-1]
        if open[i] >= nr7_hi: fill = open[i]
        elif high[i] >= nr7_hi: fill = nr7_hi
        else: no trade; equity *= 1+cr[i]; continue
        entry_rel[i] = close[i]/fill
        if mode == daytrade: equity *= close[i]/fill; record daytrade
        else: open swing position (entry fill, stop nr7_lo); equity *= close[i]/fill
    else: equity *= 1+cr[i]
close any open swing position at the last close
w = 1 on held days; B[SPY] = w.shift(-1); B[BIL] = 1-B[SPY]
X[SPY] on entry days = entry_rel (fill->close), else 1+close/close-1
X[BIL] = 1+cr
```
