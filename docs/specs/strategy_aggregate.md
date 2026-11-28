# Implementation Spec — Strategy Aggregation (Bates-Granger et al. forecast combination)

**File:** `strategy_aggregate.py` (class `StrategyAggregator`)
**Source:** Bates & Granger (1969) inverse-MSE combination; Avramov (2002) RFS; Clemen (1989) forecast-combination puzzle; plus risk-parity, BMA (BIC), Ridge stacking, min-variance (bg2), discounted-MSE (bg4) variants — all per the module docstring citations.
**Replication status:** verified replication of the combination rules.
**Spec scope:** all 7 registry modes. Architecture mirrors `strategy_adts.py`: a fixed pool of library strategies is combined by published weighting rules.

## 1. Modes

| Mode | Weighting rule | Detail |
|---|---|---|
| `bates_granger` | Inverse-MSE | w_i = (1/MSE_i) / Σ(1/MSE_j), MSE = mean of squared monthly returns vs 0, rolling 12m |
| `strat_risk_parity` | Inverse-volatility | w_i ∝ 1/vol_i (rolling 12m std), then clipped to [5%, 50%] and renormalized |
| `bma` | Bayesian Model Averaging | BIC = n·ln(MSE) + 1·ln(n); posterior ∝ exp(−BIC/2), normalized |
| `equal_weight` | 1/n | The "forecast combination puzzle" baseline |
| `stacking` | Ridge meta-learner | Ridge(α=1.0, fit_intercept=False) of the 12m return matrix on the mean-return target; coefficients clipped at 0, renormalized; falls back to 1/n if all ≤ 0 |
| `bg2_minvar` | Min-variance combination | w = Σ⁻¹1 / (1′Σ⁻¹1) on the 12m covariance (regularized +1e-6·I), clipped at 0, renormalized; falls back to 1/n on LinAlgError |
| `bg4_discounted` | Discounted MSE | Exponentially discounted MSE with γ=0.9 over the 12m window (weights γ^(window−1−i)), then inverse-weighted |

**Burn-in (all adaptive modes):** for t < 12 (fewer than 12 months of pool history), weights are 1/n equal. `equal_weight` is 1/n always. Stacking/BMA/bg2/bg4 only differ once t ≥ 12.

## 2. Universe (exact tickers and roles)

**Declared tickers:** `["SPY", "TLT", "BIL"]` (all modes). Additionally:
- A synthetic `"META"` column is constructed in the returned `AlgoResult` (the blend is wrapped as a single meta-asset); note `DATA_SOURCES["yahoo"]` also lists `"META"` — the Meta Platforms ticker name colliding with the synthetic label; unused by the logic.
- **External pool** (same as ADTS): `STRATEGY_POOL = [("strategy_adaptive","adapt_lookback"), ("strategy_adaptive","adapt_volregime"), ("strategy_dmbear","dm_bear_dynamic")]`. The pool legs run on the **unfiltered panel passed into this strategy** — that panel must contain the pool legs' own tickers (e.g. `SH` for the DM Bear leg); a leg whose tickers are absent is silently skipped with a printed warning (§6).

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes for the strategy's own tickers plus the pool legs' tickers.
- **Pool monthly returns:** identical mechanism to ADTS (§3 of `strategy_adts.md`): each leg via `run_daily_direct` on the full passed panel, Convention A `B.shift(1)` execution lag applied inside this file (fixed 2026-10-12), aggregated to month-end with `trading_calendar.month_end(1 + port_rets, "prod") − 1`, then `.dropna()` to the common valid period.
- **Signal timing:** weights for month t are computed from the rolling 12-month history `strat_rets.iloc[t−12:t]` — strictly trailing, no lookahead. The weight decided from data through month t−1 is multiplied by month t's pool returns.

## 4. Signal computation (per month-end, index t, n = # surviving legs, window = 12)

Let `hist = strat_rets.iloc[t−window:t]` (12 trailing months).

- t < 12: w = 1/n for every mode.
- `bates_granger`: mse = (hist²).mean(); w = (1/(mse+1e-12)) / Σ.
- `strat_risk_parity`: vol = hist.std(); w = (1/(vol+1e-12))/Σ, then clip(0.05, 0.50), renormalize.
- `bma`: mse as above; n_obs = 12; k = 1; bic = n_obs·ln(mse+1e-12) + k·ln(n_obs); post = exp(−bic/2); w = post/Σ(post). Note the BIC uses MSE vs zero with 1 parameter — a labeled approximation.
- `equal_weight`: w = 1/n.
- `stacking`: target = hist.mean(axis=1) (the cross-leg average return); X = hist.values; Ridge(α=1.0, fit_intercept=False).fit(X, target); w_raw = max(coef, 0); w = w_raw/Σ if Σ>0 else 1/n.
- `bg2_minvar`: cov = hist.cov(); inv_cov = (cov + 1e-6·I)⁻¹; w_raw = inv_cov·1 / (1·w_raw); clipped at 0, renormalized; on LinAlgError/ValueError → 1/n (logs a warning).
- `bg4_discounted`: time weights γ^(window−1−i), γ=0.9; weighted MSE = Σ(time_w · hist²)/Σ(time_w); w = inverse-weighted and normalized.
- Portfolio month return: port_rets[t] = Σ_i w_i · r_i,t (deterministic — no randomness in this file).

