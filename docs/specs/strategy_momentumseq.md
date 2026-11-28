# Implementation Spec — Momentum Sequence (TradingView "Herman" reconstruction)

**File:** `strategy_momentumseq.py` (class `MomentumSeq`)
**Source:** TradingView, "Momentum Sequence Strategy+ [Herman]" by helmans13
(Pine Script v6, 2026) — open-source indicator.
**Replication status:** LABELED RECONSTRUCTION — faithful port of the
candle-sequence logic with next-open execution and a BIL cash leg. No published
CAGR/Sharpe to validate against (author presents it as a research tool, not an
optimized system).
**Spec scope:** the four registry modes on `MomentumSeq`. Per-mode validation
CSV: `data/momentumseq_validation_20261012.csv`.

## 1. Modes

| Mode | n_follow (N) | r_mult | allow_short | Description |
|---|---|---|---|---|
| `seq5_long` | 5 | 1.5 | No | long-only: bearish main + 5 rising bullish candles, 1.5R target |
| `seq3_long` | 3 | 1.5 | No | long-only, 3-candle sequence, 1.5R target |
| `seq5_both` | 5 | 1.5 | Yes | long+short: 5-candle sequences both directions |
| `seq5_long_2r` | 5 | 2.0 | No | long-only, 2R target |

All modes share `MAX_HOLD_DAYS = 20` (module-level).

## 2. Universe (exact tickers and roles)

Every registry entry carries an identical `tickers` dict:
`{equity: SPY, cash: BIL}`. The class reads roles from the dict
(`self.equity`, `self.cash`). `investable = [SPY, BIL]` (set after weights
compute; initialized empty).

## 3. Data inputs and point-in-time timing

- **OHLC:** self-loaded from `data/turtle_etf_ohlc.parquet`
  (`DATA_SOURCES["parquet"]`) when no panel is passed; **true daily OHLC** for
  SPY — the sequence logic needs real opens/highs/lows. Cash-leg returns come
  from `data/taa_prices.csv` BIL closes.
- **Runner-panel path (reduced fidelity):** if `prices_daily` is passed,
  OHLC is synthesized from closes (`_ohlc_from_closes`: O=H=L=C), and the
  docstring flags "pattern fidelity is reduced vs true OHLC (fixture mode)."
- **One position at a time**; signal completes at close t → **enter at the
  open of t+1** (next-open execution, §5).

## 4. Signal computation — sequence detection (no lookahead)

Evaluated on each daily bar t (loop starts at bar N; first 60 bars are NaN'd
as warmup — `w.iloc[:60] = np.nan`):

**Long sequence completing at bar t:**
- bar t−N is **bearish** (close < open);
- bars t−N+1 … t are **all bullish** (close > open);
- each of those closes is **strictly above the prior close**
  (monotonic rising closes — stricter than "N up candles");
- **every one of their lows is strictly above bar t−N's low** (the "protected
  extreme": the Main Candle's low must hold through the whole confirmation
  sequence, else the setup is void).

**Short sequence** is the exact mirror (bullish main candle; N bearish candles
with monotonically falling closes; all highs strictly below the main candle's
high). Evaluated only when `allow_short` is true.

**Position management (day-by-day simulation):**
- Signal completing at close t−1 → enter at **open of day t** (k is "today";
  decisions use data through close k−1).
- **Stop:** long → Main Candle's low; short → Main Candle's high.
- **Target:** long → `entry + r_mult × (entry − stop)`; short → mirror.
  **Measured from the actual next-open entry**, not from the signal candle's
  close (the original measures from the signal close — labeled deviation).
- During the holding period, each day's bar is checked for stop/target;
  additionally the position is force-closed after **20 trading days**
  (`MAX_HOLD_DAYS`) — a library addition so sideways positions don't sit
  forever (the original holds until stop/target).
- Entry requires `risk > 0` (stop strictly below entry for longs; skipped
  otherwise).

## 5. Execution timing and return accounting

- `w[k]` = position **held during day k** (+1 long, −1 short, 0 flat), entered
  at day k's open on the prior close's signal.
- Convention-A alignment: `w_aligned = w.shift(-1)` so the runner's
  `B.shift(1)` credits day k's close-to-close return to the position held
  that day. **The entry is at the open; close-to-close is the documented proxy
  for the open-to-close holding period.** (Oct 13, 2026 note: the shift
  direction was corrected — previously the runner credited the *next* day's
  return.)
- B columns: `[SPY, BIL]`; short: `SPY = −1`, `BIL = 2.0` (short proceeds held
  in cash); long: `SPY = +1`, `BIL = 0`; flat: `0 / 1`.
- **Weekend handling:** weekend rows are dropped BEFORE `pct_change`
  (SPY/BIL are NaN on weekends, so Monday pct_change would be NaN→filled to
  1.0, zeroing ~12 years of Monday P&L — explicitly guarded).

## 6. Costs

No explicit transaction-cost model. Positions are infrequent (sequences are
rare on daily SPY — the strategy sits in cash most of the time).

## 7. Panel contract

Does NOT override `Algo.prepare_panel` — but the contract is **effectively
moot**: `run(S)` ignores its argument and calls `run_daily_direct(None)`,
which self-loads `turtle_etf_ohlc.parquet` + `taa_prices.csv`. The runner's
trim never touches the strategy's data.

## 8. Reference results (for validation, not for fitting)

From the module docstring's DRAWDOWN ANATOMY (standalone `main()` path,
`res.B.shift(1)`, `data/momentumseq_validation_20261012.csv`):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `seq5_long` | 1.67% | 0.506 | −11.74% |
| `seq3_long` | 4.31% | 0.693 | −15.95% |
| `seq5_both` | 1.21% | 0.181 | −23.70% |
| `seq5_long_2r` | (see CSV) | | |

- **STALE warning:** these figures are dated 2026-10-12, but the docstring
  records a timing fix on **2026-10-13** ("B now shifted back one day … was
  crediting the next day"). The 10-12 figures predate that fix — **re-run
  before quoting**.
- Author's lesson: candle-sequence patterns on a broad index ETF are too
  infrequent and weak to beat buy-and-hold; may work better cross-sectionally.

## 9. Pseudocode

```
INPUT: true daily OHLC for SPY (parquet); BIL daily closes
for each bar t >= N (warmup: first 60 bars NaN):
    if bar t-N bearish AND bars t-N+1..t all bullish with strictly rising
       closes AND all their lows > bar t-N's low:
           long signal completes at close t
    (mirror for short, if allow_short)
simulate daily:
    signal at close t-1 → enter at open t: entry=o[t], stop=main_low[t-1],
                          target=entry + r_mult*(entry − stop)
    while in position: exit if today's low ≤ stop, today's high ≥ target,
                       or hold_days ≥ 20
B[SPY] = +1/−1/0 shifted -1 day for Convention A; B[BIL] = 2 (short) / 1−|w| / 1
X from SPY/BIL closes (weekends dropped before pct_change)
```

## 10. Known deviations / maintenance notes

1. **Next-open execution throughout** — signal completes at close t, entry at
   open t+1 (the original notes its own fill-price vs target-calculation gap).
2. **BIL cash leg when flat** (original is always in/out of the single
   instrument).
3. **SPY daily only** (original is timeframe-agnostic).
4. **20-day max-hold cap** (original holds until stop/target) — library
   addition.
5. **Target measured from next-open entry**, not the signal candle's close.
6. The class declares `min_history_months=12` but the working warmup is the
   `w.iloc[:60] = NaN` line (60 trading days) in `_compute_weights`.
