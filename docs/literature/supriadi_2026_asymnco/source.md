# Source — Asym-Sticky-NCO (arXiv 2611.05310)

- **Author:** Supriadi. https://arxiv.org/abs/2611.05310 (HTML read 2026-11-08).
- **PDF:** docs/literature/supriadi_2026_asymnco.pdf (arXiv, fetched 2026-11-09).
- **Runner numbers:** `compute_stats` through 2026-10-15 is CAGR 8.94%, Sharpe 0.47, MaxDD -23.18%. Cut at 2025-01-31 it is 8.88% / 0.48 / -17.57%. The 9.04% figure was a 252-session CAGR of that cut, not the runner print. Through 2026-11-06 the same print is 7.54% / 0.39 because of the Nov 2-6 drop.
- **Not the same paper as** arXiv 2610.27751, which is already in research/sandbox/REJECTED.md.
- **Rule (not built):** monthly, 11 GICS sector ETFs. 24-month downside semi-covariance, Ward clustering into three groups, nested allocation. Expanding two-state Gaussian HMM on monthly SPY return and standardized VIX, sticky prior kappa=0.30, confidence 0.65. Bull objective is downside-variance minus gamma=1.2 times excess return, plus L1 turnover penalty 0.015. Bear objective is minimum downside variance. The prose calls the bull objective Sortino; the equation is a utility.
- **Table I, Aug 2020-Dec 2025, 65 months:** proposed CAGR 13.41%, vol 17.71%, Sharpe 0.63, max DD -14.22%. SPY: 16.36%, Sharpe 0.86, max DD -23.93%. PBO 0.85.
- **Disposition:** built after the President overrode the 17 October 2026 ML gate for this strategy only, on November 8, 2026. The gate is unchanged for every other strategy.
- **Our paper window (Aug 2020-Dec 2025, 65 months, monthly marks):** CAGR 10.39%, vol 14.62%, excess Sharpe 0.55, max DD -15.63%. Table I is 13.41% / 17.71% / 0.63 / -14.22%. Partial, not a match.
