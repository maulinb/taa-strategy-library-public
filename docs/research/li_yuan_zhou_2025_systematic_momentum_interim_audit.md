# Li, Yuan & Zhou — Systematic Momentum: A New Class of Price Patterns

**Status (2026-12-06): INTERIM SOURCE/APPENDIX REVIEW; NOT IMPLEMENTED.**

Authors: Sophia Zhengzi Li, Peixuan Yuan, Guofu Zhou. *Management Science* 72(8), 7254–7278 (2026), DOI 10.1287/mnsc.2024.08236; online 2025-11-25. Local downloaded source: `docs/literature/ssrn-4062260.pdf` (69 pages; SSRN record last revised 2026-06-30). Publisher Internet Appendix (19 pages) inspected. The main-text equations still require extraction and version reconciliation; this is not yet a complete equation-level review.

## Verified design from publisher appendix

- Russell 1000 main sample, Jan 1993–Dec 2020; Russell 3000 robustness sample.
- 13 intraday periods each day: overnight 16:00 (d−1) to 10:00 (d), then twelve half-hours ending 10:30 through 16:00.
- Systematic component SYS is distinct from total return RET; RES = RET − SYS.
- Four SYS constructions: 15 representative RP anomalies; 15 EL anomalies; 60 anomalies via PCA; 60 anomalies via LASSO.
- Appendix A.1 lists 60 characteristics. RP: 11 Stambaugh–Yu–Yuan mispricing anomalies plus beta, size, book-to-market and reversal. EL: 15 anomalies studied by Ehsani & Linnainmaa.
- Intraday deciles sort on SYS in the immediately preceding interval and hold the next interval. Reported are 10 deciles and High-minus-Low. Table A.4 also reports 13 separate interval long-short portfolios and an All portfolio investing in all 13 signals and rebalancing each interval.
- Low-frequency appendix variants form portfolios using past-day, past-week or past-month SYS and hold the subsequent day, week or month.
- Daily conditional SYS momentum uses the top risk-concentration quintile; risk concentration is main-paper Equation (10), not yet extracted.

## Appendix Table A.4 — Russell 3000, Jan 1993–Dec 2020

Annualized long-short return percentages; Newey-West t-statistics in parentheses:

| SYS construction | Overnight | 10:00–10:30 | 10:30–11:00 | 11:00–11:30 | All 13 |
|---|---:|---:|---:|---:|---:|
| 15 RP | 9.42 (3.88) | 8.63 (6.61) | 11.30 (10.80) | 9.97 (11.02) | 90.48 (23.89) |
| 15 EL | 10.54 (4.34) | 8.23 (6.24) | 11.82 (11.16) | 10.14 (11.19) | 94.95 (24.89) |
| 60 PCA | 14.88 (5.18) | 9.62 (6.84) | 13.47 (10.83) | 12.50 (11.55) | 121.35 (26.89) |
| 60 LASSO | 13.42 (4.65) | 11.63 (7.79) | 15.02 (11.68) | 14.10 (12.55) | 131.52 (28.51) |

These are published annualized long-short returns, not local backtest results. “All” is a multi-signal intraday portfolio, not a daily strategy CAGR.

## Data and overlap gates

Faithful replication requires point-in-time 13-period intraday stock returns, survivorship-aware Russell membership, contemporaneous anomaly characteristics and exact standardization, missing-data, estimator training/tuning and rebalancing conventions. Conditional tests additionally require Equation (10). Daily OHLCV, SPY, generic factor returns or return-only momentum cannot reconstruct SYS.

GitHub code searches on main for “systematic component momentum”, “systematic return momentum”, “risk concentration”, and “RP anomalies LASSO PCA” returned no matches. Existing cross-sectional momentum, factor momentum and Han–Zhou–Zhu trend factor are not duplicates.

## Exact next steps

1. Extract local 69-page SSRN PDF and compare with final publisher version.
2. Transcribe SYS equations, anomaly standardization/timing, estimator windows and tuning, and Equation (10).
3. Inspect the three publisher replication-file downloads for code/data, provenance and licensing.
4. Check local caches for the 13-period intraday panel and point-in-time anomaly characteristics. If absent, retain DATA_BLOCKED and move to another distinct paper; do not approximate SYS.

No strategy code, tests, empirical replication or production registration is claimed.
