# Ouyang, Tong, Yuan, Zhou & Zhou (2026) — Unified Shrinkage source audit

**Paper:** Jialin Ouyang, Han Tong, Ming Yuan, Guofu Zhou, and Jason Zhou, “Unified Shrinkage for High-Dimensional Portfolio Choice,” SSRN 6959079. Posted 25 June 2026; SSRN page reports last revision 29 July 2026. Date written 17 June 2026.

**Audit date:** 2026-11-29  
**Status:** DISTINCT PAPER CONFIRMED; implementation deliberately held pending primary-text access.

## Contribution and implementation classification

The authors describe a unified high-dimensional mean-variance portfolio framework that jointly regularizes expected-return estimates, the covariance matrix, and portfolio weights. It nests mean shrinkage, covariance shrinkage, shrinkage toward naive diversification, and combinations. It derives out-of-sample Sharpe expressions and oracle shrinkage parameters, then proposes feasible data-driven tuning rules. The abstract reports empirical applications to US, international, and anomaly portfolios, including transaction costs.

This is a **portfolio estimator / construction method**, not a standalone tactical market-timing signal. A faithful implementation should be an estimator or Algo portfolio-construction wrapper, with no invented market regime rule.

## Existing repository overlap

The main-branch tree contains the Kan–Wang–Zhou (2022) risky-only optimal-combining implementation and covariance variants in research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py, plus its Algo wrappers. These are related estimation-risk portfolio methods, but the current paper's joint shrinkage framework is not identified as implemented in the inventory/tree. Do not treat the KWZ 2022 methods as this paper.

## Primary-source access and implementation gate

The SSRN abstract and bibliographic record are publicly indexed, but direct retrieval of the 94-page PDF returned HTTP 403 in this environment. The abstract is not sufficient to reconstruct the exact equations, parameter estimators, tuning/refinement procedure, target portfolios, sample windows, and portfolio constraints.

Before implementation: (1) obtain the authors' 29 July 2026 revised PDF or author-hosted copy; (2) extract the general unified portfolio equation and each feasible tuning rule, including finite-sample refinements; (3) map nested special cases to existing repository estimators and isolate genuinely new modes; (4) recover empirical dataset definitions, formation/rebalance timing, transaction-cost convention, and benchmark tables; (5) implement only fully specified feasible rules and test N/T near or above one, singular covariance, constraints, turnover, and no-lookahead.

Do not substitute generic Ledoit–Wolf shrinkage, KWZ 2022, or an arbitrary convex combination and label it this paper. Do not report invented paper-period performance.

## Source records

- SSRN abstract and metadata: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6959079
- SSRN indexed PDF landing result: https://papers.ssrn.com/sol3/Delivery.cfm/6959079.pdf?abstractid=6959079&mirid=1
- Columbia author publication list: https://www.columbia.edu/~my2550/publication.html

The abstract supports the contribution summary above; it does not support equation-level implementation. This audit is a source-access checkpoint, not a completed implementation.
