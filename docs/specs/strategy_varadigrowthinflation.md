# Implementation Spec — Varadi Growth & Inflation Sector Timing (variant)

**File:** `strategy_varadigrowthinflation.py` (class `VaradiGrowthInflation`)
**Source:** David Varadi (CSS Analytics), "Growth and Inflation Sector
Timing" — BestFolio-published signal, tracked by AllocateSmartly
("David Varadi's 'Growth and Inflation Sector Timing', a Wildcard
Strategy", 2026-04-06);
BestFolio strategy page (published concentrated-variant numbers through
2026-10-07).
**Replication status:** needs review (regime matrix confirmed from the
AllocateSmartly article's regime image + text; signal construction
summarized, not quoted). **VARIANT implementation:** the canonical
implementation is `strategy_sector_varadi.py`; this file differs in three
documented ways (see §11).
**Spec scope:** the `VaradiGrowthInflation` class and its single registry
mode `growth_inflation_timing`.

## 1. Modes

| Mode | Description |
|---|---|
| `growth_inflation_timing` | Concentrated single-sector holdings; monthly regime determination, drift-until-flip |

## 2. Universe (exact tickers and roles)

Ticker roles from the registry config:

- **growth_proxy:** `SPY`.
- **pos_beta** (inflation-ratio numerator): `XLE, XLB, XLI, XLF`.
- **neg_beta** (inflation-ratio denominator; includes XLY per A1):
  `XLU, XLV, XLP, XLY`.
- **regime_map** (growth_rising, inflation_rising) → held sector ETF:
  - (True, True) Reflation → `XLE`
  - (True, False) Goldilocks → `XLK`
  - (False, True) Stagflation → `XLV`
  - (False, False) Deflation → `XLP`
- **held** (traded set): `XLE, XLK, XLV, XLP` — exactly one held at a
  time, 100%.
- **investable** (panel columns): the 10 unique tickers
  `SPY, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 10 investable tickers.
- **Daily preprocessing:** sort, dedupe, `replace(0, NaN).ffill()`.
- **Signal calendar:** month-ends = actual last trading day per calendar
  month of rows where any ticker is non-null
  (`groupby(index.to_period("M")).tail(1)`).
- **Panel contract:** no `prepare_panel` override; `run()` applies
  `strip_until_all_tickers_valid(S)` (runner default panel, first
  all-valid date), then the class computes on that frame.

## 4. Signal computation (per month-end T, from daily data through T)

1. **Growth:** SMA200_SPY(T) = trailing-200-trading-day mean of SPY
   closes (rolling, `min_periods=200`). growth_rising(T) ⟺
   SPY(T) **>** SMA200_SPY(T) (strict; equality → falling, A4).
2. **Inflation:** pos(T) = mean(XLE, XLB, XLI, XLF closes at T);
   neg(T) = mean(XLU, XLV, XLP, XLY closes at T);
   ratio(T) = pos(T)/neg(T); SMA200_ratio(T) = trailing-200d mean of the
   daily ratio. inflation_rising(T) ⟺ ratio(T) **>** SMA200_ratio(T)
   (strict; equality → falling, A4).
3. **Regime:** valid only if both SMAs are non-NaN at T (200 daily
   observations); the (growth_rising, inflation_rising) pair selects one
   regime name and one held ETF from `regime_map`. Warmup month-ends get
   no regime (NaN).
4. Note: the regime is *determined* daily by the SMAs but only *sampled*
   at month-ends (monthly determination, drift-until-flip — see NOTES in
   the docstring for why daily flipping was rejected).

## 5. Portfolio construction

- Monthly book: on each signal month-end, 100% in the regime's sector
  ETF (one column 1.0, rest 0.0); warmup rows 0.0.
- Daily book: monthly book unioned with the daily index, forward-filled —
  positions are held until the regime changes (drift-until-flip); turnover
  ≈ 3.6 changes/year.
- Monthly rows verified to sum to 1.0 (non-warmup); daily rows verified
  to sum to 1.0 wherever active (`RuntimeError` otherwise).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Growth equality | SPY == SMA200 → growth "falling" |
| Inflation equality | ratio == its SMA200 → inflation "falling" |
| Both signals | strict `>` comparisons throughout |

## 7. Warmup, validity, and start of track record

- `min_history_days = sma_days + 5 = 205`.
- `compute_valid_start_date` = max over investable assets of the first
  date with ≥200 daily observations, and the first month-end with a
  valid regime signal. With clean real tickers only (no Fidelity
  stand-ins, A3), the track record starts in 1999 (Select Sector SPDRs
  inception Dec-1998 + 200-day warmup).

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly determination; positions change only when the
  month-end regime differs (drift-until-flip).
- **Signal → execution:** Convention A — B_d[t] is the regime decided at
  month-end t; the runner's `B.shift(1)` makes the month-end-M regime
  effective from the first trading day of month M+1 (no lookahead).
  `run_daily_direct` applies no inner shift. (The file header warns:
  `AlgoResult.equity` read standalone is not timing-safe.)
- Gross of transaction costs (library convention); BestFolio nets 10 bps
  one-way.

## 9. Worked example

At month-end T: SPY close 5,900 vs SMA200 5,610 → growth rising.
pos = mean(XLE 92, XLB 61, XLI 145, XLF 48) = 86.5;
neg = mean(XLU 71, XLV 158, XLP 82, XLY 210) = 130.25;
ratio = 0.664 vs its SMA200 0.651 → inflation rising.
(True, True) → Reflation → 100% XLE, held until a later month-end
flips the regime.

## 10. Reference results (for validation, not for fitting)

- Docstring SOURCE validation: **14.67% CAGR / 0.69 Sharpe / −38.60%
  MaxDD** (per Oct 9 note; full window from 1999).
- BestFolio published (concentrated variant, 1987-10-30 → 2026-10-07,
  incl. pre-1998 stand-ins and 10 bps costs): full backtest CAGR 15.57%,
  MaxDD −38.86%; trailing 12m 31.15% (2025-10-07 → 2026-10-07); trailing
  36m 61.57% (2023-10-06 → 2026-10-07).
- Our validation vs BestFolio windows (gross of costs, clean tickers
  from 1999): trailing 12m **31.73%** vs 31.15% (+0.58pp); trailing 36m
  **64.25%** vs 61.57% (+2.68pp); MaxDD −38.60% vs −38.86%; turnover
  3.6/yr vs <6/yr. Residual gaps are window/cost/data effects (A3, A5),
  documented not force-fit.

## 11. Known deviations from the canonical implementation and sources

1. **VARIANT vs `strategy_sector_varadi.py` (canonical):** this file uses
   a 200-day SMA for the inflation ratio (canonical: 60-day); `XLV` for
   stagflation (canonical: `XLU`); `XLP` alone for deflation (canonical:
   50/50 XLP+IEF).
2. **A1:** inflation denominator includes XLY per BestFolio's published
   formula; the AllocateSmartly article's own negative-beta portfolio is
   XLU/XLV/XLP only.
3. **A2:** both inflation baskets equal-weighted (arithmetic means) per
   BestFolio's published "sum" formula; the article's originals are
   beta-weighted (tested, no material difference).
4. **A3:** clean real tickers only — no Fidelity stand-in mutual funds,
   so the backtest starts 1999 vs BestFolio's 1987-10-30.
5. **A5:** gross of costs; BestFolio nets 10 bps one-way.
6. **A6:** monthly regime determination (docstring NOTES): the
   AllocateSmartly article describes daily determination, but a raw daily
   implementation flips ~18×/yr and misses BestFolio's published
   trailing windows; monthly determination reproduces them.
7. **Execution:** t+1 via Convention A; the article describes buying "at
   the close" of the determination day.

## 12. Pseudocode

```
INPUT: daily adjusted closes for SPY + 9 sector ETFs
clean: sort, dedupe, replace(0->NaN), ffill
smaG = SPY.rolling(200).mean();  growth_up = SPY > smaG
ratio = mean(XLE,XLB,XLI,XLF) / mean(XLU,XLV,XLP,XLY)
smaR = ratio.rolling(200).mean();  infl_up = ratio > smaR
M = actual last trading day of each calendar month
for each T in M:
    if smaG(T) and smaR(T) valid:
        held[T] = regime_map[(growth_up(T), infl_up(T))]   # 100% one ETF
    else: held[T] = none
B = 1.0 in held[T]'s column on signal month-ends, else 0
# daily: union month-ends with trading days, ffill; runner B.shift(1) => month-M signal held from first day of M+1
```

## 13. Panel contract and data dependencies

- **No `prepare_panel` override.** `run()` = `strip_until_all_tickers_valid`
  → `run_daily_direct` (runner default panel).
- **yahoo:** SPY, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY.
- No FRED/FMP/parquet/csv dependencies.
