# Implementation Spec — 2-Year Note FOMC Trend

**File:** `strategy_2ytrend.py` (class `TwoYTrend`)
**Source:** Cyril Dujava, Quantpedia (2026), "2-Year Notes Momentum:
Extracting Term Structure Anomalies from FOMC Cycles" (sample July 1990 –
January 2026). Snapshot: `docs/literature/web/2ytrend-quantpedia/paper-page.pdf`.
**Replication status:** rules verified from the full article text.
**Spec scope:** the single registry mode `2ytrend` (the article's headline
long-short ROC-12M rule). The article's long-only / short-only variants and
the other lookback horizons are article context, not implemented modes.

## 1. Modes

| Mode | Rule | Lookback | Implementation |
|---|---|---|---|
| `2ytrend` | Long/short on 12-month rate of change | 12 months (`lookback_months=12`) | Long-only never; short-only never; always ±1 |

Registry parameters: `variant="roc"`, `implementation="long-short"`,
`lookback_months=12`. Constructor default `min_history_months =
lookback_months + 1 = 13`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `note` | SHY | 1–3Y Treasury ETF as the CME 2-Year Note futures (TU1) proxy |

Single-ticker universe. `investable = ["SHY"]` (sorted). DATA_SOURCES
declares yahoo: ["SHY"] only.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted). Signal computed on
  **month-end closes**: the last row with any data in each calendar month
  (`groupby(to_period("M")).tail(1)` on rows with `notna().any(axis=1)`),
  forward-filled (`.ffill()`) across month-ends (article's end-of-month
  sampling convention).
- **`run(S)` self-trims first:** `S_clean, _ =
  self.strip_until_all_tickers_valid(S)` — rows before the first date on
  which ALL panel columns are non-NaN are dropped. With the single-ticker
  SHY panel this equals trimming to SHY's inception.
- All signal computation happens on the stripped panel; the 12-month ROC
  is strictly causal (month-end t vs month-end t−12, both known at t).

## 4. Signal computation (per signal date T = month-end)

Let C(T) = SHY month-end close at T.

ROC12(T) = C(T) / C(T−12) − 1

i.e. the trailing 12-month cumulative return, requiring W+1 = 13
month-end closes (the code requires `i ≥ W` and non-NaN ROC; warmup
month-ends emit zero weight).

Position rule (the article's long-short ROC rule):
- ROC12(T) > 0 → **+1.0** (long SHY)
- ROC12(T) ≤ 0 → **−1.0** (short SHY)

Never flat, never cash. The comparison is strict `> 0`: an ROC of exactly
0.0 goes short.

## 5. Portfolio construction (per signal date T)

Single-asset long/short: weight ±1.0 on SHY. No leverage cap other than
±1; no cash leg. Weights trivially "sum" to ±1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| ROC exactly 0.0 | strict `> 0` → short (−1) |
| NaN ROC (warmup) | zero weight (no position), never a guess |
| Month-end label vs trading day | signal dates are the last tradable-day rows, then `.ffill()`ed — a missing month-end close carries the prior month's close forward |

## 7. Gates/filters

None. The rule is always invested (±1); there is no volatility filter, no
FOMC-calendar input (per file docstring: "'Cycle-aware' is the mechanism
story … the rule itself is pure price momentum"), and no cash state.

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 month-end closes (W+1). First live signal at the 13th
  month-end of the stripped panel: 2003-07-31 in the reference data
  (SHY starts 2002-07-30).
- `run_daily_direct` raises `ValueError` if no valid signals exist.
- The track record starts at the first live month-end; monthly weights
  are forward-filled onto the daily index from there.
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: the only column is SHY, so the pre-trim and the
  strategy's own `strip_until_all_tickers_valid` trim to the same date
  (SHY's inception). There is no pre-trim history to destroy — SHY has no
  data before its own inception — and the 13-month warmup is counted on
  valid month-ends either way. Nothing the signal needs is removed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end signal date.
- **Signal → execution:** Convention A — the month-end-T decision is
  recorded at T; the runner's `B.shift(1)` applies the one-trading-day
  execution lag (effective T+1, no lookahead).
- **Between signals:** ±1.0 held constant (forward-filled daily).

## 10. Worked example

Month-end closes of SHY (hypothetical): C(T−12) = 82.10, C(T) = 83.45.
ROC12 = 83.45/82.10 − 1 = +1.64% > 0 → **+1.0 SHY** (long) for the next
month. If instead C(T) = 81.90: ROC12 = −0.24% → **−1.0 SHY** (short).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

| Mode | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| `2ytrend` | 2.05% | 1.38 | −3.17% | 2003-07-31 → 2026-10-16 |

(File docstring validation on the SHY proxy measured 2026-10-13:
+1.94% / 1.51 / −3.58%, 2003-07-31 → 2026-10-13 — directionally
consistent; Sharpe differs because the article computes Sharpe at 0%
risk-free while the library uses its default.)

## 12. Known deviations from the article

1. **Instrument:** SHY ETF proxy instead of CME TU1 futures — sample
   starts 2002 (not 1990), ETF total returns (roll yield mechanical),
   **no futures leverage** (the article is explicit that leverage is
   what makes front-end trend economically meaningful; our unlevered
   figures understate the article's return scale).
2. **Single mode:** only the headline long-short ROC-12M rule; the
   article's full lookback × implementation battery is not implemented.
3. **Execution:** article evaluates at EOM closing prices; we apply the
   library's T+1 execution convention (one trading-day lag).
4. **Sharpe:** article uses 0% risk-free; library `compute_stats`
   default — compare Sharpe levels with care.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P with column SHY
S = strip rows before first date all columns of P are non-NaN   # SHY inception
M = month-end closes of SHY on S (last tradable-day row per month, ffill)
for i, T in enumerate(M) (chronological):
    if i < 12 or C(T)/C(T−12) is NaN:  emit 0; continue
    ROC = C(T)/C(T−12) − 1
    w = +1.0 if ROC > 0 else −1.0        # strict >; exactly 0 → short
    emit w at T
forward-fill monthly weights onto the daily index from the first live T;
effective from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = w(d−1) × (SHY(d)/SHY(d−1) − 1)
```
