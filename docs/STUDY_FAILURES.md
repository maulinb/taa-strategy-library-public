> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Clean-build study failures (fix-exit1)

Branch `fix-exit1` (based on `fix-duplicate-columns`). Side runs in /workspace/dupcol-fix,
one strategy at a time, `SKIP_PLOTS=1 python run_all_strategies.py --strategy NAME`.
Tickets: `docs/DUPCOL_PROPOSED_TICKETS.csv` (proposed, not filed in problem_reports.db — both retired 2026-10-16; GitHub Issues is the system of record).

| Strategy | Error | Root cause | Status | Commit | Side run |
|---|---|---|---|---|---|
| caa, carry, commodityvalue, conover, crisisalpha, dms_triad, dmsblends, dmsglobalnav, fx_safehaven, hymom, ivy, libmeta, lmms, multifactor_risk, piardseasonality, pragmaticaa, sector_salotra, sinalittle, tacticalyield, tlh, treasurymedian, vaa8 | Data must be 1-dimensional | load_prices_with_fallback returned whole cache panel; runner concat duplicated columns | Fixed | 2fc2438 (+55d6a66 cache lock) | all pass |
| bll1992 | Data must be 1-dimensional, then french_rf_daily missing | dup-column; then direct cache read | Fixed | 2fc2438, 66c248e | pass (10 modes) |
| russelldms, goldxmomentum, mctriplet, dmsltgain | weights do not sum to 1 | per-column ffill of NaN monthly frame leaks last month's holding | Fixed | bb15088 | pass |
| triplet15x | monthly weights do not sum to 1 | NaN warm-up rows passed `<= 0` skip, LETFs placed | Fixed | ced7cf5 | pass (16.64% CAGR, Sharpe 1.09) |
| virag | KeyError 'CASH' | synthetic CASH added only to monthly copy | Fixed | 7b7617f | pass (4 modes, CAGR 6.1-8.2%) |
| bearfade | vix_cache.csv not found | direct read, no ensure_cache | Fixed code; blocked by Yahoo 429 | c4cb2ad | fails: builder rate-limited |
| awesome, bollinger, dualthrust | turtle_etf_ohlc.parquet missing / builder crash | direct read; builder crashed on empty download | Fixed code; blocked by Yahoo 429 | c4cb2ad | fails: builder rate-limited |
| atrtiming, donchian_ma | KeyError 'High_SPY' | substack_ohlc builder wrote partial cache without SPY | Builder fixed; cache rebuild ticketed | c4cb2ad | not rerun (needs rebuild) |
| xsmom, weinstein, vcp (p2) | FileNotFoundError cache | direct read, no ensure_cache; caches unbuilt in both copies | Fixed code; build ticketed | 9b91a60 | not run (heavy S&P download) |
| waffr (p2) | sp500_pit_prices.parquet missing | cache unbuilt in both copies (uses ensure_cache already) | Ticketed | - | - |
| qlib_tra | sp500_ohlcv.parquet missing | cache unbuilt | Fixed (cache present; indep 3/3 pass FX-INDEP-05) | indep docs | tra_k1 12.92%, tra_k4 14.87%, mom50_tra20 14.04% |
| trending_value (p2) | 0 tickers | self-loading stock picker, no panel tickers | Fixed (required_tickers -> SPY) | this commit | pass: tv_25 9.72%/0.41, tv_50 9.52%/0.38 |
| zakamulin_indrot | 0 tickers | required_tickers() returned []; _load would also treat a runner panel as the industry panel | Fixed (required_tickers -> SPY; _load ignores SPY-only placeholder) | this commit | pass: longonly 11.52%/0.70, longshort 0.55%/0.03 |
| tqqquptrend | equity too short after trim (12) | MATE inception Dec 2025 | Ticketed | - | - |
| buffetteffect | timeout (124) | 13F cache built at run time | Ticketed | - | - |
| calluzzo_mom, mattei_mom | no attribute 'step' | class lacks run() | Fixed | 50cfd67 | pass (3/3, 4/4 modes) |
| gtt | run() missing econ_dict | registry path lacks econ data | Fixed | f77366a | pass (original, redux) |
| erptiming | 0 tickers | STOCKS/BONDS pseudo-tickers; self-loading | Fixed (required_tickers -> SPY; run ignores S) | this commit | pass: 4 modes, CAGR 7.0-8.7%, Sharpe 0.85-0.96 |
| commdualmom | 0 tickers | bypasses panel, non-AlgoResult | Ticketed | - | - |
| fxhedge | fredmd_current.csv not found | direct read, no ensure_cache | Fixed | 66c248e | pass (11.24% / 0.64) |
| ichimoku, heikinashi | no valid weights / IndexError | empty turtle_etf_ohlc.parquet in clean-build; direct reads | Fixed code (+ keltner, momentumseq, parabolicsar, shootingstar, ttmsqueeze, vixburst); rebuild ticketed | 66c248e | fails: Yahoo 429 |
| holygrail | turtle builder failed | same cache | Ticketed (cache rebuild) | c4cb2ad | - |
| electiondrift | UDN not in panel | UDN never downloaded | Ticketed | - | ief mode passes |
| tlh_stock (p2) | No sp500 members on 1980-01-02 | inception before membership data | Ticketed | - | - |
| tco, tango_fundtiming, streversal (p2) | sp500_ohlcv missing | unbuilt cache | Ticketed | - | - |
| tqxdiversifier (p2) | ambiguous truth value | dup-column (p2 snapshot predates fix) | Covered by 2fc2438 | 2fc2438 | - |
| istec | Data must be 1-dimensional, then 'no live weights' | dup-column; then header-only vixterm_cache.csv | Dup fixed; builder fixed; offline path FX-ISTEC-02 (`8c13f80`) | 2fc2438, 6dfbd50, 8c13f80 | fails live: empty cache (Yahoo 429); snapshot pass 2026-10-16 (istec_full 1.51%, istec_notail 0.59%; FX-ISTEC-02 match) |
| insider | timeout (124) | cache build inside run | Ticketed | - | - |
| stockpick_pit (p2) | timeout (124) | slow multi-mode PIT run | Ticketed | - | - |
| ixtsm | Data must be 1-dimensional, then KeyError '^OVX' | dup-column; then ^OVX not in panel | Dup fixed; data ticketed | 2fc2438 | fails: ^OVX missing |
| jetsholiday | usecols JETS not found | JETS not in panel; direct CSV read | Ticketed | - | - |
| keltner | no valid weights | empty turtle_etf_ohlc.parquet in clean-build | Code routed (66c248e); rebuild ticketed | 66c248e | - |
| momentumseq | import: turtle builder failed | turtle_etf_ohlc build rate-limited | Builder fixed (c4cb2ad); rebuild ticketed | c4cb2ad | - |
| naaim | import: pull_naaim failed | web.archive.org unreachable (SSL EOF) | Ticketed (manual xlsx) | - | builder fails in side copy too |
| nrtz | Data must be 1-dimensional | dup-column | Fixed | 2fc2438 | pass (4 modes, CAGR 8.8-10.3%) |
| oops | turtle builder failed | turtle_etf_ohlc rate-limited | Builder fixed; rebuild ticketed | c4cb2ad | - |
| parabolicsar | turtle_etf_ohlc missing/empty | turtle cache rate-limited | Builder fixed; rebuild ticketed | c4cb2ad | - |
| stockpick (p2) | timeout (124) | slow multi-mode stock-picker (same as stockpick_pit) | Ticketed (runtime budget) | - | - |
| spectralarb | S&P PIT/OHLCV cache missing | unbuilt cache (dev team adding ensure_cache) | Ticketed (cache build) | - | - |
| soxlsoxspair (p2) | KeyError ['VIX'] | panel has ^VIX not VIX; RF only in _load_panel | Fixed (map ^VIX/RF on runner panel) | 6ea784c | snapshot 8/8 OK, CAGRs ~docstring |
| reliefgate | no valid group scores | reliefgate_inputs.csv has all-NaN ETF columns (rate-limited build) | Builder fixed; rebuild ticketed | f55ebfb | builder now refuses partial output |
| rtrc | import: build_rtrc_cache failed | Shiller ie_data.xls GET times out (Yale) | Ticketed | - | builder fails in side copy too |
| sector_blacklitterman | Data must be 1-dimensional | dup-column | Fixed (rerun pending) | 2fc2438 | - |
| sacevs | import: sacevs earnings builder failed | Yahoo 429 | Ticketed | - | - |
| sector_zarattini | sector_etf_prices_11.parquet not found | direct cache read | Dev team ensure_cache sweep | - | - |
| spfrecession | spf_recession_tbond file not found | direct cache read | Dev team ensure_cache sweep | - | - |
| tsmboundaries | yieldcurve_spread.csv not found | direct cache read | Dev team ensure_cache sweep | - | - |
| sgtrend | 0 tickers, then KeyError Timestamp(1993-02-28) | no panel tickers; slow-MA/vol month-end frames start later than fast-MA months | Fixed (required_tickers -> SPY; reindex ms_m/v_m to months) | this commit | pass: 7.19% CAGR, Sharpe 0.48 |
| sepplucic | 0 tickers | run(price_df) signature, returns SeppLucicResults not AlgoResult | Ticketed (consolidated self-loading ticket; not a clear-cut required_tickers fix) | - | - |
| vixbackward | vix3m builder failed; then Index has no to_period | builder wrote header-only cache on rate-limited download | Builder fixed; rebuild ticketed (builder-audit ticket) | 0ae79fa | builder now refuses empty output |
| volcarry | Data must be 1-dimensional | dup-column | Fixed (rerun pending) | 2fc2438 | - |
| vixterm | Index has no to_period | header-only vixterm/vix3m cache (rate-limited build) | Builders fixed; live rebuild ticketed | 6dfbd50 | snapshot pass 2026-10-16 (4 modes) |
| vrba | YFRateLimitError | strategy calls yfinance directly at run time (no cache) | Ticketed | - | - |
| shareholder_yield | S&P PIT/OHLCV cache missing | unbuilt cache (dev team adding ensure_cache) | Ticketed (cache build) | - | - |
| robeco_dsa, sector_andreu | Data must be 1-dimensional | dup-column (load_prices_with_fallback panel) | Fixed | 2fc2438 | pass (robeco 7.61%/0.89; andreu_mom 15.97%/0.82) |
| turtlesoup, turtle_multi | pull_turtle_etf_ohlc.py exit 1 | turtle ETF OHLC builder fails (empty turtle cache) | Ticketed (existing turtle cache ticket) | - | - |
| rangevoltiming | pull_sgtrend_etf_ohlc.py exit 1 | sgtrend ETF OHLC builder fails (same as sgtrend) | Ticketed (existing sgtrend/self-loading ticket) | - | - |
| sectordef | IndexError: index 0 out of bounds (empty weights) | runner passes only registry tickers (BIL); _prepare used that panel, no sector ETFs -> all-zero weights. Also standalone: sector_pe builder needs sp500_constituents.csv | Fixed (panel fallback); builder ordering ticketed | this commit | pass, 5 modes (spread_lo 4.73%/0.63, combined 5.17%/0.33) |
| brodt_regime | Data must be 1-dimensional | dup-column | Fixed | 2fc2438 | pass (top3_ew 9.41%/1.24) |
| sector_sassetti, sector_sarwar, sector_asalpha | KeyError: None of [XL...] in columns | runner panel has only registry tickers; _prepare used it; also load_sector_panel needs a parquet clean builds lack | Fixed (_with_sector_panel + cache fallback) | this commit | pass (sassetti 8.25/9.42/7.89%, sarwar 10.40/9.55/0.25%, asalpha 10.72%) |
| canslim | insufficient data (0 tickers) | MODE_REGISTRY maps to class, no config tickers -> empty runner panel | Partly fixed (required_tickers -> BIL); now fails on missing sp500/sp600_ohlcv.parquet | this commit | fail: S&P OHLCV cache missing (existing S&P cache ticket, dev team ensure_cache) |
| fxcondmom | Data must be 1-dimensional (study); 0 tickers after dup fix | currency codes are not tickers; runner panel empty | Fixed (required_tickers -> SPY; run self-loads) | this commit | pass (4 modes, e.g. fd 3.23%/0.32) |
| dogsofthedow | insufficient data (0 tickers) | self-loading, no panel tickers | Partly fixed (required_tickers); now missing divyield_ttm.csv / dow30 caches | this commit | fail: missing cache (dev team ensure_cache) |
| riskconscious, divstreak, conservative | missing dow30_ohlcv.parquet / sp500_pit_prices.parquet / sp500_ohlcv.parquet (conservative KeyError in study, FileNotFound locally) | unbuilt S&P/Dow caches (onboarding gap) | Ticketed (existing S&P cache ticket; dev team ensure_cache) | - | fail locally, same cause |
| crisisrot, fidcycle, defcyc, regimes | sector ETF / regimes macro builder exit 1 | Yahoo HTTP 429 rate limit (transient); regimes builder then IndexErrors on empty frame | Ticketed (run-time Yahoo ticket + regimes builder ticket) | - | rerun 19:04 still 429; retry later |
| goldencross | missing sp500_pit_prices.parquet / sp500_prices.parquet | unbuilt S&P cache (onboarding gap) | Ticketed (existing S&P cache ticket) | - | fail locally, same cause |
| ramp | pull_regime_proxies.py exit 1 | regime proxies builder fails (Yahoo 429 window, same as sector/regimes builders) | Ticketed (run-time Yahoo ticket) | - | local rerun hung >5 min during 429, killed |
| indmom | missing sector_etf_prices_11.parquet | load_sector_panel needs parquet clean builds lack | Fixed (shared-cache fallback) | this commit | pass (top3_6m 8.60%/0.58, top3_12m 9.03%/0.61) |
| mlrank | insufficient data (0 tickers) | self-loading, no panel tickers | Fixed (required_tickers -> SPY) | this commit | mlrank_ridge pass 16.49%/0.49; xgb mode still running when the rerun was stopped |
| mag7_regime, minervini | AssertionError (bare) / missing sp500_pit_prices.parquet | S&P cache gap; mag7 returned all-zero B then AlgoResult assert | mag7 raise-path Fixed (FX-MAG7-01); minervini / S&P cache still ticketed | f32c639 (mag7) | mag7 raise smoke OK; success path unchanged |
| oshaughnessy | insufficient data (0 tickers) | self-loading, no panel tickers; added required_tickers() -> ["SPY"] (same as mlrank) | Fixed | (this commit) | pass: cornerstone_value 9.65% CAGR/0.52 Sharpe, cornerstone_growth 9.93%/0.46, tiny_titans 18.76%/0.62 |
| crisisrot, fidcycle, defcyc, regimes, ramp (retry) | builders exit 1 | yfinance crumb 429 persists (chart API 200) | Ticketed (Yahoo-only builders ticket, high) | - | builder retry 19:22 failed |
| olps_relp | timeout (15 min) | slow OLPS modes (relp_adap1 completed); performance, not data | Handed to code-bug worker (N-Z) | - | - |
| olps_meta | timeout (15 min) | slow OLPS meta modes (onu completed); performance, not data | Handed to code-bug worker (N-Z) | - | - |
| olps_pattern | timeout (15 min) | slow OLPS pattern modes (bh_w5 completed); performance, not data | Handed to code-bug worker (N-Z) | - | - |
| awesome, heikinashi | KeyError on 1993 timestamps | rets.loc[B.index]: weights from turtle OHLC start 1993, runner panel starts later after dropna | Fixed (align on shared dates) | d6cbb58 | pass (awesome 7.29%/0.68; ha_maru3 6.22%/0.60; ha_maru1 9.31%/0.73) |
| sector_blacklitterman | missing sector_etf_prices_11.parquet | parquet-only loader; runner panel lacks sectors | Fixed (shared-cache fallback) | 217b836 | pass (bl_sector 12.34%/0.87) |
| mlrank (long rerun) | timeout at 900 s in study rerun | slow ML modes, not a data bug | Partly verified | - | 50-min rerun: ridge 16.49%/0.49 and xgb 12.78%/0.40 pass; process SIGKILLed (exit 137) ~35 min in, during the 3rd of 6 modes (ensemble). Remaining 4 modes unverified. |

