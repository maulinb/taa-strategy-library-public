# Source: Beyond Passive — "Long Volatility Is the Wrong Hedge for a Risk-Parity Portfolio"

- **URL:** https://beyondpassive.substack.com/p/long-volatility-is-the-wrong-hedge
- **Published:** 2026-10-24T20:03:02+00:00
- **Captured:** 2026-10-27 (page text fetched in full; see `page.md`)
- **Via:** Quantocracy 10/24/2026; REJECTED.md row 2026-10-25 (Beyond Passive)

## What it is

A diagnostic + overlay piece: long volatility (VIX futures / VIXY) is the wrong hedge for a risk-parity portfolio of stocks, bonds and gold, because the portfolio's worst days are mostly not stock-market days. The proposed fix is an execution cap on the author's "poor man's trend" risk-parity portfolio — not a new strategy.

## What the readable text publishes

- **Base portfolio:** risk parity in its simplest form with a trend tilt on top — the "poor man's trend portfolio" from the author's trend-following series. SPY / TLT / GLD, never sells anything short. **It follows five rules — but the five rules are IMAGE-ONLY** (embedded PNG, see below). The readable text confirms only fragments: "Rule three scales up after calm spells" (i.e. rule 3 is vol-targeting scaling); the portfolio is checked every day and rebalanced in full only when an ETF drifts more than a fifth from its target or the portfolio's volatility more than half a point from 8%, about 70 times a year; cash earns the Fed funds rate, borrowing costs Fed funds plus 1.5%, every unit traded costs 2 bp; every signal uses closes up to the day before the trade.
- **Vol target:** 8%.
- **Base numbers:** compounds at 10.1%/yr with worst drawdown 14.3% and Sharpe 1.24 (no risk-free rate) since 1970; on ETF prices since 2004: 7.5%, 14.3%, 0.94.
- **Leverage (the decisive fact):** the portfolio held more than its capital on 35% of days since 2004; exposure was above 1.5x on 8% of days but on 27% of the worst days. The week of 24 February 2020 began at 2.27x and cost 7.3%.
- **VIX finding (the negative):** free VIX removes at most 10% of this portfolio's worst-day losses (vs 39% for SPY alone); every 1% in VIXY costs ~0.5pp/yr; 10% in VIXY cuts return 7.3% → 2.5%/yr while worst weeks soften only −5.0% → −3.8%.
- **The cap (the fix):** "at the 8% target, never more than 1.5 times capital in total and never more than 0.7 in one ETF. It leaves every rule in place and clips the target on about one day in nine." Scaled with the target: "At 6% that is 1.12 times, at 10% 1.88 times" — i.e. total cap = 1.5 × (target/8%), per-ETF cap = 0.7 × (target/8%).
- **Cap result on the author's base:** worst drawdown on ETF prices 14.3% → 12.4% for about a tenth of a point of return a year. Return per unit of weekly tail loss rises 11% (90% bootstrap interval 1%–23%). Of 140 combinations of band / per-ETF cap / total cap, 138 beat no cap on ETF prices. Caveats in the article: the cap does nothing for the worst week (9–13 March 2020, began at 1.3x) or the Aug 2020–Oct 2022 slide (bonds and gold fell together at 0.68x); from 1990 to 2004 it did slightly worse than no cap.
- **Data:** daily prices of SPY, TLT, GLD, VIXY and the VIX index from Yahoo Finance (snapshot 23 Oct 2026); effective Fed funds rate from FRED. Before 2005 the history uses a synthetic long bond rebuilt from FRED Treasury yields and the London PM gold fix.

## What is image-only (NOT in readable text)

- The base portfolio's five rules (the chart at the top of the article):
  https://substackcdn.com/image/fetch/$s_!UzSa!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F6941c5be-08fa-4902-86db-644e0880338e_3060x1002.png
  → trend-signal definition, vol-targeting implementation, and rebalance rule are NOT recoverable from text.
- Equity curve since 1970, worst-days chart, free-VIX chart, gross-exposure chart, cap-sensitivity grid, capped-vs-uncapped comparison, summary table — all embedded images (URLs in `page.md`).

## Why it was not replicated (verification verdict, 2026-10-27)

Root `strategy_rp3.py` (BestFolio RP3 Trend-Tilted Core, SPY/TLT/GLD inv-60d-vol core + trend tilt, remainder in BIL) does NOT match the author's base: rp3 has NO vol-targeting layer and is UNLEVERED (weights sum to ≤1.0), while the author's base is levered by its 8% vol target. Root `strategy_riskparitytf.py` matches even less (different universe, no vol targeting, unlevered, 10m SMA gate). The author's 14.3% → 12.4% claim therefore cannot be replicated from our rp3.

## What was done instead

Cap experiment on OUR rp3 (sandbox only): `research/sandbox/sandbox_strategy_rp3capped.py` + spec `docs/specs/sandbox_strategy_rp3capped.md`. The cap applied literally (1.5x total / 0.7x per ETF at 8% target) NEVER BINDS on our unlevered rp3 — max total exposure 1.0000, max single-ETF weight 0.5566 in both modes — so capped numbers are identical to uncapped rp3 (riskadj 7.31%/1.02/−12.51%; smaband 7.52%/0.93/−14.28%, through 2026-10-27). Honest NEGATIVE as a cap experiment. Revisit only if the base's five rules are published in text. A cap alone is not a standalone strategy; no promotion, no paper-map change.

## Full-page PDF

Not obtained in this session: headless Chromium (`/opt/meta-chromium/chrome --headless --print-to-pdf`) crashes in the sandbox (dbus errors, exit 2, no file produced). Capture via the live browser if a PDF is wanted. The full readable text is preserved in `page.md`.
