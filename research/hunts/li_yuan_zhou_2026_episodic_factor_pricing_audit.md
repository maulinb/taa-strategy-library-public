# Li, Yuan & Zhou (2026) — Episodic Factor Pricing implementation audit

**Paper:** Sophia Zhengzi Li, Peixuan Yuan, and Guofu Zhou, “Episodic Factor Pricing,” SSRN 6083826, posted 20 January 2026, revised 9 March 2026 (64 pages).

**Audit date:** 2026-11-28  
**Status:** PROMISING DISTINCT FACTOR-TIMING METHOD; FULL PAPER AND HISTORICAL CROSS-SECTIONAL DATA REQUIRED BEFORE IMPLEMENTATION. SSRN delivery returned HTTP 403 in this environment. The user's Library search did not find the paper PDF. The available detailed method notes are from a third-party public research wiki, not the authors' paper; use them as a lead sheet only, not as authority for exact replication.

## 1. Why this paper is a candidate

The authors argue factor premia are episodic: factors switch between pricing-on and pricing-off states. Their abstract says they develop a real-time ex-ante state classifier and report out-of-sample performance gains from conditioning factor exposures on those states.

The method is potentially implementable as a factor-allocation overlay:
- Estimate whether a factor improves cross-sectional return forecasts relative to the CAPM.
- Define the realized pricing state using a squared forecast error difference (SED).
- Predict the next pricing state with an expanding-window LASSO logistic model.
- Scale down factors predicted to be pricing-off; compare managed and unmanaged factor portfolios.

This is distinct from the existing Lalwani & Gunturu factor-timing sandbox, which estimates tangency weights from trailing factor returns. Do not conflate the two.

## 2. Provisional method extracted from secondary notes — verify against paper

A third-party public research wiki describes:
1. For each factor k and month t, run a cross-sectional return forecast regression using firm characteristic X_{n,t}.
2. Compute SED_{k,t+1} = (1/N) Σ(ê²_CAPM − ê²_factor k); positive SED means the factor model improves on CAPM.
3. Predict I_{k,t+1}=1{SED_{k,t+1}>0} using LASSO logistic regression on 28 predictors, an expanding window with at least 120 months, and exactly five selected coefficients per factor.
4. Predictor groups: 14 market-wide macro variables, 8 investor-sentiment variables, and 6 lagged SED variables (1, 3, 6, 12, 18, 24 months).
5. For a pricing-state-managed portfolio, retain fraction η of the exposure to factors predicted to be off; on-state factors retain full exposure. The secondary note reports η sensitivities and nine-factor, FF3, FF5, and FF5+UMD portfolios.

The secondary note reports a nine-factor unmanaged Sharpe of 1.18 and managed Sharpe of 1.56 gross; these are not independently verified and must not be used as our replication targets until checked against the original paper.

## 3. Existing code overlap

- `research/sandbox/sandbox_strategy_factortiming.py` is Lalwani & Gunturu (2026): annual tangency optimization over 50 Chen–Velikov anomaly factor returns using 120-month means/covariance. It does not classify pricing-on/off states using SED and LASSO.
- Existing factor momentum strategies time factor returns, not factor pricing efficacy.
- No production code or registry entry should be created for this paper yet.

## 4. Data inventory and blockers

Available in repository:
- `data/french_ff3_monthly.parquet`, `data/french_ff5_monthly.parquet`, `data/french_mom_monthly.parquet`.
- `data/french_ff5_daily.parquet` and `data/french_mom_daily.parquet`.
- Macro/valuation sources including `data/fredmd_full.csv`, `data/cape_monthly.csv`, `data/shiller_ie_monthly.parquet`, `data/yieldcurve_spread.csv`, `data/fred_cache.csv`.
- Some sentiment series such as `data/aaii_sentiment.csv`, but this is not a substitute for the paper's exact eight investor-sentiment variables.
- `data/stock_pit_panels.pkl` and `stock_pit.py` exist, but `stock_pit.py` documents these as point-in-time quarterly fundamental panels built from `fundamentals_pit_q.csv`, not a long-history CRSP daily/monthly stock-return panel. The associated OHLCV panel is S&P 500 PIT and starts in 2015.

Missing or not established:
- Original long-history security-level returns, identifiers, delisting returns, and exact paper universe.
- The complete characteristic panel(s) required for the monthly cross-sectional CAPM-versus-factor forecast-error comparisons.
- The paper's exact nine-factor set, including factor return series and factor-specific characteristic definitions.
- The complete, vintage-correct 28-predictor macro/sentiment panel, including IPO, closed-end fund discount, dividend premium, and equity issuance measures.
- The exact LASSO standardization, penalty selection, refit, expanding-window timing, and portfolio weighting details from the authors' full paper.

The existing 2015+ PIT single-stock data cannot support the paper's historical sample and 120-month training period with a meaningful long out-of-sample validation. It may support a small post-2015 prototype only after the original equations and exact inputs are confirmed.

## 5. Implementation gate and proposed build

Before code:
1. Obtain the authors' revised 9 March 2026 PDF.
2. Extract equations, page/table references, full 28-variable definitions, data sources, sample dates, and the exact nine-factor universe.
3. Verify whether the cross-sectional SED uses stock-level returns and characteristics or portfolio-level proxies.
4. Confirm the LASSO training and penalty-selection procedure and the off-state allocation fraction η.
5. Determine whether published factor returns and stock-level panels can be matched with existing repository data.

If the original paper confirms an implementable overlay, build in `research/sandbox/` only:
- First reproduce one factor's SED label and pricing-state classifier.
- Then expand to the paper's nine factors and managed/unmanaged portfolios.
- Add leakage tests: no future SED labels in training, no future macro releases, expanding-only standardization/penalty selection, and one-session/month execution lag as appropriate.
- Compare paper sample/table statistics before broader robustness tests.

## 6. Current decision

Keep as the next high-priority Zhou coauthored factor-timing candidate, but do not implement from secondary notes or substitute the existing Lalwani tangency strategy. The primary missing pieces are the complete revised PDF and the historical stock-level cross-sectional data. In the meantime, continue the Zhou queue with candidates whose exact rules and data are available.

## Sources checked

- SSRN record: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6083826
- Author's project page: https://www.peixuanyuan.com/project/ap_timing/
- Guofu Zhou working-paper page: https://guofuzhou.github.io/zworkingpapers.html
- Third-party method notes (lead sheet only; not a primary source): https://github.com/jcubb/factor-research/wiki/li-episodic-factor-pricing
