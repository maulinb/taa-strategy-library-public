# Olympus — implementation specification (BestFolio, November 2026)

**Status:** implementation design / source audit; not yet a validated replication.  
**Source:** Manuel Bravo (u/hillionman), “Olympus (GPA OG + R4),” r/LETFs, November 2026; BestFolio strategy page: https://bestfolio.app/strategies/olympus. Rules frozen 2026-11-11.

## Execution convention for this repository

Use **next-trading-day OPEN execution**, not BestFolio's same-day-close fill:

1. At close of session *t*, calculate all signals using information available through that close.
2. Form the target weights after the close.
3. Execute the rebalance at the open of the next trading session, *t+1*.
4. Attribute portfolio returns from that execution open to the following execution open (or equivalently model overnight and intraday segments explicitly). Do not let the target decided at close *t* earn any part of session *t*.
5. If the required adjusted-open data is unavailable, do not silently substitute close-to-close returns and label them next-open. Mark the run unavailable until the price source is resolved.

This differs from BestFolio's published backtest, which fills at the signal-day close; BestFolio says followers trade at the next open and points to a delayed-execution sensitivity line. Therefore repository results must be reported separately and not expected to match its headline CAGR exactly.

## Source-confirmed structure

- Total portfolio: 70% GPA OG core + 30% R4 sleeve.
- Core baseline: five equal 20%-of-core legs: TQQQ, AVUV, AVDV, KMLM, GLD.
- Core TQQQ trim: when TQQQ reaches 40% of the core, cut it to 20% of the core and spread the excess equally over the other four core assets.
- Core volatility state: QQQ 20-day realized volatility turns ON above 35% and turns OFF below 25%. In the high-volatility state the core moves away from TQQQ toward managed futures and gold. The public text does not state the precise split or whether other core legs are adjusted.
- Core full rebalance: every other December.
- R4 normal state: one-third each TQQQ, managed futures, and gold.
- R4 high-volatility state: one-third each managed futures, gold, and intermediate Treasuries (IEF).
- R4 dip: RSI(14) below 30 while QQQ is above its 200-day average; the public description says “50% TQQQ.”
- No short positions.

## Publicly disclosed history substitutions

- KMLM uses DBMF before 2020-12-02.
- AVUV uses DFSVX before 2019-09-26.
- AVDV uses DISVX before 2019-09-26.
- TQQQ uses simulated 3x QQQ before 2010-02-11.
- IEF uses VFITX before 2002-07-26.

These are backtest stand-ins, not actual fund returns. Keep them explicitly identified in all historical results. Do not invent an undisclosed GLD proxy or other substitution.

## Items still requiring source confirmation (do not silently guess)

1. Exact core weights while the QQQ volatility gate is ON (the page says managed futures and gold, but not the split).
2. Exact allocation of the R4 remainder after “50% TQQQ” in the RSI dip state.
3. Priority when R4 RSI dip and high-volatility conditions are simultaneously true.
4. Exact RV annualization/return sampling convention and RSI implementation details.
5. Whether the core TQQQ trim is a persistent target until the next scheduled full rebalance, and how it interacts with the high-volatility state.
6. Whether “every other December” means a fixed even/odd-year schedule or a 24-month interval anchored to the rule-freeze date.

Implement source-confirmed components independently and expose unresolved branches as explicit configuration/assumptions. Do not describe the combined strategy as a faithful replication until these points are resolved.

## Benchmark context (not a target to fit)

BestFolio page data through 2026-11-27: 17.0% CAGR, 0.85 Sharpe, -35.9% max drawdown, 17.9% volatility, 1995-10-16 to 2026-11-27. BestFolio models one-way costs of 10 bps, scaled up to 3x under stress; taxes, expense drift, and market impact are excluded. Its result is a same-day-close execution benchmark, not the next-open repository result.

## Required validation before promotion

- Unit tests for volatility hysteresis (35% ON / 25% OFF), 40%-to-20% TQQQ core trim, every-other-December full rebalance, R4 RSI/200-day gate, simultaneous-state priority, and no short weights.
- A causality test proving a close-*t* signal cannot affect returns before open *t+1*.
- A price-timing test using distinct open and close paths; close-only input must not be mislabeled as next-open.
- Weight-sum and turnover/cost tests, including the 10 bps base cost and an explicitly documented stress multiplier.
- Report next-open metrics separately from BestFolio's close-fill metrics, on matching dates and with the same disclosed proxy chain where data is available.
