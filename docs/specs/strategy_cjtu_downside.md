# Implementation Spec — Chen–Jiang–Tu (2014) Downside-Risk Market Timing

**File:** `strategy_cjtu_downside.py` (class `CJTUDownsideTiming`)
**Source:** Jian Chen, Fuwei Jiang & Jun Tu (2014), "Dynamic Asset Allocation
in Chinese Stock Market", working paper (Jan 2014).
URL: http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf
**Replication status:** LABELED RECONSTRUCTION + GEOGRAPHY ADAPTATION.
The paper's rules are fully public (recursive predictive regressions,
mean-variance weights, EVT-VaR formula); they are transferred from Chinese
A-shares (CSMAR value-weighted market, 2002–2012) to US SPY because the
library's mandate is US-ETF-implementable strategies. The mechanism —
downside risk predicts next-month excess return; time the market on that
forecast — is geography-agnostic, but no Chinese-market number is claimed
to be replicated on our window.
**Spec scope:** both modes of `CJTUDownsideTiming`.

## 1. Modes

Both modes share the forecast/allocation engine; they differ only in the
predictor X_t.

| Mode | Predictor X_t | Description |
|---|---|---|
| `cjtu_downside` | EVT 95% VaR of SPY daily returns | 5-year rolling daily window; GPD tail fit on threshold exceedances (paper eq. B.1) |
| `cjtu_rvol` | Realized volatility | Sum of squared daily log returns over the same 5-year rolling window (paper §3) |

Shared parameters (all modes):

| Parameter | Value | Source |
|---|---|---|
| Risk aversion γ | 5.0 | Paper eq. 1 |
| Weight collar | [0.0, 1.5] | Paper endnote 1 |
| Variance window | 60 months rolling variance of monthly excess returns | Paper's 5-year risk-measurement windows |
| Initial estimation | 36 months | Paper App. A (2001:12–2004:12) |
| Predictor window | 5 years = 1260 trading days of daily log returns | Paper §3 |
| VaR confidence | 95% (p_tail = 0.05) | Paper ("95-percentile VaR") |
| OLS restrictions | None (plain OLS, no Campbell–Thompson) | Paper uses none |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| Equity (risky) | `SPY` | Predictor and excess-return series are computed from SPY alone |
| Cash | `BIL` | Receives `1 − w_t`; can go negative when `w_t > 1` (leverage up to 1.5×) |

`self.tickers = ["SPY", "BIL"]`. If the input panel has no overlapping valid
rows for both tickers, the implementation raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted) for
  SPY; BIL needed only for the track-record trim and as the cash leg.
- **Signal calendar:** the last tradable day of each calendar month
  (`_last_tradable_day_index`: group daily rows by calendar month, take the
  last row of each group) — NOT `resample("ME")`.
- **Risk-free rate:** daily Fama–French risk-free rate from
  `data/french_rf_daily.parquet` (column `RF`, in percent; loaded via
  `ensure_cache`), restricted to the SPY panel's trading days, compounded
  to monthly: `rf_m = Π(1 + RF/100) − 1` over each calendar month.
- **Point-in-time:** at each month-end T the predictor uses daily returns
  with dates ≤ T (window = last 1260 trading days ≤ T); the forecast for
  month T+1 is estimated on data through T. The monthly excess return
  series uses month-end closes through T.
- **The predictor and forecast are computed on SPY only** — on the FULL
  untrimmed panel (§8). BIL's inception date binds only the reported track
  record.

## 4. Signal computation (per signal date T)

Let r_d be daily SPY log returns, `losses = −r_d`.

**Step 1 — predictor X_t (5-year rolling window, all dates ≤ T):**

- `cjtu_rvol`: `X_t = Σ r_d²` over the last 1260 trading days. If fewer than
  1260 days are available, X_t is NaN.
- `cjtu_downside`: EVT 95% VaR via GPD fit on threshold exceedances:
  - `u` = 95th percentile of the window's losses (the paper leaves the
    threshold unstated; this is the implementation's documented choice).
  - `exc` = losses strictly greater than `u`, minus `u` (n = len(exc)).
  - If n_all < 250 or n < 10: X_t is NaN.
  - MLE for GPD(ξ, σ) on `exc` via Nelder–Mead minimizing the negative
    log-likelihood, start (ξ, log σ) = (0.1, log(std(exc))), maxiter 500.
    On non-convergence/non-finite parameters: exponential fallback
    (ξ = 0, σ = mean(exc)).
  - `q = (n_all / n) × 0.05`; VaR = `u + (σ/ξ)·(q^{−ξ} − 1)`;
    exponential case: `u − σ·ln(q)`. VaR is a positive loss amount.

