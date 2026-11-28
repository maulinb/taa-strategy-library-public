# Implementation Spec — Asymmetric Moving-Average Crossover (Chu 2017)

**File:** `strategy_asymma.py` (class `AsymmetricMA`)
**Source:** Chu, "Asymmetry between Uptrend and Downtrend Identification: A Tale of
Moving Average Trading Strategy" (SSRN 2903855, 2017), via Quantpedia post
"Analysis of Asymmetrical Moving Average for Buy/Sell Signals" (16 March 2017).
**Replication status:** LABELED RECONSTRUCTION of the paper's core rule. The paper
reports average-return-of-long-positions by (pl, ql) pair on 8 country indexes —
no single tradable CAGR/Sharpe/MaxDD to validate against.
**Spec scope:** the single mode `asymma` in `ASYMMA_MODE_REGISTRY` (= `MODE_REGISTRY`).
Unrelated to `strategy_asymmetric.py` (stress/VRP throttle) despite the similar
filename stem — a different asymmetry entirely.

## 1. Modes

| Mode | `buy_ma` (pl) | `sell_ma` (ql) | Rule |
|---|---|---|---|
| `asymma` | 120 | 6 | Enter SPY when close > 120-day SMA; exit to BIL when close < 6-day SMA; hysteresis between |
| `asymma_ext` | 120 | 6 | Same rule; exit to TBILL (DTB3-accrued) instead of BIL |

`buy_ma=120` is our choice from the paper's tested set {60, 90, 120, 150} (no
single winner named; 120 is the representative middle). `sell_ma=6` is the middle
of the paper's recommended 5–7. Both are mode parameters (overridable via
`from_registry` kwargs).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Meaning |
|---|---|---|
| `equity` | `SPY` | Risk-on asset |
| `cash` | `BIL` | Defensive leg when the fast exit fires |

DATA_SOURCES: yahoo `[BIL, SPY]`. If either is missing from `taa_prices.csv`
(the standalone fallback), `_load_prices` raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes. In the runner path `run_daily_direct(prices_daily)`
  uses the passed panel; standalone (`prices_daily=None`) loads
  `data/taa_prices.csv`.
- **Signal calendar:** a **daily** state machine evaluated on SPY daily closes
  (causal rolling MAs), **sampled monthly**: the portfolio holds, for each
  calendar month, the state as of the **last tradable day of that month**
  (`groupby(to_period("M")).tail(1)` on rows with any data).
- **No lookahead:** the state on day t uses only closes ≤ t; the monthly holding
  uses the last daily observation on or before the month-end.

## 4. Signal computation (per signal date T = month-end)

**Daily state machine** (on SPY closes, `px = closes.dropna()`):

1. `ma_buy = px.rolling(120).mean()`, `ma_sell = px.rolling(6).mean()`
   (default `min_periods` = window → warmup is NaN, never zero-filled).
2. Iterate trading days in order; skip days where close or either MA is NaN.
3. **Initialization** (first finite day): `state = 1.0` if `close > ma_buy`
   else `0.0` (avoids a long artificial flat).
4. **Transitions (strict comparisons):**
   - if `state == 0` and `close > ma_buy` → `state = 1` (slow entry: clear the
     long MA);
   - elif `state == 1` and `close < ma_sell` → `state = 0` (fast exit: lost
     the short MA);
   - otherwise the state persists — **hysteresis**: between SMA(6) and SMA(120)
     the prior regime is kept.
5. Forward-fill the daily state series.

**Monthly sampling:** for each month-end T ≥ `first_valid` (first finite state
date): `d` = last daily state observation ≤ T; if `state[d] == 1.0` → 100% SPY,
else → 100% BIL. Months before `first_valid` get zero weights.

## 5. Portfolio construction (per signal date T)

