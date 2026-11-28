# Source — Single-Asset Adaptive Leveraged Volatility Control (arXiv 2603.01298)

- **Authors:** Nikhil Devanathan, Dylan Rueter, Stephen Boyd, Emmanuel Candes, Trevor Hastie, Mykel J. Kochenderfer, Arpit Apoorv, David Soronow, Igor Zamkovsky. BlackRock AI Lab and Index Services. PDF title page 1 April 2026; arXiv:2603.01298v2 dated 30 March 2026. An earlier note said 2026-08-24; that date is not on this PDF.
- **URL:** https://arxiv.org/abs/2603.01298 (HTML read 2026-11-08).
- **PDF:** docs/literature/devanathan_2026_adaptlevvol.pdf (arXiv, fetched 2026-11-09).
- **Rule:** EWMA variance with half-life 126, beta = exp(-log(2)/126), finite-sample normalization (1-beta)/(1-beta^k). Daily target 0.15/sqrt(252). L=1.5. e = log(strategy_vol/target). kappa = (1-theta)*clip(-g*e, -1, 1) + theta*kappa_prev, g=55, theta=0.6. w = min(exp(kappa)*target/asset_vol, L). First 10 sessions are open-loop (kappa=0). Cash earns the Fed Funds effective rate, including when borrowed. 5bp on traded notional.
- **Table 1, IVV, 2000-06-08 to 2024-12-31:** volatility control return 8.2%, vol 14.9%, Sharpe 0.42, max DD 37.1%, turnover 1105%. Open-loop 6.8% / 14.9% / 0.33 / 38.6% / 93%. IVV 7.8% / 19.1% / 0.31 / 55.3%.
- **Not used:** the 44-ETF cohort, which the paper selects using realized test-period returns above 5%.
