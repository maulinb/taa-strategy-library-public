# Implementation Spec — R-Breaker Intraday Trend+Reversal (daily-bar adaptation)

**File:** `strategy_rbreaker.py` (class `RBreaker`)
**Source:** R-Breaker intraday system — Chinese futures quant community
standard (文华财经 / 海通期货 built-in formula; Eike Busch /
futures-trading literature). Level formulas verified against the open
TradingView/community spec and the LuxAlgo R-Breaker indicator docs.
**Replication status:** LABELED RECONSTRUCTION + DAILY-BAR ADAPTATION.
The six level formulas are implemented verbatim; the intraday sequencing
is proxied at the daily level (documented adaptations below).
**Spec scope:** all three registry modes.

## 1. Modes

| Mode | Universe | Reversal overlay |
|---|---|---|
| `rbreaker_spy` | SPY | Yes (full: trend + reversal) |
| `rbreaker_spy_trend` | SPY | No (breakout-only control) |
| `rbreaker_6etf` | EW SPY/EFA/GLD/TLT/USO/VNQ | Yes (full) |

**Unusual registry shape (flagged):** `MODE_REGISTRY` maps mode name →
the `RBreaker` CLASS (not a parameter dict). `from_registry(mode)` validates
membership and constructs `cls(mode=mode)`; the mode string drives all
behavior inside `__init__`. Per-algorithm roles: SPY modes hold
`["SPY", "CASH"]`; 6-ETF mode holds `ETF6 + ["CASH"]` where
`ETF6 = ["SPY", "EFA", "GLD", "TLT", "USO", "VNQ"]` (OHLC parquet coverage).
The cash leg is the French daily risk-free rate (not BIL).

## 2. Data inputs and point-in-time timing

- **OHLC:** `data/turtle_etf_ohlc.parquet` (MultiIndex `(ticker, field)`
  with `Open/High/Low/Close/Adj Close`), self-loaded; **dividend-adjusted**
  via the AdjClose/Close factor applied to all four fields.
- **Cash rate:** `data/french_rf_daily.parquet` via `taa_common.loaders.read_french_rf`.
- Panels are intersected across the mode's ETFs (common trading calendar).

## 3. The six levels (from the PRIOR day's H/L/C — known at close t−1)

```
pivot  = (H + L + C) / 3
Bbreak = H + 2*(pivot - L)     # breakout buy
Ssetup = pivot + (H - L)       # observe sell
Senter = 2*pivot - L           # reverse sell
Benter = 2*pivot - H           # reverse buy
Bsetup = pivot - (H - L)       # observe buy
Sbreak = L - 2*(H - pivot)     # breakout sell
```

Level stack is algebraically consistent:
Bbreak > Ssetup > Senter and Benter > Bsetup > Sbreak, always.

## 4. Daily-bar state machine (per ETF)

Levels are built from day t−1's H/L/C; day t's high/low/close are tested at
close t; the resulting position is HELD DURING day t+1.

1. **Trend leg:** if `H_t ≥ Bbreak` → long (+1); elif `L_t ≤ Sbreak` →
   short (−1); else keep the prior position.
2. **Reversal overlay** (full modes only), evaluated AFTER the trend leg so
   a failed breakout flips the position, as in the classic:
   - if `H_t ≥ Ssetup` AND `C_t < Senter` → short (−1) — the trap is set
     (extreme touched) then price closes back through the reversal level;
   - elif `L_t ≤ Bsetup` AND `C_t > Benter` → long (+1).
3. Flat (0) only before the first signal; otherwise always in the market
   (±1) in full mode. The breakout-only mode holds ±1/0 (no reversal flips).
4. Days with NaN levels keep the prior position.

## 5. Execution, returns, and weight encoding

- **Returns are open-to-open:** `X[d] = Open_{d+1} / Open_d` (FORWARD
  ratio). The position held during day d is entered at open d (from the
  signal at close d−1) and marked at open d+1. The backward ratio
  `O_d/O_{d−1}` would credit the pre-entry overnight gap — a one-day
  lookahead (caught Oct 12 2026: it printed Sharpe > 3). Last bar → 1.0.
- **Weight encoding — TIMING NOTE (Oct 13 2026 audit):** `pos[d]` is the
  position HELD during day d, so `B` encodes it at index **d−1**
  (`pos.shift(-1)`, last bar → 0) — the repo runner's `B.shift(1)` then
  holds it during day d exactly as designed. Before this fix B carried
  `pos[d]` at index d and the runner held every position one day late —
  material on a daily breakout system.
