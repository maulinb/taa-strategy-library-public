# Full rerun — 2026-10-16

- **As of:** 2026-10-16 5:52 AM PT
- **Code:** `origin/fix-exit1` at `e13414f` (02:16 AM PT), worktree `/workspace/wt-fullrun`. Fixes found during the run land on fix-exit1 separately; rows marked **fixed-after** were rerun on the fixed commit (see CHANGE_LOG).
- **Mode:** `TAA_DATA_DIR=/workspace/testdata_snapshot`, `TAA_OFFLINE=1`, `SKIP_PLOTS=1`, `TAA_SKIP_FRESHNESS=1`; one `run_all_strategies.py --strategy` process per file; report copied right after each run. Light lane 2 at a time, heavy lane at most 2 heavy jobs in total (including the cross-section queue). stockpick_pit restarted on the fixed code (old paused pid 182935 stopped).
- **Baseline:** `docs/baselines/strategy_baselines_2026-10-15.csv`, matched by strategy label. **pass** = exit 0, every mode with a baseline row within 0.5pp CAGR and start within 35 days (a few-day / one-month shift is the approved last-trading-day month-end labelling and first-position trim; noted per row). **drift-start** = a start more than 35 days off; **drift-cagr** = start OK but a mode more than 0.5pp off. **pass-nobl** = exit 0, no baseline row.

## Counts

Done 506 of 517; pending 11.

| Status | Count |
|---|---|
| deferred | 2 |
| drift-cagr (code changed since baseline) | 19 |
| drift-start (code changed since baseline) | 1 |
| explained | 71 |
| fail-explained | 3 |
| fixed-after | 8 |
| pass | 296 |
| pass-nobl | 106 |
| pending | 11 |

Pass or explained so far: **486/506 = 96.0%**.

## Not passing (fail / timeout / drift / partial / explained / fixed-after / deferred)

| strategy | status | rc | secs | CAGR (1st mode) | start | notes |
|---|---|---|---|---|---|---|
| 200dmadefense | explained | 0 | 4 | 11.37% | 2020-02-28 | start = panel common start (latest inception DBMF 2019-05-08); baseline started before that asset existed (pre-common-start build 91dc45b); 6 modes, 6 with baseline, worst 5.65pp; start 2020-02-28 vs 1993-11-30 |
| 52wkhigh | explained | 0 | 12 | 7.56% | 1996-01-31 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.20pp); 3 modes, 3 with baseline, worst 1.20pp |
| adaptive | explained | 0 | 8 | 11.67% | 2007-05-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,29d202b,8b64db4); 4 modes, 4 with baseline, worst 0.97pp |
| adaptiveaa | explained | 0 | 6 | 9.05% | 2007-06-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.58pp); 1 modes, 1 with baseline, worst 0.58pp |
| adts | explained | 0 | 6 | 5.56% | 2012-05-18 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,29d202b); 3 modes, 3 with baseline, worst 1.39pp |
| aggregate | explained | 0 | 10 | 4.44% | 2012-05-18 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,29d202b); 7 modes, 7 with baseline, worst 0.73pp |
| asymma | explained | 0 | 4 | 6.64% | 2007-11-30 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 1 modes, 1 with baseline, worst 1.07pp; start 2007-11-30 vs 1993-07-30 |
| bab | explained | 0 | 22 | -11.72% | 2015-11-02 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.33pp); 4 modes, 4 with baseline, worst 1.33pp |
| babcrash | explained | 0 | 14 | -4.69% | 2015-11-02 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.33pp); 2 modes, 2 with baseline, worst 1.33pp |
| bac | explained | 0 | 40 | 2.30% | 1996-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9f46bce,5fa559b,b66b160); 2 modes, 2 with baseline, worst 1.02pp |
| bondintl | explained | 0 | 6 | 2.57% | 2014-06-30 | start = panel common start (latest inception BNDX 2013-06-04); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 2.44pp; start 2014-06-30 vs 2008-12-31 |
| breakdown | explained | 0 | 52 | 2.74% | 1996-02-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b DATA_SOURCES + 8b64db4 lint (pre-63a70cd; 8 modes, 8 with baseline, worst 1.34pp |
| carrytsmom | explained | 0 | 10 | 8.30% | 2007-02-01 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,82e30f2,8b64db4); 2 modes, 2 with baseline, worst 1.25pp; start label shift <=35d on 2 modes |
| cashtranche | explained | 0 | 4 | 10.11% | 2008-05-30 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 1 modes, 1 with baseline, worst 0.59pp; start 2008-05-30 vs 1994-01-31 |
| comcarry | explained | 0 | 10 | 11.15% | 2005-12-01 | approved last-trading-day month-end labelling (<=1.5pp; commits: 82e30f2); 3 modes, 3 with baseline, worst 0.77pp |
| dfzweig | explained | 0 | 4 | 9.75% | 2008-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.92pp); 1 modes, 1 with baseline, worst 0.92pp |
| dmsblends | deferred | 1 | 4 | 25.24% | 2025-04-30 | deferred: dmsblends short history; 2 modes, 0 with baseline, worst 0.00pp |
| dmscatalyst | fixed-after | 1 | 4 |  |  | FX-T5YIE-01 9362722 (22.72% vs bl 22.74%) |
| dynamicmacro | fixed-after | 1 | 4 |  |  | FX-T5YIE-01 9362722 (8.35% vs bl 8.36%) |
| dynmom | explained | 0 | 34 | 1.59% | 2016-02-01 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.82pp); 6 modes, 6 with baseline, worst 0.82pp |
| earnrev | drift-cagr (code changed since baseline) | 0 | 6 | 19.80% | 2024-04-30 | commits since baseline: 6434ad5 revert month-end change in dga, dmbear, earnrev, gpm / 5c2cc28 month-end: last trading day labels via trading_calen / 9830468 fix: log blind 'except Exception' swallows in 11 str; 3 modes, 3 with baseline, worst 7.34pp |
| ebp | explained | 0 | 6 | 11.85% | 2007-05-31 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 3 modes, 3 with baseline, worst 0.66pp; start 2007-05-31 vs 2002-07-31 |
| econmoat | explained | 0 | 8 | 12.38% | 2021-04-01 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,5c2cc28); 1 modes, 1 with baseline, worst 0.65pp |
| elder | explained | 0 | 22 | 1.15% | 2016-01-22 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9f46bce,5c2cc28); 3 modes, 3 with baseline, worst 0.93pp |
| elm | explained | 0 | 4 | 8.55% | 2007-07-31 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.16pp); 2 modes, 2 with baseline, worst 1.16pp |
| equity_pct | fixed-after | 0 | 6 | 7.74% | 2022-04-04 | FX-DSJUNK-01 a7184ea; 4 modes, 4 with baseline, worst 6.01pp; start 2022-04-04 vs 2002-07-30 |
| ern12 | explained | 0 | 6 | 8.81% | 2008-03-31 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 0.80pp; start 2008-03-31 vs 2005-09-30 |
| flexshort | drift-cagr (code changed since baseline) | 0 | 10 | -13.64% | 2016-02-29 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 3 modes, 3 with baseline, worst 2.53pp |
| gayedlrs | explained | 0 | 6 | 15.82% | 2008-03-31 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 1.45pp; start 2008-03-31 vs 2007-04-30 |
| gemvolcap | explained | 0 | 6 | 6.39% | 2008-05-30 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 1.54pp; start 2008-05-30 vs 2003-07-31 |
| goldmanbb | fixed-after | 0 | 4 | 4.15% | 2022-04-29 | FX-DSJUNK-01 a7184ea; 1 modes, 1 with baseline, worst 5.81pp; start 2022-04-29 vs 2007-05-31 |
| goldsilver | explained | 0 | 6 | 5.66% | 2008-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.06pp); 3 modes, 3 with baseline, worst 1.06pp |
| gtaa4 | explained | 0 | 22 | 7.45% | 2003-04-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.88pp); 8 modes, 8 with baseline, worst 0.88pp |
| gzkelly | explained | 0 | 6 | 8.74% | 2007-08-23 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 1.26pp); 3 modes, 3 with baseline, worst 1.26pp; start label shift <=35d on 3 modes |
| haa_gold2x | fixed-after | 1 | 4 |  |  | FX-HAA2X-01 a392ab2 |
| haa_simple2x | fixed-after | 1 | 4 |  |  | FX-HAA2X-01 a392ab2 |
| hestonsadka | explained | 0 | 16 | -0.05% | 2000-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9622a62,5fa559b); 5 modes, 5 with baseline, worst 1.16pp |
| hfea_real | explained | 0 | 6 | 22.81% | 2009-06-30 | start = panel common start (latest inception UPRO 2009-06-25); baseline started before that asset existed (pre-common-start build 91dc45b); 3 modes, 3 with baseline, worst 9.41pp; start 2009-06-30 vs 2006-06-30 |
| idiomom | drift-cagr (code changed since baseline) | 0 | 18 | 13.87% | 1998-03-31 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 63a70cd runner: definition-aware ticker discovery shared wit / 8314e5f month-end: last trading day labels via trading_calen; 5 modes, 5 with baseline, worst 1.43pp |
| inflationcompass | fixed-after | 1 | 4 |  |  | FX-T5YIE-01 9362722 (23.09% vs bl 23.19%) |
| ivol | drift-cagr (code changed since baseline) | 0 | 8 | 7.71% | 1996-02-29 | commits since baseline: 9f46bce dedupe stage 1: taa_common/{metrics,signals,ohlc} ho / 5fa559b DATA_SOURCES: module-level source declarations on 45 / 3d75632 month-end: last trading day labels (ivol, kda, laa2;; 2 modes, 2 with baseline, worst 4.74pp |
| jump01 | explained | 0 | 10 | 7.56% | 2008-05-19 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 650d484 FX-PATH-01 are result-neutral); drift vs 10-15 baseline is data vintage (worst 1.41pp); 2 modes, 2 with baseline, worst 1.41pp; start label shift <=35d on 2 modes |
| kalmantrend | explained | 0 | 6 | 6.94% | 2000-01-03 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.17pp); 2 modes, 2 with baseline, worst 1.17pp |
| laa2 | explained | 0 | 6 | 10.08% | 2008-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,3d75632); 7 modes, 7 with baseline, worst 0.72pp |
| lazy | explained | 0 | 220 | 37.08% | 2010-06-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (no code change since baseline); drift vs 10-15 baseline is data vintage (worst 0.89pp); 158 modes; 158 modes, 158 with baseline, worst 0.89pp |
| lethalcombo | drift-cagr (code changed since baseline) | 0 | 10 | -13.44% | 2017-07-31 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 4 modes, 4 with baseline, worst 2.97pp |
| liqmom | drift-cagr (code changed since baseline) | 0 | 14 | 18.57% | 2015-04-30 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / bed0179 month-end: last trading day labels (k-m batch: libme; 3 modes, 3 with baseline, worst 3.57pp |
| ma_adaptive | explained | 0 | 6 | 3.18% | 2007-06-13 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.74pp); 4 modes, 4 with baseline, worst 0.74pp |
| ma_guppy | explained | 0 | 6 | 5.14% | 2007-08-27 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.62pp); 3 modes, 3 with baseline, worst 0.62pp; start label shift <=35d on 3 modes |
| ma_hull | explained | 0 | 8 | -0.95% | 2007-06-25 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.83pp); 6 modes, 6 with baseline, worst 0.83pp |
| ma_triple | drift-cagr (code changed since baseline) | 0 | 6 | 3.22% | 2007-06-26 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 4 modes, 4 with baseline, worst 1.51pp; start label shift <=35d on 3 modes |
| madistance | explained | 0 | 10 | 16.66% | 1996-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9622a62,5fa559b,bed0179); 2 modes, 2 with baseline, worst 0.52pp |
| margrabe | explained | 0 | 6 | 9.59% | 2005-03-25 | start = panel common start (latest inception VNQ 2004-09-29); baseline started before that asset existed (pre-common-start build 91dc45b); 3 modes, 3 with baseline, worst 0.26pp; start 2005-03-25 vs 2003-03-28; start label shift <=35d on 1 modes |
| metalearner | explained | 0 | 6 | 13.83% | 2008-12-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,bed0179); 4 modes, 4 with baseline, worst 0.61pp |
| naaim | fail-explained | 1 | 4 |  |  | ticketed: naaim_exposure.csv missing (IA pull blocked) |
| netnet | explained | 0 | 16 | 0.00% | 2015-01-02 | baseline CAGR 0% (broken empty run); tip netnet/netnet_half still 0%, netnet_sc now live 5.03% from 2021 — stale/broken baseline, not a regression; 3 modes, 3 with baseline, worst 5.03pp; start 2021-01-04 vs 2015-01-02 |
| newfound_duration | explained | 0 | 6 | 1.31% | 2012-06-29 | start ~2mo earlier (2012-06 vs 2012-08); MaxDD identical all modes; approved month-end/first-position labelling (9c7781b) + small calendar shift; CAGR within ~0.4pp; 5 modes, 5 with baseline, worst 0.33pp; start 2012-06-29 vs 2012-08-31 |
| nightmom | explained | 0 | 8 | 20.24% | 2016-01-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.80pp); 2 modes, 2 with baseline, worst 0.80pp |
| olps_ftl | drift-cagr (code changed since baseline) | 0 | 30 | 32.39% | 2015-01-02 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 4 modes, 4 with baseline, worst 1.58pp |
| olps_modern | drift-cagr (code changed since baseline) | 0 | 274 | -9.54% | 2015-01-02 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 5 modes, 5 with baseline, worst 1.12pp |
| openmomentumtrio | explained | 0 | 6 | 11.81% | 2009-01-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.54pp); 2 modes, 2 with baseline, worst 0.54pp |
| oshaughnessy_mlv | explained | 0 | 12 | 7.95% | 2019-01-02 | baseline stale; matches INDEPENDENT_TESTS; 2 modes, 2 with baseline, worst 2.42pp; start 2019-01-02 vs 2018-01-02 |
| pead | drift-cagr (code changed since baseline) | 0 | 6 | -0.56% | 2017-11-30 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 9c7781b month-end (n-z): last trading day labels via trading / 9830468 fix: log blind 'except Exception' swallows in 11 str; 2 modes, 2 with baseline, worst 3.46pp |
| piotroski | drift-cagr (code changed since baseline) | 0 | 16 | 15.27% | 2016-02-01 | commits since baseline: 851f9dc FX-PATH-02b: cboe _with_data import ensure_cache; pi / 1b14cd9 FX-PATH-02: 30 strategies read caches via ensure_cac / 9f46bce dedupe stage 1: taa_common/{metrics,signals,ohlc} ho; 4 modes, 4 with baseline, worst 1.41pp |
| portfolioinsurance | drift-cagr (code changed since baseline) | 0 | 6 | 1.31% | 2007-05-30 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 4 modes, 4 with baseline, worst 4.46pp |
| profitability | explained | 0 | 6 | 17.63% | 2015-06-30 | baseline CAGR 0% from 1980 (broken empty run); tip live from 2015-06-30 with real CAGRs — stale/broken baseline, not a regression; 3 modes, 3 with baseline, worst 18.46pp; start 2015-06-30 vs 1980-01-02 |
| qlib_tra_daily | drift-cagr (code changed since baseline) | 0 | 126 | 22.24% | 2019-01-02 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 4 modes, 4 with baseline, worst 1.78pp |
| qmj | drift-cagr (code changed since baseline) | 0 | 20 | -0.56% | 2012-10-31 | commits since baseline: 1b14cd9 FX-PATH-02: 30 strategies read caches via ensure_cac / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 3 modes, 3 with baseline, worst 2.89pp |
| quantmom_fip | explained | 0 | 10 | 12.53% | 2016-03-01 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.02pp); 2 modes, 2 with baseline, worst 1.02pp |
| quantpedia_gtaa | explained | 0 | 10 | 12.16% | 2007-08-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.76pp); 3 modes, 3 with baseline, worst 0.76pp |
| qvm | explained | 0 | 22 | 13.02% | 1996-05-31 | baseline stale; matches INDEPENDENT_TESTS 13.02% from 1996-05-31; 1 modes, 1 with baseline, worst 6.48pp; start 1996-05-31 vs 2022-05-31 |
| riskmanagedmom | explained | 0 | 6 | 7.20% | 2008-06-13 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,9c7781b); 3 modes, 3 with baseline, worst 0.51pp; start label shift <=35d on 3 modes |
| riskparitytf | explained | 0 | 6 | 3.86% | 2009-05-29 | start = panel common start (latest inception RWO 2008-05-22); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 0.29pp; start 2009-05-29 vs 2007-02-28 |
| rvolshifter | explained | 0 | 6 | 16.94% | 2010-11-17 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.09pp); 4 modes, 4 with baseline, worst 1.09pp; start label shift <=35d on 4 modes |
| sacems | explained | 0 | 6 | 8.92% | 2008-05-30 | approved last-trading-day month-end labelling (<=1.5pp; commits: 735cc6c,5fa559b,9c7781b); 3 modes, 3 with baseline, worst 0.54pp; start label shift <=35d on 3 modes |
| sector_finimize | explained | 0 | 4 | 13.52% | 2019-07-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 839f3f8,5fa559b,9c7781b); 1 modes, 1 with baseline, worst 0.63pp |
| shootingstar | explained | 0 | 8 | 8.43% | 1993-04-27 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 1b14cd9 FX-PATH-02 + 9f46bce dedupe are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.59pp); 2 modes, 2 with baseline, worst 0.59pp |
| shortinterest | explained | 0 | 0 | -16.73% | 2010-04-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (no commits to strategy_shortinterest.py since 63a70cd); prior fullrun fail was missing finra_shortinterest.parquet in testdata_snapshot (built + added FX-SNAPDATA-02); drift vs 10-15 baseline is data vintage (worst 3.34pp); start OK; 3 modes, 3 with baseline, worst 3.34pp |
| shorttrend | explained | 0 | 6 | 4.03% | 2007-04-27 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.78pp); 2 modes, 2 with baseline, worst 0.78pp; start label shift <=35d on 2 modes |
| sop | explained | 0 | 4 | 7.86% | 1927-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,9c7781b); 2 modes, 2 with baseline, worst 0.59pp |
| spfrecession | fixed-after | 1 | 4 |  |  | FX-SPF-01 6d23795 (7.25% after) |
| spycomp | explained | 0 | 6 | 10.76% | 2014-03-31 | start = panel common start (latest inception BNDX 2013-06-04); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 1.46pp; start 2014-03-31 vs 2003-05-30 |
| stockmom | drift-cagr (code changed since baseline) | 0 | 104 | 17.61% | 1996-01-31 | commits since baseline: 1b14cd9 FX-PATH-02: 30 strategies read caches via ensure_cac / 839f3f8 FX-RF2: taa_common.loaders - 8 shared path-in loader / 9c7781b month-end (n-z): last trading day labels via trading; 12 modes, 12 with baseline, worst 1.85pp |
| stockmom2 | drift-cagr (code changed since baseline) | 0 | 376 | 19.96% | 1996-01-31 | commits since baseline: 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 55 modes, 55 with baseline, worst 4.28pp |
| stockmom3 | explained | 0 | 0 | 22.75% | 1996-01-31 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (no commits to strategy_stockmom3.py since 63a70cd); prior fullrun fail was missing vfisx_daily.csv in testdata_snapshot (added FX-SNAPDATA-02); drift vs 10-15 baseline is data vintage (worst 4.81pp); start OK; 18 modes, 18 with baseline, worst 4.81pp |
| supplychain | explained | 0 | 4 | 7.50% | 2018-06-29 | start = panel common start (latest inception XLC 2018-06-19); baseline started before that asset existed (pre-common-start build 91dc45b); 1 modes, 1 with baseline, worst 3.20pp; start 2018-06-29 vs 1998-12-31 |
| syyshort | drift-cagr (code changed since baseline) | 0 | 14 | -22.86% | 2017-02-28 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 9c7781b month-end (n-z): last trading day labels via trading; 3 modes, 3 with baseline, worst 3.06pp |
| taamacro25 | fail-explained | 1 | 4 |  |  | fredmd_full.csv was missing from the snapshot; rebuilt 2026-10-16 with data/pull_fredmd_full.py (57 of 62 series, same 5 FRED-MD-only names fail); 6.67% vs bl 7.53%, same 2003-12-31 start: FRED data vintage, no code change |
| tlh_stock | fail-explained | 1 | 6 |  |  | no baseline (failed in 10-15 study too); snapshot lacks per-stock 2015 PIT prices and FX-TLH-01 refuses live Yahoo offline; ticketed |
| tqqqband | explained | 0 | 6 | 40.44% | 2010-11-17 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.71pp); 2 modes, 2 with baseline, worst 0.71pp; start label shift <=35d on 2 modes |
| tqqquptrend | deferred | 1 | 4 |  |  | deferred: tqqquptrend MATE |
| trendfactor | explained | 0 | 24 | -1.77% | 1996-10-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9622a62,5fa559b,9c7781b); 3 modes, 3 with baseline, worst 0.75pp |
| turntuesday | explained | 0 | 6 | 4.21% | 1993-03-01 | baseline tatue_basic/strong had non-finite (inf) CAGR; tip finite from 1993-03 — stale/broken baseline; tatue_zero matches shape; 3 modes, 3 with baseline, worst 0.00pp; start 1993-03-22 vs 1993-01-29; start label shift <=35d on 1 modes; baseline CAGR not finite for 2 |
| tutor_student_keller | drift-start (code changed since baseline) | 0 | 88 | 10.46% | 2008-07-31 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 15 modes, 15 with baseline, worst 0.95pp; start 2015-11-30 vs 2013-09-30; start label shift <=35d on 2 modes |
| usdma | drift-cagr (code changed since baseline) | 0 | 4 | 10.50% | 2008-02-29 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 1 modes, 1 with baseline, worst 2.28pp |
| vapswitch | explained | 0 | 6 | 14.78% | 2014-05-30 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,9c7781b); 2 modes, 2 with baseline, worst 0.57pp; start label shift <=35d on 1 modes |
| verma_hmm | drift-cagr (code changed since baseline) | 0 | 180 | 8.63% | 2007-10-05 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 4 modes, 4 with baseline, worst 0.89pp; start label shift <=35d on 3 modes |
| vixadaptive | explained | 0 | 6 | 12.20% | 2008-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.56pp); 2 modes, 2 with baseline, worst 0.56pp |
| vixbackreentry | explained | 0 | 10 | 11.26% | 2008-12-31 | start 2007-07->2008-12 = VIX3M cache inception 2007-12-04 + WARMUP_DAYS=252 expanding 80th pct -> first ME signal 2008-12-31; baseline used longer VIX3M history (commit c38aa52 noted 2007-07-31); MaxDD base nearly unchanged; CAGR delta is shorter window not logic regression; 4 modes, 4 with baseline, worst 2.19pp; start 2008-12-31 vs 2007-07-31 |
| volmanaged | explained | 0 | 8 | 10.70% | 2009-06-30 | start = panel common start (latest inception UPRO 2009-06-25); baseline started before that asset existed (pre-common-start build 91dc45b); 6 modes, 6 with baseline, worst 5.37pp; start 2009-06-30 vs 2007-05-31 |
| volretro | explained | 0 | 12 | 9.10% | 2008-08-29 | start 2008-06-30->2008-08-29 (~60d); MaxDD identical; panel common-start / month-end labelling on shared tutor tickers; CAGR within 0.6pp most modes; 10 modes, 10 with baseline, worst 0.59pp; start 2008-08-29 vs 2008-06-30; start label shift <=35d on 2 modes |
| volume | explained | 0 | 10 | 10.98% | 2007-07-31 | start = panel common start (latest inception VEA 2007-07-26); baseline started before that asset existed (pre-common-start build 91dc45b); 5 modes, 5 with baseline, worst 0.54pp; start 2007-07-31 vs 2007-05-31 |
| volume2 | explained | 0 | 6 | 7.04% | 2007-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 63c40fa QF-07 (pre-63a70cd) are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.62pp); 1 modes, 1 with baseline, worst 0.62pp |
| wdppo | explained | 0 | 6 | 13.11% | 2009-11-30 | start = BIL common-start (2007-05-30) + weekly EMA130 PPO warmup (WK_WARMUP=130 ~2.5y) -> 2009-11-30; baseline 1995 predated BIL cash leg / panel common-start (91dc45b); MaxDD spy mode identical; 2 modes, 2 with baseline, worst 2.91pp; start 2009-11-30 vs 1995-07-31 |

