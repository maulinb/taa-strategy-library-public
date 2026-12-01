# Research backlog reconciliation — 2026-11-30

## Scope and counting rules

This reconciliation compares the **23 unique Class-A papers** in `research/hunts/paper_triage_20261128/TRIAGE.md` (25 rows before collapsing two duplicate paper records) with the current `main` branch tree and paper-specific specifications, tests, and workflow records.

A similarly named strategy is not treated as an implementation unless the repository evidence ties it to the paper's rule. A related strategy, a general-purpose helper, a PDF, or a rule sheet alone does not count as implemented. "Research implementation" is not the same as validated or production-promoted.

## Summary

| Reconciled status | Unique papers | Meaning |
|---|---:|---|
| Research implementation exists; completion/validation gate remains | 5 | Paper-specific code exists, but source parity, data, or full validation is still open |
| Research utility/reconstruction exists; not a standalone investable algorithm | 1 | Useful paper test, but not a strategy to promote |
| No paper-specific implementation located on `main` | 17 | Remains in the implementation queue |
| **Total unique Class-A papers** | **23** | 25 triage rows less 2 duplicate records |

The four A-ML papers remain separately deferred by the original triage pending an explicit ML/RL gate decision. They are not included in the 23 Class-A count.

## Paper-by-paper reconciliation

| SSRN ID | Short title | Current evidence on `main` | Reconciled status / next gate |
|---|---|---|---|
| 5785443 | Regime allocation with HMM/RL | No paper-specific module found. The Yeh HMM and other regime modules are different sources. | **Not implemented.** Extract and implement the deterministic HMM allocation component only; keep RL separate/deferred. |
| 6279178 | Drawdown-constrained buy-and-hold allocation | No paper-specific module or validation record found. | **Not implemented.** Implement the published 40/40/20 rule only after checking exact drawdown constraint mechanics and crypto proxy coverage. |
| 7005278 | Factor timing, volatility management, 1/N | Existing factor/volatility-management strategies are related but no source-linked implementation of this paper was located. | **Not implemented.** Build a paper-specific matched comparison on the French factor panels. |
| 6823998 | Anchor-stabilized HMM | No paper-specific module found; generic HMM code is not evidence of this paper's anchor-stabilized method. | **Not implemented.** Requires the paper's 14-factor panel or an explicitly labeled reduced-universe reconstruction. |
| 7249698 | VIX term-structure Markov-switching GJR-GARCH | No paper-specific implementation found. VIX caches and generic regime engines are inputs/helpers only. | **Not implemented.** Implement the volatility/regime model and test filtered, point-in-time state probabilities. |
| 7375298 | Bayesian sticky-HMM allocation | No paper-specific implementation found. | **Not implemented.** Implement sticky transition prior and Bayesian allocation as specified in the paper. |
| 7608400 | Regime-aware Nasdaq allocation | No paper-specific implementation found. QQQ/regime strategies elsewhere are not assumed equivalent. | **Not implemented.** Reconstruct the monthly Nasdaq/equity/bond/gold/reserve rule; document pre-ETF proxy years. |
| 3585714 | Zakamulin/Giner US time-series momentum | General TSMOM helpers and other Zakamulin papers exist, but no verified paper-specific 3585714 implementation or table replication was located. | **Not implemented (paper-specific).** Audit the common-signal TSMOM code for overlap before building; do not count a related TSMOM implementation as parity. |
| 5618712 | The Fragility of Optimization (AR forecasts) | `research/sandbox/zakamulin_autoregressive_active.py`, paper spec, tests/workflow, and OOS diagnostics. | **Implemented; validation incomplete.** 22-portfolio OOS run completed, but TF/OCA Sharpe parity remains below the paper, especially OCA. Keep research-only; estimator-convention sensitivity audit remains. |
| 6125726 | Calendar anomalies / data-mining correction | `research/sandbox/zakamulin_calendar_anomaly_bootstrap.py`, tests, spec, and workflow. | **Research utility implemented; not a standalone strategy.** U.S. proxy and within-family bootstrap reconstruction exist; exact rule universe/data vintage and international Sell-in-May work remain open. Do not count as a promotable allocation algorithm. |
| 6513421 | P/E and bond-stock yield crash signals | Related BSEYD/crash-signal sandbox work exists, but no verified source-to-code mapping to this paper was located. | **Not implemented (paper-specific).** Compare the paper's exact valuation/yield-gap definitions against the existing BSEYD module before deciding whether to extend or create a separate implementation. |
| 1568267 | Neely et al. technical indicators | `research/sandbox/sandbox_strategy_neely_2014.py`, data preparation, tests, and rule sheet. | **Partial reconstruction.** PC-TECH only; SPY proxy starts in 1993 rather than paper's 1950 sample. PC-ECON/PC-ALL and full paper-period data/table parity are open. SSRN 1787554 is a duplicate record, not a second algorithm. |
| 3115846 | Technical analysis / Bitcoin price-MA ratio | No paper-specific implementation located. Existing crypto momentum/regime code is not assumed equivalent. | **Not implemented (paper-specific).** Implement the Bitcoin price/MA-ratio rule on the available crypto history; keep the CRSP small-stock extension data-blocked. |
| 1951931 | Zakamulin size-premium forecasting | `research/sandbox/zakamulin_size_premium_forecast.py`, runner, rule sheet, and data builders. | **Partial implementation.** Recursive AIC and active size-decile switch are implemented; exact predictor integration, 1947–2010 table replication, and full active-portfolio metrics remain. |
| 2080404 | Predictable dynamics in small-stock premium | No paper-specific implementation found. | **Not implemented.** Build the SMB predictor/January-effect rule and compare with the 1951931 code without conflating the papers. |
| 2407199 | Han-Zhou-Zhu momentum stop-loss | `research/sandbox/sandbox_strategy_hzz2407199.py`, tests, and monthly fixture exist. A separate 2016 OHLC stop/limit engine is also present. | **Research implementation; full empirical replication data-blocked.** Need CRSP survivorship-free daily OHLC, point-in-time constituents, NYSE breakpoints, and delisting treatment before claiming paper parity. |
| 2786291 | Optimized vs naive diversification | No paper-specific replication or diagnostic found. | **Not implemented.** Reproduce the paper's French-data comparison and data-convention diagnostics. |
| 5527080 | Mean-variance vs 1/N | No paper-specific implementation found. | **Not implemented.** Implement matched risky exposure and common French test portfolios before drawing conclusions. |
| 6959079 | Ouyang et al. unified shrinkage | `research/sandbox/sandbox_strategy_ouyang_2026_unified_shrinkage.py`, numerical engine, 180-case runner, tests, data builders, and workflow. | **Implemented in research; empirical sign-off pending.** Confirm the dedicated workflow is green and reconcile Table 4/5, warm-up/data vintage, and lambda-bound sensitivities. Do not promote yet. |
| 968223 | Economic-objective Bayesian priors | A source audit exists at `docs/research/tu_zhou_2010_objective_based_bayesian_prior_audit.md`; no paper-specific executable strategy/test found. | **Research/audit only; not implemented.** Implement the Bayesian-prior portfolio rule and compare against matched sample-MV/1/N baselines. |
| 4281138 | Why 1/N is not so naive | No paper-specific executable implementation found. SSRN 3991279 is a duplicate record. | **Not implemented.** Implement the combination rule and avoid counting the duplicate as a separate algorithm. |
| 1099293 | Being naive about naive diversification | No paper-specific executable implementation found. | **Not implemented.** Implement the paper's theory-based combination rules and matched 1/N comparison. |
| 2819254 | Optimal portfolio with estimation risk, no RF asset | No paper-specific executable implementation found. | **Not implemented.** Implement no-risk-free-asset formulation separately from other shrinkage/MV estimators. |

