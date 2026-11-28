# Derivation notes — index

Each PDF below documents, for every strategy file it lists, the source (title/author/year/URL, HELD vs NOT HELD), the algorithm as implemented, all data sources and proxies, known discrepancies (ours vs published), and its label (labeled reconstruction / original research / community spec). Sources are paraphrased (≤50 words quoted per source). Where a detail is not in the material held, the note says so — nothing is invented.

Full per-file coverage table: `~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/litcov/coverage_all.csv` (column `derivation_pdf`).

Known limitations: the two F1 PDFs (derivation-vendor-f1.pdf, derivation-community-f1.pdf) were written from docstring + paper-map rows only — their 29 files DO have spec files that were not consulted. The sections are still complete on the six required blocks; a spec cross-check is owed, not a rewrite.

## docs/literature/derivation-notes/deriv_F_vendor_community_f2a.pdf (17 files)

`strategy_metalearner.py`, `strategy_momentumseq.py`, `strategy_msci_condrebal.py`, `strategy_naaim.py`, `strategy_nordea.py`, `strategy_olps_extended.py`, `strategy_olps_finol.py`, `strategy_olps_ktpt_scrp.py`, `strategy_olps_meanreversion.py`, `strategy_olps_modern.py`, `strategy_olps_pattern.py`, `strategy_olps_recent2.py`, `strategy_pairtrade.py`, `strategy_parabolicsar.py`, `strategy_prepeak.py`, `strategy_qvm.py`, `strategy_stockpick.py`

## docs/literature/derivation-notes/deriv_F_vendor_community_f2b.pdf (14 files)

`strategy_rafidynamic.py`, `strategy_rbreaker.py`, `strategy_regimev2.py`, `strategy_robeco_dsa.py`, `strategy_russelldms.py`, `strategy_sector_blacklitterman.py`, `strategy_sector_hec.py`, `strategy_sentiment_canary.py`, `strategy_sgtrend.py`, `strategy_shootingstar.py`, `strategy_supplychain.py`, `strategy_v19d.py`, `strategy_vermeulen.py`, `strategy_wdppo.py`

## docs/literature/derivation-notes/derivation-academic-not-held-a-d.pdf (24 files)

`strategy_200dmadefense.py`, `strategy_accruals.py`, `strategy_anomalyhedge.py`, `strategy_anomalyorient.py`, `strategy_arnottfactormom.py`, `strategy_assetgrowth.py`, `strategy_bab.py`, `strategy_babcrash.py`, `strategy_bhansali_rptrend.py`, `strategy_bll1992.py`, `strategy_breakbadtrend.py`, `strategy_brodt_regime.py`, `strategy_carlsonvanguard.py`, `strategy_carrytsmom.py`, `strategy_cefmarkov.py`, `strategy_comcarry.py`, `strategy_commodityvalue.py`, `strategy_commsat.py`, `strategy_concealedcarry.py`, `strategy_conover.py`, `strategy_correlation.py`, `strategy_crisisrot.py`, `strategy_crowddiv.py`, `strategy_donchian.py`

## docs/literature/derivation-notes/derivation-academic-not-held-d-m.pdf (19 files)

`strategy_defabsret.py`, `strategy_delongis.py`, `strategy_dmft.py`, `strategy_downsideriskparity.py`, `strategy_downsidevol.py`, `strategy_equity_pct.py`, `strategy_erptiming.py`, `strategy_fastslow.py`, `strategy_fx_safehaven.py`, `strategy_fxequity.py`, `strategy_gayedlrs.py`, `strategy_gh_credit.py`, `strategy_gpm.py`, `strategy_grjmom.py`, `strategy_gscore.py`, `strategy_gzkelly.py`, `strategy_hymom.py`, `strategy_indmom.py`, `strategy_indmomrm.py`

## docs/literature/derivation-notes/derivation-academic-not-held-n-z-part1.pdf (24 files)

`strategy_capevalue.py`, `strategy_equity_pct.py`, `strategy_inflationthreshold.py`, `strategy_iqrmom.py`, `strategy_lethalcombo.py`, `strategy_longterm_reversal.py`, `strategy_mag7_regime.py`, `strategy_margrabe.py`, `strategy_maxddopt.py`, `strategy_multifactor_risk.py`, `strategy_multiindicator.py`, `strategy_opttrend.py`, `strategy_paaa.py`, `strategy_pairedswitch.py`, `strategy_piotroski.py`, `strategy_preholiday.py`, `strategy_raa4.py`, `strategy_rangevoltiming.py`, `strategy_richman2026.py`, `strategy_riskconscious.py`, `strategy_rtrc.py`, `strategy_sector_graph.py`, `strategy_sector_mg99.py`, `strategy_turnmonth.py`

## docs/literature/derivation-notes/derivation-academic-not-held-n-z-part2.pdf (20 files)

