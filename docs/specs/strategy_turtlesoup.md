# Implementation Spec — Turtle Soup false-breakout fade (Connors & Raschke 1995)

**File:** `strategy_turtlesoup.py` (class `TurtleSoup`)
**Source:** Connors, L. & Raschke, L. (1995). "Street Smarts: High
Probability Short Term Trading Strategies." M. Gordon Publishing.
Chapter: "Turtle Soup" (the Turtle Soup Plus One variant adds a
prior-extreme age filter, included as a mode).
**Replication status:** RULE REPLICATION of the book's pattern with
OUR exit choices. The book documents the pattern with worked examples,
not a systematic backtest — there is no published CAGR/Sharpe to
validate against. Validation here = trade statistics (count, win rate,
mean trade return) and strategy-level CAGR/Sharpe/MaxDD vs SPY
buy-and-hold. **Verdict: documented negative** — on SPY 1993–2026 the
pattern has zero/negative expectancy in every direction (long
+0.01%/trade, short −0.19%/trade).
**Spec scope:** the `TurtleSoup` class and all four registry modes.

## 1. Modes

| Mode | Direction | Plus-One filter |
|---|---|---|
| `soup_long` | long only — fade false 20-day breakdowns | no |
| `soup_short` | short only — fade false 20-day breakouts | no |
| `soup_both` | both directions (net flat on same-day overlap) | no |
| `soup_plus1` | long only, with the book's ≥4-session extreme-age filter | yes |

## 2. Universe (exact tickers and roles)

- `risky` = **SPY** (all modes) — the only traded asset.
- `cash` = **"RF"** (French daily rate) is declared in every mode's
  ticker roles, but **the cash leg is never used in B**: B has a
  single column (SPY) and shorts are expressed as −1 (gross, no
  borrow costs modeled). The RF series is loaded (`_load_prices`
  joins it) but never enters X or B — dead weight in the data path.
  Documented as-is.
- Signal OHLC: `data/turtle_etf_ohlc.parquet` via `ensure_cache`;
  SPY columns extracted by label tuple (e.g. `o[(risky, "High")]`)
  from the (ticker, field) MultiIndex.

## 3. Data inputs and point-in-time timing

- **Setup uses the prior 20-day extreme EXCLUDING day t**
  (no lookahead): `prior_lo = low.shift(1).rolling(20).min()`,
  `prior_hi = high.shift(1).rolling(20).max()`.
- **Long setup at t:** `Low_t <= prior_lo_t` (new 20-day low, touch
  counts: `<=`) **AND** `Close_t > prior_lo_t` (close back above the
  prior extreme — the false breakdown).
- **Short setup at t:** `High_t >= prior_hi_t` **AND**
  `Close_t < prior_hi_t` (false breakout).
- Setups are ANDed with `prior_lo/prior_hi` non-NaN (needs 20 prior
  days).
