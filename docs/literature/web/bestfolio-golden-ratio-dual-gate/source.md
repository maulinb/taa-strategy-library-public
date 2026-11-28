# Golden Ratio Dual Gate — source record

- **Blog post:** https://bestfolio.app/blog/golden-ratio-rolling-start-sensitivity
- **Strategy page:** https://bestfolio.app/strategies/golden-ratio-dual-gate (referenced; full rules in the related article "The Golden Ratio Dual Gate, In Full")
- **Published:** 2026-08-19
- **Updated:** 2026-10-18
- **Captured:** 2026-10-21
- **Author:** BestFolio Research (practitioner source)

## What the post claims

The Golden Ratio Dual Gate backtest begins April 2008 (production run 2008-04-04 to 2026-10-16) and compounds at **20.5% CAGR** headline (20.7% "through late July 2026" in the intro). Full daily backtest **max drawdown -37.3%**.

Frozen rules (quoted):
- "The strategy checks its 2 gates daily. It takes 50% UPRO plus 10% each in SPMO, VBR, DBMF, GLD and TLT while both SPY and a TIPS canary are above their 200-day averages."
- "Each gate has a band against churn: SPY switches on 1% above its average and off 1% below it, the TIPS canary at 0.1% either side."
- "When either gate is off, it drops UPRO and holds 20% in each of the 5 diversifiers."
- "The price builder uses real ETFs where available and documented proxy chains before fund inception. Managed futures used to set the start date; their history now reaches back to 1987, and the strategy keeps its April 2008 start."
- "the pre-2019 managed-futures sleeve rests on the BTOP50 index rather than a live fund."

Rolling-start analysis (160 five-year / 100 ten-year starts from the production series):
- 5y CAGR range 12.2%–33.0%, median 21.2%; beat SPY in 96.9% of lump-sum windows (95.6% with monthly DCA).
- 10y CAGR range 14.8%–26.7%, median 21.9%; beat SPY in 100% of windows (lump + DCA).
- Rolling 5y month-end drawdowns ranged -24.9% to -5.3% (month-end sampling can miss intramonth lows).

Caveats the post itself raises: one 18.3-year era; the test begins in the GFC and ends in a strong US equity/gold period; "the pre-2019 managed-futures sleeve rests on the BTOP50 index rather than a live fund."

Engine: "drift-until-flip-v1", data version e7828479, published 2026-10-17.

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_goldenratiodualgate.py
- Modes: grdg_base (headline), grdg_noband (band sensitivity)
- Validation (smoke run 2026-10-21, gross, daily, Convention-A timing):
  - grdg_base full 2008-04-04→2026-10-16: **19.68% CAGR / Sharpe 1.00 / MaxDD -37.01%** (trough 2020-03-18); headline window →2026-07-31: 19.89%; both-on 61.2% of days; 101 gate flips.
  - grdg_noband: 19.66% / 0.99 / -38.38% (183 flips — bands save ~45% of flips for +0.02pp CAGR, -1.4pp MaxDD).
- vs published 20.5% / -37.3%: **VALIDATED** — MaxDD replicates to 0.3pp, CAGR within 0.6–0.8pp (gap within documented deviations: execution timing, our RYMFX vs their BTOP50 proxy chain, synthetic UPRO/SPMO legs, TR-vs-price SMAs).
- Deviations: UPRO→3×SPY−fees pre-2009-06-23; SPMO→MTUM (2013+)→SPY pre-2015-10-12; DBMF→RYMFX pre-2019-05-08 (BestFolio's own ballast article confirms they used "a Rydex fund … for managed futures from 2008 to 2020" before switching to BTOP50 on 2026-10-15).

## Capture note

Full-page PDF: not generated — no browser/PDF toolchain in this environment (best effort; the complete article text is preserved in paper-page.md).
