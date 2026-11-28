# Momentum crashes across developed and emerging markets — Feng, Huang & Su (2026)

- Authors: Feng, Huang & Su (2026), Applied Economics, DOI 10.1080/00036846.2026.2749703.
- SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7612298
- Upload verified 2026-10-24: `ssrn-7612298.pdf`, 30 pages, 1,364,621 bytes; byte-identical copy filed here (sha256 bce852291a271bcac1ab30314eca02c355404c70662e42a6b0d8ece5fca4e7a5).
- Authors' replication package: https://github.com/XUAN-FENG9/Quant-Finance-and-Investment-Research, folder `AE_Momentum_Crashes_across_Developed_and_Emerging_Markets` (202604 Bloomberg database vintage). The four CSVs there — Developed/Emerging MOM factor + 5-factor files — are the paper's own data; the build uses them, NOT a fresh French-library pull.

## What was implemented

- §3.6 volatility-managed rule (Eqs. 11–12): lagged 12-month WML variance, expanding inverse-variance normalisation (including the current month's signal, which uses only data through t−1), weight capped at 3.
- §3.7 dynamic market-state rule (Eqs. 6, 13–15): expanding-window OLS of WML on Bear (24-month cumulative total market return < 0), 12-month market vol, and interaction; ≥ 60 observations; fitted mean / lagged variance, expanding absolute-mean normalisation, weight clipped to [−3, 3]. 84-month burn-in (24 + 60).
- Static WML benchmarks for both market groups. No costs (factor-level gross experiment, as in the paper).

## Deviations

- None in the rules. Statistics use the paper's convention (mean × 12, vol × √12); the library runner's compute_stats annualisation would give slightly different Sharpe figures. Dynamic OLS point estimates are identical with or without the paper's Newey-West standard errors (inference only). Post-2010 window = months ≥ 2010-01 (matches Panel C N=196).

## Validation (2026-10-24, paper-vintage data, paper stats convention)

VERIFIED — Table 6 Panels A and C reproduced EXACTLY (all N and all figures to 2 decimals):

| Mode | Ours (mean/vol/Sharpe/MaxDD) | Paper Table 6 |
|---|---|---|
| Dev static (N=426) | 6.85% / 12.85% / 0.533 / −43.61% | identical |
| Dev vol-managed (N=414) | 6.52% / 7.54% / 0.865 / −10.74% | identical |
| Dev dynamic (N=342) | 10.03% / 12.21% / 0.821 / −26.18% | identical |
| Emg static (N=436) | 10.24% / 10.45% / 0.980 / −37.26% | identical |
| Emg vol-managed (N=424) | 15.65% / 12.14% / 1.289 / −15.45% | identical |
| Emg dynamic (N=352) | 11.31% / 9.24% / 1.224 / −11.66% | identical |
| Post-2010 Dev vol-managed | 5.31% / 7.42% / 0.715 / −8.82% (vs static 0.674) | identical |
| Post-2010 Emg vol-managed | 13.34% / 10.34% / 1.290 / −12.91% (vs static 1.356) | identical |

Post-2010 decay check (the abstract's own flag): confirmed — developed vol-managed edge shrinks to +0.04 Sharpe (0.715 vs 0.674) and emerging vol-managed falls BELOW static (1.290 vs 1.356); dynamic also below static in emerging post-2010 (1.205). The drawdown edge survives in both groups post-2010.

- Build: `research/sandbox/sandbox_strategy_volmom_intl.py` (6 modes). Spec: `docs/specs/volmom_intl.md`.
- Dedup: `strategy_volmanaged.py` and `volmanaged_multifactor.py` are US/ETF Moreira–Muir constructions, not this international FF-factor rule (headers read, not filenames).
