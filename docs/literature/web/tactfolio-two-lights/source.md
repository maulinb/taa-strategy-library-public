# Tactfolio — Two Lights (v3)

- **URL:** https://tactfolio.com/s/tactfolio/two-lights
- **Captured:** 2026-11-22 (page fetched live; full text in
  `page-text.md`; full-page PDF in `paper-page.pdf`, rendered
  from the page's public API content via headless Chromium —
  the page is a JavaScript app, so the PDF is a print of the
  page's own description, backtest table, and monthly returns
  as returned by its public API, not a live-browser screenshot;
  text verified complete (6 pages, 201 monthly returns, 4,221 sessions)
- **Author:** Tactfolio (@tactfolio)
- **Published:** v3 2026-11-11T14:32:03Z (v1/v2 same day;
  this version's live record starts 2026-11-11)

## The rule (exact, as published)

Two green lights for full speed. It holds 3x Nasdaq 100 (TQQQ)
when two lights are green: a calm market (Nasdaq 100 21-day
volatility below 28% a year) and chip leadership (the SMH/QQQ
price ratio above its 126-day average). With either light red
it steps down to 2x (QLD) while there has been no crash-sized
down day in the Nasdaq 100 (worse than two standard deviations
of the previous 63 sessions) in the last 21 sessions, and to
Treasury bills (BIL) after one.

1. **Calm light.** Nasdaq 100 21-day volatility below 28%/yr.
2. **Chip light.** SMH/QQQ price ratio above its 126-day
   average.
3. **Both green → TQQQ (3x).** Either red → QLD (2x), unless
   a crash-sized down day occurred in the last 21 sessions →
   BIL.
4. **Daily.** Signals and trades at the daily close.

## Published numbers (backtest Feb 2010 → Nov 2026)

- 46.7%/yr, worst drop −45%; since 2016: 55.5%/yr, worst
  −44.7%. SPY 14.3%/−34%, TQQQ 39.9%/−82%. $1 → ~$77 over
  10y vs $4 SPY, $24 TQQQ.
- Page backtest table (from its public API): total +61,118%,
  CAGR 46.61%, Vol 39.25%, MaxDD −44.71%, Sharpe 1.17;
  next-day-open reality check 43.45%/−48.00%; costs 20bps →
  40.09%/yr, 40bps → 31.83%/yr; current drawdown −13.88%.

## Author's own caveats (carried into the build)

- "It uses no interest-rate data, so a rate-driven bear market
  like 2022 can still hurt it."
- "It uses leverage, so it can lose a lot quickly."
- "The rules were chosen on the same history they are tested
  on, so the backtest flatters it."
- "Its live record starts on the date of this version."

## What is paywalled

The version's exact rules are Plus/Pro paywalled; only the
public summary above is visible. The replication is therefore
labeled, not exact — see the KNOWN DISCREPANCY (MaxDD) in
`strategy_twolights.py` (D8) and the monthly-table finding
(D10): the page's Jan 2022 (−25.65%) matches our
summary-literal rule exactly, while its Mar 2022 (+23.47%)
shows the book back in gear while our 21-session crash memory
still binds — the missing detail is a Feb–Mar 2022 re-entry
difference, not a January exit.
