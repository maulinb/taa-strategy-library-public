# Paper-vs-Code Fidelity Review

Branch `paper-code-review`. Base: `origin/main` @ 3e5b9be (2026-10-15). This is a read-only review. No strategy code was changed, and no strategies or builders were run.
Judging rules come from `docs/AGENT_PROCEDURES.md`: Convention A (B indexed by decision date, no inner shift), month-end = last trading day, no zero-filling during warmup, and registry configs copied with `.copy()`.

## Summary (as of pass 2, 2026-10-15 PT)

The library has 517 `strategy_*.py` files. Source types:
- 27 have a Local PDF.
- 309 cite a web URL.
- 110 cite a paper with no PDF.
- 71 have no citation.

**Coverage: 517 of 517.** Every strategy has a verdict or appears in a grouped row. Depth varies by tier:

| Tier | Strategies | Depth |
|---|---|---|
| A | 96 | Paper PDF compared |
| B | 89 | Live web page compared (BestFolio, PortfolioDB, AllocateSmartly, Quantpedia) |
| C | ~110 | Other web pages fetched and compared |
| D | ~40 | Web source unreachable: CAN'T VERIFY on the source, but docstring and code checked for consistency |
| E | 154 | Paper-cited without PDF, or uncited: internal consistency plus scripted checks only; paper rules CAN'T VERIFY until a copy is obtained |

Approximate verdict counts over the 171 Tier A/B files (Tiers C–E are summarized in Batches 5–7):

| Verdict | Count |
|---|---|
| MATCH | ~70 |
| MINOR DEVIATION | ~60 |
| MAJOR DEVIATION | ~25 (incl. documented ones) |
| WRONG PAPER | 1 (PDF misfiled) |
| CAN'T VERIFY | ~20 (dead links, rules not public, index/category URLs) |

### Top 10 most serious findings
1. **Calendar month-end bug: rebalances skipped in ~30% of months.** The code intersects calendar month-end labels with trading days, so months ending on a weekend or holiday drop out. Files: gem4:329, gtaa4:195, lmms:186, jump01:372, emus_spread:245/290, metatrader_nn:167. This is the same defect fixed in DAA/KDA on Oct 12.
2. **BAA ranks with the wrong momentum filter.** It uses 13612W where the paper uses SMA(12), and the defensive replace-by-BIL rule is built differently. Labeled verified.
3. **DAA has no partial-offense state.** One bad canary sends 100% to defense plus cash. Labeled verified.
4. **Portfolio insurance (CPPI/TIPP/EPPI) has no 1-year horizon reset.** The paper uses 1-year protection periods. The code runs a single 19-year floor, so it gets locked into cash (1.26% CAGR). Labeled verified.
5. **EAA has the wrong NTop formula** (int(sqrt N) vs min(1+ceil(sqrt N), N/2)), the excess-return flag does nothing, and its status lines contradict each other.
6. **sector_varadi and varadigrowthinflation cite the same AllocateSmartly page but implement different rules** (60d vs 200d MA, XLU vs XLV, XLP+IEF vs XLP).
7. **Durham deviates heavily from the paper.** The paper uses optimized duration-neutral weights over 6 buckets; the code holds the top-1 of SHY/IEF/TLT. Its text says "none material".
8. **Status labels overstate fidelity.** "Verified" sits next to "unmapped", "needs review" or "paper numbers not pulled" in eaa, hymom, medianduration, neville, spillover, vixbottom, vrp, yccm, zweig, zambranomomentum, herc, ltdchrp, dikhit, cdaropt, highvix, riskmanagedmom, and the PAA legacy block.
9. **metalearner's PDF is misfiled.** `arxiv-1911_05309_strategy_metalearner.pdf` is the Zhu et al. Thompson-sampling paper, which belongs to libmeta; metalearner implements Helmbold 1998. cashoverlay and reliefgate both map to `arxiv-2606_09025.pdf`.
10. **Lookahead in Inflation Compass before 2003.** CPI is forward-filled from its FRED observation date. The HAA optional SMA filter is also double-lagged.

