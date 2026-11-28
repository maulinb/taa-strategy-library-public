# The Intramonth Momentum Cycle — source record

- **Paper page:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6426026
- **Authors:** Daniel Nathan, Matti Suominen, Joni Tasa
- **SSRN ID:** 6426026; 58 pages. Posted 23 Mar 2026, last revised 4 Jun 2026; date written 16 Mar 2026.
- **Captured:** 2026-10-18 (abstract page text; SSRN PDF download is gated behind their download-code flow — no direct PDF link obtainable via text fetch)
- **Award:** 2nd place, Quantpedia Awards 2026

## What the abstract claims

- U.S. equity momentum returns concentrate in six trading days each month, ending four trading days before month-end (PreTOM: T−9..T−4 vs last trading day T).
- Over 1980–2025, $1 in value-weighted Winners-Minus-Losers grows to $18.78 in these six days, vs $2.37 otherwise. 77% of momentum's cumulative return earned in 6 days (~29% of trading days).
- Driven by bottom-decile losers underperforming the market; winners show no comparable concentration. Same loser-driven pattern in 19 developed markets.
- Mechanism: month-end "dash for cash" — institutions sell "dispensable" loser stocks (embedded tax losses, low foregone dividend income, salient underperformance) to raise settled cash.
- Settlement-cycle reforms validate timing: U.S. T+2→T+1 (May 2024) and synchronized European T+3→T+2 each move loser-selling pressure one trading day closer to month-end.
- A dispensability measure predicts the concentration better than past returns themselves; sorting on it gives a larger six-day premium.
- Momentum crashes concentrate at month-start, not during PreTOM.

## Secondary summaries captured

- Alpha Architect (2026-07-13): https://alphaarchitect.com/momentum-cycle/ — confirms: losers −7.2bp/day extra in window; effect strongest among liquid institutional stocks; Carhart past-loser fund underperformance realized largely in PreTOM window; crashes at month-start.
- AlphaMaven: https://alpha-maven.com/story/managed-futures/the-intramonth-momentum-cycle
- Quantpedia sectoral extension: https://quantpedia.com/sectoral-intramonth-momentum-cycle/

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_pretom.py (modes pretom_wml, pretom_wml_fullmonth)
- Validation (2016-02→2026-09, S&P 500 PIT, equal-weight legs, price-only): QUALITATIVE REPLICATION — WML averages +3.9bp/day on PreTOM days (n=768) vs −0.3bp/day otherwise (n=1913); PreTOM leg +23% gross while rest-of-month leg −30%. Quantitative $18.78/$2.37 ratio not replicable on this window (momentum cumulatively negative 2016–2026; equal-weight/price-only/S&P-only deviations). Net of 0.1%/trade the gated mode is −2.86% CAGR (turnover drag ~4.9%/yr vs ~1.9%/yr gross edge).

## Note on paper-page.pdf

Convention calls for a full-page PDF snapshot of the source page; not captured here — no live-browser access in this session to render one. The abstract text is preserved verbatim in paper-page.md.
