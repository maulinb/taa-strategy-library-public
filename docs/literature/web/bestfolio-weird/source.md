# Weird Portfolio (Value Stock Geek) — source record

- **Strategy page:** https://bestfolio.app/strategies/weird-portfolio
- **Title:** "Weird Portfolio Strategy by Value Stock Geek"
- **Origin:** Value Stock Geek, lazy portfolio; original publication 2020-07-24
  (results after that date are out-of-sample for the original research)
- **Captured:** 2026-10-27 (page text; Signals tab NOT retrievable — see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October",
  https://bestfolio.app/blog/seven-new-strategies-november-2026 (published 2026-10-26).

## Rules + claims (verbatim from the retrieved page)

- Fixed allocation, rebalanced annually.
- Default (author's funds): 20% IJS, 20% SCZ, 10% VNQ, 10% VNQI, 20% TLT, 20% GLDM.
- Five-fund version: 20% each in IJS, SCZ, VNQ, TLT and GLDM.
- Published numbers (default, 6 funds): 10.8% CAGR / 0.59 Sharpe / −36.0% worst drawdown
  from 1973 (full backtest 10.80% CAGR, −35.96% MaxDD, 22424.89% cumulative,
  1973-12-31 → 2026-10-26, 13,447 daily NAV observations; worst fall March 2009).
- Sharpe is measured above cash (T-bills), per the batch post.
- Description: "Factor-tilted risk-parity: 40% small-cap (US+intl), 20% REITs,
  20% long bonds, 20% gold. Avoids large-cap entirely."
- Backtests are net of a modeled one-way transaction cost (10 bps, scaled up to 3x
  under stress); taxes, fund-expense drift, or market impact are not modeled.
- Published result: Engine drift-until-flip-v1, data version 009014f0, published 2026-10-26.

## Stand-ins used by BestFolio before each fund's inception

- IJS: DFSVX before Jul 28, 2000
- TLT: VUSTX before Jul 26, 2002
- VNQ: VGSIX / FRESX before Sep 29, 2004
- SCZ: EFA x1.1 before Dec 12, 2007
- VNQI: RWX before Nov 1, 2010
- (GLDM has no stand-in listed; the 1973 start predates every fund, so the early
  decades are simulated histories, not fund returns.)

## Retrieval note (2026-10-27)

The page's Signals tab is JS-rendered and was NOT retrievable in this session.
No full-page PDF could be produced from this environment (no live browser /
headless Chromium / wkhtmltopdf / weasyprint available to this worker), so
`paper-page.pdf` is ABSENT from this folder — recorded here plainly per the
web-source rule, not faked. The retrieved page text is saved in `page-text.md`
in this folder.

The published −36.0% MaxDD is a March 2009 event and the 1973 start is
unreproducible on any window starting after the funds' launches; the repo's
ETF-only price panel starts at GLDM inception (2018-06-26). Repo verification
on that window: 6-fund default 7.11% CAGR / 0.697 Sharpe (runner convention,
Sharpe = CAGR/vol) / −26.35% MaxDD, 2018-06-26 → 2026-10-26; 5-fund version
7.73% / 0.738 / −25.82% over the same window. See lazy_portfolios.py entries
'Weird Portfolio (Value Stock Geek)' and 'Weird Portfolio Five-Fund Variation
(Value Stock Geek)'.
