# Guofu Zhou Author-Paper Implementation Hunt — 2026-11-28

## Author identity
The supplied SSRN author URL uses `per_id=16976`, which resolves to **Guofu Zhou**, Washington University in St. Louis, Olin Business School. SSRN lists 169 scholarly papers:
https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=16976

This is not Valeriy Zakamulin. Do not attribute Zakamulin's moving-average papers to this author.

## Existing implementations / avoid duplication
- Han, Liu, Xu & Zhou, **“Sharpe Ratio Timing with Stop Loss and Reentry”**, SSRN 5511318: already implemented in `research/sandbox/sandbox_strategy_ssrn5511318.py`. It remains a reconstruction pending a matched original data vintage.
- Han, Zhou & Zhu (2016), **“A Trend Factor: Any Economic Gains from Using Information over Investment Horizons?”**: already implemented as `strategy_trendfactor.py`.
- `research/sandbox/sandbox_strategy_slmom.py` and `research/sandbox/sandbox_strategy_stoplossmom.py` implement the Han, Zhou & Zhu (2016) 15% stop-loss rule as part of a later Sadaqat et al. (2026) US-PIT adaptation, with alternative stop execution assumptions. They are not a full CRSP 1926–2013 replication of the original Han-Zhou-Zhu study; do not duplicate the rule without a clear reason.
- `strategy_maxsharpe.py` is an AllocateSmartly tangency-portfolio reconstruction, not Sharpe-ratio market timing.

## Candidate paper queue
1. **Han, Zhou & Zhu — “Taming Momentum Crashes: A Simple Stop-Loss Strategy”**, SSRN 2407199. The 15% stop mechanism is already represented in `sandbox_strategy_slmom.py` / `sandbox_strategy_stoplossmom.py`; a separate original-sample CRSP replication would only be worthwhile if CRSP data and original portfolio construction can be matched. Not a direct ETF TAA algorithm.
   https://ssrn.com/abstract=2407199
2. **Han, Yang & Zhou — “A New Anomaly: The Cross-Sectional Profitability of Technical Analysis”**, SSRN 1656460. Moving-average timing applied to volatility-sorted portfolios; a distinct candidate with potential portfolio-level timing application.
   https://ssrn.com/abstract=1656460
3. **Zhu & Zhou — “Technical Analysis and Theory of Finance”**, SSRN 968216. Asset-allocation application of moving-average rules under return-predictability uncertainty. Extract the exact benchmark, signal, and allocation rules before deciding whether it is independently implementable.
   https://ssrn.com/abstract=968216
4. **Zhou & Zhu — “A Theory of Technical Trading Using Moving Averages”**, SSRN 2326650. Primarily theoretical; review for a distinct implementable rule, but do not invent one from the model.
   https://ssrn.com/abstract=2326650
6. **Gao, Han, Li & Zhou — “Market Intraday Momentum”**. Requires intraday data; defer until an accessible source dataset and exact strategy rules are established.
7. **Li, Yuan & Zhou — “Systematic Momentum: A New Class of Price Patterns”**. Potential cross-sectional/intraday research strategy; review data requirements and exact signal construction before prioritizing.

## Implementation rules for this project
- Work directly on `main` in `research/sandbox/`; do not create research branches for this author project unless the user explicitly asks.
- Keep each paper's implementation and tests in the sandbox. Do not add production registry entries or modify shared framework code without separate approval.
- Every module should have a hard-coded `main()`, no CLI prompts, and follow the repository `Algo` / `AlgoResult` contract when it can be represented as an allocation strategy.
- The base runner applies the single next-session execution lag. Returned weights are decision-date weights; do not add a second shift.
- No look-ahead. Use point-in-time universes and data where the paper requires them; disclose survivorship/data-vintage limitations.
- Preserve the source PDF, extracted text, rule sheet with page/equation references, implementation, tests, and backtest report on `main`.
- Label each result as strict replication, close replication, or rule reconstruction. Never call a proxy-data result a paper replication without matching the paper's data and published tables.
- For every candidate, first extract exact rules and data requirements, then implement, test timing/no-lookahead, run paper-period validation, and only then run broader SPY/ETF robustness experiments.

## First implementation sequence
1. Recheck SSRN 5511318 implementation and its unresolved validation items; do not duplicate it.
2. Review SSRN 2407199 and SSRN 1656460 for the next two implementable candidates.
3. Implement the highest-fidelity candidate first in `research/sandbox/sandbox_strategy_zhou_*.py`, with a dedicated test file and report.
4. Add the remaining papers incrementally, committing each completed source/rule-sheet/code/test/report unit to `main`.

## Current SSRN 5511318 audit status

- The 64-page November 2026 paper text is present at `research/paper_text/ssrn-5511318.txt`; the PDF is `docs/literature/ssrn-5511318.pdf`.
- The S&P 500 sandbox implementation and tests are already on `main`: `research/sandbox/sandbox_strategy_ssrn5511318.py` and `tests/test_ssrn5511318_sandbox.py`.
- An equation-referenced rule sheet is now at `docs/research/han_liu_xu_zhou_2026_sharpe_ratio_timing_rule_sheet.md`.
- The backtest workflow now runs from `main`, not the stale research branch.
- The implementation now includes the December 31, 1964 anchor close plus full January–December 1965 lookback history for the first January 1966 training signal, filters incomplete training months, and reports both the paper's same-day equation convention and the repository's causal next-session convention.
- Remaining validation: original S&P return-series match, maximum-drawdown definition, volatility-timing benchmark threshold, and CRSP/French portfolio robustness. No new performance results are claimed until the main-branch backtest completes.

The current S&P implementation is a **rule reconstruction using Yahoo/French public data**, not yet a verified paper replication. Continue auditing it before moving to the next candidate paper.
