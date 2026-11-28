# Implementation Spec — DeMark TD Sequential (daily timing on SPY)

**File:** `strategy_tdseq.py` (class `TDSequential`)
**Source:** Tom DeMark, "The New Science of Technical Analysis"
(Wiley, 1994), ch. on TD Sequential; rules cross-checked against
public references (oxfordstrat.com, blog.ueex.com, mql5.com).
**Replication status:** labeled reconstruction (book rules are
published and widely documented; the core Setup/Countdown is
implemented without DeMark's proprietary qualifiers such as TDST
perfection/recycling refinements). DeMark published anecdotal
turning-point calls, not a return series — no published backtested
CAGR exists to replicate.
**Spec scope:** both registry modes (`tdseq_9`, `tdseq_13`).

## 1. Modes

| Mode | Description |
|---|---|
| `tdseq_9` | Trade completed 9-setups: buy setup completes → 100% SPY; sell setup completes → 100% BIL; hold until the opposite setup completes |
| `tdseq_13` | Entries require the full 9+13 countdown: completed buy countdown → 100% SPY; completed sell countdown OR a fresh sell setup → flat (BIL), even mid-countdown |

Both modes map to the `TDSequential` class; the mode kwarg selects the
position state machine.

## 2. Universe (exact tickers and roles)

- **Risky leg:** `SPY`.
- **Cash leg:** `BIL` (column in `B_d`). **Important:** `X_d["BIL"] =
  1 + cr` where `cr` is the **TB3MS daily rate** from
  `data/fred_cache.csv` (`tb3ms_daily`), forward-filled — i.e. the
  cash column earns the T-bill rate, not BIL ETF returns (see §11
  note 2).
- Ticker roles (wired 2026-11-17): `MODE_PARAMS[mode]["tickers"]` =
  `{"equity": "SPY", "cash": "BIL"}`; `__init__` exposes them as
  `self.equity`/`self.cash` (`self.tickers = [equity, cash]`) and the
  logic reads only those. The module constant `CASH = "BIL"` remains
  as the registry default.

## 3. Data inputs and point-in-time timing

- **SPY OHLC:** `data/spy_ohlc_daily.parquet` via
  `taa_common.loaders.read_ohlc_parquet` (columns close/high/low),
  self-loaded in `_load_spy_ohlc()`.
- **Cash rate:** `data/fred_cache.csv` via
  `taa_common.loaders.tb3ms_daily(dates, lag_months=1)` (FRED TB3MS).
  Since 2026-11-17 the monthly rate is lagged one month to
  publication: TB3MS for month M is M's average, published after M
  ends, so a day in month M accrues M-1's published average. The
  unlagged fill accrued the concurrent month's average before it was
  knowable (small lookahead, Nov 15 audit).
- `DATA_SOURCES` declares `yahoo: ["BIL", "SPY"]`, `fred: ["TB3MS"]`,
  `parquet: ["spy_ohlc_daily.parquet"]`, `csv: ["fred_cache.csv",
  "tdseq_validation.csv"]` — the OHLC and TB3MS series are the ones
  actually used.
- All indicator computations use data through day t only (no
  lookahead); the setup loop starts at bar 4 (needs `c[i−4]`).

## 4. Signal computation (daily, no lookahead)

Constants: `SETUP_N = 9`, `COUNTDOWN_N = 13`.

### 4.1 TD Setup (consecutive)

For each bar i ≥ 4:

- `buy_run[i] = buy_run[i−1] + 1` iff `c[i] < c[i−4]` (reset to 1 at
  i == 4 on the first qualifying bar; the `i > 4` branch handles
  continuation), else the run breaks (stays 0 — a non-qualifying bar
  does not extend the run).
- `sell_run[i] = sell_run[i−1] + 1` iff `c[i] > c[i−4]`, else 0.
- `buy_setup_done[i]` = first day `buy_run ≥ 9` (i.e. `buy_run ≥ 9`
  AND NOT the previous day); `sell_setup_done[i]` likewise.
  Index 0 is forced False (roll guard).

### 4.2 TD Countdown (non-consecutive, cancelable)

State machine over bars i ≥ 4:

