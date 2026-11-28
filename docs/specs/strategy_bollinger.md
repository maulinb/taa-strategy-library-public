# Implementation Spec — Bollinger Bands systems (je-suis-tm reconstruction)

**File:** `strategy_bollinger.py` (class `BollingerBands`)
**Source:** je-suis-tm/quant-trading, "Bollinger Bands Pattern Recognition
backtest.py" (https://github.com/je-suis-tm/quant-trading), 2018.
Replication status: LABELED RECONSTRUCTION. Implements John Bollinger's
bands (SMA20 ± 2σ) plus a "Bottom W" double-bottom pattern recognizer.
**Spec scope:** the three registry modes below. The file contains no other
strategy classes.

## 1. Modes

| Mode | Rule | Cash leg |
|---|---|---|
| `bb_revert` | Long SPY when Close < lower band; exit to BIL when Close > mid band | BIL |
| `bb_breakout` | Long SPY when Close > upper band; exit to BIL when Close < mid band | BIL |
| `bb_wpattern` | Long SPY for 20 trading days after a confirmed Bottom-W double bottom; else BIL | BIL |

All three modes: `window=20`, `num_std=2.0`, SPY/BIL binary.

## 2. Universe (exact tickers and roles)

`{"equity": "SPY", "cash": "BIL"}`. Bands are computed from SPY daily closes
only; BIL prices the idle-cash leg. The self-loaded panel is
`data/turtle_etf_ohlc.parquet` (via `_ticker_ohlc`); when the runner passes a
daily panel, only the SPY close column is used (`dropna()`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (SPY). Signal logic uses data through
  close *t* only — Convention A: `B_d[t]` = weights decided at close *t*;
  the runner's `B.shift(1)` applies the one-day execution lag (fixed
  2026-10-13; the old in-code shift double-shifted).
- **Signal calendar:** daily. Bands are rolling statistics; signals are
  evaluated on every trading day.
- **No forward-fill of prices in the signal path** — closes are taken as-is
  (`dropna()`d).

## 4. Signal computation (per signal date T)

Let C(t) be the SPY close on day *t*.

**Bands (all modes):**
- `mid(t)` = 20-day simple moving average of C through *t*
  (`rolling(20).mean()`).
- `std(t)` = 20-day rolling sample standard deviation of C
  (pandas `rolling(20).std()`, ddof=1).
- `upper(t) = mid(t) + 2.0·std(t)`; `lower(t) = mid(t) − 2.0·std(t)`.

**Mode `bb_revert` (state machine):**
- Enter (long SPY) when not in position and C(t) < lower(t).
- Exit (to BIL) when in position and C(t) > mid(t).
- Comparisons are strict. Once set, the position persists through days that
  trigger neither condition.

**Mode `bb_breakout` (state machine):**
- Enter when not in position and C(t) > upper(t).
- Exit when in position and C(t) < mid(t).
- Strict comparisons; position persists between triggers.

**Mode `bb_wpattern` (Bottom-W detector), per day *t*:**
- Window: 75 trading days. Breakout required at *t*: C(t) > upper(t);
  else no pattern at *t*.
- Second bottom: scan m = t−1, t−2, …, t−74; take the FIRST m with
  C(m) ≤ lower(m).
- Middle peak: over seg = C(m..t−1) (values only, inclusive of m, exclusive
  of t), peak index = m + argmax(seg). Require the peak to be "near" the
  mid band: |seg_peak − mid_peak| ≤ 0.5 · |mid_peak − lower_peak|
  (indices relative to m). If violated, abandon this m and keep scanning
  (the `continue` moves to the next-earlier m — no, re-read: the
  `continue` is inside the `for m` loop, so a failed peak moves to the
  next m).
- First bottom: scan k = m−1, …, t−74 (note the lower bound uses
  `i − period`, i.e. *t−75*, not m−75); take the FIRST k with
  C(k) ≤ lower(k) AND C(k) < C(m) (strictly lower low).
- If found: pattern at *t* = True.
- All comparisons use data ≤ *t* (no lookahead). Band values at m, k, and
  the peak use that day's own band rows.
- Position: 1.0 (long SPY) on any day within 20 trading days of a pattern
  detection (`wpat.rolling(20, min_periods=1).max() > 0`), else 0.0.
  Note: a detection at *t* keeps the position through *t+19*.

## 5. Portfolio construction (per signal date T)

- Position weight `w(t)` ∈ {0.0, 1.0} (revert/breakout) or {0.0, 1.0}
  (wpattern, as above).
- SPY weight = w(t); BIL weight = 1 − w(t). Binary, always sums to 1.0
  (once bands are valid).
- Days with NaN mid band (first 19 days): weights are dropped — the weight
  matrix is trimmed to start at the first day the equity weight is non-NaN.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Band touches | Strict inequalities throughout (`<`, `>`, `≤` as stated in §4) |
