> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Cross-section gate results — 2026-10-16

- **Branch:** `cross-section-gate` (from `origin/fix-exit1` tip at gate start)
- **Sample:** `docs/CROSS_SECTION.csv` (70 strategies, all families; excludes `stockpick` / `stockpick_pit`)
- **Mode:** `TAA_DATA_DIR=/workspace/testdata_snapshot` `SKIP_PLOTS=1` `TAA_OFFLINE=1` `TAA_SKIP_FRESHNESS=1`
- **Baseline file:** `docs/baselines/strategy_baselines_2026-10-15.csv`
- **Pass rule:** exit 0 + equity; start vs baseline (or explained); CAGR within **0.5pp** of any baseline variant, OR explained (baseline stale matching indep, snapshot gap ticketed, deferred).
**Deferred (not fixed):** tqqquptrend MATE, MONTHEND, olps_meta survivorship, olps_pattern runtime, maxddopt QF-12, dmsblends, regimes pre-2006.

## Pass rate

```
DONE=69 PASS=67 DEFERRED=2 HARD=66 HARD_PASS=65
PASS_RATE=98.5% (65/66) excluding deferred
PASS_RATE_STRICT=97.1% (67/69) of done
```

### Notes on explained / deferred

- **qvm / oshaughnessy_mlv:** baseline CSV stale; match `docs/INDEPENDENT_TESTS.md` (qvm 13.02% from 1996-05-31; osh_mlv 8.0–9.8% from 2019-01-02).

- **naaim:** snapshot missing `naaim_exposure.csv`; `pull_naaim` blocked (web.archive SSL); ticketed in `docs/proposed_tickets.csv`.

- **sacevs:** first run failed (missing `sacevs_earnings.csv`); restored from wt-indep into snapshot + worktree; rerun passed.

- **regimes / olps_meta:** deferred decisions — scored as deferred notes, not code fixes.

- **metatrader_nn (fail-cagr, 9.46% vs 5.77%):** baseline stale — independent test 10.6%; DM Bear pool member never runs and output label META truncated history to 2012-05-18. Fixed META in FX-DSJUNK-04 (11.12% from 2007-05-30); DM Bear + baseline ticketed. Counted as a fail here (run on tip e13414f).
- **Gate verdict (03:30 AM PT):** strict pass rate 97.1% with only mlrank pending; even if mlrank fails the rate stays above 90% (67/70 = 95.7%). Full suite started 03:02 AM PT on tip e13414f (docs/FULL_RERUN_2026-10-16.md).

## Per-strategy table

