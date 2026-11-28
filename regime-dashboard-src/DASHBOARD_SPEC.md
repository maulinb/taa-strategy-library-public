# Market Regime Dashboard — build spec

## Assets (all prepared, embed don't hotlink)
- Plots: `~/workspace/regime-dashboard/plots/*.png` (46 files)
- Manifest: `~/workspace/regime-dashboard/plots/manifest.json`
  → array of {section, file, title}; file paths are relative like "plots/hero_spy_regime.png"
- Current values: `~/workspace/regime-dashboard/output/current.json`
- Research: `~/workspace/regime-dashboard/research_summary.md` (for the research section text)

## Layout (single scrolling page, dark-on-light clean style)
1. **Header**: "Market Regime Dashboard" + as-of date from current.json + one-line verdict.
2. **Regime badge**: huge current regime label (RISK-ON) + score 22/100, color-coded
   (risk-on green #2ca02c, neutral gray, caution orange, crisis red).
3. **HERO** (full width): plots/hero_spy_regime.png — SPY log price with background
   color-coded by composite regime. This is the centerpiece.
4. **Current snapshot cards** (grid): VIX, VIX percentile, term structure (VIX/VIX3M),
   RV21 + percentile, sector correlation, SPY/TLT correlation, HYG/LQD, SPY drawdown,
   SPY vs 200MA, SPY vs 50MA, RSP/SPY, 10Y yield, 10Y−3M curve, SPY 12-1 momentum,
   volume z-score, VRP. Each card: value + one-line interpretation.
5. **Composite transparency**: plots/composite_decomp.png + weights table
   (VIX 25%, term-structure 15%, RV21 15%, drawdown 15%, correlation 10%, credit 10%, trend 10%;
   bands: <25 risk-on, 25–50 neutral, 50–75 caution, ≥75 crisis).
6. **Indicator sections** (responsive grid, each plot with its title as caption):
   Volatility (6), Correlation (2), Credit (3), Trend (4), Breadth (3), Macro (3),
   Momentum (2), Liquidity (2), Sentiment (2). Use manifest.json section order.
7. **TAA Canaries** (8 plots): each shows SPY with red risk-off shading + canary panel;
   caption includes the stats already in each plot title.
8. **Date-predicting algorithms** (4 plots): collective-panic timeline + per-episode bars,
   Moreira-Muir vol timing, monthly HMM bear probability.
9. **Models vs simple rules** (5 plots): HMM OOS, GMM OOS, EWMA, comparison bars, timing curves.
   Add the verdict box: "EWMA vol regime best Sharpe (0.58); HMM best drawdown cut (−21.5%);
   simple 200MA nearly as good with zero parameters; composite too trigger-happy; GMM weakest."
10. **Research section**: condensed paper list from research_summary.md
    (Moreira-Muir, PLOS collective panic, Maheu-McCurdy, Bulla et al., Grobys, Zakamulin,
    MS-GARCH papers, VIX-yield-curve cycles, Baker-Bloom-Davis jumps, Todorov,
    Gilchrist-Zakrajšek, snowjug ML audit, Faber, Sahm rule) with one-line findings each.
11. **Footer**: methodology + limitations (from research_summary.md §3–4), data sources
    (Yahoo Finance, FMP), "built 2026-10-11, not investment advice".

## Notes
- All plots already have crisis shading + current-value annotations baked in.
- Keep private (do not share publicly).
- No live data fetching — everything embedded at build time.
