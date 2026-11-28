# Source — Jegadeesh, Luo, Subrahmanyam & Titman (2025)

## Identification (corrected)
- **Paper:** Narasimhan Jegadeesh, Jiang Luo, Avanidhar Subrahmanyam & Sheridan Titman, "Short-Term Reversals and Longer-Term Momentum around the World: Theory and Evidence", *Review of Financial Studies* 38(12), 2025, pp. 3673–3728. DOI: 10.1093/rfs/hhaf057. OpenAlex W4413473497.
- **Correction:** the OpenAlex forward-citation retry listed this as a Medhat & Schmeling follow-up. It is NOT by Medhat & Schmeling — it is Jegadeesh et al. (2025). It *cites* Medhat & Schmeling (2022).
- **Working paper:** "Momentum and Short-Term Reversals: Theory and Evidence", Nanyang Business School Research Paper 22-13, SSRN 4069575, Nov 17, 2023 version (78 pp., filed here as ssrn-4069575.pdf). Published version (RFS 2025) is Oxford-paywalled; the working paper is the full text used.

## What it is
A multiperiod theory paper (short- and long-horizon noise traders + underreacting active investors) with empirical tests, NOT a portfolio-rule paper. Three predictions tested:
- (a) Short-term reversals attenuate after earnings announcements (Table 3: interaction coefficient φ significantly positive).
- (b) Negative relation between monthly reversal profits and longer-term momentum profits across economies and over time (Table 4 pooled regression: REV on MOM coefficient −0.166, t = −6.10; Table 5 country time-series correlations, mostly negative).
- (c) Larger reversals where there is more noise trading (Table 7: turnover / retail proxies).

## Empirical design (for the record)
- REV = decile hedge portfolio on past 1-month returns (buy losers / sell winners); MOM = decile hedge portfolio on past 2–12 month returns. Subsequent-month returns. Sample Jan 1991–Dec 2020, 55+ countries, stocks < $1 excluded, ≥100 firms per country required.
- Table 2: Fama–MacBeth regressions of monthly returns on lagged returns ρ1..ρ12 (US + global out-of-sample).
- No headline portfolio return is published as a strategy to replicate; the results are regression coefficients and cross-country relations.

## Disposition (Oct 24, 2026)
**REJECTED as a build — no buildable standalone portfolio rule.** The constituent REV and MOM decile portfolios are standard Jegadeesh (1990) reversal and Jegadeesh–Titman momentum, already in the library (e.g. `sandbox_strategy_shorttermmom.py` for the turnover-conditioned 1-month version; standard momentum throughout the root library). The earnings-announcement conditioning (prediction a) needs earnings-announcement dates, for which the repo has no cache (only earnings *revisions* in `data/earnrev_revision.parquet`). The cross-country REV↔MOM relation (prediction b) is a diagnostic regression, not a tradable stock strategy. PDF filed here for the record; no sandbox build, no spec.

## File
- `ssrn-4069575.pdf` — SSRN working paper, 78 pp., obtained Oct 24, 2026 via cookie-session SSRN download (direct Delivery.cfm without session returns a JS challenge page; with abstract-page cookies it returns the real PDF).
