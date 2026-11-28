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

| Role (registry `tickers` dict) | Ticker |
|---|---|
| `equity` | SPY |
| `cash` | BIL |

(Ticker roles wired 2026-11-17: `MODE_REGISTRY["sts"]["tickers"]` is the
definition; `__init__` exposes them as `self.equity`/`self.cash` and the
logic reads only those. The module constants `EQUITY`/`CASH` remain as
the registry defaults.)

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
  Since 2026-11-17 the monthly rate is lagged one month to publication
  (`lag_months=1`): TB3MS for month M is M's average, published after M
  ends, so a day in month M accrues M-1's published average. The
  unlagged fill accrued the concurrent month's average before it was
  knowable (small lookahead, Nov 15 audit).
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
- the non-equity sleeve earns the daily T-bill rate `cash_r` ONCE per day,
  split geometrically across the two legs (`cash_half =
  sqrt(1+cash_r)-1` per leg; fixed 2026-11-14 — the full daily rate was
  previously credited in each leg, doubling cash yield).

```
gross(t) = (w_into*(1+overnight) + (1-w_into)*(1+cash_half))
         * (w_exec*(1+intraday)  + (1-w_exec)*(1+cash_half))
equity = cumprod(gross)
```

The returned AlgoResult B/X frames follow Convention A (library standard):
`B_d[SPY] = pos`, `B_d[BIL] = 1 - pos` (decision at close t). X is
FILL-AWARE (#177 pattern, 2026-11-14): the exact honest daily return is
encoded uniformly into X so the runner's `(B.shift(1)*(X-1))` reproduces
the honest equity to machine precision (verified: max daily-return
difference 0.0, terminal ratio 1.000000). `res.mode = "sts"`;
`res.execution = "open"`; `res.equity_net` carries the honest equity
(normalized to start at `initial_wealth`); `res.equity_` carries the
unnormalized honest engine equity; `res.n_cash_mismatch_days = 0`.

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

Honest (fill-aware X, post cash-leg fix), full window 1999-01-04 ->
2026-11-13: **CAGR 5.652% / Sharpe 0.41 / MaxDD -34.10%**, terminal wealth
4.63x; `main()` trimmed to first signal (1999-10-22 -> 2026-11-13):
5.70% / 0.46 / -34.10% (SPY B&H same window: 6.72% / 0.43 / -56.47%).
Note (Nov 17, 2026, batch-D2): the TB3MS cash-leg publication-lag fix
moved the headline from 5.657% to 5.652% (Sharpe 0.4077 → 0.4073);
see the docstring and the paper-map row (synced in PR #229).
Runner-after matches the honest numbers exactly (max daily-return
difference 0.0). Runner-before (pre-fix, close-to-close X): 5.93% /
0.43 / -34.10%. Results are written to `data/sts_validation.csv` (per
mode: CAGR/Sharpe/MaxDD + start/end, plus SPY buy-and-hold over the same
window). The docstring cites only the published claim (per CXO Advisory's
summary of Street Smart Report Online): STS on a DJIA index fund
returned a cumulative **213% during 1999-2012 vs 93% for the DJIA
itself**. Window in `main()`: 1999 -> 2026 (strategy starts when the OHLC
panel starts; first 35 bars flat).

## 10. Known deviations / assumptions (labeled A1–A5 in docstring)

1. A1: Harding traded a DJIA fund; we use SPY (same large-cap US equity).
2. A2: "Short-term MACD" lengths were never published — 12/26/9 is standard
   and assumed.
3. A3: signals at close; positions change at next open (implemented exactly
   in the equity engine; the B/X frames now carry the exact honest return
   via fill-aware X, 2026-11-14).
4. A4: cash leg earns the T-bill rate (TB3MS, forward-filled daily, with
   a one-month publication lag since 2026-11-17 — see §3), not the
   BIL price return — once per day, split geometrically across the
   overnight/intraday legs (fixed 2026-11-14; was credited in full in each
   leg). Honest CAGR moved 6.79% -> 5.66% on that fix (1999-01-04 ->
   2026-11-13, full window; main() trimmed-to-first-signal: 5.70% / 0.46 /
   -34.10%). The 2026-11-17 publication lag moved the runner CAGR a
   further 5.657% -> 5.652% (Sharpe 0.4077 -> 0.4073, MaxDD unchanged;
   batch-D2 before/after trial on identical data).
5. A5: all MACD signals outside the two seasonal windows are ignored.
6. Drawdown episodes in the docstring are INFERRED from rules (2008 autumn
   entry delay; bull-market summer drag) — flagged "verify in validation
   run".
7. **RESOLVED 2026-11-14 (was FLAG — B/X vs equity_ divergence):** the
   AlgoResult B/X frames now encode the exact honest next-open return
   (fill-aware X); `res.equity` (standard, from B/X) and `res.equity_net`
   (honest) agree to machine precision. Runner-before was 5.93% /
   0.43 / -34.10%; runner-after is 5.66% / 0.41 / -34.10% (the honest
   numbers, after the cash-leg fix).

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
