# Source: BestFolio — HAA Simple Upgrade (Baltassar)

- **Strategy URL:** https://bestfolio.app/strategies/haa-simple-upgrade
- **Blog URL:** https://bestfolio.app/blog/new-strategies-december-2026
- **Title (strategy page):** "HAA Simple Upgrade Strategy by Baltassar"
- **Title (blog):** "4 New Strategies for December, Plus a New Version of Buy the Dip"
- **Published:** strategy page 2026-11-09 (per page metadata; engine
  drift-until-flip-v1, data version 3780ef08); blog 2026-11-24
  (updated 2026-11-24T13:40:06.060810). Original publication 2026-10.
- **Captured:** 2026-11-24 (page text via text fetch; full free text in
  `strategy-page.md` and `blog-december-2026.md`)
- **Author of the rule:** Baltassar, a BestFolio member; designed Oct 2026.
- **Data through:** 2026-11-23.

## The rule (as published in the free text)

- At each month-end, score TIP and SPY on the sum of their 1, 3, 6 and
  12-month returns. TIP or SPY not above zero: hold the better of IEF
  and BIL on the same score.
- Otherwise check BAA's canaries SPY, IEFA, IEMG and AGG on
  "12 x 1-month + 4..." — the methodology text TRUNCATES HERE at the
  paywall boundary in the free text. The canary formula's tail is not
  recoverable from the blog or the page. Our build uses the library's
  own BAA canary score 13612W (12*R1 + 4*R3 + 2*R6 + 1*R12) as labeled
  assumption A1 (see strategy file SOURCE, D6).
- Blog version: "When HAA Simple holds the S&P 500 and all 4 canaries
  are positive, it holds whichever of the S&P 500, the Nasdaq-100 or
  emerging markets has the best average of its 3, 6 and 12-month
  returns."
- Rebalance frequency: Monthly. Strategy type: Tactical asset allocation.

## Published figures (strategy page table, data through 2026-11-23)

- Full backtest (1974-01-31 to 2026-11-23, 13,315 daily NAV
  observations): total +658,020.4%, CAGR 18.1%, MaxDD -31.6%.
- Trailing 12 months (2025-11-21 to 2026-11-23, 252 obs): +19.7%,
  MaxDD -15.2%.
- Trailing 36 months (2023-11-22 to 2026-11-23, 753 obs): +64.8%,
  MaxDD -15.2%.
- HAA Simple over the same 1974-2026 years (blog): 13.8%/yr, Sharpe
  0.86, MaxDD -20.1%. Upgrade Sharpe 0.94 (above cash/T-bills).
- As of 2026-11-23: -11.2% below its high-water mark of 2026-06-22;
  longest run below a previous high 3.5 years.
- NOTE: the blog table shows MaxDD -31.7% vs the strategy page's
  -31.6% — a 0.1pp rounding difference between BestFolio's own
  renderings.

## Costs, stand-ins, disclosures (strategy page)

- Backtests are net of a modeled one-way transaction cost (10 bps,
  scaled up to 3x under stress); taxes, fund-expense drift, or market
  impact are not modeled.
- Stand-in funds and until when: EEM: VEIEX before Apr 14, 2003; IEF:
  VFITX before Jul 26, 2002; SPY: VFINX before Jan 29, 1993. Before
  these dates the backtest uses a stand-in, not the fund itself.
- "Original publication: 2026-10; results after that are out-of-sample
  for the original research. All results are backtest simulations."
  (In-sample caveat: the rules were designed Oct 2026 with the full
  history visible, so the 1974–Oct 2026 backtest is in-sample by
  construction; only ~1 month after Oct 2026 is out-of-sample. See
  strategy file SOURCE, D1.)
- "BestFolio supplies the public rule or approach and backtest context;
  current signals, allocations, and paid interactive data remain
  restricted to Pro access." Current signals and the Signals tab
  require Pro access and were NOT captured.
- "Past performance does not guarantee future results. Backtested
  results are hypothetical and do not represent actual trading."

## Capture notes

- `strategy-page.md` is the full free text of the strategy page as
  fetched 2026-11-24. The methodology paragraph ends mid-formula at
  the paywall boundary ("12 x 1-month + 4…") — that is all the free
  text contains; nothing beyond the paywall was fetched or used.
- `blog-december-2026.md` is the full text of the December-batch blog
  announcement as fetched 2026-11-24 (includes the HAA Simple Upgrade
  section and the summary table).
- **paper-page.pdf: NOT captured.** The strategy page is Pro/paywalled
  and this task's environment has no live-browser PDF/print path
  (subagent cannot operate the browser), so no PDF was produced. Do
  NOT treat this folder as having a paper-page.pdf until one is
  captured from a live browser session.
- Chart on the blog page (not captured as a file; URL for reference):
  https://bestfolio.app/media/new-strategies-december-2026/release-dec-batch-cagr-worstfall-20261124.png

## Library build (merged from the literature-coverage capture, 2026-11-24)

`sandbox_strategy_haasimpleupgrade.py` (2026-11-24 sweep). ETF-era validation Nov 2013-Nov 2026 (real ETF closes only): ours 15.81%/1.33/-10.02%, total +582.6% vs HAA Simple same window 13.24%/1.36/-8.70% (overlay adds +2.57pp, same direction as published 18.1% vs 13.8%). Trailing 12m +16.5% vs page +19.7%; trailing 36m +73.0% vs +64.8%. Verdict VALIDATED on the ETF-era window with the labeled canary assumption, HOLD. The published 1974-2026 headline (18.1%/0.94/-31.7%) was NOT replicated - window caveat (repo panel has real ETF closes only). See the strategy file's SOURCE section.

## Merge note (attempt-39 integration, 2026-11-24)

Two independent captures of this source existed: the literature-coverage capture (main, `page-text.md` / `page-text-blog.md` / `paper-page.pdf`) and the promotion capture (branch, `strategy-page.md` / `blog-december-2026.md`). Both capture files are kept in this folder; this source.md follows the promotion capture (fuller) plus the Library build paragraph above. The `paper-page.pdf` in this folder came from the literature-coverage capture (rendered from fetched text), which supersedes the promotion capture's "NOT captured" note.
