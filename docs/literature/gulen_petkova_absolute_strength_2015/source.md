# Source: Gulen & Petkova, "Absolute Strength: Exploring Momentum in Stock Returns"

- Authors: Huseyin Gulen (Krannert School of Management, Purdue University) & Ralitsa Petkova (Weatherhead School of Management, Case Western Reserve University).
- SSRN abstract: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2638004 (abstract 2638004, first posted Aug 2015).
- Version read for the build: July 2018 draft, 73 pp. (retrieved full text, see below).
- Build: `research/sandbox/sandbox_strategy_absmom.py` — LABELED SHORT-HISTORY VARIANT, verdict MIXED. Spec: `docs/specs/absmom.md`. CI test: `tests/test_absmom.py`.

## Retrieval status (2026-10-28) — NO PDF IN THIS FOLDER

The SSRN PDF itself could NOT be downloaded from this environment, after three genuine attempts:

1. Cookie-jar trick (seed jar from the abstract page, then `Delivery.cfm?abstractid=2638004&mirid=1`): the endpoint now returns HTTP 302 redirecting to the abstract page itself (verified from response headers, 2026-10-28). The `Delivery.cfm/<id>.pdf` form returns HTTP 404.
2. Only other indexed full-text mirror (assets.super.so PDF, crawled 2026-06-26): the URL returns S3 `AccessDenied` (signed URL expired) to curl with browser headers and referer.
3. Web search for other mirrors of abstract 2638004 found no further PDF copy.

What WAS retrieved and verified: the full text of the July 2018 draft via the search index's extracted-text copy of that same mirror PDF (3,267 lines, fetched 2026-10-28). All methodology and numbers in the build were verified against that text — see `paper-extract.md` for the key passages (abstract, §2.1 construction, §2.3 KS-D, §2.4 implementation, §2.5 min-30 rule, §2.6 crashes, Tables 1–3, Fig. 5). A local copy of the SSRN abstract page is saved here as `ssrn-abstract-page.html`.

**Gap owed:** a logged-in SSRN download (or the authors' sites) can replace `paper-extract.md` with the real PDF. Until then, do not claim the PDF is on file.

## Claims ledger (verified against the July 2018 text; see paper-extract.md for passages)

| Claim | Value | Paper location |
|---|---|---|
| AbsMom raw return, 1965-2016 | +2.27%/mo (t 8.58), vol 6.61%/mo | Table 1, Panel A |
| AbsMom FF3 alpha, 1965-2016 | +2.50%/mo (t 9.37) | Table 1, Panel A |
| AbsMom monthly Sharpe, 1965-2016 | 0.34; market beta −0.20 | Table 1, Panel A |
| AbsMom raw / alpha / Sharpe, 2000-2016 | +1.69%/mo (t 2.86) / +1.86% (t 3.23) / 0.20; beta −0.59 | Table 1, Panel B |
| Breakpoints avg, 1965-2016 | winner +63.80%, loser −43.12% | Table 1, Panel A |
| Breakpoints avg, 2000-2016 | winner +67.11%, loser −48.34% | Table 1, Panel B |
| $1 (1965) → end 2016 | AbsMom $317,194 vs RelMom $5,853 | §2.5 / Fig. 5 |
| RelMom raw / Sharpe, 1965-2016 | +1.79%/mo / 0.21 | Table 2, Panel A |
| RelMom raw / Sharpe, 2000-2016 | +0.69%/mo (t 0.88) / 0.06 | Table 2, Panel B |
| Min-30 rule (Table A1) | avoids 45% of RelMom crash months (< −20%), Sharpe 0.32; min 10→100: crashes avoided 32%→73%, Sharpe 0.30→0.32 | §2.5, fn 20-21 |
| KS-D gate | top quintile of D → 1-mo T-bill | §2.3–§2.4, Table 1 caption |
| Feb 2009 leg counts | 27 winners vs 1,625 losers | §2.3, Fig. 3A |
| Feb 2004 leg counts | 23 losers vs 1,656 winners | §2.3, Fig. 3B |
| Worst RelMom months | 1932-08 −77.67%, 1932-07 −59.66%, 2001-01 −48.71%, 2009-04 −45.71%, 2009-03 −40.45% (AbsMom +0.03/+0.03/−39.02/+0.01/+0.02%) | Table 3 |
| German replication | mean 2.17%/mo, 3-factor alpha 1.79% (t 3.51), monthly Sharpe 0.20 | Build brief (NOT re-verified against the July 2018 text — its Table 13 covers UK / continental Europe / Japan / Canada with no standalone Germany table) |

## Notes / discrepancies found while reading

- Two appendix table captions (Tables A2/A3 in the July 2018 text) state the KS-D gate inverted ("buys absolute winners and sells absolute losers whenever the KS-D distance D is large and holds the riskfree asset otherwise"). The main text (§2.4, Table 1 caption, §2.6, Fig. 4) is unambiguous the other way — hold T-bills when D is in its highest quintile — and that is what the build implements. Treat the appendix captions as typos.
- The paper's §2.5 text presents the min-30 rule as the practical implementation ("to implement AbsMom, we require that both portfolios have at least 30 firms"), while Table 1's headline AbsMom uses the KS-D gate and Table A1 reports the min-30 version. The build ships both as separate modes (`absmom` = KS-D gate, `absmom_min30` = min-30 rule) per the build brief.
- KS-D historical pool (§2.3) is ALL previous 11-month returns; breakpoint pools (§2.1) are same-calendar-month only. Different pools — both implemented as written.
