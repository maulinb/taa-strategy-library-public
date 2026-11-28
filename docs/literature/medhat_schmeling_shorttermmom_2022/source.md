# Short-term Momentum — Medhat & Schmeling (2022)

- Authors: Mamdouh Medhat & Maik Schmeling (2022), Review of Financial Studies 35(3), 1480–1526, DOI 10.1093/rfs/hhab055. Working paper: CEPR DP 15857 (2021).
- Full text paywalled (OUP) — NO PDF obtained 2026-10-24. Design and headlines verified from the RePEc abstract, the Alpha Architect summary (restating the +1.37% / −1.41% spreads with t-stats), and the paper's Internet Appendix excerpt (Table IA.5: conditional decile sorts, NYSE breakpoints, first on prior-month return then on turnover; value-weighted; monthly rebalanced; Jul 1963–Dec 2018).
- Design (verified): double sort on previous month's return × share turnover (monthly volume / shares outstanding); high-turnover stocks exhibit short-term momentum, low-turnover stocks exhibit short-term reversal; strongest among large, liquid, well-covered stocks; survives transaction costs.

## What was implemented

- Turnover = monthly share volume / latest PIT quarterly shares outstanding. Conditional decile×decile double sort (full-cross-section breakpoints, labeled deviation from NYSE breakpoints); W−L within turnover deciles; 1-month hold; EW and VW; high-turnover momentum arm, low-turnover reversal arm (both orientations), combined both-arms, unconditional W−L reference.

## Deviations (labeled reconstruction, not a CRSP replication)

- Universe S&P 500 PIT incl. financials (paper: CRSP ex-financials); price returns; window 2015–2026; shares are quarterly PIT step-function values (paper: monthly CRSP shares); full-cross-section breakpoints; no transaction costs (paper gross in the readable summaries).

## Validation (2026-10-24, S&P 500 PIT, N=140 months)

MIXED — momentum arm replicates in sign; reversal arm FAILS:

| Mode | Ours | Paper (VW) |
|---|---|---|
| hi_wl_ew / hi_wl_vw | +0.81% / +0.80%/mo (t=0.84/0.73) | +1.37%/mo (t=4.74) |
| lo_wl_ew | +0.37%/mo (t=0.75) | −1.41%/mo (t=7.13) — WRONG SIGN |
| both_ew | +0.59%/mo (t=1.26) | — |

Thin-cell caveat: within-cell return-decile legs hold only ~5 stocks (paper's CRSP cells ~40), inflating arm volatility (MaxDD −68% to −73% single arms; both_ew −33.84%).
