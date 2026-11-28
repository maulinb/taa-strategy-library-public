# Holy Grail Dual Momentum (Hentea/Schwoerer, via BestFolio) — source record

- **Strategy page:** https://bestfolio.app/strategies/schwoerer-holy-grail
- **Title:** "Holy Grail Dual Momentum Strategy by Toma Hentea (via Martin Schwoerer)"
- **Origin:** Toma Hentea, Seeking Alpha, Jan 2020; Martin Schwoerer later nicknamed it the Holy Grail (per the page). Original publication 2020-01-31; results after that are out-of-sample for the original research.
- **Captured:** 2026-10-27 (page text; Signals tab NOT retrievable — see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October", https://bestfolio.app/blog/seven-new-strategies-november-2026 (2026-10-26).
- **Data through:** 2026-10-26 (backtests to Oct 21, 2026 per the blog; page shows 5450 daily observations 2005-02-28 → 2026-10-26).

## Rules + claims (verbatim from the retrieved page)

- Rule: "At each month-end, compute the 3-month total return of the ten funds, of VBMFX and of T-bills; If VBMFX returned less than T-bills, hold 100% cash, BIL (Toma Hentea's original: 100% TLT); Otherwise hold the four funds with the highest 3-month return at 25% each."
- Ten funds (categories only — tickers NOT on the public page): US large, tech and mid caps, international, emerging and Chinese stocks, real estate, gold, long Treasuries and corporate bonds.
- Stand-in disclosed on the page: "VWO: EEM before Mar 10, 2005".
- Published numbers (strategy page): Schwoerer default 11.65% CAGR, −18.71% MaxDD, full backtest 2005-02-28 → 2026-10-26 (blog rounds: 11.7% / 1.00 Sharpe / −18.7%); Hentea original 11.7% / 0.76 / −42.6%. Sharpe measured above T-bills. S&P 500 same dates: 11.0% / 0.67 / −55.2%.
- Trailing 12m through Oct 26, 2026: −5.16%; −7.62% below the Dec 26, 2025 high-water mark; trailing 36m +19.80%; longest run below a previous high 1.5 years.
- Blog on the 2022 episode: "In 2022 the switch kept turning risk-off just as bonds were falling. So the original held long Treasuries for most of the bond crash and fell about 43% from its December 2021 high. Schwoerer's version has a worst fall of about 19%, in 2008 and 2009, for about the same return."
- Costs: "Backtests are net of a modeled one-way transaction cost (10 bps, scaled up to 3x under stress); taxes, fund-expense drift, or market impact are not modeled."
- Published result: engine drift-until-flip-v1, data version a7844a74, published 2026-10-26.

## The fund-list gap (why this build is a LABELED RECONSTRUCTION)

Only the ten categories above plus the VWO/EEM stand-in are public. The other nine tickers are not retrievable from the page (the fund list and the Signals tab are Pro-gated / JS-rendered). The sandbox build infers a liquid-ETF menu from the categories — SPY/QQQ/MDY/EFA/VWO/FXI/VNQ/GLD/TLT/LQD — and states the inference explicitly in the strategy file's docstring (D0/D1) and in docs/specs/holygraildm.md. Do NOT present the build as the author's backtest.

## Retrieval note (2026-10-27)

The page's Signals tab is JS-rendered and was NOT retrievable in this session; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker — `which chromium chromium-browser google-chrome wkhtmltopdf weasyprint` all empty). The retrieved page text is saved in `page-text.md` in this folder, and the blog section is summarized above. The build validates on live funds from Mar 2005: schwoerer 11.29%/0.801/−16.69%, hentea 11.70%/0.666/−40.56% vs published 11.7%/1.00/−18.7% and 11.7%/0.76/−42.6%. See the strategy file's SOURCE section.