## Detailed results
| # | Strategy | Source type | Paper / source | Verdict | Key findings (file:line) | Suggested fix |
|---|---|---|---|---|---|---|
| 1 | strategy_baa4.py (BAA G12/G4) | paper (ssrn-4166845.pdf) | Keller 2022, BAA | **MAJOR DEVIATION** | Relative-momentum ranking for BOTH offensive Top6 (`:577`) and defensive Top3 (`:617`) uses the fast 13612W (`:452`). The paper uses the slow SMA(12) filter (p/SMA13 − 1) for relative momentum and 13612W only for the canary (paper §2, items 1–3). Defensive rule is also different: the paper takes the Top3 by SMA(12), then swaps any Top3 member worse than BIL for BIL. The code drops non-beaters *before* picking (`:612-623`) and splits weight over fewer assets, so 1 good bond becomes 100% instead of 1/3. Docstring says "verified replication", which isn't accurate. | Add `sma12_mom = p/p.rolling(13).mean()-1` and use it for offensive/defensive ranking. Keep 13612W for the canary. Use the Top3 then replace-by-cash rule at a fixed 1/3 each. Relabel as reconstruction until re-validated. |
| 2 | strategy_daa3.py (DAA) | paper (ssrn-3212862.pdf) | Keller & Keuning 2018, DAA | **MAJOR DEVIATION** | Paper: CF=b/B goes to the best of SHY/IEF/LQD (Top1), and (1−CF) stays in Top-T risky. The code sends any b>0 fully to defense (`:300-317`). With b=1 of 2 it holds 50% in the top-3 defensive plus 50% VFISX "cash" and 0% risky, so the partial-offense state never happens. Defensive picks are Top3, not Top1 (`:312`). Docstring admits the "50% middle state collapses" but still says "Replication status: verified" (`:27`). | Use risky=(1−CF) over the Top-T risky assets and CF to the single best defensive asset (by 13612W). Relabel as reconstruction until fixed. |
| 3 | strategy_eaa.py (EAA) | paper (ssrn-2543979.pdf) | Keller & Butler 2015, EAA | **MAJOR DEVIATION** | NTop=`min(int(sqrt(N)), int(0.5N))` (`:224`). The paper states `NTop = min(1+roundup(sqrt(N)), rounddown(N/2))`, which gives 3 at N=7 and 5 at N=15. The code gives 2 at N=7 and 3 at N=15. `use_excess_returns` is a dead flag (`:178-184`): R is nominal, but the paper uses excess-over-cash returns for both the z-score and the CP (r≤0) count. wCP counts the cash column in the numerator while N is risky-only (`:239-244`, documented). SOURCE says "verified" (`:8`), but the same docstring says "Replication status: unmapped" (`:27`). | `NTop=min(1+math.ceil(math.sqrt(N)), N//2)`. Subtract cash 1/3/6/12m returns when `use_excess_returns`. Exclude the cash column from the CP count. |
| 4 | strategy_vaa8.py (VAA) | paper (ssrn-3002624; local PDF is AS page) | Keller & Keuning 2017, VAA | **MAJOR DEVIATION (documented)** | Binary all-or-nothing switch on num_bad≥B, where the paper uses the gradual CF=(1/T)·floor(b·T/B) blend (documented as D1). G4 uses B=4 instead of the paper's B=1 (D2). Labeled "reconstruction", which is accurate. | Implement the gradual CF blend as the paper mode, and keep the binary switch as a named variant. |
| 5 | strategy_haa3.py (HAA) | paper (13_HAA.pdf) | Keller & Keuning 2023, HAA | MINOR DEVIATION | 13612U, Top4 of 8, TIP canary, and best-of-BIL/IEF all match the paper recipe (PDF p.~20). Two deviations: (a) the best defensive asset is held only if its momentum is >0, else BIL (`:368-376`; documented, small). (b) The optional SMA filter uses `shift(1)` on price/SMA (`:459-460`) on top of the runner's B.shift(1), so it is double-lagged (non-paper variant only). | (b) Drop the inner shift(1) per Convention A. |
| 6 | strategy_paa2.py (PAA) | paper (ssrn-2759734; local PDF is AS page) | Keller & Keuning 2016, PAA | MINOR DEVIATION (doc/status) | Registry class `PAABreadth` (`:643-745`) matches PAA2: MOM=p/SMA13−1, BF=(12−n)/6 capped at 1, Top6 sharing 1−BF, IEF. The SOURCE block (`:9-11`) describes the *legacy* `ProtectiveAssetAllocation` class (avg-12m<0 → 100% safe, N=8, VFISX), says "verified replication", and calls it "the largest code-vs-paper gap". The runner also picks up standalone Algo subclasses, so the legacy class may still run. | Rewrite the SOURCE block for PAABreadth. Either delete the legacy class or relabel it as an "original/variant". |
| 7 | strategy_gem4.py (GEM) | paper (ssrn-2042750) | Antonacci, Dual Momentum | MINOR DEVIATION | 12m return uses `iloc[-1]/iloc[-lb*21]` (`:302`), which is 251 trading-day intervals instead of month-end to month-end. The "deviations" text is wrong in the other direction: AGG fallback and the absolute filter on the US leg vs T-bills *are* Antonacci's GEM (book, 2014). SSRN 2042750 is the dual-momentum module paper, not GEM. | Use month-end closes (`groupby(to_period('M')).tail(1)`). Fix the deviation text and cite the 2014 book for GEM. |
| 8 | strategy_adm.py (ADM) | web (AS page, archived PDF) | Engineered Portfolio / AllocateSmartly | MATCH | SPY vs SCZ by mean 1/3/6m return, must be >0, else the best 1m of TLT/TIP (`:193-211`). This matches the AS spec. AS trades at the same close; Convention A adds 1 day (house convention). | — |
| 9 | strategy_adm6.py | web (AS page) | Engineered Portfolio ADM (MF version) | MATCH (not deep-checked beyond spec) | Same spec on VFINX/VINEX/VUSTX. `dynamic_bond` is a documented user variant. | — |
| 10 | strategy_gtaa5.py | paper (Faber 2007/2013 PDF) + PortfolioDB | Faber GTAA5 | MATCH | 5 assets at 20%, ≥10M SMA of month-end closes else BIL (`:127-136`). Uses ≥ where the paper says ">" (immaterial). | — |
| 11 | strategy_gtaa13.py | paper (Faber PDF) | Faber GTAA13 | MATCH | Per PortfolioDB weights. Naming note documented. | — |
| 12 | strategy_gtaa_agg3.py | paper (Faber PDF Ext. 3) | Faber GTAA Aggressive Top3 | MATCH | Top3 of 13 by avg 1/3/6/12m, kept only if above the 10M SMA, else cash (`:216-240`). Matches PDF "GTAA Aggressive". | — |
| 13 | strategy_gtaa_agg6.py | paper (Faber PDF Ext. 3) | Faber GTAA Aggressive Top6 | MATCH | Same as agg3 with top_n=6. | — |
| 14 | strategy_faa2.py (FAA) | paper (ssrn-2193735) | Keller & van Putten 2012 | MATCH | L=rank(R)+0.5·rank(V)+0.5·rank(C), 4m lookbacks (84d vol/corr), Top3, bad picks → cash (`:210-264`). Cash is SHY instead of VFISX (proxy). | — |
| 15 | strategy_faabestfolio.py | web (BestFolio card) | FAA 7-ETF | MATCH | Same rules. The 84-day V/C window is an assumption (documented). | — |
| 16 | strategy_caa.py (CAA) | paper (ssrn-2606884) | Keller, Butler & Kipnis 2015 | MINOR DEVIATION (documented) | Mean of 1/3/6/12m forecast, 25% caps, target vol, min-var fallback all match. The default covariance is 252 daily returns, where the paper default is 12 monthly (documented, and the paper says the two are equivalent). | — |
| 17 | strategy_laa2.py (LAA) | paper (ssrn-3498092) | Keller 2019/20 LAA | MATCH | IWD/GLD/IEF/QQQ, with QQQ→SHY when UE is above its 12m SMA AND SPY is below its 10M SMA. 1-month UE publication lag (a correct anti-lookahead deviation). | — |
| 18 | strategy_fiveasset.py | web (BestFolio card) | Five-Asset Momentum Rotation | MATCH | Mean of 1/3/6/9/12m, top3 equal, monthly. Matches the card. | — |
| 19 | strategy_inflationcompass.py | web (CSSA blog, archived PDF) | Varadi 2026, Inflation Compass | MINOR DEVIATION (lookahead pre-2003) | Rules match the post exactly (200d SMA, T5YIE >2%, 60d breakeven momentum OR 60d regression slope on the sector ratio, 4 regime sleeves). Before 2003, CPIAUCSL YoY is forward-filled from its FRED observation date (month start, `:229-238`). CPI is released ~mid-next-month, so the gauge sees CPI ~6 weeks early. | Shift CPI by its release lag (e.g. index + 1 month + 15 days) before ffill. |
| 20 | strategy_cutlerrsi.py | web (QuantifiedStrategies Substack) | Cutler RSI | MINOR (honestly labeled reconstruction) | Thresholds 7/40/50 are our own and documented. Status "LABELED RECONSTRUCTION" is accurate. | — |
| 21 | strategy_kda.py (KDA) | web (AllocateSmartly) | Kipnis 2019, Defensive Adaptive AA | MINOR DEVIATION (doc) | 13612W ranking, Top5 with mom>0, EEM/AGG canary 0/50/100%, and min-var on the 12/4/2/1-weighted 1/3/6/12m correlation with 1m vol all match the AS spec (`:120-150`). The remainder goes to IEF if its mom>0, else SHY. The SOURCE block says "Old-style class (no MODE_REGISTRY)" (`:10`), while the same docstring (`:26`) says "Rewrote Oct 2026 in registry style". These contradict each other. | Fix the docstring. |
| 22 | strategy_cvarconc.py | paper (ssrn-1885293) | Boudt, Carl & Peterson 2012 | MATCH (spot-check) | Minimum CVaR concentration, 95% CVaR, quarterly rebalance (paper p.3 "rebalanced quarterly"). The 60m window is stated as assumption A2. | — |
| 23 | strategy_uis.py | web (Logical Invest + R-bloggers code) | Grossmann UIS | MATCH (spot-check) | 21 SPY/TLT configs, 72d modified Sharpe ret/vol^2.5, month-end pick, next-day execution. Matches the published R code. | — |
| 24 | strategy_zambranomomentum.py | paper (ssrn-4199648) | Zambrano & Rizzolo 2022 | MINOR (status label inconsistent) | The SOURCE says "Status: verified replication" but also "Our deviations: needs review (verify against paper)". Both can't be true. Spot-check: universe incl. SHV/IEF, 3 measures × 3 lookbacks (paper p.~10) is consistent. | Finish the deviation review, then set the status. |
| 25 | strategy_durham.py | paper (ssrn-2377379) | Durham 2013, FRBNY SR 657 | **MAJOR DEVIATION** (labeled reconstruction) | The paper builds duration-neutral and long-only *optimized* weight vectors over ~6 Treasury duration buckets (pp.~8-10, w_opt maximizing signal-weighted exposure vs benchmark), with 6–12m signals. The code just holds the top-1 of SHY/IEF/TLT by 12m return (`:193-214`). "Our deviations: … none material" is false. | Rewrite the deviation text. Optionally implement the paper's constrained-weight version over 6 buckets (e.g. SHV/SHY/IEI/IEF/TLH/TLT). |
| 26 | strategy_tacticalyield.py | web (AS page, archived PDF) | Faber Tactical Yield (AS) | MATCH | Term and credit premium vs expanding-history median, 50% IEF / 50% LQD, else BIL. FRED monthly series are shifted one month (`:216-218`), so there is no lookahead. | — |
| 27 | strategy_haa_gold.py | web (BestFolio card) | HAA Gold | MATCH | Subclasses HAA with GLDM as the 10th offensive asset in the Top4, per the card. Inherits HAA's "best defensive must be >0" quirk. | — |
| 28 | strategy_haa_simple2x.py | web (BestFolio card) | HAA-Simple 2x | MATCH | SPY signal with TIP canary, QLD held, IEF/BIL defense, per the card. | — |
| 29 | strategy_hrp.py | paper (JPM 2016, no local PDF) | López de Prado HRP | MINOR (honest reconstruction) | Tree clustering, quasi-diagonalization and recursive bisection follow the paper (`:147-210`). Lookback, universe and rebalance are our choices, as documented. | — |
| 30 | strategy_portfolioinsurance.py | paper (risks-11-00105) | MDPI Risks 2023 CPPI/TIPP/EPPI | **MAJOR DEVIATION** | The paper's PPI has a **1-year horizon** (protection level at maturity T=1y, 252-day block bootstrap). The code runs one 19-year CPPI with a floor set once at 97.5% of initial capital and no annual reset (`:146-185`). After the first gap the cushion goes to ~0 and the strategy is locked in BIL, hence 1.26% CAGR. Labeled "verified replication". | Reset V0/floor every 252 trading days (new 97.5% floor each year). Relabel until re-validated. |
| 31 | strategy_fxhedge.py | paper (ssrn-5047797) | Castro, Harvey et al. 2025 | MAJOR DEVIATION (documented, labeled reconstruction) | The carry signal is the US T-bill level instead of rate differentials, value is the nominal basket instead of PPP, ETFs stand in for forwards, and the signal combination is our own. All of this is documented honestly. | — |
| 32 | strategy_virag.py | web (AS page) | Virag 2014 MBB | MAJOR DEVIATION (documented) | 14 ETFs, 1m momentum and equal weights, where the paper uses 10 assets + cash, 3m momentum and rank weights. Documented and labeled reconstruction. | Implement the paper's 3m and rank-weighting as the paper mode. |
| 33 | strategy_tutor_student.py | paper (Choi & Kim 2024) | Tutor-student RL | MAJOR (inherited) | The tutors are this repo's BAA and DAA, which carry the major deviations in rows 1–2. The student therefore imitates non-paper tutors. Labeled reconstruction. | Re-run after the BAA/DAA fixes. |
| 34 | strategy_olps_extended.py | paper (corn.pdf, survey) | CORN/RMR/WMAMR/UP/EG/TPPT | MINOR (honest per-mode labels) | Formulas match the survey (EG η=0.05, CORN ρ-similarity, RMR L1-median). Our simplifications are documented: single (w,ρ) instead of the CORN-K ensemble, and EG-step approximation of the log-optimal step. | — |
| 35 | strategy_olps_modern.py | paper (doi 10.1155/2020/6595329) | KALS etc. | MINOR (labeled reconstruction) | Reconstructed from paper text and slides, as documented. | — |
| 36 | strategy_olps_recent.py | paper (Peng 2020 DDNS) | MAMR/WMMR/MRvol | MINOR (labeled reconstruction) | Per-mode reconstruction labels are accurate. | — |
| 37 | strategy_olps_tco.py | paper (transactioncost.pdf) | Li et al. TCO / RPRT | MINOR (labeled reconstruction, ported from Marigold) | η=10, λ=10×fee, RPRT θ=0.8, ε=50 match the papers' defaults. The fee is set to our 2bp (documented). | — |

