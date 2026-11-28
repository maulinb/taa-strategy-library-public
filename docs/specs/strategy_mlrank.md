# Implementation Spec — MLRank (ML cross-sectional stock ranking / selection)

**File:** `strategy_mlrank.py` (classes `MLRank`, `MLRankStacked`)
**Source:** Gu, Kelly & Xiu (2020), "Empirical Asset Pricing via Machine
Learning," *RFS* 33(5) — methodology adapted, **NOT a replication**: G-K-X used
94 characteristics (mostly accounting) on ~30,000 CRSP stocks; we use 28
features (15 price/volume/trend + 13 FMP fundamental) on index members. ADX
from Wilder (1978); per-stock adaptive lookback/trend-consistency/R² are
original additions (Oct 10, 2026, Maulin's direction).
**Replication status:** methodology adaptation (labeled throughout). No claim
to reproduce G-K-X numbers.
**Spec scope:** 6 base modes (`MLRank`) + 4 stacked modes (`MLRankStacked`).
Results live on `res.equity_net` (net of the 2bps cost), not on a generic
equity curve — see §5.

## 1. Modes

| Mode | Model | Features | Description |
|---|---|---|---|
| `mlrank_ridge` | Ridge (α=1.0) | all (28) | price + fundamentals |
| `mlrank_xgb` | XGBRegressor | all (28) | 300 trees, depth 4, lr 0.05, subsample/colsample 0.8, λ 1.0, seed 42; xgboost 3.4.1; requires xgboost installed |
| `mlrank_ensemble` | ensemble | all (28) | ridge + xgb blend |
| `mlrank_momonly` | pure 12m-skip-1m momentum rank | price | no ML — isolates whether ML adds anything beyond naive momentum |
| `mlrank_adaptivetrend` | no ML — per-stock adaptive trend score | price | best trailing window + consistency + regime; equal-weighted z-scores |
| `mlrank_fundamental` | Ridge | fund (13) | fundamentals-only |
| `mom50_xgb10` | 12-1 momentum top-50 pool → xgb ranks within → hold 10 | — | stacked (Oct 10, 2026) |
| `mom50_xgb20` | 12-1 momentum top-50 pool → xgb ranks within → hold 20 | — | stacked |
| `mom50_xgb30` | 12-1 momentum top-50 pool → xgb ranks within → hold 30 | — | stacked |
| `xgb50_mom20` | xgb top-50 pool → 12-1 momentum ranks within → hold 20 | — | stacked (reverse) |

`MODE_REGISTRY = {6 base modes → MLRank} ∪ {4 stacked modes → MLRankStacked}`.

## 2. Universe (exact tickers and roles)

**No per-mode `tickers` dict exists.** The universe is the `index` constructor
parameter (default `"sp500"`; allowed: `sp500`, `nasdaq100`, `dow30`, `sp600`),
loaded from the self-loaded OHLCV parquet `{index}_ohlcv.parquet` (MultiIndex
columns: Open/High/Low/Close/Volume). **Membership is point-in-time** via
`members_on(index, date)` — no survivorship bias by construction. There are no
named ticker roles (stock picker); the only cash fallback is
`MIN_ELIGIBLE = 5`: if fewer than 5 stocks are eligible in a month, the strategy
**holds cash** (no weights emitted that month).

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded daily OHLCV (parquet), NOT the runner panel. The
  runner supplies only a non-empty panel via `required_tickers() = ["SPY"]`
  ("S is not used beyond the call signature the runner expects").
- **Fundamentals (fund/all feature sets):** `data/fundamentals_pit_q.csv`
  (FMP quarterly statements), PIT via `acceptedDate` (filing date;
  period-end + 45d fallback), TTM-summed flows, forward-filled to monthly.
  **Labeled caveats:** up to ~4 months staleness between filings; pulled for
  current S&P 500 members only (~500 tickers, 60 quarters) — historical PIT
  members that left the index lack fundamentals, so early-year training tilts
  toward survivors. Price-only modes are unaffected.
- **Features (PIT — every feature uses data ≤ the month-end close):**
  - Momentum: `ret_1m` (21d), `ret_3m` (63d), `ret_6m` (126d),
    `ret_12m_skip` (252d skipping most recent 21d)
  - Risk: `vol_3m` (63d realized vol, annualized)
  - Absolute momentum: `sma200_dist` (C/SMA200−1), `abs_trend200`
    (1{C>SMA200}), `abs_12m_pos` (1{ret_12m_skip>0})
  - Size: `size_logdvol` (log 63d mean dollar volume)
  - Adaptive trend: `mom_best` (momentum at the stock's own best trailing
    window), `best_hitrate` (trailing hit-rate of that window, HITRATE_K=12),
    `frac_pos_12m` (fraction of last 12 monthly returns > 0), `slope_tstat`
    (t-stat of log-price-on-time slope, 126d), `r2_trend` (R² of log-price on
    time, 126d), `adx14` (Wilder ADX(14))
  - Fundamentals (13): `ey_ttm`, `bp`, `sp_ttm`, `ebitda_ev`, `roe_ttm`,
    `roa_ttm`, `gross_margin`, `op_margin`, `debt_equity`, `current_ratio`,
    `fcf_yield`, `rev_growth_yoy`, `earn_growth_yoy`
- **Training:** walk-forward, expanding window, **refit every 12 months**
  (`REFIT_EVERY = 12`); minimum 12 labeled months before the first fit
  (`MIN_TRAIN_MONTHS = 12`). Labels are the raw next-21-trading-day return
  (`FWD_DAYS = 21`, positional, PIT for training — label for month j uses only
  data ≤ month-end j for features; future returns only for months strictly in
  the past).
- **Signal calendar:** month-ends from the OHLCV panel; scores computed from
  data ≤ the month-end close.

## 4. Signal computation (per month-end t)

```
elig = stocks with 260d price history (HIST_DAYS) and PIT membership at t
if len(elig) < 5: hold cash (skip month)
scores = model.predict(features_t)          # ridge / xgb / ensemble
          | rank(ret_12m_skip)              # momonly
          | adaptive trend z-score          # adaptivetrend
          | xgb-then-mom / mom-then-xgb     # stacked (§1)
picks = top-K by score (K = top_k, default 20; min(K, len(elig)))
```

Eligibility requires the core features (`ret_12m_skip`, `ret_1m`, `vol_3m`)
non-NaN. ML modes need a fitted model (≥ 12 labeled months); otherwise the
month is skipped. RankIC is recorded monthly (Spearman rho of scores vs
realized forward returns) — diagnostic only.

## 5. Position sizing, execution, and costs

- **Top-K equal-weight long-only** (K=20 default; stacked modes hold 10/20/30
  per their config). Weights `1/K` each; no leverage, no shorting.
- **Next-open execution with exact daily accounting (Maulin's rule):** at
  month-end close t the top-K is selected; on the next trading day d the old
  portfolio earns overnight (`O_d/C_t`), the trade to new weights happens at
  the **open** paying `gamma` on turnover, and the new portfolio earns intraday
  (`C_d/O_d`). Buy-and-hold between rebalances with drift-exact weights.
  `res.execution = "open"`. `res.equity_net` is the net-of-cost equity curve;
  `res.daily_turnover` is recorded.
- **Costs: GAMMA = 0.0002 (2 bps one-way)** — turnover × 2bps deducted on the
  trade day (`rarr[d_pos] = ov × (1 − gamma×to) × intra − 1`). First entry pays
  on full notional; subsequent trades pay on half the absolute weight change
  (`to = |w_new − w_drift|/2`, the standard one-way convention).
- A same-universe **equal-weight benchmark** is computed alongside
  (`equity_bm`) for comparison.
- Track record starts at the first trade date; pre-trade period is trimmed
  (repo rule).

## 6. Panel contract

Does NOT override `Algo.prepare_panel` — but the contract is **effectively
moot**: `run(S)` ignores the panel and calls `_run_monthly()`, which
self-loads the index OHLCV parquet (and fundamentals CSV). The runner's trim
cannot change the strategy's output. `required_tickers()` returns `["SPY"]`
only to give the runner a non-empty panel.

## 7. Reference results (for validation, not for fitting)

From the module docstring's DRAWDOWN ANATOMY (observed, 2017-03-01 → 2026-10-09,
bias-free; full table in `data/mlrank_validation_20261010.csv`):

| Mode | MaxDD | Notes |
|---|---|---|
| `mlrank_xgb` | −61.9% | worst; overfits noisy labels; 7.0×/yr turnover |
| `mlrank_ridge` | −45.3% | simpler, less overfit; still loads on high-beta winners |
| `mlrank_momonly` | −40.6% | pure momentum-crash exposure (Mar-2020 V-reversal) |
| `mlrank_fundamental` | −34.1% | shallowest; value/profitability tilt defensive; 2.3×/yr turnover |

Lesson (author): on 2017–2026 large caps, ML complexity hurts — best
risk-adjusted mode is simple momentum (CAGR) or fundamentals-only
(Sharpe/drawdown). **RankIC ≈ 0 everywhere** (mlrank_xgb 0.008): returns come
from factor tilts, not true rank prediction. For per-mode CAGR/Sharpe/turnover,
see `data/mlrank_validation_20261010.csv` — re-run before quoting.

## 8. Pseudocode

```
INPUT: self-loaded {index}_ohlcv.parquet (OHLCV MultiIndex), fundamentals_pit_q.csv
for each month-end t:
    elig = PIT members with 260d history and core features; if <5: cash; continue
    if ML mode: refit (expanding window, every 12m, ≥12 labeled months) → model
    scores = predict / rank / adaptive-score / stacked two-stage
    picks = top-K by score → w = 1/K each
    next trading day d: overnight earn (O_d/C_t); trade at open paying 2bps×turnover;
                       intraday earn (C_d/O_d); buy-and-hold until next rebalance
OUTPUT: AlgoResult with X_d from panel closes; equity_net net of costs; daily_turnover; rankic
```

## 9. Known deviations / maintenance notes

1. **Not a G-K-X replication** — 28 vs 94 characteristics, index members vs
   CRSP, top-20 long-only vs decile long-short; labeled throughout.
2. **Fundamental survivorship tilt** in early years (pulled for current members
   only) — labeled; price-only modes unaffected.
3. **RankIC ~0** — the author's own verdict is that the models capture factor
   tilts, not rank signal; don't present as stock-picking alpha.
4. **`mlrank_xgb`/stacked-xgb modes require xgboost**; `__main__` smoke test
   skips them if not installed.
5. The 5 ML-strategy torch/xgboost dependency note in memory applies: without
   xgboost the xgb modes skip.