**Step 2 — monthly excess returns:**
`r_m = log(P_m / P_{m−1})` on month-end SPY closes;
`r_ex = r_m − log(1 + rf_m)`.

**Step 3 — recursive OLS forecast (paper App. eq. A.1):**
For each t from 36 to n−2 (0-based over the monthly index):
`x = X[:t]`, `y = r_ex[1:t+1]` (predicting next month), drop NaN pairs;
if fewer than 36 valid pairs, skip. Otherwise `H_t = mean(y)` (historical
benchmark) and `F_t = α̂ + β̂·X_t` from `lstsq([1, x], y)`. F_t forecasts
the excess return of month t+1.

**Step 4 — variance and weight:**
`σ̂²_t = 60-month rolling variance of r_ex` (pandas `.rolling(60).var()`,
sample variance ddof=1). `w_t = (1/γ)·(F_t/σ̂²_t)`, clipped to [0, 1.5];
NaN → 0.

## 5. Portfolio construction (per signal date T)

From the first month with a valid forecast (`F.first_valid_index()`):
- SPY weight = w_t (0 ≤ w_t ≤ 1.5).
- BIL weight = 1 − w_t (negative when w_t > 1: the 1.5× leverage is funded
  by shorting BIL — the implementation does not model a borrowing rate).
- Before the first valid forecast: zero weights on both legs (the runner
  trims leading all-zero rows).
- Weight invariant: SPY + BIL = 1.0 by construction on every live date.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| GPD fit failure | Exponential fallback (ξ=0, σ=mean exceedance) |
| Insufficient window (< 1260d, < 250 losses, < 10 exceedances) | X_t = NaN → no forecast → zero weights |
| Recursive OLS with < 36 valid pairs | Forecast skipped (NaN) → zero weights |
| σ̂² NaN (first 59 months of r_ex) | w_t NaN → clipped/filled to 0 |
| Nelder–Mead | Deterministic given the fixed start (no seed); identical input → identical output |
| Negative excess-return forecast | w_t clips to 0 → 100% BIL |

No ranking is performed, so there are no ranking ties.

## 7. Gates/filters

None. There is no market-regime gate, no momentum filter, and no
stop-loss. The only "filter" is the weight collar [0, 1.5].

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative and long:** 5 years of daily SPY data for the
  predictor + 36 months for the initial OLS + 60 months for the variance.
  On the full panel (SPY from 1993) the first live signal is ~2001, per the
  paper's own initial window.
- **Track-record trim (applied AFTER signal computation):**
  `compute_valid_start_date` does `prices_daily[["SPY","BIL"]].ffill().dropna()`
  and takes the first row — i.e. the track record starts at the later of
  the two inceptions (BIL, 2007-05-30 in the reference data). Leading
  pre-inception NaNs are dropped; intra-panel NaNs are forward-filled
  (an Oct 12, 2026 fix — plain `dropna()` emptied the frame).
