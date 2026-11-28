# Academic paper hunt — SSRN / arXiv q-fin 2024–2026 (TAA, momentum, defensive)

Started 2026-10-11. Log of papers checked: found / new / duplicate / blocked, and strategies built with validation numbers.

## Papers checked

_(table rows appended as found)_

| Paper | Year | Source/ID | Status | Strategy file | Notes |
|---|---|---|---|---|---|
| Li & Ferreira, "Follow the Leader: Enhancing Systematic Trend-Following Using Network Momentum" | 2025 | arXiv:2501.07135 | checked — skipped | — | PDF downloaded OK. Method: Lévy-area + DTW lead-lag detection, graph-learning (CVXPY/MOSEK) network momentum on 28 daily commodity futures. Requires daily futures + convex optimization; not faithfully implementable in monthly-ETF framework. Simplified version would be mostly original research. Overlaps conceptually with covered `spillover`. Logged for future work. |
| Valeyre, "Breaking the Trend: How to Avoid Cherry-Picked Signals" | 2025 | arXiv:2504.10914 | checked — skipped | — | Methodological: one simple EMA is optimal trend signal per Grebenkov-Serror theoretical Sharpe formula. Not a new allocation algorithm per se; no separate strategy to build (insight could fold into existing trend modes). |
| Xu, Li, Singh & Park, "Cross-Asset Time-Series Momentum Strategy: A New Perspective" (I-XTSM) | 2025 | SSRN 4424602; Accounting & Finance 65(3):2387-2419; DOI 10.1111/acfi.70001 | NEW — building | strategy_ixtsm.py | Peer-reviewed Jan/Sep 2025. Rule: I-XTSM = sign(past stock return) × sign(−past OVX change); long only when both positive (1m primary, 1–12m extended); industrial-metals signals drive profitability; ~45% Sharpe uplift vs TSMOM; avoids momentum collapse. PDF: SSRN delivery blocked, Wiley paywalled → labeled reconstruction from spec (abstract + scout documentation). |
| Faber, "What is the Safest Investment Asset?" | 2024/2025 | SSRN 5271323 (posted May 2025, written Feb 2024) | NEW — building | strategy_faber_nearhigh.py | Rule fully specified in abstract: hold asset only when within 5% of all-time or 12-month high; tested across US stocks, foreign equities, commodities, REITs, gold. Reduces drawdowns/vol, preserves/enhances returns. PDF: SSRN delivery blocked, no author-hosted copy found → labeled reconstruction from abstract spec. |
| Zarattini, Aziz & Barbon, "Beat the Market: An Effective Intraday Momentum Strategy for SPY" | 2025 | SSRN 4824172 | checked — out of scope | — | Intraday (30-min) Noise Area breakout on SPY with VWAP trailing stop. Repo framework is monthly TAA; intraday execution out of scope. |
| Richman, "Regime-Aware Risk Management in Concentrated Equity Portfolios: Mag7" | 2026 | SSRN (via paperswithbacktest) | checked — duplicate | — | Same TIP-canary multi-horizon momentum framework as covered `mag7_regime`; concentrated-equity variant, not a new algorithm. |
| Carlson, "Defense First" (Jul 2025) | 2025 | SSRN 5334772 | checked — duplicate | — | Already covered as `defensefirst`. |
| Carlson, "Tactical Allocation for Vanguard Investors" (Aug 2025) | 2025 | SSRN 5369659 | checked — duplicate | — | Already covered as `carlsonvanguard`. |
| Ong & Herremans, "DeepUnifiedMom" | 2024 | arXiv:2406.08742 | checked — skipped | — | Deep multi-task learning momentum; requires neural-network training, not rules-implementable. |
| "On the Anatomy of Trend" | 2025/2026 | SSRN 5957236 | checked — theoretical | — | Closed-form TSMOM payoff theory; no implementable allocation rule. |
| Richman, "Hybrid Asset Allocation for U.S. Market Cap Rotation" | 2026 | SSRN 6096427 | checked — duplicate | — | Already covered as `richman2026`. |
| Taljaard, "Regime-based portfolio optimisation: HMM for fixed income" (ESM WP 72/2025) | 2025 | paperswithbacktest | checked — skipped | — | Fixed-income-only VaR-targeting HMM; marginal for TAA library; PCA-on-yield-curve data not in framework. |
| Devanathan, Tzikas & Boyd, "Simple Dynamic Stock/Bond/Gold Portfolios" | 2026 | arXiv:2609.07946 | NEW — building | strategy_sbg.py | Sep 2026, q-fin.PM. 60/40 and 50/30/20 vol-controlled to 7% target (trailing-11d vol, monthly); simple Markowitz (EWMA-252d momentum alpha ×21, trailing-11d cov, anchored to 50/30/20, 5bp cost in objective). Reported Sharpes: 60/40 0.56, 50/30/20 0.70, 60/40 VC 0.71, 50/30/20 VC 0.82, simple Markowitz 0.91, full Markowitz 1.08. PDF downloaded OK + replication code reviewed (github.com/cvxgrp/simple-portfolio-code). Full Markowitz (ridge-regression alpha on FRED/FF features) NOT implemented — needs FRED pipeline. |
| Li, Xie & Seco, "Dynamic Investment Strategies Through Market Classification and Volatility" | 2025 | arXiv:2504.02841 | checked — skipped | — | K-means 10 volatility states + Bayesian Markov-switching allocation. Interesting but ML-heavy (Gibbs sampling); no clean rule to implement. |