## All results

<details><summary>Every strategy</summary>

| strategy | status | rc | secs | CAGR (1st mode) | start | notes |
|---|---|---|---|---|---|---|
| 200dmadefense | explained | 0 | 4 | 11.37% | 2020-02-28 | start = panel common start (latest inception DBMF 2019-05-08); baseline started before that asset existed (pre-common-start build 91dc45b); 6 modes, 6 with baseline, worst 5.65pp; start 2020-02-28 vs 1993-11-30 |
| 2ytrend | pass | 0 | 4 | 2.05% | 2003-07-31 | 1 modes, 1 with baseline, worst 0.00pp |
| 52wkhigh | explained | 0 | 12 | 7.56% | 1996-01-31 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.20pp); 3 modes, 3 with baseline, worst 1.20pp |
| aaa2 | pass | 0 | 14 | 6.55% | 2008-04-30 | 2 modes, 2 with baseline, worst 0.16pp |
| aahide | pass | 0 | 1792149353 | 4.04% | 2007-05-31 | FX-AAHIDE-01 27e69d2 (4.04% match baseline); 1 modes, 1 with baseline, worst 0.00pp |
| aapl_earnings | pass | 0 | 24 | 0.09% | 1980-12-12 | 3 modes, 3 with baseline, worst 0.00pp |
| absorption | pass | 0 | 6 | 6.88% | 2006-10-31 | 2 modes, 2 with baseline, worst 0.14pp; start label shift <=35d on 2 modes |
| aca | pass | 0 | 8 | 8.81% | 2008-05-16 | 2 modes, 2 with baseline, worst 0.16pp; start label shift <=35d on 2 modes |
| aca_daily | pass | 0 | 6 | 8.81% | 2008-05-16 | 1 modes, 1 with baseline, worst 0.07pp; start label shift <=35d on 1 modes |
| aca_goldsleeve | pass | 0 | 6 | 7.58% | 2008-05-16 | 1 modes, 1 with baseline, worst 0.28pp; start label shift <=35d on 1 modes |
| aca_reitsleeve | pass | 0 | 6 | 7.31% | 2008-05-16 | 1 modes, 1 with baseline, worst 0.15pp; start label shift <=35d on 1 modes |
| aca_stockssleeve | pass | 0 | 6 | 9.19% | 2008-05-16 | 1 modes, 1 with baseline, worst 0.20pp; start label shift <=35d on 1 modes |
| accruals | pass | 0 | 12 | 3.92% | 2018-01-02 | 2 modes, 2 with baseline, worst 0.13pp |
| acquirers_multiple | pass | 0 | 12 | 8.44% | 2015-02-02 | 2 modes, 2 with baseline, worst 0.28pp |
| adapmom | pass | 0 | 10 | 7.93% | 2008-06-30 | 9 modes, 9 with baseline, worst 0.00pp |
| adaptive | explained | 0 | 8 | 11.67% | 2007-05-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,29d202b,8b64db4); 4 modes, 4 with baseline, worst 0.97pp |
| adaptive6040 | pass | 0 | 6 | 12.78% | 2007-02-28 | 2 modes, 2 with baseline, worst 0.00pp |
| adaptive_canary | pass | 0 | 6 | 12.03% | 2009-06-03 | 1 modes, 1 with baseline, worst 0.22pp; start label shift <=35d on 1 modes |
| adaptiveaa | explained | 0 | 6 | 9.05% | 2007-06-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.58pp); 1 modes, 1 with baseline, worst 0.58pp |
| adaptivemom | pass | 0 | 8 | 7.88% | 2008-06-30 | 4 modes, 4 with baseline, worst 0.00pp |
| adm | pass | 0 | 6 | 14.05% | 2008-06-30 | 1 modes, 1 with baseline, worst 0.00pp |
| adm6 | pass | 0 | 6 | 16.61% | 2003-01-31 | 2 modes, 2 with baseline, worst 0.32pp |
| adts | explained | 0 | 6 | 5.56% | 2012-05-18 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,29d202b); 3 modes, 3 with baseline, worst 1.39pp |
| aggregate | explained | 0 | 10 | 4.44% | 2012-05-18 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,29d202b); 7 modes, 7 with baseline, worst 0.73pp |
| ahlspeed | pass | 0 | 8 | 1.09% | 1993-04-30 | 3 modes, 3 with baseline, worst 0.07pp |
| allweather | pass | 0 | 4 | 6.73% | 2006-02-28 | 1 modes, 1 with baseline, worst 0.00pp |
| amp | pass | 0 | 6 | 3.63% | 2008-04-30 | 3 modes, 3 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| anomalyhedge | pass | 0 | 4 | 9.65% | 2013-09-02 | 2 modes, 2 with baseline, worst 0.00pp; start label shift <=35d on 2 modes |
| anomalyorient | pass | 0 | 6 | 9.87% | 2016-06-30 | 2 modes, 2 with baseline, worst 0.06pp; start label shift <=35d on 1 modes |
| antonacci_parity | pass | 0 | 4 | 6.38% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.01pp; start label shift <=35d on 1 modes |
| aqrsize | pass | 0 | 6 | -1.80% | 2013-08-01 | 3 modes, 3 with baseline, worst 0.18pp |
| assetgrowth | pass | 0 | 12 | 0.09% | 2017-06-30 | 2 modes, 2 with baseline, worst 0.30pp |
| asymma | explained | 0 | 4 | 6.64% | 2007-11-30 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 1 modes, 1 with baseline, worst 1.07pp; start 2007-11-30 vs 1993-07-30 |
| asymmetric | pass | 0 | 6 | 10.72% | 2007-05-30 | 1 modes, 1 with baseline, worst 0.01pp |
| atrtiming | pass-nobl | 0 | 6 | 4.70% | 1993-04-29 | 2 modes, 0 with baseline, worst 0.00pp |
| attribselect | pass | 0 | 6 | 7.92% | 2012-05-18 | 1 modes, 1 with baseline, worst 0.25pp |
| awea | pass | 0 | 4 | 18.53% | 2019-01-31 | 2 modes, 2 with baseline, worst 0.01pp |
| awesome | pass-nobl | 0 | 6 | 6.34% | 2007-05-30 | 2 modes, 0 with baseline, worst 0.00pp |
| baa4 | pass | 0 | 14 | 8.43% | 2006-03-31 | 8 modes, 8 with baseline, worst 0.00pp |
| bab | explained | 0 | 22 | -11.72% | 2015-11-02 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.33pp); 4 modes, 4 with baseline, worst 1.33pp |
| babcrash | explained | 0 | 14 | -4.69% | 2015-11-02 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.33pp); 2 modes, 2 with baseline, worst 1.33pp |
| bac | explained | 0 | 40 | 2.30% | 1996-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9f46bce,5fa559b,b66b160); 2 modes, 2 with baseline, worst 1.02pp |
| barbelltrend | pass | 0 | 8 | 9.16% | 2009-06-30 | 2 modes, 2 with baseline, worst 0.38pp |
| bearfade | pass-nobl | 0 | 62 | 2.23% | 1999-01-04 | 60 modes, 0 with baseline, worst 0.00pp |
| benfelixtiming | pass | 0 | 4 | 11.84% | 2020-09-11 | 1 modes, 1 with baseline, worst 0.01pp |
| bfsector | pass | 0 | 6 | 9.87% | 2008-05-30 | 2 modes, 2 with baseline, worst 0.36pp; start label shift <=35d on 2 modes |
| bhansali_rptrend | pass | 0 | 8 | 19.61% | 2007-01-31 | 2 modes, 2 with baseline, worst 0.48pp; start label shift <=35d on 2 modes |
| blitzvv | pass | 0 | 16 | 9.17% | 2010-03-01 | 6 modes, 6 with baseline, worst 0.00pp |
| bll1992 | pass-nobl | 0 | 18 | 5.72% | 1993-04-12 | 15 modes, 0 with baseline, worst 0.00pp |
| bnpmom5 | pass | 0 | 10 | 2.76% | 2010-04-13 | 1 modes, 1 with baseline, worst 0.05pp; start label shift <=35d on 1 modes |
| bollinger | pass-nobl | 0 | 10 | 5.64% | 1993-02-26 | 3 modes, 0 with baseline, worst 0.00pp |
| bondclass_mom | pass | 0 | 6 | 5.78% | 2007-11-30 | 3 modes, 3 with baseline, worst 0.00pp |
| bondintl | explained | 0 | 6 | 2.57% | 2014-06-30 | start = panel common start (latest inception BNDX 2013-06-04); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 2.44pp; start 2014-06-30 vs 2008-12-31 |
| bondui1 | pass | 0 | 4 | 1.33% | 2013-07-31 | 2 modes, 2 with baseline, worst 0.00pp |
| breadth | pass | 0 | 8 | 11.31% | 2007-05-30 | 3 modes, 3 with baseline, worst 0.44pp |
| breadth_hmm | pass | 0 | 104 | 12.11% | 2003-02-28 | 3 modes, 3 with baseline, worst 0.00pp |
| breakbadtrend | pass | 0 | 6 | 4.07% | 2017-02-28 | 2 modes, 2 with baseline, worst 0.00pp |
| breakdown | explained | 0 | 52 | 2.74% | 1996-02-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b DATA_SOURCES + 8b64db4 lint (pre-63a70cd; 8 modes, 8 with baseline, worst 1.34pp |
| brodt_regime | pass-nobl | 0 | 14 | 9.41% | 1968-07-01 | 3 modes, 0 with baseline, worst 0.00pp |
| buffetteffect | pass-nobl | 0 | 12 | 9.38% | 2013-11-15 | 3 modes, 0 with baseline, worst 0.00pp |
| bulla_ms | pass | 0 | 90 | 9.68% | 2007-05-31 | 4 modes, 4 with baseline, worst 0.36pp; start label shift <=35d on 4 modes |
| caa | pass-nobl | 0 | 20 | 7.22% | 2009-06-30 | 6 modes, 0 with baseline, worst 0.00pp |
| calluzzo_mom | pass-nobl | 0 | 6 | 7.31% | 2008-08-29 | 3 modes, 0 with baseline, worst 0.00pp |
| canslim | pass-nobl | 0 | 16 | -1.22% | 2019-11-01 | 3 modes, 0 with baseline, worst 0.00pp |
| capevalue | pass | 0 | 4 | 7.46% | 2013-12-31 | 1 modes, 1 with baseline, worst 0.00pp |
| capitalmind_chase | pass | 0 | 4 | 8.55% | 2012-04-26 | 2 modes, 2 with baseline, worst 0.14pp; start label shift <=35d on 2 modes |
| carlsonadapt6040 | pass | 0 | 4 | 12.78% | 2007-02-28 | 1 modes, 1 with baseline, worst 0.00pp |
| carlsonvanguard | pass | 0 | 6 | 6.42% | 1999-11-30 | 1 modes, 1 with baseline, worst 0.00pp |
| carry | pass-nobl | 0 | 8 | 4.28% | 2009-02-27 | 4 modes, 0 with baseline, worst 0.00pp |
| carrymom2 | pass | 0 | 6 | 2.91% | 2007-06-01 | 1 modes, 1 with baseline, worst 0.14pp |
| carrytsmom | explained | 0 | 10 | 8.30% | 2007-02-01 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,82e30f2,8b64db4); 2 modes, 2 with baseline, worst 1.25pp; start label shift <=35d on 2 modes |
| carter12 | pass | 0 | 4 | 12.11% | 2008-03-31 | 1 modes, 1 with baseline, worst 0.00pp |
| cashoverlay | pass | 0 | 6 | 16.41% | 2016-12-22 | 4 modes, 4 with baseline, worst 0.00pp |
| cashtranche | explained | 0 | 4 | 10.11% | 2008-05-30 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 1 modes, 1 with baseline, worst 0.59pp; start 2008-05-30 vs 1994-01-31 |
| catbrake | pass | 0 | 8 | 29.94% | 2009-06-30 | 6 modes, 6 with baseline, worst 0.01pp |
| cboe_optidx | pass | 0 | 16 | 6.02% | 2007-05-31 | 19 modes, 19 with baseline, worst 0.21pp |
| cdaropt | pass | 0 | 6 | 6.11% | 2009-05-29 | 2 modes, 2 with baseline, worst 0.07pp; start label shift <=35d on 2 modes |
| cefmarkov | pass | 0 | 6 | 8.33% | 2012-11-30 | 1 modes, 1 with baseline, worst 0.00pp |
| centurymomentum | pass | 0 | 4 | 14.57% | 2016-08-31 | 1 modes, 1 with baseline, worst 0.00pp |
| chimeric | pass | 0 | 6 | 24.85% | 2015-12-31 | 2 modes, 2 with baseline, worst 0.01pp |
| cjtu_downside | pass | 0 | 6 | 12.85% | 2015-03-31 | 2 modes, 2 with baseline, worst 0.12pp; start label shift <=35d on 2 modes |
| comcarry | explained | 0 | 10 | 11.15% | 2005-12-01 | approved last-trading-day month-end labelling (<=1.5pp; commits: 82e30f2); 3 modes, 3 with baseline, worst 0.77pp |
| commdualmom | pass-nobl | 0 | 20 | 2.05% | 2007-04-30 | 24 modes, 0 with baseline, worst 0.00pp |
| commodityvalue | pass-nobl | 0 | 4 | 5.99% | 2015-07-01 | 2 modes, 0 with baseline, worst 0.00pp |
| commsat | pass | 0 | 4 | 11.04% | 2009-04-30 | 1 modes, 1 with baseline, worst 0.00pp |
| commsat_defrot | pass | 0 | 4 | 6.98% | 2010-05-31 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| compositedm | pass | 0 | 4 | 5.94% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| compositemomentum | pass | 0 | 6 | 11.88% | 2005-08-25 | 2 modes, 2 with baseline, worst 0.14pp; start label shift <=35d on 2 modes |
| concealedcarry | pass | 0 | 6 | 1.35% | 2007-09-03 | 1 modes, 1 with baseline, worst 0.05pp |
| condvol | pass | 0 | 4 | 13.32% | 2017-05-31 | 1 modes, 1 with baseline, worst 0.01pp |
| conover | pass-nobl | 0 | 4 | 13.65% | 2018-06-29 | 1 modes, 0 with baseline, worst 0.00pp |
| consensus_canary | pass | 0 | 6 | 7.27% | 2007-05-30 | 2 modes, 2 with baseline, worst 0.06pp |
| conservative | pass-nobl | 0 | 8 | 8.57% | 2018-04-02 | 2 modes, 0 with baseline, worst 0.00pp |
| correlation | pass | 0 | 16 | 5.43% | 2007-01-31 | 4 modes, 4 with baseline, worst 0.11pp; start label shift <=35d on 4 modes |
| corrregime | pass | 0 | 10 | 8.41% | 2008-09-23 | 1 modes, 1 with baseline, worst 0.31pp; start label shift <=35d on 1 modes |
| cpiaccel | pass | 0 | 4 | 6.60% | 2005-01-31 | 1 modes, 1 with baseline, worst 0.00pp |
| creditime | pass | 0 | 8 | 9.44% | 2007-08-31 | 6 modes, 6 with baseline, worst 0.00pp |
| crisisalpha | pass-nobl | 0 | 6 | 4.34% | 2007-06-08 | 2 modes, 0 with baseline, worst 0.00pp |
| crisisrot | pass-nobl | 0 | 8 | 9.49% | 2000-01-31 | 2 modes, 0 with baseline, worst 0.00pp |
| crowddiv | pass | 0 | 18 | 4.54% | 1997-06-02 | 1 modes, 1 with baseline, worst 0.09pp |
| ctascratch | pass | 0 | 4 | 7.48% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.10pp |
| cutlerrsi | pass | 0 | 6 | 10.45% | 2007-06-07 | 2 modes, 2 with baseline, worst 0.33pp |
| cvar_dynamic | pass | 0 | 6 | 6.15% | 2008-07-31 | 2 modes, 2 with baseline, worst 0.00pp |
| cvarconc | pass | 0 | 22 | 4.75% | 2006-02-28 | 2 modes, 2 with baseline, worst 0.00pp |
| daa3 | pass | 0 | 10 | 8.89% | 2003-07-31 | 2 modes, 2 with baseline, worst 0.00pp |
| darvas | pass | 0 | 12 | 10.80% | 2016-02-01 | 2 modes, 2 with baseline, worst 0.23pp |
| defabsret | pass | 0 | 154 | 7.12% | 2016-02-01 | 1 modes, 1 with baseline, worst 0.02pp |
| defcyc | pass-nobl | 0 | 10 | 10.23% | 2007-08-31 | 4 modes, 0 with baseline, worst 0.00pp |
| defensefirst | pass | 0 | 4 | 10.20% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| defensiverotation | pass | 0 | 4 | 3.30% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| defrot | pass | 0 | 6 | 8.63% | 2013-07-31 | 3 modes, 3 with baseline, worst 0.00pp |
| delongis | pass | 0 | 6 | 8.50% | 2008-05-30 | 2 modes, 2 with baseline, worst 0.15pp |
| desert | pass | 0 | 4 | 6.76% | 2004-11-30 | 1 modes, 1 with baseline, worst 0.00pp |
| dfzweig | explained | 0 | 4 | 9.75% | 2008-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.92pp); 1 modes, 1 with baseline, worst 0.92pp |
| dga | pass | 0 | 6 | 14.65% | 2013-01-31 | 1 modes, 1 with baseline, worst 0.00pp |
| dikhit | pass | 0 | 4 | 18.06% | 2019-07-31 | 2 modes, 2 with baseline, worst 0.04pp; start label shift <=35d on 1 modes |
| diversifieddm | pass | 0 | 6 | 8.12% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| divstreak | pass-nobl | 0 | 10 | 11.15% | 1996-01-31 | 1 modes, 0 with baseline, worst 0.00pp |
| dm3 | pass | 0 | 20 | 11.29% | 1997-04-30 | 5 modes, 5 with baseline, worst 0.01pp |
| dmbear | pass | 0 | 4 | 14.07% | 2009-06-30 | 1 modes, 1 with baseline, worst 0.00pp |
| dmdualroc | pass | 0 | 6 | 11.10% | 2008-02-20 | 1 modes, 1 with baseline, worst 0.15pp |
| dmrebound | pass | 0 | 4 | 2.82% | 2008-07-15 | 1 modes, 1 with baseline, worst 0.01pp; start label shift <=35d on 1 modes |
| dms_triad | pass-nobl | 0 | 4 | 8.52% | 2011-08-31 | 1 modes, 0 with baseline, worst 0.00pp |
| dmsbamboo | pass | 0 | 4 | 12.16% | 2020-05-29 | 3 modes, 3 with baseline, worst 0.01pp |
| dmsblends | deferred | 1 | 4 | 25.24% | 2025-04-30 | deferred: dmsblends short history; 2 modes, 0 with baseline, worst 0.00pp |
| dmscarrier | pass | 0 | 4 | 15.34% | 2022-02-28 | 1 modes, 1 with baseline, worst 0.01pp |
| dmscatalyst | fixed-after | 1 | 4 |  |  | FX-T5YIE-01 9362722 (22.72% vs bl 22.74%) |
| dmsglobalnav | pass-nobl | 0 | 4 | 12.30% | 2011-12-30 | 1 modes, 0 with baseline, worst 0.00pp |
| dmsltgain | pass | 0 | 8 | 14.83% | 2010-06-30 | 4 modes, 4 with baseline, worst 0.00pp |
| dmstriadplusplus | pass | 0 | 6 | 17.88% | 2022-09-30 | 3 modes, 3 with baseline, worst 0.01pp |
| dogsofthedow | pass-nobl | 0 | 6 | 6.26% | 2015-12-31 | 2 modes, 0 with baseline, worst 0.00pp |
| donchian | pass | 0 | 10 | 4.90% | 2007-05-30 | 5 modes, 5 with baseline, worst 0.27pp |
| donchian_ma | pass-nobl | 0 | 8 | 8.01% | 1993-08-17 | 2 modes, 0 with baseline, worst 0.00pp |
| downsideriskparity | pass | 0 | 4 | 7.67% | 2007-01-31 | 1 modes, 1 with baseline, worst 0.10pp; start label shift <=35d on 1 modes |
| downsidevol | pass | 0 | 4 | 10.21% | 2010-06-30 | 1 modes, 1 with baseline, worst 0.13pp |
| dualgate | pass | 0 | 4 | 23.38% | 2010-11-17 | 1 modes, 1 with baseline, worst 0.42pp; start label shift <=35d on 1 modes |
| dualthrust | pass-nobl | 0 | 8 | -6.30% | 1993-01-29 | 3 modes, 0 with baseline, worst 0.00pp |
| durham | pass | 0 | 4 | 2.59% | 2003-07-31 | 1 modes, 1 with baseline, worst 0.00pp |
| dynamicmacro | fixed-after | 1 | 4 |  |  | FX-T5YIE-01 9362722 (8.35% vs bl 8.36%) |
| dynmom | explained | 0 | 34 | 1.59% | 2016-02-01 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.82pp); 6 modes, 6 with baseline, worst 0.82pp |
| eaa | pass | 0 | 10 | 5.34% | 2008-06-02 | 1 modes, 1 with baseline, worst 0.00pp |
| earnings_breadth | pass | 0 | 4 | 10.07% | 2012-04-02 | 2 modes, 2 with baseline, worst 0.00pp |
| earnrev | drift-cagr (code changed since baseline) | 0 | 6 | 19.80% | 2024-04-30 | commits since baseline: 6434ad5 revert month-end change in dga, dmbear, earnrev, gpm / 5c2cc28 month-end: last trading day labels via trading_calen / 9830468 fix: log blind 'except Exception' swallows in 11 str; 3 modes, 3 with baseline, worst 7.34pp |
| ebp | explained | 0 | 6 | 11.85% | 2007-05-31 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 3 modes, 3 with baseline, worst 0.66pp; start 2007-05-31 vs 2002-07-31 |
| econmoat | explained | 0 | 8 | 12.38% | 2021-04-01 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,5c2cc28); 1 modes, 1 with baseline, worst 0.65pp |
| efaspyspread | pass | 0 | 6 | 1.73% | 2002-08-30 | 2 modes, 2 with baseline, worst 0.00pp |
| efficiente | pass | 0 | 8 | 6.91% | 2008-07-10 | 1 modes, 1 with baseline, worst 0.22pp; start label shift <=35d on 1 modes |
| elder | explained | 0 | 22 | 1.15% | 2016-01-22 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9f46bce,5c2cc28); 3 modes, 3 with baseline, worst 0.93pp |
| electiondrift | pass-nobl | 0 | 8 | 0.31% | 2000-11-07 | 3 modes, 0 with baseline, worst 0.00pp |
| elm | explained | 0 | 4 | 8.55% | 2007-07-31 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.16pp); 2 modes, 2 with baseline, worst 1.16pp |
| emus_spread | pass | 0 | 8 | 4.67% | 2003-06-30 | 5 modes, 5 with baseline, worst 0.14pp; start label shift <=35d on 2 modes |
| ensemble_goc | pass | 0 | 10 | 11.37% | 2019-06-28 | 2 modes, 2 with baseline, worst 0.10pp |
| equalrisk_factors | pass | 0 | 6 | 7.65% | 2013-08-30 | 2 modes, 2 with baseline, worst 0.00pp |
| equity_pct | fixed-after | 0 | 6 | 7.74% | 2022-04-04 | FX-DSJUNK-01 a7184ea; 4 modes, 4 with baseline, worst 6.01pp; start 2022-04-04 vs 2002-07-30 |
| equitymanagedfutures | pass | 0 | 4 | 13.13% | 2021-01-01 | 3 modes, 3 with baseline, worst 0.01pp |
| erbmom | pass | 0 | 6 | 1.24% | 2008-06-02 | 2 modes, 2 with baseline, worst 0.16pp |
| ern12 | explained | 0 | 6 | 8.81% | 2008-03-31 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 0.80pp; start 2008-03-31 vs 2005-09-30 |
| erptiming | pass-nobl | 0 | 4 | 8.74% | 1950-01-31 | 4 modes, 0 with baseline, worst 0.00pp |
| eydynamic | pass | 0 | 6 | 4.44% | 2003-12-31 | 2 modes, 2 with baseline, worst 0.00pp |
| faa2 | pass | 0 | 6 | 7.28% | 2007-11-30 | 2 modes, 2 with baseline, worst 0.23pp |
| faabestfolio | pass | 0 | 6 | 6.92% | 2007-11-30 | 1 modes, 1 with baseline, worst 0.10pp |
| faber12mhigh | pass | 0 | 4 | 5.45% | 2008-06-02 | 2 modes, 2 with baseline, worst 0.00pp |
| faber_hysteresis | pass | 0 | 6 | 4.44% | 2011-02-28 | 2 modes, 2 with baseline, worst 0.09pp |
| faber_nearhigh | pass | 0 | 6 | 8.74% | 2006-02-28 | 2 modes, 2 with baseline, worst 0.00pp |
| fabersectorrs | pass | 0 | 4 | 8.82% | 2008-02-29 | 1 modes, 1 with baseline, worst 0.00pp |
| factormom | pass | 0 | 6 | 10.26% | 2014-08-29 | 3 modes, 3 with baseline, worst 0.00pp |
| fastslow | pass | 0 | 6 | 5.03% | 1994-01-31 | 3 modes, 3 with baseline, worst 0.05pp |
| fcfaristocrats | pass | 0 | 6 | 16.67% | 2016-04-01 | 1 modes, 1 with baseline, worst 0.15pp |
| feargreed | pass | 0 | 6 | 7.39% | 2011-01-03 | 3 modes, 3 with baseline, worst 0.00pp |
| fidcycle | pass-nobl | 0 | 6 | 9.65% | 1998-12-31 | 1 modes, 0 with baseline, worst 0.00pp |
| finrl | pass | 0 | 4 | 17.64% | 2019-01-03 | 2 modes, 2 with baseline, worst 0.00pp |
| fiveasset | pass | 0 | 4 | 10.89% | 2007-02-28 | 1 modes, 1 with baseline, worst 0.00pp |
| fko_voltime | pass | 0 | 8 | 9.69% | 1993-01-29 | 3 modes, 3 with baseline, worst 0.00pp |
| flexshort | drift-cagr (code changed since baseline) | 0 | 10 | -13.64% | 2016-02-29 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 3 modes, 3 with baseline, worst 2.53pp |
| freefincal_dmma | pass | 0 | 6 | 11.97% | 1993-01-29 | 1 modes, 1 with baseline, worst 0.00pp |
| fx_safehaven | pass-nobl | 0 | 6 | -0.77% | 2008-04-30 | 3 modes, 0 with baseline, worst 0.00pp |
| fxcondmom | pass-nobl | 0 | 8 | -2.52% | 2006-06-30 | 5 modes, 0 with baseline, worst 0.00pp |
| fxequity | pass | 0 | 6 | 11.41% | 2008-04-30 | 4 modes, 4 with baseline, worst 0.34pp; start label shift <=35d on 2 modes |
| fxhedge | pass-nobl | 0 | 8 | 0.00% | 2007-02-13 | 3 modes, 0 with baseline, worst 0.00pp |
| fxxsmr | pass | 0 | 4 | -1.69% | 2008-02-29 | 1 modes, 1 with baseline, worst 0.00pp |
| gayedlrs | explained | 0 | 6 | 15.82% | 2008-03-31 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 1.45pp; start 2008-03-31 vs 2007-04-30 |
| gem4 | pass | 0 | 50 | 9.03% | 2008-05-30 | 18 modes, 18 with baseline, worst 0.00pp |
| gem_em | pass | 0 | 4 | 7.66% | 2008-07-14 | 1 modes, 1 with baseline, worst 0.08pp; start label shift <=35d on 1 modes |
| gemvolcap | explained | 0 | 6 | 6.39% | 2008-05-30 | start = panel common start (latest inception BIL 2007-05-30); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 1.54pp; start 2008-05-30 vs 2003-07-31 |
| ggce | pass | 0 | 4 | 12.87% | 2012-02-01 | 1 modes, 1 with baseline, worst 0.15pp |
| gh_credit | pass | 0 | 4 | 3.87% | 2008-04-30 | 1 modes, 1 with baseline, worst 0.02pp; start label shift <=35d on 1 modes |
| goldbtc_dualmom | pass | 0 | 6 | 63.78% | 2014-10-15 | 4 modes, 4 with baseline, worst 0.02pp |
| goldencross | pass-nobl | 0 | 12 | 12.17% | 1995-10-31 | 1 modes, 0 with baseline, worst 0.00pp |
| goldhaven | pass | 0 | 8 | 11.16% | 2004-11-30 | 6 modes, 6 with baseline, worst 0.00pp |
| goldmanbb | fixed-after | 0 | 4 | 4.15% | 2022-04-29 | FX-DSJUNK-01 a7184ea; 1 modes, 1 with baseline, worst 5.81pp; start 2022-04-29 vs 2007-05-31 |
| goldsilver | explained | 0 | 6 | 5.66% | 2008-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.06pp); 3 modes, 3 with baseline, worst 1.06pp |
| goldxmomentum | pass | 0 | 6 | 6.88% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| gonzalez | pass | 0 | 6 | 14.24% | 2008-02-29 | 3 modes, 3 with baseline, worst 0.00pp |
| gpm | pass | 0 | 6 | 6.53% | 2007-05-30 | 1 modes, 1 with baseline, worst 0.31pp |
| gpmv | pass | 0 | 6 | 6.38% | 2007-05-30 | 1 modes, 1 with baseline, worst 0.25pp |
| growthcycle | pass | 0 | 4 | 12.11% | 2008-07-01 | 1 modes, 1 with baseline, worst 0.16pp |
| gscore | pass | 0 | 8 | 12.98% | 2020-02-03 | 2 modes, 2 with baseline, worst 0.20pp |
| gtaa13 | pass | 0 | 4 | 5.74% | 2014-02-28 | 1 modes, 1 with baseline, worst 0.00pp |
| gtaa4 | explained | 0 | 22 | 7.45% | 2003-04-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.88pp); 8 modes, 8 with baseline, worst 0.88pp |
| gtaa5 | pass | 0 | 4 | 5.17% | 2008-03-31 | 1 modes, 1 with baseline, worst 0.00pp |
| gtaa_agg3 | pass | 0 | 4 | 8.30% | 2014-04-30 | 1 modes, 1 with baseline, worst 0.00pp |
| gtaa_agg6 | pass | 0 | 4 | 7.46% | 2014-05-01 | 1 modes, 1 with baseline, worst 0.00pp |
| gtt | pass-nobl | 0 | 4 | 11.45% | 2007-05-30 | 3 modes, 0 with baseline, worst 0.00pp |
| gzkelly | explained | 0 | 6 | 8.74% | 2007-08-23 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 8b64db4 lint are result-neutral); drift vs 10-15 baseline is data vintage (worst 1.26pp); 3 modes, 3 with baseline, worst 1.26pp; start label shift <=35d on 3 modes |
| haa3 | pass | 0 | 14 | 10.46% | 2008-07-31 | 10 modes, 10 with baseline, worst 0.00pp |
| haa_gold | pass | 0 | 4 | 16.08% | 2019-06-28 | 1 modes, 1 with baseline, worst 0.01pp |
| haa_gold2x | fixed-after | 1 | 4 |  |  | FX-HAA2X-01 a392ab2 |
| haa_simple2x | fixed-after | 1 | 4 |  |  | FX-HAA2X-01 a392ab2 |
| haavrp | pass | 0 | 4 | 16.08% | 2019-06-28 | 1 modes, 1 with baseline, worst 0.00pp |
| heikinashi | pass-nobl | 0 | 6 | 5.06% | 2007-05-30 | 2 modes, 0 with baseline, worst 0.00pp |
| herc | pass | 0 | 10 | 3.68% | 2007-10-31 | 3 modes, 3 with baseline, worst 0.22pp |
| hestonsadka | explained | 0 | 16 | -0.05% | 2000-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9622a62,5fa559b); 5 modes, 5 with baseline, worst 1.16pp |
| hfea_real | explained | 0 | 6 | 22.81% | 2009-06-30 | start = panel common start (latest inception UPRO 2009-06-25); baseline started before that asset existed (pre-common-start build 91dc45b); 3 modes, 3 with baseline, worst 9.41pp; start 2009-06-30 vs 2006-06-30 |
| highswitch | pass | 0 | 4 | 4.66% | 2015-10-27 | 1 modes, 1 with baseline, worst 0.00pp |
| highvix | pass | 0 | 8 | 3.61% | 2003-07-31 | 4 modes, 4 with baseline, worst 0.00pp |
| holygrail | pass-nobl | 0 | 6 | 2.54% | 1993-01-29 | 2 modes, 0 with baseline, worst 0.00pp |
| hrp | pass | 0 | 66 | 8.77% | 2016-03-01 | 3 modes, 3 with baseline, worst 0.03pp |
| huatai_sync | pass | 0 | 4 | 5.85% | 2008-08-29 | 2 modes, 2 with baseline, worst 0.00pp |
| hymom | pass-nobl | 0 | 4 | 2.56% | 2014-11-28 | 1 modes, 0 with baseline, worst 0.00pp |
| ichimoku | pass-nobl | 0 | 8 | 5.15% | 1993-04-14 | 2 modes, 0 with baseline, worst 0.00pp |
| idiomom | drift-cagr (code changed since baseline) | 0 | 18 | 13.87% | 1998-03-31 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 63a70cd runner: definition-aware ticker discovery shared wit / 8314e5f month-end: last trading day labels via trading_calen; 5 modes, 5 with baseline, worst 1.43pp |
| indmom | pass-nobl | 0 | 6 | 6.40% | 1999-06-30 | 4 modes, 0 with baseline, worst 0.00pp |
| industry_trends | pass | 0 | 20 | 18.20% | 1926-09-13 | 2 modes, 2 with baseline, worst 0.00pp |
| inflationcompass | fixed-after | 1 | 4 |  |  | FX-T5YIE-01 9362722 (23.09% vs bl 23.19%) |
| inflationthreshold | pass | 0 | 4 | 9.41% | 1999-01-01 | 1 modes, 1 with baseline, worst 0.02pp; start label shift <=35d on 1 modes |
| insider | pass-nobl | 0 | 6 | 6.90% | 2007-05-30 | 3 modes, 0 with baseline, worst 0.00pp |
| intlvalue | pass | 0 | 6 | 4.20% | 2003-06-30 | 3 modes, 3 with baseline, worst 0.00pp |
| intramonth | pass | 0 | 8 | 4.66% | 1999-12-31 | 2 modes, 2 with baseline, worst 0.17pp |
| investclock | pass | 0 | 6 | 8.16% | 1993-01-31 | 2 modes, 2 with baseline, worst 0.00pp |
| istec | pass-nobl | 0 | 4 | 1.51% | 2014-02-28 | 2 modes, 0 with baseline, worst 0.00pp |
| ivol | drift-cagr (code changed since baseline) | 0 | 8 | 7.71% | 1996-02-29 | commits since baseline: 9f46bce dedupe stage 1: taa_common/{metrics,signals,ohlc} ho / 5fa559b DATA_SOURCES: module-level source declarations on 45 / 3d75632 month-end: last trading day labels (ivol, kda, laa2;; 2 modes, 2 with baseline, worst 4.74pp |
| ivy | pass-nobl | 0 | 8 | 8.59% | 1994-01-31 | 2 modes, 0 with baseline, worst 0.00pp |
| ivy_top3 | pass | 0 | 4 | 7.67% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.11pp; start label shift <=35d on 1 modes |
| ivytiming | pass | 0 | 4 | 4.95% | 2008-05-15 | 1 modes, 1 with baseline, worst 0.01pp; start label shift <=35d on 1 modes |
| ixtsm | pass-nobl | 0 | 6 | 6.72% | 2007-06-29 | 3 modes, 0 with baseline, worst 0.00pp |
| jetsholiday | pass-nobl | 0 | 6 | 8.73% | 2015-05-18 | 3 modes, 0 with baseline, worst 0.00pp |
| jpmduration | pass | 0 | 4 | 1.03% | 2013-06-28 | 1 modes, 1 with baseline, worst 0.00pp |
| jump01 | explained | 0 | 10 | 7.56% | 2008-05-19 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 650d484 FX-PATH-01 are result-neutral); drift vs 10-15 baseline is data vintage (worst 1.41pp); 2 modes, 2 with baseline, worst 1.41pp; start label shift <=35d on 2 modes |
| kalmantrend | explained | 0 | 6 | 6.94% | 2000-01-03 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.17pp); 2 modes, 2 with baseline, worst 1.17pp |
| kda | pass | 0 | 8 | 8.11% | 2007-12-31 | 1 modes, 1 with baseline, worst 0.01pp |
| keltner | pass-nobl | 0 | 10 | 3.64% | 1993-01-29 | 3 modes, 0 with baseline, worst 0.00pp |
| kissmomentum | pass | 0 | 4 | 10.33% | 2008-03-31 | 1 modes, 1 with baseline, worst 0.00pp |
| kisssimple | pass | 0 | 6 | 8.39% | 2008-05-30 | 3 modes, 3 with baseline, worst 0.00pp |
| kmeansregime | pass | 0 | 8 | 6.35% | 2005-01-31 | 1 modes, 1 with baseline, worst 0.37pp |
| laa2 | explained | 0 | 6 | 10.08% | 2008-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,3d75632); 7 modes, 7 with baseline, worst 0.72pp |
| lazy | explained | 0 | 220 | 37.08% | 2010-06-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (no code change since baseline); drift vs 10-15 baseline is data vintage (worst 0.89pp); 158 modes; 158 modes, 158 with baseline, worst 0.89pp |
| lean_examples | pass | 0 | 10 | 9.16% | 2006-04-10 | 3 modes, 3 with baseline, worst 0.00pp |
| lemperiere | pass | 0 | 6 | 2.95% | 2007-08-31 | 3 modes, 3 with baseline, worst 0.00pp |
| lethalcombo | drift-cagr (code changed since baseline) | 0 | 10 | -13.44% | 2017-07-31 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 4 modes, 4 with baseline, worst 2.97pp |
| libmeta | pass-nobl | 0 | 6 | 11.84% | 2012-05-18 | 2 modes, 0 with baseline, worst 0.00pp |
| liqmom | drift-cagr (code changed since baseline) | 0 | 14 | 18.57% | 2015-04-30 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / bed0179 month-end: last trading day labels (k-m batch: libme; 3 modes, 3 with baseline, worst 3.57pp |
| lmms | pass-nobl | 0 | 6 | 8.80% | 2012-12-31 | 3 modes, 0 with baseline, worst 0.00pp |
| longterm_reversal | pass | 0 | 6 | 19.84% | 1999-01-29 | 3 modes, 3 with baseline, worst 0.17pp; start label shift <=35d on 3 modes |
| ltdchrp | pass | 0 | 14 | 4.48% | 2007-10-31 | 2 modes, 2 with baseline, worst 0.11pp |
| ma_adaptive | explained | 0 | 6 | 3.18% | 2007-06-13 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.74pp); 4 modes, 4 with baseline, worst 0.74pp |
| ma_envelope | pass | 0 | 6 | 5.97% | 2007-08-07 | 4 modes, 4 with baseline, worst 0.40pp; start label shift <=35d on 4 modes |
| ma_guppy | explained | 0 | 6 | 5.14% | 2007-08-27 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.62pp); 3 modes, 3 with baseline, worst 0.62pp; start label shift <=35d on 3 modes |
| ma_hull | explained | 0 | 8 | -0.95% | 2007-06-25 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.83pp); 6 modes, 6 with baseline, worst 0.83pp |
| ma_multitimeframe | pass | 0 | 6 | 8.68% | 2008-03-31 | 3 modes, 3 with baseline, worst 0.10pp |
| ma_triple | drift-cagr (code changed since baseline) | 0 | 6 | 3.22% | 2007-06-26 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 4 modes, 4 with baseline, worst 1.51pp; start label shift <=35d on 3 modes |
| macroholdings | pass | 0 | 6 | 7.67% | 2012-05-18 | 2 modes, 2 with baseline, worst 0.18pp |
| macroregime_taa | pass | 0 | 22 | 6.27% | 1993-04-01 | 3 modes, 3 with baseline, worst 0.27pp |
| madistance | explained | 0 | 10 | 16.66% | 1996-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9622a62,5fa559b,bed0179); 2 modes, 2 with baseline, worst 0.52pp |
| mag7_regime | pass-nobl | 0 | 6 | 14.98% | 2013-05-31 | 1 modes, 0 with baseline, worst 0.00pp |
| magicquality | pass | 0 | 10 | 13.82% | 2016-01-04 | 3 modes, 3 with baseline, worst 0.27pp |
| mamabear | pass | 0 | 4 | 7.15% | 2015-04-30 | 1 modes, 1 with baseline, worst 0.00pp |
| margrabe | explained | 0 | 6 | 9.59% | 2005-03-25 | start = panel common start (latest inception VNQ 2004-09-29); baseline started before that asset existed (pre-common-start build 91dc45b); 3 modes, 3 with baseline, worst 0.26pp; start 2005-03-25 vs 2003-03-28; start label shift <=35d on 1 modes |
| mattei_mom | pass-nobl | 0 | 6 | 14.95% | 2014-01-31 | 4 modes, 0 with baseline, worst 0.00pp |
| mavote | pass | 0 | 6 | 8.60% | 2008-03-04 | 3 modes, 3 with baseline, worst 0.33pp; start label shift <=35d on 3 modes |
| maxddopt | pass | 0 | 4 | 2.80% | 2008-05-30 | deferred: maxddopt QF-12; 1 modes, 1 with baseline, worst 0.02pp |
| maxsharpe | pass | 0 | 6 | 6.81% | 2007-09-28 | 1 modes, 1 with baseline, worst 0.00pp |
| mctriplet | pass | 0 | 4 | 12.95% | 2008-12-31 | 2 modes, 2 with baseline, worst 0.00pp |
| medianduration | pass | 0 | 4 | 2.33% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.04pp; start label shift <=35d on 1 modes |
| mediansector | pass | 0 | 4 | 19.14% | 2018-12-31 | 1 modes, 1 with baseline, worst 0.01pp |
| merton_rule | pass | 0 | 6 | 4.42% | 2003-12-31 | 1 modes, 1 with baseline, worst 0.00pp |
| merton_rule2 | pass | 0 | 6 | 5.76% | 2003-12-31 | 1 modes, 1 with baseline, worst 0.00pp |
| metalearner | explained | 0 | 6 | 13.83% | 2008-12-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,bed0179); 4 modes, 4 with baseline, worst 0.61pp |
| metatrader_nn | pending |  |  |  |  |  |
| miffrerallis | pass | 0 | 6 | 3.65% | 2008-01-31 | 2 modes, 2 with baseline, worst 0.00pp |
| minervini | pass-nobl | 0 | 12 | 16.36% | 1995-10-31 | 1 modes, 0 with baseline, worst 0.00pp |
| mlrank | pending |  |  |  |  |  |
| momentumseq | pass-nobl | 0 | 14 | 1.79% | 1993-04-27 | 4 modes, 0 with baseline, worst 0.00pp |
| momentumturningpoints | pass | 0 | 4 | 8.79% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| momscale | pass | 0 | 8 | 8.81% | 2008-06-30 | 7 modes, 7 with baseline, worst 0.00pp |
| movement | pass | 0 | 4 | 6.92% | 2008-05-23 | 1 modes, 1 with baseline, worst 0.05pp; start label shift <=35d on 1 modes |
| msci_condrebal | pass | 0 | 8 | 13.76% | 1997-05-30 | 2 modes, 2 with baseline, worst 0.19pp |
| multicanary | pass | 0 | 6 | 9.67% | 2009-06-03 | 1 modes, 1 with baseline, worst 0.18pp; start label shift <=35d on 1 modes |
| multifactor_risk | pass-nobl | 0 | 4 | 17.21% | 2016-09-01 | 1 modes, 0 with baseline, worst 0.00pp |
| multiindicator | pass | 0 | 8 | 8.02% | 2003-11-03 | 1 modes, 1 with baseline, worst 0.03pp; start label shift <=35d on 1 modes |
| naaim | fail-explained | 1 | 4 |  |  | ticketed: naaim_exposure.csv missing (IA pull blocked) |
| netnet | explained | 0 | 16 | 0.00% | 2015-01-02 | baseline CAGR 0% (broken empty run); tip netnet/netnet_half still 0%, netnet_sc now live 5.03% from 2021 — stale/broken baseline, not a regression; 3 modes, 3 with baseline, worst 5.03pp; start 2021-01-04 vs 2015-01-02 |
| networkmom | pass | 0 | 8 | 1.53% | 2011-12-30 | 2 modes, 2 with baseline, worst 0.00pp |
| neville | pass | 0 | 6 | 8.27% | 2007-05-31 | 4 modes, 4 with baseline, worst 0.00pp |
| newfound_duration | explained | 0 | 6 | 1.31% | 2012-06-29 | start ~2mo earlier (2012-06 vs 2012-08); MaxDD identical all modes; approved month-end/first-position labelling (9c7781b) + small calendar shift; CAGR within ~0.4pp; 5 modes, 5 with baseline, worst 0.33pp; start 2012-06-29 vs 2012-08-31 |
| nightmom | explained | 0 | 8 | 20.24% | 2016-01-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.80pp); 2 modes, 2 with baseline, worst 0.80pp |
| ninesig | pass | 0 | 6 | 44.15% | 2012-06-29 | 2 modes, 2 with baseline, worst 0.01pp |
| nordea | pass | 0 | 4 | 3.18% | 2002-07-31 | 3 modes, 3 with baseline, worst 0.00pp |
| novelltacticalbond | pass | 0 | 4 | 3.53% | 2013-12-31 | 1 modes, 1 with baseline, worst 0.00pp |
| nr7 | pass | 0 | 6 | 1.76% | 1999-01-04 | 2 modes, 2 with baseline, worst 0.00pp |
| nrtz | pass-nobl | 0 | 6 | 9.16% | 2012-05-31 | 4 modes, 0 with baseline, worst 0.00pp |
| ocrp | pass | 0 | 12 | 4.97% | 2007-10-31 | 1 modes, 1 with baseline, worst 0.04pp |
| olps_classic | pending |  |  |  |  |  |
| olps_extended | pass | 0 | 238 | 10.40% | 2015-01-02 | 12 modes, 12 with baseline, worst 0.29pp |
| olps_finol | pending |  |  |  |  |  |
| olps_ftl | drift-cagr (code changed since baseline) | 0 | 30 | 32.39% | 2015-01-02 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 4 modes, 4 with baseline, worst 1.58pp |
| olps_ktpt_scrp | pending |  |  |  |  |  |
| olps_meanreversion | pending |  |  |  |  |  |
| olps_meta | pass-nobl | 0 | 324 | 13.97% | 2015-01-02 | deferred: olps_meta survivorship; 7 modes, 0 with baseline, worst 0.00pp |
| olps_modern | drift-cagr (code changed since baseline) | 0 | 274 | -9.54% | 2015-01-02 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 5 modes, 5 with baseline, worst 1.12pp |
| olps_modern2 | pass-nobl | 0 | 48 | 9.38% | 2015-01-02 | 6 modes, 0 with baseline, worst 0.00pp |
| olps_pattern | pass-nobl | 0 | 2032 | 10.40% | 2015-01-02 | deferred: olps_pattern runtime; 12 modes, 0 with baseline, worst 0.00pp |
| olps_recent | pending |  |  |  |  |  |
| olps_recent2 | pending |  |  |  |  |  |
| olps_relp | pass-nobl | 0 | 420 | -0.86% | 2015-01-02 | 2 modes, 0 with baseline, worst 0.00pp |
| olps_tco | pending |  |  |  |  |  |
| oops | pass-nobl | 0 | 8 | 3.65% | 1993-01-29 | 3 modes, 0 with baseline, worst 0.00pp |
| openmomentumtrio | explained | 0 | 6 | 11.81% | 2009-01-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.54pp); 2 modes, 2 with baseline, worst 0.54pp |
| optimum3 | pass | 0 | 6 | 10.26% | 2007-12-31 | 1 modes, 1 with baseline, worst 0.46pp |
| opttrend | pass | 0 | 6 | 4.37% | 2011-05-31 | 1 modes, 1 with baseline, worst 0.33pp |
| oshaughnessy | pass-nobl | 0 | 14 | 8.44% | 2019-01-02 | 3 modes, 0 with baseline, worst 0.00pp |
| oshaughnessy_mlv | explained | 0 | 12 | 7.95% | 2019-01-02 | baseline stale; matches INDEPENDENT_TESTS; 2 modes, 2 with baseline, worst 2.42pp; start 2019-01-02 vs 2018-01-02 |
| overnight | pass | 0 | 18 | 15.94% | 2005-01-31 | 6 modes, 6 with baseline, worst 0.00pp |
| paa2 | pass | 0 | 8 | 7.56% | 2008-05-30 | FX-PAA2-01 9e6b978 (+0.00pp); 5 modes, 5 with baseline, worst 0.00pp |
| paaa | pass | 0 | 4 | 8.36% | 2005-09-30 | 2 modes, 2 with baseline, worst 0.00pp |
| pairedswitch | pass | 0 | 4 | 11.17% | 2002-12-23 | 1 modes, 1 with baseline, worst 0.00pp |
| pairtrade | pass | 0 | 24 | 0.85% | 1999-03-10 | 3 modes, 3 with baseline, worst 0.11pp |
| papabear | pass | 0 | 4 | 8.42% | 2014-06-30 | 1 modes, 1 with baseline, worst 0.00pp |
| parabolicsar | pass-nobl | 0 | 8 | 2.80% | 1993-01-29 | 2 modes, 0 with baseline, worst 0.00pp |
| payout | pass | 0 | 6 | 8.10% | 2007-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| pcp | pass | 0 | 4 | 7.84% | 2010-05-31 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| pead | drift-cagr (code changed since baseline) | 0 | 6 | -0.56% | 2017-11-30 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 9c7781b month-end (n-z): last trading day labels via trading / 9830468 fix: log blind 'except Exception' swallows in 11 str; 2 modes, 2 with baseline, worst 3.46pp |
| percentilechannels | pass | 0 | 4 | 0.00% | 2007-02-21 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| permgave | pass | 0 | 4 | 8.61% | 2014-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| permlequeux | pass | 0 | 4 | 8.70% | 2009-06-30 | 1 modes, 1 with baseline, worst 0.00pp |
| physmom | pass | 0 | 12 | 1.32% | 2016-05-31 | 1 modes, 1 with baseline, worst 0.18pp |
| piardseasonality | pass-nobl | 0 | 4 | 7.84% | 2007-06-01 | 1 modes, 0 with baseline, worst 0.00pp |
| piotroski | drift-cagr (code changed since baseline) | 0 | 16 | 15.27% | 2016-02-01 | commits since baseline: 851f9dc FX-PATH-02b: cboe _with_data import ensure_cache; pi / 1b14cd9 FX-PATH-02: 30 strategies read caches via ensure_cac / 9f46bce dedupe stage 1: taa_common/{metrics,signals,ohlc} ho; 4 modes, 4 with baseline, worst 1.41pp |
| portfolioinsurance | drift-cagr (code changed since baseline) | 0 | 6 | 1.31% | 2007-05-30 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 4 modes, 4 with baseline, worst 4.46pp |
| pragmatic_aa | pass | 0 | 6 | 13.61% | 2009-04-30 | 3 modes, 3 with baseline, worst 0.00pp |
| pragmaticaa | pass-nobl | 0 | 6 | 8.42% | 2010-01-01 | 3 modes, 0 with baseline, worst 0.00pp |
| prefomc | pass | 0 | 6 | 4.14% | 1993-01-29 | 2 modes, 2 with baseline, worst 0.00pp |
| preholiday | pass | 0 | 6 | 3.30% | 1993-01-29 | 2 modes, 2 with baseline, worst 0.00pp |
| prepeak | pass | 0 | 8 | 11.56% | 2008-05-30 | 2 modes, 2 with baseline, worst 0.00pp |
| profiler | pass-nobl | 0 | 4 |  |  | 0 modes, 0 with baseline, worst 0.00pp |
| profitability | explained | 0 | 6 | 17.63% | 2015-06-30 | baseline CAGR 0% from 1980 (broken empty run); tip live from 2015-06-30 with real CAGRs — stale/broken baseline, not a regression; 3 modes, 3 with baseline, worst 18.46pp; start 2015-06-30 vs 1980-01-02 |
| qlib_tra | pending |  |  |  |  |  |
| qlib_tra_daily | drift-cagr (code changed since baseline) | 0 | 126 | 22.24% | 2019-01-02 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 4 modes, 4 with baseline, worst 1.78pp |
| qmj | drift-cagr (code changed since baseline) | 0 | 20 | -0.56% | 2012-10-31 | commits since baseline: 1b14cd9 FX-PATH-02: 30 strategies read caches via ensure_cac / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 3 modes, 3 with baseline, worst 2.89pp |
| qtaasectors | pass | 0 | 6 | 9.59% | 2008-05-30 | 3 modes, 3 with baseline, worst 0.05pp |
| quadrantstack | pass | 0 | 4 | 27.39% | 2023-10-02 | 1 modes, 1 with baseline, worst 0.03pp |
| quantmom_fip | explained | 0 | 10 | 12.53% | 2016-03-01 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.02pp); 2 modes, 2 with baseline, worst 1.02pp |
| quantpedia_gtaa | explained | 0 | 10 | 12.16% | 2007-08-29 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.76pp); 3 modes, 3 with baseline, worst 0.76pp |
| quintswitch | pass | 0 | 6 | 9.24% | 2003-09-05 | 1 modes, 1 with baseline, worst 0.21pp; start label shift <=35d on 1 modes |
| qvm | explained | 0 | 22 | 13.02% | 1996-05-31 | baseline stale; matches INDEPENDENT_TESTS 13.02% from 1996-05-31; 1 modes, 1 with baseline, worst 6.48pp; start 1996-05-31 vs 2022-05-31 |
| raa4 | pass | 0 | 24 | 8.93% | 2007-04-30 | 8 modes, 8 with baseline, worst 0.26pp |
| racontrarian | pass | 0 | 4 | 14.50% | 2018-12-31 | 3 modes, 3 with baseline, worst 0.00pp |
| rafidynamic | pass | 0 | 10 | 15.53% | 2021-03-31 | 1 modes, 1 with baseline, worst 0.20pp |
| ramp | pass-nobl | 0 | 130 | 13.41% | 2015-01-30 | 2 modes, 0 with baseline, worst 0.00pp |
| rangevoltiming | pass | 0 | 4 | 12.23% | 2007-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| rbreaker | pass | 0 | 8 | -5.77% | 1993-01-29 | 3 modes, 3 with baseline, worst 0.27pp |
| rebalflow | pass | 0 | 4 | 3.28% | 2002-08-23 | 1 modes, 1 with baseline, worst 0.16pp |
| regimes | pass-nobl | 0 | 8 | 4.26% | 2007-12-03 | deferred: regimes pre-2006; 2 modes, 0 with baseline, worst 0.00pp |
| regimeswitch | pass | 0 | 12 | 12.29% | 2015-12-31 | 1 modes, 1 with baseline, worst 0.00pp |
| regimev2 | pass | 0 | 8 | 10.37% | 2007-05-31 | 6 modes, 6 with baseline, worst 0.34pp |
| reitseas | pass | 0 | 4 | 4.32% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| reliefgate | pass-nobl | 0 | 6 | 15.95% | 2011-05-16 | 1 modes, 0 with baseline, worst 0.00pp |
| richman2026 | pass | 0 | 4 | 11.52% | 2004-12-31 | 1 modes, 1 with baseline, worst 0.00pp |
| riskconscious | pass-nobl | 0 | 408 | 7.08% | 2016-02-29 | 2 modes, 0 with baseline, worst 0.00pp |
| riskmanagedmom | explained | 0 | 6 | 7.20% | 2008-06-13 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,9c7781b); 3 modes, 3 with baseline, worst 0.51pp; start label shift <=35d on 3 modes |
| riskparitytf | explained | 0 | 6 | 3.86% | 2009-05-29 | start = panel common start (latest inception RWO 2008-05-22); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 0.29pp; start 2009-05-29 vs 2007-02-28 |
| riskpremia | pass | 0 | 6 | 8.05% | 2007-05-30 | 3 modes, 3 with baseline, worst 0.01pp |
| robeco_dsa | pass-nobl | 0 | 4 | 7.61% | 2022-05-02 | FX-DSJUNK-01 a7184ea; 2 modes, 0 with baseline, worst 0.00pp |
| robustaa | pass | 0 | 4 | 4.99% | 2014-06-03 | 2 modes, 2 with baseline, worst 0.06pp; start label shift <=35d on 2 modes |
| rp3 | pass | 0 | 6 | 7.17% | 2008-06-02 | 2 modes, 2 with baseline, worst 0.02pp |
| rpgoldscv | pass | 0 | 4 | 4.48% | 2011-06-22 | 2 modes, 2 with baseline, worst 0.04pp; start label shift <=35d on 2 modes |
| rpmomentum | pass | 0 | 6 | 11.55% | 2008-03-11 | 2 modes, 2 with baseline, worst 0.06pp; start label shift <=35d on 2 modes |
| rsi2 | pass | 0 | 6 | 7.94% | 2008-05-02 | 2 modes, 2 with baseline, worst 0.12pp; start label shift <=35d on 2 modes |
| rtrc | pass-nobl | 0 | 4 | 5.58% | 2002-08-30 | 1 modes, 0 with baseline, worst 0.00pp |
| russelldms | pass | 0 | 4 | 8.93% | 2008-02-11 | 1 modes, 1 with baseline, worst 0.00pp |
| rvolshifter | explained | 0 | 6 | 16.94% | 2010-11-17 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 1.09pp); 4 modes, 4 with baseline, worst 1.09pp; start label shift <=35d on 4 modes |
| sacems | explained | 0 | 6 | 8.92% | 2008-05-30 | approved last-trading-day month-end labelling (<=1.5pp; commits: 735cc6c,5fa559b,9c7781b); 3 modes, 3 with baseline, worst 0.54pp; start label shift <=35d on 3 modes |
| sacevs | pass-nobl | 0 | 6 | 8.85% | 2007-05-31 | 2 modes, 0 with baseline, worst 0.00pp |
| saltydog | pass | 0 | 6 | 7.62% | 2007-08-24 | 2 modes, 2 with baseline, worst 0.39pp |
| sbg | pass | 0 | 12 | 7.04% | 2004-12-31 | 3 modes, 3 with baseline, worst 0.15pp |
| secmom | pass | 0 | 18 | 15.68% | 1996-07-31 | 4 modes, 4 with baseline, worst 0.28pp |
| sector_andreu | pass-nobl | 0 | 4 | 6.61% | 2019-06-28 | 3 modes, 0 with baseline, worst 0.00pp |
| sector_asalpha | pass-nobl | 0 | 4 | 18.47% | 2020-03-31 | 1 modes, 0 with baseline, worst 0.00pp |
| sector_bcm | pass | 0 | 4 | 9.98% | 2018-12-31 | 1 modes, 1 with baseline, worst 0.26pp |
| sector_blacklitterman | pass-nobl | 0 | 6 | 12.33% | 2001-12-31 | 2 modes, 0 with baseline, worst 0.00pp |
| sector_compass | pass | 0 | 6 | 22.93% | 2003-01-31 | 1 modes, 1 with baseline, worst 0.29pp |
| sector_dns | pass | 0 | 4 | 11.71% | 2019-06-28 | 2 modes, 2 with baseline, worst 0.39pp; start label shift <=35d on 2 modes |
| sector_dorsey | pass | 0 | 4 | 14.11% | 1926-12-01 | 2 modes, 2 with baseline, worst 0.00pp |
| sector_finimize | explained | 0 | 4 | 13.52% | 2019-07-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 839f3f8,5fa559b,9c7781b); 1 modes, 1 with baseline, worst 0.63pp |
| sector_graph | pass | 0 | 6 | 18.23% | 2018-06-29 | 3 modes, 3 with baseline, worst 0.00pp |
| sector_hec | pass | 0 | 6 | -1.21% | 2020-06-30 | 1 modes, 1 with baseline, worst 0.00pp |
| sector_mg99 | pass | 0 | 6 | 5.63% | 1926-12-01 | 2 modes, 2 with baseline, worst 0.00pp |
| sector_miao | pass | 0 | 20 | -4.89% | 2025-01-31 | 2 modes, 2 with baseline, worst 0.00pp |
| sector_rbi | pass | 0 | 4 | 9.91% | 2018-12-31 | 1 modes, 1 with baseline, worst 0.07pp |
| sector_salotra | pass-nobl | 0 | 4 | 6.70% | 2008-01-31 | 1 modes, 0 with baseline, worst 0.00pp |
| sector_sarwar | pass-nobl | 0 | 4 | 19.30% | 2022-10-31 | 3 modes, 0 with baseline, worst 0.00pp |
| sector_sassetti | pass-nobl | 0 | 4 | 12.92% | 2018-09-28 | 3 modes, 0 with baseline, worst 0.00pp |
| sector_varadi | pass | 0 | 6 | 20.26% | 2019-06-06 | 1 modes, 1 with baseline, worst 0.00pp |
| sector_zarattini | pass-nobl | 0 | 4 | 17.39% | 1927-06-01 | 2 modes, 0 with baseline, worst 0.00pp |
| sectordef | pass-nobl | 0 | 6 | -2.27% | 2018-12-31 | 5 modes, 0 with baseline, worst 0.00pp |
| sectorts | pass | 0 | 4 | 9.80% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.05pp |
| sellinmay | pass | 0 | 4 | 7.02% | 2007-05-31 | 1 modes, 1 with baseline, worst 0.00pp |
| sentiment_canary | pass | 0 | 6 | 4.20% | 2009-06-03 | 2 modes, 2 with baseline, worst 0.00pp |
| sentinel | pass | 0 | 6 | 13.02% | 2009-05-05 | 1 modes, 1 with baseline, worst 0.06pp; start label shift <=35d on 1 modes |
| sepplucic | pass-nobl | 0 | 8 | 9.19% | 2008-12-03 | 3 modes, 0 with baseline, worst 0.00pp |
| sgtrend | pass-nobl | 0 | 6 | 7.21% | 1993-08-02 | 1 modes, 0 with baseline, worst 0.00pp |
| shareholder_yield | pass-nobl | 0 | 10 | 9.61% | 2015-06-01 | 2 modes, 0 with baseline, worst 0.00pp |
| shootingstar | explained | 0 | 8 | 8.43% | 1993-04-27 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 1b14cd9 FX-PATH-02 + 9f46bce dedupe are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.59pp); 2 modes, 2 with baseline, worst 0.59pp |
| shortinterest | explained | 0 | 0 | -16.73% | 2010-04-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (no commits to strategy_shortinterest.py since 63a70cd); prior fullrun fail was missing finra_shortinterest.parquet in testdata_snapshot (built + added FX-SNAPDATA-02); drift vs 10-15 baseline is data vintage (worst 3.34pp); start OK; 3 modes, 3 with baseline, worst 3.34pp |
| shorttrend | explained | 0 | 6 | 4.03% | 2007-04-27 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.78pp); 2 modes, 2 with baseline, worst 0.78pp; start label shift <=35d on 2 modes |
| shu_jump | pass | 0 | 648 | 5.06% | 1993-01-29 | 3 modes, 3 with baseline, worst 0.27pp |
| sigdays | pass | 0 | 4 | 5.16% | 2008-05-14 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| siliconsatoshi | pass | 0 | 6 | 34.21% | 2014-10-28 | 7 modes, 7 with baseline, worst 0.02pp |
| sinalittle | pass-nobl | 0 | 6 | 10.23% | 2009-08-31 | 1 modes, 0 with baseline, worst 0.00pp |
| skewtrade | pass | 0 | 6 | 0.14% | 2007-05-31 | 1 modes, 1 with baseline, worst 0.33pp |
| sop | explained | 0 | 4 | 7.86% | 1927-01-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,9c7781b); 2 modes, 2 with baseline, worst 0.59pp |
| soxlsoxspair | pass-nobl | 0 | 16 | 2.37% | 2010-03-11 | 8 modes, 0 with baseline, worst 0.00pp |
| spectralarb | pass-nobl | 0 | 36 | -3.85% | 2016-02-29 | 1 modes, 0 with baseline, worst 0.00pp |
| spfrecession | fixed-after | 1 | 4 |  |  | FX-SPF-01 6d23795 (7.25% after) |
| spillover | pass | 0 | 4 | 3.64% | 2007-10-31 | 1 modes, 1 with baseline, worst 0.00pp |
| splitlookback | pass | 0 | 4 | 7.41% | 2008-05-30 | 1 modes, 1 with baseline, worst 0.00pp |
| spycomp | explained | 0 | 6 | 10.76% | 2014-03-31 | start = panel common start (latest inception BNDX 2013-06-04); baseline started before that asset existed (pre-common-start build 91dc45b); 2 modes, 2 with baseline, worst 1.46pp; start 2014-03-31 vs 2003-05-30 |
| stockmom | drift-cagr (code changed since baseline) | 0 | 104 | 17.61% | 1996-01-31 | commits since baseline: 1b14cd9 FX-PATH-02: 30 strategies read caches via ensure_cac / 839f3f8 FX-RF2: taa_common.loaders - 8 shared path-in loader / 9c7781b month-end (n-z): last trading day labels via trading; 12 modes, 12 with baseline, worst 1.85pp |
| stockmom2 | drift-cagr (code changed since baseline) | 0 | 376 | 19.96% | 1996-01-31 | commits since baseline: 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 55 modes, 55 with baseline, worst 4.28pp |
| stockmom3 | explained | 0 | 0 | 22.75% | 1996-01-31 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (no commits to strategy_stockmom3.py since 63a70cd); prior fullrun fail was missing vfisx_daily.csv in testdata_snapshot (added FX-SNAPDATA-02); drift vs 10-15 baseline is data vintage (worst 4.81pp); start OK; 18 modes, 18 with baseline, worst 4.81pp |
| stockpick | pass-nobl | 0 | 3606 | 12.87% | 1996-05-31 | 9 modes, 0 with baseline, worst 0.00pp |
| stockpick_pit | pending |  |  |  |  |  |
| stress_ensemble | pass | 0 | 6 | 10.21% | 2008-07-23 | 3 modes, 3 with baseline, worst 0.23pp; start label shift <=35d on 3 modes |
| stressreversal | pass | 0 | 8 | 5.43% | 2006-04-11 | 7 modes, 7 with baseline, worst 0.13pp |
| streversal | pass-nobl | 0 | 18 | 3.23% | 2015-01-09 | 5 modes, 0 with baseline, worst 0.00pp |
| sts | pass | 0 | 4 | 5.94% | 1999-01-04 | 1 modes, 1 with baseline, worst 0.00pp |
| supplychain | explained | 0 | 4 | 7.50% | 2018-06-29 | start = panel common start (latest inception XLC 2018-06-19); baseline started before that asset existed (pre-common-start build 91dc45b); 1 modes, 1 with baseline, worst 3.20pp; start 2018-06-29 vs 1998-12-31 |
| syyshort | drift-cagr (code changed since baseline) | 0 | 14 | -22.86% | 2017-02-28 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 9c7781b month-end (n-z): last trading day labels via trading; 3 modes, 3 with baseline, worst 3.06pp |
| taamacro25 | fail-explained | 1 | 4 |  |  | fredmd_full.csv was missing from the snapshot; rebuilt 2026-10-16 with data/pull_fredmd_full.py (57 of 62 series, same 5 FRED-MD-only names fail); 6.67% vs bl 7.53%, same 2003-12-31 start: FRED data vintage, no code change |
| tacticalpp | pass | 0 | 4 | 6.97% | 2008-03-05 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| tacticalyield | pass-nobl | 0 | 4 | 0.00% | 2010-09-21 | FX-TACYLD-01 6c98a75; 1 modes, 0 with baseline, worst 0.00pp |
| tango_fundtiming | pass-nobl | 0 | 20 | 0.45% | 2017-07-03 | 4 modes, 0 with baseline, worst 0.00pp |
| taylor3day | pass | 0 | 6 | 3.37% | 1993-01-29 | 2 modes, 2 with baseline, worst 0.00pp |
| tco | pass-nobl | 0 | 16 | -11.89% | 2015-01-02 | 7 modes, 0 with baseline, worst 0.00pp |
| tdseq | pass | 0 | 6 | 2.32% | 1999-01-04 | 2 modes, 2 with baseline, worst 0.00pp |
| tfbeta | pass | 0 | 18 | 3.23% | 2007-06-01 | 1 modes, 1 with baseline, worst 0.04pp |
| thinkselect | pass | 0 | 6 | 7.35% | 2012-05-18 | 3 modes, 3 with baseline, worst 0.48pp |
| thinkv2 | pass | 0 | 6 | 9.71% | 2012-05-18 | 4 modes, 4 with baseline, worst 0.00pp |
| threeway | pass | 0 | 4 | 9.49% | 2008-05-15 | 1 modes, 1 with baseline, worst 0.13pp; start label shift <=35d on 1 modes |
| tlh | pass-nobl | 0 | 22 | 11.80% | 2011-07-14 | 7 modes, 0 with baseline, worst 0.00pp |
| tlh_stock | fail-explained | 1 | 6 |  |  | no baseline (failed in 10-15 study too); snapshot lacks per-stock 2015 PIT prices and FX-TLH-01 refuses live Yahoo offline; ticketed |
| tqqqband | explained | 0 | 6 | 40.44% | 2010-11-17 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.71pp); 2 modes, 2 with baseline, worst 0.71pp; start label shift <=35d on 2 modes |
| tqqquptrend | deferred | 1 | 4 |  |  | deferred: tqqquptrend MATE |
| tqxdiversifier | pass-nobl | 0 | 10 | 9.86% | 2020-06-02 | 2 modes, 0 with baseline, worst 0.00pp |
| treasurymedian | pass-nobl | 0 | 6 | 3.72% | 2007-06-29 | 3 modes, 0 with baseline, worst 0.00pp |
| treasuryreturns | pass | 0 | 4 | 2.96% | 2007-05-31 | 1 modes, 1 with baseline, worst 0.00pp |
| trendbonds | pass | 0 | 4 | 3.05% | 2014-01-23 | 1 modes, 1 with baseline, worst 0.03pp; start label shift <=35d on 1 modes |
| trendcluster | pass | 0 | 6 | 7.58% | 2007-03-30 | 2 modes, 2 with baseline, worst 0.00pp |
| trendfactor | explained | 0 | 24 | -1.77% | 1996-10-31 | approved last-trading-day month-end labelling (<=1.5pp; commits: 9622a62,5fa559b,9c7781b); 3 modes, 3 with baseline, worst 0.75pp |
| trendfolios | pass | 0 | 4 | 7.26% | 2010-06-30 | 1 modes, 1 with baseline, worst 0.00pp |
| trendfriend | pass | 0 | 4 | 3.84% | 2009-07-07 | 1 modes, 1 with baseline, worst 0.04pp; start label shift <=35d on 1 modes |
| trending_value | pass-nobl | 0 | 12 | 8.87% | 2015-09-01 | 2 modes, 0 with baseline, worst 0.00pp |
| trendycmacro | pass | 0 | 6 | 9.03% | 2008-03-18 | 1 modes, 1 with baseline, worst 0.27pp; start label shift <=35d on 1 modes |
| trinity | pass | 0 | 4 | 6.13% | 2008-03-05 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| triplet15x | pass-nobl | 0 | 4 | 16.63% | 2011-02-28 | 1 modes, 0 with baseline, worst 0.00pp |
| tscsblend | pass | 0 | 6 | 0.51% | 2008-11-28 | 2 modes, 2 with baseline, worst 0.00pp |
| tsmboundaries | pass-nobl | 0 | 6 | 16.69% | 2022-04-29 | FX-DSJUNK-01 a7184ea; 4 modes, 0 with baseline, worst 0.00pp |
| tsmom_factor | pass | 0 | 4 | 2.05% | 2009-02-27 | 1 modes, 1 with baseline, worst 0.00pp |
| ttmsqueeze | pass-nobl | 0 | 10 | 0.93% | 1993-04-27 | 2 modes, 0 with baseline, worst 0.00pp |
| turbulence | pass | 0 | 4 | 14.29% | 2016-12-30 | 2 modes, 2 with baseline, worst 0.14pp; start label shift <=35d on 2 modes |
| turnmonth | pass | 0 | 6 | 3.76% | 2007-05-30 | 3 modes, 3 with baseline, worst 0.00pp |
| turntuesday | explained | 0 | 6 | 4.21% | 1993-03-01 | baseline tatue_basic/strong had non-finite (inf) CAGR; tip finite from 1993-03 — stale/broken baseline; tatue_zero matches shape; 3 modes, 3 with baseline, worst 0.00pp; start 1993-03-22 vs 1993-01-29; start label shift <=35d on 1 modes; baseline CAGR not finite for 2 |
| turtle_multi | pass-nobl | 0 | 8 | 5.43% | 1993-08-24 | 4 modes, 0 with baseline, worst 0.00pp |
| turtlesoup | pass-nobl | 0 | 8 | -0.22% | 1993-04-06 | 4 modes, 0 with baseline, worst 0.00pp |
| tutor_student | pass | 0 | 48 | 8.43% | 2006-03-31 | FX-TUTOR-01 PANEL_UNIVERSE; tutors match baa4/daa3 post-6683eb1; 6 modes, 6 with baseline, worst 0.00pp |
| tutor_student_keller | drift-start (code changed since baseline) | 0 | 88 | 10.46% | 2008-07-31 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 15 modes, 15 with baseline, worst 0.95pp; start 2015-11-30 vs 2013-09-30; start label shift <=35d on 2 modes |
| uis | pass | 0 | 6 | 0.00% | 2002-11-29 | 1 modes, 1 with baseline, worst 0.00pp |
| uscam | pass | 0 | 4 | 6.68% | 2008-07-14 | 1 modes, 1 with baseline, worst 0.09pp; start label shift <=35d on 1 modes |
| usdma | drift-cagr (code changed since baseline) | 0 | 4 | 10.50% | 2008-02-29 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45; 1 modes, 1 with baseline, worst 2.28pp |
| utilrs | pass | 0 | 4 | 7.28% | 1998-12-25 | 1 modes, 1 with baseline, worst 0.00pp; start label shift <=35d on 1 modes |
| v19d | pass | 0 | 6 | 17.46% | 2007-06-29 | 1 modes, 1 with baseline, worst 0.11pp |
| vaa8 | pass-nobl | 0 | 14 | 11.78% | 2005-09-30 | 12 modes, 0 with baseline, worst 0.00pp |
| vanguard_dual2 | pass | 0 | 8 | 6.56% | 1998-11-30 | 1 modes, 1 with baseline, worst 0.25pp |
| vapswitch | explained | 0 | 6 | 14.78% | 2014-05-30 | approved last-trading-day month-end labelling (<=1.5pp; commits: 5fa559b,9c7781b); 2 modes, 2 with baseline, worst 0.57pp; start label shift <=35d on 1 modes |
| varadigrowthinflation | pass | 0 | 4 | 14.83% | 1999-09-30 | 1 modes, 1 with baseline, worst 0.17pp; start label shift <=35d on 1 modes |
| vcp | pass-nobl | 0 | 46 | 5.73% | 2015-05-29 | 2 modes, 0 with baseline, worst 0.00pp |
| verdad_countercyclical | pass | 0 | 6 | 10.53% | 2006-11-30 | 2 modes, 2 with baseline, worst 0.23pp |
| verma_hmm | drift-cagr (code changed since baseline) | 0 | 180 | 8.63% | 2007-10-05 | commits since baseline: 5fa559b DATA_SOURCES: module-level source declarations on 45 / 8b64db4 lint(F841,B007,B018): remove/neutralize unused vars ; 4 modes, 4 with baseline, worst 0.89pp; start label shift <=35d on 3 modes |
| virag | pass | 0 | 12 | 6.03% | 2007-12-31 | 4 modes, 4 with baseline, worst 0.00pp |
| vixadaptive | explained | 0 | 6 | 12.20% | 2008-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp); drift vs 10-15 baseline is data vintage not 5fa559b (worst 0.56pp); 2 modes, 2 with baseline, worst 0.56pp |
| vixbackreentry | explained | 0 | 10 | 11.26% | 2008-12-31 | start 2007-07->2008-12 = VIX3M cache inception 2007-12-04 + WARMUP_DAYS=252 expanding 80th pct -> first ME signal 2008-12-31; baseline used longer VIX3M history (commit c38aa52 noted 2007-07-31); MaxDD base nearly unchanged; CAGR delta is shorter window not logic regression; 4 modes, 4 with baseline, worst 2.19pp; start 2008-12-31 vs 2007-07-31 |
| vixbackward | pass-nobl | 0 | 8 | 1.00% | 2007-12-31 | 2 modes, 0 with baseline, worst 0.00pp |
| vixbottom | pass | 0 | 6 | 4.39% | 2008-05-16 | 1 modes, 1 with baseline, worst 0.10pp; start label shift <=35d on 1 modes |
| vixburst | pass | 0 | 6 | -1.01% | 1993-12-30 | 1 modes, 1 with baseline, worst 0.00pp |
| vixshield | pass | 0 | 4 | 15.49% | 2019-05-31 | 2 modes, 2 with baseline, worst 0.01pp |
| vixterm | pass-nobl | 0 | 12 | 12.08% | 2011-01-04 | 4 modes, 0 with baseline, worst 0.00pp |
| vmm | pass | 0 | 6 | 9.76% | 1980-01-02 | 1 modes, 1 with baseline, worst 0.12pp |
| volcarry | pass-nobl | 0 | 6 | 1.35% | 2013-11-19 | 1 modes, 0 with baseline, worst 0.00pp |
| volmanaged | explained | 0 | 8 | 10.70% | 2009-06-30 | start = panel common start (latest inception UPRO 2009-06-25); baseline started before that asset existed (pre-common-start build 91dc45b); 6 modes, 6 with baseline, worst 5.37pp; start 2009-06-30 vs 2007-05-31 |
| volmanaged_multifactor | pass | 0 | 4 | 9.69% | 2016-07-29 | 2 modes, 2 with baseline, worst 0.00pp |
| volofvol | pass | 0 | 10 | 8.17% | 2007-05-31 | 3 modes, 3 with baseline, worst 0.11pp |
| volretro | explained | 0 | 12 | 9.10% | 2008-08-29 | start 2008-06-30->2008-08-29 (~60d); MaxDD identical; panel common-start / month-end labelling on shared tutor tickers; CAGR within 0.6pp most modes; 10 modes, 10 with baseline, worst 0.59pp; start 2008-08-29 vs 2008-06-30; start label shift <=35d on 2 modes |
| volume | explained | 0 | 10 | 10.98% | 2007-07-31 | start = panel common start (latest inception VEA 2007-07-26); baseline started before that asset existed (pre-common-start build 91dc45b); 5 modes, 5 with baseline, worst 0.54pp; start 2007-07-31 vs 2007-05-31 |
| volume2 | explained | 0 | 6 | 7.04% | 2007-05-30 | tip matches pre-DATA_SOURCES 63a70cd on snapshot (+0.00pp all modes; post-63a70cd commits 5fa559b + 63c40fa QF-07 (pre-63a70cd) are result-neutral); drift vs 10-15 baseline is data vintage (worst 0.62pp); 1 modes, 1 with baseline, worst 0.62pp |
| volweightedmom | pass | 0 | 6 | 12.92% | 2005-11-30 | 2 modes, 2 with baseline, worst 0.00pp |
| vrba | pass-nobl | 0 | 10 | 6.23% | 2014-05-28 | 3 modes, 0 with baseline, worst 0.00pp |
| vrp | pass | 0 | 4 | 6.77% | 2008-06-16 | 1 modes, 1 with baseline, worst 0.14pp; start label shift <=35d on 1 modes |
| waffr | pass-nobl | 0 | 12 | 12.95% | 1996-03-29 | 1 modes, 0 with baseline, worst 0.00pp |
| wdppo | explained | 0 | 6 | 13.11% | 2009-11-30 | start = BIL common-start (2007-05-30) + weekly EMA130 PPO warmup (WK_WARMUP=130 ~2.5y) -> 2009-11-30; baseline 1995 predated BIL cash leg / panel common-start (91dc45b); MaxDD spy mode identical; 2 modes, 2 with baseline, worst 2.91pp; start 2009-11-30 vs 1995-07-31 |
| weekend | pass | 0 | 6 | 9.17% | 2007-05-30 | 2 modes, 2 with baseline, worst 0.38pp |
| weinstein | pass-nobl | 0 | 12 | 9.57% | 2015-10-01 | 2 modes, 0 with baseline, worst 0.00pp |
| xsmom | pass-nobl | 0 | 32 | -2.33% | 1996-02-01 | 10 modes, 0 with baseline, worst 0.00pp |
| yccm | pass | 0 | 4 | 2.96% | 2007-06-29 | 1 modes, 1 with baseline, worst 0.00pp |
| yieldcurve | pass | 0 | 6 | 9.59% | 2007-05-31 | 3 modes, 3 with baseline, worst 0.00pp |
| zakamulin_indrot | pass-nobl | 0 | 4 | 11.52% | 2003-08-01 | 2 modes, 0 with baseline, worst 0.00pp |
| zakamulin_opt | pass | 0 | 8 | 8.32% | 1999-03-31 | 5 modes, 5 with baseline, worst 0.01pp |
| zambranomomentum | pass | 0 | 74 | 9.10% | 2008-05-01 | 5 modes, 5 with baseline, worst 0.10pp |
| zweig | pass | 0 | 4 | 10.78% | 2007-07-03 | 1 modes, 1 with baseline, worst 0.00pp |

</details>