| strategy | family | status | CAGR run | CAGR bl | start run | start bl | notes |
|---|---|---|---|---|---|---|---|
| strategy_gem4 | taa_momentum | pass | 9.99% | 9.99% | 2008-05-30 | 2008-05-30 | within 0.00pp of gem_dual_12_1 |
| strategy_gtaa5 | taa_momentum | pass | 5.17% | 5.17% | 2008-03-31 | 2008-03-31 | within 0.00pp of gtaa5 |
| strategy_gtaa4 | taa_momentum | pass | 7.45% | 7.44% | 2003-04-30 | 2003-04-30 | within 0.01pp of gtaa_top3_modern_1m_sahm |
| strategy_faber12mhigh | taa_momentum | pass | 4.73% | 4.74% | 2008-06-02 | 2008-06-02 | within 0.00pp of faber12m_nocash |
| strategy_faber_hysteresis | taa_momentum | pass | 5.61% | 5.56% | 2008-12-31 | 2008-12-31 | within 0.05pp of faber_rsgated |
| strategy_compositedm | taa_momentum | pass | 5.94% | 5.94% | 2008-05-30 | 2008-05-30 | within 0.00pp of compositedm_standard |
| strategy_compositemomentum | taa_momentum | pass | 11.88% | 11.82% | 2005-08-25 | 2005-09-06 | within 0.06pp of composite_standard; start 2005-08-25 vs bl 2005-09-06 |
| strategy_centurymomentum | taa_momentum | pass | 14.57% | 14.58% | 2016-08-31 | 2016-08-31 | within 0.00pp of centurymomentum_standard |
| strategy_adaptivemom | taa_momentum | pass | 7.88% | 7.88% | 2008-06-30 | 2008-06-30 | within 0.00pp of adaptmom_volregime |
| strategy_dualgate | taa_momentum | pass | 23.38% | 22.96% | 2010-11-17 | 2010-11-24 | within 0.42pp of dualgate_standard; start 2010-11-17 vs bl 2010-11-24 |
| strategy_xsmom | taa_momentum | pass-nobl | -2.33% |  | 1996-02-01 |  | 10 modes with CAGR; no baseline row |
| strategy_sgtrend | taa_momentum | pass-nobl | 7.21% |  | 1993-08-02 |  | 1 modes with CAGR; no baseline row |
| strategy_aaa2 | allocation | pass | 6.55% | 6.51% | 2008-04-30 | 2008-04-30 | within 0.03pp of extended |
| strategy_haa3 | allocation | pass | 10.71% | 10.71% | 2003-07-31 | 2003-07-31 | within 0.00pp of haa_balanced_g8t4 |
| strategy_daa3 | allocation | pass | 8.89% | 8.89% | 2003-07-31 | 2003-07-31 | within 0.00pp of daa |
| strategy_baa4 | allocation | pass | 8.43% | 8.43% | 2006-03-31 | 2006-03-31 | within 0.00pp of baa_g12 |
| strategy_paa2 | allocation | pass | 10.28% | 10.28% | 2008-05-30 | 2008-05-30 | within 0.00pp of paa_sahm |
| strategy_paaa | allocation | pass | 8.36% | 8.36% | 2005-09-30 | 2005-09-30 | within 0.00pp of paaa_base |
| strategy_adaptive_canary | allocation | pass | 12.03% | 12.24% | 2009-06-03 | 2009-06-29 | within 0.22pp of adaptive_canary; start 2009-06-03 vs bl 2009-06-29 |
| strategy_lazy | allocation | pass | 6.71% | 6.71% | 2013-06-04 | 2013-06-04 | within 0.00pp of  |
| strategy_aca | allocation | pass | 8.81% | 8.88% | 2008-05-16 | 2008-05-29 | within 0.07pp of baseline; start 2008-05-16 vs bl 2008-05-29 |
| strategy_defensefirst | allocation | pass | 10.20% | 10.21% | 2008-05-30 | 2008-05-30 | within 0.00pp of defensefirst_standard |
| strategy_crowddiv | allocation | pass | 4.54% | 4.64% | 1997-06-02 | 1997-06-02 | within 0.09pp of crowddiv |
| strategy_virag | allocation | pass | 6.12% | 6.12% | 2007-12-31 | 2007-12-31 | within 0.00pp of mbb_model3 |
| strategy_qvm | factor | pass-explained | 13.02% | 6.54% | 1996-05-31 | 2022-05-31 | baseline stale; matches indep 13.02% from 1996-05-31 |
| strategy_piotroski | factor | pass | 9.80% | 10.07% | 2016-02-01 | 2016-02-01 | within 0.27pp of piotroski_only |
| strategy_oshaughnessy_mlv | factor | pass-explained | 9.76% | 10.37% | 2019-01-02 | 2018-01-02 | baseline stale; matches indep 9.76% quintile from 2019-01-02 |
| strategy_trendfactor | factor | pass | -1.77% | -1.69% | 1996-10-31 | 1996-10-31 | within 0.08pp of tf_ls |
| strategy_oshaughnessy | factor | pass-nobl | 8.44% |  | 2019-01-02 |  | 3 modes with CAGR; no baseline row |
| strategy_trending_value | factor | pass-nobl | 8.87% |  | 2015-09-01 |  | 2 modes with CAGR; no baseline row |
| strategy_canslim | factor | pass-nobl | -1.22% |  | 2019-11-01 |  | 3 modes with CAGR; no baseline row |
| strategy_dogsofthedow | factor | pass-nobl | 6.26% |  | 2015-12-31 |  | 2 modes with CAGR; no baseline row |
| strategy_minervini | factor | pass-nobl | 16.24% |  | 1995-10-31 |  | 1 modes with CAGR; no baseline row |
| strategy_olps_classic | olps | pass | 19.21% | 19.29% | 2015-01-02 | 2015-01-02 | within 0.08pp of ons |
| strategy_olps_modern | olps | pass | -2.15% | -2.25% | 2015-01-02 | 2015-01-02 | within 0.10pp of npm |
| strategy_olps_ftl | olps | pass | 9.63% | 9.92% | 2015-01-02 | 2015-01-02 | within 0.29pp of ftl |
| strategy_olps_relp | olps | pass-nobl | -0.86% |  | 2015-01-02 |  | 2 modes with CAGR; no baseline row |
| strategy_olps_meta | olps | pass-nobl-deferred-note | 13.97% |  | 2015-01-02 |  | 7 modes with CAGR; no baseline row |
| strategy_sentiment_canary | macro | pass | 9.34% | 9.34% | 2009-06-03 | 2009-06-03 | within 0.00pp of sentinel_sentiment |
| strategy_regimes | macro | pass-nobl-deferred-note | 4.26% |  | 2007-12-03 |  | 2 modes with CAGR; no baseline row |
| strategy_naaim | macro | fail-explained |  |  |  |  | snapshot missing naaim_exposure.csv; pull_naaim blocked (IA SSL); ticketed |
| strategy_rtrc | macro | pass-nobl | 5.58% |  | 2002-08-30 |  | 1 modes with CAGR; no baseline row |
| strategy_fidcycle | macro | pass-nobl | 9.65% |  | 1998-12-31 |  | 1 modes with CAGR; no baseline row |
| strategy_defcyc | macro | pass-nobl | 10.23% |  | 2007-08-31 |  | 4 modes with CAGR; no baseline row |
| strategy_crisisrot | macro | pass-nobl | 9.49% |  | 2000-01-31 |  | 2 modes with CAGR; no baseline row |
| strategy_crisisalpha | macro | pass-nobl | 4.34% |  | 2007-06-08 |  | 2 modes with CAGR; no baseline row |
| strategy_vixburst | vol | pass | -1.01% | -1.01% | 1993-12-30 | 1993-12-30 | within 0.00pp of vixburst_base |
| strategy_vixshield | vol | pass | 15.49% | 15.50% | 2019-05-31 | 2019-05-31 | within 0.01pp of vixshield_standard |
| strategy_volmanaged | vol | pass | 25.02% | 25.02% | 2009-06-30 | 2009-06-30 | within 0.00pp of voltax_diagnostic |
| strategy_vixterm | vol | pass-nobl | 12.08% |  | 2011-01-04 |  | 4 modes with CAGR; no baseline row |
| strategy_vixbackward | vol | pass-nobl | 1.00% |  | 2007-12-31 |  | 2 modes with CAGR; no baseline row |
| strategy_soxlsoxspair | vol | pass-nobl | 2.37% |  | 2010-03-11 |  | 8 modes with CAGR; no baseline row |
| strategy_volcarry | vol | pass-nobl | 1.35% |  | 2013-11-19 |  | 1 modes with CAGR; no baseline row |
| strategy_metatrader_nn | ml | fail-cagr | 9.46% | 5.77% | 2012-05-18 | 2012-05-18 | 3.70pp from metatrader_nn |
| strategy_qlib_tra | ml | pass-nobl | 12.92% |  | 2018-02-01 |  | 3 modes with CAGR; no baseline row |
| strategy_mlrank | ml | pending |  |  |  |  | no BL; HEAVY |
| strategy_fxequity | fx | pass | 10.61% | 10.61% | 2008-04-30 | 2008-04-30 | within 0.00pp of fxeq_dollar |
| strategy_fxxsmr | fx | pass | -1.69% | -1.69% | 2008-02-29 | 2008-02-29 | within 0.00pp of fxxsmr |
| strategy_fxcondmom | fx | pass-nobl | -2.52% |  | 2006-06-30 |  | 5 modes with CAGR; no baseline row |
| strategy_donchian | file_data | pass | 4.38% | 4.39% | 2007-05-30 | 2007-05-30 | within 0.01pp of turtle_s2 |
| strategy_turtlesoup | file_data | pass-nobl | -0.22% |  | 1993-04-06 |  | 4 modes with CAGR; no baseline row |
| strategy_turtle_multi | file_data | pass-nobl | 5.43% |  | 1993-08-24 |  | 4 modes with CAGR; no baseline row |
| strategy_atrtiming | file_data | pass-nobl | 4.70% |  | 1993-04-29 |  | 2 modes with CAGR; no baseline row |
| strategy_donchian_ma | file_data | pass-nobl | 8.01% |  | 1993-08-17 |  | 2 modes with CAGR; no baseline row |
| strategy_reliefgate | file_data | pass-nobl | 15.95% |  | 2011-05-16 |  | 1 modes with CAGR; no baseline row |
| strategy_istec | file_data | pass-nobl | 1.51% |  | 2014-02-28 |  | 2 modes with CAGR; no baseline row |
| strategy_vrba | file_data | pass-nobl | 6.23% |  | 2014-05-28 |  | 3 modes with CAGR; no baseline row |
| strategy_sacevs | file_data | pass-nobl | 8.85% |  | 2007-05-31 |  | 2 modes with CAGR; no baseline row |
| strategy_tango_fundtiming | file_data | pass-nobl | 0.45% |  | 2017-07-03 |  | 4 modes with CAGR; no baseline row |
| strategy_commdualmom | file_data | pass-nobl | 2.05% |  | 2007-04-30 |  | 24 modes with CAGR; no baseline row |

## Artifacts

- Per-run CSVs: `docs/cross_section_runs/<name>.csv`
- Evaluator: `/tmp/eval_cross_section.py` (box-local); queue log `/tmp/cross_section_logs/queue.log`
