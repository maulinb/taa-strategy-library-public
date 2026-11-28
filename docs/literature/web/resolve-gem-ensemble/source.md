# Global Equity Momentum: A Craftsman's Perspective — source record

- **Executive summary:** https://investresolve.com/blog/global-equity-momentum-executive-summary/
- **Full report (GATED — not obtained):** https://investresolve.com/global-equity-momentum-a-craftsmans-perspective-lp (lead form; "Tell Us a Little About Yourself")
- **Published:** 2019 (ReSolve Asset Management)
- **Captured:** 2026-10-19
- **Reference implementation:** "ReSolve: Global Equity Momentum", QuantConnect forum discussion 5593 (Apr 2019, user Flame) — community implementation confirming the 1226-spec construction.

## What the page claims

- Dual Momentum / Global Equity Momentum (Antonacci 2012) case study on **specification risk**: the choice of a single parameterization is a large, uncompensated risk (avg 64pp dispersion in 5-year returns between lucky/unlucky specs).
- **1226 GEM specifications** from four general families (Figure 2):
  - time-series total-return: 18 trend lookbacks × 18 momentum lookbacks × 2 bond triggers = 648
  - price-vs-moving-average: 17 MAs (2–18mo) × 17 momentum MAs × 2 bond triggers = 578
  - bond triggers: S&P 500-only (original) vs S&P 500 AND foreign both negative → bonds.
- Block bootstrap: original 12-mo spec beat only 61% of alternatives — "nothing special"; cannot reject equal expected compound returns/Sharpes across specs.
- **Ensemble** (average of all spec allocations) preserves expected return with far greater stability: pairwise spec correlations averaged 0.77 (25% of pairs < 0.7).
- Table 1 (1950–2018, gross of taxes/costs), ensemble vs original:
  - Compound return: 14.2% (54.3rd pct) vs 14.9% (80.8th pct)
  - Sharpe: 0.93 (93.1st pct) vs 0.90 (82.7th pct)
  - Avg Max Drawdown (avg of 5 worst): 13.2% (99.9th pct) vs 16.5% (69th pct)
  - Martin ratio: 1.477 (92.1st pct) vs 1.351 (82.7th pct)
  - Avg of worst 5 years: −4.7% (92nd pct) vs −7% (59.5th pct)
- After-tax: ensemble trades more (+0.5% excess tax vs original); their turnover-reduction method cut trades >50% and neutralized the gap.
- Data: MSCI, S&P, Barclays, Russell. Benchmark: 45% S&P 500 / 28% foreign / 27% bond aggregate.

## Our replication

- Sandbox: `research/sandbox/sandbox_strategy_resolvegem.py` (NOT promoted)
- Modes: `ensemble_full` (all 1226), `ensemble_ts` (648), `ensemble_pma` (578). Universe SPY/EFA/AGG.
- Validation (2005-04 → 2026-10, gross, window limited by AGG + 18-mo warmup):
  - ensemble_full: CAGR 8.05% / Sharpe 0.72 / MaxDD −21.69% (daily)
  - Structural Table-1 replication: ensemble CAGR 8.74% ≈ spec median 8.57%; Sharpe 0.94 (91.4th pct); avg-of-5-worst-drawdowns **−13.22% vs published −13.2% (basis-point match)**; Martin 1.44 (81.3rd pct); worst-5y −5.42% (78th pct).
  - Paper's 99.9th-pct drawdown dominance compresses to 76th pct on this window: 2022's joint stock/bond crash hits all specs alike (regime absent from 1950–2018). Verdict: PASS with window-effect caveat.
  - GFC behavior exemplary: 100% bonds from Jun 2008, −15.1% drawdown, recovered Aug 2009 (16 months before the original 12-mo spec).
- Promotion: **recommended** — mechanics verified, differentiator (1226-spec averaging) is new to the library; no duplication of strategy_gem4/gem_em/gemvolcap. Pending Maulin's review.