| W-pattern m/k scans | First (most recent) qualifying day wins; scans run newest→oldest |
| Peak-vs-mid distance | Must be ≤ half the mid-to-lower distance; equality passes |
| First bottom | Must touch lower band AND close strictly below the second bottom |
| NaN bands | No position signal at all (matrix trimmed at first valid day) |

## 7. Gates/filters

None. The only exits are the per-mode rules above. There is no regime
gate, no volatility filter, no minimum-holding rule.

## 8. Warmup, validity, and start of track record

- 20-trading-day band warmup: first valid signal at day 20 of the price
  panel. (75-day W warmup for `bb_wpattern` detections; position additionally
  held 20 days.)
- `min_history_months=12` on the Algo base (not binding in practice — the
  20-day band warmup governs).
- Track record starts at the first day with a non-NaN equity weight
  (matrix trimmed there; BIL-filled daily returns follow).
- **Panel contract (Oct 18, 2026):** default (runner trims to the common
  valid period) — sufficient. The 20-day rolling window needs only 20 days
  of pre-signal history, so the default trim costs at most 19 trading days
  of warmup and changes no live signal. Additionally, when invoked via
  `run()` (no panel) the class **self-loads** `data/turtle_etf_ohlc.parquet`
  and ignores the runner panel entirely. No override required; no
  follow-up pending.

## 9. Rebalance schedule and execution timing

- **Frequency:** daily, event-driven by the state machines above.
- **Signal → execution:** Convention A — the signal decided at close *t*
  is carried in `B_d[t]`; the runner's `B.shift(1)` applies the one-day
  execution lag (trade executes on the next trading day's return). No
  lookahead; no additional in-code lag (the 2026-10-13 fix removed the
  stacking shift).
- Between triggers, positions are held unchanged.

## 10. Worked example (`bb_revert`)

Suppose over the last 20 closes the mean is $500 and the (ddof=1) std is
$12. Then mid = $500, upper = $524, lower = $476.
- Day T: close = $470 < $476 → enter: SPY weight 1.0 from next day.
- Day T+5: close = $503 > $500 (and > $476) → exit condition C > mid
  fires → BIL weight 1.0 from the next day.
If instead the close hovered at $480 (below lower but… already in
position), the position stays long — the state machine does not re-enter
or exit until C(t) > mid(t).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_bollinger.py`; strategy run path uses the runner panel):

- `bb_revert`: **5.65% CAGR / 0.48 Sharpe / −36.38% MaxDD**
  (1993-02-26 → 2026-10-16).
- `bb_breakout`: **1.57% CAGR / 0.26 Sharpe / −27.44% MaxDD**
  (1993-02-26 → 2026-10-16).
- `bb_wpattern`: **0.91% CAGR / 0.50 Sharpe / −5.59% MaxDD**
  (1993-02-26 → 2026-10-16).

Note: the code docstring's `main()`-measured figures (6.02%/0.508/−36.58%
etc., from `data/bollinger_validation_20261012.csv`) pre-date the
2026-10-13 double-shift fix and are superseded by the runner numbers
above; the docstring is marked "needs review" on those figures.

## 12. Known deviations from the source

1. **Next-day execution:** je-suis-tm's script trades at the signal close;
   we apply the signal to the next trading day (library-wide no-lookahead
   convention).
2. **BIL cash leg:** the original script's cash handling is informal; we
   park idle in BIL.
3. **SPY only:** the source script is a single-symbol backtest template;
   we fix the symbol to SPY.
4. **W-pattern:** our clean-room implementation of the described
   4-condition logic; the 75-day window and 0.5 peak tolerance are our
   codification choices.

## 13. Pseudocode

```
INPUT: daily SPY close series C
for each day t:
    mid[t]  = mean(C[t-19..t])          # rolling(20).mean()
    std[t]  = stddev(C[t-19..t], ddof=1)
    upper[t] = mid[t] + 2*std[t]
    lower[t] = mid[t] - 2*std[t]
    # modes:
    # bb_revert:    state machine: enter if C[t] < lower[t]; exit if C[t] > mid[t]
    # bb_breakout:  state machine: enter if C[t] > upper[t]; exit if C[t] < mid[t]
    # bb_wpattern:
    #   if C[t] > upper[t]:
    #       for m in t-1 .. t-74:
    #           if C[m] <= lower[m]:
    #               peak = argmax(C[m..t-1]); require |C[peak]-mid[peak]| <= 0.5*|mid[peak]-lower[peak]| else try next m
    #               for k in m-1 .. t-75:
    #                   if C[k] <= lower[k] and C[k] < C[m]: pattern[t] = True; break
    #               break
    #   pos[t] = 1 if any pattern in t-19..t else 0
w[t] = pos[t] (1.0/0.0); B[SPY,t] = w[t]; B[BIL,t] = 1 - w[t]
trim leading rows where mid is NaN
weights decided at close t; effective on the next trading day (runner shift)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none material (peak-scan `continue` semantics verified by reading the
loop; W first-bottom lower bound uses t−75, not m−75, as coded).
