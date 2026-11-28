# Quantpedia — Post-Earnings Announcement Effect — source record

- **Page:** https://quantpedia.com/strategies/post-earnings-announcement-effect
- **Title:** "Post-Earnings Announcement Effect"
- **Author:** Quantpedia (The Encyclopedia of Quantitative Trading Strategies)
- **Captured:** 2026-11-21 (page crawled 2026-11-21 07:14 UTC)
- **Strategy file:** strategy_pead.py (root; promoted PR #221)

## What the page claims

- PEAD is the tendency for a stock's cumulative abnormal returns to drift for several weeks (even several months) following a positive earnings announcement; academically well-documented, first discovered by Ball and Brown (1968).
- The strategy presented uses two factors: **EAR** (Earnings Announcement Return — the 3-day abnormal return centred on the announcement date, in excess of a portfolio of firms with similar risk exposures) and **SUE** (Standardized Unexpected Earnings — the earnings surprise, actual minus expected under a seasonal random-walk model with drift, divided by the standard deviation of earnings surprises).
- Universe: all NYSE/AMEX/NASDAQ stocks except financial and utility firms and stocks priced under $5. Stocks are sorted into quintiles on EAR and SUE; go long the intersection of top SUE and EAR quintiles, short the intersection of the bottom quintiles, entered the second day after the announcement, held one quarter (60 working days), rebalanced quarterly, equally weighted.
- **Source-paper performance (Brandt, Kishore, Santa-Clara & Venkatachalam, "Earnings Announcements are Full of Surprises"; backtest 1987–2004):** ~15% per annum, calculated as the annualised (geometric) 60-day return (2.97% − (−0.58%)) for the long-short portfolio from Table 7. Maximum drawdown −11.2% (not stated how measured); Sharpe ratio not reported; volatility not reported.
- Quantpedia's edit: they use a **long-only** implementation, "as research papers show that most of the return of this effect comes from the long side".
- Sensitivity tests (Section 4.4 of the source paper): EAR remains profitable within momentum quintiles; restricting to the 1,000 largest CRSP firms reduces but does not eliminate profitability; using I/B/E/S consensus forecasts to construct SUE leaves the qualitative results unchanged. EAR is not subsumed by momentum, persists among large caps, and is not driven by misspecified earnings expectations.
- Caution: the main performance contributors are **small-capitalization stocks**; caution is recommended during implementation.

## Relationship to our build

- Our strategy file cites **Bernard & Thomas (1989, JAE)** as the PEAD origin paper, not Brandt et al. (2008). The Quantpedia page presents the Brandt et al. variant (EAR + SUE intersection, 60-day hold) — related, not the same paper. Our build uses Bernard & Thomas SUE-decile framing with the seasonal random-walk SUE proxy and a monthly overlapping-cohort implementation.
- The Quantpedia page is the saved **public secondary source** for the anomaly's rules. The Bernard & Thomas (1989, JAE) PDF itself is paywalled and is **NOT saved** — that remains a literature gap (his call if he can supply the paper).

## Files

- `source.md` — this record.
- `paper-page.md` — text copy of the Quantpedia page as captured 2026-11-21 (main body; the page continues with further related-paper abstracts beyond the copied section).
- No `paper-page.pdf` — no headless PDF tool available (same caveat as other web-sourced entries).
