# Overnight Audit Tracking — 2026-10-15/16

Started: 2026-10-15 11:37 PDT
Stop: 2026-10-16 06:30 PDT

## Recently Audited (iterations 165-166, do not re-audit)

- strategy_verma_hmm.py (iter 165)
- strategy_turntuesday.py (iter 165)
- strategy_sellinmay.py (iter 165)
- strategy_trendfriend.py (iter 165)
- strategy_supplychain.py (iter 165)
- strategy_factormom.py (iter 165)
- strategy_fastslow.py (iter 166)
- strategy_fcfaristocrats.py (iter 166)
- strategy_fiveasset.py (iter 166)
- strategy_gayedlrs.py (iter 166)

## Iteration Log

<!-- Workers append: | iter | files | tickets | status | -->
| 167 | strategy_rafidynamic.py, strategy_haavrp.py, strategy_aggregate.py, strategy_zweig.py, strategy_qmj.py | none | complete |
| 168 | strategy_paa2.py, strategy_aaa2.py, strategy_zambranomomentum.py, strategy_ttmsqueeze.py, strategy_ninesig.py | #204, #205, #206, #207 | complete |
| 169 | strategy_baa4.py, strategy_eydynamic.py, strategy_fxcondmom.py, strategy_gh_credit.py, strategy_hestonsadka.py | #208, #209 | complete |
| 170 | strategy_200dmadefense.py, strategy_2ytrend.py, strategy_52wkhigh.py, strategy_aahide.py, strategy_aapl_earnings.py | none | complete |
| 171 | strategy_absorption.py, strategy_aca.py, strategy_aca_daily.py, strategy_aca_goldsleeve.py, strategy_accruals.py | none | complete |
| 172 | strategy_gtaa_agg6.py, strategy_desert.py, strategy_dms_triad.py, strategy_finrl.py, strategy_tscsblend.py | #210, #211 | complete |
| 173 | strategy_aca_reitsleeve.py, strategy_aca_stockssleeve.py, strategy_acquirers_multiple.py, strategy_adapmom.py, strategy_adaptive.py | none | complete |
| 174 | strategy_adaptive6040.py, strategy_adaptive_canary.py, strategy_adaptiveaa.py, strategy_adaptivemom.py, strategy_adm.py | none | complete |
| 175 | strategy_adm6.py, strategy_adts.py, strategy_ahlspeed.py, strategy_allweather.py, strategy_amp.py | none | complete |
| 176 | strategy_anomalyhedge.py, strategy_anomalyorient.py, strategy_antonacci_parity.py, strategy_aqrsize.py, strategy_assetgrowth.py | #212, #213, #214 | complete |
| 177 | strategy_asymma.py, strategy_asymmetric.py, strategy_atrtiming.py, strategy_attribselect.py, strategy_awea.py | none | complete |
| 178 | strategy_awesome.py, strategy_bab.py, strategy_babcrash.py, strategy_bac.py, strategy_barbelltrend.py | none | complete |
| 179 | strategy_bearfade.py, strategy_benfelixtiming.py, strategy_bfsector.py, strategy_bhansali_rptrend.py, strategy_blitzvv.py | #215 | complete |
| 180 | strategy_bll1992.py, strategy_bnpmom5.py, strategy_bollinger.py, strategy_bondclass_mom.py, strategy_bondintl.py | none | complete |
| 181 | strategy_bondui1.py, strategy_breadth.py, strategy_breadth_hmm.py, strategy_breakbadtrend.py, strategy_breakdown.py | #216 | complete |
| 182 | strategy_brodt_regime.py, strategy_buffetteffect.py, strategy_bulla_ms.py, strategy_caa.py, strategy_calluzzo_mom.py | #217, #218 | complete |
| 183 | strategy_canslim.py, strategy_capevalue.py, strategy_capitalmind_chase.py, strategy_carlsonadapt6040.py, strategy_carlsonvanguard.py | #219 | complete |
| 184 | strategy_carry.py, strategy_carrymom2.py, strategy_carrytsmom.py, strategy_carter12.py, strategy_cashoverlay.py | #220 | complete |
| 185 | strategy_cashtranche.py, strategy_catbrake.py, strategy_cboe_optidx.py, strategy_cdaropt.py, strategy_cefmarkov.py | #221 | complete |
| 186 | strategy_gem_em.py, strategy_daa3.py, strategy_defensefirst.py, strategy_defrot.py, strategy_dga.py | #222 | complete |
| 187 | strategy_centurymomentum.py, strategy_chimeric.py, strategy_cjtu_downside.py, strategy_comcarry.py, strategy_commdualmom.py | #223, #224, #225 | complete |
| 188 | strategy_commodityvalue.py, strategy_commsat.py, strategy_commsat_defrot.py, strategy_compositedm.py, strategy_compositemomentum.py | none | complete |
| 189 | strategy_concealedcarry.py, strategy_condvol.py, strategy_conover.py, strategy_consensus_canary.py, strategy_conservative.py | #226 | complete |
| 190 | strategy_correlation.py, strategy_corrregime.py, strategy_cpiaccel.py, strategy_creditime.py, strategy_crisisalpha.py | #227 | complete |
| 191 | strategy_crisisrot.py, strategy_crowddiv.py, strategy_ctascratch.py, strategy_cutlerrsi.py, strategy_cvar_dynamic.py | none | complete |
| 192 | strategy_cvarconc.py, strategy_darvas.py, strategy_defabsret.py, strategy_defcyc.py, strategy_defensiverotation.py | none | complete |
| 193 | strategy_dogsofthedow.py, strategy_downsidevol.py, strategy_durham.py, strategy_dynamicmacro.py, strategy_eaa.py | none | complete |
| 194 | strategy_delongis.py, strategy_dfzweig.py, strategy_dikhit.py, strategy_diversifieddm.py, strategy_divstreak.py | none | complete |
| 195 | strategy_donchian.py, strategy_earnrev.py, strategy_elm.py, strategy_erbmom.py, strategy_ern12.py | #228, #229, #230 | complete |
| 196 | strategy_dm3.py, strategy_dmbear.py, strategy_dmdualroc.py, strategy_dmrebound.py, strategy_dmsbamboo.py | #231: dm3 all 5 registry modes produce byte-identical weights — compute_monthly_weights ignores dm_gt60/dm_gtpp/dm_gtdual config keys | complete |

