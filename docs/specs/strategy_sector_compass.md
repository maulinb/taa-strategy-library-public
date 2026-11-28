# Implementation Spec — Varadi Inflation Compass (Jul 2026)

**File:** `strategy_sector_compass.py` (class `CompassInflation`)
**Source:** David Varadi (Jul 2026, CSS Analytics; Sep 2026 BestFolio),
"The Inflation Compass Model".
URL: https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/
(PDF snapshot: `docs/literature/web/inflationcompass-cssanalytics/paper-page.pdf`,
2026-10-17).
**Replication status:** fully specified — "most precisely documented
regime rule in the survey". An independent replica
(github.com/hyunyulhenry/inflation_compass) confirms the spec.
**Spec scope:** the `CompassInflation` class and its single registry
mode (`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`).

## 1. Modes

| Mode | Rule |
|---|---|
| `compass_inflation` | Monthly 2×2 growth×inflation regime → one position (XLE / XLK / XLU / 50-50 XLP+IEF) |

Per-mode parameters (module constants):

| Parameter | Value | Meaning |
|---|---|---|
| `T5YIE_GATE` | 2.0 | inflation-on level gate (%) |
| `MOM_LB` | 60 | trading days for T5YIE momentum AND ratio-slope confirmation |
| `TREND_LB` | 200 | SPY trend window (trading days) |
| `COST_BPS` | 0.0002 | 2bps on turnover |

## 2. Universe (exact tickers and roles)

Roles are per-algorithm, declared in `_TICKERS`; the signal logic reads
only `self.config["tickers"]` (no ticker literals in logic):

| Role | Ticker | Use |
|---|---|---|
| `energy` | XLE | numerator basket (0.5); up/rising holding |
| `industrials` | XLI | numerator basket (1/6) |
| `financials` | XLF | numerator basket (1/6) |
| `materials` | XLB | numerator basket (1/6) |
| `utilities` | XLU | denominator basket (1/3); down/rising holding |
| `healthcare` | XLV | denominator basket (1/3) |
| `staples` | XLP | denominator basket (1/3); 50% of down/falling |
| `tech` | XLK | up/falling holding |
| `bond` | IEF | 50% of down/falling |
| `market` | SPY | growth leg (200d trend) |

Ratio recipe: `NUM_W = {energy: 0.5, industrials: 1/6, financials: 1/6,
materials: 1/6}`; `DEN_W = {utilities: 1/3, healthcare: 1/3,
staples: 1/3}`.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (`read_panel_parquet`); if `prices_daily` is supplied it is used for
  the sector legs instead.
- **T5YIE:** FRED daily 5-year breakeven series from
  `data/fred_t5yie.csv` (from 2003-01-02), forward-filled onto the
  trading-day calendar.
- **Broad prices:** SPY/IEF via **yfinance** (`load_broad_prices`),
  cached in-process only, never written to disk.
- **Signal calendar:** month-end signals on the **actual last trading
  days** of each month (`groupby(period).tail(1)`), not calendar
  month-end labels.

## 4. Signal computation (per month-end me)

**Step 1 — sector-ratio indicator (daily).** Per Varadi's Jul 2026
"The exact rules" (source correction 2026-10-11 — the initial build
weighted raw price LEVELS, a spec error now fixed):

- Weight basket DAILY RETURNS (not levels): `num_ret = Σ NUM_W·r`,
  `den_ret = Σ DEN_W·r`.
- Cumulate each to growth-of-$1 from inception:
  `cumpos = Π(1+num_ret)`, `cumneg = Π(1+den_ret)`.
- `ratio = cumpos / cumneg`.

**Step 2 — inflation-on.** ALL evaluated at the month-end close:

`inflation_on = (T5YIE > 2.0) AND (T5YIE_60d_mom > 0 OR ratio_60d_slope > 0)`

- `T5YIE_60d_mom = T5YIE(t) − T5YIE(t−60 trading days)` — LEVEL
  momentum, not return momentum (strict `> 0`).
