# Implementation Spec — RTRC Valuation Timing (Peláez 2021, labeled reconstruction)

**File:** `strategy_rtrc.py` (class `RTRCTiming`)
**Source:** Peláez, Rolando F. (2021), "Tactical Asset Allocation with the
Relative Total Return CAPE", *Journal of Portfolio Management* 47(4),
Multi-Asset Special Issue, 180–191. DOI: 10.3905/jpm.2021.1.206.
https://www.pm-research.com/content/iijpormgmt/47/4/180
**Replication status:** LABELED RECONSTRUCTION. The paper is paywalled;
the exact RTRC formula and the exact "RTRC filters" could not be
recovered from open summaries. Reconstructed from the published concept
and validated against the paper's two checkable claims (see §10).
**Spec scope:** the `RTRCTiming` class and its single registry mode
(`rtrc`; `MODE_REGISTRY` is an alias of `RTRC_MODE_REGISTRY`).

## 1. Modes

| Mode | `entry` | `exit` | Rule |
|---|---|---|---|
| `rtrc` | 1.5 | 1.0 | RTRC > 1.5 → 100% IEF; RTRC < 1.0 → 100% SPY; otherwise hold previous allocation (hysteresis) |

The 1.5/1.0 thresholds are our reading of "expensive → Treasuries,
cheap → equities" (labeled approximation R1; the paper's exact filters
are paywalled). Single mode; only one row.

## 2. Universe (exact tickers and roles)

Per-algorithm roles, declared once in module `_TICKERS` and referenced by
the mode via `"tickers"`:

| Role | Ticker | Meaning |
|---|---|---|
| `equity` | SPY | Risk-on leg (paper: S&P 500) |
| `treasury` | IEF | 7–10y Treasury ETF (paper: 10y Treasury notes) |

Binary portfolio: 100% SPY or 100% IEF, never split, never cash.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes of SPY/IEF from the runner's
  panel (Yahoo). `DATA_SOURCES` declares `"yahoo": [IEF, SPY]`,
  `"csv": ["rtrc_cache.csv", "taa_prices.csv"]`. If `run_daily_direct`
  is called with no panel, it self-loads `data/taa_prices.csv`.
