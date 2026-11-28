# Source — Risk-budgeted mean-variance (Riva, Targino, Freitas Paulo da Costa, April 6, 2025)

- **Conference page:** https://doity.com.br/anais/25ebfin/trabalho/438378
- **PDF:** `docs/literature/riva_2025_rbmv.pdf` only. The byte-identical copy that used to sit in this folder was removed. Fetched 2026-11-08 from the conference download link. Title-page spelling of the first author's name differs across the PDF and the conference page.
- **Program (Definition 3):** minimize sigma(R(v)) over nonnegative exposures, subject to sum b_i log(v_i) >= 0, mu(R(v)) >= mu_min * sum v_i, and sigma(R(v)) <= sigma_max * sum v_i. Weights are the normalized exposures.
- **Equity experiment:** each month, the 50 largest US firms by market cap (CRSP, 1990-2022). Moments from two years of daily returns. sigma_max = min(sigma of the long-only minimum-variance portfolio + 0.02, 0.20). mu_min conservative = min(mu_MV - 0.05, 0.10). mu_min greedy = min(mu_MV - 0.05, 0.20). Hold each portfolio 12 months (overlapping cohorts).
- **Feasibility:** the written cap can sit below minimum variance. The text notes crisis minimum vol near 26% and does not show a repaired cap. This build abstains to cash in that case instead of lifting the cap.
- **Table 2, full sample, average of cohort 12-month results:** risk parity 9.68% / 15.69% / Sharpe 0.84. Conservative RBMV 10.29% / 15.98% / 0.86. Greedy RBMV 10.50% / 16.70% / 0.81. Mean-variance 10.20% / 22.28% / 0.58.
- **This build** runs the program on nine sector ETFs. It is not the CRSP top-50 experiment.