## Possible overlap with dev team ensure_cache fix
These files had direct cache reads switched to ensure_cache() on fix-exit1 (commits c4cb2ad, 9b91a60, 66c248e). Reconcile before merging; no further ensure_cache edits will be made here.

- `strategy_awesome.py`
- `strategy_bearfade.py`
- `strategy_bll1992.py`
- `strategy_bollinger.py`
- `strategy_fxhedge.py`
- `strategy_heikinashi.py`
- `strategy_ichimoku.py`
- `strategy_keltner.py`
- `strategy_momentumseq.py`
- `strategy_parabolicsar.py`
- `strategy_shootingstar.py`
- `strategy_ttmsqueeze.py`
- `strategy_vcp.py`
- `strategy_vixburst.py`
- `strategy_weinstein.py`
- `strategy_xsmom.py`

c4cb2ad also changed the builders `data/pull_turtle_etf_ohlc.py` and `data/pull_substack_ohlc.py`, which now refuse to write empty or partial caches. Those builder changes don't overlap with the ensure_cache sweep.

## Log
- 2026-10-15 16:50 PT: dup-column fix 2fc2438; 10 then 12 reruns pass.
_Note: entries 17:46-18:31 corrected (were ~1.5h fast); times now match commit times, PT._
- 2026-10-15 17:05 PT: cache lock/atomic write 55d6a66 after side-copy CSV corruption.
- 2026-10-15 17:20 PT: weight-sum ffill fix bb15088 (4 strategies pass).
- 2026-10-15 17:50 PT: cache routing/builder fixes c4cb2ad; virag 7b7617f; triplet15x ced7cf5; p2 ensure_cache 9b91a60; 7 new tickets.
- 2026-10-15 17:46 PT: 66c248e ensure_cache routing for 10 more strategies; bll1992/fxhedge pass; 6 tickets (electiondrift, empty turtle cache, tlh_stock, p2 notes).
- 2026-10-15 17:56 PT: stopped ensure_cache edits (dev team sweep); listed overlap; ticket for fundamentals_pit_annual.csv builder.
- 2026-10-15 17:59 PT: istec, insider, stockpick_pit triaged; vixterm builder fix 6dfbd50; 3 tickets.
- 2026-10-15 18:00 PT: ixtsm, jetsholiday triaged; missing-ticker ticket.
- 2026-10-15 18:00 PT: keltner -> empty turtle cache (existing ticket).
- 2026-10-15 18:07 PT: momentumseq -> turtle cache (existing ticket).
- 2026-10-15 18:10 PT: naaim triaged (Archive outage), ticket.
- 2026-10-15 18:10 PT: nrtz passes with dup fix; oops -> turtle cache.
- 2026-10-15 18:24 PT: parabolicsar, stockpick, spectralarb, soxlsoxspair triaged; SoxlSoxs ticket.
- 2026-10-15 18:24 PT: reliefgate builder fix; builder-audit ticket.
- 2026-10-15 18:29 PT: rtrc triaged (Yale download timeout).
- 2026-10-15 18:29 PT: 7 more triaged; consolidated self-loading runner ticket.
- 2026-10-15 18:30 PT: vixbackward builder fix 0ae79fa.
- 2026-10-15 18:31 PT: volcarry, vixterm, vrba triaged; run-time Yahoo ticket.
- 2026-10-15 18:43 PT: auto-triaged: shareholder_yield.

- 2026-10-15 18:48 PT: robeco_dsa, sector_andreu pass with dup fix; turtlesoup, turtle_multi, rangevoltiming -> existing builder tickets.
- 2026-10-15 18:52 PT: sectordef fixed (_prepare uses sector panel when runner panel lacks XL*); pull_sector_pe constituents ticket.
- 2026-10-15 19:03 PT: brodt_regime passes with dup fix; sassetti/sarwar/asalpha fixed (sector panel fallback); canslim required_tickers, then blocked on S&P OHLCV cache.
- 2026-10-15 19:05 PT: fxcondmom fixed; dogsofthedow partly; riskconscious/divstreak/conservative -> S&P caches; crisisrot/fidcycle/defcyc/regimes -> Yahoo 429; regimes builder ticket.
- 2026-10-15 19:05 PT: goldencross -> S&P cache.
- 2026-10-15 19:11 PT: ramp -> regime_proxies builder (Yahoo 429).
- 2026-10-15 19:20 PT: indmom fixed (sector panel fallback).
- 2026-10-15 19:20 PT: mlrank required_tickers fix.
- 2026-10-15 19:20 PT: mag7_regime, minervini -> S&P cache; bare-assert ticket.
- 2026-10-15 19:20 PT: oshaughnessy triaged, handed to fixer-code2.
- 2026-10-15 19:21 PT: retried 4 Yahoo builders, still 429; ticket with shared-cache fallback.
- 2026-10-15 19:20 PT (corrected from 19:40): oshaughnessy fixed (required_tickers), all 3 modes pass (fixer-code2). Other N-Z failures are data/cache or already fixed/ticketed; no further N-Z code bugs open.
- 2026-10-15 19:23 PT: calluzzo_mom, mattei_mom FIXED (50cfd67). Error: AttributeError 'object has no attribute step'. Cause: classes defined only _compute_monthly_weights(data) calling a nonexistent data.investable_universe; base Algo.run fell through to step(). Fix: added run_daily_direct/run (decision-date weights, runner shifts per Convention A), month-ends = last trading day. Test: calluzzo 3/3 modes pass (CAGR 7.3/5.5/4.7%), mattei 4/4 pass (CAGR 15.0/9.9/10.0/10.1%). Ruff clean.
- 2026-10-15 19:24 PT: gtt FIXED (f77366a). Error: TypeError GTT_Strategy.run() missing 'econ_dict'. Cause: registry path calls run(prices) but run required FRED econ data that only the bespoke runner block supplied. Fix: econ_dict optional; loads RRSFS/INDPRO/UNRATE via load_fred_with_fallback (same as bespoke block); panel restricted to risky/safe assets. Test: original CAGR 11.50% (identical to bespoke), redux 11.67%. Ruff clean.
- 2026-10-15 19:27 PT: Duplicate-column rerun on fix-exit1 @ 0c16d81 (2fc2438 + 55d6a66 already contained; no merge needed). 23 of 26 FIXED (pass, all modes): bll1992, brodt_regime, caa, carry, commodityvalue, conover, crisisalpha, dms_triad, dmsblends, dmsglobalnav, fx_safehaven, fxcondmom, hymom, ivy, ixtsm, libmeta, lmms, multifactor_risk, nrtz, pragmaticaa, robeco_dsa, sector_andreu, tqxdiversifier.
- 2026-10-15 19:27 PT: istec TICKETED. Dup-column error gone; now 'RuntimeError: istec: no live weights' for istec_full/istec_notail although SPY/EFA/TLT/IEF/VIXM are all in the panel. Cause unconfirmed (likely VIXM short history or warmup logic); needs diagnosis.
- 2026-10-15 19:27 PT: tango_fundtiming TICKETED (data). Dup-column error gone; now 'no formation produced legs' (bm/ep/roa) and IndexError (gp) from empty fundamentals_ttm_pit.parquet input; owned by data worker.
- 2026-10-15 19:27 PT: volcarry TICKETED (data). Dup-column error gone; now volcarry_etf_cache.csv builder fails on Yahoo rate limit.
- 2026-10-15 19:27 PT: Review flag: dmsblends DMSLowkey CAGR 25.2% / Sharpe 2.54 looks implausibly high; check for look-ahead.
- 2026-10-15 19:25 PT: required_tickers pattern applied: trending_value, zakamulin_indrot, erptiming, sgtrend fixed and pass. sepplucic and commdualmom stay ticketed (non-standard run()/result type). canslim, dogsofthedow remain blocked on data (already logged).
- 2026-10-15 19:47 PT: QF-10 kmeansregime FIXED (aca2608). Error: optimizer failed 6x/run ('matmul: Input operand 1 does not have enough dimensions'). Real cause: in 2005 only 1 month of joint history for all 5 assets, so np.cov(1 row) collapsed and the optimizer crashed. The documented np.atleast_2d fix alone was not enough (error just became a shape mismatch). Fix: atleast_1d/2d + shape check in _max_sharpe; years with <= n_assets months of joint history use explicit, logged equal weight; pre-backtest years skipped. Rerun: 0 optimizer errors, CAGR 5.98% / Sharpe 0.76 before and after (fallback was already equal weight).
- 2026-10-15 19:47 PT: QF-11 profitability/qvm FIXED (aca2608). fundamentals_pit_annual.csv was present and valid (330 symbols); the 0.00% runs came from the runner's price panel missing S&P 500 names (Yahoo 429), not the file. Added data/build_fundamentals_pit_annual.py (adapted from pull_fundamentals_pit.py, period=annual, same schema; 3-symbol test matched existing values exactly), registered in ensure_cache, routed both strategies through ensure_cache, and both now raise when the panel is empty or no rebalance produces holdings. Rerun: profitability opinc_assets -4.23% / Sharpe -0.19, oird_assets -3.00% / -0.14, oird_ls 0.65% / 0.06; qvm_base 6.54% / 0.35 (avg 4 names). Full builder pull not run (existing file kept).
- 2026-10-15 19:28 PT: olps_relp timeout triaged.
- 2026-10-15 19:43 PT: olps_meta timeout triaged.
- 2026-10-15 19:44 PT: olps_pattern timeout triaged.
- 2026-10-15 20:15 PT: DATA-GAP RERUN (/workspace/data-build @ abe9694 + this commit). Caches: dev-team shared sp500_ohlcv.parquet (58 MB), sp500_pit_prices.parquet (1450x389), fundamentals_ttm_pit.parquet (129x27235, 2016-01..2026-09), thirteenf_events.csv (11015 rows); built here: insider_opportunistic.csv (60 quarters 2008Q4-2026Q3, 964 opportunistic buys / 64 symbols), thirteenf_prices.parquet (3576x3685, 2013+, via new pull_13f.py --prices-only); membership, dow30_ohlcv, divyield_ttm, insider_transactions reused from the clean-build seed.
- 2026-10-15 20:15 PT: FIXED by data alone (pass, all modes): xsmom, weinstein, tco, streversal, canslim, minervini, goldencross, qvm, trending_value, dogsofthedow, riskconscious, insider, buffetteffect.
- 2026-10-15 20:15 PT: FIXED (data + code): vcp, shareholder_yield, conservative, tlh_stock, stockpick/stockpick_pit — added required_tickers()->["SPY"]; source scan picked up the string "CAGR" (a real Yahoo ticker) so the PIT SPY injection never fired -> "insufficient data (0 tickers)". conservative also: vol36 panel reindexed to months (KeyError 2016-03-31). tlh_stock: clip runner panel to 2015+ ("No sp500 members on 1980-01-02"). tango_fundtiming: run() now self-loads S&P OHLCV (runner ETF panel had no members -> "no formation produced legs"); all 4 modes pass.
- 2026-10-15 20:15 PT: mag7_regime BLOCKED (data). sp500_prices.parquet seed has 114 all-NaN columns incl. AAPL/AMZN (builder wrote a rate-limited Yahoo batch silently) -> no weights -> bare AssertionError in AlgoResult. pull_sp500_prices.py fixed: retry empty batches, refuse to write silent NaN panels, new --repair mode re-downloads only empty columns. Repair blocked by Yahoo 429 at time of writing.

