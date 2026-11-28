# Source: BestFolio — Trigger Ratchet

- **URL:** https://bestfolio.app/blog/trigger-ratchet-leverage-after-a-crash
- **Title:** "Buying leverage after a crash: a retiree's rule, tested back to 1928"
- **Published:** 2026-10-28 (updated 2026-10-28T08:08:24.021169)
- **Captured:** 2026-10-28 (page text via browser fetch; full text in `page.md`)
- **Author of the rule:** Zack Hughes (YouTube "Zack Going FIRE"), who sent
  BestFolio his code and data and asked for an independent test. BestFolio
  re-ran the rule in its own simulator on Hughes's data and stand-ins and
  reproduced his main result to within 0.04%, then swapped in its own data
  one fund at a time.
- **Rules as of:** 25 October 2026. Daily data, trade at the next day's
  close. Withdrawals at month-ends, sold from overweight funds first
  (M1 Finance behaviour). Inflation: US CPI (Japanese CPI for Japan).

## The rule (simple base — what this repo implements)

- Base: 54% S&P 500 / 36% US bonds / 5% 3x growth stocks / 5% US small
  value (a 60/40 with Zack's two small sleeves).
- Trigger watches the S&P 500 vs its recent high. At -20%: TQQQ sleeve
  5%→10% and small-value sleeve 5%→10%, other funds trimmed pro-rata.
  At -40%: both →20%.
- Every quarter the two sleeves are topped back up to target if below it;
  never trimmed while the trigger is on.
- Exit: back to base weights at a new S&P 500 high, or after 7 years,
  whichever first. After a 7-year exit, the next fall is measured from
  the highest close of the previous 12 months.
- Spending: withdraw 7% of starting value/yr, inflation-adjusted; cut to
  5% at -20%, 4% at -40%; back to 7% at a new high.
- The 3x sleeve before 1985 is 3x a growth-stock index, borrowing charged
  at the short rate of the time.
- The 13-fund portfolio (GPIQ 45%, PYLD 15%, SCYB 15%, gold, long
  Treasuries, managed futures, international + US small value 5% between
  them, TQQQ 5%) was deliberately NOT built in this repo — BestFolio
  declined to add it as a strategy (3/4 of funds launched 2023, mostly
  stand-in history).

## Published figures (article)

- No-withdrawal, 1928-2026, simple base: $1 → $45,641 with trigger vs
  $9,891 without (60/40: $3,000). Trigger engaged 1929-1936, 1937-1944,
  1973-1980, 2001-2007, 2008-2013. In 2008 the rule went to 20% leverage
  in October, five months before the low, and held it until the new high
  in March 2013.
- Retirement test (276 thirty-year retirements, quarterly starts
  1928-1996, $1M): 4%/yr 100% vs 100%; 5%/yr 93% vs 84% (60/40: 78%;
  S&P 500: 80%); Zack's 7%→5%→4% rule 85% vs 74%. At 5% the trigger also
  left more money at the end in 91% of start dates.
- Monte Carlo (shuffled 5-yr blocks): 78.8% vs 66.7% of paths make every
  payment. His 13 funds trail plain S&P 500 there, at 83.7%.
- Costs: 1930-32 fall -84% with trigger vs -70% without. Worst 4%
  retirement (Oct 1929 start) dropped to 19% of starting value after
  inflation before recovering. 13 funds fell 64% 2000-2003 vs 54%
  without the trigger. Fixed 5% with no cuts from Oct 1929 ran out in
  both versions, sooner with the trigger (116 missed payments vs 35).
- Japan 1990 falsification (Nikkei 225 with dividends, cash at Japanese
  short rates, 3x Nikkei sleeve, Nikkei in place of small value): at
  3%/yr, 32% success with trigger vs 77% without (44 thirty-year
  retirements, starts 1986-1996). Trigger engaged almost without a break
  1990-2004 and again from 2008; from 1987 it triggered 7 times, 3 runs
  ended on the 7-year clock. Jan 1990 retiree at 3%/yr: first missed
  payment Mar 2004 with trigger vs Feb 2011 without. Trigger version
  never ended with more money.
- January 2000 retiree, 5%/yr, 13-fund portfolio: $1.44M left at end-Sep
  2026 on Hughes's data/stand-ins; $0 / 10 missed payments on
  BestFolio's corrected data (first missed Dec 2025). Highest safe
  starting withdrawal falls 5.5% → 5.0%. A plain 60/40 with long
  Treasuries gets through with $0.67M left, highest safe rate just over
  5.5%.

## The article's own corrections (disclosed first, at Hughes's request)

- (C1) Covered-call fund modelled as 0.56×QQQ — wrong. Real funds fall
  ~0.73-0.96× QQQ in down months (QYLD 0.38× up / 0.73× down since
  2014; GPIQ 0.76× up / 0.96× down since late 2023). Feb-Mar 2020: QYLD
  -16.4% vs QQQ -12.9% (0.56 rule says -7.3%). Replaced with an option
  model (hold Nasdaq-100, sell 1-month calls, priced from implied vol;
  calibrated 8.2%/yr vs QYLD's real 8.5%; ~25% of portfolio in calls
  fitted to GPIQ).
- (C2) TQQQ borrowing charged flat 1.5% — wrong. Real short rates were
  5-6% in 2000 and 2006-07. Charging the actual short rate breaks the
  January 2000 retiree on corrected data. (Other corrections in the
  swap-in table: SCYB broad high yield, PYLD PIMCO Income fund, BTOP50
  managed futures — each moved the Jan 2000 outcome further down.)

## Related

- Randy Harris's Bamboo+ / Bamboo++ (also on BestFolio) add 2-3x leverage
  after a 15% fall, but only once momentum has turned positive; worst
  month-end fall 2000-early 2024 same as unleveraged Bamboo, -18.5%.

## Capture notes

- `page.md` is the full article text as fetched 2026-10-28.
- Charts (not captured as files; URLs for reference):
  - https://bestfolio.app/media/trigger-ratchet-leverage-after-a-crash/us-1928-with-and-without-trigger-20261025.png
  - https://bestfolio.app/media/trigger-ratchet-leverage-after-a-crash/japan-1990-retiree-3pct-20261025.png
- **paper-page.pdf: NOT captured.** The build environment for this task
  has no live-browser PDF/print path (subagent cannot operate the
  browser), so no PDF was produced. Do NOT treat this folder as having a
  paper-page.pdf until one is captured from a live browser session.
