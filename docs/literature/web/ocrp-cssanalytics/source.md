# Orthogonal Cluster Risk Parity (OCRP)

- **URL:** https://cssanalytics.wordpress.com/2026/10/04/orthogonal-cluster-risk-parity-ocrp/
- **Authors:** David Varadi / CSS Analytics
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_ocrp.py

## What the source claims

- Paper/site: Varadi / CSS Analytics (2026), "Orthogonal Cluster Risk Parity" - URL: https://cssanalytics.wordpress.com/2026/10/04/orthogonal-cluster-risk-parity-ocrp/ - Status: verified replication - What we implemented: 252d lookback monthly: Stage 0 collapse redundancy (|corr|>=0.995/NNLS R2>=0.995/|corr|>=0.98), Stage 1 OMP factor discovery (95% var explained + backward elim), Stage 2 assign to max-corr factor, Stage 3 ERC within/acro - Our deviations: 11-ETF universe (BIL excluded: near-zero vol breaks ERC); only Sharpe published by source - Validation: Ours: 5.42% CAGR / 0.79 Sharpe / -22.73% MaxDD (2002-10-31 to 2026-10-12, Convention A t+1 execution) vs Varadi 1.31/1.18/0.89 Sharpe (1991-2026, 27-asset/12-class/11-sector); duplication invariance EXACT (0.00e+00); beats plain ERC (0
