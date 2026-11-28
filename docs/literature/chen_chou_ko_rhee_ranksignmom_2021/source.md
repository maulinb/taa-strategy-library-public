# Non-parametric momentum based on ranks and signs — Chen, Chou, Ko & Rhee (2021)

- Authors: Tsung-Yu Chen, Pin-Huang Chou, Kuan-Cheng Ko & S. Ghon Rhee (2021), Journal of Empirical Finance 60, 94–109, DOI 10.1016/j.jempfin.2020.11.004.
- Full text paywalled (Elsevier/ScienceDirect) — NO PDF obtained 2026-10-24. Rule and headlines verified from the RePEc abstract, the ScienceDirect abstract excerpt, and the FinTech Professor Stata-code summary (https://fintechprofessor.com/stata-code-for-non-parametric-momentum-based-on-ranks-and-signs/).
- Definitions (verified): standardized daily rank per Wright (2000), averaged per month then over the p-month formation period; sign = 1 if the daily return is positive, 0 otherwise; decile sorts on average rank (RM) / average sign (SM); long-short held 1/6/12 months, 1/2/3 years; formation periods 1/6/12 months.

## What was implemented

- Standardized rank (2·y − N − 1)/N and 0/1 sign; monthly averages then formation averages over 6m and 12m (no skip month, labeled); decile long-short, 1-month hold, EW and VW; JT 12-1 control mode.

## Deviations (labeled reconstruction, not a CRSP replication)

- Universe S&P 500 PIT (paper: CRSP); price returns (no dividends); window 2015–2026; VW via PIT quarterly shares; no transaction costs; no outlier removal beyond the rank/sign transform itself.

## Validation (2026-10-24, S&P 500 PIT)

PARTIAL — 6m RM replicates/exceeds the headline; SM/12m attenuated; JT control dead in-window:

| Mode | Ours | Paper (after controlling price momentum) |
|---|---|---|
| rm6_ew / rm6_vw | +0.70% / +0.79%/mo (t=1.39/1.32) | RM +0.438%/mo |
| sm6_ew / sm6_vw | +0.35% / +0.26%/mo | SM +0.429%/mo |
| jt12_ew | +0.09%/mo (t=0.15) | JTM +0.107%/mo after controlling for RM (insignificant) |

## Distinction from MRRO

Pätäri et al.'s MRRO (sandbox_strategy_mrro.py) ranks a stock's OWN monthly returns over time (within-stock time series). RM/SM rank each stock's return against OTHER stocks each day (cross-section), then average. Different objects.
