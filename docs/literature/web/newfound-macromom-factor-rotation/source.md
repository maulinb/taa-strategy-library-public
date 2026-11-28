# Source — ThinkNewfound, "Macro and Momentum Factor Rotation"

- **URL:** https://blog.thinknewfound.com/2019/09/macro-and-momentum-factor-rotation/amp/
  (non-AMP canonical: https://blog.thinknewfound.com/2019/09/macro-and-momentum-factor-rotation/)
- **Author:** Yuling "Ivey" Zhang (Newfound Research co-op, Jun–Dec 2019)
- **Published:** 2019-09-30; updated 2020-02-07
- **Captured:** 2026-10-24. Files in this folder:
  - `page.html` — raw HTML of the non-AMP page (HTTP 200). The direct
    AMP fetch returned an HTTP 403 Cloudflare page, so the AMP HTML
    itself is NOT saved; the non-AMP page carries the identical
    article text (verified: all exhibits, baskets and the summary
    table are present).
  - `page-text.md` — text extraction of the article from `page.html`.
  - **No full-page PDF:** no headless browser or HTML-to-PDF tool
    exists in this environment (no chromium/firefox/wkhtmltopdf/
    weasyprint), and the post's own PDF link is an email-gated
    Digioh form (http://digioh.com/em/10484/168808/uq4w66m9pc) that
    was NOT submitted. The page copy + this note are the capture.
- **What it is:** Newfound's replication of MSCI's "Adaptive
  Multi-Factor Allocation" on US equity factors — a (slightly)
  out-of-sample test of MSCI's World-factor work. This is NOT
  Brodt (2025, SSRN 5131498), which remains missing; Brodt is a
  different strategy (root `strategy_brodt_regime.py`) and must
  not be marked found because of this post.

## Claims extracted (verbatim substance, not paraphrase drift)

- Universe: six long-only US factors — Value, Size, Low
  Volatility, High Yield, Quality, Momentum — from the MSCI USA
  Standard Universe (factor index returns, not ETFs).
- Macro-cycle allocation: four states (Expansion / Slowdown /
  Contraction / Recovery) from the level and slope of
  (3-month MA minus 12-month MA) of three indicators — PMI (US
  ISM Purchasing Managers Index; Exhibit 1 source note says
  "Quandl PMI Composite Index"), CFNAI (Chicago Fed National
  Activity Index), ADS (Aruoba-Diebold-Scotti Business
  Conditions Index). Spread above zero and increasing =
  Expansion; above zero and decreasing = Slowdown; below zero
  and decreasing = Contraction; below zero and increasing =
  Recovery. One EW portfolio of 3 of the 6 factors per state,
  per indicator, rebalanced monthly; plus a blended portfolio
  combining the three indicator sub-portfolios.
- State baskets (EW, 3 of 6), predetermined from MSCI:
  Expansion = Momentum, Size, Value; Slowdown = Momentum,
  Quality, Low Volatility; Contraction = Low Volatility,
  Quality, Value; Recovery = Size, Value, High Yield.
- Momentum allocation: rank the six factors on prior 1-month,
  6-month and 12-month total returns, hold the top 3, rebalance
  monthly.
- Published summary table (gross of all fees, incl. manager
  fees, transaction costs and taxes; reinvested distributions):
  MSCI US Index 7.3% ann. return / 15.0% vol / Sharpe 0.55;
  Macro-based (blended) 10.2% / 14.1% / 0.76; Momentum-based
  (6-month) 9.1% / 13.2% / 0.75. Sample: macro Nov 1997–Aug
  2019; momentum Dec 1998–Aug 2019. Rebalance frequency:
  macro 8.7/year, momentum (6-month) 5.2/year.
  NOTE: the blog's Sharpe ratios sit slightly ABOVE the plain
  return/vol ratios (10.2/14.1 = 0.72 vs 0.76; 9.1/13.2 = 0.69
  vs 0.75), so their Sharpe definition is not the raw ratio;
  Sharpe comparisons against the blog are approximate only.
- Hindsight-bias caveat (the post's own): with four states and
  3-of-6 factors per state there are 160,000 possible
  state/factor configurations; the MSCI basket selection sits
  at the 98th percentile of the annualized-return distribution.
  Of 12 possible factor choices matched against the fully
  data-mined allocations, MSCI aligns with 9. The post also
  stresses all tests are gross of fees/costs/taxes and that
  "these methods may not offer much benefit over [the] naïve,
  equal-weight approach" after discounting.
- Momentum on US factors is "far less compelling" than MSCI's
  World-factor results; factor momentum is stronger globally.
- Recession scenario tests (dot-com, 2008, NBER dates):
  momentum gives better factor combinations inside recessions
  but reacts slower at recovery entry/exit (lookback lag);
  macro is slower inside recessions. Both are long-only, so
  neither hedges an equity drawdown.
- Closing suggestion (not a tested result): "further research
  is warranted, perhaps incorporating a blend of the
  approaches" — i.e. a macro+momentum blend is the post's
  proposal, not its headline.

## What the post does NOT disclose (gaps our build must label)

- Blended-portfolio weighting across the three indicator
  sub-portfolios (equal weight is the natural reading, but the
  post only says "combining these three sub-portfolios
  together" — unstated).
- Classification edge cases: spread exactly zero, slope
  exactly zero, and the treatment of the first 12 months
  (MA windows warming up) — all unstated; our build's
  tie-breaks are labeled choices, not the post's rules.
- Publication/revision lag for the macro indicators (the
  backtest reads monthly indicator values; whether final
  revised or as-first-released values were used is unstated).
- Rebalance execution timing (signal-day close vs next open)
  and any transaction-cost assumption beyond "gross of fees".
- Exact MSCI factor-index definitions/construction (the post
  uses MSCI USA factor indices; no tickers, no index codes).
- Momentum ranking tie-breaks and the treatment of a factor
  with missing history at the start of the window.
- The value-based MSCI method is mentioned but not tested
  here; it is out of scope for this build.