- **6-ETF mode:** each ETF's signed position is divided by n (equal
  weight); cash = `1 − Σ|positions|`; the cash leg earns the French daily
  risk-free rate. Signed positions sum to within [−1, +1]; the remainder
  is cash.
- `B_d[t]` columns: one per ETF (signed position/n) + `CASH`.

## 6. Warmup and start of track record

- Warmup is one trading day (levels need t−1); the track record starts at
  the first bar with a prior day in the intersected calendar.
- Reference track record: **1993-02 → 2026-10** (SPY modes).
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` —
  the contract is effectively MOOT. `run(S)` **ignores the runner's panel
  entirely** (`run_daily_direct()` self-loads OHLC + risk-free rate). The
  runner's trim never applies.

## 7. Reference results (for validation, not for fitting)

From the file docstring (SPY full mode, 1993-02 → 2026-10):

- `rbreaker_spy` (full): **−5.84% CAGR** (documented negative).
- `rbreaker_spy_trend` (breakout-only control): **−2.99% CAGR** — beats
  the full system; the reversal overlay subtracts value at daily scale.
- Full-mode MaxDD: **−88.4%** (Jul 1995 → trough Feb 2026), never recovered
  in-sample.

**MECHANISM NUMBERS (flagged ambiguity):** the Oct-13 TIMING NOTE says
"validated design vs published numbers differed: e.g. rbreaker_spy −5.84%
vs −3.42% CAGR" without stating which figure is the corrected design and
which is the lagged runner path. The DRAWDOWN ANATOMY section (observed,
post-fix) attributes **−5.84%** to the full system, so −5.84% is taken as
the corrected-design figure. No published return figure is replicated
(community strategy); mechanism checks used: breakout hit-rate, reversal
rescue rate.

**Interpretation (docstring):** the symmetric long/short system shorts
equity indices ~half the time across a multi-decade bull market; the daily
bar cannot distinguish a clean intraday breakout from a trap (trend trigger
and reversal condition can fire on the same bar; reversal priority then
flips against gap-and-go days). Most "failed breakouts" identified from
daily H/L/C appear to have been continuations the next day. R-Breaker's
edge is intraday sequencing; compressed to daily bars the trap detection
misfires. Documented negative.

## 8. Rebalance schedule

- **Rebalance frequency:** daily — the position is re-evaluated at every
  close and held from the next open. No calendar rebalance.

## 9. Known deviations from the source (documented adaptations)

1. The library has daily bars only: intraday sequencing is proxied at the
   daily level — levels from day t−1, day-t H/L/C tested at close t.
2. The position is held from open t+1 until the next signal (rather than
   intraday flat-at-close), with open-to-open returns, exact for next-open
   execution.
3. Cash leg is the French daily risk-free rate.

## 10. Ambiguity flags

1. **`MODE_REGISTRY` maps to a class**, not parameter dicts — builders
   replicating the registry pattern should use per-mode param dicts instead.
2. **−5.84% vs −3.42%** in the timing note: which is design vs lagged path
   is unstated; −5.84% is used as the corrected figure per the drawdown
   section.
3. **Same-bar conflicts:** when the trend trigger and the reversal
   condition both fire on one daily bar, the reversal wins (evaluated
   second). This is the code's ordering choice.
4. The `CASH` column is a synthetic cash leg (French RF), not a ticker.

## 11. Pseudocode

```
INPUT: dividend-adjusted daily O/H/L/C per ETF (turtle_etf_ohlc.parquet),
       French daily risk-free rate rf
for each ETF:
    lv[d] = six levels from H/L/C of day d-1
    cur = 0
    for each day d (0..N-2):
        if H[d] >= bbreak[d]:      cur = +1
        elif L[d] <= sbreak[d]:    cur = -1
        if full mode:
            if H[d] >= ssetup[d] and C[d] < senter[d]:  cur = -1
            elif L[d] <= bsetup[d] and C[d] > benter[d]: cur = +1
        pos[d+1] = cur          # position HELD during day d+1
    X[d] = O[d+1]/O[d]          # open-to-open; last bar 1.0
    B[t] = pos[t+1] / n         # encoded at d-1 so runner's shift(1) holds during d
cash: X = 1 + rf;  B_CASH = 1 - Σ|B_etf|
r(d) = Σ_i B_i(d-1) * (X_i(d) - 1)     # via runner shift
```
