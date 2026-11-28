# Implementation Spec — Sy Harding's Seasonal Timing Strategy (STS)

**File:** `strategy_sts.py` (class `SeasonalTimingStrategy`)
**Source:** Sy Harding, "Seasonal Timing Strategy" (STS), *Street Smart
Report* newsletter (rules introduced in *Riding the Bear*, 1999; newsletter
ran until his death in 2015). Rules taken from Harding's own quoted
descriptions in archived newsletter issues (kirklindstrom.com /
justsignals.blogspot.com / traders-talk.com) — the newsletter itself is
offline.
**Replication status:** labeled reconstruction (newsletter offline; rules
from quoted descriptions).
**Spec scope:** the single mode `sts`.

## 1. Modes

| Mode | Parameters |
|---|---|
| `sts` | SPY/BIL; daily MACD(12, 26, 9); signals at close, execution next open |

Registry entry: `{"cls": "SeasonalTimingStrategy", "fast": 12, "slow": 26,
"signal": 9}`. No parameter variations.

## 2. Universe (exact tickers and roles)

| Role (module constants) | Ticker |
|---|---|
| `EQUITY` | SPY |
| `CASH` | BIL |

The strategy is binary in/out: position = 1.0 means 100% SPY; 0.0 means 100%
BIL. `DATA_SOURCES`: yahoo = [BIL, SPY]; fred = [TB3MS]; parquet =
[spy_ohlc_daily.parquet]; csv = [fred_cache.csv, sts_validation.csv].

## 3. Data inputs and point-in-time timing

- **SPY OHLC:** self-loaded from `data/spy_ohlc_daily.parquet` via
  `taa_common.loaders.read_ohlc_parquet` (`run()` ignores the runner's frame
  S entirely — "S is ignored; STS loads its own daily SPY OHLC (standalone
  daily strategy, same convention as strategy_bearfade.py)").
- **Cash rate:** the BIL leg earns the T-BILL RATE, not BIL's price return:
  `_load_cash_rate` = FRED TB3MS (monthly), forward-filled to daily
  (`tb3ms_daily` from `taa_common.loaders` on `data/fred_cache.csv`) (A4).
- **MACD:** standard `_macd(close, fast=12, slow=26, signal=9)` with
  `ewm(span=..., adjust=False)`; buy = MACD line > signal line at the close.
- **Calendar anchors:** earliest re-entry = **October 16** each year; earliest
  exit = **April 20** each year (A5: all other MACD signals through the year
  are ignored).

## 4. Position state machine (`_compute_position`, vectorized-then-loop)

Inputs per day i: `buy[i]` = (macd_line > macd_sig); `buy_cross[i]` = fresh
buy crossover (buy & ~prev_buy, with prev_buy[0] = buy[0]); `sell_cross[i]` =
fresh sell crossover (~buy & prev_buy).

State: `state` (in-market bool, starts False/flat); `armed_entry`
(waiting for MACD buy after Oct 16); `armed_exit` (waiting for MACD sell
after Apr 20). Windows trigger on the FIRST trading day on/after Oct 16 and
on/after Apr 20 per year (`(month==10)&(day>=16)`, `(month==4)&(day>=20)` —
note: not "the 16th/20th exactly"; the first trading day ON or AFTER):

- **Entry window (first trading day on/after Oct 16, year y):** reset arming;
  the spring exit window expires. If not in market: MACD buy at that day ->
  enter (state=True); else armed_entry=True (wait for the next MACD buy
  crossover -> enter).
- **Exit window (first trading day on/after Apr 20, year y):** reset arming;
  the fall entry window expires. If in market: MACD sell at that day ->
  exit (state=False); else armed_exit=True (wait for the next MACD sell
  crossover -> exit).
- Armed crossovers fire on `buy_cross`/`sell_cross` only (fresh crossovers,
  not persistent states).

Position decided at close t is a 0/1 series over all dates (`in_mkt`).

## 5. Execution accounting (the equity engine)

The reported equity (`res.equity_`) uses TRUE next-open execution (A3),
decomposed per day t:
- overnight leg (close[t-1] -> open[t]): earned by the previously executed
  position `w_into = pos.shift(2)`.
- intraday leg (open[t] -> close[t]): earned by the newly executed position
  `w_exec = pos.shift(1)`.
