# Algorithm Strat Spec — nltsmom (Nonlinear Time Series Momentum, Ferson–Siegel form)

Source: Tobias J. Moskowitz, Andrea Sabbatucci, Andrea Tamoni & Björn
Uhl, "Nonlinear Time Series Momentum", version dated 17 Dec 2025;
AFA 2027 program.
Sandbox file: `research/sandbox/sandbox_strategy_nltsmom.py`
Literature: `docs/literature/moskowitz_sabbatucci_tamoni_uhl_nonlinear_tsmom_2025.pdf`

## 1. Universe and data

- LABELED ETF-panel adaptation of the paper's 55 front-month futures
  (the repo has no futures panel). Fixed 10-ETF universe from
  `data/taa_prices.csv` (via `ensure_cache`): SPY, QQQ, IWM, EFA,
  EEM (equity), TLT, IEF (rates), GLD, DBC (commodity), VNQ (REIT).
- Daily adjusted closes; trading days only (rows where SPY traded —
  the panel sits on a weekday grid with all-NaN holiday rows).
- Portfolio start: first date all 10 assets have a valid weight
  (DBC inception 2006-02 + 260d warmup → 2007-02-21).

## 2. Signal construction (per asset i, day t)

1. `rets` = daily simple returns.
2. Vol: `sig_daily` = rolling 260-trading-day std of daily returns;
   `sig_ann = sig_daily * sqrt(252)`.
3. Signal (paper eq. 3, verbatim): `s = (P_t / P_{t-T} − 1) / sig_ann`,
   T ∈ {21, 62, 260} for the 1m / 3m / 12m lookbacks. The SAME
   one-year vol denominator is used for every lookback.
4. Position map:
   - FS: `f(s) = s / (0.394 * (s² + 1))` — Ferson & Siegel closed
     form, λ = 0.394 placed in the denominator per the paper's own
     calibration arithmetic (sd of `s/(s²+1)` under N(0,1) is
     0.3945, so denominator placement yields Var(f) ≈ 1 exactly as
     the paper states; numerator placement would require λ = 2.535).
   - Linear control: `f(s) = s`.
5. Dollar weight (paper eq. 5): `w_i = (0.12 / sig_ann_i) * f(s_i)`.

## 3. Portfolio formation

- Daily modes: weights recomputed every trading day; position set at
  close t earns day t+1's return (single `shift(1)`).
- Monthly modes (`*_m`): weights sampled at each month-end and held
  flat (forward-filled) until the next month-end.
- Portfolio daily return = equal-weight mean across the 10 assets of
  `w_i * r_i` (MOP across-market convention). Long/short, unfloored.
- Costs: none in the headline (paper's futures Sharpes are gross);
  turnover is material for the daily modes — see the file docstring.

## 4. Mode configs

| Mode | Map | Lookback | Rebalance | Notes |
|---|---|---|---|---|
| nltsmom_fs12 | FS | 260d | daily | paper headline |
| nltsmom_fs3 | FS | 62d | daily | |
| nltsmom_fs1 | FS | 21d | daily | lower bound on paper's 1M claim (ANN variant is ML, not built) |
| nltsmom_lin12 | linear | 260d | daily | control |
| nltsmom_lin3 | linear | 62d | daily | control |
| nltsmom_fs12_m | FS | 260d | monthly | paper monthly variant |
| nltsmom_lin12_m | linear | 260d | monthly | control |

## 5. Deviations from the paper (labeled)

- D1 universe: 10 ETFs vs 55 futures; no collateral yield.
- D2 vol estimator: rolling 260d realized vol serves both as the
  signal denominator and as the position-scale forecast σ̂_{t+1|t}
  (the paper's forecast estimator is a modeling choice).
- D4 costs: gross.
- D5 sample: 2007-02 → 2026-10 vs paper 1980–2024.
- The ANN-estimated nonlinear variant is deliberately not built
  (standing ML gate).

## 6. Validation (2026-10-23)

Ours (ETF adaptation, gross) vs paper (futures, OOS Sharpe): fs12
0.35 vs lin12 0.45 (paper 0.83 vs 0.70 — ordering does NOT
replicate); fs3 0.11 vs lin3 −0.05 (paper 0.47 vs 0.33 — ordering
replicates); fs12_m 0.48 vs lin12_m 0.54 (paper FS 0.65). Drawdown
mechanism replicates: FS MaxDD −15.27% vs linear −21.42% at 12M.
Verdict: PARTIAL. Full numbers in the strategy file docstring.