### Batch 2: strategies with a local PDF found via SSRN/arXiv id (59)
Verdict basis: the SOURCE block was read for every row. Rows marked † also had their PDF rules compared to the code; the rest rely on the documented deviations plus the scripted checks.

| # | Strategy | Source type | Paper | Verdict | Key findings | Suggested fix |
|---|---|---|---|---|---|---|
| 38 | strategy_aaa2.py † | paper (ssrn-2328254) | Butler et al., AAA Primer | MINOR DEVIATION | Top5 by 6m momentum plus min-var matches Exhibit 5. The covariance is the 6-month daily window (`:388-393`), while the primer's risk estimates use 60-day windows (pp.12-17); this is undocumented. The extended mode is non-paper and labeled. | Add a 60d covariance option for primer_ex5, or document the 126d choice. |
| 39 | strategy_compositedm.py | web (PortfolioDB) + ssrn-2042750 | Antonacci Composite DM | MATCH | 4 modules × 2 assets, 12m relative and absolute vs T-bills, 25% each. Matches the paper's module design. | — |
| 40 | strategy_goldhaven.py † | paper (ssrn-4465614) | Gold as safe haven | MATCH | −10% monthly loss trigger, all-gold for 1/2/6 months, matching the paper's tactical spec (p.2; hold=1/2/6). | — |
| 41 | strategy_cdaropt.py | paper (ssrn-223323) | Chekhlov et al. CDaR | MINOR (status) | Min 90% CDaR s.t. 6% return LP is a faithful rule. The paper has no backtest, so "verified replication" can't be true. | Relabel as "rule-faithful reconstruction". |
| 42 | strategy_herc.py | paper (ssrn-3237540) | Raffinot HERC | MINOR (status) | Ward/Gap/inverse-variance rules are per paper. The docstring says "paper's numbers not pulled", yet it's labeled verified. | Relabel as reconstruction, or validate vs the paper's tables. |
| 43 | strategy_ltdchrp.py | paper (ssrn-3513399) | Lohre et al. tail-dependence HRP | MINOR (status) | Rules match. It's labeled verified, but the comparison is to a different window and universe (−1.29% vs −22% MaxDD). | Relabel as reconstruction. |
| 44 | strategy_dikhit.py | paper (ssrn-6009657) | Dikhit 2026 | MINOR (status) | The paper is informational (FF48, not a trading rule). The 9-SPDR 12-1 top-3 is our adaptation, but it's labeled verified. | Relabel as "original/adaptation". |
| 45 | strategy_gpm.py | paper (ssrn-2759734 = PAA) | Keuning & Keller GPM | MINOR (citation) | zi=ri(1−ci), CP=(12−n)/6, Top3 are consistent with GPM. The URL cites the *PAA* paper ("builds on SSRN 2759734"), so the GPM paper itself isn't cited. | Cite the GPM paper. |
| 46 | strategy_libmeta.py † | paper (arXiv 1911.05309) | Zhu et al. 2019, Thompson Sampling | MINOR (citation) | Beta-posterior Thompson sampling over strategy arms matches the paper's design. The citation says "Meta-learner (2026)" instead of Zhu, Zheng, Wang, Li & Liang (IJCAI 2019). | Fix the citation. |
| 47 | strategy_metalearner.py † | paper (Helmbold 1998) | Hedge/EG meta | WRONG PAPER (PDF filing) | The code and citation are Helmbold et al. 1998 multiplicative update, but `docs/literature/arxiv-1911_05309_strategy_metalearner.pdf` is the Zhu 2019 Thompson-sampling paper, which belongs to libmeta. | Rename the PDF to `..._strategy_libmeta.pdf` and add the Helmbold 1998 PDF for metalearner. |
| 48 | strategy_metatrader_nn.py | paper (arXiv 2210.01774) | Niu et al. 2022 MetaTrader | MAJOR (bug) + honest reconstruction | MLP instead of deep RL is documented. Weekend month-ends are dropped (`:167`, see systematic bugs). The header still says "Original research (Maulin, 2026)" for a Niu et al. reconstruction (also flagged in M11). | Fix the date mapping and the citation. |
| 49 | strategy_gtaa4.py | paper (ssrn-962461) | Faber 2006/07 GTAA | MAJOR (bug) | Rules are documented with deviations (VFISX, 9-asset aggressive). `rebalance_dates = …resample("ME")…intersection(P.index)` (`:195`) skips weekend month-ends. | See the systematic bug fix. |
| 50 | strategy_jump01.py | paper (arXiv 2402.05272) | Shu & Mulvey jump model | MAJOR (bug, monthly mode) | The jump model is real and the extra-day delay is intentional (documented). The monthly mode samples only trading-day month-ends (`:372`). | Use the period-tail fix. |
| 51 | strategy_shu_jump.py | paper (arXiv 2402.05272) | Shu et al. | MINOR (honest reconstruction) | Feature set and lambda grid are labeled. | — |
| 52 | strategy_regimeswitch.py | paper (arXiv 2402.05272) | Shu et al. factor regimes | MINOR (honest reconstruction) | Labeled. | — |
| 53 | strategy_breadth_hmm.py | paper (ssrn-6965179) | breadth HMM | MINOR (labeled deviations) | — | — |
| 54 | strategy_ramp.py | paper (ssrn-6980898) | RAMP | MINOR (labeled judgment calls) | — | — |
| 55 | strategy_verma_hmm.py | paper (arXiv 2605.27848) | Verma HMM rotation | MINOR (labeled) | — | — |
| 56 | strategy_qlib_tra.py / strategy_qlib_tra_daily.py | paper (arXiv 2106.12950) | Lin et al. TRA | MINOR (labeled: monthly sequences, CPU-feasible horizons) | — | — |
| 57 | strategy_finrl.py | paper (arXiv 2011.09607) | FinRL | MINOR (labeled reconstruction, env reimplemented) | — | — |
| 58 | strategy_adts.py | paper (arXiv 2410.04217) | Fonseca et al. ADTS | MINOR (labeled; arms = strategies vs paper stocks) | Citation issues are already in M11. | — |
| 59 | strategy_cashoverlay.py / strategy_reliefgate.py | paper (arXiv 2606.09025, both map to it) | cash-overlay / relief-gate | CAN'T VERIFY (PDF ambiguity) | Both files resolve to the same arXiv PDF (`arxiv-2606_09025.pdf`), but cashoverlay cites "Continuous Cash-Overlay Filters" and reliefgate cites Xiong 2026 "Relief-Gated Relative Rotation". At most one can be that PDF. | Check the PDF title and re-file the other paper. |
| 60 | strategy_condvol.py | paper (FAJ 2020) | Bongaerts et al. conditional vol | MINOR | ETF translation is documented. "Validation: needs review". | Add a paper-figure comparison. |
| 61 | strategy_consensus_canary.py | none (original research; arXiv PDF filed) | — | MATCH (honest "original") | An arXiv PDF is filed under this name but the strategy is a self-declared synthesis. | — |
| 62 | strategy_highvix.py | paper (ssrn-4477652) | Bansal & Stivers 2023 | MINOR | Sentiment leg omitted (documented). Labeled verified despite omitting half the conditioning. | Relabel as reconstruction. |
| 63 | strategy_ixtsm.py | paper (ssrn-4424602) | Xu et al. 2025 | MAJOR DEVIATION (documented) | Single-asset SPY vs the paper's 25 global indices. The AND-gate is ours. | — |
| 64 | strategy_lemperiere.py | paper (arXiv 1404.3274) | Lempérière et al. 2014 | MINOR (labeled) | Eq. (1)-(2) signal on 7 ETFs, long-only. | — |
| 65 | strategy_mag7_regime.py / strategy_richman2026.py | paper (ssrn-6096427 / PwB) | Richman 2026 | MINOR (honest replication gap) | richman2026 documents a 1.88pp gap. | — |
| 66 | strategy_miffrerallis.py | paper (ssrn-702281) | Miffre & Rallis | MAJOR DEVIATION (documented) | Long-only 6 ETFs instead of long-short 31 futures. Labeled "verified rule description", which is OK. | — |
| 67 | strategy_momentumturningpoints.py | paper (ssrn-3489539) + AS | Goulding et al. 2020 | MINOR (documented long-only "Simple" adaptation) | — | — |
| 68 | strategy_olps_meanreversion.py | paper (arXiv 1206.4626 etc.) | PAMR/OLMAR | MINOR (labeled) | — | — |
| 69 | strategy_pragmaticaa.py | paper (ssrn-4715415) | Vojtko & Javorska PAA (Quantpedia) | MATCH (doc-based) | ETF proxies only. | — |
| 70 | strategy_qmj.py | paper (AFP 2019) | QMJ | MAJOR DEVIATION (documented) | S&P 500 PIT instead of CRSP + 24 countries; long/short terciles. | — |
| 71 | strategy_regimes.py | paper (ssrn-5164863) | Mulliner et al. regimes | MINOR (labeled) | — | — |
| 72 | strategy_riskmanagedmom.py | paper (ssrn-2041429/3008530) | Barroso & Santa-Clara | MAJOR DEVIATION (documented) | Long-only SPY TS adaptation of a cross-sectional WML strategy, yet labeled "verified replication (mechanism)". | Relabel as adaptation. |
| 73 | strategy_sbg.py | paper (arXiv 2609.07946) | Devanathan et al. | MINOR (labeled) | The scipy solver is used instead of CVXPY, and the ridge alpha mode isn't implemented. | — |
| 74 | strategy_sector_andreu.py / strategy_sector_miao.py / strategy_sector_sassetti.py / strategy_sector_zarattini.py | paper (PDFs present) | various | MINOR/MAJOR (documented; all labeled reconstruction) | Universes are reduced to SPDRs. The Andreu country leg is missing. Zarattini uses monthly instead of the channel rule. | — |
| 75 | strategy_tango_fundtiming.py | paper (ssrn-3252887) | Jiang et al. 2018 | MINOR (labeled) | — | — |
| 76 | strategy_thinkselect.py | none (original; arXiv 1111.2249 = SATzilla) | — | MATCH (honest) | — | — |
| 77 | strategy_tlh.py / strategy_tlh_stock.py | paper (ssrn-4152425) | Israelov & Lu TLH | MINOR (labeled) | — | — |
| 78 | strategy_trendfolios.py | paper (arXiv 2506.09330) | Lu et al. 2025 | MINOR (labeled; result not replicated, documented honestly) | — | — |
| 79 | strategy_trendfriend.py | web (PortfolioDB) + ssrn-2126478 | Clare et al. 2015 | MATCH | Inverse-vol 12M plus 10M SMA per sleeve, per PortfolioDB. | — |
| 80 | strategy_tsmboundaries.py | paper (Suominen & Hjalmarsson) | — | MINOR (labeled) | — | — |
| 81 | strategy_uscam.py | web (AS) + ssrn-2891434 | Pitkäjärvi et al. | MATCH (doc-based) | — | — |
| 82 | strategy_volume.py | paper (ssrn-92589) | Lee & Swaminathan 2000 | MAJOR DEVIATION (documented) | 4 ETFs instead of CRSP volume deciles. The status was already corrected to reconstruction. | — |
| 83 | strategy_zakamulin_opt.py | paper (ssrn-6376479) | Zakamulin 2026 | MINOR (labeled) | — | — |
| 84 | strategy_asymma.py | paper (ssrn-2903855) | Chu | MINOR (labeled) | — | — |
| 85 | strategy_erbmom.py / strategy_faber12mhigh.py / strategy_faber_nearhigh.py / strategy_fabersectorrs.py | paper (PDFs present) | Erb & Harvey; Faber | MINOR | Rules are per paper and the deviations are documented. fabersectorrs: "Validation: needs review". | — |
| 86 | strategy_conservative.py | paper (ssrn-3145152) | van Vliet & Blitz | MINOR (labeled; weighting simplified) | — | — |