- 2026-10-15 20:09 PT: Clean-build study FINAL. 517 strategies: 399 pass, 110 fail, 8 timeout. Merged CSV: `docs/study_results/strategy_study_merged.csv`.
- 2026-10-15 20:09 PT: Full quality sweep report logged at `docs/FULL_QUALITY.md` (report-only; High items open/ticketed, not fixed on this commit). Top High: (1) runner silently drops failed downloads and failed strategies; (2) `lazy_portfolios.py` 58 repeated dict keys (F601); (3) `data_loader.py:94` can wipe already-cached tickers on merge failure; (4) hardcoded `/Users/maulin` and `/tmp` paths in utils/strategies/dashboard; (5) canslim/defcyc B023 loop-variable/closure bugs. Also: silent swallows in 21 strategy files, `run()` ignores shared prices in 114 files, 8 `run()` signature variants.

## Final rerun summary (20:19 PT, fix-exit1 incl. main merge abe9694)

Strategies marked Fixed in this log but failing in strategy_study_merged.csv (517 rows: 399 pass, 110 fail, 8 timeout): 62. Reran 58, skipped 4 (data-build worker).
Result: 51 pass, 6 fail, 1 timeout. Yahoo builders retried once (20:19 PT): pull_sector_etf_11, pull_sector_etf_6, pull_regimes_macro, pull_regime_proxies all still exit 1 (yfinance 429).