- `ratio_60d_slope` = OLS slope of the daily ratio on a 0..59 time
  index over the trailing 60 trading days ending at me
  (`min_periods=60`); rising iff strictly `> 0`.
- Mapping "inflation-on" → the holdings table's "rising" row is our
  documented interpretation.

**Step 3 — growth-up.** `SPY close > 200-day SMA` at me
(`min_periods=200`; strict `>`).

**Step 4 — holdings (2×2, one position):**

| | inflation rising (on) | inflation falling (off) |
|---|---|---|
| growth up | **XLE 100%** | **XLK 100%** |
| growth down | **XLU 100%** | **50% XLP + 50% IEF** |

**T5YIE availability is required:** without it the inflation leg
cannot be evaluated — no silent default to "falling" through the
pre-2003 era (months failing any validity check are dropped).

## 5. Portfolio construction

Monthly target frame `Bm` (month-end rows; columns sorted:
IEF, XLE, XLK, XLP, XLU). Single position (or the 50/50 pair).
`run_daily_direct` forward-fills to daily (`B_d`); execution via the
runner/`AlgoResult` one-day shift (§9, with the §14 flag).

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| T5YIE exactly 2.0 | Off (strict `>`) |
| 60d T5YIE momentum exactly 0 | Not confirmed (strict `> 0`) |
| Ratio slope exactly 0 | Not rising (strict `> 0`) |
| SPY exactly at 200d SMA | Down (strict `>`) |
| T5YIE missing (pre-2003) | Month dropped (no silent "falling") |
| OR-confirmation | EITHER witness suffices; both stale keeps the gate open |

## 7. Costs

