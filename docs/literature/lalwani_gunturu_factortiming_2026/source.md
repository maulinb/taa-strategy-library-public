# Factor timing with transaction costs — Lalwani & Gunturu (2026)

- Authors: Lalwani & Gunturu (2026), revised manuscript for Borsa Istanbul Review.
- SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7634558
- Upload verified 2026-10-24: `ssrn-7634558.pdf`, 23 pages, 509,393 bytes; byte-identical copy filed here (sha256 ac9e4ff7fbb9d147b6bc10d5ab4e9b8344aa7e49ebd17ccb04b96e7e2d02d1b5).
- Dataset: Chen & Velikov (2023), "Zeroing in on the Expected Returns of Anomalies" — monthly long-short anomaly returns, copy via Google Drive file id 1Qex8yiOVkdR9ekG0m0-82j9n4iD6phxY (zip with long-short-base/opt/optvw + doc). The `opt` variant (cost mitigation optimised in-sample, Table 2 Panel B) is the match; the doc file in the zip confirms the variant definitions.

## What was implemented

- June formation from the preceding 120 monthly net-of-cost factor returns; expected returns = rolling sample mean; tangency portfolio maximising estimated Sharpe with zero risk-free rate (min w'Vw s.t. w'mu = 1, normalised to the constraint set).
- Constrained W_LO = {w ≥ 0, Σw = 1}; unconstrained W_U = {Σw = 0, Σ|w| = 1}; Unconstrained (Ex-DivYieldST) on 49 factors.
- Weights fixed at June formation, held 12 months (July–June) with buy-and-hold drift (monthly return = Σ(pos·r)/Σpos long-only, /Σ|pos| long-short).
- Universe: exactly 50 signals with complete monthly net returns Jun 1964–Dec 2020 in the opt panel (base panel has 51; extra = CoskewACX, incomplete over the window).

## Deviations and the QIS gap

- HEADLINE COVARIANCE NOT REPRODUCED: the paper's headline estimator is QIS (Ledoit & Wolf 2022), but its typeset shrinkage formula is garbled in text extraction, and five candidate shrinkers all undershot the paper's QIS targets (best: constrained Sharpe 0.786 vs 0.891). Modes therefore use SAMPLE covariance — the paper's own Table 6 robustness variant — with the QIS targets quoted as the gap, not claimed. QIS implementation is a named follow-up.
- Formation window ends in the formation month June (120 months ending June). The paper's "preceding T=120" could also read as ending May; May-ending sensitivity: constrained 0.863, unconstrained 1.638, exdiv 1.022 (vs June-ending 0.879 / 1.645 / 1.043) — the choice does not drive the verdict.
- Final holding cohort (June 2020 formation) truncated at Dec 2020 (data end).
- Modes are gross of the ADDITIONAL timing-portfolio cost (paper Table 1 basis). Paper Table 8 at 50 bps two-way: constrained 0.835, unconstrained 1.776, exdiv 0.894 (full sample); post-2000: 0.605 / 0.814 / 0.557.
- Minor unexplained gap: equal-weight MaxDD −7.16% (drift) / −7.03% (monthly-rebalanced) vs paper −8.770%, while EW vol matches to 0.004pp (3.815% vs 3.819%) — the return series is right; the drawdown definition or window differs somewhere unidentified.

## Validation (2026-10-24, sample covariance, June window, drift, paper stats convention)

PARTIAL — mechanism replicates, QIS levels do not:

| Mode | Ours full (mean/vol/Sharpe/MaxDD) | Paper Table 1 QIS | Paper Table 6 sample-cov |
|---|---|---|---|
| Constrained | 3.392% / 3.860% / 0.879 / −10.628% | 3.289% / 3.694% / 0.891 / −10.859% | Sharpe 0.841 |
| Unconstrained | 2.122% / 1.289% / 1.645 / −3.520% | 2.771% / 1.452% / 1.909 / −3.515% | — |
| Ex-DivYieldST | 0.984% / 0.944% / 1.043 / −2.003% | 1.239% / 1.170% / 1.059 / −2.314% | — |
| Equal-weight | 2.476% / 3.815% / 0.649 / −7.161% | 2.525% / 3.819% / 0.661 / −8.770% | — |

Post-2000: constrained 0.684 (paper QIS 0.651, sample-cov 0.629); unconstrained 0.784 (QIS 0.921); exdiv 0.890 (QIS 0.719 — ours ABOVE); EW 0.529 (QIS 0.478). The post-2000 decay pattern (all timing Sharpes roughly halve vs full sample) replicates.

Cross-checks that pass: ex-DivYieldST top-5 long weights in paper order (DelFINL 6.42, BMdec 3.52, EntMult 3.37, IdioVol3F 2.43, CBOperProf 1.85 vs paper 5.92/3.78/3.18/2.39/2.29); unconstrained MaxDD −3.520% vs paper −3.515%.

- Build: `research/sandbox/sandbox_strategy_factortiming.py` (4 modes). Spec: `docs/specs/factortiming.md`.
- Dedup: no 50-factor timing portfolio at root or sandbox (strategy_maxsharpe.py is 4-asset tangency; strategy_factormom.py is factor momentum) — headers read.
- Note on the recap figures: the brief's "Sharpe 0.61 timed vs 0.45 equal-weight, 2000–2020, after costs" does not exactly match any single full-text table; closest is Table 8 at 50 bps (constrained 0.605 post-2000) with EW 0.478. The full-text tables above are authoritative.