### Batch 3: web-cited, BestFolio cards (42)
Method: each live card's "Strategy & methodology" text was fetched (2026-10-15) and compared to the SOURCE "What we implemented" text and the key code lines.

| # | Strategy | Verdict | Key findings | Suggested fix |
|---|---|---|---|---|
| 87 | aca_daily, aca_goldsleeve, aca_reitsleeve, aca_stockssleeve | CAN'T VERIFY (dead link) | bestfolio.app/strategies/aca returns 404 with no Wayback snapshot. The code is a thin subclass of strategy_aca.py (Stoken ACA). | Re-point the citation to Stoken's book or the AS ACA page. |
| 88 | adaptive6040, bfsector, catbrake, centurymomentum, ninesig, openmomentumtrio, rpmomentum, splitlookback, tqqqband, dynamicmacro | CAN'T VERIFY (blog/scoreboard URL, no rules on the cited page) | The URLs point to the strategy index or blog posts with no extractable rules section. The SOURCE descriptions are internally consistent with the code. Several (bfsector, catbrake, centurymomentum) are labeled "verified" without a fetchable rule source. | Cite the specific card or post URL. Relabel "verified" to "rule-spec from blog" where no card exists. |
| 89 | awea, chimeric, compositemomentum, dms_triad, dmsbamboo, dualgate, equitymanagedfutures, growthcycle, haa_gold2x, kissmomentum, mamabear, mctriplet, permgave, quadrantstack, rp3, rpgoldscv, treasuryreturns, trinity, triplet15x, vixadaptive, vixshield, qtaasectors | MATCH | Card rules and code agree on universe, lookbacks, thresholds and fallbacks (e.g. dualgate ±4%/−3% SMA200 bands with hysteresis `:215-232`; permgave GLD/IEF vs 84m MA; mamabear 5m top-3 of 9; growthcycle 17-country CLI diffusion with a 1-month publication lag). | — |
| 90 | highswitch | MINOR DEVIATION | The card says "12-month high" and the code uses a 252-day daily rolling max (`:29-43`). This is close but not identical to a month-end-close high. | Document it. |
| 91 | rvolshifter | MINOR DEVIATION (documented) | The card's defensive state rotates the best of TLT/GLD/XLU/XLE; the code implements only the "Cash-Only" (BIL) variant. The Oct 10 fix dropped the VR<1.10 condition from DEF→QLD re-entry (card requires it). Both are documented. | Add the rotation variant, or label it as cash-only. |
| 92 | tqqquptrend | MINOR | The card lists CTA/KMLM managed-futures tickers; the code summary says CTAP/MATE in the non-QQQ branch. Ticker set to be confirmed against the card. | Align the tickers with the card. |
| 93 | commsat_defrot, defensiverotation | MATCH (default sleeve only) | The card's ballast family; the Pro-only sleeves are not public (documented). | — |
| 94 | highswitch, haa_gold2x, mamabear, permgave, trinity, vixadaptive (labeled "verified") | — | Status labels are consistent with the card match. | — |
| 95 | permlequeux | CAN'T VERIFY (dead link) | The card returns 404 with no snapshot. | Re-cite. |

