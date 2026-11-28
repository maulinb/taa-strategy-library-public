# Implementation Spec — Anomaly Orientation Timing (Anginer, Ray, Seyhun & Xu 2024)

**File:** `strategy_anomalyorient.py` (class `AnomalyOrient`)
**Source:** Anginer, D., Ray, S., Seyhun, H.N. & Xu, Z. (2024), "Expensive anomalies and the cross-section of stock returns" (title reconstructed from abstract), Journal of Empirical Finance 75: 101440 (doi: 10.1016/j.jempfin.2023.101440).
**Replication status:** LABELED RECONSTRUCTION — built from the paper's abstract/headline claims only (full text not available). Do NOT attribute specific thresholds, anomaly sets, or results to Anginer et al.
**Spec scope:** both registry modes.

## 1. Modes

| Mode | Construction | Fallback / neutral |
|---|---|---|
| `anomalyorient_longonly` | 1/K on the LONG ETF of each favorable leg (K = # favorable) | K = 0 → 100% SHY |
| `anomalyorient_longshort` | Favorable leg: +1/4 long ETF, −1/4 short ETF; unfavorable: −1/4 / +1/4; neutral: flat | Net 0 possible; gross ≤ 2 |

Orientation windows (36m median, 12-1 momentum) are OUR labeled parameterization of "vs history"; the abstract gives no windows.

## 2. Universe (exact tickers and roles)

Four anomaly legs (all ETF-implementable long/short pairs in `LEGS`):
- **value:** long IWD / short IWF (HML proxy)
- **momentum:** long MTUM / short SPY (UMD proxy)
- **size:** long IWM / short SPY (SMB proxy)
- **profitability:** long QUAL / short SPY (RMW proxy)

Cash: **SHY**. There is no investment (CMA) leg — no clean single-ETF investment-factor proxy exists in the local panel (documented gap, not silent). `investable = {IWD, IWF, IWM, MTUM, QUAL, SHY, SPY}`.

## 3. Data inputs & point-in-time timing

- **Prices:** the strategy SELF-LOADS `data/taa_prices.csv` (`_load_data`), keeps only its 7 tickers, filters to trading weekdays (`weekday < 5`), then `.dropna()` → common valid history across all 7 (starts at QUAL's first valid date, ~2013-07-24). The runner's panel argument is IGNORED (`run(S=None)` loads the CSV regardless).
- **Signal calendar:** `trading_calendar.month_end(px, "last")` month-ends.
- **PIT:** the value-spread median uses strictly trailing 36 month-ends (`rolling(36, min_periods=36).median()`); the 12-1 momentum uses `ratio.shift(1)/ratio.shift(12) − 1`, i.e. data through T−1m only — no lookahead.

## 4. Signal computation (per signal date T = month-end)

Per leg i (long L, short S), all from daily closes:
1. cumret_L = (1 + daily simple returns).cumprod() from the first common valid date; cumret_S likewise.
2. rel_ratio_i = month-end(cumret_L / cumret_S) — the "value spread" (a relative-price ratio of the two ETFs, NOT a book-to-market spread).
3. cheap_i(T) = rel_ratio_i(T) < trailing-36-month median of the month-end ratio series (strict; min_periods=36).
4. mom_i(T) = rel_ratio_i(T−1m)/rel_ratio_i(T−12m) − 1 > 0 (12-1 on the spread; the T−1m skip avoids microstructure reversal).
5. ready_i(T) = median finite AND mom finite.

**Classification:**
- favorable_i = cheap_i AND mom_i > 0 → hold the leg
- unfavorable_i = NOT cheap_i AND mom_i < 0 → avoid (longonly) or REVERSE (longshort)
- otherwise → neutral (no position)

**Warmup:** if ANY leg is not ready at T, the whole month is skipped (zero weights). First ready month ≈ 2016-06-30 (36 months after the 2013-07 common start); the monthly frame is then cut at the first non-zero-sum row.

## 5. Portfolio construction

- **longonly:** w = 1/K on the LONG ETF of each favorable leg (K = # favorable); all-neutral → 100% SHY. Rows sum to 1.0.
- **longshort:** favorable → +1/4 long ETF, −1/4 short ETF; unfavorable → −1/4 long ETF, +1/4 short ETF; neutral → 0. Net can be non-zero (favorable count ≠ unfavorable count); gross ≤ 2×. No short rebate / no financing cost (engine semantics, same as strategy_bab.py — labeled).
- The strategy sat in SHY 60.6% of the time (longonly) and averaged 0.33x gross (longshort) in the measured window — mixed signals are common.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Spread exactly at the 36m median | Strict `<` → not cheap |
| Momentum exactly 0 | Strict `> 0` → not positive |
| `_orientation` stray line | `month_end(px, "last")` is computed twice; the second call is a no-op (code oddity, behaviorally inert) |
| `MODE_REGISTRY` | Initially `{k: None for k in MODE_PARAMS}`, replaced by `{k: AnomalyOrient …}` after the class definition; `from_registry` reads `MODE_PARAMS` directly, so the transient None mapping is inert |
| Month where any leg unready | Whole month skipped (zero weights) — conservative: one late leg delays all four |

## 7. Gates/filters

The orientation classification IS the filter — there is no separate gate. No volatility, drawdown, or regime overlay.

## 8. Warmup, validity, and start of track record

- **Warmup:** 36 months for the spread median + 12 months for the spread momentum, from the first common valid date (QUAL inception ~2013-07) → first signal 2016-06-30. (`min_history_months = 36 + 13` nominal.)
- **Track-record start:** longonly 2016-06-30 (SHY held from the first signal month); longshort 2016-07-29 (2016-06-30 was all-neutral → an all-zero month, trimmed from the record).
- **Panel contract:** SELF-LOAD — the strategy ignores the runner's panel entirely and loads `data/taa_prices.csv`. Pre-trim is N/A (nothing to trim; the CSV read defines the history). **Code follow-up pending:** the class does not set `SELF_LOADING = True`, so the runner pointlessly builds/downloads a panel for its declared tickers. Recommend declaring `SELF_LOADING = True` to match the actual behavior.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly. Signals at month-end close; new weights each month (including SHY↔legs and leg reversals).
- **Execution:** Convention A (2026-10-15 #136 fix) — `B[t]` = weights DECIDED at close t; the runner's `B.shift(1)` applies the one trading-day execution lag. (The inner `.shift(1)` used to bake the lag into the returned B, double-lagging by two days; fixed.) Positions earn from the next trading day's close (close-to-close; NOT next-open — ETF opens unavailable locally; labeled).

## 10. Worked example

Month-end T, 4 legs:
- value: ratio below 36m median (cheap), 12-1 spread return +4% (mom>0) → FAVORABLE
- momentum: ratio above median (expensive), 12-1 −3% → UNFAVORABLE
- size: cheap, 12-1 −2% → NEUTRAL (mixed)
- profitability: expensive, 12-1 +5% → NEUTRAL (mixed)
- longonly: 100% IWD (1 favorable leg).
- longshort: value +0.25 IWD / −0.25 IWF; momentum −0.25 MTUM / +0.25 SPY; size, profitability flat. Net +0.0 long/short per leg, gross 1.0×.
If all four were neutral: longonly → 100% SHY; longshort → all-zero (trimmed month).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_anomalyorient.py`):
- `anomalyorient_longonly`: **9.68% CAGR / 1.05 Sharpe / −19.17% MaxDD** (2016-06-30 → 2026-10-16)
- `anomalyorient_longshort`: **0.20% CAGR / 0.10 Sharpe / −5.61% MaxDD** (2016-07-29 → 2026-10-16)
Measured (standalone, 2026-10-14, `data/anomalyorient_validation_20261014.csv`): longonly MaxDD −19.17% (peak 2021-11-08 → trough 2023-03-13 — a grinding opportunity-cost bleed, not a crash: held equity legs through the 2022 derating, then sat in cash through the 2023–24 recovery); longshort MaxDD −5.61%. Honest verdict (docstring): vs SPY (15.40%/0.90/−33.72% same window) the longonly mode trades ~5.5pp of CAGR for a much smaller drawdown (Sharpe 1.08 vs 0.90 monthly); the longshort mode (0.23%/0.13) beats static equal-weight legs (−2.46%/−0.47) but is economically ~zero.

## 12. Known deviations

1. **ETF legs, not sorted portfolios:** legs are ETF pairs; the "value spread" is a relative-price ratio, not a B/M spread (all labeled).
2. **No CMA leg:** documented gap (no clean single-ETF investment-factor proxy).
3. **Windows are ours:** 36m median + 12-1 momentum are the implementation's labeled parameterization; the abstract gives none.
4. **Monthly rebalance; close-to-close execution** (ETF opens unavailable locally; labeled).
5. **No short rebate / financing cost** on the longshort mode (engine semantics; labeled).
6. **Full text unavailable:** built from abstract/headline claims only — do not attribute specifics to Anginer et al.

## 13. Pseudocode

```
INPUT: data/taa_prices.csv (self-loaded; runner panel ignored)
px = CSV for {IWD, IWF, IWM, MTUM, QUAL, SHY, SPY}, weekdays only, dropna → common valid history
for each leg (long L, short S):
    ratio = month_end(cumprod(1+daily_ret_L) / cumprod(1+daily_ret_S), "last")
    cheap(T)   = ratio(T) < trailing-36m median of ratio   # strictly trailing
    mom_pos(T) = ratio(T−1m)/ratio(T−12m) − 1 > 0           # 12-1 on the spread
for each month-end T:
    if any leg not ready(T):  emit zeros; continue
    fav   = legs with cheap AND mom_pos
    unfav = legs with (not cheap) AND (not mom_pos)
    longonly:   w = 1/|fav| on each fav leg's long ETF; |fav| = 0 → 100% SHY
    longshort:  fav: +1/4 L, −1/4 S;  unfav: −1/4 L, +1/4 S;  neutral: 0
drop leading all-zero months; forward-fill to daily
runner applies one-day execution lag; r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
