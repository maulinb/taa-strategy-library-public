# Algo Defense False-Positive Cleanup — Research Summary

**Date:** 2026-10-11
**Question:** How to reduce the algo defense signal's false positive rate within the existing 10-algo blend framework?

## Framework reconstructed

- 10 defensive algos: HAA, BAA, VAA, PAA, DAA, FAA, GEM, GTAA, VIXp80, CREDIT
- Signals extracted from documented algo logic using `data/taa_prices.csv` (monthly, 1995-2026)
- Weight: `w_i = hit_rate x (1 - fp_rate) x protection_depth`
- Unanimity multiplier: >80% -> 1.5, >50% -> 1.2, >30% -> 1.0, <30% -> 0.8
- Score = 100 x multiplier x sum(w_i x defensive_i) / sum(w_i)
- Crisis = SPY drawdown > 15% from 12m peak OR VIX > 30 (56 crisis months, 14.7%)

**Caveat:** Reconstructed baseline FP is 9.5%, not the 37-41% Maulin saw.
The 37-41% was for the *17-signal aggregation methods*, not the 10-algo blend.
The 10-algo blend's weighting formula already suppresses noisy algos effectively
(HAA has 46.8% individual FP but gets only 2.1% weight). Results below are relative
improvements on the reconstructed baseline.

## Refinement results

| Approach | Hit rate | FP rate | Precision | F1 |
|----------|----------|---------|-----------|-----|
| Baseline (score >= 50) | 83.6% | 9.5% | 59.7% | 0.697 |
| R1b: Score >= 65 | 81.8% | 8.0% | 63.4% | 0.714 |
| R1a: Stricter unanimity | 83.6% | 9.2% | 60.5% | 0.702 |
| R2a: Persist 2 months | 72.7% | 5.8% | 67.8% | 0.702 |
| R2b: Persist 3 months | 67.3% | 3.4% | 77.1% | 0.718 |
| R3a: FP-penalty squared | 83.6% | 9.5% | 59.7% | 0.697 |
| R3b/c: Drop HAA(+CREDIT) | 83.6% | 9.8% | 59.0% | 0.692 |
| R4a: Blend AND Simple7>=50 | 83.6% | 9.2% | 60.5% | 0.702 |
| Conviction: >60% algos | 78.2% | 6.7% | 66.2% | 0.717 |
| Conviction: >70% algos | 63.6% | 4.6% | 70.0% | 0.667 |
| RECOMMENDED: Score>=65 + >60% algos | 78.2% | 6.7% | 66.2% | 0.717 |
| STRICT: Recommended + persist 2m | 69.1% | 4.6% | 71.7% | 0.704 |

## Key findings

1. **R3 (drop HAA / FP-penalty tuning) does nothing.** The weighting formula already
   handles high-FP algos. Don't bother.

2. **R4 (Simple 7 gate) adds almost nothing.** Blend and Simple 7 are highly
   correlated; gating barely filters (FP 9.5% -> 9.2%).

3. **Persistence is the strongest FP reducer** (9.5% -> 3.4%) but costs the most
   hit rate (83.6% -> 67.3%). Delays crisis entry.

4. **"False positives" aren't random.** They cluster in early-crisis months
   (2000-09, 2008-01) and corrections (2010-08, 2011-10, 2015-08, 2018-10).
   SPY averaged -1.52%/mo during FP months vs +1.89% in calm months.
   The signal detects real stress, not noise.

5. **Score is informative as a continuous measure:**
   - Score 0-10: 2.5% crisis rate, +1.71%/mo SPY
   - Score 70-100: 63.4% crisis rate, -2.08%/mo SPY

## Recommendation

**Score >= 65 AND >60% of algos defensive.**
- FP: 9.5% -> 6.7% (-30% relative)
- Hit rate: 83.6% -> 78.2% (-5.4pp, minimal cost)
- Clean, simple, no added complexity.

For maximum cleanliness, add 2-month persistence: FP 4.6%, hit 69.1%.

## Files

- `algo_signals.csv` — binary defensive signals, 10 algos, monthly 1995-2026
- `algo_stats.csv` — per-algo hit_rate, fp_rate, protection_depth
- `crisis.csv` — crisis indicator series
- `refinement_results.csv` — full test results table
- `build_framework.py` — signal extraction + framework
- `test_refinements.py` — all refinement tests
