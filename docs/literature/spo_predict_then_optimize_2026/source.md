# Smart Predict–then–Optimize Paradigm for Portfolio Optimization in Real Markets

- **URL:** https://arxiv.org/html/2601.04062v2 (v2; arXiv:2601.04062)
- **PDF:** https://arxiv.org/pdf/2601.04062v2 (saved locally as `paper-page.pdf`)
- **Authors:** Yi Wang, Takashi Hasuike (Waseda University)
- **Journal:** Expert Systems with Applications (listed on the arXiv page)
- **Capture date:** 2026-10-19
- **Status:** arXiv preprint (Jan 2026), HTML full text read in full.

## Claims captured

1. Decision-focused learning (SPO+ surrogate loss, Elmachtoub & Grigas 2022)
   trained on linear predictors aligns learning with downstream portfolio
   decision quality better than pointwise prediction accuracy.
2. U.S. ETF universe, data 2015/01/01–2025/01/01, rolling-window backtest with
   monthly rebalancing, **backtest period 2016–2024** (Table 4).
3. Rolling protocol: at each month *t*, retrain from scratch on
   [t−12, t−3], time-ordered validation [t−3, t] (Optuna), hold position over
   [t, t+1].
4. Features: log returns; SMA + price bias; RSI + MACD differences;
   Bollinger band width; volume-based indicators.
5. Portfolio layer: MaxReturn, MaxReturn + transaction fee (γ=0.005,
   ||w−w_{t−1}||₁), MaxReturn + fee + ℓ₂ regularization (λ=0.42).
6. A proportional transaction fee of 0.005 is deducted from portfolio returns
   based on turnover ||w_t − w_{t−1}||₁, applied uniformly to all strategies.
7. Published headline results (2016–2024, annualized):
   - SPO+ (no fee in objective): **14.05% return, Sharpe 0.785,
     Sortino 0.728**, vol 19.09%, MaxDD −28.71% — best risk-adjusted.
   - SPO+ (γ=0.005): 10.54% / 0.715 / 0.699.
   - SPO+ (γ=0.005, λ=0.42): 7.69% / 0.550 / 0.512.
   - PtO Markowitz (MSE linear + Markowitz): 9.00% / 0.659 / 0.624.
   - Classical MaxSharpe: 7.13% / 0.574 / 0.514.
8. COVID-19 2020: SPO+ 35.48% / Sharpe 1.128; SPO+ with fee and RobustSPO
   (ρ=0.1) 46.92% / Sharpe 2.170 / MaxDD < −10% vs PtO 20.63% / 0.796 / −30.22%.
9. Core claim: decision-focused training consistently improves risk-adjusted
   performance over predict–then–optimize baselines; robust through adverse
   regimes.

## Notes for the implementation

- The feasible set W is never defined explicitly; the discussion of corner
  solutions ("allocating most of the capital to a single asset") implies the
  long-only fully-invested simplex. Implemented as labeled reconstruction.
- ETF universe composition and count are not disclosed; we use a 15-ETF
  liquid U.S. panel.
- Exact feature lookbacks/parameters are not disclosed; standard parameters
  (RSI 14, MACD 12/26/9, Bollinger 20/2, SMA 21/63/200) used as labeled
  reconstruction.
- Volume data is not in the repo price panel; volume indicators are replaced
  with a 21/63-day realized-volatility ratio as a trading-activity proxy.
- Monthly training samples (pooled across assets): one linear model per
  refit, vs. the paper's daily sampling in PyEPO.
- Optuna tuning is approximated by a small lr×epochs grid on the validation
  window, scored by validation decision quality.