| Strategy | Merged-study status | Status now | Note |
|---|---|---|---|
| awesome | fail | fail |  KeyError: "[Timestamp('1993-03-18 00:00:00'), Timestamp('1993-03-19 00:00:00'), Timestamp('1993-03-22 00:00:0 |
| bearfade | fail | fail |  RuntimeError: [ensure_cache] builder data/pull_vix_cache.py failed to produce vix_cache.csv (exit 1). Stderr  |
| bll1992 | fail | pass | - |
| bollinger | fail | pass | - |
| brodt_regime | fail | pass | - |
| caa | fail | pass | - |
| calluzzo_mom | fail | pass | - |
| canslim | fail | skipped (data-build worker: S&P/Dow/fundamentals) | - |
| carry | fail | pass | - |
| commodityvalue | fail | pass | - |
| conover | fail | pass | - |
| crisisalpha | fail | pass | - |
| dms_triad | fail | pass | - |
| dmsblends | fail | pass | - |
| dmsglobalnav | fail | pass | - |
| dmsltgain | fail | pass | - |
| dogsofthedow | fail | skipped (data-build worker: S&P/Dow/fundamentals) | - |
| dualthrust | fail | pass | - |
| erptiming | fail | pass | - |
| fx_safehaven | fail | pass | - |
| fxcondmom | fail | pass | - |
| fxhedge | fail | pass | - |
| goldxmomentum | fail | pass | - |
| gtt | fail | pass | - |
| heikinashi | fail | fail |  KeyError: "[Timestamp('1993-01-29 00:00:00'), Timestamp('1993-02-01 00:00:00'), Timestamp('1993-02-02 00:00:0 |
| hymom | fail | pass | - |
| ichimoku | fail | pass | - |
| indmom | fail | pass | - |
| ivy | fail | pass | - |
| libmeta | fail | pass | - |
| lmms | fail | pass | - |
| mattei_mom | fail | pass | - |
| mctriplet | fail | pass | - |
| mlrank | fail | timeout (900 s) | slow ML modes |
| multifactor_risk | fail | pass | - |
| nrtz | fail | pass | - |
| oshaughnessy | fail | skipped (data-build worker: S&P/Dow/fundamentals) | - |
| piardseasonality | fail | pass | - |
| pragmaticaa | fail | pass | - |
| robeco_dsa | fail | pass | - |
| russelldms | fail | pass | - |
| sector_andreu | fail | pass | - |
| sector_asalpha | fail | pass | - |
| sector_blacklitterman | fail | fail |  FileNotFoundError: [Errno 2] No such file or directory: '/workspace/dupcol-fix/data/sector_etf_prices_11.parq |
| sector_salotra | fail | pass | - |
| sector_sarwar | fail | pass | - |
| sector_sassetti | fail | pass | - |
| sectordef | fail | pass | - |
| sgtrend | fail | fail |  RuntimeError: [ensure_cache] builder data/pull_sgtrend_etf_ohlc.py failed to produce sgtrend_etf_ohlc.parquet |
| sinalittle | fail | pass | - |
| tacticalyield | fail | pass | - |
| tlh | fail | pass | - |
| treasurymedian | fail | pass | - |
| trending_value | fail | skipped (data-build worker: S&P/Dow/fundamentals) | - |
| triplet15x | fail | pass | - |
| vaa8 | fail | pass | - |
| vcp | fail | pass | - |
| virag | fail | pass | - |
| volcarry | fail | fail |  RuntimeError: [ensure_cache] builder data/pull_volcarry_cache.py failed to produce volcarry_etf_cache.csv (ex |
| weinstein | fail | pass | - |
| xsmom | fail | pass | - |
| zakamulin_indrot | fail | pass | - |

## Lint cleanup (2026-10-15, ~8:00–8:40 PM PT)

Ruff: **1,715 → 0** findings (47 justified `# noqa` comments with reasons).

| Rule | Before | After | How |
|---|---|---|---|
| I001 | 529 | 0 | ruff --fix (safe) |
| W293/W291/W292 | 207/57/21 | 0 | ruff --fix; docstring trailing spaces stripped by hand (AST identical modulo docstrings) |
| F401 | 203 | 0 | ruff --fix; 2 import-availability probes kept with noqa |
| E702/E701 | 180/29 | 0 | split; AST identical per file |
| F841 | 131 | 0 | 21 pure assignments deleted, 90 `x = expr` -> `expr` (all calls kept), 3 unused `as e`, 19 noqa "possible dropped logic" (ticketed LINT-F841 in proposed_tickets.csv), 4 noqa tuple/multi-target |
| B905 | 72 | 0 | strict=True for 21 equal-by-construction zips, strict=False for 51 |
| B904 | 66 | 0 | `raise ... from e` |
| F601 | 59(+1) | 0 | lazy_portfolios dedupe keeping current winner; **7Twelve restored to 12-fund version (behaviour change: CAGR 5.89% -> 6.83%)**; BUSLOANS dup (same value) |
| B007 | 56 | 0 | 28 renamed to `_x`; 28 noqa (name reused in scope) |
| F405/F403 | 43/2 | 0 | explicit plotstyle imports |
| F541, E401, F811, B023, E722, B033, B028, B006 | 31,10,6,5,4,2,1,1 | 0 | autofix / by hand; E722 -> specific exceptions + logger.warning |

Verification: py_compile on all 692 .py files; F841/B007 changes checked so that every Call node is preserved per file.
Reruns (before = abe9694, after = lint HEAD): aggregate, regimev2, yieldcurve, stockmom, qlib_tra_daily, canslim and lazy (158 of 159 portfolios) are identical; only 7Twelve changed (intended).
defcyc fails in both runs (sector_etf_prices builder, Yahoo). metatrader_nn hits the 900 s timeout in both.
Smoke test (10 strategies): gem4, gtaa4, holygrail, taylor3day, olps_classic, sector_miao, zambranomomentum, tlh, dfzweig are identical.
faa2 moved +0.01/+0.13 pp because taa_prices.csv differed between the two worktrees. Its code diff is only import order and whitespace.
- 2026-10-15 20:21 PT: awesome, heikinashi fixed (date alignment).
- 2026-10-15 20:21 PT: sector_blacklitterman fixed (shared-cache fallback).
- 2026-10-15 20:50 PT: NEW SHARED FILES (sector_etf_prices_11 6992x11, regime_proxies 8485x2, sgtrend_etf_ohlc 8484x72) installed at data/<name>.parquet (ensure_cache cache-hit path; builders not called). PASS: sector_blacklitterman (bl_sector 12.30% CAGR, Sharpe 0.87), crisisrot (9.49% / 0.71), fidcycle (9.65% / 0.55), sgtrend (7.28% / 0.49), ramp (ramp_base 13.41% / 0.55), defcyc (defcyc_warning 11.96% / 0.92), bearfade (rsi2_rsi70_50 3.39% / 0.66), plus indmom, rangevoltiming, sectordef and all 15 sector_* strategies.
- 2026-10-15 20:50 PT: volcarry FIXED: pull_volcarry_cache.py falls back to FMP (SVXY/VIXY) on Yahoo 429; pull_vix3m_cache.py falls back to FMP then FRED VXVCLS (same CBOE 3M index, 2007-12+). volcarry 1.35% CAGR, Sharpe 0.11.
- 2026-10-15 20:50 PT: regimes: pull_regimes_macro.py falls back to FMP ^GSPC on Yahoo 429. CAVEAT: FMP returns 5000 rows, so SPX_D starts 2006-11 instead of 1970; the similarity history is shorter.
- 2026-10-15 20:50 PT: profitability FIXED (data). Full annual fundamentals pull (build_fundamentals_pit_annual.py --index sp500, FMP): 1177 symbols / 76,113 rows (was 330 symbols). opinc_assets 18.61% / 0.95, oird_assets 19.08% / 0.97, oird_ls 3.93% / 0.40.
- 2026-10-15 20:50 PT: mag7_regime FIXED (data). Filled the 15 remaining all-NaN sp500_prices columns from sp500_ohlcv Close (AAPL/AMZN etc. restored by --repair earlier; only DWDP stays empty). 14.98% CAGR, Sharpe 0.87. Note: those 15 filled columns use OHLCV Close, which may not be dividend-adjusted like the Yahoo columns.
- 2026-10-15 20:50 PT: qvm: the full fundamentals pull added delisted names with no price column -> KeyError ['KMG']. Fixed by dropping names with no prices, with a logged warning.
- 2026-10-15 20:50 PT: stockpick and stockpick_pit TIMEOUT (900s) on compute, not data, under box memory pressure (one run was OOM-killed). The modes that finished pass (stockpick piotroski_momentum 12.8%; stockpick_pit momentum_only_current 23.1% and 7 more). Ticketed.

## 2026-10-15 20:27 PT — High items from FULL_QUALITY.md (fix-exit1 e48695b..9830468)
- **Hardcoded paths (e48695b).** Error: machine-specific paths in utils.py quickrun, erptiming main, generate_dashboard legacy JSON, holdings_combiner demo, nrtz main, tlh_stock main. Cause: dev-machine paths. Fix: repo-relative paths, or env vars TAA_QUICKRUN_CSV, TAA_LEGACY_LAZY_JSON (no default), TAA_PRICES_FROZEN and TAA_SP100_PRICES (default: tempfile dir, same file as before). Test: py_compile and ruff are clean. erptiming and nrtz runner runs exit 0 (study: fail). The changed lines are only in __main__/demo code paths.
- **data_loader.py:94 (be830ec).** Error: an unreadable existing cache was silently replaced by the new download only. Cause: `except Exception: pass`. The normal path already merges with combine_first. Fix: copy the old file to <csv>.bak and log a warning before writing. Test: compile/ruff clean; all 20 reruns load the cache normally.
- **Runner silent catches (ffdda09).** Error: `except Exception: pass/continue` at :162, :172, :179, :203, :371 (registry), :552 (lazy import), :702 (tax), :799 (on-demand download). Fix: log.warning with the strategy/title/registry name and the error. Behaviour is unchanged (same pass/continue). The study-row/fail-on-missing-ticker part of :799 was not done (ticketed). Test: a 10-strategy sample (aaa2, aca, caa, conover, dms_triad, gtt, calluzzo_mom, carry, nrtz, erptiming) all exit 0. aaa2 and aca match the baseline exactly.
- **Strategy-file silent catches (9830468).** Error: blind `except Exception` swallows in stock_pit.py (:91, :189, :212), bac, carry (x2), consensus_canary (x2), earnrev, ivol, lean_examples, overnight (:266 download), pead, profitability, robeco_dsa (x2) and stockpick (x2). Fix: logging.warning with file:line and the error; control flow is unchanged. Narrow catches (KeyError/LinAlgError/FileNotFoundError, 30 sites) were left alone as intentional. Test: lean_examples, ivol and overnight match the baseline. earnrev, pead, consensus_canary and bac drift +0.5 to +4.4pp CAGR vs the 2026-10-15 baseline, but they give **identical** output on pre-fix bf8c263 with the same data, so the drift comes from the newer taa_prices/cache data and not from these commits. profitability still fails (fundamentals symbols missing prices, Yahoo 429; known). The new log surfaces profitability.py:138 ValueError (literal_eval of a non-tuple parquet column name, benign). stockpick (study timeout) was compiled only, not rerun.
- **Items 2 and 5 verified, not redone.** lazy_portfolios has 0 F601 and 0 AST duplicate keys, with 158 portfolios incl. 7Twelve (fd01d47). canslim and defcyc closures are bound by default arg (members=members, peak=peak) in 1d1cee3. ruff is at 0 for the changed files and the repo after rebase.
- tlh_stock still fails ("No sp500 members on 1980-01-02", PIT membership data), unrelated to the path change.

## 2026-10-15 20:44 PT — Remaining items, part 1 (QF tickets, runner :799, tlh_stock)
- **QF-05 (b944b6a), macroregime_taa.** Error: a failed model fit silently skipped years, so the strategy could run on partial history. Fix: raise RuntimeError if the latest eligible year's fit fails; earlier failed years are still logged and skipped. Test: macroregime_mx runs, CAGR 6.27%, Sharpe 0.41.
- **QF-07 (63c40fa), volume and volume2.** Error: synthetic 1e7 volume, a 100% SPY substitute when the base strategy failed, and a volume=0 OHLCV frame, which kept volume2 in BIL. Fix: raise instead. Test: all 5 volume variants and volume2 emv run (Yahoo volume was available).
- **QF-08 and runner :799 (93bc2b9).** Fix: logging.basicConfig(INFO) plus a WARNING counter. final_summary_report gets two new columns at the end, Missing_Tickers (tickers still absent after the on-demand download) and Warnings_Logged (per strategy file). The runner also prints "MISSING <label>: [...]". Strict mode is opt-in: set the class attribute REQUIRED_TICKERS, or TAA_STRICT_TICKERS=1 to require every requested ticker. Absent required tickers raise, so the strategy becomes an UNEXPECTED omission and the runner exits 1. Default behaviour is unchanged. Test: aaa2, gem4, caa and volume pass; the new columns appear in the CSV.
- **QF-06 and QF-12:** ticketed with patches in QUALITY_FIX_TICKETS.csv. QF-06 needs an owner decision. QF-12 would change 2022 results: rho=0 is infeasible when every asset's trailing mean is negative, and the patch relaxes rho to mu.max(). **QF-09:** closed, no change needed.
- **tlh_stock:** already clipped to 2015-01-02, the first PIT-membership date, by 2e828e4. It now runs (tlh_stock_5pct CAGR 13.95%, Sharpe 0.74). It has no baseline row. Note that 78 of its stock downloads hit Yahoo 429 during the test, so the universe was partial.

## Month-end -> last trading day (a–m + dmsblends worker, 2026-10-15 ~8:30–9:10 PM PT)

New helper `trading_calendar.month_end(obj, how)` = `obj.resample("ME").<how>()`, with the same values but each label moved to the last trading day in `obj.index`. Applied mechanically by AST to `.resample("ME").last/prod/sum/max/mean`. Bare `resample("ME")`, `.apply` and `freq="M"/"ME"` sites were left alone (46 sites).

**Same-data check** (9b2501c vs the change, identical data copy). Code-attributable deltas >1pp:
- **merton_rule:** merton1_standard 4.26% -> 0.00%. That's a breakage: FRED rf was relabeled away from the price months. Never committed.
- **dga** 14.65 -> 19.13, **dmbear** 14.65 -> 11.16, **earnrev_long_3m** 8.06 -> 2.87, **gpm** 6.22 -> 7.54, **gpmv** 6.14 -> 8.20, **investclock** about -1.2pp. Reverted to 9b2501c and ticketed (MONTHEND), because a one-day timing shift shouldn't move results this much and these files likely mix calendar- and trading-day-labeled frames.
- **magicquality** magic_combo -1.1pp. Not committed.
- **goldhaven and ivol:** no code delta (0 variants >0.3pp). Their +2–3pp/-4.8pp versus docs/baselines is **data drift**.
- **aggregate** -0.4/-0.6pp, **ern12** +0.35pp, **movement** +0.9pp. All under 1pp; aggregate and ern12 kept, movement not committed.

Not committed because they failed after the change: KeyError (accruals, assetgrowth, conservative, dynmom), 0 tickers (52wkhigh, acquirers_multiple, eydynamic), data or timeouts (lethalcombo, mag7_regime, bondui1, crisisrot, defcyc, fidcycle, fxcondmom, istec, metatrader_nn).

**Note for the n–z worker (/workspace/monthend-nz):** do the same check. Rerun 9b2501c and your change on the SAME data copy before attributing any baseline delta. Baseline deltas are mostly data drift (goldhaven, ivol). Watch files that join price months with FRED or fundamentals monthly frames: relabeling only one side breaks the join (merton_rule -> 0%, KeyError Timestamp).

**dmsblends DMSLowkey: no look-ahead found.** Components are shifted by 1 day inside the blend and the runner shifts again. Adding 1 more day of lag changes 24.17% to 24.16%, and 4 more days gives 23.18%. The 25% CAGR / 2.5 Sharpe comes from the short window (2025-04-30 -> 2026-10, limited by HFGM's inception) during a strong market: SPY 25.7%, CLSE 34.9% and Carrier 28.0% over the same window. No code change.
- 2026-10-15 21:00 PT: qvm FIXED: qvm_base 13.02% CAGR, Sharpe 0.52 (with full fundamentals; names without prices are dropped with a warning).
- 2026-10-15 21:00 PT: regimes FIXED: macro cache built via FMP ^GSPC fallback (SPX from 2006-11), and run() now always self-loads (the runner's ETF panel had no factor columns, giving KeyError Mkt-RF). regimes_similar 1.44% / 0.12, regimes_combined 1.56% / 0.09; low, but in line with a long-short factor-timing strategy.
- 2026-10-15 20:56 PT: mlrank long rerun: 2/6 modes pass, killed (137) during ensemble.

## 2026-10-15 09:13 PM PT — Month-end fix, n–z batch
- 56 of 75 n–z files now use `trading_calendar.month_end` (last trading day labels). The 19 others were reverted because the change moved CAGR by more than 1pp against the pre-change code (9b2501c) on the same data, or broke the strategy: netnet, neville, paaa, piotroski, pragmatic_aa, qmj, raa4, spycomp (to 0%), thinkselect, thinkv2, trendycmacro (9.7% to 1.4%), vmm, shareholder_yield, quantmom_fip, riskpremia, sector_hec, treasurymedian, tutor_student, tutor_student_keller. These need a per-file review (most likely they align with other calendar-labelled monthly series).
- Kept files that drift from the baselines but match pre-change code on today's data (data drift, not code): pead, profitability, regimev2, volretro.
- To be reviewed (baseline drift, no pre-change comparison on the same data): sector_miao miao_top1 moved -3.9pp against the baseline.
- Pre-existing failures, unchanged by this fix: oshaughnessy_mlv, regimes, sacevs, stockmom3, tqqquptrend.
- Calendar `MonthEnd` offsets and `date_range(freq="ME")` used to key external monthly data were left as they are.

## 2026-10-15 21:14 PT — Remaining items, part 2 (timeouts: OLPS relp/meta/pattern, mlrank, stockpick, stockpick_pit), commit 67043b3
- **Profile (py-spy).**
  - olps_meta: time is in the per-day expert matmul, and multithreaded BLAS on the loaded 8-core box took 15 ms/step against 1.3 ms single-threaded.
  - relp: ARPACK eigsh, recomputed for each variant.
  - pattern: per-day quantile, std and distance over the full history.
  - stockpick and stockpick_pit: an object-array == scan of the fundamentals table per symbol.
  - mlrank: per-cell .loc setitem.
- **Fix.**
  - The runner defaults OPENBLAS/OMP/MKL threads to 1 (override with TAA_BLAS_THREADS).
  - stockpick looks up statement rows through a grouped index.
  - pattern keeps the history in a preallocated window array and vectorizes the bh mask.
  - relp computes features once per close panel (cached) and gets required_tickers()=["SPY"], which fixes "insufficient data (0 tickers)": junk scanned tickers RELP/LA were all-NaN.
  - mlrank fills panels positionally.
- **Equivalence.**
  - pattern bk/bh/bnn/bgv: old and new code give max |dB| = 0.0 on synthetic data.
  - stockpick: _stmt_frame is assert_frame_equal on 168 symbol/stmt pairs.
  - mlrank: build_fundamental_panels is identical on all 13 features for 40 symbols, and 3.3x faster.
- **Runs.**
  - olps_meta finished in 542 s (study: timeout at 900 s), 8 runs and 0 omitted. ogu_agg has CAGR 37.55%, which needs a sanity look.
  - relp_adap1 completed (CAGR -0.86%).
  - stockpick piotroski_momentum completed (12.83%).
  - stockpick_pit completed 4+ variants.
  - Full end-to-end runs of relp, stockpick, stockpick_pit and mlrank were OOM-killed (box 15 GB, shared with other workers), so they still need a serial rerun on a quiet box.
  - pattern still does not finish (bh_w5 alone takes more than 12 min). The cost is algorithmic, O(T^2), and is ticketed in proposed_tickets.csv with options that need an owner decision.
  - None of these strategies has a baseline row: all were timeouts or fails in the study.
- **Pre-push checks passed** (git diff --check, no conflict markers, ruff, compileall, import of each changed strategy; pre-commit is not installed). The same checks were re-run retroactively for b944b6a, 63c40fa, 93bc2b9 and 67043b3.

### ogu_agg look-ahead review (2026-10-15)
- **Strategy:** strategy_olps_meta.py, mode ogu_agg (_OGUState, eta=1.0). Code review only; no backtest, and no baseline row exists.
- **Signal timing is clean.** During warmup the state only sees past relatives (L392-395). In the main loop, b_next is fixed from information through close t (L398) before state.step(X[:,t]) (L412). AlgoResult holds B.shift(1). There is no full-sample normalization or fit, and eta is constant.
- **Survivorship look-ahead in the universe (L340-345):** it keeps PIT members at the first date only if their Open and Close have no NaNs over the whole sample. That uses future knowledge of which stocks survive, and it plausibly inflates CAGR 37.55%. This is ambiguous to fix (it changes the universe design), so it is ticketed in proposed_tickets.csv and all 7 modes are affected.

### FMP fallback for Yahoo-unsuppliable tickers (2026-10-15)
- **Why:** the full-universe Yahoo test returned WBA as "possibly delisted" (Walgreens went private in 2025). Yahoo drops delisted history.
- **Fix:** data_loader.fmp_fill runs only after the Yahoo retries in recover_missing. It is logged by name (LAST_FMP_FILLED, data/fmp_filled_tickers.csv) and switchable with TAA_FMP_FALLBACK=0. See AGENT_PROCEDURES §8.9.
- **Test results:**
  - SPY came from Yahoo (8486 rows, 1993-01-29..2026-10-15) with no FMP call.
  - WBA came from FMP (11509 rows, 1980-01-02..2025-08-28, flagged stale/delisted).
  - The fake ZZZZQ was reported as STILL MISSING by name.
  - With TAA_FMP_FALLBACK=0, WBA was reported as STILL MISSING and no FMP call was made.
- **Decision (2026-10-15 ~11:03 PM PT):** President chose keep WBA in strategy_finrl PHASE1_TICKERS with FMP fallback history through the 2025-08-28 delisting (paper-faithful, survivorship-correct). No code change. Ticket in proposed_tickets.csv marked [RESOLVED]/CLOSED.

## 2026-10-15 ~11:15 PM PT — check_tickers gaps closed + --resolve; full-universe Yahoo resolve
- **Gaps closed (tools/collect_tickers.py, include_suspect=True used only by check_tickers):** bare USD/EUR are reported when they are direct elements of a ticker list literal that also holds a real symbol (prose/labels/single-string assigns still ignored); lowercase symbols in such lists are passed through and flagged "malformed (lowercase); use SPY". All-lowercase lists are role-name lists (["stocks","gold"]) and are not flagged. Throwaway test file: SPY/spy/EUR/USD/brk-b -> all four suspects reported; repo has 0 suspects.
- **--resolve:** candidates per failing ticker (ISO: XXXUSD=X / XXX=X / USDXXX=X; USD: DX-Y.NYB, UUP; uppercase; '.'<->'-'; ^index; .L/.TO/.DE/.PA/.AX/.T/.HK/.SW), tested live via data_loader.recover_missing (batches <=25, backoff) with _valid_series; prints rows/first/last and FX quote direction. check_tickers forces TAA_FMP_FALLBACK=0 so it is Yahoo only. Demo: CAD -> USDCAD=X / CADUSD=X (6004 rows 2003-09-17..2026-10-16), USD -> UUP, spy -> SPY, BRK.B -> BRK-B (AUD/EUR hit a Yahoo 429 in that demo; AUDUSD=X/EURUSD=X pass in the full run).
- **Full run** `check_tickers.py --online --resolve --universe` (strategy files + lazy + universe8 + pull_taa_prices registry, 342 unique tickers, 2394 rows): 341 OK, 1 failing: WBA (strategy_finrl PHASE1_TICKERS) — no working Yahoo symbol (Walgreens private 2025-08-28). Ticketed (ambiguous: paper's Dow-30 set). The CAD/AUD/... failures from the 10:32 run are gone (fxcondmom now CAD=X etc., 815ef6f). Nothing to fix directly in strategy files.
- **WBA ticket closed (2026-10-15 ~11:03 PM PT):** President decided keep WBA via FMP history through 2025-08-28 delisting; proposed_tickets.csv row marked [RESOLVED]. No strategy change.

## 2026-10-15 ~11:25 PM PT — Data freshness preflight, --refresh-data, snapshot rebuild, end-of-run data report
- **Why:** the cache could be present but stale (data ending weeks ago), and the missing-ticker preflight (2b7babf) does not catch that. Results could silently run on old data.
- **Fix (cbb9f4f):** tools/data_freshness.py, wired into run_all_strategies.py. The preflight tops up tickers more than TAA_STALE_DAYS sessions behind (default 3) from Yahoo, with FMP only for Yahoo-unsuppliable tickers, and records delisted tickers. Cache checks cover FRED, fundamentals and parquets. `--refresh-data` refreshes and rebuilds the static snapshot (build into .new, validate, swap, tar + sha256). With TAA_DATA_DIR set (frozen snapshot), it reports only and downloads nothing.
- **End-of-run report:** data/data_report.csv gives sources, last dates and session lag per strategy run, and marks STALE runs. Those should be rerun after a refresh before comparison with baselines.
- **Docs:** AGENT_PROCEDURES §8.10, testdata/README.md, FIX_SUMMARY.
- **Status:** fixed. Cache-check and full refresh test results are pending from the parallel worker.

## 2026-10-15 ~11:50 PM PT — gem4 start moved to 2016-09-30; "GEM"/"CAGR" source strings fetched as Yahoo tickers
- **Symptom:** strategy_gem4 started 2016-09-30 (trend modes 2015-09-29) instead of 2007/2008, live and snapshot, CAGR up to ~2pp off baseline.
- **Cause:** not a mutual-fund proxy change. universe8.py differs from the baseline commit (3cc8646) only in whitespace/lint; VFINX/VFIAX/VINEX/VFISX/VFITX/VUSTX/NAESX/VBMFX histories are unchanged, and gem4's own tickers (SPY/VEU/VEA/BIL/AGG/VWO/VFITX/VUSTX) are byte-identical between the clean-build cache and the snapshot. The runner's tickers_from_source() regex picks up any quoted capital string in the module; gem4's `label="GEM"` default became ticker "GEM" (Goldman EM ETF, from 2015-09-29), downloaded on demand, and the runner's `dropna(how="any")` cut the panel there. Reproduced at 3cc8646 itself (same 2016-09-30 start), so there is no single cause commit on fix-exit1: the clean-build study's run simply did not get a "GEM" series from Yahoo, and the current loader/cache does.
- **Wider impact:** the same thing happens with the string "CAGR" (Yahoo returns a real series from 2009-07-24, now in the frozen snapshot). ~380 strategy files contain a quoted "CAGR". Example: strategy_gtaa5 at origin/fix-exit1 started 2010-05-31 (CAGR 5.62%) vs baseline 2008-03-31 (5.17%).
- **Fix:** run_all_strategies.py adds "GEM" and "CAGR" to _NON_TICKERS (tools/collect_tickers.py already treats CAGR as non-ticker). Opt-in `PANEL_UNIVERSE` attribute: run_algo restricts the panel to the active mode's tickers before the common-period dropna. gem4 sets it, so another mode's VEA/VWO no longer moves gem_classic/trend starts.
- **After fix (snapshot):** gtaa5 2008-03-31, 5.166% vs 5.166% baseline; zweig 2007-07-03, identical. gem4: trend modes 2007-05-30 (= baseline); other modes 2008-05-30 (baseline 2008-06-30), 3way 2008-07-31 (baseline 2008-09-30). Residual CAGR deltas run from -1.1pp to +0.45pp (gem_classic 9.03% vs 10.06%). The input data is identical, so this residual is not data. It is unexplained and needs follow-up.
- **Open:** "V" (Visa, from 2008-03-19) and "GP" (from 2020-08) are also matched in eaa, faabestfolio, lean_examples, tango_fundtiming. V is legitimate in finrl, so it was not blanket-filtered. Needs review.

## 2026-10-15 ~11:50 PM PT — Systemic ticker-discovery fix (follow-up to ba7d8ad)
- **Cause:** run_all_strategies.tickers_from_source regex-matched every quoted uppercase string in a strategy module (labels, docstrings, prints, metric keys, comparison operands) and find_tickers walked label attributes (gem4 label="GEM"). Those became real Yahoo series and the any-NaN row drop truncated start dates.
- **Fix:** tickers_from_source now calls tools/collect_tickers.source_tickers (AST): ticker definitions (collect_file, same as data/required_tickers.csv) plus ticker-shaped literals in value position, skipping docstrings, f-strings, print/log/raise args, label/name/title/metric/mode keywords/defaults/assignments, comparison operands, computed-dict keys (eaa/faabestfolio {"R","V","C"}, tango {"GP": ...}) and subscripts by those keys, and mode->metric maps (FUND_MODES). find_tickers skips LABEL_ATTRS. Runner and collect_tickers share NON_TICKERS (extended with FRED ids, country codes and labels found by the audit). Spark's main commits a4ff8d0 and 67d402f cherry-picked. strategy_idiomom declared SELF_LOADING (its only "ticker" was the FF RF column = Regions Financial). TAA_DISCOVERY_DUMP=path writes old-vs-new per-run sets and exits before download.
- **Audit:** docs/TICKER_DISCOVERY_AUDIT.csv, 221 tokens removed across 478 files (1257 token-file rows, 1671 planned runs), categorized; 0 real tickers dropped (V stays for lean_examples' Dow list, BIL/^VIX dropped only where they were docstring/comment text).
- **Panel restriction:** run_algo already receives only each run's own discovered tickers (cols), so with clean discovery no unrelated column moves a start date; PANEL_UNIVERSE stays for per-mode limits.
- **Validation (snapshot, 2 at a time):** 12 files / 48 baseline-labelled runs reported as matching. **CORRECTED below:** that comparison was invalid. taa_testdata.activate() re-syncs the snapshot's final_summary_report.strategy_*.csv (baseline copies) into data/ at the start of every run, overwriting the previous run's fresh report.
- **Status:** fixed.

## 2026-10-16 ~12:30 AM PT — DATA_SOURCES declarations; corrected discovery validation
- **Correction to 63a70cd's validation:** the "48/48 match" was read from data/final_summary_report.strategy_*.csv, which the next run's snapshot sync overwrites with the baseline copy. The rerun runs one at a time and copies each report right after its run. **Agents: copy a --strategy report immediately, or read it before starting another run in snapshot mode.**
- **DATA_SOURCES (module level):** the runner sends only "yahoo" + "fmp" names to the price loader, and filters rather than widens: each run keeps its own declared names. fred, parquet and csv entries are not downloaded. tools/gen_data_sources.py generates it from the TAA_DISCOVERY_DUMP per-run sets and audit. It drops audit junk tokens and moves {label: FRED id} keys out of yahoo. Applied to 451 files, the ones with FRED, parquet/csv or junk tokens. 48 are ambiguous and left on discovery: 43 call FMP directly, lazy is a multi-portfolio module, and the rest have yahoo names that aren't in the price snapshot (aahide HIDE, macroholdings SPXU, sentinel/stress_ensemble ^VIX3M/DX-Y.NYB). 18 are deferred because the runner doesn't plan them. Statuses are in docs/TICKER_DISCOVERY_AUDIT.csv rows data_sources:*.
- **Discovery diff after applying (all 1671 runs):** only 3 runs changed, all intended. growthcycle loses BE/DE/ES/IT/KR/SE: they are OECD country keys mapped to FRED CLI ids, but Yahoo reads them as Bloom Energy, Deere and so on. tango_ep loses EP and tango_gp loses GP: algo.fund factor labels that reached the runner via the object walk.
- **check_tickers:** validates DATA_SOURCES. Unknown keys, malformed yahoo/fmp names and FRED ids listed under yahoo all fail. data/required_tickers.csv was regenerated and now includes the declared yahoo lists. Docs: AGENT_PROCEDURES §8.11.
- **Snapshot validation (sequential; reports copied per run):** 10 files, 37 baseline-labelled runs. 13 match: gem4 trend modes ×4, gtaa5, zweig, faabestfolio, growthcycle, haa_standard ×2, daa_sahm and aaa2 ×2. 2 moved more than 0.5pp: eaa +1.76pp, because the baseline panel held the junk "V" (Visa) and "R" columns; daa +0.97pp. 22 have a different start: 14 gem4 modes and 8 haa3 modes. tango_fundtiming has no baseline rows. Its 4 modes start 2017-07-03.
- **gem4 residual explained:** the non-trend modes start 2008-05-30 against the baseline's 2008-06-30, about 1pp CAGR off. The baseline (3cc8646) was produced without PANEL_UNIVERSE, so VEA's inception (2007-07-26) plus the 12-month warmup set its start. gem_classic doesn't hold VEA. With ba7d8ad's PANEL_UNIVERSE the start comes from BIL (2007-05-30) plus 12 months. This is expected and needs a baseline refresh, not a code fix.
- **Open (ticket):** haa3 all modes now start 2008-07-31, against 2001/2003 in the baseline. The cause is the same with and without DATA_SOURCES, so it predates this commit. Every mode gets the module-wide union of tickers, VEA among them, and the any-NaN drop truncates at VEA's inception. Proposed fix: set PANEL_UNIVERSE per mode, as gem4 does. Same check needed for the daa move.

## 2026-10-16 ~12:15 AM PT — Open-ticket triage against tonight's fixes
Checked every open STUDY_FAILURES row, proposed_tickets.csv row and QF ticket against 63a70cd (ticker discovery), acf9d3e/f24f7ee (non-tickers), cbb9f4f (freshness, 43 refilled tickers), 6f7443a (FMP fallback), b787c5d (FRED gaps), 815ef6f (FX) and ba7d8ad (gem4).
Reruns: snapshot mode (TAA_DATA_DIR=/workspace/testdata_snapshot, SKIP_PLOTS=1) on origin/fix-exit1 @ 63a70cd, 2 at a time, fast strategies only. None of these strategies has a row in docs/baselines/strategy_baselines_2026-10-15.csv (they all failed in the study), so "close" means every mode runs with 0 omitted; there is no baseline to compare.

**Closed by rerun (all modes pass, 0 omitted):**
| Strategy | Old failure | Result now |
|---|---|---|
| electiondrift | UDN missing | 3/3 modes (electiondrift 0.31%, _ief 0.39%) |
| jetsholiday | JETS missing | 3/3 (jetsholiday_full 16.6%, Sharpe 1.23) |
| ixtsm | ^OVX missing | 3/3 (ixtsm_12m 9.07%, 1.04) |
| commdualmom | 0 tickers (discovered only 'ME') | 24 modes (e.g. x3_m3_dual 8.84%, 0.54) |
| sepplucic | 0 tickers | 3/3 (american 12.85%, 0.85) |
| atrtiming | KeyError High_SPY | 2/2 (spy 4.09%, qqq 3.26%) |
| holygrail, ichimoku, keltner, momentumseq, oops, parabolicsar | turtle cache missing/empty | all modes pass |
| vixbackward | header-only vix3m cache | 2/2 (reentry 12.96%) |
| bearfade | vix_cache.csv missing | 60 modes pass |
proposed_tickets rows marked [RESOLVED] with evidence (24 rows, incl. earlier-fixed rows never closed: calluzzo/mattei, gtt, erptiming, zakamulin, trending_value, unbuilt S&P/13F caches, insider, buffetteffect, tlh_stock, sp500_prices repair, runner :799, discovery #44/#49). QUALITY_FIX_TICKETS: QF-05/07/08 marked FIXED, QF-09 CLOSED.

**Still failing on rerun (historical note; several since fixed):** donchian_ma (KeyError High_SPY: substack_ohlc lacks SPY — atrtiming/donchian path fix FX-TURTLE-01c; snapshot substack still lacks SPY), turtlesoup/turtle_multi (FIXED FX-INDEP-01 / FX-TURTLE-01), istec/vixterm offline path (FIXED FX-ISTEC-02 ensure_cache return; snapshot pass 1.51%/0.59%), reliefgate (caches rebuilt; pass), soxlsoxspair (FIXED FX-SOXL-01 / FX-INDEP-02), tqqquptrend (MATE inception: deferred).

**Remaining open, by group**
- *President decision (11):* see questions below.
- *Missing data / DATA_GAPS (13):* turtle cache without SPY OHLC (turtlesoup, turtle_multi), substack_ohlc without SPY (donchian_ma), reliefgate_inputs partial, naaim (Archive outage), rtrc (Shiller xls), sacevs earnings, qlib_tra / waffr / spectralarb (heavy S&P runs, not rerun), vrba run-time ^GSPC, sector_pe constituents builder, regimes SPX pre-2006 (FMP 5000-row cap), 3 stale files ending Oct 9 (sector ETF, SPY OHLC, canary).
- *Ambiguous fix (was 14):* istec/vixterm cache path FIXED FX-ISTEC-02; QF-01..04 (fallback = silent equal weight), 11 LINT-F841 "possible dropped logic" rows, builder audit/atomic writes (FX-ATOM-28 covered 4 more build_*), ruff-format drift, registry-probe noise (FX-REGPROBE-01), stockpick/stockpick_pit and mlrank runtime (unverified full runs), "V"/"GP" token review.

**President-decision questions**
1. tqqquptrend: MATE starts Dec 2025 → 13 days of history. (a) drop MATE and run on the rest, (b) splice a proxy before inception, (c) retire the mode. Rec: (a).
2. MONTHEND hand conversions (merton_rule, dga, dmbear, earnrev, gpm, gpmv, investclock, magicquality, + 7 KeyError/0-ticker files, + 19 n–z reverts): (a) hand-convert each and rebaseline, (b) leave on calendar month-ends and document, (c) convert only files where CAGR moves <1pp. Rec: (a), one file per PR.
3. olps_meta survivorship look-ahead (ogu_agg 37.6%): (a) PIT universe from members on each date with delisted names via FMP, (b) keep and label as look-ahead-biased, (c) retire. Rec: (a).
4. olps_pattern O(T²) runtime: (a) cap history to a rolling window (e.g. 5y), (b) exclude from the default suite, (c) keep full history with a long timeout. Rec: (a).
5. QF-06 crowddiv missing dividend-yield cache: (a) raise and fail the run, (b) run carry sleeve without yields but flag result. Rec: (a).
6. QF-12 maxddopt infeasible LP in 2022: (a) relax rho to mu.max() (changes 2022 results), (b) go to cash for those months, (c) keep reusing July weights. Rec: (a).
7. 7Twelve lazy portfolio restored to 12 funds (CAGR 5.89%→6.83%): (a) keep 12-fund (paper), (b) revert to old 11-entry. Rec: (a).
8. Inner shift(1) in russelldms/goldxmomentum/mctriplet/dmsltgain (double lag vs Convention A): (a) drop inner shift and rebaseline, (b) keep and document. Rec: (a).
9. virag calendar month-end rebalancing skips weekend months: (a) last-trading-day rebalance and rebaseline, (b) keep. Rec: (a).
10. dmsblends 1–3 yr histories (Sharpe 1.8–2.5): (a) flag short-history and exclude from rankings, (b) splice proxies for young ETFs, (c) keep as is. Rec: (a).
11. regimes SPX history from 2006 only (FMP cap): (a) use shared ^GSPC cache for pre-2006, (b) accept shorter similarity history. Rec: (a).

## 2026-10-16 ~12:20 AM PT — haa3 PANEL_UNIVERSE, snapshot report-sync trap, epu/vixterm in snapshot, baseline refresh
- **haa3:** each mode now sets `PANEL_UNIVERSE = full_universe`, as gem4 does. The snapshot rerun matches the baseline on all 10 modes (0.00pp). Before this, every mode started 2008-07-31 because VEA (2007) was in the module-wide panel.
- **daa3 +0.97pp is a different cause.** Restricting its panel changed nothing. The code at ba6b100, f24f7ee, 63a70cd and 1d1cee3^ all gives the same 8.89%, and the clean-build prices are identical to the snapshot's. Spark's 6683eb1 (Keller Easy Trading fix, 17:13 PT Oct 15) explains it: 6683eb1^ reproduces the baseline's 7.92% exactly, and the clean-build ran daa3 at 17:40 PT without that commit. No code change; the baseline rows were refreshed. baa4 was changed by the same commit and is ticketed for a check.
- **Snapshot report-sync trap fixed:** `taa_testdata.sync_snapshot` no longer copies saved run reports into `data/`. That covers final_summary_report.\*, equity_curves.\*, all_strategies_omitted.\*, data_report, data_freshness_report\*, fmp_filled_tickers and dashboard.html. Set `TAA_SYNC_REPORTS=1` to get the old behaviour. The validation procedure is in AGENT_PROCEDURES §8.7.
- **Snapshot data (not in git):**
  - Added `data/epu.csv`, built by pull_epu.py (502 months, 1985-01 to 2026-10).
  - Added a readable `data/vixterm_cache.csv`. It holds VIXM from the snapshot's taa_prices (2011-01-04 to 2026-10-15). VXX is empty because Yahoo still returns 429 and nothing reads that column.
  - MANIFEST.csv updated.
  - istec and vixterm now pass in snapshot mode. sentiment_canary's EPU vote is now active, and its baseline refresh is ticketed.
- **Baselines (regression-baselines 2e9d1d9, local only in /workspace/baselines-wt):** refreshed eaa (1 row), gem4 (18) and daa3 (2), with a README note.

## 2026-10-16 ~12:30 AM PT — FX-SOXL-01 / FX-MAG7-01
- **soxlsoxspair:** runner-panel maps `^VIX`→`VIX` and joins French RF when cash missing; `DATA_SOURCES` yahoo includes `^VIX`. Snapshot 8/8 modes OK (CAGRs within 0.01pp of docstring). Commit `6ea784c`.
- **mag7_regime:** RuntimeError instead of all-zero B / bare AlgoResult assert when Mag7/TIP history missing or no positive weights. Success path unchanged. Commit `f32c639`.
- proposed_tickets.csv not edited (triage owns it); mark related rows resolved when convenient.

## 2026-10-16 ~12:30 AM PT — Copy-paste dedupe stage 1: taa_common/ shared helpers (proposed_tickets row 80)
- **Problem:** the same helper code is pasted across many strategy files, so one bug (e.g. a metric or ticker issue) has to be fixed in dozens of places.
- **Detection:** AST hash of every module-level function in strategy_*.py; 20 (name, AST) groups appear in 3+ files (68 files).
- **Moved (10 groups, 41 files):** taa_common/metrics.py `_metrics` (11), `monthly_stats` / `monthly_stats_v2` / `monthly_stats_v3` (3 distinct same-name variants, 4/4/3), `compute_perf_summary` (4), `_stats_from_weights` (3); taa_common/signals.py `_above_sma` (4); taa_common/ohlc.py `_ticker_ohlc` / `_ticker_ohlc_v2` (6/3), `_ohlc_from_closes` (4). Each file imports under the original name; only np/pd module bindings are used, verified identical per file.
- **Left in place (stage 1):** helpers that read module globals or call ensure_cache (`_load_ohlc`, `_load_prices`, `_load_rf`, `load_stock_panel`, `load_fund_panel`, `load_sector_panel` x2, `load_broad_prices`, `_load_spy_ohlc`, `load_ff5`) — moving them needs a parameterised loader (follow-up). strategy_oshaughnessy_mlv not changed (fails before the change, cannot validate).
- **Validation (TAA_DATA_DIR snapshot, 2 at a time):** 40/40 touched strategies identical before/after (summary numerics and equity curves to 1e-9). gem4: original before/after pair differed, but the unmodified file reproduced the same difference (run-to-run data change in the worktree cache, not this refactor); re-validated as a fresh pair: identical.
- **Status:** stage 1 fixed; row 80 in progress.

## 2026-10-16 ~1:00 AM PT — President decisions 5, 7, 8, 9 (approved); 1, 2, 3, 4, 6, 10, 11 deferred
Snapshot mode (TAA_DATA_DIR=/workspace/testdata_snapshot, prices to 2026-10-16), one run at a time, each `data/final_summary_report.strategy_*.csv` copied right after its run (/workspace/triage-logs/dec/).
- **5 / QF-06 crowddiv (code change, this commit):** `_load_divyields()` now raises `RuntimeError` when `carry_divyields.csv` exists but cannot be read (was: warning + None → carry sleeve silently ran without yields). A missing file still returns None and uses the labelled 12m-reversal proxy. The cache is readable, so results are unchanged: crowddiv 1997-06-02, CAGR 4.54%, Sharpe 0.373 (baseline 4.64% / 0.379, end 2026-10-15; data drift, same start).
- **7 / 7Twelve:** the 12-fund version is already committed (fd01d47; lazy_portfolios.py has 12 tickers at 1/12). Rerun: start 2013-06-04 (BNDX inception), CAGR 6.71%, Sharpe 0.711 (baseline was the old list: 2011-01-28, 5.89%, 0.723). Ticket closed; baseline row refreshed.
- **8 / double lag (russelldms, goldxmomentum, mctriplet, dmsltgain):** the inner `.shift(1)` had already been removed (russelldms 3f607d5, goldxmomentum a200146 #151, mctriplet/dmsltgain 2026-10-13 audit fix), so no code change was needed. Before = the same files with the inner shift put back in a scratch worktree (not committed).
- **9 / virag:** already converted to last-trading-day month-ends by 9c7781b (`trading_calendar.month_end`). Before = strategy_virag.py from 9c7781b^ in a scratch worktree on the same data.

| Strategy [mode] | Before start | Before CAGR / Sharpe | After start | After CAGR / Sharpe |
|---|---|---|---|---|
| russelldms [russell_standard] | 2008-02-12 | 7.87% / 0.426 | 2008-02-11 | 8.93% / 0.484 |
| goldxmomentum [goldx_standard] | 2008-06-02 | 7.05% / 0.501 | 2008-05-30 | 6.88% / 0.488 |
| mctriplet [triplet_standard] | 2009-01-01 | 12.79% / 1.028 | 2008-12-31 | 12.95% / 1.044 |
| mctriplet [triplet_top5_equal] | 2009-01-01 | 9.85% / 0.819 | 2008-12-31 | 10.80% / 0.900 |
| dmsltgain [lt_gain_plus_15pct] | 2010-07-01 | 14.55% / 0.879 | 2010-06-30 | 14.83% / 0.898 |
| dmsltgain [lt_gain_plusplus_15pct] | 2010-07-01 | 16.87% / 0.816 | 2010-06-30 | 17.22% / 0.834 |
| dmsltgain [lt_gain_plus_10pct] | 2010-07-01 | 14.74% / 0.846 | 2010-06-30 | 15.07% / 0.868 |
| dmsltgain [lt_gain_plusplus_10pct] | 2010-07-01 | 17.95% / 0.690 | 2010-06-30 | 18.16% / 0.700 |
| virag [mbb_model1] | 2007-12-31 | 6.06% / 0.492 | 2007-12-31 | 6.03% / 0.485 |
| virag [mbb_model2] | 2007-12-31 | 8.46% / 0.693 | 2007-12-31 | 8.87% / 0.736 |
| virag [mbb_model3] | 2007-12-31 | 6.60% / 0.540 | 2007-12-31 | 6.12% / 0.501 |
| virag [mbb_model4] | 2007-12-31 | 6.85% / 0.573 | 2007-12-31 | 6.15% / 0.512 |
| lazy [7Twelve] | 2011-01-28 (baseline) | 5.89% / 0.723 | 2013-06-04 | 6.71% / 0.711 |
| crowddiv [crowddiv] | 1997-06-02 (baseline) | 4.64% / 0.379 | 1997-06-02 | 4.54% / 0.373 |

- **Baselines:** /workspace/baselines-wt regression-baselines f568928 (local, not pushed): 7Twelve row refreshed; 12 new rows (virag ×4, russelldms, goldxmomentum, mctriplet ×2, dmsltgain ×4) with `source_runner=refresh-2026-10-16`; README notes. These strategies had no study baseline (failed 2026-10-15).
- **Deferred:** decisions 1 (tqqquptrend), 2 (MONTHEND), 3 (olps_meta), 4 (olps_pattern), 10 (dmsblends), 11 (regimes SPX) marked `[OPEN - President to decide later]` in proposed_tickets.csv; 6 (QF-12) marked the same in QUALITY_FIX_TICKETS.csv. Proposed rows 12 (inner shift) and 22 (virag) marked [RESOLVED].

## 2026-10-16 ~1:10 AM PT: independent tests (docs/INDEPENDENT_TESTS.md)
| Strategy | Error | Root cause | Status | Commit | Side run |
|---|---|---|---|---|---|
| turtlesoup, turtle_multi | KeyError ('SPY','High') | run() forwarded close panel as OHLC | Fixed (FX-INDEP-01) | 73a7810 | pass 4/4 each |
| sacevs | reindex on duplicate labels | month-end relabel put FRED on the 1st, EY on the 30th | Fixed (FX-INDEP-01) | 73a7810 | pass 2/2 (8.4-8.9%) |
| oshaughnessy_mlv | KeyError 2022-12-30 | fundamentals on calendar ME vs trading-day T | Fixed (FX-INDEP-01) | 73a7810 | pass 2/2 |
| commdualmom | Index has no dayofweek | header-only DBA_daily.csv | Fixed (FX-INDEP-01) + cache rebuilt | 73a7810 | pass 24/24 |
| reliefgate, regimes, donchian_ma, istec, rtrc, vrba, ixtsm | stale/partial caches | rate-limited builds | Caches rebuilt (Yahoo chart API / shillerdata.com) | - | pass |
| naaim, tqqquptrend | archive down / MATE 2025 inception | data | Still ticketed | - | fail |
Independently passing: atrtiming, awesome, bearfade, bollinger, buffetteffect, canslim, commdualmom, conservative, crisisrot, defcyc, divstreak, dogsofthedow, donchian_ma, dualthrust, electiondrift, erptiming, fidcycle, goldencross, heikinashi, holygrail, ichimoku, insider, istec, ixtsm, jetsholiday, keltner, mag7_regime, minervini, momentumseq, olps_meta, olps_relp, oops, oshaughnessy, oshaughnessy_mlv, parabolicsar, qvm, ramp, rangevoltiming, regimes, reliefgate, riskconscious, rtrc, sacevs, sepplucic, sgtrend, shareholder_yield, shootingstar, soxlsoxspair, spectralarb, stockmom3, streversal, tango_fundtiming, tco, tlh_stock, trending_value, ttmsqueeze, turtle_multi, turtlesoup, vcp, vixbackward, vixburst, vixterm, volcarry, vrba, waffr, weinstein, xsmom.

### 2026-10-16 ~1:20 AM PT: FX-INDEP-03 ticket closures (evidence: docs/INDEPENDENT_TESTS.md)
Resolved in proposed_tickets.csv: empty turtle cache, StockTLH inception, p2 missing caches, header-only vixterm, SoxlSoxsPair VIX/RF (+FX-INDEP-02 inf CAGR fix 80e5ff3), partial reliefgate inputs, SACEVS, mag7_regime bare assert (x2), istec no live weights.
Rows above that now pass standalone (study-failure status -> resolved): bearfade, awesome, bollinger, dualthrust, atrtiming, donchian_ma, xsmom, weinstein, vcp, waffr, ichimoku, heikinashi, holygrail, electiondrift, tlh_stock, tco, tango_fundtiming, streversal, istec, insider, ixtsm, jetsholiday, keltner, momentumseq, oops, parabolicsar, spectralarb, soxlsoxspair, reliefgate, rtrc (data), sacevs, sepplucic, vixbackward, vixterm, vrba (with cache), shareholder_yield, turtlesoup, turtle_multi, rangevoltiming, canslim, dogsofthedow, riskconscious, divstreak, conservative, crisisrot, fidcycle, defcyc, regimes, ramp, goldencross, mag7_regime, minervini, buffetteffect, commdualmom, olps_relp, olps_meta (survivorship ticket stays open).
Kept open: naaim, tqqquptrend, Yahoo-only builders (real yfinance still 429; passed only via chart-API shim), vrba run-time fetch, rtrc Yale URL, regimes FMP truncation decision, olps_* decisions, stockpick (paused).

## 2026-10-16 ~1:40 AM PT — Refactor stage 2 (FX-RF0..RF4)
- FX-RF0: stage 1 re-checked with the report-copy trap closed: 40/40 identical.
- FX-RF1..RF4: 64 strategy files moved onto taa_common / trading_calendar helpers; every one identical before/after in snapshot mode. Details: CHANGE_LOG.md, STATS_VARIANTS.md.
- Excluded: minervini, tutor_student_keller (nondeterministic run-to-run — new ticket); turtlesoup, turtle_multi (changed upstream).
- **Status:** row 80 stages 1–2 fixed; stats standardisation ticketed (needs sign-off, results would move).

## 2026-10-16 ~3:20 AM PT — cross-section gate + full-rerun findings

| Strategy | Error | Cause | Status | Test result |
|---|---|---|---|---|
| equity_pct, goldmanbb, robeco_dsa, tsmboundaries | start 2022 (silent truncation) | `CAPE` label in DATA_SOURCES yahoo pulled the CAPE ETN | fixed `a7184ea` | starts 2007; equity_pct/goldmanbb match baseline |
| tacticalyield | CAGR 0.00% (never invested) | FRED 1st-of-month dates reindexed onto last-trading-day labels (after `9c7781b`) | fixed `6c98a75` | 3.54% from 2007-05-31 |
| physmom, sop | 0 tickers once junk removed | self-loading, runner panel unused | fixed `977d657` | identical |
| metatrader_nn | 3.7pp off baseline | `META` output label pulled Meta stock (start 2012); DM Bear never runs | META fixed `e688529`; DM Bear ticketed | 11.12% from 2007-05-30 |
| haa_gold2x, haa_simple2x | KeyError UGL / QLD | haa3 PANEL_UNIVERSE built before execution swap | fixed `a392ab2` | 18.40% / 25.85% = baseline |
| dmscatalyst, dynamicmacro, inflationcompass | network blocked (fredgraph T5YIE) | direct FRED fetch, not in snapshot | fixed `9362722` (FX-T5YIE-01) | 22.72% / 8.35% / 23.09% (baseline within 0.1pp) |
| spfrecession | FileNotFoundError spf_recession_tbond.csv | curated file untracked by 38f19e1 | fixed `6d23795` | 7.25% from 2007-06-01 |
| tqqquptrend | equity too short after trim | deferred decision (MATE) | deferred | — |
| taamacro25 | Data cache not found fredmd_full.csv | gitignored cache never in the snapshot | data added to snapshot (FX-SNAPDATA-01) | 6.67% from 2003-12-31 (bl 7.53%, FRED vintage) |
| stockmom3 / shortinterest | Data cache not found vfisx_daily.csv / finra_shortinterest.parquet | gitignored caches never in the snapshot | data added to snapshot (FX-SNAPDATA-02); tip rerun OK; CAGR vs 10-15 BL = data vintage (FX-EXPLAIN-DSVINTAGE-04) | stockmom3 worst 4.81pp; shortinterest 3.34pp |
| tlh_stock | 100 tickers missing from panel (offline) | no 2015 PIT stock panel in snapshot; live Yahoo refused offline | ticketed | — |
| naaim | naaim_exposure.csv missing | IA pull blocked | ticketed | — |

## 2026-10-16 ~4:30 AM PT — aahide MA warm-up / paa2 panel union
- **aahide:** runner common-start cold-starts 10m sleeve MA (FX-AAHIDE-01). Lesson: strategies with lookback longer than cash-leg inception need SELF_LOADING or pre-start history.
- **paa2 ProtectiveAssetAllocation:** module-wide ticker discovery truncated legacy class (FX-PAA2-01 PANEL_UNIVERSE). Same class of bug as baa4/haa3 per-mode panels.

## 2026-10-16 ~4:40 AM PT — tutor_student PANEL_UNIVERSE + vixbackreentry explain
- **aahide:** runner common-start cold-starts 10m sleeve MA (FX-AAHIDE-01). Lesson: strategies with lookback longer than cash-leg inception need SELF_LOADING or pre-start history.
- **paa2 ProtectiveAssetAllocation:** module-wide ticker discovery truncated legacy class (FX-PAA2-01 PANEL_UNIVERSE). Same class of bug as baa4/haa3 per-mode panels.
- **tutor_student:** BAA's VGK truncated DAA modes (FX-TUTOR-01 PANEL_UNIVERSE). daa_tutor now matches daa3; baa_tutor matches baa4 g12. **Baseline refreshed** on regression-baselines `0abfc97` (FX-TUTOR-BL-01).
- **vixbackreentry:** start 2008-12-31 = VIX3M cache start 2007-12-04 + 252d expanding warmup (explained). Not a month-end regression.
- **Still open:** tutor_student_keller faa_student start + nondeterminism; >1.5pp ME-keep and DS/path CAGR tickets.

## 2026-10-16 ~4:55 AM PT — PANEL scan + DATA_SOURCES vintage sample
- **PANEL candidates eaa/haavrp/openmomentumtrio/vaa8:** no haa3-like per-mode panel bug remaining (eaa/haavrp pass; openmom start OK; vaa8 no BL).
- **DATA_SOURCES sample (5):** tip matches pre-`5fa559b` (`63a70cd`) on snapshot → explained as data vintage (FX-EXPLAIN-DSVINTAGE-01). Prefer ticket over speculative explain for unsampled DS drifts.

## 2026-11-14 ~1:56 PM PT — Wave A MONTHEND leftovers, issues #13–#18 (branch fix/monthend-batch2, base cfc8ed65)
- **Error:** 9 files built monthly signals on calendar month-end labels (`resample("ME").last()` / `stock_pit.monthly_index()`), violating §2.2 (last trading day). gpm/gpmv daily loops silently skipped every rebalance whose calendar month-end had no panel row (gpm 26/236 months, 11%; gpmv 56/343, 16%).
- **Fix:** `trading_calendar.month_end(..., "last")` / `last_trading_days` / `relabel_month_end` per file; investclock B_out chain rebuilt on consecutive trading-day labels; accruals/assetgrowth T-12m lookups positional; conservative/dynmom 12m lookups positional. `stock_pit.monthly_index()` deliberately untouched (15 callers, several out of scope).
- **Same-data check** (frozen Nov 10, 2026 snapshot; Nov 11 full run = BEFORE): 21 modes, 0 omitted. 19 modes move ≤0.22pp. gpm +1.01pp (6.44%→7.45%), gpmv +1.66pp (6.35%→8.01%) — KEPT, not reverted: signals verified bit-identical (max abs diff 0.00e+00, ruling out a calendar/trading-day join bug) and the moves attribute to the restored rebalances (17/26 and 36/56 skipped-month follow-ons show |Δ|>0.2pp; biggest months 2008-12 +4.1pp, 2011-08 +4.5pp gpm; 2002-07 +8.4pp, 2011-08 +7.3pp gpmv). Contrast the Oct-15 wave, which reverted gpm/gpmv on the same >1pp signal without this evidence (see "Month-end -> last trading day (a–m + dmsblends worker)" above). investclock byte-identical (0.00pp). Full before/after in the PR body.
- **Docs:** 7-section docstring FIX notes + docs/specs updates for all 9 files; spec §11 runner figures updated to post-fix where they quoted the full-library run (acquirers/accruals/assetgrowth/conservative/dynmom). Paper map NOT touched: its rows carry dated standalone-validation figures, not runner rows — refresh at the next validation run.

## 2026-11-14 ~8:02 PM PT — Fix #40/#42 CAGR drift: ivol, liqmom, pead, syyshort, idiomom (branch fix/drift-40-42, base a3290365)
- **Error:** full-rerun CAGR drift >1.5pp after the Oct 15 month-end keep (issue #40: ivol/liqmom/pead/syyshort) and 1.43pp pre-month-end drift on snapshot data (issue #42: idiomom). All five quarantined in research/sandbox/.
- **Diagnosis method:** standalone driver replicating the runner exactly (`algo.run(None)` + `B.shift(1)` returns + normalize/trim/`compute_stats`), run pre-change code vs current code on the SAME data, plus runs on a surviving Oct 15 23:41 panel pull (taa-archive-build) to isolate data vintage from code effects.
- **ivol (REAL BUG, fixed 1328deb5):** the month-end commit relabeled decision months with `Bm.index - MonthEnd(1)`, which assumes calendar month-end labels; after the last-trading-day conversion it lands on non-trading calendar month-ends in 113/381 months, so the X reindex missed those rows and recorded them flat (115/382 X rows flat, 30%). Fixed to a positional shift (decision month = previous row's label); also fixed sandbox cache paths (ensure_cache). Runner ivol_low 7.84% -> 12.60%, ivol_ls -13.59% -> -17.70%; both within 0.5pp of the Oct 15 baseline (12.45% / -18.18%). The Oct 15 "same-data unchanged" check missed it because it used the standalone `_equity` (unaffected) instead of the runner path.
- **pead (REAL BUG, fixed b5e72f02):** the SUE panel is stamped with calendar month-ends; the month-end conversion changed the formation-month intersection to trading-day labels without relabeling the panel, dropping 114/382 formation months (382 -> 268). Fixed by relabeling the panel to last trading days first (108 cohorts); also fixed the SUE cache path (ensure_cache, was HERE/data/...). Fixed numbers are bit-identical to the pre-change code (pead_ls -0.01%, pead_long 14.66%); residual gap vs baseline (ls -0.92%, long 11.91%) is SUE-panel data vintage (panel rebuilt Oct 15 10:23 UTC from the Oct 10 fundamentals refresh; a fresh build reproduces the cached panel exactly).
- **liqmom (NO CODE BUG, docs-only 5b4c4277):** month-end conversion proven result-neutral — pre/post code bit-identical on all 3 modes (top20 19.79%, nofilter 19.12%, top10 23.35%). Drift vs baseline (17.00/17.31/18.48%) is price-panel data vintage: three surviving pulls give top20 19.79% (Oct 11), 18.07% (Oct 15 23:41), 17.00% (baseline pull); between the Oct 11 and Oct 15 pulls 2.3M of 4.0M overlapping closes changed (24k cells by >1%, 409/503 tickers) — Yahoo dividend/split adjustments restate history between pulls.
- **syyshort (PATH BUG + docs, fixed fdb0f0a3):** month-end conversion proven result-neutral (bit-identical, all 3 modes: short -23.36%, gated -6.90%, ls -2.84%). Real fix: TAA_CSV was HERE/data/taa_prices.csv and the file could not run in the sandbox at all — now via ensure_cache. Drift vs baseline (-25.92/-7.40/-5.03%) is data vintage (Oct 15 23:41 pull gives -21.32%/-6.85%/-1.28%). Paper-map row 794 updated to measured figures (incl. stale BIL +1.54% -> +2.21% correction); gated verdict re-measured (20 held months, -40.92% ann. vs +2.21% BIL).
- **idiomom (NO CODE BUG, docs-only aa4e7bab):** month-end conversion proven result-neutral (bit-identical, all 5 modes: 14.32/14.59/16.70/15.57/0.70%); 63a70cd (SELF_LOADING flag) and 5fa559b (DATA_SOURCES) result-neutral by construction. Drift predates month-end (issue #42's own finding) and is data vintage: Oct 15 23:41 pull gives top10_ff3 14.19% vs baseline 13.17%; Oct 16 rerun on snapshot data gave 13.87%. A double-lag simulation explains only part of the gap, so no code mechanism reproduces the baseline. Ablation and drawdown episodes re-measured (ablation -2.47%/-0.18/-79.02%; spread peak 2000-09-29, 0.89x of peak).
- **Specs:** new docs/specs/{ivol,liqmom,pead,syyshort,idiomom}.md (7d5d363a) — the five had no Algorithm Strat spec files.
- **Gate status:** ivol PASSES the 0.5pp gate on both modes. liqmom/pead/syyshort/idiomom do NOT pass vs the Oct 15 baseline on vintage grounds (no code fix exists — tuning code to a stale baseline would be overfitting); close only by re-baselining on a frozen snapshot (§5.5). No frozen snapshot exists locally (universal blocker); the baseline's exact panel pulls are not among the survivors (old-box data gone).
- **Runner trials NOT run in this branch:** 4 sibling runner trials were active throughout (incl. a full --speed-run); placing quarantined files temporarily at root while a full run is active risks contaminating that run. Before/after evidence is via the exact-replica standalone driver; live runner trials are owed as follow-up when the box is quiet (temp root placement, one file at a time, remove immediately after).
- **Docs:** 7-section docstrings updated + specs + paper-map row 794 (syyshort) + PAPER_ALGORITHM_MAP.md regenerated. CI is down (GitHub Actions billing) — local checks only (ruff check + ruff format --check + py_compile + import/construct + driver smoke run per file).
