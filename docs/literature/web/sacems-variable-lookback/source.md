# Source: CXO Advisory — SACEMS with Inverse VIX-based Lookback Intervals Update

- **URL:** https://www.cxoadvisory.com/volatility-effects/sacems-with-inverse-vix-based-lookback-intervals/
- **Author:** Steve LeCompte | **Date:** September 11, 2026
- **Posted in:** Strategic Allocation, Volatility Effects
- **Capture date:** 2026-10-27 (page HTML fetched via curl, rendered to
  page.pdf with LibreOffice headless; free text verified by direct read
  of the live page the same day)
- **Type:** Practitioner web update (CXO Advisory research article). NOT a paper.
- **Paywall status:** the mapping is in the FREE text; the results table
  ("we find that: ...") is behind the subscription wall ($17.99/month).
  No published results numbers for the variable lookback are available
  in the free text.

## What it is

CXO's update replacing SACEMS's fixed lookback with a VIX-based variable
lookback, motivated as a cure for data-snooping bias in lookback
selection: investor memory (and hence the effective momentum lookback)
is long when VIX is low (complacency) and short when VIX is high
(panic), so the inverse of VIX indicates the aggregate current lookback
interval.

## Claims (free text, verbatim — see page.md / page.pdf)

- "Setting a range for VIX using monthly historical closes from January
  1990 through December 2006, before the sample period used for most
  tests of the Simple Asset Class ETF Momentum Strategy (SACEMS)."
- "Applying buffer factors to the bottom (0.9) and top (1.1) of this
  actual inverse VIX range to recognize that it could break above or
  below the historical range in the future."
- "Segmenting the buffer-extended inverse VIX range into 12 equal
  increments and mapping these increments by rounding into momentum
  lookback intervals of 1 month (lowest segment) to 12 months (highest
  segment)."
- "Use these increments to translate each future end-of-month inverse
  VIX level into a SACEMS lookback interval for that month."
- Tested on Top 1, EW Top 2 and EW Top 3; statistics are CAGR, MaxDD
  (monthly measurements), annual returns and Sharpe (risk-free =
  average monthly yield on 3-month T-bills during the year).
- "Using monthly levels of VIX since inception in January 1990 and
  monthly dividend-adjusted prices of SACEMS assets since February 2006
  (initial availability of a commodities ETF), all through August 2026,
  we find that:" — the findings themselves are PAYWALLED. No numbers
  are stated in the free text.

## Companion note (Sep 14, 2026)

"Making SACEMS with Variable Lookback Interval the Tracked Baseline"
(CXO Advisory, September 14, 2026): "Having iteratively compared the
Simple Asset Class ETF Momentum Strategy (SACEMS) with a fixed lookback
interval to SACEMS with a VIX-based variable lookback interval over
several years, we are dropping the former and adopting the latter as
the tracked baseline. We are making one other change to eliminate a
legacy data workaround." The nature of that second change is paywalled
(only the teaser is in the free text) and is NOT implemented in the
sandbox build (assumption B5 in the strategy file). The Sep 14
article's own page was not separately captured; its free-text teaser
is recorded here.

## What was built from this

- `research/sandbox/sandbox_strategy_sacems_varlb.py` — LABELED
  RECONSTRUCTION: same 9-asset universe / Top 1-2-3 as
  `strategy_sacems.py`, lookback variable 1–12m per the mapping above.
  Segment endpoints are COMPUTED from VIX data (Yahoo ^VIX month-end
  closes Jan 1990–Dec 2006), not published by CXO.
- `docs/specs/sacems_varlb.md` — builder-grade spec (all three modes).
- Verdict: MIXED — variable lookback vs fixed-4m on our own data,
  aligned Feb 2007–Sep 2026: Top 1 −0.34pp CAGR (worse on all three
  metrics), Top 2 −1.50pp, Top 3 +0.76pp. Cannot be VERIFIED (no
  published table).

## Files in this folder

- `source.md` — this file (URL, capture date, claims).
- `page.html` — raw HTML of the Sep 11, 2026 article as fetched
  2026-10-27 (includes site navigation; the article free text is the
  substantive content).
- `page.pdf` — full-page PDF rendered from page.html (LibreOffice
  headless); text verified to contain the mapping bullets above.
- `page.md` — plain-text transcription of the article's free text
  (everything above the subscription wall), as read from the live page
  2026-10-27.
