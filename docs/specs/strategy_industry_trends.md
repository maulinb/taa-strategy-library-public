# Implementation Spec — Industry Trends (Antonacci et al., 2025 Dow Award, daily absolute trend-following)

**File:** `strategy_industry_trends.py` (class `IndustryTrends`)
**Source:** Gary Antonacci with Concretum Group, "A Century of Profitable
Industry Trends" (SSRN), awarded the 2025 Charles H. Dow Award; rules
cross-checked against the companion replication article "Backtest a Profitable
Trend-Following Strategy using Python" (Concretum Group Substack), which
publishes the exact entry/exit/sizing formulas and parameter values.
**Replication status:** verified replication of the disclosed rules; the
paper's headline century numbers are the validation target.
**Spec scope:** the `IndustryTrends` class and its 2 registry modes in
`MODE_REGISTRY`. `load_panels` / `daily_stats` / `main` are support/validation
only.

> **Relation to `strategy_industrytrend.py`:** this file is the Oct-2026
> rewrite/verified replication of the same paper; `strategy_industrytrend.py`
> is the earlier rule replication (Zarattini & Antonacci attribution). They
> differ in the vol window (20-day vs 14-day), warmup handling, and stop
> bookkeeping — see §11.

## 1. Modes

| Mode | Panel | Notes |
|---|---|---|
| `indtrend_vw` | Value-weighted French 48 industry daily total returns | Primary; the replication |
| `indtrend_ew` | Equal-weighted French 48 panel | Robustness variant, not in the paper; small-industry tilt amplifies the premium |

Both modes carry identical ticker roles (`dict(_TICKERS)`):
- `"universe"`: "French 48 industry daily panel (value- or equal-weighted)"
- `"cash"`: "1-month T-bills (French daily RF)"

## 2. Universe (exact tickers and roles)

- **48 Kenneth French industry portfolios**, daily value- or equal-weighted
  total returns. Signals are computed **per industry on its own price history**
  — no cross-sectional ranking, nothing shorted. Long-only.
- **Cash/hedge leg:** 1-month T-bills (French daily RF). Idle cash earns the
  T-bill return; exposure above 100% is borrowed at the T-bill rate.
- Industries with fewer than `MIN_VALID = 60` valid daily observations are
  not traded; `N_IND = 48` is fixed for sizing regardless.

## 3. Data inputs and point-in-time timing

- `data/french_48_industry_vw_daily.parquet`, `data/french_48_industry_ew_daily.parquet`
  (percent units; −99.99/−999 → NaN), `data/french_rf_daily.parquet`.
- Price index reconstructed as `cumprod(1 + r/100)` with missing returns
  filled 0 (`rets.fillna(0.0)`) — history is only *counted* where
  `rets.notna()` (`valid = rets.notna()`, `nvalid = valid.cumsum()`).
- A `prices_daily` argument bypasses the parquets: `load_panels(prices_daily)`
  returns `(px, px, rf)` — the same panel serves as both vw and ew in that
  path (CI/golden-test path).
- **Signals at close t are applied to day t+1** (next-day execution; French
  data has no opens — assumption A1/A2 in the header).

## 4. Signal computation (daily, per industry j at close t)

**Bands** (asymmetric by design — slower lower band = bias toward staying long):

| Band | Upper (20d) | Lower (40d) |
|---|---|---|
| Donchian | max(close, 20d) | min(close, 40d) |
| Keltner | EMA(close,20) + 1.4·2·mean(|Δclose|,20) | EMA(close,40) − 1.4·2·mean(|Δclose|,40) |

- `UpperBand(t) = min(DonchianUp(20), KeltnerUp(20,2))`
- `LowerBand(t) = max(DonchianDown(40), KeltnerDown(40,2))`
- ATR proxy: **1.4 × mean(|daily price change|)** (close-only data; measured
  1.4 ratio from 20 years of OHLC per the paper).

**Entry:** long opened when `Price(t) ≥ UpperBand(t−1)` (only the tighter of
the two upper bands needs to break). Requires `nvalid ≥ 60` and the band
finite.

**Exit (ratcheted trailing stop):**
`Stop(t+1) = max(Stop(t), LowerBand(t))` — the stop is **never moved down**.
Position closed when `Price(t) < Stop(t)`. Exits are processed before entries
within each daily loop iteration. ~85% of exits are Keltner lower-band stops.

**Sizing (daily rebalanced):** `σ(j,t)` = 20-day rolling std of daily returns
(`VOL_WINDOW = 20`; window undisclosed in the paper — documented assumption).
`raw_j = (VOL_TARGET / N_IND) / σ(j,t)` = **(1.5%/48)/σ**, capped at
`MAX_SINGLE = 0.20` per industry. If gross exposure > `MAX_LEV = 2.0`, all
positions scaled down proportionally. ~99.5% of days sized by the vol target;
the leverage cap binds ~0.5% of days.

## 5. Portfolio construction

