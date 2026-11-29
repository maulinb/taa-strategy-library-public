# Implementation specification — GGCEM As Published (first-release OECD data)

**Status: BLOCKED — acquire and verify complete first-release OECD vintage panel before production implementation.**

**Source:** Grzegorz Link, Dual Momentum and Global Growth Cycle Enhanced (2024), as catalogued by BestFolio at https://bestfolio.app/strategies/ggcem-as-published.

## 1. Strategy identity

This is NOT the same implementation as strategy_ggce.py. That file uses the latest revised OECD CLI history and its own ticker menu (SPY/VXUS, IEF/BIL). The BestFolio As Published variant must use the OECD release available at each historical rebalance date.

## 2. Published variants

| Variant | Risk-on candidates | Risk-off candidates | Published role |
|---|---|---|---|
| link_original | SPY / VEU | IEF / BIL | Explicit selected variant label: Link Original (SPY/VEU, IEF/BIL) |
| bestfolio_alt | SPY / IEFA | AGG / BIL | Alternate menu described in the public FAQ; exact variant label still needs confirmation from the variant selector |

Do not alias either variant to the revised-vintage ggce_standard.

## 3. Signal specification

At each month-end:
1. Select the OECD CLI vintage/release that was current on that calendar date.
2. Within that edition, identify the latest month covered by the release.
3. For each of the 17 countries, compare its CLI for that latest covered month with the immediately preceding month.
4. Diffusion = rising-country count / 17, subject to explicit treatment of missing country observations; the first complete 17-country release is April 2006.
5. If diffusion >= 0.50, choose the higher 12-month total-return asset from the variant's risk-on pair.
6. Otherwise choose the higher 12-month total-return asset from the variant's risk-off pair.
7. Rebalance monthly.

The public page says BestFolio fills at the signal-day close. The production library normally applies close-t decisions from the next session. Keep source-matching close-fill validation separate from the standard Convention-A production adapter.

## 4. Data contract — blocking requirement

OECD's current Data Explorer catalogue identifies the revisions flow as version 4.0 and exposes seven dimensions: economic activity, reference area, frequency, measure, unit of measure, edition and time period. The catalogue reports approximately 77.5 million unfiltered observations, so the full flow must not be requested as one unrestricted payload. The OECD API also explicitly blocks `firstNObservations` and `lastNObservations` for this flow; partition by actual dimension codes (especially measure, country, and edition) and bounded time windows instead. Resolve the exact positional key and codelists from the dataflow structure before building any downloader.


Required artifact: a reproducible, versioned monthly table of first-release CLI observations, including at minimum:
- release/edition publication date;
- observation month;
- country code;
- amplitude-adjusted CLI value;
- source edition identifier and retrieval metadata.

The source must be the OECD Short-term economic statistics revisions database, not data/oecd_cli_monthly.csv (latest revised history). The current repository contains only the revised panel and its derived diffusion series. A three-edition external snapshot is not sufficient for 2006-2026.

Before implementation, verify:
- the OECD API dimension codes for EDITION, TIME_PERIOD, REF_AREA, and the amplitude-adjusted CLI measure;
- that each monthly release can be reconstructed without later revisions;
- exactly 17 country coverage and April 2006 first-complete release;
- the release calendar and month-end rule, including months when publication date follows month-end;
- values against BestFolio's selected release examples or its dated signals if available.

## 5. Validation gates

- Deterministic unit tests for vintage selection, 17-country diffusion, exact 50% threshold, missing observations, release dates after month-end, and both ticker variants.
- No look-ahead: only a release timestamp on or before the rebalance timestamp may be used.
- Matched 2006-04-28 to 2026-10-30 performance report with 10bp one-way costs and source-matching signal-day close execution, clearly separated from next-session execution.
- Compare against BestFolio's selected Link Original: 10.03% CAGR / 0.79 Sharpe / -33.70% daily MaxDD (Oct 30, 2026 snapshot). These are comparison targets, not tuning objectives.
- Preserve the revised-vintage strategy_ggce.py as a distinct comparison; its revised-data results must never be presented as first-release results.
