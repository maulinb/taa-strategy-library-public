# Risk Mitigation of Momentum Strategy Using Stop-Loss Rules — Sadaqat, Butt & Demirer (2026)

- Authors: Mohsin Sadaqat, Hilal Anwar Butt & Riza Demirer (2026), SSRN 7511970, 32 pp., posted 23 Sep 2026 (not peer-reviewed). DOI 10.2139/ssrn.7511970.
- Full text obtained 2026-10-27 (SSRN PDF, cookie-jar Delivery.cfm fetch): `sadaqat_butt_demirer_stoplossmom_2026.pdf`. Rule and headlines verified from the full text, not the abstract alone.
- Definitions (verified, §2.2): quintile sort on cumulative returns over months t-12 to t-2; winner-minus-loser, monthly rebalancing; 15% stop on both legs checked on cumulative daily returns within the holding month — winner sold if cumret <= -15%, loser covered if cumret >= +15%; stops triggered for 9.72% of winners / 10.61% of losers (Taiwan). Robustness thresholds 20% / 30% (Table A1).

## What was implemented

- Quintile WML, EW (headline) + VW; formation 12-2 exactly as the paper; intra-month stop on daily closes; exited proceeds earn 0 for the rest of the month; modes sl15_ew (headline), sl10_ew, sl20_ew, sl30_ew, conv_ew (no-stop control), sl15_vw.

## Deviations (labeled reconstruction, US analog — NOT a replication of the Asian numbers)

- Universe S&P 500 PIT (paper: Taiwan, China, Indonesia, Malaysia, South Korea single stocks, LSEG 1992–2022); window 2016–2026; price returns (no dividends); stop checked on daily closes (paper: "at any point in a month" — intraday breach unobservable); proceeds earn 0 (paper silent; Han et al. 2016 use T-bills); $5 price filter; no transaction costs.

## Validation

Paper (LSEG, Jan 1992–Jul 2022): Taiwan SL WML +2.8%/mo (t=11.29), Sharpe 0.591, 3-factor alpha +3.0%/mo (t=11.19) vs conventional +0.3%/mo (t=0.94); China +3.2%, Indonesia +5.2%, Malaysia +3.6%, Korea +5.3%/mo; avg of 10 largest crashes -6.8% vs -19.3% conventional; 20% threshold +2.0%/mo, 30% +1.2%/mo (Taiwan).

Ours (S&P 500 PIT, Mar 2016–Oct 2026, N=128) — HONEST NEGATIVE:

| Mode | Ours | Paper (Taiwan) |
|---|---|---|
| sl15_ew | -0.10%/mo (t=-0.24), CAGR -2.52%, Sharpe -0.074, MaxDD -47.39% | +2.8%/mo (t=11.29), SR 0.591 |
| sl10_ew | -0.12%/mo (t=-0.32), CAGR -2.62%, Sharpe -0.097, MaxDD -44.41% | — (Han et al. variant) |
| sl20_ew | -0.04%/mo (t=-0.08), CAGR -1.84%, Sharpe -0.025, MaxDD -45.99% | +2.0%/mo (t=7.81), SR 0.409 |
| sl30_ew | -0.05%/mo (t=-0.11), CAGR -2.01%, Sharpe -0.032, MaxDD -46.65% | +1.2%/mo (t=4.33), SR 0.226 |
| conv_ew (control) | +0.09%/mo (t=+0.21), CAGR -0.36%, Sharpe 0.064, MaxDD -37.43% | +0.3%/mo (t=0.94), SR 0.049 |
| sl15_vw | -0.09%/mo (t=-0.18), CAGR -2.83%, Sharpe -0.054, MaxDD -48.94% | — |

Every stop threshold earns LESS than the no-stop control on US large caps, and deepens MaxDD. Trigger rates (15%: 6.49% winners / 13.42% losers) are in the paper's ballpark (9.72% / 10.61%), so the mechanics fire correctly — the difference is the market, not a bug. Mar 2020 hand-check: 90.3% of winners tripped the stop; stopped WML +11.81% vs +15.87% unstopped. Verdict: HONEST NEGATIVE — do not promote.

## Distinction from Han et al. (2016)

Same 15% stop idea on US CRSP 1926–2013 (deciles; worst monthly loss -49.79% -> -17.43% EW). This paper's contribution is the Asian-markets test where conventional momentum is ABSENT, plus the head-to-head win over vol-scaled / rank / sign variants. No Han-2016 build exists in the library.
