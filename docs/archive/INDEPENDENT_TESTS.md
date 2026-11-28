> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Independent tests of failing / ticketed strategies (2026-10-16, fix-exit1)

Each strategy that was failing or ticketed (STUDY_FAILURES.md, proposed_tickets.csv, DATA_GAPS.md) was run
**outside run_all_strategies.main** with `tools/indep_harness.py` on independently gathered data.

## Method
- Panel: frozen snapshot prices (`/workspace/testdata_snapshot`, prices as of 2026-10-15) plus any missing ticker
  fetched into `indep_data/prices/` from the Yahoo chart API (FMP `dividend-adjusted` fallback; key never printed).
- Builders: yfinance's crumb endpoint was rate-limited (HTTP 429) all night, so builders ran with
  `PYTHONPATH=tools/indep_shim` (test-only: `yfinance.download` routed to the public Yahoo chart API, same data).
  Rebuilt this way: substack_ohlc (SPY was missing), turtle_etf_ohlc, reliefgate_inputs (all-NaN ETF columns),
  regimes_macro_cache (FMP fallback had cut SPX to 2006; now 1970), vixterm_cache, soxlsoxs_cache, DBA_daily.csv,
  gspc_ohlc_cache.csv (vrba). Public sources: Shiller ie_data.xls from shillerdata.com (Yale URL times out) for rtrc;
  FRED via existing caches; Fama-French via existing caches; 13F/insider caches from the snapshot.
- Per mode: equity = cumprod(1 + sum(B.shift(1) * (X-1))), the runner convention; CAGR, max drawdown, first/last date.
- Sanity flags: extreme_cagr (>30%), negative_cagr (<-5%), extreme_dd (<-70%), stale_end (>45 days old), missing tickers,
  pit (point-in-time universe). Look-ahead: rerun on a panel cut at 70% of the history; weights before the cut must be
  identical (la_ok). Strategies that load their own data ignore the panel, so the test is inconclusive for them
  (la_na_selfloading). **No strategy showed a look-ahead difference.**
- At most 2 heavy runs at once. stockpick / stockpick_pit not rerun (paused by the President).

