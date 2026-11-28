# SPY Band Timer + Out-of-Market (Sadek) — source record

- **Strategy page:** https://bestfolio.app/strategies/sadek-band-oom
- **Title:** "SPY Band Timer + Out-of-Market (Sadek)"
- **Author:** Bill Sadek (timer); BestFolio cataloguing (Nov 2026 batch)
- **Captured:** 2026-10-27 (page text; see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October", https://bestfolio.app/blog/seven-new-strategies-november-2026 (2026-10-26).

## Rules + claims (verbatim from the retrieved page)

- Timer (daily): "Every day, compare SPY's 3-day average with its 200-day average; Go 100% SPY when the 3-day average closes more than 3% above the 200-day average; leave when it closes more than 5% below; otherwise keep the current position."
- Out-of-market leg: "While out, [hold] the best 3 of 8 funds (commodities, gold, US aggregate bonds, long and short Treasuries, short-term corporates, Europe and Pacific stocks), scored on 1, 3, 6 and 9-month returns and re-chosen each month-end."
- "In the market it holds 100% SPY."
- Strategy type: Tactical asset allocation. Rebalance frequency: Daily. Original publication: 2026-10. Data through: 2026-10-26.
- Published numbers: 11.6% CAGR / 0.66 Sharpe (above T-bills) / −37.7% MaxDD from Oct 1985 (full backtest 8950.86% cumulative, 10,423 daily NAV observations, 1985-10-09 → 2026-10-26). Trailing 12m +14.23% (2025-10-24 → 2026-10-26, MaxDD −8.88%); trailing 36m +74.74%. S&P 500 over the same window: 11.8% CAGR, −55.2% MaxDD — "what it offers is the smaller fall."
- Published result: Engine drift-until-flip-v1, data version 81c702e4, published 2026-10-26. Last verified Oct 26, 2026. As of 2026-10-26 it was −1.76% below its high-water mark of 2026-10-06; longest run below a previous high 4.0 years.
- Costs: "Backtests are net of a modeled one-way transaction cost (10 bps, scaled up to 3x under stress); taxes, fund-expense drift, or market impact are not modeled."

## Stand-in funds (page, verbatim)

- IGSB: VFSTX before Jan 11, 2007
- VPL: EWJ x0.9 before Mar 10, 2005
- VGK: EFA x1.05 before Mar 10, 2005
- AGG: VBMFX before Sep 26, 2003
- TLT: VUSTX before Jul 26, 2002
- SHY: VFISX before Jul 26, 2002
- SPY: VFINX before Jan 29, 1993
- "Before these dates the backtest uses a stand-in, not the fund itself, so the results over those stretches show how the rules would have behaved, not what the fund returned."

## Two things the public page does NOT confirm

1. **Gold and commodities tickers.** The stand-in list names only 7 funds; gold and commodities have NO ticker on the public page. This build uses GLD (gold) and DBC (commodities) as LABELED INFERENCES (see the strategy file's D1/D2) — do not present them as BestFolio-confirmed.
2. **The truncated methodology sentence.** The page's Additional Details description ends mid-sentence in the retrieved text: "...re-chosen each month-end; a pick be" — the eligibility/qualification clause that follows is NOT retrievable from the public page (the Oct 27 deep hunt flagged the same truncation). This build assumes NO extra eligibility filter beyond 9 months of history (D4).

## Blog section (2026-10-26, verbatim substance)

"SPY Band Timer + Out-of-Market (Sadek) is Bill Sadek's own upgrade of his SPY 200-day band timer, which is also on BestFolio. The timer is unchanged. What changes is where the money waits while the timer is out of stocks. Instead of T-bills, it holds the best 3 of 8 funds that don't depend on US stocks, such as gold, Treasuries and European stocks. Backtested from October 1985, it shows 11.6% CAGR, a 0.66 Sharpe and a −37.7% worst drawdown. The S&P 500 made 11.8% a year over the same years with a −55.2% worst fall, so what it offers is the smaller fall."

## Retrieval note (2026-10-27)

The retrieved page text is saved in `page-text.md` in this folder. NO full-page PDF (`paper-page.pdf`) could be produced from this environment: no live browser, no headless Chromium, no wkhtmltopdf, no weasyprint available to this worker (checked 2026-10-27). This is a recorded gap, not a skipped step — the page text + this source record are the literature copy. The page's Signals tab is Pro-gated/JS-rendered and was NOT retrievable.

## Build outcome (2026-10-27)

Sandbox build `research/sandbox/sandbox_strategy_sadekoom.py`, spec `docs/specs/sadekoom.md`. Ours (daily, next-trading-day execution, 10bp cost, 1985-10-09 → 2026-10-26): sadekoom 11.40% / 0.587 Sharpe(T-bills) / −34.44% MaxDD; sadektimer 10.71% / 0.566 / −33.87%. Verdict VALIDATED-STRUCTURAL. See the strategy file's SOURCE section for the full validation, deviations, and the same-day-execution sensitivity.