## Strategies built

| Strategy file | Modes | Paper | Backtest | Validation vs paper |
|---|---|---|---|---|
| strategy_ixtsm.py | ixtsm_1m, ixtsm_12m, ixtsm_metals | Xu, Li, Singh & Park (2025), I-XTSM, SSRN 4424602 | 2007-06-29 → 2026-10-09 | Labeled reconstruction (SSRN PDF blocked). ixtsm_1m 6.72%/0.76/−24.53% vs plain 1m TSMOM 6.74%/0.55/−33.00% (+38% Sharpe); ixtsm_12m 9.07%/1.02/−15.70% vs plain 12m 10.97%/0.74/−33.72% (+38% Sharpe, MaxDD halved). Paper claims ~45% Sharpe uplift on 25 portfolios — directional match. In cash by Sep-30-2008, out through Oct 2008. |
| strategy_faber_nearhigh.py | faber_nearhigh_ath, faber_nearhigh_12m | Faber (2024), "What is the Safest Investment Asset?", SSRN 5271323 | 2006-02-28 → 2026-10-09 | Labeled reconstruction (SSRN PDF blocked; abstract spec). ath 8.76%/0.68/−28.79%, 12m 10.69%/0.85/−20.59% vs eq-weight 5-ETF B&H 8.24%/0.52/−46.51%. Paper's claimed direction confirmed (lower vol/DD, preserved-or-better return). 100% SHY by Sep-30-2008; 12m mode rotated to GLD in Mar-2020, held DBC mid-2022. |
| strategy_sbg.py | sbg_vc6040, sbg_vc503020, sbg_simple_markowitz | Devanathan, Tzikas & Boyd (2026), arXiv:2609.07946 | 2004-12-31 → 2026-10-09 | Verified replication (VC) / labeled reconstruction (Markowitz: scipy solver). sbg_vc6040 7.17%/0.97/7.38%vol/−14.89% vs fixed 60/40 8.13%/0.71/−34.70%; sbg_vc503020 7.98%/1.09/7.33%vol/−14.50% vs fixed 50/30/20 9.13%/0.86/−28.68%; sbg_simple_markowitz 9.74%/1.06/9.17%vol/−16.56%. Ex ~2% avg rf, Sharpes (0.70/0.82/0.84) match paper's 0.71/0.82/0.91. Key debugging find: paper's replication code applies ×21 monthly scale to the EWMA alpha AND uses daily vol target 0.07/√252 — both needed; naive implementation blew vol to 14.9%. 2008: VC exposure 65-79%→19-28% Sep→Oct; Markowitz to 0% by Oct-31. |

_(filled as strategies are built, tested, validated)_

## Blocked / needs human

_(papers of interest that are paywalled or need intervention)_
