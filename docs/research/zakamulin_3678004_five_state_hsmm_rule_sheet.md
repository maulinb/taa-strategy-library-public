# Zakamulin (2020/2023), SSRN 3678004 — Five-state HSMM rule sheet

## Source and version

Valeriy Zakamulin, “Not All Bull and Bear Markets Are Alike: Insights From a Five-State Hidden Semi-Markov Model.” SSRN revision dated 2020-08-20; published in *Risk Management* 25(1), 2023, DOI 10.1057/s41283-022-00112-y. Full 26-page SSRN author preprint was read via the author-uploaded ResearchGate full text. Publisher record confirms the 2023 publication.

Sources:
- SSRN: https://ssrn.com/abstract=3678004
- Author-uploaded full text: https://www.researchgate.net/publication/343769431_Not_all_bull_and_bear_markets_are_alike_Insights_from_a_five-state_hidden_semi-Markov_model
- Published record: https://doi.org/10.1057/s41283-022-00112-y

## Research question and exact model

The paper is a retrospective market-state classification study, not a fully specified asset-allocation strategy. It fits Gaussian-emission hidden semi-Markov models to monthly S&P 500 log returns and selects the number of states using the percentage of correctly decoded state spells rather than AIC alone.

- Observation: monthly S&P 500 log return, January 1957–May 2020, from Yahoo Finance monthly closing prices.
- Conditional emission: in state j, X_t | S_t=j ~ Normal(mu_j, sigma_j^2).
- State transitions occur only when a spell ends; self-transition probabilities are zero.
- State duration: Poisson with state-specific parameter lambda_j, where E[duration_j]=lambda_j months. The author uses the R package `hsmm` (Bulla, Bulla & Nenadic 2010) for maximum-likelihood estimation.
- Candidate state counts: J=2,...,7.
- For each J, estimate the HSMM by maximum likelihood and decode the most probable state sequence.
- Spell classification: a decoded spell is correct when the sign of the sum of observed log returns over that spell equals the sign of the estimated mean return of its decoded state.
- Selection statistic: C(J)/(N(J)+1) × 100%, where N(J) is the number of state transitions and C(J) is the number of spells satisfying the sign criterion. The paper acknowledges this selection criterion is not rigorously founded.

## Published model-selection results

| J | Log likelihood | AIC | Correctly decoded spells |
|---:|---:|---:|---:|
| 2 | 1374.99 | -2729.97 | 90.91% |
| 3 | 1405.15 | -2774.30 | 83.33% |
| 4 | 1407.44 | -2758.88 | 82.81% |
| 5 | 1419.14 | -2758.29 | 93.22% |
| 6 | 1425.73 | -2743.46 | 84.44% |
| 7 | 1429.31 | -2718.62 | 81.63% |

AIC selects J=3; the paper selects J=5 under its spell-sign criterion. This distinction must be preserved.

## Five-state estimates (Table 3)

Annualized means and standard deviations are percentages; duration is in months.

| State | Occurrences | Time share | Mean | Std dev | Mean duration | Interpretation |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 8 | 19.30% | +16.05% | 6.62% | 16.53 | Low-volatility bull |
| 2 | 14 | 33.03% | -3.19% | 12.88% | 16.39 | Bear |
| 3 | 8 | 12.05% | +26.05% | 12.38% | 9.82 | Bubble |
| 4 | 16 | 8.55% | -25.18% | 25.29% | 3.37 | Crash/correction |
| 5 | 11 | 27.07% | +18.45% | 13.34% | 17.24 | High-volatility bull |

Table 4 transition probabilities (rows are current state, columns next state):
`[[0,.84,.16,0,0],[.28,0,.15,.56,0],[0,0,0,1,0],[0,0,.35,0,.65],[.36,.64,0,0,0]]`.

Key reported interpretations:
- States 1, 3, 5 are bull states; 2 and 4 are bear states.
- State 4 follows only State 2 or 3; State 3 always transitions to State 4.
- State 4 averages 3.4 months; its next state is 5 with probability 65% or 3 with probability 35%.
- The first six months following State 4 have an annualized mean market return of 36%.
- State 4 occurred 16 times in the sample.

## What the paper does and does not prescribe for trading

The paper discusses implications for volatility-managed and trend-following strategies but does not specify a state-to-position sizing function, portfolio utility objective, or executable five-state allocation algorithm. The 50/200-day moving-average crossover is discussed as an external example: it is described as performing poorly around short State-4 corrections and subsequent V-shaped recoveries. It is not a newly proposed trading rule.

The model's full-sample decoded states are retrospective and use the entire sample. They must not be fed into a live strategy as if known in real time. A causal filtered/expanding-window HSMM would be a separate adaptation unless the paper's own procedure explicitly specifies it.

## Existing-code overlap and implementation decision

The repository contains multiple Markov/regime strategies, but the code search on main for `hsmm`, `semi_markov`, `Poisson duration`, and `five state regime` returned no matching implementation. Existing HMM/regime strategies are not equivalent to this Poisson-duration HSMM or its spell-sign model-selection criterion.

**Decision: FULL SOURCE REVIEWED / DISTINCT CLASSIFIER METHOD / NO PAPER-PRESCRIBED INVESTABLE RULE.** Do not invent a five-state-to-equity-exposure mapping and label it paper-faithful. A standalone research classifier could be implemented, but it would require the exact HSMM likelihood/decoder conventions and point-in-time filtering design; its outputs are not automatically an Algo trading strategy.

## Data and replication constraints

The paper's stated data are monthly Yahoo Finance S&P 500 closes, January 1957–May 2020. The project has SPY/S&P proxy caches, but a modern SPY total-return series is not the same as the paper's S&P 500 price-index log returns. A replication should use price-index closes (not dividend-reinvested returns), exact month-end dates, and the paper's stated sample. The full historical decoded spell list in Appendix Table 6 is a benchmark for retrospective decoding, not a tradable signal.

## Reported empirical results versus local results

No local model was fitted and no local results are claimed. The values above are paper-reported benchmarks only.

## Exact next step

Continue with the next distinct candidate, SSRN 2773134, “Abnormal Stock Market Returns Around Peaks in VIX.” Read its full source and extract the peak-dating algorithms, confirmation timing, event-window regression, and any executable post-peak rule. Do not treat a retrospectively dated VIX peak as tradable until its confirmation delay is explicitly established.
