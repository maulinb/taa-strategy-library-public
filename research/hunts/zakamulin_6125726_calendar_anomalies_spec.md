# Zakamulin (2026), SSRN 6125726 — Calendar Anomalies: Real Patterns or Data-Mining Artifacts?

## Status

- [x] Identified as a new Zakamulin paper and added a labeled bootstrap reconstruction.
- [x] Implemented four within-family calendar rule universes.
- [x] Implemented stationary-bootstrap max-|t| family adjustment.
- [x] Added deterministic and injected-anomaly tests.
- [ ] Validate the U.S. daily French market proxy across full / pre-1990 / post-1990 samples.
- [ ] Compare the exact paper's alternative-rule definitions and bootstrap scheme when full text is available.
- [ ] Implement international Sell-in-May tests using local-currency market returns.
- [ ] No strategy promotion: this is a statistical validation utility, not a standalone trading strategy.

## Source

- Journal article: *The North American Journal of Economics and Finance*, 85 (July 2026), article 102653.
- DOI: https://doi.org/10.1016/j.najef.2026.102653
- SSRN: https://ssrn.com/abstract=6125726
- The article's abstract identifies four families: day-of-week, week-of-month, month-of-year (January), and Sell-in-May. It states that the tests account for within-family search across alternative calendar definitions, with weekday/week-of-month/January effects stronger before the early 1990s and international Sell-in-May more robust.
- Article data availability: data will be made available on request. The exact author data vintage and complete within-family search universe are therefore not currently available in this repository.

## Implementation

File: `research/sandbox/zakamulin_calendar_anomaly_bootstrap.py`

**LABELED RECONSTRUCTION — not an exact replication.** The article abstract does not expose the exact rule grid, block-bootstrap parameters, or data vintage. To avoid inventing paper-specific claims, the code makes these choices explicit:

1. **Candidate families**
   - Day of week: each of Monday–Friday versus all other weekdays.
   - Week of month: five consecutive 5-trading-day bins within each month.
   - Month of year: each of 12 calendar months versus all other months.
   - Sell-in-May: all 12 rolling six-month windows versus their complements; the canonical Nov–Apr high season is included.

2. **Statistic**
   - Welch-studentized difference in mean daily return between each calendar bucket and its complement.
   - Family statistic is the maximum absolute t-statistic across candidate definitions.

3. **Data-mining correction**
   - Demean the return series under the null.
   - Resample with the Politis–Romano stationary bootstrap (circular blocks, geometric block lengths).
   - Recompute all candidate t-statistics in each bootstrap sample.
   - Adjust each candidate p-value against the bootstrap maximum absolute t distribution, controlling within-family selection.

4. **U.S. data proxy**
   - Daily total market return = Ken French daily `Mkt-RF + RF`, in decimal returns.
   - Sample splits: full sample, pre-1990, and 1990 onward.
   - This is a French/CRSP-derived proxy; the paper's exact author data and vintage are not confirmed.

5. **Defaults**
   - 999 bootstrap replications, expected block length 10 trading days, seed 42.
   - Use 5,000+ replications for final inference once the rule universe and source data are frozen.

## Validation criteria

- The full and pre-1990 samples should show stronger evidence for weekday, week-of-month, and month-of-year effects than the post-1990 sample.
- The Sell-in-May family should be more resilient than the U.S. weekday/January effects.
- These are qualitative checks only; the paper's reported results are not numerical targets for this reconstruction.
- Synthetic tests must demonstrate family-wise correction and power against a known injected weekday effect.
