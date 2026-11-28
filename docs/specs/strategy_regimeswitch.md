# Implementation Spec — Regime-Switching Factor Allocation (Shu & Mulvey 2024)

**File:** `strategy_regimeswitch.py` (class `RegimeSwitchFactor`)
**Source:** Yizhan Shu & John M. Mulvey, "Dynamic Factor Allocation Leveraging
Regime-Switching Signals", arXiv:2410.14841 (2024).
**Replication status:** LABELED RECONSTRUCTION.
**Spec scope:** the single-mode `regimeswitch` implementation and its full
signal/optimizer stack. DISTINCT from `strategy_shu_jump.py` (Shu, Yu &
Mulvey 2024, arXiv:2402.05272 — a 0/1 SPY-vs-cash rule on a plain jump model;
different paper, authors, method, and universe).

## 1. Modes

| Mode | fit_window | infer_window | lambda grid | BL τ | BL δ | Description |
|---|---|---|---|---|---|---|
| `regimeswitch` | 500 trading days | 250 trading days | {20, 80, 320} | 0.05 | 2.5 | Sparse jump model per factor (bull/bear on active returns) → Black-Litterman tilt across market + 6 factors, EW prior, long-only fully-invested max-Sharpe. |

This is the only mode in `MODE_REGISTRY`.

## 2. Universe (exact tickers and roles)

Roles are per-algorithm (declared in `MODE_REGISTRY`, read from config by the
algo — never ticker literals):

- `market`: `SPY` (S&P 500 ETF) — the benchmark leg; all active returns are
  computed against it.
- `factors` (fixed order — value / size / momentum / quality / low-vol /
  growth): `IWD, IWM, MTUM, QUAL, USMV, IWF`.

Full traded universe = the 7 tickers above. The docstring notes QUAL starts
2013-07, so out-of-sample begins ~2015 (the first usable signal needs
fit_window + feature warmup; see §8).

## 3. Data inputs and point-in-time timing

- **Prices:** daily split/dividend-adjusted closes (Yahoo `auto_adjust=True`
  style). If the runner passes a panel it is used; otherwise
  `run_daily_direct` self-loads `data/taa_prices.csv` via
  `ensure_cache("taa_prices.csv")`.
- **Signal calendar:** the last trading day of each calendar month (group
  daily rows by calendar month, take the last row — not `resample("ME")`).
- **All quantities are causal:** every feature, z-score, and regime inference
  at date t uses data through t only (expanding means with
  `min_periods=int(halflife)` for EWM; rolling windows with full
  `min_periods`). The one documented non-causal choice is in §4 below.

## 4. Signal computation (per month-end signal date T)

Let `dret` be daily total returns, `a_f(t) = dret_f(t) − dret_SPY(t)` the
factor's active return, `m(t) = dret_SPY(t)`.

**Step 1 — causal features (~9 per factor).** For each factor f, on each
trading day:
- `dd10/dd20/dd60` = EWM downside deviation: `sqrt(EWM(neg², halflife))`
  where `neg = a_f` clipped above at 0; halflives 10/20/60
- `sort20` = EWM(a,20) / dd20, `sort60` = EWM(a,60) / dd60
- `m63` = trailing-63d mean active return × 252; `v63` = trailing-63d active
  vol × √252
- `sh126` = trailing-126d active Sharpe (mean/std × √252)
- `dddepth63` = trailing-63d active-drawdown depth (cumactive / trailing-63d
  max − 1, then trailing-63d min)
- `mkt63` = trailing-63d mean SPY return × 252; `mktv63` = trailing-63d SPY
  vol × √252

(paper: ~20 features of risk/return + market environment; we implement 9 of
the same families — labeled deviation D2.)

**Step 2 — quarterly SJM refit (per factor).** On the first signal date of
each calendar quarter `(year, quarter)`, refit the sparse jump model for
factor f on the trailing `fit_window = 500` trading days of features:
- z-score features using window means/stds; sparse feature weights =
  F-ratios of a 2-means split of the z-scored features
  (`_sparse_weights`: between-cluster / within-cluster variance per
  feature, floored at 2% of the mean F, normalized to sum 1) — D3: the
  paper optimizes Nystrup-2021 penalized weights; we use the F-ratio proxy.
- Fit the 2-state jump model by coordinate descent
  (`regime_models.fit_jump_model`) on the √weight-scaled features,
  `n_restarts=1`, `max_iter=25`, `seed=1000+factor_index` (Oct 2026: reduced
  from 2 restarts/40 iters after quarterly refits tripped the runner's
  per-strategy timeout).
- Choose λ from {20, 80, 320} by the paper's tuning metric: the hypothetical
  single-factor long-short Sharpe — bull: long factor/short market; bear:
  reverse — with a 1-day application delay, evaluated in-sample on the fit
  window's DP path. (D4: in-sample DP path, hyperparameter selection only.)