## Results (one row per strategy, all modes)
| Strategy | Result | CAGR range | Worst MaxDD | Dates | Flags | Error |
|---|---|---|---|---|---|---|
| atrtiming | 2/2 pass | 3.3%..4.7% | -46.9% | 1993-04-29..2026-10-15 | la_na_selfloading(2) |  |
| awesome | 2/2 pass | 6.3%..6.3% | -22.9% | 2007-05-30..2026-10-15 | la_ok(2) |  |
| bearfade | 60/60 pass | 1.8%..3.7% | -21.9% | 1999-01-04..2026-10-09 | missing:TBILL(60), la_na_selfloading(60) |  |
| bollinger | 3/3 pass | 0.9%..5.6% | -36.4% | 1993-02-26..2026-10-15 | la_na_selfloading(3) |  |
| buffetteffect | 3/3 pass | 9.4%..14.8% | -59.2% | 2013-08-15..2026-10-15 | pit(3) |  |
| canslim | 3/3 pass | -1.2%..0.0% | -22.6% | 2015-01-02..2026-10-15 | la_na_selfloading(3) |  |
| commdualmom | 24/24 pass | 2.1%..11.3% | -77.6% | 2007-04-30..2026-10-15 | extreme_dd(2), la_na_selfloading(24) |  |
| conservative | 2/2 pass | 8.6%..9.4% | -40.1% | 2018-04-02..2026-10-09 | pit(2) |  |
| crisisrot | 2/2 pass | 9.5%..9.9% | -43.0% | 2000-01-31..2026-10-09 | missing:TBILL(2), la_na_selfloading(2) |  |
| defcyc | 4/4 pass | 10.2%..15.7% | -44.6% | 1996-02-29..2026-10-15 | la_ok(2), la_na_selfloading(2) |  |
| divstreak | 1/1 pass | 11.2% | -65.6% | 1996-01-31..2026-10-15 | la_na_selfloading |  |
| dogsofthedow | 2/2 pass | 6.2%..6.3% | -21.9% | 2015-12-31..2026-09-30 | la_na_selfloading(2) |  |
| donchian_ma | 2/2 pass | 7.9%..8.0% | -38.2% | 1993-08-17..2026-10-15 | la_na_selfloading(2) |  |
| dualthrust | 3/3 pass | -6.3%..4.4% | -89.6% | 1993-01-29..2026-10-15 | negative_cagr, extreme_dd, la_na_selfloading(3) |  |
| electiondrift | 3/3 pass | 0.1%..0.4% | -3.3% | 1998-10-27..2026-10-16 | la_na_selfloading(3) |  |
| erptiming | 4/4 pass | 7.0%..8.7% | -45.6% | 1950-01-31..2026-09-30 | missing:BONDS/STOCKS(4), pit(4) |  |
| fidcycle | 1/1 pass | 9.7% | -48.2% | 1998-12-31..2026-10-09 | la_na_selfloading |  |
| goldencross | 1/1 pass | 12.2% | -56.4% | 1995-10-31..2026-10-15 | la_na_selfloading |  |
| heikinashi | 2/2 pass | 5.1%..7.5% | -33.5% | 2007-05-30..2026-10-15 | la_ok(2) |  |
| holygrail | 2/2 pass | 1.3%..2.5% | -16.4% | 1993-01-29..2026-10-15 | la_na_selfloading(2) |  |
| ichimoku | 2/2 pass | 5.1%..5.6% | -27.6% | 1993-04-14..2026-10-15 | la_na_selfloading(2) |  |
| insider | 3/3 pass | 6.8%..7.7% | -43.1% | 2007-05-30..2026-10-15 |  |  |
| istec | 2/2 pass | 0.6%..1.5% | -16.1% | 2014-02-28..2026-10-31 | pit(2) |  |
| ixtsm | 3/3 pass | 5.4%..9.1% | -24.5% | 2007-06-29..2026-10-15 | la_ok(3) |  |
| jetsholiday | 3/3 pass | 8.6%..16.6% | -32.9% | 2015-05-18..2026-10-16 | la_na_selfloading(3) |  |
| keltner | 3/3 pass | 3.6%..4.9% | -53.8% | 1993-01-29..2026-10-15 | la_na_selfloading(3) |  |
| mag7_regime | 1/1 pass | 15.0% | -36.0% | 2013-05-31..2026-10-15 | la_na_selfloading |  |
| minervini | 1/1 pass | 16.4% | -49.3% | 1995-10-31..2026-10-15 | la_na_selfloading |  |
| momentumseq | 4/4 pass | 1.3%..3.2% | -23.7% | 1993-04-27..2026-10-15 | la_na_selfloading(4) |  |
| naaim | 0/1 FAIL |  |  |  |  | RuntimeError: [ensure_cache] builder data/pull_naaim.py failed to produce naaim_exposure.csv (exit 1). Stderr tail: 016) |
| olps_meta | 5/5 pass | 10.5%..37.5% | -62.9% | 2015-01-02..2026-10-09 | pit(5), extreme_cagr |  |
| olps_relp | 2/2 pass | -25.3%..-0.9% | -99.2% | 2015-01-02..2026-10-09 | extreme_dd(2), pit(2), negative_cagr |  |
| oops | 3/3 pass | 2.6%..3.6% | -36.2% | 1993-01-29..2026-10-15 | la_na_selfloading(3) |  |
| oshaughnessy | 3/3 pass | 5.2%..22.6% | -45.2% | 2019-01-02..2026-10-15 | la_na_selfloading(3) |  |
| oshaughnessy_mlv | 2/2 pass | 8.0%..9.8% | -37.8% | 2019-01-02..2026-10-09 | pit(2) |  |
| parabolicsar | 2/2 pass | 2.8%..3.2% | -47.7% | 1993-01-29..2026-10-15 | la_na_selfloading(2) |  |
| qlib_tra | 3/3 pass | 12.9%..14.9% | -50.1% | 2018-02-01..2026-10-09 |  | prior rc=143 timeout; then tra_k1 12.92%/-47.47%, tra_k4 14.87%/-50.09%, TRAStacked mom50_tra20 14.04%/-35.18% |
| qvm | 1/1 pass | 13.0% | -57.4% | 1996-05-31..2026-10-15 | la_na_selfloading |  |
| ramp | 2/2 pass | 11.3%..13.4% | -31.9% | 2015-01-30..2026-10-15 | pit(2) |  |
| rangevoltiming | 1/1 pass | 12.2% | -40.5% | 2007-05-30..2026-10-15 | la_ok |  |
| regimes | 2/2 pass | 4.3%..10.9% | -38.1% | 2007-12-03..2026-08-31 | stale_end(2), missing:HML/RMW(2), la_na_selfloading(2) |  |
| reliefgate | 1/1 pass | 16.0% | -30.5% | 2011-05-16..2026-10-15 | la_na_selfloading |  |
| riskconscious | 2/2 pass | 7.1%..8.1% | -37.3% | 2016-02-29..2026-10-15 |  |  |
| rtrc | 1/1 pass | 3.8% | -55.2% | 2007-06-29..2026-10-15 | la_ok |  |
| sacevs | 2/2 pass | 8.4%..8.9% | -33.7% | 2007-05-31..2026-10-15 | la_ok(2) |  |
| sepplucic | 3/3 pass | 9.2%..12.8% | -28.3% | 2008-12-03..2026-10-16 | la_na_selfloading(3) |  |
| sgtrend | 1/1 pass | 7.2% | -36.4% | 1993-08-02..2026-10-13 | la_na_selfloading |  |
| shareholder_yield | 2/2 pass | 9.6%..10.9% | -46.1% | 2015-06-01..2026-10-09 | pit(2) |  |
| shootingstar | 2/2 pass | 8.4%..8.9% | -55.9% | 1993-04-27..2026-10-15 | la_na_selfloading(2) |  |
| soxlsoxspair | 8/8 pass | 2.4%..inf% | -3.8% | 2010-03-11..2026-10-15 | missing:VIX(8), la_ok(8), extreme_cagr(6) |  |
| spectralarb | 1/1 pass | -4.4% | -54.9% | 2016-02-29..2026-10-09 |  |  |
| stockmom3 | 18/18 pass | 10.2%..26.5% | -70.7% | 1996-01-31..2026-10-15 | pit(18), extreme_dd |  |
| streversal | 5/5 pass | -0.4%..13.6% | -60.1% | 2015-01-09..2026-10-09 | la_na_selfloading(5) |  |
| tango_fundtiming | 4/4 pass | -2.6%..6.8% | -53.7% | 2017-07-03..2026-10-09 | missing:BM, la_na_selfloading(4), missing:ROA |  |
| tco | 7/7 pass | -11.9%..10.6% | -96.3% | 2015-01-02..2026-10-09 | negative_cagr(2), extreme_dd(6), la_na_selfloading(7) |  |
| tlh_stock | 2/2 pass | 13.0%..13.4% | -34.8% | 2015-01-02..2026-10-15 | pit(2) |  |
| tqqquptrend | 0/1 FAIL |  |  |  |  | ValueError: equity too short (1) |
| trending_value | 2/2 pass | 8.9%..9.3% | -35.3% | 2015-09-01..2026-10-09 |  |  |
| ttmsqueeze | 2/2 pass | -1.5%..0.9% | -60.9% | 1993-04-27..2026-10-15 |  |  |
| turtle_multi | 4/4 pass | 1.3%..5.4% | -42.7% | 1993-03-08..2026-10-15 |  |  |
| turtlesoup | 4/4 pass | -3.6%..-0.2% | -75.0% | 1993-03-04..2026-10-15 | extreme_dd(2) |  |
| vcp | 2/2 pass | 3.4%..5.7% | -37.8% | 2015-05-29..2026-10-09 | pit(2) |  |
| vixbackward | 2/2 pass | 1.0%..13.0% | -38.7% | 2007-12-31..2026-10-15 | missing:VIX3M(2) |  |
| vixburst | 1/1 pass | -1.0% | -81.5% | 1993-12-30..2026-10-15 | extreme_dd, missing:VIX |  |
| vixterm | 4/4 pass | 5.5%..13.8% | -30.9% | 2011-01-04..2026-10-15 | missing:VIX3M(4) |  |
| volcarry | 1/1 pass | 1.4% | -42.5% | 2013-11-19..2026-10-16 |  |  |
| vrba | 3/3 pass | 10.5%..10.7% | -33.7% | 2014-05-28..2026-10-15 |  |  |
| waffr | 1/1 pass | 13.0% | -52.4% | 1996-03-29..2026-10-15 |  |  |
| weinstein | 2/2 pass | 0.3%..9.6% | -40.5% | 2015-09-30..2026-10-09 | pit(2) |  |
| xsmom | 10/10 pass | -23.9%..3.5% | -100.0% | 1996-02-01..2026-10-15 | extreme_dd(6), negative_cagr(2) |  |