### Batch 4: web-cited, PortfolioDB (14) and AllocateSmartly (18)
Method: the live page's "Technical Notes" or "Strategy rules tested" text was fetched (2026-10-15) and compared to SOURCE and code.

| # | Strategy | Verdict | Key findings | Suggested fix |
|---|---|---|---|---|
| 96 | adaptiveaa, benfelixtiming, gem_em, ivytiming, pairedswitch, papabear, quintswitch, robustaa, threeway, trendbonds, volweightedmom (PDB) | MATCH | Page technical notes agree with the code: papabear mean 3/6/12m top-3; quintswitch all-5 3m>0 else IEF; threeway 3M vs 10M SMA; trendbonds 6m top-3 vs T-bills; gem_em 12m with AGG fallback. | — |
| 97 | allweather, desert (PDB) | MINOR DEVIATION | PortfolioDB says "rebalanced annually" (desert: "typically rebalanced annually"); the code rebalances monthly. | Add an annual-rebalance mode, or document it. |
| 98 | tacticalpp (PDB) | MINOR | PDB: "included only if closed above the 200-day MA on the *prior trading day*". The code tests the month-end close. One day of difference. | Document it. |
| 99 | efficiente, goldxmomentum, maxsharpe, movement, novelltacticalbond, percentilechannels, piardseasonality, riskparitytf, sector_asalpha, spfrecession, spycomp, trendycmacro, utilrs (AS) | MATCH | AS rules match: efficiente 126d MVO ≤10% vol; maxsharpe = average of 36m and 12m tangency (verified on the AS page); goldxmomentum GLD&IEF 12m>0; spfrecession months 2/5/8/11 RECESS2-4; trendycmacro 1-month reporting lag; sector_asalpha FF5 36m alpha (adds a documented 2-month FF data lag). | — |
| 100 | eydynamic (AS) | MATCH (doc-based) | EEY = 1/CAPE − TIPS real yield, Merton split per AS. | — |
| 101 | optimum3 (AS) | CAN'T VERIFY (rules undisclosed by AS) | AS states the rules are not public. The code is a public-concept reconstruction with explicit assumptions. Label accordingly. | — |
| 102 | sellinmay | CAN'T VERIFY (category page) | The URL is the AS seasonality category, not a rules page. Halloween rule Nov–Apr SPY else BIL is textbook. | Cite the specific post. |
| 103 | **sector_varadi vs varadigrowthinflation** | **MAJOR (internal conflict)** | Both cite the *same* AS page but implement different rules. sector_varadi: inflation ratio vs **60-day** MA; Stagflation→**XLU**; Deflation→**50/50 XLP+IEF**; daily evaluation (matches AS "at the close of each trading day" and Varadi's 2026 Inflation Compass). varadigrowthinflation: ratio vs **200d SMA**, a different basket (adds XLY to the negative side); Stagflation→**XLV**; Deflation→**XLP**; month-end sampling; status "needs review". At most one can be the AS strategy. | Treat sector_varadi as canonical. Relabel varadigrowthinflation as a variant/original, or align it to the AS regime table. |


### Batch 5: web-cited, Quantpedia (15)
Method: the live article was fetched with a browser user-agent and its rules compared to SOURCE and code.

| # | Strategy | Verdict | Key findings | Suggested fix |
|---|---|---|---|---|
| 104 | commdualmom, cpiaccel, electiondrift, goldbtc_dualmom, intramonth, jetsholiday, pragmatic_aa, quantpedia_gtaa, reitseas, sigdays, siliconsatoshi, stressreversal | MATCH | Article rules match the code. Examples: commdualmom DBA/DBB/DBE/DBP with X∈{3,6,9,12}, M∈{1,2,3}; goldbtc weekly Wednesday rebalance; stressreversal 1-day hold from the stress-day close; pragmatic_aa six-step stack; siliconsatoshi 5–50d Donchian lookbacks. quantpedia_gtaa approximates weekly RoC with 50/125-day lookbacks (documented). | — |
| 105 | fxxsmr | MAJOR DEVIATION (documented adaptation) | The article is FX-futures mean reversion with linear/exponential deviation sizing. The code is long-only "2 worst of 5 currency ETFs by 12m". Labeled as an adaptation. | — |
| 106 | usdma | MINOR | The article compares the monthly dollar value to its 12- and 3-month MAs of monthly values. The code uses UUP vs a 252-day daily SMA. The status says the page "could not be read", but it is readable now (2026-10-15). | Use month-end values vs a 12-month MA. Update status. |
| 107 | dmdualroc | CAN'T VERIFY | The cited URL resolves to a Quantpedia listing page, not the strategy post. | Cite the specific post. |

### Batch 6: paper-cited without PDF (88) and uncited (66): internal-consistency review
Method: the SOURCE status and deviation text were read against the code for each file, plus the scripted checks (Convention A inner shifts, calendar month-end mapping, release lags, `.copy()`). No free paper copies were fetched in this pass. Files whose findings are listed are MINOR/MAJOR. All others in this group are self-labeled original research or reconstructions whose labels match the code. Those get the verdict **MATCH (label-consistent; paper not re-derived)**, and the paper rules remain CAN'T VERIFY until a copy is obtained.

| # | Strategy | Verdict | Key findings | Suggested fix |
|---|---|---|---|---|
| 108 | strategy_ivy.py | **MAJOR DEVIATION (labeled verified)** | The code is a top-1 rotation, while Faber's Ivy/GTAA is 5 sleeves × 20% each with a 10M SMA (documented). Cash is a synthetic 0%-return asset instead of T-bills. "Replication status: verified" is untrue. | Make the paper mode 5×20% with SMA and BIL cash. Relabel the top-1 mode as a variant. |
| 109 | strategy_vanguard_dual2.py | **MAJOR (extra one-month lag, labeled verified)** | `blend.shift(1)` (`:118`) lags momentum one extra month vs the paper's end-of-month NAV timing (documented deviation). This is a Convention A violation on top of the runner's lag. | Drop the `.shift(1)` at :118 and re-validate. |
| 110 | strategy_macroholdings.py | MINOR (status) | "verified replication / deviations: none", but the code uses price proxies in place of FRED macro data (A1) and is a SATzilla-style original selector (also M11). | Relabel as original research. |
| 111 | strategy_merton_rule.py | MAJOR DEVIATION (documented, intentional) | w=(EY−r)/(γσ) instead of Merton's (γσ²). merton_rule2 is the corrected version. | Keep, but exclude from "paper" leaderboards. |
| 112 | strategy_vmm.py | MINOR | 3× leverage cap vs the paper's unconstrained main results (documented), labeled verified. | Note "constrained variant" in the status. |
| 113 | strategy_dm3.py | MINOR | VUSTX substituted for aggregate bonds (documented). | — |
| 114 | strategy_52wkhigh.py | MINOR | Monthly rebalance instead of the paper's 6-month overlapping holding (documented). | Add an overlapping-cohort option. |
| 115 | strategy_tsmom_factor.py, strategy_liqmom.py, strategy_bab.py, strategy_aqrsize.py, strategy_factormom.py, strategy_streversal.py, strategy_longterm_reversal.py, strategy_ivol.py, strategy_trendfactor.py, strategy_hestonsadka.py, strategy_idiomom.py, strategy_quantmom_fip.py, strategy_xsmom.py, strategy_calluzzo_mom.py, strategy_commodityvalue.py, strategy_carrytsmom.py, strategy_concealedcarry.py, strategy_carrymom2.py, strategy_racontrarian.py | MAJOR DEVIATION (documented) | The papers are long-short over CRSP stocks or futures. The code is long-only on PIT S&P 500 large caps or ETFs. All are labeled reconstruction or adaptation, so the labels are truthful. | — |
| 116 | strategy_aggregate.py, strategy_defensefirst.py, strategy_dga.py, strategy_gtt.py, strategy_profiler.py, strategy_raa4.py, strategy_regimev2.py, strategy_merton_rule2.py, strategy_bondui1.py, strategy_rsi2.py, strategy_ivy_top3.py, strategy_dogsofthedow.py, strategy_vixbackward.py, strategy_pead.py | CAN'T VERIFY (labeled verified; no source copy compared) | Labeled "verified", but no local PDF or URL to check against in this pass. No scripted flags. | Attach the source PDF/URL to make "verified" checkable. |
| 117 | all other paper-cited (≈55) and uncited (≈60) in this group | MATCH (label-consistent) | Honest labels (original research / labeled reconstruction) and no scripted flags. defcyc and stress_ensemble month-end handling was checked: they use union+ffill or a 1-month shift, which is OK. | — |


### Batch 7: other web-cited (150)
Method: each cited URL was fetched (2026-10-15) and the reachable rule text compared to SOURCE and code. Pages under ~1.5k characters (paywall, bot block, PDF, or empty) are marked CAN'T VERIFY. Docstring-vs-code consistency was checked for all of them.

| # | Strategy | Verdict | Key findings | Suggested fix |
|---|---|---|---|---|
| 118 | aahide, ahlspeed, antonacci_parity, atrtiming, awesome, barbelltrend, bhansali_rptrend, blitzvv, bnpmom5, bollinger, breakbadtrend, brodt_regime, bulla_ms, capitalmind_chase, carlsonadapt6040, cashtranche, cboe_optidx, cefmarkov, robeco_dsa, sacevs, saltydog, sector_bcm, sector_blacklitterman, sector_compass, sector_dns, sector_dorsey, sector_finimize, sector_graph, sector_hec, sector_mg99, sector_rbi, sector_salotra, sector_sarwar, sectorts, sentiment_canary, sepplucic, sgtrend, shootingstar, sinalittle, soxlsoxspair, spectralarb, supplychain, syyshort, taylor3day, tdseq, tqxdiversifier, turntuesday, v19d, verdad_countercyclical, vixburst, vixterm, volmanaged_multifactor, waffr, yieldcurve, crowddiv, diversifieddm, dmsblends, dmscarrier, dmscatalyst, dmsglobalnav, dmsltgain, dmstriadplusplus, donchian_ma, dualthrust, equity_pct, ern12, feargreed, flexshort, freefincal_dmma, gayedlrs, gemvolcap, ggce, goldmanbb, gonzalez, heikinashi, holygrail, huatai_sync, ichimoku, istec, kalmantrend, keltner, lean_examples, lethalcombo, macroregime_taa, madistance, magicquality, margrabe, maxddopt, mediansector, momentumseq, msci_condrebal, naaim, networkmom, newfound_duration, nr7, ocrp, olps_classic, olps_finol, olps_relp, oops, pairtrade, parabolicsar, profitability, rafidynamic, rebalflow | MATCH (source reachable; rules consistent) | Reachable source text agrees with the implemented rules on universe, lookbacks, thresholds and timing. Adaptations (intraday→daily, futures→ETFs, long-short→long-only) are documented. | — |
| 119 | wdppo | MINOR | The source describes the PPO signal **plus** nightly-optimized Chandelier-exit stops (ATR 14/20/26 × 1.8–2.2). The code implements the PPO rule only. | Document that the stop layer is omitted, or implement a fixed-parameter Chandelier exit. |
| 120 | conover, volmanaged, cvar_dynamic, gzkelly, hfea_real, industry_trends, insider, payout | CAN'T VERIFY (labeled verified; source unreachable/paywalled) | These carry "verified" labels, but the cited source could not be fetched (DOI/publisher block or PDF). volmanaged adds a 2× cap. | Attach a local PDF or quote the rules so "verified" is checkable. |
| 121 | aapl_earnings, absorption, bll1992, bondintl, capevalue, carlsonvanguard, riskpremia, rtrc, russelldms, secmom, shortinterest, shorttrend, sop, tfbeta, treasurymedian, trendcluster, tscsblend, turbulence, crisisalpha, dmbear, dmrebound, dynmom, econmoat, fko_voltime, fx_safehaven, fxcondmom, fxequity, intlvalue, mattei_mom, nightmom, nordea, oshaughnessy_mlv, prefomc, preholiday, prepeak, rbreaker | CAN'T VERIFY (source not fetchable in this pass; labels are reconstruction/adaptation/original) | Docstring-vs-code consistency passed and no scripted flags. | Fetch the papers via a library/browser for a deeper pass. |


## Systematic bug class found in pass 2: calendar month-end labels intersected with trading days

`resample("ME").last().index` gives *calendar* month-ends. When code intersects these with trading days, or tests `date in px.index`, every month whose last calendar day falls on a weekend or holiday drops out. That is roughly 30% of months. The DAA/KDA engine fix on 2026-10-12 addressed this pattern there, but it remains in these files:

| File:line | Effect | Fix |
|---|---|---|
| strategy_gem4.py:329 | GEM monthly rebalances skipped in ~30% of months; the previous position is held another month | `monthly_dates = S.groupby(S.index.to_period("M")).tail(1).index` |
| strategy_gtaa4.py:195 | Same for all GTAA-4/5 mutual-fund modes | same |
| strategy_lmms.py:186 | Semiannual formation dates (Jun/Dec) skipped when the 30th/31st is a weekend, so a whole 6-month rebalance is lost | same |
| strategy_jump01.py:372 | Monthly-frequency mode samples the jump state only on month-ends that are trading days | same |
| strategy_emus_spread.py:245,290 | `w.index.isin(px.index)` drops weekend month-end signals | same |
| strategy_metatrader_nn.py:167,239 | `_state_features` returns None for weekend month-ends, so those months drop out of both training and prediction | map each label to the last trading day ≤ label (`px.index.asof`) |

These are MAJOR (they change results), and they come on top of each strategy's paper verdict.

## Status-label conflicts (all files, scripted)
| Strategy | SOURCE "Status" | Docstring "Replication status" |
|---|---|---|
| strategy_eaa.py, strategy_hymom.py, strategy_medianduration.py, strategy_neville.py, strategy_spillover.py, strategy_vixbottom.py, strategy_vrp.py, strategy_yccm.py, strategy_zweig.py | verified replication | unmapped |
| strategy_zambranomomentum.py | verified replication | (deviations: "needs review") |
| strategy_daa3.py, strategy_paa2.py | verified replication | verified, but the deviation text describes a material code≠paper gap |

Fix: pick one status per file, based on an actual paper comparison.

## Source links (web-cited, 309 URLs, checked 2026-10-15 PT)
- 197 return 200 and 5 redirect.
- 84 return 403/466/405. These are bot-blocks (SSRN, doi.org, Quantpedia), not dead links.
- **Dead (404 / no response):**
  - With a Wayback snapshot: kirklindstrom.com SyHardingMACD (sts), isaim2026 Alqarni PDF (riskconscious), mysmu Tu PortfolioChina PDF (cjtu_downside; the same PDF is also in docs/literature).
  - Without a snapshot: see Top-10 #9.
  - Truncated or garbled URLs in docstrings (the regex shows they are cut at a space or paren): strategy_correlation.py (rybn.org "2012-09_The …"), strategy_weekend.py (doi "0304-405X(80…").
  - Other unreachable hosts to re-check by hand: jpm.pmresearch.com (fastslow), econ.yale.edu ie_data.xls (erptiming; the data file moved to shillerdata.com), fraser.stlouisfed.org (nrtz), advisorperspectives PDF (vrba; a local copy exists as Improving-on-Buy-and-Hold PDF), the doi for earnings_breadth (404 at doi.org; verify the DOI), blankcapitalresearch (earnrev, 402 paywall).

## Not yet reviewed (next passes)
- PDF-backed but not deep-checked yet: durham, fxhedge, haa_gold, haa_simple2x, hrp, olps_extended, olps_modern, olps_recent, olps_tco, portfolioinsurance, tacticalyield, tutor_student, virag. Title/PDF match was confirmed for all of them (no WRONG PAPER), and most are honestly labeled reconstruction.
- Next by the requested order: the 309 web-cited, then the 110 paper-cited without PDF, then the 71 uncited. Ordering and URLs are in `docs/paper_code_review_inventory.csv`.