## 5. Portfolio construction

The monthly blend return series is converted to daily by **geometric spreading** (`_monthly_to_daily`): month t's return m is spread over trading days (month-start(t), month-end(t)] as (1+m)^(1/n_days) − 1 per day (NaN or exactly-0 months are skipped — daily returns stay 0). The returned `AlgoResult` is a single synthetic asset "META" with B = 1.0 — 100% invested in the blend whenever monthly data exists.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Determinism | Fully deterministic (no random sampling — unlike ADTS) |
| Pool leg failure | Leg skipped with printed warning; aggregation runs on surviving legs |
| `DATA_SOURCES` "META" | Synthetic label colliding with Meta Platforms' ticker; unused |
| Zero/NaN month return | Skipped in the daily spreading (stays 0) |
| bg2 singular covariance | Falls back to equal weight with a logged warning |
| Stacking all-negative coefs | Falls back to equal weight |
| First 12 months | Equal weight in every adaptive mode |

## 7. Gates/filters

None — the combination weights ARE the mechanism. No volatility, drawdown, or regime gates.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 months of pool history before adaptive weights engage (equal-weight burn-in for t < 12).
- **Track-record start:** 2012-05-18 in the reference data, driven by the pool legs' common valid start (the DM Bear leg's history is the binding constraint).
- **Panel contract:** DEFAULT — the runner pre-trims the passed panel to the common valid period. Dependency note: the pool legs execute on that same passed panel, so it must include each pool leg's own tickers (e.g. `SH`); absent tickers silently drop that leg. No `prepare_panel` override.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly — new combination weights each pool month-end; held (implicitly, via the geometrically-spread daily returns) through the month.
- **Execution:** monthly-level no-lookahead (weights at t use the 12 months through t−1); pool legs internally carry the daily Convention A shift.
- **Sharpe caveat:** as in ADTS, the daily series is geometrically spread from monthly returns, so **daily Sharpe is understated ~√21**; compute Sharpe from the monthly return series (the file's `main()` does; §11 docstring Sharpe figures are monthly).

## 10. Worked example

Three legs; trailing 12m: MSEs = (0.0004, 0.0009, 0.0016) → inv = (2500, 1111, 625) → bates_granger w ≈ (59.0%, 26.2%, 14.8%). If month-t leg returns are (+1.0%, −0.5%, +2.0%): port_rets[t] = 0.590·1.0% + 0.262·(−0.5%) + 0.148·2.0% ≈ 0.755%. strat_risk_parity on vols (3%, 4%, 6%): inv = (33.3, 25, 16.7) → w ≈ (44.4%, 33.3%, 22.2%) (within caps, no clipping needed).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_aggregate.py`), all 2012-05-18 → 2026-10-16:
- `bates_granger`: **4.36% CAGR / 0.95 Sharpe / −9.19% MaxDD**
- `strat_risk_parity`: **4.61% / 1.01 / −8.49%**
- `bma`: **4.05% / 0.80 / −11.04%**
- `equal_weight`: **5.10% / 1.09 / −8.70%**
- `stacking`: **5.64% / 1.14 / −9.17%**
- `bg2_minvar`: **4.21% / 0.85 / −10.43%**
- `bg4_discounted`: **4.31% / 0.94 / −9.32%**
Caveat: the library Sharpe is on the geometrically-spread daily series (deflated); the docstring's monthly Sharpe figures (e.g. stacking 1.30, equal_weight 1.24 on a 2010+ standalone run with the full 3-leg pool incl. DM Bear) are the correct scale. An earlier 10.68%/1.13/−16.93% line in the docstring is stale (pre-pool-fix, DM Bear leg silently dropped).

## 12. Known deviations

1. **Pool composition:** the combination literature combines forecasts; here the "forecasts" are three fixed library strategies — a labeled design choice.
2. **BMA/BIC:** posterior via BIC with MSE-vs-zero and k=1 is an approximation, not a proper marginal likelihood.
3. **Stacking target:** Ridge on the cross-leg mean return is a simplified meta-learner (labeled).
4. **bg4 γ=0.9:** discount factor is a labeled choice.
5. **Daily spreading:** the geometrically-spread daily series is a reporting device; only CAGR/MaxDD transfer cleanly — Sharpe must be recomputed monthly.

## 13. Pseudocode

```
INPUT: daily panel containing the mode's tickers AND the pool legs' tickers
for each pool leg:  res = leg.run_daily_direct(full panel)
    port_d = (res.B.shift(1) * (res.X − 1)).sum(axis=1)   # Convention A
    strat_rets[leg] = month_end(1 + port_d, "prod") − 1
strat_rets = strat_rets.dropna()
for each month t (t = 0, 1, ...):
    if t < 12:  w = 1/n
    else:
        hist = strat_rets.iloc[t−12:t]
        w = <mode rule on hist>          # §4; deterministic; caps/fallbacks as listed
    port_rets[t] = Σ_i w_i · r_i,t
spread each port_rets[t] geometrically over (month-start(t), month-end(t)]
return single-asset "META" AlgoResult with the spread daily returns
```
