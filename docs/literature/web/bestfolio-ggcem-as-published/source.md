# BestFolio source record — GGCEM As Published (first-release OECD data)

- BestFolio page: https://bestfolio.app/strategies/ggcem-as-published
- Selected variant: https://bestfolio.app/strategies/ggcem-as-published?variant=ggcem-as-published-link-original
- Author/source: Grzegorz Link, Dual Momentum and Global Growth Cycle Enhanced (2024).
- Captured: 2026-11-29 from the public page and FAQ.
- Strategy type/frequency: tactical asset allocation, monthly.
- Published window: 2006-04-28 through 2026-10-30 (page vintage varies by capture).
- Published selected-variant result on 2026-10-30: 10.03% CAGR, 0.79 Sharpe, -33.70% daily MaxDD; 5,160 daily NAV observations. Earlier Oct 23 snapshot: 10.05% CAGR / 0.79 Sharpe / -33.70%.
- Cost convention: 10 bps one-way per trade, scaled up to 3x under stress; taxes, fund-expense drift and market impact excluded.

## Rules confirmed on the public page

At each month-end, use the OECD CLI release current on that date. Compute diffusion as the share of the 17 countries whose CLI rose month-over-month, using the latest month covered by that release. If diffusion is at least 50%, hold the stronger US/international equity fund by 12-month return; otherwise hold the stronger bond/T-bill fund by 12-month return. Monthly rebalance.

The selected Link Original variant is explicitly labeled SPY/VEU, IEF/BIL; its public page discloses the stand-in VEU: EFA before 2007-03-08. The page FAQ describes the second variant's menu as SPY/IEFA in risk-on and AGG/BIL in risk-off. The two variants must be kept separate; do not silently merge their tickers.

## First-release data requirement

- BestFolio says the signal uses the OECD release current at each month-end, not today's revised OECD history.
- OECD's Short-term economic statistics revisions dataset is the source of successive monthly editions of originally published CLIs. OECD's CLI FAQ says the revisions database provides consecutive CLI vintages from February 1999 onward.
- OECD dataset: https://data-explorer.oecd.org/vis?df%5Bag%5D=OECD.SDD.STES&df%5Bds%5D=dsDisseminateFinalDMZ&df%5Bid%5D=DSD_STES_REVISIONS%40DF_STES_REVISIONS
- OECD FAQ: https://www.oecd.org/en/data/insights/data-explainers/2024/04/composite-leading-indicators-frequently-asked-questions.html
- The repository's data/oecd_cli_monthly.csv and data/oecd_cli_diffusion_monthly.csv are current-vintage series, not historical release snapshots. They cannot be used to claim first-release parity.
- A public DataHub snapshot has only three selected editions (Nov 2025, Oct 2026, Nov 2026), which is insufficient for the full 2006-2026 monthly strategy history. It is useful as a cross-check, not a replacement for the full OECD revision archive.

## Fidelity and performance caveats

- The BestFolio page reports 17 countries and first-release history beginning 2006-04-28.
- The page describes a 2-variant family. Preserve the selected Link Original variant (SPY/VEU, IEF/BIL) and the alternate menu separately.
- The full release-vintage dataset and its exact edition/time-period semantics must be captured and tested before coding the signal engine. Do not substitute the revised 17-country panel, a prior-month lag on revised values, or three isolated editions.
- BestFolio's backtest fills at the signal-day close. The repository's normal production Convention A uses next-session execution; report both only if a separately justified source-matching close-fill path is added. Do not hide the execution difference.
