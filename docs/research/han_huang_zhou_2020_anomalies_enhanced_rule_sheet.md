# Han, Huang & Zhou — Anomalies Enhanced (SSRN 2624650)

**Source version:** Yufeng Han, Dayong Huang and Guofu Zhou, *Anomalies Enhanced: A Portfolio Rebalancing Approach*, SSRN 2624650. The repository's primary PDF is `docs/literature/ssrn-2624650.pdf`; the extracted source is `research/paper_text/ssrn-2624650.txt`. The PDF identifies January 2015 as the first draft and March 2019 as the current draft. This rule sheet targets that SSRN draft, not an assumed identical version of the later 2021 publication.

## Sample and annual anomaly formation

- Source sample: **July 1963–December 2016**.
- At the June formation in year \(t\), sort stocks into **ten equal-weighted deciles** using the characteristic for fiscal year ending in calendar year \(t-1\).
- The paper excludes stocks with a formation-month price **below $5**.
- For characteristics that positively predict returns, buy decile 10 and short decile 1. Reverse the legs for characteristics that negatively predict returns.
- The eight anomalies are BM, GP, OP, AG, IK, NS, AC and NOA. The draft does not specify NYSE breakpoints or a more restrictive exchange/share-code universe in the source text reviewed here; do not add those filters without author documentation.

| Anomaly | Long leg | Characteristic at fiscal year \(t-1\) |
|---|---|---|
| BM | High | Book equity / December \(t-1\) market equity |
| GP | High | Gross profit / total assets |
| OP | High | (Gross profit − SG&A − interest expense) / book equity |
| AG | Low | Total assets \(t-1\) / total assets \(t-2\) − 1 |
| IK | Low | CAPX \(t-1\) / CAPX \(t-2\) − 1 |
| NS | Low | Split-adjusted shares \(t-1\) / split-adjusted shares \(t-2\) − 1 |
| AC | Low | Change in operating working capital per split-adjusted share, divided by book equity per split-adjusted share |
| NOA | Low | Net operating assets at \(t-1\), scaled by total assets at \(t-2\) |

### Appendix A accounting definitions

- **Book equity:** stockholders' equity (SEQ if available; otherwise CEQ plus preferred stock; otherwise AT − LT), plus ITCB and TXDB when available, minus preferred stock. Preferred stock uses PSTKRV, else PSTKL, else PSTK. BM and OP exclude missing or negative book equity.
- **Operating working capital:** ACT − CHE − (LCT − DLC); DLC is zero when missing. AC is the change in this amount per split-adjusted share (CSHO × AJEX) from \(t-2\) to \(t-1\), divided by book equity per split-adjusted share at \(t-1\).
- **NOA:** operating assets are AT − CHE. Operating liabilities are AT − DLC − DLTT − MIB − preferred stock − CEQ; DLC, DLTT, MIB and preferred stock are zero when missing. Divide operating assets less operating liabilities by AT at \(t-2\).

## Monthly enhancement methods

1. **Volatility-managed spread.** For month \(m\), estimate realized monthly variance from daily spread returns as \(\hat\sigma_m^2=(21/D_m)\sum_{d=1}^{D_m}r_{d,m}^2\). Scale the current monthly spread return with the *previous* month's realized volatility: \(\hat r_m=(\sigma_{target}/\hat\sigma_{m-1})r_m\). The annual target is **12%** (monthly target \(0.12/\sqrt{12}\)).
2. **CAPM-alpha-managed legs.** Estimate each stock's CAPM alpha using a rolling **60 months** of monthly returns. Compute the **2-month simple moving average of alpha minus the 12-month simple moving average of alpha**. At month-end, a negative signal removes a long-leg stock into the money market; a positive signal covers a short-leg stock. Month-\(m\) information may affect only month \(m+1\).
3. **Price-trend-managed legs.** Use the simple moving average of daily closing prices over **50** and **200 trading days**, sampled at each month-end. The signal is MA(50) − MA(200). A negative signal removes a long-leg stock into the money market; a positive signal covers a short-leg stock. A zero signal does not meet either strict inequality. Month-\(m\) information may affect only month \(m+1\).

The paper explicitly says that a removed long position's proceeds remain in the money market. The short-leg implementation is represented as the return of the short-decile basket, with covered positions moved to cash; the long-minus-short spread is formed after each leg's return is calculated. Annual June formation supersedes the final old-portfolio signal, and new equal weights apply to the next holding period.

## Published result targets (not yet replicated here)

- Eight original anomalies: **0.65% average monthly return**.
- Volatility-managed average: **1.11% per month**.
- Alpha-managed average: **1.14% per month**.
- Trend-managed average: **1.24% per month**, a **0.59 percentage-point monthly improvement** over the original average.
- Trend-managed improvement ranges from **0.38% per month for NS** to **0.74% for IK**. The paper's AC example reports 0.40% original, 0.89% volatility-managed, 0.94% alpha-managed and 1.13% trend-managed.

These are paper-reported comparison targets, not results from the repository's current implementation.

## Implementation mapping and caveats

- Engine: `research/sandbox/han_huang_zhou_2020_anomalies_enhanced.py`.
- Focused tests: `tests/test_han_huang_zhou_2020_anomalies_enhanced.py`.
- Full paper-specific gap and next action: `research/hunts/han_huang_zhou_2020_anomalies_enhanced_spec.md`.

The current engine implements the accounting/formation helpers, monthly total-return construction, 50/200 daily price signal, 60-month CAPM alpha with MA(2)−MA(12), monthly leg simulation with cash after signal exits, and equation (1)–(2) volatility scaling. Nonpositive book equity is now excluded from BM and OP characteristics as required by Appendix A.

The paper draft does not identify the exact source-data vintage, CCM link-table convention, filing-availability timestamp, cash proxy, or delisting transition. The current code requires pre-linked PERMNO inputs and an `accepted_date`/`available_date` guard; that point-in-time guard is a conservative implementation convention, not a parameter stated in the paper. Missing held-stock returns fail closed. Do not impute missing returns or claim a paper replication until the licensed source data and delisting treatment are resolved.

Not yet implemented/validated: a WRDS input builder, empirical Tables 1–7, transaction-cost and turnover reconstruction, factor-regression tables, and the 73-characteristic robustness exercise.