Binary: 100% SPY (risk-on) or 100% BIL (defensive). Weights always sum to 1.0
(hard error otherwise, `atol=1e-10`). Note the monthly frame is built over
`cols = sorted(set(px_daily.columns))` — the full panel column set — with only
the SPY/BIL columns ever nonzero.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Entry | strict `close > SMA(120)`; equality → no entry (hold) |
| Exit | strict `close < SMA(6)`; equality → no exit (hold) |
| Between the MAs | prior state persists (hysteresis band) |
| Initialization | from position at first finite MA date (no lookahead — uses only data ≤ that day) |

## 7. Gates/filters

None beyond the state machine itself (no vol filter, no trend overlay).

## 8. Warmup, validity, and start of track record

- **Warmup:** 120 trading days for `ma_buy` (declared `min_history_months=12`).
  Months before the first finite state date carry zero weights and are trimmed.
- **Validity:** a month-end signal exists iff the daily state is finite on or
  before that month-end.
- **Track record start:** the first active month-end; reference start
  **2007-11-30** (≈120 trading days after BIL's 2007-05-30 inception).
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner trims to the common
  valid period. Benign for this strategy: the 120-day MA warmup restarts at the
  trim date, but the trim date (BIL inception, 2007-05-30) is itself the binding
  data constraint on both the trimmed and untrimmed panels, so the first live
  signal date is identical either way — no consumable pre-trim history is
  destroyed. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The portfolio is set every month to the
  month-end state (a full rebalance even when the state is unchanged).
- **Signal → execution:** Convention A. `run_daily_direct` returns `B_d[t]` =
  weights decided at close t (monthly weights forward-filled to daily, no
  internal shift since the Oct-13 fix); the runner's `B.shift(1)` applies the
  one-day execution lag. `X_d` = daily gross returns from the panel.
- **Between signals:** weights held constant (forward-filled) until the next
  month-end.

## 10. Worked example

Daily closes (illustrative): SPY has been above its 120-day SMA for weeks
(`state = 1`, holding SPY). On day d, SPY closes 1.5% below its 6-day SMA
(`close < ma_sell`) → `state = 0` from d onward. At the next month-end T, the
last daily observation ≤ T has `state = 0` → the portfolio holds 100% BIL for
the whole next month, until a month-end whose state has flipped back to 1
(which requires a daily close back above the 120-day SMA first).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `asymma` | 2007-11-30 → 2026-10-16 | 6.64% | 0.70 | −18.71% |

(Strategy-specific: `data/asymma_validation.csv`.)

## 12. Known deviations from the paper

1. `pl=120` chosen from the paper's tested set {60, 90, 120, 150} (no single
   winner named).
2. **Monthly rebalance of a daily-evaluated state** — the paper trades on daily
   signals; we hold the month-end state for the month.
3. Long/flat only with BIL as the flat leg; the paper evaluates long positions
   with no short leg specified.
4. Applied to SPY (US) rather than the paper's 8-country panel.

## 13. Pseudocode

```
INPUT: daily closes P (SPY from panel; BIL for the cash leg)
px = SPY closes, dropna
ma_buy = px.rolling(120).mean(); ma_sell = px.rolling(6).mean()   # causal
state = NaN series on the daily index
for each trading day d in order (skip if close/ma_buy/ma_sell NaN):
    if first finite day: state[d] = 1 if px[d] > ma_buy[d] else 0
    elif state == 0 and px[d] > ma_buy[d]: state[d] = 1
    elif state == 1 and px[d] < ma_sell[d]: state[d] = 0
    else: state[d] = prior state
state = state.ffill()
M = last tradable day of each calendar month
for each T in M with T >= first finite state date:
    d = last daily observation <= T
    w = {SPY: 1.0} if state[d] == 1.0 else {BIL: 1.0}
    emit w                        # sums to 1.0
B_d = monthly weights forward-filled to daily; runner applies B.shift(1)
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `asymma_ext` | 1993-07-30->2026-11-23 | 7.00% / 0.7099 / -18.72% | +0.07pp | No discrepancy. |
