# Implementation Spec — Statistical Jump Model 0/1 (Shu, Yu & Mulvey 2024)

**File:** `strategy_shu_jump.py` (class `ShuJumpRegime`)
**Source:** Yizhan Shu, Chenyu Yu & John M. Mulvey, "Downside Risk Reduction
Using Regime-Switching Signals: A Statistical Jump Model Approach",
arXiv:2402.05272 (Feb 2024, rev Aug 2024); Journal of Asset Management 25(5),
493–507 (2024).
**Replication status:** faithful re-implementation of the disclosed procedure
(with labeled deviations D1–D8 below).
**Spec scope:** all 3 modes of `MODE_REGISTRY`.

## 1. Modes

| Mode | Model | Train | Validation | Tuning grid |
|---|---|---|---|---|
| `jm_01_sp500` | jump (statistical jump model) | 12 y (3000 trading days) | 8 y | λ ∈ {0, 10, 30, 70, 140, 300} (regime_models units = paper Table 3 {0, 5, 15, 35, 70, 150}, doubled — D8) |
| `jm_01_sp500_short` | jump | 8 y | 4 y | same λ grid |
| `hmm_01_sp500` | 2-state Gaussian HMM (paper's benchmark, Bulla et al. 2011) | 12 y | 8 y | k-smoothing ∈ {0, 2, 4, 8, 20} days |

All modes: 0/1 strategy — 100% in the equity leg when a bull regime is
anticipated, 100% in the risk-free leg when a bear regime is anticipated,
with the paper's 1-day trading delay and 10bp one-way costs in the
hyperparameter-selection objective.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Leg |
|---|---|---|
| `equity` | SPY | S&P 500 equity leg (total return; our deviation D1 — the paper uses the S&P 500 total-return index from Bloomberg from 1970) |
| `cash` | TBILL | synthetic T-bill total-return series built from FRED DTB3 (our deviation D2 — same economic concept as the paper's 3-month T-bill yield) |

The TBILL leg is synthesized from the daily FRED DTB3 annualized rate
(local `data/fred_cache.csv`): monthly simple return = DTB3/12, spread
geometrically (evenly) across that month's trading days. PIT timing
(fixed 2026-11-17, verdict batch E2): month m accrues at the rate
observed at the end of month m−1 (the rate known when the month
begins); before the fix each month accrued at its own month-end rate
(a small look-ahead on the cash leg). Measured effect vs the Nov 16
baseline: jm_01_sp500 CAGR 4.90% → 4.80%, Sharpe 0.73 → 0.72, MaxDD
unchanged; the short and HMM modes are unchanged at print precision
(short MaxDD −22.63% → −21.75%).

## 3. Features (JM modes)

Computed from the **excess-return series** (equity total return minus
cash return):

- EWM downside deviation, halflife 10 trading days (scaled × √2).
- EWM Sortino ratios, halflives 20 and 60 trading days (scaled ÷ √2).
- Feature warmup: EWM `min_periods = halflife` (paper unspecified — D5);
  feature scaling order: ×√2 / ÷√2 then z-scored on the training window
  (paper states both transforms; order unspecified — D4).

The JM objective: `min_{Θ,S} Σ_t 0.5‖x_t − θ_{s_t}‖² + λ Σ_t 1(s_t ≠ s_{t−1})`
(paper v3 §3.4; the shared `regime_models` objective omits the ½ factor, so
the λ grid is the paper's Table 3 grid doubled — D8), K = 2 states, fit by
coordinate descent (DP for the state sequence given centroids, closed-form
centroids given the sequence), `n_restarts = 3`.

## 4. Signal computation

**Monthly λ selection (causal):** at the first trading day of each month,
for each candidate λ: fit the jump model on the trailing 12-year training
window (z-scored), run a single-pass forward-DP over the 8-year validation
window taking the argmin ending state per day (our simplification D3 —
~1000x faster than the paper's per-day trailing-window inference; used for
hyperparameter selection only), compute the 0/1 strategy Sharpe on the
validation window (1-day delay, 10bp one-way cost — `_sharpe_01`), and keep
the λ with the highest validation Sharpe for the following month.

**Test-month inference (exact, per the paper):** for each day of the test
month, DP over a trailing 250-trading-day window (`online_window = 250`, D6)
with the selected centroids; the last state is the prevailing regime. The
bull state = the state maximizing `−cent[:,0] + cent[:,1] + cent[:,2]`
(i.e. low downside deviation, high Sortinos).

**HMM benchmark (`hmm_01_sp500`):** 2-state Gaussian HMM on daily returns,
refit quarterly with warm start (D7 — paper implies monthly refit); bear =
higher-volatility state; filtered bear probability smoothed over k ∈
{0,2,4,8,20} days, k selected monthly by the same validation-Sharpe
procedure (1 − smoothed bear = bull signal).

**Positioning:** bull → 100% SPY; bear → 100% TBILL. Pre-signal (no signal
yet) → stay in cash.

## 5. Execution timing

**1-day delay:** the signal at end of day t is traded at end of day t+1.
The code stores `pos = sig.shift(1)` and the framework's own `B.shift(1)`
in `compute_daily_returns` earns from the t+1 close — matching the paper's
1-day delay convention. (Validation-selection uses `sig.shift(2)` inside
`_sharpe_01`, consistent with the same timing definition.)

## 6. Warmup

First live signal requires the full train + validation history:
**20 trading years (12y train + 8y valid ≈ 5040 trading days)** for
`jm_01_sp500` / `hmm_01_sp500`, **12 trading years** for
`jm_01_sp500_short` — plus the EWM feature warmup (immaterial at 20y).
With SPY from 1993-01-29, the out-of-sample window for `jm_01_sp500` is
2012-10-01 → 2026-10-11.

## 7. Panel contract

**Runner default panel (no `prepare_panel` override).** `run(S)` reads the
equity column from the runner's shared price panel (raises if missing) and
synthesizes the TBILL leg over the panel's index. The T-bill rate series
(FRED DTB3) is loaded lazily on first run.

## 8. Reference results (for validation, not for fitting)

Measured out-of-sample 2026-11-19, 10bp costs, 1-day delay (docstring
SOURCE block; after the [D8] λ-grid doubling — paper Table 3 grid doubled
because the shared `regime_models` objective omits the paper's ½ factor):

- `jm_01_sp500` (2012-10-01 → 2026-11-15): **7.57% CAGR / 8.46% vol /
  0.89 Sharpe / −20.42% MaxDD** (runner 5.29% / 0.78); bull 67.5% of days;
  median λ = 30 in doubled units (paper-equivalent 15); turnover 389%/yr.
  SPY buy-and-hold same window: 14.35% / 14.14% / 1.01 / −33.72%.
  Pre-[D8] same window, undoubled grid: 7.72% / 8.57% / 0.90 / −18.25%
  (runner 4.80% / 0.72), median λ = 35, turnover 319%/yr — doubling the
  grid did not raise the selected effective penalty (CV re-selects lower
  nominal values) and did not cut turnover.
- `jm_01_sp500_short` (2004-12-01 → 2026-11-15): **5.78% CAGR / 9.09% vol /
  0.64 Sharpe / −22.59% MaxDD** (runner 4.91% / 0.59); bull 66.5%;
  median λ = 30; turnover 369%/yr. SPY B&H: 10.77% / 16.75% / 0.64 / −55.19%.

Prior vintage (2026-10-11, undoubled grid): `jm_01_sp500`
(2012-10-01 → 2026-10-11): 6.42% / 8.47% / 0.76 / −20.30%, bull 67.9%,
median λ = 35; `jm_01_sp500_short` (2004-12-01 → 2026-10-11): 5.12% /
9.31% / 0.55 / −19.38%, bull 67.6%.

Paper Table 4 targets (1990–2023 window): JM 0/1 11.2% CAGR / 13.1% vol /
0.68 Sharpe / −26.6% MDD; B&H 10.2% / 18.2% / 0.48 / −55.2%; HMM 0/1 8.5% /
11.3% / 0.54 / −28.9%. Our windows differ (D1) — not directly comparable.

**Verdict (from docstring):** Sharpe HIGHER than paper (0.89 vs 0.68) with
much lower vol and MaxDD, but lower CAGR — our post-2004/post-2012 OOS
windows miss the 2000–02 and (for jm_01_sp500) 2008 bears where the JM's
dodge adds the most value. In strong bulls the 0/1 gives up return for
crash protection, as designed. The [D8] grid doubling is a paper-faithfulness
correction, not a performance fix: turnover stays ~8–9x the paper's 44%/yr,
and the Nov 19 [D3] experiment (sandbox rebuild) shows the validation proxy
does not explain the turnover gap.

## 9. Known deviations (all labeled D1–D8 in code)

1. SPY ETF total return from 1993-01-29 (paper: S&P 500 TR index from
   Bloomberg from 1970); our OOS is 2013→2026 vs the paper's 1990→2023.
2. Risk-free leg = synthetic T-bill TR series from FRED DTB3 (paper: 3-month
   T-bill yield per country from GFD); month m accrues at the month-(m−1)
   month-end rate (PIT timing fixed 2026-11-17 — see §2).
3. λ-selection validation uses a single causal forward-DP pass instead of
   the paper's per-day trailing-window online inference (~1000x faster;
   hyperparameter selection only — test-month signals use the exact
   procedure).
4. Feature scaling order: ×√2 / ÷√2, then z-scored (paper: order
   unspecified).
5. EWM `min_periods` = halflife (paper unspecified).
6. Online trailing window W = 250 trading days (paper cites Nystrup et al.
   2020a without stating W).
7. HMM benchmark refit quarterly with warm start (paper: monthly refit
   implied); k-smoothing selection stays monthly.
8. λ scaling (Nov 19, 2026): the paper's loss is ½‖x−θ‖² but the shared
   `regime_models` objective omits the ½, so the λ grid is the paper's
   Table 3 grid doubled, {0, 10, 30, 70, 140, 300} in regime_models units
   (see code [D8]). Previously undoubled — selected λ ran at half the
   paper's effective penalty.

## 10. Pseudocode

```
INPUT: daily SPY closes (runner panel); daily FRED DTB3 (local cache)
eq_ret, cash_ret = pct changes of SPY and synthetic T-bill series
excess = eq_ret - cash_ret
feats = [EWM DD halflife 10, EWM Sortino 20, EWM Sortino 60] (x√2 / ÷√2), z-scored on train window
for each month start ms (>= 12y train + 8y valid):
    for lam in {0,10,30,70,140,300}:   # paper Table 3 grid doubled (D8)
        fit 2-state JM on 12y train; forward-DP path over 8y validation
        score = 0/1-strategy Sharpe on validation (1d delay, 10bp one-way)
    lam* = argmax score; refit centroids at lam*
    for each day i in the month:
        state = jump_online_state over trailing 250d window (fixed centroids)
        bull[i] = (state == bull_state)          # exact per-day inference
pos = bull.shift(1); B = pos in SPY / (1-pos) in TBILL
```
