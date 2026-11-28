# Implementation Spec — Neely–Rapach–Tu–Zhou Technical-Indicator Equity-Premium Timing

**File:** `strategy_nrtz.py` (class `NRTZTechTiming`)
**Source:** Neely, Rapach, Tu & Zhou (2010), "Out-of-Sample Equity Premium
Prediction: Fundamental vs. Technical Analysis," FRB St. Louis Working
Paper 2010-008A (fully open text); published as Neely, Rapach, Tu & Zhou
(2014), "Forecasting the Equity Risk Premium: The Role of Technical
Indicators," Management Science 60(7), pp. 1772–1791.
https://fraser.stlouisfed.org/title/9029/item/716554
**Replication status:** verified replication of the 2010 working-paper
spec (12 technical rules, simple-average pooling, Campbell–Thompson
restrictions, gamma = 5 mean-variance allocation). The 2014 published
version's indicator menu differs slightly and is offered as a labeled
variant.
**Spec scope:** the four modes in `MODE_REGISTRY`.

## 1. Modes

| Mode | Rules menu | Weight cap |
|---|---|---|
| `pooltech_mv` | 2010 menu (12 rules) | [0, 1.5] (paper spec) |
| `pooltech_longonly` | 2010 menu (12 rules) | [0, 1.0] |
| `ma112_mv` | MA(1,12) only | [0, 1.5] |
| `pooltech_2014menu` | 2014 menu (14 rules) | [0, 1.5] |

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles from `MODE_REGISTRY[mode]["tickers"]`
(identical for all four modes):

| Role | Ticker | Purpose |
|---|---|---|
| `equity` | SPY | Equity leg (total-return, 1993+) |
| `cash` | BIL | T-bill leg (from 2007-08) |

Econometrics: monthly SPY closes + monthly SPY share volume
(on-balance volume, from `data/spy_ohlc_daily.parquet`) + Fama–French
daily risk-free (from `french_rf_daily.parquet` via `ensure_cache`,
percent → monthly gross) for excess-return econometrics throughout.

## 3. Data inputs and point-in-time timing

- Monthly SPY closes on the **last tradable day of each calendar month**
  present in the daily index (not `resample("ME")`).
- Monthly OBV: `OBV_t = cumsum(sign(ΔP_m) × volume_m)`; monthly volume
  summed from daily SPY share volume, month-end-stamped, aligned to
  last-tradable-day labels.
- Monthly log RF from daily Fama–French RF.
- All monthly series are reindexed to the common last-tradable-day
  index; missing volume/RF treated as 0.0 (plain `.fillna(0.0)` — no forward-fill).

## 4. Signal computation (per signal date t = end of month t)

**Step 1 — 12 binary technical signals** (2010 menu; `LOOKBACKS =
[3, 6, 9, 12]`):

- `MA(s, l) = 1` iff `MA_s(P) ≥ MA_l(P)`: (1,3), (1,6), (1,9), (1,12)
- `MOM(m) = 1` iff `P_t ≥ P_{t−m}`: 3, 6, 9, 12
- `VOL(s, l) = 1` iff `MA_s(OBV) ≥ MA_l(OBV)`: (1,3), (1,6), (1,9), (1,12)

The 2014 menu (`pooltech_2014menu`) replaces these with MA
(s,l) ∈ {1,2,3}×{9,12}, MOM(9)/(12), VOL(s,l) ∈ {1,2,3}×{9,12} —
14 rules; pooling/weighting per the 2010 spec.

**Step 2 — recursive OLS forecasts with Campbell–Thompson
restrictions.** At signal date t (end of month t), for each rule j,
regress log excess returns `r_1..r_t` on lagged signals `S_0..S_{t−1}`
(expanding window from the start of the estimation frame):

```
f_{j,t+1} = a_j + b_j × S_{j,t},  with b_j := 0 if the OLS slope < 0 (CT sign restriction),
                                  then f := max(f, 0) (CT floor at 0)
```

`INIT_MONTHS = 60`: forecasts begin after 60 months of estimation
history. The historical-mean benchmark H is stored for R²_OS
diagnostics.

