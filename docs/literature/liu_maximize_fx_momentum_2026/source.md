# Source: Liu (2026), "How to Maximize Momentum Returns in Foreign Exchange Markets?"

- **Paper:** Yi Liu, "How to maximize momentum returns in foreign exchange
  Markets?", *Journal of International Money and Finance* 164(C), 2026,
  article 103566. DOI: 10.1016/j.jimonfin.2026.103566.
  PII: S0261560626000513. Author affiliation (OpenAlex/Crossref):
  Southwestern University of Finance and Economics, Chengdu, China.
- **Working-paper version:** SSRN 5321067, posted 26 Jun 2025, 45 pages.
  DOI: 10.2139/ssrn.5321067. Keywords (SSRN): "Carry trade, currency
  momentum, return reversals, market recessions."
- **Full text:** OBTAINED 2026-10-24 — uploaded SSRN PDF, verified
  complete (pdfinfo: 45 pages, 436,596 bytes; pdftotext extracts
  all 45 pages including Tables 1–9 and Internet Appendix Tables
  A1–A3), saved as `ssrn-5321067.pdf` in this folder. Gate items
  below are RESOLVED from the full text; see "Extraction
  (2026-10-24)" at the end. Build: sandbox
  `research/sandbox/sandbox_strategy_liumaxfxmom.py`, spec
  `docs/specs/liumaxfxmom.md` (both UNCOMMITTED at build time,
  for parent batch-commit).