- **RTRC signal (self-loaded, not a Yahoo ticker):** monthly RTRC cache
  `data/rtrc_cache.csv`, built by `data/build_rtrc_cache.py`
  (registered in `data/ensure_cache.py`; built or reused **at import**
  via `ensure_cache("rtrc_cache.csv")`).
  - TRCAPE_t = W_t / mean_{120m}(E_s × C_s) (Shiller/Bunn–Shiller
    Total Return CAPE), where W_t = total-return wealth from $1 in
    1871-01 (dividends reinvested) and C_s = W_s/(P_s/P_1876-01) is
    Shiller's dividend-correction coefficient.
  - RTRC_t = TRCAPE_t / expanding_mean(TRCAPE_t) (the "Relative" leg).
  - The cache uses Shiller's published TR CAPE column (ie_data.xls,
    1881-01 → 2023-09) where available and the monthly reimplementation
    (corr 0.94 to Shiller's column), ratio-spliced, thereafter.
- **Publication lag (A1, same convention as strategy_equity_pct):** the
  signal at month-end T uses RTRC of month **T−1** (1-month lag).
  Implementation detail (fixed 2026-10-13): the lag is applied on the
  **calendar grid first** (RTRC cache is calendar-month-end indexed),
  then mapped by calendar month onto the **last-trading-day** month-ends
  (`px_td` = panel filtered to rows where SPY & IEF are both non-NaN,
  then `groupby(period("M")).tail(1)`). A naive
  `rtrc.reindex(trading_months).ffill().shift(1)` would produce a 2-month
  lag.
- The partial current-month row of the cache is dropped (no signal may
  read an unfinished month).
- **Trading-day month grid:** month-ends are the last TRADING day
  (taa_prices.csv carries weekend rows; unfiltered `groupby.tail(1)`
  stamped 42/562 month-ends on weekends — fixed 2026-10-13).

## 4. Signal computation (per signal month-end T)

Let R(T) = RTRC of calendar month T−1 (1-month lag), mapped to T by
calendar month.

- If R(T) > 1.5 → state = Treasuries (100% IEF).
- Elif R(T) < 1.0 → state = Equities (100% SPY).
- Else → **hold the previous month's state** (hysteresis band).
- Non-finite R(T) → hold previous state.
- **Initial state:** 100% SPY (the paper's buy-and-hold baseline).

Threshold comparisons: expensive is strict `>` 1.5; cheap is strict
`<` 1.0. Exactly 1.5 / exactly 1.0 → hold.

## 5. Portfolio construction (per signal date T)

- 100% of the portfolio in the state leg (SPY or IEF); the other leg 0.
- Monthly; changes only when the hysteresis band is breached.
- No weights are emitted before the first valid signal (leading rows
  trimmed: `B = B.loc[first_active:]` then reindexed/ffill'd).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Expensive trigger | Strict `RTRC > 1.5` |
| Cheap trigger | Strict `RTRC < 1.0` |
| In-band / NaN / exactly on boundary | Hold previous allocation |
| Initial allocation | 100% SPY |
| Ties for selection | N/A (binary state machine) |

## 7. Warmup and start of track record

- Declared class-level warmup: `min_history_months = 12`.
- Effective constraint: the z-style history behind RTRC (120-month
  denominator + expanding mean + 1m lag) plus the tradable legs — SPY
  from 1993, IEF from 2002. `compute_valid_start_date` takes the max of
  the first all-legs-valid price date and the first valid z-signal date.
- **Track record starts 2002-07-30** (IEF inception binds). The paper's
  1901–2019 window is reproduced only as a quarterly diagnostic (see
  §10), not as a tradable backtest.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (signal at month-end T, effective
  immediately on the daily grid).
- **Execution:** `run_daily_direct` returns B with **Convention A**:
  B[t] = weights decided at close t (no internal shift); the runner's
  `_portfolio_returns` applies `B.shift(1)` for the T+1 execution lag.
  (This class does NOT double-shift — unlike robustaa/rp3/rpgoldscv/
  rpmomentum.)
- `run(S)` does not strip; the runner's `prepare_panel` pre-trim applies
  upstream, and `run_daily_direct` re-filters to rows where SPY & IEF
  are both non-NaN.

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period) for the **price
panel**. The **signal panel is self-loaded**: the monthly RTRC series is
read from `data/rtrc_cache.csv` (built by `data/build_rtrc_cache.py`
via `ensure_cache` at import). The contract is therefore moot for the
signal; it applies only to the SPY/IEF price panel. (`_load_prices`
can also self-load `data/taa_prices.csv` when called with no panel,
e.g. in the standalone `__main__` validation.)

## 10. Reference results (for validation, not for fitting)

- **Paper's time-series claim REPRODUCED:** ADF test on our RTRC gives
  p ≈ 0.01 (level-stationary) vs p ≈ 0.10 for raw CAPE (unit root) —
  matching "the RTRC is indistinguishable from a level stationary
  series, whereas the CAPE appears to have a unit root."
- **ETF-era library backtest** (SPY/IEF, 2002-07-30 → 2026-10-13,
  observed 2026-10-14, `data/rtrc_validation.csv`):
  **6.81% CAGR / 0.58 Sharpe / −27.13% MaxDD**
  vs SPY buy-and-hold 11.28% / 0.60 / −55.19%.
  Behavior: in Treasuries from the late-1990s expensive print through
  early 2009 (dodged the 2008 crash: +13.2% in calendar 2008 vs SPY
  −37%; re-entered equities for +26.4% in 2009); held equities
  2009–2016; rotated back to Treasuries in Jan-2017, where it remains
  (RTRC 2.16 as of 2026-10).
- **Paper's +79% terminal-wealth claim (1901Q1–2019Q4):** NOT reproduced.
  Our 1901Q1–2019Q4 diagnostic (quarterly signals, S&P TR vs 10y Treasury
  TR from Shiller GS10, 1m lag): the 1.5/1.0 hysteresis filter yields
  ~0.96× terminal wealth vs B&H (about breakeven). Neighboring filters
  give 1.12× (1.6/1.0) to 3.33× (1.75/1.0): the signal has the paper's
  sign; the magnitude depends on the unrecoverable filter choice and the
  approximated Treasury total-return leg.
- Figures move with data revisions (docstring note).

## 11. Known deviations from the paper / write-up

1. **RTRC formula approximated** — the paper's exact construction is
   paywalled.
2. **Filter thresholds (1.5/1.0) are our reading** of "expensive →
   Treasuries, cheap → equities"; the paper's "several RTRC filters"
   are paywalled.
3. **Treasury leg = IEF ETF** (paper: 10y Treasury notes); **equity leg
   = SPY** (paper: S&P 500).
4. **Monthly signals** (paper: quarterly, 1901Q1–2019Q4).
5. **Backtest covers the ETF era only** (2002-07-30 → present).

## 12. Honest ambiguity flags

1. **Labeled reconstruction** — do not present as a verified
   replication of Peláez (2021); the formula and filters are
   approximated.
2. **Median RTRC is 1.06, not 1.0** (1891–2026); expensive episodes
   flagged: 1929, 1987, 1999–2000, 2007 (1.45), 2019–2021 (2.0+);
   cheap: 1932, 1982, 2002, 2009 (0.73). Current (2026-10): 2.16 —
   the rule has sat in Treasuries since Jan-2017.

## 13. Pseudocode

```
INPUT: monthly RTRC series R (calendar-month-end indexed, from data/rtrc_cache.csv)
       daily price panel P for [SPY, IEF]
# drop partial current-month row of R
P_td = P where SPY and IEF both non-NaN
M_cal = last row of P in each calendar month (calendar labels)
M_td  = last TRADING day of each calendar month (from P_td)
sig_cal = R reindexed to M_cal, ffill, shift(1)     # 1-month publication lag on calendar grid
sig = sig_cal mapped by calendar month onto M_td
state = SPY                                          # initial: 100% equities
for each signal date T in M_td (chronological):
    v = sig(T)
    if v is NaN: hold state; continue
    if v > 1.5: state = IEF
    elif v < 1.0: state = SPY
    # else hold
    w[state] = 1.0; w[other] = 0.0
    emit w for T
# daily: ffill onto trading days, Convention A (runner applies B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