`strategy_shortinterest.py`, `strategy_shorttrend.py`, `strategy_spillover.py`, `strategy_streversal.py`, `strategy_targetvol.py`, `strategy_tfbeta.py`, `strategy_trendcluster.py`, `strategy_trendfactor.py`, `strategy_tscsblend.py`, `strategy_tsmom_factor.py`, `strategy_turnmonth.py`, `strategy_valueboom.py`, `strategy_vapswitch.py`, `strategy_vixbottom.py`, `strategy_volcarry.py`, `strategy_volmanaged.py`, `strategy_volmanaged_multifactor.py`, `strategy_vrp.py`, `strategy_weekend.py`, `strategy_zakamulin_indrot.py`

## docs/literature/derivation-notes/derivation-allocatesmartly-b1.pdf (14 files)

`strategy_aaacashfilter.py`, `strategy_acquirers_multiple.py`, `strategy_adaptive6040.py`, `strategy_ahlspeed.py`, `strategy_aipullback.py`, `strategy_allweather.py`, `strategy_antonacci_parity.py`, `strategy_benfelixtiming.py`, `strategy_bondui1.py`, `strategy_breadth.py`, `strategy_canslim.py`, `strategy_capitalmind_chase.py`, `strategy_carlsonadapt6040.py`, `strategy_carter12.py`

## docs/literature/derivation-notes/derivation-bestfolio-cards.pdf (17 files)

`strategy_awea.py`, `strategy_bfsector.py`, `strategy_catbrake.py`, `strategy_centurymomentum.py`, `strategy_chimeric.py`, `strategy_compositemomentum.py`, `strategy_dualgate.py`, `strategy_dynamicmacro.py`, `strategy_equitymanagedfutures.py`, `strategy_quadrantstack.py`, `strategy_rp3.py`, `strategy_rvolshifter.py`, `strategy_splitlookback.py`, `strategy_tqqqband.py`, `strategy_treasuryreturns.py`, `strategy_triplet15x.py`, `strategy_vixshield.py`

## docs/literature/derivation-notes/derivation-bestfolio-kiss-schwoerer-livingston.pdf (11 files)

`strategy_kissmomentum.py`, `strategy_kisssimple.py`, `strategy_mamabear.py`, `strategy_mctriplet.py`, `strategy_ninesig.py`, `strategy_openmomentumtrio.py`, `strategy_papabear.py`, `strategy_permgave.py`, `strategy_permlequeux.py`, `strategy_rpgoldscv.py`, `strategy_rpmomentum.py`

## docs/literature/derivation-notes/derivation-classic-trading-books.pdf (9 files)

`strategy_donchian.py`, `strategy_nr7.py`, `strategy_oops.py`, `strategy_taylor3day.py`, `strategy_tdseq.py`, `strategy_ttmsqueeze.py`, `strategy_turtle_multi.py`, `strategy_turtlesoup.py`, `strategy_zweig.py`

## docs/literature/derivation-notes/derivation-community-f1.pdf (17 files)

`strategy_awesome.py`, `strategy_bollinger.py`, `strategy_carrymom2.py`, `strategy_cashtranche.py`, `strategy_divstreak.py`, `strategy_dualthrust.py`, `strategy_gemvolcap.py`, `strategy_goldencross.py`, `strategy_heikinashi.py`, `strategy_hfea_real.py`, `strategy_ichimoku.py`, `strategy_keltner.py`, `strategy_lean_examples.py`, `strategy_medianduration.py`, `strategy_mediansector.py`, `strategy_minervini.py`, `strategy_stockmom.py`

## docs/literature/derivation-notes/derivation-faber-indicators-b1.pdf (14 files)

`strategy_ggce.py`, `strategy_goldxmomentum.py`, `strategy_gonzalez.py`, `strategy_growthcycle.py`, `strategy_gtt.py`, `strategy_highswitch.py`, `strategy_holygrail.py`, `strategy_ivy.py`, `strategy_ivy_top3.py`, `strategy_kalmantrend.py`, `strategy_kda.py`, `strategy_ma_adaptive.py`, `strategy_ma_guppy.py`, `strategy_ma_hull.py`

## docs/literature/derivation-notes/derivation-original-research-1.pdf (15 files)

`strategy_200dmadefense.py`, `strategy_aapl_earnings.py`, `strategy_adapmom.py`, `strategy_adaptive.py`, `strategy_adaptive_canary.py`, `strategy_adaptivemom.py`, `strategy_aggregate.py`, `strategy_asymmetric.py`, `strategy_attribselect.py`, `strategy_bearfade.py`, `strategy_bondclass_mom.py`, `strategy_bondintl.py`, `strategy_breakdown.py`, `strategy_comcarry.py`, `strategy_stress_ensemble.py`

## docs/literature/derivation-notes/derivation-original-research-2.pdf (14 files)