- the non-equity sleeve earns the daily T-bill rate `cash_r`.

```
gross(t) = (w_into*(1+overnight) + (1-w_into)*(1+cash_r))
         * (w_exec*(1+intraday)  + (1-w_exec)*(1+cash_r))
equity = cumprod(gross)
```

The returned AlgoResult B/X frames follow Convention A (library standard):
`B_d[SPY] = pos`, `B_d[BIL] = 1 - pos` (decision at close t), with X as
close-to-close gross returns for SPY and the cash rate for BIL — the
close-to-close APPROXIMATION of the next-open execution used in `equity_`.
`res.mode = "sts"`; `res.equity_` carries the honest engine equity.

## 6. Warmup

- No class-level min_history is set. MACD warmup: the first `slow + signal`
  = **35 bars** are forced flat (`warm.iloc[35:] = True`; `pos.where(warm,
  0.0)`) — needed because `ewm(adjust=False)` never yields NaN, so bars are
  counted explicitly instead of relying on `notna()`.
- `main()` additionally trims stats to the first date with a non-zero SPY
  weight.

## 7. Rebalance schedule

Daily evaluation of the state machine; positions change only on window
triggers or armed crossovers (a few trades per year by construction).

## 8. Panel contract

The strategy does NOT override `Algo.prepare_panel` and effectively IGNORES
the runner's panel: `run(S)` discards S and calls
`run_daily_direct(_load_spy_ohlc())`. The runner's default pre-trim is
therefore moot (the contract question does not apply — the strategy
self-loads its own OHLC panel and its own cash-rate series).

## 9. Reference results (for validation, not for fitting)

Not recorded in the docstring — run `main()` to regenerate; results are
written to `data/sts_validation.csv` (per mode: CAGR/Sharpe/MaxDD + start/end,
plus SPY buy-and-hold over the same window). The docstring cites only the
published claim (per CXO Advisory's summary of Street Smart Report Online):
STS on a DJIA index fund returned a cumulative **213% during 1999-2012 vs
93% for the DJIA itself**. Window in `main()`: 1999 -> 2026 (strategy starts
when the OHLC panel starts; first 35 bars flat).

## 10. Known deviations / assumptions (labeled A1–A5 in docstring)

1. A1: Harding traded a DJIA fund; we use SPY (same large-cap US equity).
2. A2: "Short-term MACD" lengths were never published — 12/26/9 is standard
   and assumed.
3. A3: signals at close; positions change at next open (implemented exactly
   in the equity engine; Convention-A approximation in the B/X frames).
4. A4: cash leg earns the T-bill rate (TB3MS, forward-filled daily), not the
   BIL price return.
5. A5: all MACD signals outside the two seasonal windows are ignored.
6. Drawdown episodes in the docstring are INFERRED from rules (2008 autumn
   entry delay; bull-market summer drag) — flagged "verify in validation
   run".
7. **FLAG — B/X vs equity_ divergence:** the AlgoResult B/X frames are the
   close-to-close Convention-A approximation while `equity_` is the honest
   next-open engine. Any consumer reading `res.equity` (standard) vs
   `res.equity_` (honest) gets different numbers — the docstring is explicit
   about which is which; follow it (honest engine = `equity_`).

## 11. Pseudocode

```
INPUT: self-loaded SPY daily OHLC; TB3MS daily (ffill)
macd_line, macd_sig = MACD(12,26,9) on close (ewm adjust=False)
buy = macd_line > macd_sig; crossovers vs previous day
state = False (flat); armed_entry = armed_exit = False
for each day i (after 35-bar MACD warmup):
    if first trading day on/after Oct 16 (per year):
        armed_entry = armed_exit = False
        if not state: state = buy[i] ? True : (armed_entry = True)
    elif armed_entry and buy_cross[i]: state = True; armed_entry = False
    if first trading day on/after Apr 20 (per year):
        armed_exit = armed_entry = False
        if state: state = not buy[i] ? False : (armed_exit = True)
    elif armed_exit and sell_cross[i]: state = False; armed_exit = False
    pos[i] = 1.0 if state else 0.0
# equity: next-open execution with overnight/intraday decomposition; cash = T-bill rate
# B/X frames: Convention A (decision at close t, runner shifts); SPY/BIL columns
```