- **Plus-One age filter** (`soup_plus1`, the book's): age of the
  prior 20-day low = `20 − 1 − argmin` over the shifted 20-day low
  window; long setup additionally requires `age >= 4` (the extreme
  must be at least 4 sessions old — filters fresh, still-trending
  extremes).
- **Execution:** setup confirmed at close t is recorded as `pos[t]`
  (Convention A) and, via the library's `B.shift(1)`, held from t+1
  ("t+1 execution: setup confirmed at close t, position held from
  t+1"). The trade-return accounting in `run_daily_direct`
  (`rets.loc[entry:exit].iloc[1:]`) and `main()`'s Convention-A
  shift are consistent with this. Correct as coded.

## 4. Signal computation — the position state machine

Constants: `N = 20` (book), `MAX_HOLD = 5` (our choice).

Per bar i (0-based), state `in_trade ∈ {0, +1, −1}`, `hold_days`,
`entry_i`, `entry_extreme`:

- **If in a trade:** `hold_days += 1`; then check exits —
  - stop: long exits if `Close_i < entry_extreme` (entry bar's **low**;
    strict `<`); short exits if `Close_i > entry_extreme` (entry
    bar's **high**; strict `>`). Evaluated on **closes**, so overnight
    gaps through the extreme are taken in full (this is the mechanism
    behind the worst single trades: −10.6% on 2008-11-13, −9.6% on
    2020-03-11).
  - time stop: `hold_days >= MAX_HOLD` (5). Trace: entry bar sets
    `hold_days = 0`; exits fire on the 5th subsequent bar, so the
    position series holds 5 bars and, with t+1 execution, earns 5
    trading days of returns.
  - opposite setup: long exits if `short_setup_i`, short exits if
    `long_setup_i`.
  - If any exit fires: record trade `(entry_date, exit_date,
    direction)`, reset to flat, then **fall through** — an opposite
    setup may re-enter on the same bar.
  - Else: `pos[i] = in_trade`; continue.
- **If flat:** `ls`/`ss` = setup true AND direction mode allows it.
  - `ls and ss` (both-mode same-day overlap) → `pos[i] = 0` (flat).
  - `ls` → enter long: `in_trade = 1`, `entry_i = i`,
    `hold_days = 0`, `entry_extreme = Low_i`, `pos[i] = 1`.
  - `ss` → enter short (mirror; `entry_extreme = High_i`).
  - else → `pos[i] = 0`.
- Any open trade at the panel end is closed on the last bar.

## 5. Portfolio construction

- `B` = single column `[SPY]`, values +1/−1/0 from the position
  series (Convention A: `pos[t]` decided at close t, held from t+1).
- `X_d[SPY] = spy.pct_change() + 1.0` on the trimmed frame; no cash
  column, no borrow-cost or fee modeling for shorts.
- Trade statistics recorded on the result object: `n_trades`,
  `win_rate` (fraction of trades with signed return > 0), and
  `mean_trade` (mean signed trade return, t+1 execution).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| New extreme | Touch counts: `Low <= prior_lo`, `High >= prior_hi` |
| Confirmation | Strict: `Close > prior_lo` (long), `Close < prior_hi` (short) |
| Stop | Strict: `Close < entry low` (long), `Close > entry high` (short) |
| Plus-One age | `>= 4` sessions (exactly 4 passes) |
| Time stop | `hold_days >= 5` → 5 trading days earned |
| Same-day long+short (both mode) | Flat (no position) |
| Opposite setup while in trade | Exit, then may re-enter same bar |

## 7. Warmup, validity, and start of track record

- Setups need 20 prior days (`prior_lo/prior_hi` non-NaN). The
  position series is then trimmed to start at the first date with 20
  valid highs (`high.rolling(20).max().dropna().index[0]`).
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. **Quirk:** `run(S)` forwards S to
  `run_daily_direct` **only if** S has MultiIndex columns (an OHLC
  panel); otherwise S is ignored and the strategy self-loads
  `turtle_etf_ohlc.parquet` (+ `taa_prices.csv`/`french_rf_daily.parquet`
  for return math) via `ensure_cache`. The runner's plain close-price
  panel never drives the setups.
- Note the plus-one age uses `low.shift(1).rolling(20).apply(...,
  raw=False)` with a Python lambda per window — O(n·20) Python-level
  cost, fine at this scale.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** event-driven — positions change only on
  setup entries and stop/time/opposite-signal exits.
- **Signal → execution:** setup at close t → `pos[t]` → held from
  t+1 via Convention A. Consistent across the state machine, the
  trade-return math, and `main()`. Correct as coded.

## 9. Worked example

SPY daily: prior 20-day low (excl. today) = 500.0 (set 12 sessions
ago). Today: Low = 498.5 (≤ 500 → new 20-day low), Close = 501.2 (>
500 → false breakdown) → long setup. `soup_long`: `pos[today] = 1`,
`entry_extreme = 498.5`, effective from tomorrow's open. Exits: (a)
any later close < 498.5 → stopped; (b) 5 trading days elapse; (c) a
short setup (new 20-day high + close back below it) prints → flip.
`soup_plus1`: the same trade is taken only because the prior extreme
is 12 sessions old (≥ 4); if the low had been set 2 sessions ago the
setup would be filtered out.

## 10. Reference results (for validation, not for fitting)

From the docstring's DRAWDOWN ANATOMY (SPY 1993–2026) — all
[observed]; the file is a **documented negative**:

- `soup_both`: peak 2007-10-09 area → trough 2009-03, **−75.05%
  MaxDD**. GFC: the both-direction mode kept fading breakdowns into
  the crash; the short leg alone is −3.41% CAGR / −70.31% MaxDD.
- `soup_long`: peak 2007-10-29 → trough 2011-08-10, **−37.06%**;
  worst single trades −10.6% (2008-11-13), −9.6% (2020-03-11)
  (gap-through-stop mechanism).
- `soup_short`: secular bleed, **−70.31% MaxDD**; 562 trades, 30.2%
  win rate, **−0.19% mean trade** — fading new highs in the 1993–2026
  secular bull market is structurally short momentum.
- Expectancy: long +0.01%/trade, short −0.19%/trade — zero/negative
  in every direction.

## 11. Known deviations from the book

1. SPY ETF instead of the book's futures/stocks.
2. Exit rules are ours (the book is discretionary here): 5-day time
   stop, stop beyond the extreme on closes, opposite-setup flips.
3. t+1 execution (setup confirmed at close t, held from t+1).

## 12. Pseudocode

```
INPUT: daily OHLC for SPY (turtle_etf_ohlc.parquet)
PARAMS: N=20, MAX_HOLD=5
prior_lo[t] = min(Low[t-20..t-1]);  prior_hi[t] = max(High[t-20..t-1])
long_setup[t]  = (Low[t] <= prior_lo[t]) and (Close[t] > prior_lo[t])
short_setup[t] = (High[t] >= prior_hi[t]) and (Close[t] < prior_hi[t])
if plus_one: long_setup[t] &= (age of prior low >= 4)
state machine per §4:
    in trade: hold_days+=1; exit if stopped (close beyond entry extreme),
              timed out (hold_days>=5), or opposite setup (then may re-enter)
    flat: enter on setup per direction mode; long+short same bar -> flat
pos[t] = +1/-1/0  (Convention A: held from t+1)
B = pos on single SPY column;  X = SPY close relatives
trade return (entry e, exit x, direction d): d * prod(1 + rets[e+1..x]) - 1
daily return: r(d) = B.shift(1)(d) * (X(d) - 1)
```