## Fixes pushed (73a7810)
turtlesoup, turtle_multi (run() passed a close panel as OHLC), sacevs (duplicate months after month-end relabel of
macro inputs), oshaughnessy_mlv (KeyError after 9c7781b relabel; match fundamentals by month), commdualmom
(header-only cache treated as data). soxlsoxspair was fixed in parallel upstream (FX-SOXL-01); upstream version kept.

## Still open (ticket)
- **naaim**: Internet Archive CDX still down (SSL EOF); live naaim.org chart only covers 2024-01..2026-07. Needs manual xlsx.
- **tqqquptrend**: MATE inception Dec 2025, so too little history. This is inherent to the paper's universe and needs an owner decision.
- **rtrc**: builder needs the shillerdata.com URL (Yale times out). The URL is a hosted blob that could change, so the fix is ticketed, not hard-coded.
- **istec / rtrc**: the last monthly bar is labelled 2026-10-31 (a future calendar date for a partial month). This is a labelling issue, not return look-ahead, and it falls under the month-end decision.
- **vrba**: calls yf.Ticker at run time when gspc_ohlc_cache.csv is missing; works once the cache exists.
- **Plausible but extreme**: xsmom short-only (-99.98% DD), tco1 (-96% DD, OLPS mean reversion with costs), dualthrust_spy (-89.5%), vixburst (-81.5%), turtlesoup short modes (-75%). These match the strategies' known behaviour; no bug was found.
- **Survivorship / hindsight**: mag7_regime (hindsight-selected names) and defcyc (current S&P members); both are documented in their files.
- **Heavy, long-running**: qlib_tra **DONE** 3/3 pass (after prior rc=143 timeout); olps_pattern, mlrank and metatrader_nn also finished (see Heavy runs).

