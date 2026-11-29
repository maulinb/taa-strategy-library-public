# Gao, Li, Yuan & Zhou (2026) — industry-momentum implementation audit

**Paper:** Cheng Gao, Sophia Zhengzi Li, Peixuan Yuan, and Guofu Zhou, “The Anatomy of Industry Momentum” (SSRN 6371558; posted 9 March 2026, revised 12 September 2026; 74 pages). The author-site working-paper ledger currently labels the project “Why Spanning Tests and Fama–MacBeth Regressions Can Disagree: Evidence from Industry Momentum.” Treat these as the same SSRN 6371558 manuscript unless a later version establishes otherwise.

**Audit date:** 2026-11-28  
**Status:** PAPER IDENTIFIED; DO NOT IMPLEMENT A CLAIMED REPLICATION YET. Full text retrieval was blocked (SSRN delivery returned HTTP 403); no matching paper PDF was found in the user's Library search. The abstract and author-page summaries are available, but they are insufficient to recover all equations, portfolio breakpoints, estimation windows, lag conventions, and sample definitions.

## 1. What the paper establishes

The authors contrast strong one-month reversal in individual stocks with short-horizon momentum in industry, characteristic, and factor portfolios. They argue that short-horizon momentum strategies share substantial exposure to short-term reversal. Omitting this exposure in spanning regressions can make factor momentum appear to subsume industry momentum. Controlling for reversal—using either the stock-level short-term reversal factor or a decomposition-based residual-to-systematic reversal measure—restores economically large and statistically significant industry-momentum alphas.

Their decomposition further indicates that the industry-momentum payoff is not concentrated in the estimated systematic component. It is associated primarily with residual industry returns and intra-industry lead-lag effects.

This is an empirical asset-pricing decomposition and spanning/Fama–MacBeth study, not yet an identified standalone tactical-allocation rule. A simple one-month industry winner-minus-loser portfolio would only be a baseline/ablation, not the paper's full contribution.

## 2. Existing repository overlap — do not duplicate

- `strategy_indmom.py`: Moskowitz & Grinblatt (1999) industry momentum proxy on 11 sector ETFs; 6-month formation and 1-month rebalance. Not this paper.
- `strategy_indmomrm.py`: Grobys, Ruotsalainen & Äijö (2018), risk-managed 12-1 and 12-7 momentum on French 48 value-weighted industries. Not this paper.
- `strategy_momentum2.py`: AlgoEdge/Murtazin 2026 12-1 residual-industry-momentum plus volatility scaling on French 49 value-weighted industries. Not this paper's one-month residual-to-systematic reversal decomposition. Do not relabel or retrofit it as this paper.
- Existing `strategy_indmomrm.py` and `strategy_momentum2.py` already provide long histories and strong industry momentum baselines. Any new code must implement a distinct, equation-supported contribution.

## 3. Data inventory on main

Available:
- `data/french_49_industry_vw_monthly.parquet`: 49 French value-weighted industry portfolio monthly returns, 1926-07 onward, decimal returns, missing sentinels converted to NaN; source builder `data/pull_french_49_monthly.py`. The builder documents a 202609 CRSP vintage.
- `data/french_48_industry_vw_daily.parquet`, `data/french_48_industry_ew_daily.parquet`, and corresponding 48-industry monthly files.
- French factor data including `french_mom_monthly.parquet`, `french_ff5_monthly.parquet`, `french_mkt_rf_daily.parquet`, and `french_rf_daily.parquet`.

Not found in the repository tree:
- A broad CRSP daily security-level return panel with PERMNO identifiers and delisting returns.
- Point-in-time stock-to-industry membership and security-level market-cap weights.
- The paper's stock-level decomposition inputs needed to estimate residual-to-systematic reversal and intra-industry lead-lag effects.

The 49-industry portfolio panel can support an industry-return baseline, but cannot recover the stock-level residual/systematic decomposition or the intra-industry lead-lag mechanism by itself.

## 4. Exact implementation gate

Before writing a strategy, obtain the revised full paper and extract:
1. Exact industry universe/classification and sample period.
2. Definition and timing of one-month industry momentum (formation, skip, holding, overlap, breakpoints, weighting, and return convention).
3. Exact stock-level reversal factor and decomposition-based residual-to-systematic reversal construction.
4. Estimation of systematic versus residual industry returns, including factor set, rolling/expanding window, and beta timing.
5. Exact hedging/spanning regression and Fama–MacBeth specifications, including standard errors and lags.
6. Intra-industry lead-lag construction and any tradable portfolio interpretation.
7. Published table/figure targets for a matched replication.

Then make separate outputs:
- **Baseline only:** one-month industry momentum on the correct French industry universe, clearly labelled as an ablation/reconstruction.
- **Paper contribution:** reversal-hedged industry momentum and decomposition diagnostics, only when stock-level inputs and exact equations are available.
- **No production registry entry** until the paper-period validation is complete.

## 5. Current decision

Do not code a guessed “residual momentum” or use `strategy_momentum2.py` as a stand-in. The current French 49 monthly panel is enough for a baseline check, but not for the paper's main identification. Keep this paper in the queue pending the complete revised PDF and stock-level CRSP inputs. In parallel, prioritize another Zhou coauthored paper only after its full equations and required data are available.

## Sources checked

- SSRN abstract / paper record: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6371558
- SSRN delivery PDF URL (access denied during this audit): https://papers.ssrn.com/sol3/Delivery.cfm/6371558.pdf?abstractid=6371558&mirid=1
- Peixuan Yuan author-site working-paper ledger: https://www.peixuanyuan.com/project/
- Guofu Zhou working-paper page: https://guofuzhou.github.io/zworkingpapers.html
