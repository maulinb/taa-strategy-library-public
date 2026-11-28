# Source — Sadaqat, Butt & Demirer (2026)

## Identification
- **Paper:** Mohsin Sadaqat, Hilal Anwar Butt & Riza Demirer, "Risk Mitigation of Momentum Strategy Using Stop-Loss Rules", SSRN 7511970, posted Sep 23, 2026, 32 pp. OpenAlex W7214121376. Not peer reviewed (preprint).
- **Rule origin:** the stop-loss rule is Han, Zhou & Zhu (2016), "Taming Momentum Crashes: A Simple Stop-Loss Strategy" — this paper applies it to five Asian markets where conventional momentum is weak/absent. No Han–Zhou–Zhu stop-loss momentum strategy exists in the library (dedup checked Oct 24, 2026; only incidental stop-loss mentions, e.g. `strategy_xsmom.py` 20% short stop is the library's own construction).

## Design (paper §2.2, Tables 1–2, Appendix A2)
- **Universe:** five emerging Asian equity markets — Taiwan (lead case), China, Indonesia, Malaysia, South Korea. Monthly LSEG data Jan 1992–Jul 2022; samples 674 firms (Indonesia) to 4,583 (China).
- **Construction:** quintile sorts on cumulative returns over months t−12 to t−2 (Jegadeesh–Titman 12−2), winner-minus-loser, monthly rebalancing. **Equal-weighted baseline**; value-weighted in Appendix Table A2 (inferences unchanged).
- **Stop-loss (§2.2.4, Eqs. 7–8):** 15% threshold on both legs, checked on within-month cumulative return vs formation price. Winners sold once cumulative return falls below −15% within the month; losers covered once cumulative return rises above +15%. Losses capped at ±15% per position; upside unlimited (held to month-end). Footnote 2: implementing the rule requires within-month price data. Robustness: thresholds 20% and 30%, value weighting — inferences unchanged.
- **Comparators:** conventional momentum, volatility-scaled (Barroso & Santa-Clara 2015), rank-based and sign-based (Chen et al. 2021).

## Headline numbers (Taiwan, Jan 1992–Jul 2022, EW, monthly)
| Strategy | WML mean (%/mo) | t | Skew | Sharpe |
|---|---|---|---|---|
| Conventional | **+0.3** | **0.94** | **−0.818** | **0.049** |
| Volatility-scaled | +0.7 | 2.31 | −0.190 | 0.121 |
| Rank-based | +0.4 | 1.09 | −1.436 | 0.053 |
| Sign-based | +0.5 | 1.80 | −0.900 | 0.062 |
| Stop-loss (15%) | **+2.8** | **11.29** | **+0.976** | **0.591** |

Correction (Oct 24, 2026, caught by the slmom builder and verified against Table 1): an earlier draft of this file misattributed the sign-based row (+0.5%/mo, t=1.80, skew −0.900, Sharpe 0.062) to the conventional strategy. The conventional WML is +0.3%/mo (t=0.94), skew −0.818, Sharpe 0.049.

- SL legs: W +1.7%/mo, L −1.1%/mo. SL three-factor alpha ≈ 3.0%/mo (Table 2; conventional WML alpha 0.7%, t=2.96).
- **Threshold robustness (Table A1, Taiwan):** 20% stop WML +2.0%/mo (t=7.81), skew +0.744, Sharpe 0.409; 30% stop WML +1.2%/mo (t=4.33), skew +0.341, Sharpe 0.226.
- **Other four markets:** SL earns 3.2%–5.3%/mo; best alternative never earns more than 1.1%/mo. (Abstract: "stop-loss orders earn 2.8%–5.3% monthly, three-factor alphas 3.0%–5.3%".)
- **Crashes:** average of the ten largest monthly crashes in Taiwan: conventional −19.3%, rank-based −22.9%, SL **−6.8%**. SL "cuts the average momentum crash from as much as 44% to below 10%" (abstract).
- **Execution:** stop orders trigger for 9.72% of winner and 10.61% of loser positions. SL payoffs stay positive and significant in the highest market-volatility quintile, where alternatives earn negative or near-zero returns; SL returns positively (not negatively) skewed.

## Adaptation note
The paper's numbers are Asian-market numbers. Any US build is a **labeled US-PIT adaptation** (S&P 500 large caps), testing whether the stop-loss mechanism transfers — it is NOT a replication of the Asian figures. Validate directionally: SL vs plain control on the same US panel (mean, Sharpe, worst-month/MaxDD, stop-execution rates vs paper's 9.7%/10.6%).

## File
- `ssrn-7511970.pdf` — SSRN full text, 32 pp., obtained Oct 24, 2026 via cookie-session SSRN download (fresh abstract-page cookie jar required; reusing another paper's session returns that paper's PDF).