## Heavy runs (added 2026-10-16 ~1:55 AM PT, no look-ahead rerun)
| Strategy | Result | CAGR | Worst MaxDD | Dates | Flags |
|---|---|---|---|---|---|
| olps_meta | 5/5 pass | 10.5%..37.5% | -62.9% | 2015..2026-10-09 | extreme CAGR; survivorship ticket open |
| olps_relp | 2/2 pass | -25.3%..-0.9% | -99.2% | 2015..2026-10-09 | extreme DD |
| olps_pattern | 12/12 pass (finished in under 90 min) | 10.4% (bh) / 23.5% (all 10 others) | -75.9% | 2015-01-02..2026-10-09 | **SUSPECT: bk/bnn/bsemi/bmark/bgv at w5 and w10 return identical equity, so algorithm and window are likely ignored. Ticketed** |
| mlrank | 10/10 pass | 4.4%..17.4% | -58.8% | 2016-02..2026-10-09 | none |
| metatrader_nn | 1/1 pass | 10.6% | -14.4% | 2012-05-18..2026-10-15 | none |
| qlib_tra | 3/3 pass (after rc=143 timeout) | tra_k1 12.92% / tra_k4 14.87% / mom50_tra20 14.04% | -47.5%..-50.1% | 2018-02-01..2026-10-09 | walk-forward TRA refits; sp500_ohlcv present |
| soxlsoxspair (after FX-INDEP-02) | 8/8 pass | 0.6%..3.2% | -5.4% | 2010-03-11..2026-10-15 | inf CAGR fixed |