- **URLs:**
  - https://doi.org/10.1016/j.jimonfin.2026.103566 (publisher)
  - https://www.sciencedirect.com/science/article/pii/S0261560626000513
    (ScienceDirect; HTTP 403 / Cloudflare block to programmatic fetch,
    paywalled)
  - http://ideas.repec.org/a/eee/jimfin/v164y2026ics0261560626000513.html
    (RePEc listing, published abstract; "access to this document is
    restricted", publisher-only download, no alternate version listed)
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5321067
    (SSRN abstract page — captured 2026-10-22, saved as
    `docs/literature/liu_maximize_fx_momentum_2026_abstract.html`;
    45 pages, posted 26 Jun 2025, Downloads 492 / Abstract Views 2,258
    at capture)

## Published abstract (verbatim, RePEc / JIMF)

> This paper examines momentum and reversal patterns in forex markets
> using data from 42 countries. First, robust momentum effects exist in
> currency returns over six-month holding periods, and these are
> systematically followed by return reversals in subsequent months.
> More importantly, these momentum and reversal effects originate from
> distinct subsets of currencies, suggesting momentum and reversal
> should not be viewed as sequential phases in the lifecycle of the
> same currency pairs. Next, this paper shows that double-sorting
> currencies based on skewness or kurtosis allow investors to construct
> momentum portfolios that improve returns compared to conventional
> momentum strategies. In contrast, volatility-based sorting approaches
> fail to deliver similar performance enhancements. Furthermore,
> double-sorted strategies based on skewness or kurtosis show
> consistent performance during recessions, with robust improvement no
> matter when investors form their portfolios. These findings have
> important implications for both asset pricing theory and forex market
> practice. The results challenge simple risk-based explanations for
> currency momentum and offer a concrete approach to improve trading
> performance.

## SSRN working-paper abstract (verbatim, SSRN 5321067, captured 2026-10-22)

> This paper examines momentum and reversal patterns in currency carry
> trades using data from 42 countries. First, we document robust
> momentum effects in currency returns over six-month holding periods,
> consistent with prior literature, but find these are systematically
> followed by return reversals in subsequent months. More importantly,
> we demonstrate that these momentum and reversal effects originate
> from distinct subsets of currencies, suggesting momentum and reversal
> should not be viewed as sequential phases in the lifecycle of the
> same currency pairs. Next, we show that double-sorting currencies
> based on skewness and kurtosis allows investors to construct momentum
> portfolios that improve risk-adjusted returns compared to
> conventional momentum strategies while substantially reducing
> subsequent reversal effects. In contrast, we find that
> volatility-based sorting approaches fail to deliver similar
> performance enhancements. However, momentum strategies show
> inconsistent performance during recessions, with no improvement from
> strategy adjustments, suggesting that the breakdown of momentum
> patterns during crises may reflect more fundamental changes in market
> dynamics rather than measurement or implementation issues. These
> findings have important implications for both asset pricing theory
> and currency market practice. The results challenge simple
> risk-based explanations for currency momentum, while supporting the
> growing literature on investor behavior and limits to arbitrage in
> foreign exchange markets. For practitioners, our enhanced momentum
> strategy offers a concrete approach to improve trading performance,
> while our recession analysis provides important caveats about
> strategy limitations during market stress periods.

**Version discrepancy (flagged, not resolved):** the SSRN (Jun 2025)
abstract says recession performance is *inconsistent, with no
improvement from strategy adjustments*; the published JIMF abstract
says the double-sorted strategies show *consistent performance during
recessions, with robust improvement no matter when investors form
their portfolios*. The published version supersedes, but the reversal
of this claim between versions is a reason to read the full text —
not a summary — before building.

## Secondary digests (no numbers, no grid)

- QuantSeeker Weekly Research Recap (captured in the 2026-10-22 sweep):
  "Standard long-short FX momentum strategies have weakened
  considerably over the past 10–15 years. This paper proposes an
  improvement: Double sort currencies by past 6-month returns and then
  by skewness and kurtosis. The approach enhances performance and
  reduces downside risks by avoiding currencies prone to reversals."
- QuantSeeker "Popular Investing Research in 2025": "Enhances FX
  momentum by double-sorting currencies on six-month returns and
  higher-moment risks. Avoiding skewed, crash-prone currencies improves
  returns and reduces downside risk versus standard momentum
  strategies."
- Neither digest gives a return, Sharpe, sort grid, sample period, or
  weighting scheme.

## Access attempts (2026-10-22)

1. **ScienceDirect** (PII S0261560626000513): HTTP 403, Cloudflare
   block page to programmatic fetch; article is paywalled.
2. **Elsevier API** (api.elsevier.com, article PII): Cloudflare block
   ("You are unable to access elsevier.com"). Crossref metadata lists
   only text-and-data-mining licences — no full-text link.
3. **RePEc / IDEAS:** abstract only; "Download full text from
   publisher — access to this document is restricted"; no "different
   version" listed other than the published article.
4. **SSRN 5321067** (the green-OA version per OpenAlex + Unpaywall,
   `oa_status: green`, `url_for_pdf: null`): abstract page loads
   (captured, saved). The PDF itself does **not**: the page's
   Delivery.cfm link
   (`Delivery.cfm/133f9cf7-…-MECA.pdf?abstractid=5321067&mirid=1`)
   stalls with 0 bytes received for >180 s in a same-session
   (cookie + referer) curl; a bare HEAD on it 302-redirects back to
   the abstract page; `deliverypdf.ssrn.com/delivery.php` returns an
   empty reply. This is the repo's documented SSRN anonymous-delivery
   pattern — the PDF needs a logged-in/manual browser download.
5. **OpenAlex / Unpaywall / Semantic Scholar:** all point to SSRN
   5321067 as the *only* OA location; OpenAlex `has_fulltext: false`;
   Semantic Scholar lists the same SSRN DOI as its open-access PDF
   URL (a landing page, not a PDF).
6. **CORE:** search API error / no copy found.
7. **Author / university repository:** web searches for an author
   homepage or a Southwestern University of Finance and Economics
   repository copy found none hosting this paper. SSRN lists the
   author with "affiliation not provided to SSRN".
8. **ResearchGate / other mirrors / search-indexed full text:**
   searched by title, DOI, PII and SSRN id — no mirror and no
   indexed full text found (contrast Fan et al. 2026 in the same
   journal, whose Hull repository text *was* search-indexed).

## Exact missing items (the gate)

(a) **Headline numbers** — none accessible anywhere: no mean/annualised
    return, Sharpe, t-stat or drawdown for conventional 6-month
    momentum vs the skewness-double-sorted vs the kurtosis-double-
    sorted portfolios (nor for the failed volatility sort).
(b) **The exact sort grid** — none accessible:
    - number of momentum groups × moment groups (terciles? quintiles?
      other?), and whether the double sort is sequential (within
      momentum groups) or independent;
    - which moment bucket is bought / avoided, and the sign convention
      (e.g. long low-skewness winners, drop high-kurtosis winners —
      the abstracts say only "based on skewness or kurtosis");
    - the estimation window and return frequency for skewness /
      kurtosis (daily or monthly returns, over the 6-month formation
      window or a longer window);
    - weighting (equal- vs value-weighted), long/short construction,
      and whether the 6-month holding uses overlapping portfolios with
      monthly rebalancing or a single 6-month hold;
    - sample period, and whether returns are spot, forward, or excess
      returns; the list of the 42 currencies / countries.
(c) **Universe/data detail beyond "42 countries"** — none accessible.

## Gate verdict (2026-10-22)

**BLOCKED at the gate — do not build, do not guess the grid.**
Per the B2 dossier entry (research sweep 2026-10-22, lane academic):
"if the grid (terciles/quintiles, weighting) is not in the text, this
drops to WATCHLIST." No sandbox file was created. Retry path: a manual
(logged-in) SSRN download of abstract 5321067, or a ScienceDirect
institutional copy; the PDF, if obtained, goes to `docs/literature/`
and this file's missing-items list is the extraction checklist.
Dossier: `~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/research_2026-10-22_lane_academic.md`
(entry B2).

## Extraction (2026-10-24, from the SSRN full text — gate RESOLVED)

**Validated against: the SSRN version (preprint, Jun 2025).** The
published JIMF abstract's recession claim (double sorts "consistent
during recessions, robust improvement") CONTRADICTS the SSRN text
(§4, Tables 8–9: inconsistent; 2001 strong, 2007–09 ~zero, 2020
negative; double sorts "do not consistently outperform" in
recessions). This build validates ONLY the SSRN version; the
published claim was not verified and must not be cited from this
build. The discrepancy is also recorded in the sandbox file's
SOURCE block and in `docs/specs/liumaxfxmom.md`.

Checklist resolution (every gate item (a)–(c) answered from the text):
- (a) Headline numbers: Table 2 baseline MOM (6m formation, h=6):
  +0.134%/mo, t = 2.985 (NW), printed "Sharpe" 2.111. Table 5 double
  sorts, months 1–6 / 7–12: ivol +0.147** (2.601) / −0.038; skewness
  +0.188*** (3.148) / +0.012; kurtosis +0.195*** (2.999) / +0.034;
  realized vol +0.147** (2.264) / +0.063. Table 2 h-grid: h=1 +0.115,
  h=3 +0.094, h=12 +0.062**, h=18 +0.020, h=24 −0.015. Formation p=1
  and p=12 insignificant; p=3 weaker than p=6 (App. A1–A3).
- (b) Sort grid: TERTILES on past-6m excess returns (T1 losers,
  T3 winners), equal-weighted, monthly rebalance, MOM = T3 − T1.
  Double sort is SEQUENTIAL within winner/loser groups, MEDIAN
  split (Low bottom half / High top half); traded portfolio =
  Winner_High − Loser_Low (text p. 15–16 + all Table 5/8/9 captions
  agree). Characteristics from DAILY excess returns; realized vol
  = sqrt of sum of squared daily rx over the past month (Eq. 4
  prose; printed equation omits the sqrt — ranking-identical).
  Ivol = std of FF3-model residuals on daily rx. 6-month holding
  uses fixed legs with monthly rebalancing of cohorts. NO costs
  stated anywhere (gross throughout).
- (c) Universe/data: 42 countries vs USD, Jan 2000–Dec 2024,
  Bloomberg spot + 1m forward + rates, end-of-month; full 42-country
  list in the spec (§1). Sample: excess return rx = f_{t−1} − s_t.
- One genuine gap REMAINS (labeled, not guessed): the text prints a
  window ONLY for realized vol ("past month"); skew/kurt/ivol
  windows are unstated beyond "daily excess returns". Primary
  build uses past-calendar-month daily for all four (parallel
  reading); 126-trading-day sensitivity modes test the alternative.
- Sharpe-convention finding (verified arithmetically): the paper's
  printed "Sharp Ratio" = 12 × mean/std, NOT √12 × mean/std
  (Table 2 h=6: 12 × 0.134/0.759 = 2.118 ≈ 2.111). Conventional
  annualized Sharpe = printed / √12 (baseline 0.61, skew 0.65,
  kurt 0.62).
- Table 5 Panel D printed Sharpe row (0.468 / 0.210) does NOT match
  12 × mean/std for the vol columns (would be 1.62 / 0.72) and is
  treated as garbled/misaligned in extraction; not used for
  validation (means and t-stats are used).

**Build verdict (2026-10-24): PARTIAL / LABELED RECONSTRUCTION.**
10 G10 currencies, CIP forward proxy, gross. Paper-style months 1–6:
baseline +0.055 (paper +0.134), skew +0.081 (paper +0.188), kurt
+0.049 (paper +0.195), vol +0.075 (paper +0.147), ivol +0.036 (paper
+0.147); months 7–12 all negative (−0.073 to −0.115) vs paper's
near-zero skew/kurt. Claim checks 4/6; kurtosis fails both windows;
no ours t-stat exceeds 1.1. Full table in the sandbox file's WHERE
TO FIND RESULTS and in `docs/specs/liumaxfxmom.md` §7.