- Portfolio return: `rf + Σ_j w_j·(r_j − rf)` — leverage financed at T-bill.
- Internal engine forward-shifts weights by one day (`w_shift[1:] = w[:-1]`)
  so day t+1 earns day t's decided weights (next-day execution, A2).
- **Convention A (fixed Oct 2026):** `res.B` stores the **decided-at-close**
  weights `w` (not the forward-shifted `W` the internal engine uses);
  returning `W` double-shifted every signal by a day under the runner.
- The track record is trimmed to the first day with any position (`first`).
- No commissions/slippage — matching the paper's century backtest (costs
  covered only in the paper's separate ETF section, not replicated).

## 6. Parameters (all paper-specified unless noted)

| Parameter | Value |
|---|---|
| `UP_DAY` (upper band lookback) | 20 |
| `DOWN_DAY` (lower band lookback) | 40 |
| `KELT_K` (Keltner multiple) | 2 |
| `ATR_PROXY` | 1.4 |
| `VOL_TARGET` (per industry) | 1.5%/48 |
| `MAX_LEV` (gross cap) | 2.0 (200%) |
| `MAX_SINGLE` (single-industry cap) | 0.20 |
| `VOL_WINDOW` (σ window) | 20d — **undisclosed in paper; documented assumption** |
| `MIN_VALID` | 60 valid obs before trading — documented assumption |
| Execution | close t → day t+1 — paper's exact lag undisclosed; conservative choice |

## 7. Warmup, validity, and start of track record

- Bands need 40 days, σ needs 20 days, but tradability requires 60 valid
  observations per industry; the track record starts on the first day with any
  open position (`first`), 1926-09-13 in the reference run.
- **Panel contract (Oct 18, 2026):** the class sets
  `PIT_MANAGED_UNIVERSE = True`, so the runner's `prepare_panel` returns the
  panel **untrimmed**. In practice the class loads its own parquet panels in
  `_get_data()` (the runner's panel only substitutes via the `prices_daily`
  branch). The strategy does NOT override `prepare_panel`.

## 8. Rebalance schedule and execution timing

- **Daily rebalance** of the vol-targeted sizing; entry/exit signals evaluated
  at every close.
- Execution is strictly T→T+1: weights decided at close t earn day t+1's
  return. Between signals (no position change) weights drift with the
  per-industry σ repricing.

## 9. Worked example

Industry j at close t: 20d high = 105, Keltner-up = 103 → UpperBand = 103.
Close(t) = 104 ≥ 103 → **enter long**. σ(j,t) = 1.2%/day →
`raw = (0.015/48)/0.012 = 2.6%` of portfolio (below the 20% cap).
LowerBand = max(40d low 96, Keltner-down 98) = 98 → Stop(t+1) = 98; stop
ratchets up with the lower band thereafter and never moves down.

## 10. Reference results (for validation, not for fitting)

Replication 1926-09-13 → 2026-08-31 (next-day execution):

- `indtrend_vw`: **17.87% CAGR / 11.94% vol / 1.38 Sharpe / −28.91% MaxDD**
  vs paper 18.2% CAGR, 12.6% vol, Sharpe 1.39, MaxDD −33% (1926–2024; paper's
  $1 → ~$25M vs ~$16,000 buy-and-hold). Matches within the expected band for
  the longer window and conservative execution lag. **Verified.**
- `indtrend_ew`: **34.13% / 12.35% / 2.34 / −23.83%** — EW small-industry tilt
  amplifies the premium; documented variant, not the replication.
- Paper-map row: `data/paper_algorithm_map.csv` (search `industry_trends`).

## 11. Known deviations from the paper / assumptions

1. **Execution:** signals at close t applied to t+1 (next-day); the paper's
   notebook marks positions daily with undisclosed execution lag.
2. **σ window** (20d) undisclosed — documented assumption A1.
3. **60-obs minimum** per industry — documented assumption A3.
4. **No commissions/slippage** — matches the paper's century backtest.
5. **Entry/exit stats** (paper: ~69% entries from Donchian, ~31% Keltner;
   ~85% exits from Keltner lower band) describe the paper's run, not ours.

## 12. Pseudocode

```
INPUT: daily total returns R_j(t) for 48 French industries, daily RF
reconstruct P_j = cumprod(1 + r/100); track valid obs count
for each day t (chronological):
    for each industry j with ≥60 valid obs:
        UB = min(max(P,20), EMA20 + 2.8*mean|dP|20)   # computed from data ≤ t
        LB = max(min(P,40), EMA40 - 2.8*mean|dP|40)
        if in position:  stop = max(stop, LB(t-1));  exit if P(t) < stop
        elif P(t) >= UB(t-1): enter; stop = LB(t)
    w_j(t) = (0.015/48)/σ_20d(j,t) capped at 20%; rescale if Σw > 200%
    w(t) earns day t+1  (next-day execution)
portfolio(t+1) = RF + Σ w_j(t)·(r_j(t+1) − RF)
# store B[t] = w decided at close t (Convention A); internal equity uses w shifted +1
```