- `bull` = the state with the higher mean active return on the fit window.

**Step 3 — monthly online regime inference.** At each month-end T (not only
at refits), for each factor: take its trailing `fit_window` days of features,
standardize with the quarter's stored means/stds/weights, drop NaN rows,
keep the last `infer_window = 250` valid days, and run the DP online-state
inference (`jump_online_state`) with the quarter's fixed centroids and λ.
Current regime = the last state: `"bull"` if it equals the fit's bull state,
else `"bear"`.

**Step 4 — Black-Litterman allocation.** On the trailing 252 trading days of
returns of the 7 tickers:
- Σ = annualized sample covariance (252×) + 1e-8 I; EW prior
  π = δ·Σ·w_EW, δ = 2.5.
- One absolute view per factor with a regime: P = (1 on factor, −1 on SPY);
  Q = ±|trailing-63d mean active return (annualized)|, sign + for bull,
  − for bear.
- τ = 0.05; Ω = diag(max(diag(τ·P·Σ·Pᵀ), 1e-10)); posterior mean from the
  standard BL formula.
- Optimizer: long-only fully-invested max-Sharpe (SLSQP, bounds [0,1],
  Σw = 1; falls back to EW on failure). (D6: the paper says "fully-invested,
  long-only multi-factor portfolio", optimizer unspecified.)

If a factor has no valid regime that month it is skipped (its weight comes
only through the EW prior); if no regimes exist at all, the month emits no
weights. BL needs ≥126 valid trailing days (`len(hist) < 126` → skip).

## 5. Portfolio construction

- **Target weights:** the BL max-Sharpe vector over [SPY + 6 factors],
  long-only, fully invested (sums to 1; no cash leg — a bear regime only
  de-tilts a factor toward market weight, never hedges or exits).
- **Rebalance:** monthly, at month-end close T, decision-aligned; the
  runner's `B.shift(1)` (Convention A) applies the 1-day execution lag.
  Between signals, weights are held constant (forward-filled).

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| λ grid tie (equal LS Sharpe) | First (lowest λ) strictly-greater comparison keeps the incumbent — `sharpe > best[0]` required to displace |
| Bull-state labeling | Higher in-window mean active return; ties → state 0 (`argmax` first index) |
| NaN factor features in a quarter | Factor skipped that month (no regime); months with zero regimes emit no weights |
| Missing tickers in panel | Not guarded — the BL covariance over `self.universe` requires all 7 present |
| Solver failure | Falls back to EW (not an error) |

## 7. Hyperparameter protocol (frozen vs refit)

- **Refit quarterly (per factor):** centroids, feature weights, bull label,
  λ selection. (D5: the paper's refit schedule is its own; ours is
  quarterly.)
- **Re-inferred monthly:** the regime state, on trailing-250d data with
  fixed quarterly parameters.
- **Rebalanced monthly:** the BL portfolio.
- **Never re-estimated inside the loop:** feature definitions, λ grid,
  τ, δ, fit/infer windows, and the view construction (Q = ±|63d mean
  active|).

## 8. Warmup, validity, and start of track record

- `min_history_months = 30`. A usable signal needs `fit_window = 500`
  trading days of NaN-free features, and the longest feature window (126d)
  must itself warm up before the fit window starts → ~626 trading days
  (~30 calendar months). The docstring flags that the old value of 12
  understated this by more than half.
- Signal requires `loc >= fit_window` at the month-end index (month-ends
  before that emit nothing); the first OOS signal is therefore ~2015
  given QUAL's 2013-07 start.
- The track record is trimmed inside `run_daily_direct` to the first date
  with all 7 tickers valid, and to the first valid daily weight row;
  leading NaNs stay NaN (no zero-fill through warmup). (Convention A per
  §5.)
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — it relies on the runner default (trim to the
  common valid period). Note `run_daily_direct` additionally self-trims
  (`px[tickers].dropna(how="all")`, then starts at the first all-valid
  row), so it is robust to an untrimmed panel as well. The signal
  computation itself always runs on the post-trim panel.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly, at the last trading day of each calendar month.
- **Signal → execution:** decision-aligned at T; effective T+1 via the
  runner's `B.shift(1)` (Convention A). The standalone `main()` applies
  the same lag explicitly (`res.B.shift(1)`).
- **Between signals:** constant weights (daily forward-fill).
- **Daily returns accounting:** r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1).

## 10. Worked example