- A completed **buy** setup at i: starts buy countdown
  (`buy_cd_active = True, buy_count = 0`) and **cancels** any active
  sell countdown (opposite setup cancels, per DeMark — A4).
- A completed **sell** setup at i: starts sell countdown and cancels
  any active buy countdown.
- While buy countdown active (i ≥ 2): if `c[i] ≤ lo[i−2]` (close at
  or below the low 2 bars earlier), `buy_count += 1`; at 13 →
  `buy_cd_done[i] = True`, countdown stops.
- While sell countdown active: if `c[i] ≥ h[i−2]`, `sell_count += 1`;
  at 13 → `sell_cd_done[i] = True`.
- **Countdown bar-1 (DeMark source-confirmed 2026-11-14):** the
  setup-completion bar itself CAN be countdown bar 1 — "The close of
  bar 9 should be less than the low two bars earlier. If satisfied
  bar 9 of the setup becomes bar 1 of the countdown" (mql5.com
  TD Sequential reference, after Jason Perl's DeMark book). The code
  counts the setup-completion bar in the same iteration that activates
  the countdown; the `<=` / `>=` comparison is likewise per that
  source ("less than, or equal to, the low two bars earlier").

### 4.3 Position state machine (long-only)

Signal at close t → position from t+1 (A2). Convention A: the method
returns **decision-date weights** (decision at close t); the
caller/runner applies the single shift for next-day execution (fixed
Oct 13 2026 — was pre-shifted here, which the runner then shifted a
second day).

- `tdseq_9`: `buy_setup_done` → state = 1.0 (100% SPY);
  `sell_setup_done` → state = 0.0 (100% BIL). Hold until the opposite
  setup completes. Starts flat (state = 0.0).
- `tdseq_13`: `buy_cd_done` → 1.0; `sell_cd_done` **or**
  `sell_setup_done` → 0.0 (a fresh sell setup flattens even
  mid-countdown).

The file's own equity uses `w_exec = w.shift(1)` (signal at t−1 earns
day t — close-to-close approximation of next-open execution):
`port_r = w_exec·spy_r + (1 − w_exec)·cash_rate`.

## 5. Portfolio construction (per trading day)