`strategy_commsat_defrot.py`, `strategy_consensus_canary.py`, `strategy_corrregime.py`, `strategy_creditime.py`, `strategy_defcyc.py`, `strategy_defrot.py`, `strategy_dfzweig.py`, `strategy_ensemble_goc.py`, `strategy_equalrisk_factors.py`, `strategy_goldsilver.py`, `strategy_haavrp.py`, `strategy_lazy.py`, `strategy_macroholdings.py`, `strategy_mavote.py`

## docs/literature/derivation-notes/derivation-original-research-3.pdf (16 files)

`strategy_adapmom.py`, `strategy_defcyc.py`, `strategy_momscale.py`, `strategy_multicanary.py`, `strategy_sectordef.py`, `strategy_sentinel.py`, `strategy_stockmom.py`, `strategy_stockmom2.py`, `strategy_stress_ensemble.py`, `strategy_thinkselect.py`, `strategy_thinkv2.py`, `strategy_vixterm.py`, `strategy_volofvol.py`, `strategy_volretro.py`, `strategy_xsmom.py`, `strategy_yieldcurve.py`

## docs/literature/derivation-notes/derivation-practitioner-b2-part1-ma-to-qtaa.pdf (13 files)

`strategy_ma_multitimeframe.py`, `strategy_madistance.py`, `strategy_magicquality.py`, `strategy_maxsharpe.py`, `strategy_minervini.py`, `strategy_movement.py`, `strategy_netnet.py`, `strategy_novelltacticalbond.py`, `strategy_optimum3.py`, `strategy_pcp.py`, `strategy_percentilechannels.py`, `strategy_piardseasonality.py`, `strategy_qtaasectors.py`

## docs/literature/derivation-notes/derivation-practitioner-b2-part2-quantmom-to-shareholder.pdf (16 files)

`strategy_quantmom_fip.py`, `strategy_quintswitch.py`, `strategy_raa4.py`, `strategy_riskparitytf.py`, `strategy_riskpremia.py`, `strategy_robustaa.py`, `strategy_rsi2.py`, `strategy_sacems.py`, `strategy_sacevs.py`, `strategy_saltydog.py`, `strategy_sector_asalpha.py`, `strategy_sector_dns.py`, `strategy_sector_finimize.py`, `strategy_sector_varadi.py`, `strategy_sellinmay.py`, `strategy_shareholder_yield.py`

## docs/literature/derivation-notes/derivation-practitioner-b2-part3-skew-to-waffr.pdf (16 files)

`strategy_sector_varadi.py`, `strategy_skewtrade.py`, `strategy_spectralarb.py`, `strategy_spfrecession.py`, `strategy_spycomp.py`, `strategy_sts.py`, `strategy_tacticalpp.py`, `strategy_threeway.py`, `strategy_trendbonds.py`, `strategy_uscam.py`, `strategy_utilrs.py`, `strategy_varadigrowthinflation.py`, `strategy_verdad_countercyclical.py`, `strategy_volume2.py`, `strategy_volweightedmom.py`, `strategy_waffr.py`

## docs/literature/derivation-notes/derivation-quantpedia-portfoliodb-b1.pdf (15 files)

`strategy_corraccel.py`, `strategy_crisisalpha.py`, `strategy_ctascratch.py`, `strategy_darvas.py`, `strategy_desert.py`, `strategy_dm3.py`, `strategy_dogsofthedow.py`, `strategy_donchian.py`, `strategy_elder.py`, `strategy_emus_spread.py`, `strategy_ern12.py`, `strategy_finlabmombreadth.py`, `strategy_freefincal_dmma.py`, `strategy_gem4.py`, `strategy_gem_em.py`

## docs/literature/derivation-notes/derivation-secmom-stockpick.pdf (3 files)

`strategy_secmom.py`, `strategy_stockpick.py`, `strategy_stockpick_pit.py`

## docs/literature/derivation-notes/derivation-stoken-aca.pdf (5 files)

`strategy_aca.py`, `strategy_aca_daily.py`, `strategy_aca_goldsleeve.py`, `strategy_aca_reitsleeve.py`, `strategy_aca_stockssleeve.py`

## docs/literature/derivation-notes/derivation-textbook-value-momentum.pdf (7 files)

`strategy_ma_envelope.py`, `strategy_ma_triple.py`, `strategy_mavote.py`, `strategy_oshaughnessy.py`, `strategy_trending_value.py`, `strategy_vcp.py`, `strategy_weinstein.py`

## docs/literature/derivation-notes/derivation-vendor-f1.pdf (16 files)

`strategy_aahide.py`, `strategy_cboe_optidx.py`, `strategy_conover.py`, `strategy_dga.py`, `strategy_dms_triad.py`, `strategy_dmsbamboo.py`, `strategy_econmoat.py`, `strategy_efficiente.py`, `strategy_elm.py`, `strategy_eydynamic.py`, `strategy_fcfaristocrats.py`, `strategy_fidcycle.py`, `strategy_goldmanbb.py`, `strategy_investclock.py`, `strategy_istec.py`, `strategy_jpmduration.py`