- **Panel contract (Oct 18, 2026): OVERRIDE — the strategy needs the FULL
  untrimmed panel.** The predictor is a 5-year daily rolling window and the
  forecast needs 36 months of it; the track record is trimmed to BIL
  inception *inside* `run_daily_direct`, after signal computation. The
  runner's default pre-trim (to BIL inception 2007-05-30) destroys the
  1993→2007 SPY history the predictor needs: the first live signal slips
  from ~2001 to 2015 and the published numbers change materially (see
  §11). **Code follow-up pending:** the class does not yet override
  `Algo.prepare_panel` to declare this contract; a runner-side change
  (branch + PR + Maulin's merge per §7.1) is required before the
  reference numbers reflect the strategy's own logic.
- Class warmup parameter: none set beyond the defaults (the long warmup is
  implicit in the 5-year window).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The weight w_t is recomputed every
  month-end from the expanding forecast.
- **Signal → execution:** Convention A — `B_d[t]` holds the weights
  decided at month-end close T; the runner's `B.shift(1)` applies them
  from the next trading day (earn from T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled) on daily
  trading days; no intra-month trading. Turnover is low (predictor AR(1)
  ≈ 0.92).
- Note the docstring's `main()` describes "next-day-open execution via the
  library's single-shift convention" — consistent with Convention A.

## 10. Worked example (illustrative, not from a real signal date)

Suppose at month-end T the 5-year SPY daily-loss window yields
u = 0.018 (1.8% daily loss threshold), n_all = 1260, n = 63 exceedances,
fitted ξ = 0.12, σ = 0.009. q = (1260/63)·0.05 = 1.0 → VaR = u + (σ/ξ)(1−1)
= 0.018. (q = 1.0 exactly here because the threshold was set at the 95th
percentile, so (n_all/n)·0.05 = 1 by construction; the GPD extrapolation
matters when the fitted tail differs from the empirical one.)
Suppose the recursive OLS through T gives α̂ = −0.004, β̂ = 0.9 and
X_T = 0.018 → F_T = −0.004 + 0.9·0.018 = 0.0122 (1.22%/mo forecast).
With σ̂²_T = 0.0016 (4%/mo): w_T = (1/5)·(0.0122/0.0016) = 1.525 → clipped
to 1.5. Portfolio: 150% SPY, −50% BIL, effective next trading day.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(runner pre-trim panel — see the §8 caveat; these numbers reflect
post-trim computation, i.e. a track record starting 2015):

- `cjtu_downside`: **12.75% CAGR / 0.66 Sharpe / −42.21% MaxDD**
  (2015-03-31 → 2026-10-16).
- `cjtu_rvol`: **13.34% CAGR / 0.67 Sharpe / −42.60% MaxDD**
  (2015-03-31 → 2026-10-16).

The strategy's own full-panel behavior (per the file docstring,
measured on the untrimmed panel, OOS 2001-01 → 2026-09): `cjtu_downside`
4.28% / 0.51 / −23.99% with R²_OS −0.85% and CER gain +0.16%/yr;
`cjtu_rvol` 4.81% / 0.49 / −27.69% with R²_OS −1.23% and CER gain
+0.34%/yr. The two baselines differ because they cover different
windows and panels — the honest verdict (negative OOS MSFE on US data)
is stated in the SOURCE block, not hidden.

## 12. Known deviations from the paper

1. **Geography:** paper uses the CSMAR value-weighted Chinese A-share
   index (2002–2012); we use SPY (US). Labeled geography adaptation.
2. **Cash leg:** BIL (T-bill ETF) instead of the T-bill rate.
3. **VaR threshold:** u = 95th percentile of 5y daily losses is our
   documented choice — the paper says "a determined loss threshold"
   without giving the value.
4. **GPD fallback:** exponential fallback on MLE failure is ours.
5. **No Campbell–Thompson restrictions:** the paper uses none either —
   this is faithful, not a deviation.
6. **Covariance:** Σ̂ from a 60-month rolling variance of monthly excess
   returns is our documented choice matching the paper's 5-year
   risk-measurement windows.
7. **Execution:** monthly last-tradable-day signals, next-day execution
   via the library's single-shift convention.

## 13. Pseudocode

```
INPUT: daily SPY closes P (FULL panel, untrimmed), daily FF risk-free RF
r_d = log returns of P                          # daily
M = last tradable day of each calendar month
for each month-end T in M:
    win = last 1260 trading days of r_d ≤ T
    if len(win) < 1260: X[T] = NaN; continue
    if mode == cjtu_rvol: X[T] = sum(win^2)
    else:
        losses = -win; u = quantile(losses, 0.95); exc = losses[losses>u] - u
        if len(losses) < 250 or len(exc) < 10: X[T] = NaN; continue
        (xi, sig) = GPD-MLE(exc) or exponential fallback
        q = (len(losses)/len(exc)) * 0.05
        X[T] = u + (sig/xi)*(q^(-xi) - 1)   # or u - sig*ln(q) if xi≈0
rf_m = monthly-compounded RF; r_ex = log(P_M/P_M.shift(1)) - log(1+rf_m)
sig2 = r_ex.rolling(60).var()
for t = 36 .. n-2 over monthly index:
    x, y = X[:t], r_ex[1:t+1]; drop NaN pairs
    if len < 36: continue
    H[t] = mean(y); (a, b) = lstsq([1, x], y); F[t] = a + b*X[t]
w = clip((1/5)*(F/sig2), 0, 1.5).fillna(0)
B_m[SPY] = w from F.first_valid_index() onward; B_m[BIL] = 1 - w
# Trim AFTER signal computation (§8):
S = first date with both SPY and BIL valid (BIL inception)
daily track record = B_m forward-filled on dates ≥ S (Convention A: earns from T+1)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```

**Ambiguity flag for the builder:** the mode `cjtu_rvol` computes BOTH
the RV predictor (as X) and, incidentally, an RV series; the mode
selection only changes which series feeds the OLS (`if self.mode ==
"cjtu_downside": X.loc[t] = _gpd_var(...)` else RV). The stray line
`(-r_d).rename("loss")` is a no-op.