- `B_d["SPY"] = w_spy` (decision-date weight), `B_d["BIL"] = 1 − w_spy`.
- X is FILL-AWARE (#177 pattern, 2026-11-14): the exact honest daily
  return is encoded uniformly into X so the runner's
  `(B.shift(1)*(X-1))` reproduces the honest equity to machine
  precision (verified: max daily-return difference 0.0, terminal
  ratio 1.000000 for both modes). `res.execution = "open"`;
  `res.equity_net` carries the honest equity (normalized to start at
  `initial_wealth`); `res.n_cash_mismatch_days = 0`.
- Binary weights only (0/1 on SPY); sums to 1.0 by construction.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Setup comparison | Strict `<` / `>` vs close 4 bars earlier (equality breaks neither run — a flat bar ends both runs) |
| Completion day | First day the run reaches 9 (`run ≥ 9` AND NOT previous day) |
| Countdown bars | `c ≤ low[i−2]` (buy) / `c ≥ high[i−2]` (sell); non-consecutive; inclusive of equality |
| Cancellation | Opposite-direction setup cancels an active countdown (A4) |
| Countdown restarts | Only a fresh opposite setup restarts a countdown; a completed countdown stops it |

## 7. Warmup, validity, and start of track record

- Setup needs 4 + 9 = 13 bars of history before a first completion is
  possible; countdowns need a completed setup first.
- `main()` trims the equity to the first bar with non-zero SPY weight
  (`(B["SPY"].abs() > 1e-12).idxmax()`); the docstring says to run
  `main()` for numbers rather than quoting a fixed start date.
- No `min_history_months` is passed to `Algo`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily evaluation; positions change only on
  setup/countdown completions (otherwise held).
- **Signal → execution:** completion at close t; position from t+1.
  The file's standalone equity approximates next-open execution with
  a 1-day close-to-close shift (A2: "positions change at open t+1").

## 9. Reference results (for validation, not for fitting)

Honest = runner (fill-aware X, 2026-11-14), full window 1999-01-04 ->
2026-11-13: **tdseq_9: CAGR 2.321% / Sharpe 0.16 / MaxDD -52.39%**,
terminal 1.90x; **tdseq_13: CAGR 1.666% / Sharpe 0.16 / MaxDD
-52.39%**, terminal 1.59x (runner Sharpe = CAGR/vol convention).
Note (Nov 17, 2026, batch-D2): the TB3MS cash-leg publication-lag fix
moved tdseq_9 from 2.327% to 2.321% and tdseq_13 from 1.668% to 1.666%
(Sharpes 0.1624 → 0.1620 and 0.1599 → 0.1597); see the docstring and
the paper-map row (synced in PR #229).
Runner-before agreed with the honest equity to ~2e-16 (plain close-to-close X);
the encoding makes the agreement exact. `main()` writes `data/tdseq_validation.csv` with
per-mode CAGR/Sharpe/MaxDD, window, and setup/countdown counts
(columns: mode, n_setups9, n_countdowns13, start, end, plus stats).
Do NOT fabricate numbers.

## 10. Known deviations from the source

1. **Core 9/13 counts only** — perfection, TDST, intersection, and
   countdown qualifiers are omitted (A1; labeled reconstruction).
2. **Signals complete at close t; positions change at open t+1** (A2).
3. **Long-only adaptation** (A3): buy setup → 100% SPY, sell setup →
   100% BIL (DeMark's system is directional both ways).
4. **Opposite setup cancels an active countdown** (A4, per DeMark).
5. **Flat earns the T-bill rate** (TB3MS, forward-filled daily with a
   one-month publication lag since 2026-11-17 — see §3; A5).

## 11. Notes and ambiguity flags

1. **Run-break semantics:** a bar that fails the 4-bar-ago comparison
   resets the run to 0 (the `buy_run[i]`/`sell_run[i]` arrays are only
   assigned on qualifying bars and stay 0 otherwise). An exactly-flat
   bar (`c[i] == c[i−4]`) breaks both runs.
2. **Cash column vs cash rate (follow the CODE):** `B_d`'s cash column
   is named `BIL`, but the return it earns in both the file's own
   equity and `X_d` is the **TB3MS daily rate**, not BIL ETF returns
   (`cr = _load_cash_rate(dates)`; `X_d[CASH] = 1.0 + cr`). A rebuild
   must feed the T-bill rate through the `BIL`-named column.
3. `tdseq_13` mode: a fresh **sell setup** flattens the book even
   mid-buy-countdown (it also cancels the countdown per the §4.2
   state machine — consistent).

## 12. Panel contract

**No `prepare_panel` override — and effectively moot.** `run(S)`
calls `run_daily_direct(_load_spy_ohlc())`, self-loading the SPY OHLC
parquet and ignoring the runner's panel. The runner's default trim
therefore has no effect on this strategy. (The runner's declared
`yahoo: ["BIL", "SPY"]` data sources are not consumed by the file's
own path.)

## 13. Pseudocode

```
INPUT: SPY daily OHLC (self-loaded), TB3MS daily rate
# Setup (consecutive)
for i in 4..n-1:
    buy_run[i]  = buy_run[i-1]+1  if close[i] < close[i-4] else 0
    sell_run[i] = sell_run[i-1]+1 if close[i] > close[i-4] else 0
buy_setup_done  = first day buy_run reaches 9
sell_setup_done = first day sell_run reaches 9
# Countdown (non-consecutive)
on buy_setup_done[i]:  start buy countdown; cancel sell countdown
on sell_setup_done[i]: start sell countdown; cancel buy countdown
while buy countdown active:  if close[i] <= low[i-2]: count++; at 13 -> buy_cd_done[i], stop
while sell countdown active: if close[i] >= high[i-2]: count++; at 13 -> sell_cd_done[i], stop
# Positions (long-only state machine; decision at close t)
state = 0
for i in 0..n-1:
    tdseq_9:  if buy_setup_done[i]: state=1 elif sell_setup_done[i]: state=0
    tdseq_13: if buy_cd_done[i]: state=1 elif sell_cd_done[i] or sell_setup_done[i]: state=0
    w_spy[i] = state            # decision-date weights (runner shifts for execution)
B = [w_spy, 1-w_spy]; X_SPY = 1+spy returns; X_BIL = 1+TB3MS daily
```