**Step 3 — pooling.** `POOL-TECH = simple average of the 12
forecasts` (paper's "simple pooling"). `ma112_mv` uses only the MA(1,12)
forecast.

**Step 4 — mean-variance weight:**

```
w_t = (1/γ) × (f̂_t / σ̂²_t),  γ = 5,  σ̂²_t = trailing 60-month variance of monthly log excess returns
w clipped to [0, 1.5] (paper; pooltech_mv, ma112_mv, pooltech_2014menu)
        or [0, 1.0] (pooltech_longonly)
```

`w = SPY weight; 1 − w = BIL`. No allocation before the first OOS
forecast exists.

## 5. Per-mode parameter table

| Parameter | `pooltech_mv` | `pooltech_longonly` | `ma112_mv` | `pooltech_2014menu` |
|---|---|---|---|---|
| Rules | 12 (2010) | 12 (2010) | MA(1,12) | 14 (2014) |
| γ | 5.0 | 5.0 | 5.0 | 5.0 |
| Weight cap | [0, 1.5] | [0, 1.0] | [0, 1.5] | [0, 1.5] |
| Variance window | 60m | 60m | 60m | 60m |
| Init estimation | 60m | 60m | 60m | 60m |
| CT restrictions | yes (slope≥0, forecast≥0) | yes | yes | yes |

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights are the mean-variance
  target recomputed each month; the full target changes every month.
- **Signal → execution:** forecast formed at end of month t applies to
  month t+1. The weight matrix is decision-aligned (Convention A);
  `main()` evaluates with `B.shift(1)`.

## 7. Warmup and start of track record

Estimation must start where volume (hence VOL/OBV signals) is valid:
13 months of price history are kept before the first valid volume
month for signal lookbacks; `compute_valid_start_date` returns the
first date with both SPY and BIL valid (BIL from 2007 binds).
Forecasts begin after `INIT_MONTHS = 60` estimation months; `B_m` is
zero before the first OOS forecast. No weights before the first OOS
forecast exists.

## 8. Panel contract

The strategy does **not** override `Algo.prepare_panel` — it relies on
the runner's default panel (trim to the common valid period). It
consumes monthly aggregates derived from daily SPY closes, SPY volume
(from `data/spy_ohlc_daily.parquet`), and FF daily RF (from
`french_rf_daily.parquet` via `ensure_cache`); all its warmup is
handled internally (60-month estimation + 60-month variance + 13-month
volume buffer), so pre-trim history is not needed.

## 9. Reference results (for validation, not for fitting)

Paper numbers (2010 WP, 1960:01–2008:12, cited in the docstring):
POOL-TECH R²_OS positive full-period (n.s.), 2.02% in recessions (sig.
5%), −0.52% in expansions; MA(1,12) CER gain (γ=5) 3.07% full / 0.97%
expansions / 14.97% recessions; POOL-ALL 1.97% full.

Our own measured numbers: **not recorded in the docstring — re-run
before quoting.** Run `main()` for the current figures; it prints per
mode the OOS window, R²_OS (pool vs historical mean), CER gain
(annualized %, γ=5), and traded CAGR/Sharpe/MaxDD. The docstring's
`r2_os_cer()` method computes R²_OS and CER exactly as the paper's
Tables I–II; `research/academic_pre2024_hunt_20261012.md` holds the
R²_OS/CER validation table vs the paper.

## 10. Known deviations from the source

1. SPY total-return (1993+) vs S&P 500 price index (1927+).
2. SPY share volume vs index volume for OBV.
3. OOS window 2004–2026 vs paper 1960–2008.
4. T-bill leg = BIL (from 2007-08); Fama–French daily RF used for
   excess-return econometrics throughout.
5. Initial estimation window 60 months (paper: 1927–1959).

## 11. Honest ambiguity flags

- `run_daily_direct` builds the daily weight matrix by forward-filling
  the monthly weights; its `compute_valid_start_date` uses the first
  all-valid date of the daily panel, while the monthly weight matrix
  `B_m` stays zero until the first OOS forecast — the binding start
  is the forecast, not the panel date. Follow the code.
- The 2014-menu mode is a labeled reconstruction of the MENU only;
  the pooling/weighting chassis is the 2010 spec — say so if asked.
- `run()` ignores the runner's `S` panel content beyond daily SPY
  closes; volume and RF are self-loaded from parquet files
  (fail-loud if missing).

## 12. Pseudocode

```
INPUT: daily SPY closes, daily SPY volume, daily FF RF
build monthly series on last-tradable-day index: P, VOL_m -> OBV, RF_m
r_ex[t] = log(P[t]/P[t-1]) - log(1+RF[t])
for t from 60 to T-1:
    for each rule j: OLS r[1..t] on S_j[0..t-1] (expanding)
        slope := 0 if negative (CT); f_j = max(a + slope*S_j[t], 0)
    pool[t] = mean(f_j); hist[t] = mean(r[1..t])
    sig2[t] = var(r_ex, trailing 60m)
    w[t] = clip((1/5)*(pool[t]/sig2[t]), 0, w_max)
weights: SPY = w, BIL = 1-w (0 before first valid forecast)
```
