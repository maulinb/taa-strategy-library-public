# Guofu Zhou Author-Paper Implementation Hunt — 2026-11-28

## Author identity

The supplied SSRN author URL uses `per_id=16976`, which resolves to **Guofu Zhou**, Washington University in St. Louis, Olin Business School. SSRN lists 169 scholarly papers on this page:
https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=16976

This is not Valeriy Zakamulin. Do not attribute Zakamulin's moving-average papers to this author.

## First implementation target

**Han, Liu, Xu & Zhou — “Sharpe Ratio Timing with Stop Loss and Reentry”**
- SSRN record: https://ssrn.com/abstract=5511318
- DOI: https://doi.org/10.2139/ssrn.5511318
- Guofu Zhou is a coauthor.
- SSRN author listing reports a 64-page revision dated 2026-11-16.
- Earlier SSRN abstract/PDF metadata identifies the 2025 initial version as “Sharpe Ratio Timing with Stop Loss” (40 pages); do not assume the older PDF is the current 64-page revision.
- Abstract-level contribution: market exposure is timed using an estimated Sharpe ratio rather than volatility alone; volatility timing is nested as a special case when expected return is constant; a stop-loss overlay is added. The later author listing adds reentry to the title.

## Repository overlap audit

- `strategy_trendfactor.py` already implements Han, Zhou & Zhu (2016), “A Trend Factor: Any Economic Gains from Using Information over Investment Horizons?” This is related but not the same strategy.
- `research/sandbox/sandbox_strategy_stoplossmom.py` implements Sadaqat, Butt & Demirer (2026) cross-sectional stock momentum stop-loss rules. It is not this paper and should not be reused as if it were.
- `strategy_maxsharpe.py` is an AllocateSmartly tangency-portfolio reconstruction, not Sharpe-ratio market timing.
- No exact “Sharpe Ratio Timing with Stop Loss and Reentry” strategy or paper-map row was found in the main-branch tree/map.

## Required source review before coding

The repository contains `docs/literature/ssrn-5511318.pdf`, but the current GitHub file connector can read text files and metadata, not extract the binary PDF's text. The public SSRN PDF endpoint is currently returning access errors to the available retrieval path. The current SSRN listing says the paper was revised on 2026-11-16 to 64 pages, so the repository copy must be checked for version freshness before it is treated as the source of truth.

Before implementation, extract the current paper's:
1. Exact expected-return and conditional-volatility estimators.
2. Bayesian learning / prior specification and parameter updates.
3. Sharpe-ratio timing exposure equation and constraints.
4. Stop-loss trigger, reference price, execution price, and holding period.
5. Reentry rule and any waiting/cooldown condition.
6. Benchmark definitions, data frequency, sample dates, transaction costs, and reported results.

No strategy code or performance claims should be written from the abstract alone.

## Planned implementation sequence

1. Obtain/read the 2026-11-16 64-page version and make a paper-faithful rule sheet with equation/page references.
2. Confirm the repo's data coverage and choose the closest paper-matched market/index series.
3. Implement in `research/sandbox/sandbox_strategy_zhou_sharpe_timing.py`, with a direct `main()`, no CLI prompts, and no changes to `algo.py` or `result.py`.
4. Add tests for signal timing, parameter updates, stop-loss execution, reentry, warmup NaNs, and no-lookahead.
5. Compare against the paper's published table on matching dates/frequency/costs, then run SPY/ETF robustness separately and label any adaptations.
6. Keep it out of the production registry until reviewed and approved.

## Additional Guofu Zhou candidates

- Han, Zhou & Zhu (2016), “Taming Momentum Crashes: A Simple Stop-Loss Strategy,” SSRN 2407199. Potential separate cross-sectional momentum replication; not a direct TAA ETF strategy. The paper reports 10% stop-loss reductions in worst monthly losses and more than doubled Sharpe ratios in its 1926–2013 US stock momentum sample.
  https://ssrn.com/abstract=2407199
- Han, Zhou & Zhu (2016), “A Trend Factor: Any Economic Gains from Using Information over Investment Horizons?” Already implemented as `strategy_trendfactor.py`; do not duplicate.
  https://doi.org/10.1016/j.jfineco.2016.01.029
- Zhou & Zhu (2014), “A Theory of Technical Trading Using Moving Averages.” Theoretical foundation; review for a distinct implementable trading rule before adding.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326252

## Status

**Research branch created; implementation not yet started.** The current 64-page paper version must be read before coding so the implementation does not accidentally reproduce the obsolete 40-page version or invent the reentry rule.
