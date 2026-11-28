# Sadek Diversified Momentum — source record

- **Strategy page:** https://bestfolio.app/strategies/sadek-diversified-momentum
- **Title:** "Sadek Diversified Momentum Strategy by Bill Sadek | BestFolio"
- **Author:** Bill Sadek (rule); BestFolio cataloguing (Nov 2026 batch)
- **Captured:** 2026-11-18 (page read in full by the Nov 18, 2026 daily research sweep); re-read 2026-11-19 03:14 UTC for this promotion (page text; see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October", https://bestfolio.app/blog/seven-new-strategies-november-2026 (2026-10-26) — the strategy itself was published Nov 15–18, 2026.

## Rules + claims (verbatim from the retrieved page)

- Universe: IVW, IWF, VUG, MGK, VOO, FDVV, VEU, VXUS, IXUS, BND, AGG, LQD, IEI, USMV. "Backtest max drawdown: −24.6%."
- Methodology: "At each month-end close, score each fund: 40% of its 1-month return + 30% of its 3-month + 20% of its 6-month + 10% of its 9-month; Hold the best 4…" — "Bill Sadek's relative-strength model. At each month-end it scores 14 stock and bond funds (US growth, core, dividend and low-volatility stocks, international stocks, US bonds) on 40% of the 1-month return, 30% of the 3-month, 20% of the 6-month and 10% of the 9-month, and holds the best 4: 53.3% in the best, then 26.7%, 13.3% and 6.7%. A pick below the average of its last 6 month-end closes goes to T-bills instead."
- Strategy type: Tactical asset allocation. Rebalance frequency: Monthly. Original publication: 2026-11; "results after that are out-of-sample for the original research. All results are backtest simulations."
- Data through: 2026-11-18 (at the Nov 19 re-read; 2026-11-17 at the Nov 18 sweep).
- Published numbers (Nov 18 sweep, through 2026-11-17): 11.3% CAGR, −24.6% MaxDD (daily closes), $1 → $24.03 (2302.7% cumulative); trailing 12m +7.1%, trailing 36m +60.9%. Full backtest 1997-02-03 → 2026-11-17, 7496 daily NAV observations.
- Published numbers (Nov 19 re-read, through 2026-11-18): full backtest 2293.0% cumulative ($1 → $23.93), 11.3% CAGR, −24.6% MaxDD; trailing 12m +8.0% (2025-11-18 → 2026-11-18, MaxDD −11.2%), trailing 36m +60.2% (2023-11-17 → 2026-11-18, MaxDD −17.0%). "Last verified Nov 18, 2026." "As of 2026-11-18 it is −10.0% below its high-water mark of 2026-10-06, 43 days ago, and its longest run below a previous high was 3.2 years."
- Published result: Engine drift-until-flip-v1, data version f67443b8, published 2026-11-15.
- Costs: "Backtests are net of a modeled one-way transaction cost (10 bps, scaled up to 3x under stress); taxes, fund-expense drift, or market impact are not modeled. No tax, no slippage beyond the stated cost."
- "BestFolio supplies the public rule or approach and backtest context; current signals, allocations, and paid interactive data remain restricted to Pro access." The Signals tab is Pro-gated and was NOT retrievable.

## Stand-in funds (page, verbatim)

- USMV: SPY x0.75 before Oct 20, 2011
- VXUS: VGTSX before Jan 28, 2011
- MGK: VUG before Dec 27, 2007
- BND: AGG before Apr 10, 2007
- VEU: EFA before Mar 8, 2007
- IEI: IEF x0.7 before Jan 11, 2007
- VUG: VIGRX before Jan 30, 2004
- AGG: VBMFX before Sep 26, 2003
- LQD: PIGIX before Jul 26, 2002
- LQD: VWESX before Jul 26, 2002
- "Before these dates the backtest uses a stand-in, not the fund itself, so the results over those stretches show how the rules would have behaved, not what the fund returned."
- No stand-in is listed for IVW, IWF, VOO, FDVV or IXUS (see the strategy file's D1).

## Two things the public page does NOT confirm

1. **Fund availability before inception.** The page lists no stand-in for IVW, IWF, VOO, FDVV or IXUS and does not state how the engine treats a fund before it exists. This build scores only funds with ≥ 9 months of (stand-in) history (D1) — a labeled convention, not a page fact.
2. **The cost stress trigger.** BestFolio scales the 10bp cost "up to 3x under stress" but does not publish the stress trigger, so the scaling is NOT modeled (D5); gross-of-costs figures are reported in the strategy file so the sensitivity is visible.

## Retrieval note (2026-11-19)

The retrieved page text is saved in `page-text.md` in this folder (Nov 19, 2026 03:14 UTC crawl). NO full-page PDF (`paper-page.pdf`) could be produced from this environment: no live browser, no headless Chromium, no wkhtmltopdf, no weasyprint available to this worker (checked 2026-11-19; same gap recorded for the sibling Sadek OOM capture). This is a recorded gap, not a skipped step — the page text + this source record are the literature copy. The page's Signals tab is Pro-gated/JS-rendered and was NOT retrievable.

## Build outcome (2026-11-18)

Sandbox build `research/sandbox/sandbox_strategy_sadekdivmom.py`, spec `docs/specs/sadekdivmom.md`, promoted as `strategy_sadekdivmom.py` 2026-11-18. Ours (monthly month-end signals, 10bp cost, Mar 1997 → Nov 10, 2026, net): sadekdivmom 11.17% CAGR / 0.96 Sharpe / −24.68% daily MaxDD, $1 → $23.33; sadekdivmom_nofilter 11.64% / 0.96 / −24.74% monthly MaxDD. Verdict VALIDATED — CAGR within 0.13pp, MaxDD within 0.08pp of published. See the strategy file's SOURCE section for the full validation, deviations, and drawdown anatomy.