## Implementation queue

The 17 papers with no verified paper-specific implementation are:

- **G1 regime/HMM (6):** 5785443, 6823998, 7249698, 7375298, 7608400, plus 6279178 (allocation construction; grouped separately in the table).
- **G2 trend/valuation/calendar (3):** 3585714, 6513421, 3115846.
- **G3 factor/size timing (1):** 2080404.
- **G4 portfolio construction (7):** 2786291, 5527080, 968223, 4281138/3991279, 1099293, 2819254, plus 7005278 (factor timing; grouped separately in the table).

For clarity, the paper-by-paper table is authoritative; the group shorthand above is only a prioritization aid.

## Recommended order

1. **Finish existing partials first:** Ouyang 6959079 sign-off; Zakamulin 1951931 data/table completion; Neely 1568267 clearly label PC-TECH scope and decide whether PC-ALL is feasible; HZZ 2407199 data gate; Zakamulin 5618712 estimator audit.
2. **Audit overlap before new code:** 3585714 against existing common-signal/ten-dataset TSMOM helpers; 6513421 against the BSEYD crash module; 7005278 against existing volatility-managed factor strategies.
3. **Build the highest-reuse shared engines:** HMM/sticky-HMM engine for 5785443/6823998/7375298/7249698/7608400; shared French factor portfolio-comparison engine for 7005278/2786291/5527080/968223/4281138/1099293/2819254.
4. **Keep the four A-ML papers parked** until the owner explicitly sets the ML/RL gate.
5. **No automatic production promotion.** Research implementations stay in `research/sandbox/` until source review, causality tests, paper-table checks, and independent validation pass. Default transaction costs remain zero unless a paper-specific cost experiment requires otherwise.

## Limitations of this reconciliation

This is a repository-tree and documentation audit, not a full source-code equivalence proof for every similarly named legacy strategy. Where a potentially related module exists, it is explicitly flagged for overlap review rather than counted as an implementation. The original triage itself should be updated only after this audit is reviewed against the source PDFs and actual code paths.
