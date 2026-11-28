# All Days Are Not Created Equal: Understanding Momentum by Learning to Weight Past Returns — Wiedemann & Beckmeyer (JBF 181, 2025, 107565)

- Authors: Wiedemann & Beckmeyer, Journal of Banking and Finance 181 (2025), 107565. Quantpedia Awards 2026, 1st place.
- SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5702162
- Upload verified 2026-10-24: `ssrn-5702162.pdf`, 16 pages, 1,727,142 bytes; byte-identical copy filed here (sha256 da1653734c0556a9fd3a5c7244c490742cc73ec62fc48b9be2654f569cb8e8a6).

## Architecture (extracted from the full text, §§2–3)

- Signal: E^CMM_t[r_{i,t+1m}] = Σ_{d=22}^{252} w_{i,t−d} · r_{i,t−d} — formation daily log returns t−252 to t−22 (231 days, most recent month skipped as in standard momentum).
- Weights: w = φ(r_{i,t−252:t−22}, z_{i,t}) with z = 153 firm characteristics (Jensen et al. 2023); single scalar feature ẑ = FFN(z) (feed-forward neural network, 3 hidden layers per Gu et al. 2020, GELU activation); Score = ẑ·r; weights = softmax(Score) (sum = 1, all ≥ 0; ẑ = 0 collapses to equal weights).
- Training: minimise squared distance to realised next-month returns with Adam; expanding training (first fit 1973–1982, validate on last 30% of months, test 1983–1984, expand biennially).
- Portfolios: value-weighted deciles on the CMM signal with NYSE breakpoints, high-minus-low.
- Data: daily CRSP returns + Jensen et al. characteristics, 1973–2022; out-of-sample 1983–2022.

## Paper headline numbers (Table 1)

- CMM all-sample: 18.5%/yr, vol 12.6%, Sharpe 1.465, MaxDD −27.6%, skew −0.180 vs standard momentum 13.2%, vol 26.9%, Sharpe 0.490, MaxDD −80.3%.
- Post-2003: CMM 11.9% / 0.934 vs standard momentum 4.4% / 0.153.
- After bid–ask-spread costs: CMM Sharpe 0.77 (post-2003 table).

## GATING VERDICT: ML-GATED — NO FAITHFUL BUILD FILED (deliberate)

- NO hand-weighted approximation was filed: that would be original research, not a replication of this paper.
- The blocker is DATA, not framework — correction to the task brief's assumption: torch 2.14.1+cpu and xgboost 2.1.3 ARE present in this environment (verified 2026-10-24). The library's "5 ML strategies skip for lack of torch/xgboost" gate does not apply here.
- Exact blockers: (1) the repo has no CRSP daily stock universe; (2) the repo has no 153-characteristic Jensen et al. panel; (3) the paper publishes NO learned weights and NO closed-form equivalent of the trained network, so there is nothing exact to implement without training; (4) training would additionally require the full CRSP + characteristics build, which is a data project, not a strategy port.
- What would unlock a faithful build: a CRSP daily panel + the Jensen et al. 153-characteristic panel (or an equivalent public characteristics dataset) + a training run following the paper's expanding protocol. Until then this item stays literature-only.
- Dedup: strategy_finrl.py is unrelated (reinforcement-learning portfolio framework, not learned momentum weights) — header confirmed per the task brief.
- No strategy file, no spec, no paper-map row. If a future build becomes possible, it must be labeled with the data provenance and training protocol, and validated against Table 1 above.