<!-- Coordinator note 2026-10-15 ~13:45 PDT: rows 190-195 were missing from this file at session handoff.
Reconstructed from: (a) /tmp/audit194_test.py (since wiped) proving iter 194's 5 files; (b) the ticket DB + fix
branches proving cpiaccel (#227), donchian (#228), erbmom (#229), ern12 (#230) were audited in 190-195;
(c) a coordinator-generated /tmp/audited.txt (155 files, since wiped) satisfying
155 = iters 165-166 (10 files, listed above) + iters 167-189 (115) + iters 190-195 (30), which uniquely
determines the 190-195 file set. Per-iteration assignment for 190-192 is the alphabetical continuation;
193/195 split of {dogsofthedow, downsidevol, durham, dynamicmacro, eaa, earnrev, elm} is best-effort.
Tickets #227-#230 were in fix branches but missing from docs/problem_reports.db; filed sequentially by
coordinator as #227-#230 on 2026-10-15. -->
| 197 | strategy_dmsblends.py, strategy_dmscarrier.py, strategy_dmscatalyst.py, strategy_dmsglobalnav.py, strategy_dmsltgain.py | #232, #233 | complete |
| parallel-worker-B | strategy_dmstriadplusplus.py, strategy_donchian_ma.py, strategy_downsideriskparity.py, strategy_dualgate.py, strategy_dualthrust.py | claimed 2026-10-15 13:56 PDT | in-progress |
| 198 | strategy_dmstriadplusplus.py, strategy_donchian_ma.py, strategy_downsideriskparity.py, strategy_dualgate.py, strategy_dualthrust.py | #234 | complete |
| parallel-worker-C | strategy_dynmom.py, strategy_earnings_breadth.py, strategy_ebp.py, strategy_econmoat.py, strategy_efaspyspread.py | claimed 2026-10-15 13:57 PDT | in-progress |
| PARALLEL-W1 | strategy_efficiente.py, strategy_elder.py, strategy_electiondrift.py, strategy_emus_spread.py, strategy_ensemble_goc.py | (worker 5f958ac7, claimed 2026-10-15 13:58 PDT) | in_progress |
