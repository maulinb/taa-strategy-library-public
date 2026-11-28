# Implementation Spec — Ferreira–Santa-Clara Sum-of-the-Parts (SOP)

**File:** `strategy_sop.py` (class `SOP`)
**Source:** Ferreira, M.A. & Santa-Clara, P. (2011). "Forecasting Stock Market
Returns: The Sum of the Parts is More than the Whole." Journal of Financial
Economics 100(3), 514–537. https://doi.org/10.1016/j.jfineco.2011.02.003
**Replication status:** FAITHFUL REPLICATION (method) — but the FORECASTING
leg fails to replicate (see §8); the TIMING leg partially replicates.
**Spec scope:** both modes of `SOP_MODE_REGISTRY`.

## 1. Modes

| Mode | Rule |
|---|---|
| `sop_timing` | 100% S&P 500 when E[R_{t+1}] > T-bill, else 100% T-bills. Monthly rebalance. |
| `sop_scaled` | Mean-variance implementation: `w = clip((E[R] − R_f) / (γ·σ²), 0, 1)` with γ = 3, σ = 16% (annual), monthly. Remainder in T-bills. |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Leg |
|---|---|---|
| `risky` | SPX | S&P 500 (via Shiller price return + dividend yield — see §3) |
| `cash` | RF | T-bill leg (monthly rate from French daily RF data) |

The "market" return is the Shiller S&P price return + dividend yield
(market total return ≈ `P.pct_change() + (D/12)/P`); the cash leg is the
monthly French RF rate.

## 3. Data inputs and point-in-time timing

- **Shiller data:** `data/shiller_ie_monthly.parquet` — monthly S&P price
  (P), trailing-12m dividends (D), earnings (E). Sample starts
  `START_YEAR = 1927` (Shiller data ends 2023-09; paper: 1927–2005).
- **T-bill:** `data/french_rf_daily.parquet` (French daily RF), resampled to
  monthly; monthly T-bill rate as the simple rate (log approx at these
  magnitudes).
- All data is loaded via `ensure_cache()` — nothing comes from the runner's
  panel.

**Forecast construction** (all in logs, causal expanding windows, no
lookahead):

- `dp_t = log(1 + D_t/P_t) / 12` — annualized log dividend yield → monthly.
  Random walk (Campbell 2008): use the current value, no regression.
- `g_e` = 20-year moving average of monthly log earnings growth × 12
  (min_periods = 240 months; earnings growth "nearly unforecastable" at
  short horizons). Negative earnings → NaN (log of positive part only).
- `g_pe` = predictive regression of next-12m log P/E growth on log P/E,
  expanding OLS (`gm_fwd12 ~ a + b·logpe`) with coefficients lagged 12
  months so the target is fully observed at estimation time (no lookahead).
- `E_R = (dp×12 + g_e + g_pe) / 12` — monthly expected log return.

**Signal:** `E[R_{t+1}] > log1p(rf_m)` at month-end t → position during month
t+1. Convention A: B[t] is the decision at close t, the runner holds it
from t+1 via `B.shift(1)` — no extra shift in the code. Positions are
restricted to the paper-like sample (idx ≥ 1927-01-01 with a valid forecast).

**Our deviations:** (1) Shiller S&P price return + dividend yield for the
market return (paper: CRSP — same index concept). (2) P/E regression on an
expanding window (paper: rolling/recursive — equivalent in spirit).
(3) Monthly T-bill from French daily RF (paper: T-bill). (4) Sample
1927–2023 (paper: 1927–2005).

## 4. Execution timing

Monthly rebalance; the monthly decision takes effect in the following month
(T+1 convention, consistent with the runner's Convention A).

## 5. Warmup

Forecast validity gates the sample: `g_e` needs 240 months of earnings
history and the P/E regression needs an expanding estimation window, so
valid forecasts start well after 1927 (the code requires `E_R` non-NaN and
trims the result to the first valid date). Effectively multi-decade
warmup, enforced by the forecast's own validity mask.

## 6. Panel contract

**Self-loading — the runner's panel contract is moot.** `SELF_LOADING =
True`; `run(S)` ignores the runner's frame and calls
`run_monthly_direct()`, which loads the Shiller and RF caches internally.
The comment in code cites the same pattern as FX-DSJUNK-02.

## 7. Reference results (for validation, not for fitting)

**Per-mode own CAGR/Sharpe/MaxDD are NOT recorded in the docstring —
re-run (`python3 strategy_sop.py`) before quoting them.** The docstring
records only replication-status summaries:

- Paper's targets: OOS R² 1.3% monthly / 13.4% yearly; timing investor
  Sharpe gain +0.3.
- **Forecasting leg FAILS to replicate:** our OOS R² is −1.63% monthly /
  −2.34% annual vs the paper's +1.3% / +13.4%. The forecast correlates
  positively with realized returns (0.30 annual) but has wrong
  magnitude/bias (the paper's shrinkage procedure, Appendix A, is not
  implemented).
- **Timing leg partially replicates:** Sharpe **0.17** vs 0.14 buy-and-hold
  (+0.03, not the paper's +0.3). Directional value is real; precision is
  not.

**Verdict (from docstring):** SOP's economic value comes from avoiding the
worst valuation-driven drawdowns, not from precise return forecasts. Don't
trust the point forecast; trust the regime signal.

## 8. Known deviations / ambiguity flags

1. No per-mode own backtest numbers with a date range in the docstring
   (only the qualitative replication verdict) — flag per the spec
   instructions.
2. Paper's shrinkage procedure (Appendix A) is not implemented — the
   documented cause of the forecast-magnitude failure.
3. `run()` ignores its input panel entirely (`SELF_LOADING`); a builder
   reusing this class outside the library must call `run_monthly_direct()`.

## 9. Pseudocode

```
INPUT: Shiller monthly P, D, E (self-loaded); French daily RF (self-loaded)
for each month t (1927-01 onward, valid forecast only):
    dp  = log(1 + D_t/P_t) / 12
    g_e = mean of monthly log earnings growth over trailing 240 months * 12
    (a,b) = expanding OLS of next-12m log P/E growth on log P/E,
            coefficients lagged 12 months (target fully observed)
    g_pe = a + b * log(P_t/E_t)
    E_R = (dp*12 + g_e + g_pe) / 12
    timing:   w = 1 iff E_R > log(1 + rf_monthly), else 0
    scaled:   w = clip((exp(E_R)-1 - rf) / (3 * 0.16^2 / 12), 0, 1)
    B[t] = (w in SPX-total-return leg, 1-w in RF)
# Monthly; decision at month-end t held during month t+1.
```
