# Zakamulin (2020; published 2023) — Five-State Hidden Semi-Markov Market Timing

**Paper:** Valeriy Zakamulin, “Not All Bull and Bear Markets Are Alike: Insights From a Five-State Hidden Semi-Markov Model,” SSRN 3678004 (Aug. 2020 revision); *Risk Management* 25 (2023), DOI 10.1057/s41283-022-00112-y.

## Paper findings and model

The paper models monthly S&P 500 log price returns with a Gaussian hidden semi-Markov model (HSMM). Unlike a conventional HMM, state duration is explicit. The authors use zero self-transition probabilities and Poisson state-duration distributions, estimated using the R package `hsmm`.

They estimate 2–7 candidate states and select five using their “percentage of correctly decoded states” criterion: for each contiguous decoded segment, the sign of its cumulative return should match the sign of the estimated mean return of that state. Their five-state sample estimates (annualized mean, standard deviation, and mean duration) are:

| State | Interpretation | Mean | Volatility | Duration |
|---|---|---:|---:|---:|
| 1 | Low-volatility bull | 16.05% | 6.62% | 16.53 months |
| 2 | Regular bear | -3.19% | 12.88% | 16.39 months |
| 3 | Bubble | 26.05% | 12.38% | 9.82 months |
| 4 | Crash/correction | -25.18% | 25.29% | 3.37 months |
| 5 | High-volatility bull | 18.45% | 13.34% | 17.24 months |

The paper's estimated transition matrix is documented in the source paper. A notable result is that the crash/correction state follows a regular bear or bubble and is followed by a high-volatility bull or bubble; the authors report strong average returns during the six months after that state. They warn that high volatility does not imply a bear market: high-volatility bull markets are common.

## Implementation

Module: `research/sandbox/zakamulin_five_state_hsmm.py`

The accessible 2020 preprint presents qualitative allocation implications. The 2023 published abstract confirms an OOS five-state asset-allocation strategy benchmarked against a two-state model and buy-and-hold, but the exact 2023 portfolio weights are not visible in the accessible preprint or publisher preview. This is therefore a causal allocation adaptation, not an exact reproduction of the published allocation rule.

- Five-state Gaussian explicit-duration HSMM with zero-truncated Poisson duration probabilities.
- Gaussian mixture initialization followed by segmental hard-EM updates for means, volatilities, duration means, and off-diagonal transition probabilities.
- Explicit-duration segmental Viterbi is used **only on the training sample** to estimate parameters. It is never used as the live trading signal.
- Live signals use an age-expanded forward filter, calculating `P(state_t | returns through t)`; no backward smoothing.
- Expanding training sample, refit once per year using only data through the prior December. Current month-end filtered state probabilities determine next month's target weight.
- Five latent roles are mapped by fitted return means and volatility: lowest-mean/highest-severity state = crash/correction; second-lowest = regular bear; highest-mean = bubble; remaining positive-mean states ordered by volatility = low/high-volatility bull.
- Source data: existing Shiller monthly S&P price/dividend/rate cache. Price log returns drive the HSMM; portfolio accounting uses `(P_t + D_t/12)/P_(t-1)-1`. Cash is a zero-return placeholder: Shiller's `Rate` is a long-rate series, not a T-bill return, so it is deliberately not misused as cash. This is a transparent historical proxy, not the paper's Yahoo ^GSPC price series and reconstructed total-return leg.

### Tradable allocation adaptations

1. `zakamulin_3678004_bull_crash`: exposure = P(low-vol bull) + P(high-vol bull) + 0.5 P(bubble) + P(crash/correction). The half-weight on bubble is a conservative overlay; full exposure during crash/correction encodes the paper's “buy the dips” implication.
2. `zakamulin_3678004_bull_only`: exposure = P(low-vol bull) + P(high-vol bull) + P(bubble); cash in both bear states.
3. `zakamulin_3678004_regular_bear_filter`: exposure = 1 - P(regular bear); remains invested during crash/correction to test the short-lived rebound implication.
4. `zakamulin_3678004_two_state`: two-state Poisson HSMM with the posterior probability of the higher-mean state as market exposure, included as a simple two-state comparison.
5. Buy-and-hold benchmark.

All modes are long-only, unlevered, fully allocated between market and cash. Cash is set to a zero-return placeholder pending a matched monthly T-bill series. No transaction costs are applied yet.

## Deviations / limitations

- Paper uses maximum-likelihood HSMM estimation in R `hsmm`; this implementation uses Gaussian-mixture initialization and deterministic segmental hard-EM. This is a labeled reconstruction, not identical estimation.
- The paper's novel 2–7 state selection is not repeated inside each walk-forward refit; five states are fixed based on the paper's selected specification. Re-running state selection at every refit is a separate robustness experiment.
- Paper's estimates are full-sample 1957–May 2020. Our parameters are re-estimated annually on an expanding sample to avoid look-ahead. The first model fit ends Dec 1984; OOS begins Jan 1985.
- State-role mapping is heuristic and can become unstable if the fitted means/volatilities do not separate into the five archetypes.
- The 2023 published abstract confirms an OOS asset-allocation comparison, but the exact portfolio-weight rule is not available in the accessible 2020 preprint or publisher preview. The exposure formulas above are our hypotheses and must not be attributed to the authors until the 2023 full text is obtained and checked.
- The paper's sample ends May 2020; our Shiller source extends through the latest available observation. Any post-2020 result is a new extension, not paper replication.

## Tests

Focused tests cover zero-truncated Poisson durations, segment encoding, fit/filter probability normalization, forward-filter causality, state-role mapping, and long-only fully invested allocation. Tests are committed but not executed locally; CI is not being relied on while billing is unresolved.

## Research questions before promotion

- Does the five-state filter improve CAGR, Sharpe, and drawdown versus buy-and-hold and a two-state Gaussian HMM?
- Does preserving crash/correction exposure recover faster than cashing out during corrections?
- How sensitive are results to refit frequency, initial training end, and state-role mapping?
- Does the model beat 10/12-month momentum and 50/200-day trend rules after 10/25/50 bps turnover costs?
- Are posterior state probabilities calibrated, and do detected bubble-to-crash transitions precede rather than merely describe drawdowns?
