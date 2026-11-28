# Left-Tail Momentum — Atilgan, Bali, Demirtas & Gunaydin (2020)

- Authors: Yigit Atilgan, Turan G. Bali, K. Ozgur Demirtas & A. Doruk Gunaydin (2020), "Left-tail momentum: Underreaction to bad news, costly arbitrage and equity returns", Journal of Financial Economics 135(3), 725–753, DOI 10.1016/j.jfineco.2019.07.006.
- Full text paywalled (Elsevier/ScienceDirect) — NO PDF obtained 2026-10-24. Rule and headline verified from the RePEc record and the Alpha Architect summary, plus the Korean follow-up's methods section (Eom, Eom & Park 2023, IRFA 87, 102570), which restates the measurement verbatim.
- Measurement (verified): VaR at the end of month t is the 1st (5th) percentile of daily returns for the prior year (months t−11 to t), requiring at least 180 valid daily observations; ES is the average of the values at/below the VaR threshold; both multiplied by −1 so higher values mean greater tail risk.
- Headline (paper, CRSP 1962–2014): abnormal return to the zero-cost portfolio (highest minus lowest tail-risk decile) −0.94%/mo (t=−4.42) — i.e. long-low / short-high earns +0.94%/mo. Effect driven by the underperformance of high-tail-risk stocks; holds out-of-sample internationally.

## What was implemented

- VaR1/VaR5 and ES1/ES5 from the trailing 252 trading days (≥180 obs); decile sort; long low-tail / short high-tail; 1-month hold; EW and VW; S&P 500 PIT 2016–2026.

## Deviations (labeled reconstruction, not a CRSP replication)

- Universe S&P 500 PIT (paper: CRSP 1962–2014); price returns; VW uses PIT market cap; no transaction costs; validation target is the raw spread (factor alphas not computable here).
- Tail-fatness conditioning NOT implemented — exact measure/breakpoints unverified in readable sources.
- Korean follow-up (Eom, Eom & Park 2023) NOT built — no Korean panel; logged in REJECTED.md as data-gated.

## Validation (2026-10-24, S&P 500 PIT, N=129 months) — HONEST NEGATIVE

All six modes NEGATIVE and sign-reversed vs the paper: var5_ew −1.15%/mo (t=−1.70), var5_vw −1.42% (t=−1.84), es5_ew −1.05% (t=−1.59), es5_vw −1.19% (t=−1.46), var1_ew −1.02% (t=−1.68), es1_ew −0.92% (t=−1.63), vs the paper's implied +0.94%/mo. High-tail-risk stocks outperformed in this large-cap window — the left-tail risk premium is positive here, plausibly from COVID/2022 crash-and-rebound dynamics. CAGRs −12.82% to −19.82%; MaxDDs −76.86% to −91.21%.