2bps on one-way turnover:
`turnover = B_d.diff().abs().sum(axis=1)/2`;
`port = (B_d·(X_d−1)).sum() − turnover·COST_BPS`
(computed on the file's own unshifted `B_d` — see §14).

## 8. Warmup, validity, and start of track record

- Binding: 200 trading days (SPY SMA) + 60 trading days (T5YIE
  momentum/slope) + T5YIE availability from 2003-01-02 → first valid
  month-end **2003-02-03** in the reference data.
- **Panel contract:** no `prepare_panel` override. The strategy
  **self-loads** the sector parquet + `fred_t5yie.csv` and downloads
  SPY/IEF via yfinance; a supplied `prices_daily` is used for the
  sector legs only. The runner panel contract is effectively moot.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end close. One position;
  the full book switches quadrants.
- **Signal → execution:** the docstring states month-end signals with
  **next-trading-day execution** (Convention A: the runner/`AlgoResult`
  applies `B.shift(1)`; Varadi's own sensitivity shows a 1-day delay
  costs 4.8pp CAGR vs his month-end-close base). See the §14 flag on
  the file's own `port_rets_` path.

## 10. Worked example

Month-end me = 2021-10-29. T5YIE = 2.55% (> 2.0 ✓);
T5YIE(t) − T5YIE(t−60) = +0.31pp (> 0 ✓) → inflation-on regardless of
the ratio slope. SPY close 4,613 > 200d SMA 4,280 → growth-up.
Quadrant: up/rising → **100% XLE** at the October close, held through
November (next-trading-day execution on the runner path).

If T5YIE = 1.8%: gate shut → "falling" column → XLK (if growth-up) or
50/50 XLP+IEF (if growth-down), irrespective of momentum/slope.

## 11. Reference results (for validation, not for fitting)

Docstring validation (re-run 2026-11-14, data to 2026-10-29; monthly;
2bps; POST the 2026-10-11 indicator fix and the 2026-11-14
Convention-A fix — standalone and runner paths now agree exactly):

| Sampling | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| daily-sampled (file's `main()` path) | 2003-01-31 → 2026-10-29 | **23.40%** | **1.21** | **−23.71%** |
| daily-sampled | → 2026-06-30 (Varadi's article window) | 23.48% | 1.22 | −23.59% |
| **monthly-sampled (Varadi's convention)** | 2003-01-31 → 2026-06-30 | **23.48%** | **1.41** | **−16.22%** |
| Varadi's own 2003–2026 backtest | — | 23.5% | 1.41 | −16.2% |

Monthly-sampled: exact match on all four headline statistics.
Year-by-year 2003–2025 matches his published table to ±0.2pp
(2020: +1.1pp; 2026H1: −1.8pp — data vintage).
The survey's "17.3%/0.98 (Feb 1951–2026)" is a different
window/construction (index/mutual-fund proxy chains + trailing-CPI
gauge pre-2003), not comparable.

Runner validation (trial 2026-11-14, 9 modes, 0 omitted):
2003-01-31 → 2026-11-13: 22.72% / 1.19 / −23.69% (was 22.49% /
1.18 / −23.69% on the Nov 11 run; the fix moves terminal +0.2%
on the common window — the runner move is mostly the 3-day tail
on the Nov 10–13 XLK rally). Runner CAGR differs from standalone
23.40% by the calendar-year annualization convention on
identical equities.

## 12. Known deviations from the source

1. "Inflation-on" mapped to the 2×2 table's "rising" row
   (interpretation, documented).
2. T5YIE momentum measured over 60 *trading* days on the FRED daily
   series; ratio slope = 60-trading-day OLS slope.
3. Costs 2bps (Varadi's base is month-end close, no stated costs).
4. Execution: next trading day on the runner path (Varadi's base is
   month-end close; his sensitivity: 1-day delay costs 4.8pp CAGR).

## 13. Pseudocode

```
INPUT: daily sector closes P; daily T5YIE y (ffilled); daily SPY, IEF
num_ret = 0.5*r_XLE + (r_XLI + r_XLF + r_XLB)/6      # daily, return-weighted
den_ret = (r_XLU + r_XLV + r_XLP)/3
ratio = cumprod(1+num_ret) / cumprod(1+den_ret)      # growth-of-$1 ratio
slope60 = OLS slope of ratio on 0..59 over trailing 60 trading days
y60 = y(t) - y(t-60)                                 # T5YIE level momentum
for each month-end me (last trading day):
    infl_on = (y(me) > 2.0) and (y60(me) > 0 or slope60(me) > 0)
    up      = SPY(me) > SMA200(SPY)(me)
    if y/slope/up any NaN: continue                  # no silent defaults
    Bm[me] = XLE  if up and infl_on
             XLK  if up and not infl_on
             XLU  if not up and infl_on
             0.5 XLP + 0.5 IEF  if not up and not infl_on
B_d = Bm forward-filled to daily
# runner/AlgoResult: B.shift(1) — positions from the next trading day
```

## 14. Notes / honest ambiguity flags

1. **Fixed 2026-11-14 (forensic audit batch 2):** `run_daily_direct`
   now shifts the decision weights once — `port = (B_d.shift(1) ·
   (X_d−1)).sum() − turnover·COST_BPS` — so the standalone path
   earns the decision day's return at the OLD weights and the new
   weights from the next trading day, exactly like the runner/
   `res.equity` path (verified: standalone == runner-equiv exactly,
   max abs diff 0.0). The audit's expectation that the documented
   numbers were "slightly optimistic" was backwards: on current data
   the fix RAISES the standalone CAGR (+0.32pp, 23.08% → 23.40%),
   because the same-day execution had been slightly pessimistic.
   The docstring's recorded validation figures are now 23.40%/1.21/
   −23.71% daily-sampled (`data/compass_validation_20261114.csv`).
   The Varadi-window monthly-sampled match (23.48%/1.41/−16.22% vs
   his 23.5%/1.41/−16.2%) is unchanged by the fix.
2. Varadi reports MaxDD monthly-sampled (−16.2%); the file's −23.71%
   is daily-sampled — the deeper daily episodes are real intra-month
   paths, not a spec deviation (monthly-sampled ours = −16.22%, exact
   match).
