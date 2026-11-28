# Pre-Announcement Drift for BoE, BoJ, SNB: Do Markets Move Before the Word Is Out?

- **URL:** https://quantpedia.com/pre-announcement-drift-for-boe-boj-snb-do-markets-move-before-the-word-is-out/
- **Author:** Cyril Dujava / Quantpedia
- **Published:** 5 June 2025 (per Quantpedia's FOMC tag page and the
  "Quantpedia in May 2025" recap, both read 2026-10-22)
- **Captured:** 2026-10-22
- **PDF:** none — `paper-page.pdf` NOT producible. The direct page fetch
  timed out twice on 2026-10-22 (infrastructure RECV_TIMEOUT, the same
  failure the Oct 22 follow-up lane hit; not a paywall/denial). All text
  below was verified via the search-indexed full text of the page
  (multiple targeted snippet extractions, 2026-10-22). Verbatim extracts
  are in `page-copy.md` in this folder.
- **Used by:** nothing yet — BUILD BLOCKED at the verify gate (see
  "Gate outcome" below). Watchlist item 4b, lane dossier:
  `~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/research_2026-10-22_lane_followups.md`

## What the source claims (VERIFIED from the indexed full text)

- Instruments (Methods section, verbatim): average daily returns around
  rate-decision announcements are computed for **EWJ for Japan, EWL for
  Switzerland, EWU for England** (iShares MSCI country ETFs, USD-listed).
  A later section also examines Australia (EWA) and Canada (EWC), which
  show a NEGATIVE pre-announcement drift — opposite sign to the three
  target banks.
- Announcement-calendar sources (verbatim list in the post): Bank of
  Japan (history), Swiss National Bank, Bank of England, Reserve Bank
  of Australia, Bank of Canada — i.e., the official central-bank sites.
- Finding: a pre-announcement run-up with "significant performance
  during D-2 and D-1 days" is present for ALL THREE banks (BoE, BoJ,
  SNB); Switzerland and England additionally show a drift on the
  announcement day D0.
- Conclusion (verbatim, in `page-copy.md`): the **D-2 plus D-1 strategy
  "emerges as the superior pre-announcement trading framework for minor
  central banks relative to same-day (D0) executions"**; Bank of
  England strongest (higher volatility, intermittent drawdowns in
  systemic disturbances), Japan "balanced risk-return", Switzerland
  most consistent with a slightly lower return profile. The post claims
  statistical significance across all three monetary regimes.
- No underlying academic paper is named in the extracted text. The post
  is the third in a Quantpedia series (pre-FOMC drift; pre-ECB drift;
  this one). The academic antecedent for the family is Lucca & Moench
  (2015), already in the library as `strategy_prefomc.py`.

## What is NOT verified (the blockers)

1. **Sample period / window** — nowhere in the extractable text. The
   results appear to be presented as histograms (average return by day
   offset, D-3..D+3) — images, not text — so neither the sample years
   nor the per-day average-return values can be read from the indexed
   text.
2. **Published performance numbers** — no CAGR / Sharpe / MaxDD /
   per-event basis-point table was found in the indexed text. The only
   quantitative claims are the qualitative ordering (BoE > BoJ
   balanced > SNB consistent-but-lower) and "statistically
   significant". There is nothing numeric to validate a backtest
   against except the event-study means locked in the chart images.
3. **Sizing / portfolio construction** — never stated. The post is an
   event study; whether the "D-2 plus D-1 strategy" is 100% long per
   bank, equal-weighted across banks, or something else is not
   disclosed in the extractable text. No transaction-cost assumption
   was found either.
4. **Calendars (partial)** — the BoJ calendar IS fully sourced:
   the Bank of Japan's official "Past Monetary Policy Meetings" page
   (https://www.boj.or.jp/en/mopo/mpmsche_minu/past.htm) was read in
   full on 2026-10-22 and lists every MPM date 2010-2025 (announcement
   = last day of each meeting). The BoE and SNB have no equivalent
   single official list page reachable by text fetch (the BoE
   summary-and-minutes archive is script-rendered and returned no
   list; BoE MPC dates live in ~annual news-release PDFs — 2015-2019
   were verified from those releases during capture — and SNB
   assessment dates live in individual quarterly press releases /
   Quarterly Bulletin chronicles). Assembling complete, sourced
   BoE (monthly era 2010-2016 = 12/yr) and SNB (4/yr) calendars was
   not completed; per repo rules, dates were NOT approximated or
   invented.

## Gate outcome (2026-10-22)

**BLOCKED — do not build yet.** Instruments (EWJ/EWL/EWU) and the
D-2+D-1 holding window ARE verified, and the calendar sources are
named (official bank sites). But the decision gate requires
instruments + window + sizing + calendar to all be in hand: sizing is
undisclosed, the BoE/SNB calendars are not yet assembled from official
sources, and the post's sample window and published numbers are
chart-only. Building now would mean inventing the sizing, the sample,
and parts of two calendars — a fabrication, not a reconstruction.

**To unblock, any ONE of:**
- a successful full-page fetch of the post (live browser) revealing a
  strategy/performance section with sizing + sample + numbers, or
- Maulin accepting a labeled reconstruction on the prefomc template
  (100% long D-2+D-1, cash otherwise, per-bank + combined modes,
  sample = calendar availability) with validation limited to the
  qualitative claims (D-2/D-1 means > 0 and > D0; BoE strongest), plus
  a calendar-assembly pass over the official BoE news releases and
  SNB press releases.
