# The ordering of historical returns and the cross-section of subsequent returns — Mohrschladt (2021)

- Author: Hannes Mohrschladt (2021), Journal of Banking & Finance 125, 106064, DOI 10.1016/j.jbankfin.2021.106064.
- Full text paywalled (Elsevier/ScienceDirect) — NO PDF obtained 2026-10-24. Rule and headlines verified from the paper's abstract/record, the Evidence Investor summary of Cakici & Zaremba (2023) restating the CRO definition and interpretation (https://www.evidenceinvestor.com/post/the-impact-of-recency-bias-on-equity-markets), and the MRRO paper's summary (Pätäri et al. 2023, §2).
- Definition (verified): CRO = correlation between a stock's historical returns and the number of days/months that have passed since each return was realised. Low CRO = low distant returns + high recent payoffs → low future returns; high CRO = high distant returns + low recent payoffs → high future returns.

## What was implemented

- CROM: daily returns over the past 1 month. CROA: monthly returns over the past 1 year. Decile sort, long top / short bottom, 1-month hold, EW and VW (PIT market cap). Residualized CROM mode as a portfolio analogue of the paper's short-term-reversal control.

## Deviations (labeled reconstruction, not a CRSP replication)

- Universe S&P 500 PIT (paper: CRSP 1926–2018); price returns (no dividends); window Mar 2015–Oct 2026; VW via PIT quarterly shares outstanding; no transaction costs (paper gross).

## Validation (2026-10-24, S&P 500 PIT)

WEAK-PARTIAL — direction replicates, magnitude attenuated, insignificant:

| Mode | Ours | Paper (VW) |
|---|---|---|
| crom_vw | +0.58%/mo (t=1.56) | +0.81%/mo |
| croa_vw | +0.35%/mo (t=0.76) | +0.96%/mo |
| crom_resid_ew | +0.38%/mo (t=1.37) | +0.23%/mo after STR control |

## International mode family (not built)

Cakici & Zaremba (2023), JFE 146(2), 689–725, SSRN 3832358: CRO in 49 countries, +0.91%/mo VW. Data-gated — no 49-country stock-level panel in the repo. Logged in REJECTED.md.