At month-end T, suppose the 6 factor regimes infer as
bull: IWM, MTUM, QUAL; bear: IWD, USMV, IWF. The BL step builds 6 views —
e.g. view on MTUM: P = +1 MTUM / −1 SPY, Q = +|63d mean active| — with the
EW prior and τ = 0.05, δ = 2.5, then solves the long-only max-Sharpe
portfolio on the posterior. Bull factors get tilted above their EW weight
(≈1/7), bear factors below; SPY absorbs the residual so the book stays
100% invested. These weights take effect on T+1 and are held all month.
(The exact tilts depend on the trailing-252d covariance and are not
hand-computable.)

## 11. Reference results (for validation, not for fitting)

From the docstring's Oct 13, 2026 smoke backtest (walk-forward, monthly
rebalance, T+1 execution):

- `regimeswitch`: **15.00% CAGR / 0.794 Sharpe / −31.55% MaxDD**
  (2016-01-29 → 2026-10-13). Window start ≈ first usable signal (QUAL
  2013-07 + ~30-month warmup).
- A per-mode validation CSV is written by `main()`:
  `data/regimeswitch_validation_20261013.csv`.

Paper context: Shu & Mulvey report the dynamic portfolio raises the
information ratio vs the market from ~0.05 (EW benchmark) to ~0.4
(~0.4–0.5 vs the EW benchmark itself), with better Sharpe and max
drawdown; the paper's window is longer (their factor-index history vs
our ETF window starting ~2015).

## 12. Known deviations from the paper

D1. ETF proxies (IWD/IWM/MTUM/QUAL/USMV/IWF) for the paper's long-only
    factor indices; QUAL starts 2013-07 so OOS begins ~2015 vs the
    paper's longer index history.
D2. 9 features instead of ~20 (same families).
D3. SJM sparsity = 2-means F-ratio weights (paper: Nystrup 2021
    penalized optimization); jump core identical.
D4. λ grid {20, 80, 320} selected on an in-sample DP path over the
    500d tuning window (hyperparameters only; monthly signals use
    causal online inference).
D5. Quarterly SJM refit / monthly regime inference / monthly BL
    rebalance; next-open execution.
D6. BL posterior → long-only max-Sharpe (paper: "fully-invested,
    long-only multi-factor portfolio", optimizer unspecified).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 7 tickers
D = daily total returns of P;  A_f = D_f − D_SPY  (per factor f)
FEAT[f](t) = 9 causal features from trailing windows (EWM halflives 10/20/60; 63d; 126d)
FITS = {}   # factor -> (quarter_key, {mean,std,fw,centroids,lam,bull})
for each month-end T (last trading day), in chronological order:
    if T has < 500 trading days of history:  continue
    q = (T.year, quarter(T))
    REGIMES = {}
    for each factor f (seed = 1000 + factor_index):
        F = FEAT[f] over trailing 500d ending T;  skip if any NaN
        ACT = A_f over trailing 500d ending T
        if (f,q) not in FITS:   # quarterly refit
            z-score F; fw = F-ratio 2-means weights
            for lam in {20,80,320}:
                (centroids, path) = fit_jump_model(sqrt(fw)-scaled Z, lam, 2 states, 1 restart, 25 iters)
                bull = state with higher mean ACT on the window
                ls_sharpe = Sharpe of (position = sign(path==bull), 1-day delay) × A_f
            keep (lam, centroids, bull) with best ls_sharpe
        standardize F with fit stats; drop NaN rows; keep last 250
        state = jump_online_state(last-250d, fixed centroids, lam, window=250)
        REGIMES[f] = "bull" if state == bull else "bear"
    if REGIMES empty:  continue
    HIST = trailing 252d of D (all 7 tickers); skip if < 126 rows
    Sigma = 252 * cov(HIST) + 1e-8 I;  pi = 2.5 * Sigma @ (1/7)
    for each f in REGIMES:  view = (+1 on f, −1 on SPY); Q = sign(regime) * |63d mean active(f)| (annualized)
    mu_post = BL(pi, Sigma, views, tau=0.05, Omega=diag)
    w = argmax long-only max-Sharpe(mu_post, Sigma)  # SLSQP, else EW
    emit w as target weights for T   # runner applies T+1 execution lag
```

## 14. Notes / ambiguities

1. **Seed usage:** KMeans and the jump-model fit use fixed seeds
   (`seed=1000+fi`, KMeans `random_state=seed`), so the quarterly refits
   are deterministic given the same data — but a builder must use the
   same seeds to bit-reproduce.
2. **No prepare_panel override** (§8) — deliberately rely on the runner
   default. The strategy's own trim inside `run_daily_direct` is
   belt-and-braces, not a contract change.
3. `scipy.optimize.minimize` SLSQP is used for the max-Sharpe solve; the
   tolerance/iteration settings (`maxiter=500, ftol=1e-10`) are part of
   the spec for exact reproduction.
