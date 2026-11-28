# Paper PDF Download Log

## Downloaded 2026-10-11 — Manual downloads by Maulin (3)

Maulin manually downloaded these blocked papers via browser:
- choi-kim-2024-tutor-student.pdf — Choi & Kim (2024) "Outperforming the Tutor: Expert-Infused Deep Reinforcement Learning for Dynamic Portfolio Selection" (Knowledge-Based Systems 294, 111739; DOI 10.1016/j.knosys.2024.111739). Was paywalled.
- ssrn-1885293-cvar-budgets.pdf — Boudt, Carl & Peterson (2012) "Asset Allocation with Conditional Value-at-Risk Budgets" (SSRN 1885293). Was SSRN-blocked.
- doi-10_1155_2020_6595329-olps-kernel.pdf — Wang, Sun & Liu (2020) "Kernel-Based Aggregating Learning System for Online Portfolio Optimization" (Mathematical Problems in Engineering, vol. 2020, 6595329; DOI 10.1155/2020/6595329). Was Hindawi 403.

## Downloaded 2026-10-11 (13 new)

### arXiv (11) — all via https://arxiv.org/pdf/{id}.pdf
- arxiv-1911_05309_strategy_metalearner.pdf — Thompson Sampling bandit portfolio
- arxiv-2011_09607_strategy_finrl.pdf — FinRL deep RL trading library
- arxiv-2101_09394_strategy_consensus_canary.pdf — Yield spread recession prediction (ML)
- arxiv-2106_12950_strategy_qlib_tra.pdf — Temporal Routing Adaptor (Qlib)
- arxiv-2210_01774_strategy_metatrader_nn.pdf — MetaTrader RL portfolio
- arxiv-2304_09947_strategy_sector_miao.pdf — Online ensemble sector rotation
- arxiv-2402_05272_strategy_shu_jump.pdf — Statistical jump model regime-switching
- arxiv-2410_04217_strategy_adts.pdf — Bandit networks portfolio optimization
- arxiv-2412_14361_strategy_sector_zarattini.pdf — Century of industry trends
- arxiv-2506_09330_strategy_trendfolios.pdf — TrendFolios momentum framework
- arxiv-2605_27848_strategy_verma_hmm.pdf — HMM + RL regime allocation

### DOI Open Access (1)
- doi-10_1007_s11142-018-9470-2_strategy_qmj.pdf — Asness/Frazzini/Pedersen "Quality Minus Junk" (Springer OA)

### Repository Open Access (1)
- repository-10_1080_0015198X_2020_1790853_strategy_condvol.pdf — Bongaerts/Kang/van Dijk "Conditional Volatility Targeting" (2020), via Erasmus RePub repository (T&F direct link 403'd)

### NBER (1)
- nber-w14473_fx_safehaven.pdf — Brunnermeier/Nagel/Pedersen "Carry Trades and Currency Crashes"

## Blocked — SSRN (26 IDs, Cloudflare "Just a moment..." 403 on all automated access)
These need manual browser download from https://papers.ssrn.com/sol3/papers.cfm?abstract_id={ID}:
- 1150972 (strategy_sector_andreu), 1833158 (strategy_ebp)
- 2129475 (strategy_intlvalue), 223323 (strategy_cdaropt), 2891434 (strategy_uscam)
- 2987819 (strategy_sector_sarwar), 3145152 (strategy_conservative), 3237241 (strategy_downsidevol)
- 3237540 (strategy_herc), 3513399 (strategy_ltdchrp), 3695598 (strategy_herc)
- 3695892 (strategy_secmom), 3813202 (strategy_neville), 4152425 (strategy_tlh)
- 4298538 (strategy_prepeak), 4346906 (strategy_haacap), 4465614 (strategy_goldhaven)
- 4715415 (strategy_pragmaticaa), 4857230 (strategy_sector_zarattini), 5164863 (strategy_regimes)
- 5369659 (strategy_carlsonvanguard), 548162 (strategy_sector_sassetti), 6009657 (strategy_dikhit)
- 693083 (strategy_erbmom), 702281 (strategy_miffrerallis), 92589 (strategy_volume)
Note: 92589 had no download link on abstract page (may be citation-only).

## Blocked — Publisher 403s (IP-based, need browser)
- 10.1016/j.jfineco.2015.12.002 (strategy_dmbear) — ScienceDirect
- 10.1016/j.jfineco.2017.11.002 (strategy_carry) — ScienceDirect
- 10.1080/0015198X.2020.1790853 (strategy_condvol) — Taylor & Francis
- 10.1093/rof/rfad029 (strategy_yccm) — Oxford Academic
- 10.1093/rof/rfq007 (strategy_fx_safehaven) — Oxford Academic
- 10.3390/risks14040084 (strategy_overnight) — MDPI (OA but blocked)

## Browser-attempt follow-up 2026-10-11 (no live browser available to agent)

**IMPORTANT: This subagent has no live-browser tool** (only browser.search/browser.open text fetch). SSRN's Cloudflare challenge and the publisher IP-blocks require a real browser session. The following was attempted via curl + OpenAlex alternate-source discovery:

**Downloaded (1 new, 44 → 45 total):**
- repository-10_1080_0015198X_2020_1790853_strategy_condvol.pdf — "Conditional Volatility Targeting" (Bongaerts/Kang/van Dijk 2020) via Erasmus RePub repository. T&F direct PDF 403'd; repository copy content-verified via pdftotext.

**DOI correction found (needs docstring fix in strategy_yccm.py):**
- strategy_yccm cites DOI 10.1093/rof/rfad029, but OpenAlex shows rfad029 = "Property rights, political connections, and corporate investment" (wrong paper). The Sihvonen (2024) "Yield Curve Momentum," Review of Finance paper is 10.1093/rof/rfae003. Repository copies at helda.helsinki.fi and econstor.eu returned HTML landing pages (not direct PDFs) — needs browser.

**Attempted and still blocked:**
- SSRN Delivery.cfm?abstractid=1691756 (strategy_turbulence) — 403/Cloudflare
- CBS postprint for "Value and Momentum Everywhere" (10.1111/jofi.12021) — 403
- Hindawi downloads.hindawi.com (10.1155/2020/6595329) — 403
- Oxford academic.oup.com article-pdf (10.1093/rof/rfq007) — 403
- MDPI pdf (10.3390/risks14040084) — 403 (retried 2026-10-11)
- SSRN abstract pages — 403 (retried 2026-10-11)

**Needs a live browser (parent delegation):** all 26 SSRN IDs + the 5 remaining publisher-OA PDFs (dmbear, carry, yccm-corrected, fx_safehaven, overnight).

## Paywalled — no OA version found (OpenAlex checked 2026-10-11)
- 10.1016/j.jbankfin.2024.107292 (strategy_prepeak)
- 10.1016/j.jfineco.2016.06.002 (strategy_dmrebound)
- 10.1057/s41260-017-0067-2 (strategy_sector_sarwar)
- 10.1080/0015198X.2020.1760064 (strategy_tlh_stock)
- 10.1080/0015198X.2020.1822705 (strategy_downsidevol)
- 10.1080/14697688.2017.1357831 (strategy_tco)
- 10.1086/209650 (strategy_overnight)
- 10.1111/0022-1082.00326 (strategy_insider)
- 10.1111/1467-9965.00058 (strategy_metalearner)
- 10.1111/j.1467-9965.1993.tb00038.x (strategy_gzkelly)
- 10.1111/j.1540-6261.2007.01216.x (strategy_payout)
- 10.1111/jofi.12021 (strategy_amp) — OA per OpenAlex but no PDF URL
- 10.1111/jofi.13131 (strategy_factormom)
- 10.2469/faj.v66.n5.3 (strategy_turbulence) — OA per OpenAlex but no PDF URL

## Alternative-Source Recovery 2026-10-11 (3 found)

SSRN Cloudflare-blocked, but found via alternative sources:
- **SSRN 1833158** (strategy_ebp, Gilchrist & Zakrajsek "Credit Spreads and Business Cycle Fluctuations") → NBER Working Paper w17021: `nber-w17021_ebpspreads_gilchrist_zakrajsek.pdf` (13.5k words, verified)
- **SSRN 2987819** (strategy_sector_sarwar, Sarwar/Mateus/Todorovic "US sector rotation") → City Research Online eprint 18733: `city-18733_sector_rotation_sarwar.pdf` (10.5k words, verified)
- **SSRN 3813202** (strategy_neville, Neville et al. "The Best Strategies for Inflationary Times") → mirror at thetabruv.com: `ssrn-3813202_neville_inflationary_times.pdf` (17.7k words, 30pp, verified)

## Still Unavailable After Alternative-Source Search (22 papers)

Checked via OpenAlex API, Semantic Scholar API, Google Scholar, author websites, arXiv, NBER, RePEc. No OA version found:
- **1150972** (strategy_sector_andreu, Andreu/Swinkels/Tjong 2013) — Published in Financial Markets and Portfolio Management (paywalled). No OA found.
- **2129475** (strategy_intlvalue, Faber "Global Value" 2012) — Whitepaper links to SSRN. mebfaber.com blog confirms existence but PDF not on uploads path. Try: contact Cambria or check Idea Farm.
- **223323** (strategy_cdaropt, Chekhlov/Uryasev/Zabarankin) — Published as "Drawdown Measure in Portfolio Optimization" (IJTAF 2005). UFL research report #2000-5 not found on current Uryasev site. No OA.
- **2891434** (strategy_uscam, Pitkäjärvi/Suominen/Vatanen "Cross-Asset Signals and Time Series Momentum") — Published version exists (ScienceDirect). No OA found. AllocateSmartly practitioner version may differ.
- **3145152** (strategy_conservative, Schwartz & Hanauer "Formula Investing" Dec 2024) — Practitioner paper, very recent. Likely only on SSRN.
- **3237241** (strategy_downsidevol, Qiao/Yan/Deng "Downside Volatility-Managed Portfolios") — No OA found via APIs.
- **3237540** (strategy_herc, Raffinot "Hierarchical Clustering-Based Asset Allocation") — Published in JPM 2017 (paywalled). No OA found.
- **3513399** (strategy_ltdchrp, Lohre/Rother/Schafer "Hierarchical Risk Parity: Tail Dependencies") — No OA found via APIs.
- **3695598** (strategy_herc, Huang HERC Ward replication 2020) — No OA found. Title search returned noise.
- **3695892** (strategy_secmom, Piras "Concentrated Portfolios of Momentum Stocks") — paperswithbacktest.com has it but behind subscription wall. No free OA found.
- **4152425** (strategy_tlh, Israelov & Lu "Optimized Tax Loss Harvesting") — AQR-affiliated. AQR has related (not same) paper OA. No OA for this specific paper found.
- **4298538** (strategy_prepeak, Busing/Mohrschladt/Siedhoff "Decomposing Momentum") — No OA found via APIs.
- **4346906** (strategy_haacap, "Hybrid Asset Allocation: Combining Robustness and Growth" 2023) — Author unclear from docstring. No OA found.
- **4465614** (strategy_goldhaven, "How To Use Gold as a Safe Haven" 2022) — Author unclear from docstring. No OA found.
- **4715415** (strategy_pragmaticaa, Vojtko & Javorska "Pragmatic Asset Allocation" 2024) — Quantpedia-authored. Strategy already extracted from SSRN abstract page (read 2026-10-10). Full 18pp PDF likely SSRN-only.
- **4857230** (strategy_sector_zarattini, Zarattini & Antonacci "A Century of Profitable Industry Trends") — arXiv has 2412.14361 (Massaad et al. REFINEMENT/backtest, not the original). Original Zarattini paper not found on arXiv. Already have the refinement paper.
- **5164863** (strategy_regimes, Van Hemert et al. "Regimes" 2025) — Man Group/JPM. Very recent (Mar 2025). Likely SSRN-only. No OA found.
- **5369659** (strategy_carlsonvanguard, Carlson 2025) — Practitioner, Aug 2025. Very recent. Likely SSRN-only.
- **548162** (strategy_sector_sassetti, Sassetti & Tani "Dynamic Asset Allocation Using Systematic Sector Rotation" 2003) — Old paper. No OA found.
- **6009657** (strategy_dikhit, Dikhit "Informational Role of Most Recent Month" 2026) — 2026 preprint. Very recent. Likely SSRN-only.
- **693083** (strategy_erbmom, Erb & Harvey commodity momentum) — No OA found via APIs. May be on Research Affiliates site (not checked).
- **702281** (strategy_miffrerallis, Miffre & Rallis "Momentum Strategies in Commodity Futures Markets" 2007) — Published in J. Banking & Finance (paywalled). No OA found.

Note: 1885293 and 92589 skipped (citation-only, no paper exists) per prior finding.

## 2026-10-11 — Portfolio insurance paper hunt (Maulin request)

**FOUND:**
- **Bertrand & Prigent (2021), "Performance Participation Strategies: OBPP versus CPPP"** — Downloaded from author's own site (philippe-bertrand.netlify.app). 24pp, Nov 2021 version. Saved as `bertrand-prigent-2021-obpp-vs-cppp.pdf`. Reference for OBPI vs CPPI comparison (not implemented).

**NOT FOUND (paywalled, no OA):**
- **Perold & Sharpe (1988), "Dynamic Strategies for Asset Allocation" (Financial Analysts Journal 44(1):16–27)** — Checked: docslib.org (JS-gated download, requires login), archive.org (only the 1988 volume index, not the issue), Semantic Scholar API (429 rate-limited), CFA Institute (premium member content, paywalled), backlot.aths.org → groupdocs.site (dead redirect chain). No open-access PDF found. The 1995 FAJ reprint (Vol 51(1)) is also CFA-premium. Maulin may want to request via CFA membership or interlibrary loan.

## 2026-10-11 — Academic 2024-2026 hunt (researcher 3f3405cd)

**DOWNLOADED (arXiv, via https://arxiv.org/pdf/{id}):**
- **arxiv-2609_07946_strategy_sbg.pdf** — Devanathan, Tzikas & Boyd (2026), "Simple Dynamic Stock/Bond/Gold Portfolios" (arXiv:2609.07946). Implemented as strategy_sbg.py (VC 60/40, VC 50/30/20, simple Markowitz). Replication code reviewed at github.com/cvxgrp/simple-portfolio-code.
- **arxiv-2501_07135_network_momentum.pdf** — Li & Ferreira (2025), "Follow the Leader: Enhancing Systematic Trend-Following Using Network Momentum" (arXiv:2501.07135). NOT implemented — method needs daily futures + CVXPY/MOSEK graph learning; not faithfully implementable in the monthly-ETF framework. Logged for future work.

**BLOCKED (SSRN delivery "Content Blocked", no OA found):**
- **4424602** (strategy_ixtsm, Xu/Li/Singh/Park "Cross-Asset Time-Series Momentum Strategy: A New Perspective" 2025, Accounting & Finance 65(3):2387-2419) — SSRN Delivery.cfm returns a "Content Blocked" page; Wiley version paywalled (DOI 10.1111/acfi.70001). Built as LABELED RECONSTRUCTION from the published spec (abstract + documented rule).
- **5271323** (strategy_faber_nearhigh, Meb Faber "What is the Safest Investment Asset?" 2024, posted May 2025) — SSRN delivery blocked; no author-hosted copy found on mebfaber.com. Built as LABELED RECONSTRUCTION from the abstract spec (5% distance-to-high gate).

## Downloaded 2026-10-15 — literature backfill (23 files, ~34 MB)

- li_2013_online_portfolio_selection_survey.pdf — Li & Hoi (2013/2014), Online Portfolio Selection: A Survey (https://arxiv.org/abs/1212.2129), for strategy_olps_meta.py, strategy_olps_pattern.py
- mhammedi_2022_damped_online_newton_step.pdf — Mhammedi & Rakhlin (2022), Damped Online Newton Step for Portfolio Selection (https://arxiv.org/abs/2202.07574), for strategy_olps_modern2.py
- tsang_2022_adaptive_robust_olps.pdf — Tsang, Sit & Wong (2022), Adaptive Robust Online Portfolio Selection (https://arxiv.org/abs/2206.01064), for strategy_olps_relp.py
- tripurana_2023_physical_momentum_india.pdf — Tripurana et al. (2023), Physical Momentum in the Indian Stock Market (https://arxiv.org/abs/2302.13245), for strategy_physmom.py
- pu_2023_network_momentum_asset_classes.pdf — Pu, Roberts, Dong & Zohren (2023), Network Momentum across Asset Classes (https://arxiv.org/abs/2308.11294), for strategy_networkmom.py
- lin_2024_generalized_exponentiated_gradient.pdf — Lin et al. (2024), Generalized Exponentiated Gradient algorithms (cites Guan & An LOAD) (https://arxiv.org/abs/2406.00655), for strategy_olps_recent2.py
- oliveira_2025_taa_macro_regime_detection.pdf — Oliveira et al. (2025), Tactical Asset Allocation with Macroeconomic Regime Detection (https://arxiv.org/abs/2503.11499), for strategy_taamacro25.py
- etienne_2025_structure_of_trend_premia.pdf — Etienne, Ohana, Benhamou et al. (2025), Revisiting the Structure of Trend Premia (https://arxiv.org/abs/2510.23150), for strategy_barbelltrend.py
- sepp_2026_trend_following_systems.pdf — Sepp & Lucic (2026), The Science and Practice of Trend-Following Systems (https://arxiv.org/abs/2607.19497), for strategy_sepplucic.py
- smolinski_2026_buffett_effect.pdf — Smolinski & Saridevi (2026), The Buffett Effect (https://arxiv.org/abs/2610.17231), for strategy_buffetteffect.py
- fahlenbrach_2020_financial_flexibility_covid.pdf — Fahlenbrach, Rageth & Stulz (2020), How Valuable Is Financial Flexibility When Revenue Stops? (NBER w27106) (https://www.nber.org/papers/w27106), for strategy_flexshort.py
- novymarx_2025_profitability_retrospective.pdf — Novy-Marx & Medhat (2025), Profitability Retrospective: What Have We Learned? (NBER w33601) (https://www.nber.org/papers/w33601), for strategy_profitability.py
- blitz_2008_global_tactical_cross_asset.pdf — Blitz & van Vliet (2008), Global Tactical Cross-Asset Allocation (ERIM ERS-2008-033) (https://repub.eur.nl/pub/12598/), for strategy_blitzvv.py
- estrada_2026_lazy_mans_momentum.pdf — Estrada (2026), The Lazy Man's Momentum Strategy (https://blog.iese.edu/jestrada/files/2026/02/LMMS.pdf), for strategy_lmms.py
- mdpi_2026_tsx60_sector_rotation.pdf — JRFM 19(2):70 (2026), Sector Rotation Strategies in the TSX 60 (https://www.mdpi.com/1911-8074/19/2/70), for strategy_mediansector.py
- salotra_2026_rl_commodity_sector_rotation.pdf — Salotra & Pinsky (2026), Do RL Agents Improve Commodity Sector Rotation? (Risks 14:188) (https://www.mdpi.com/2227-9091/14/8/188), for strategy_sector_salotra.py
- bulla_2010_markov_switching_asset_allocation.pdf — Bulla, Mergner, Bulla, Sesboüé & Chesneau (2010), Markov-switching Asset Allocation: Do Profitable Strategies Exist? (MPRA 21154) (https://mpra.ub.uni-muenchen.de/21154/), for strategy_bulla_ms.py
- arnott_2016_timing_smart_beta.pdf — Arnott, Beck & Kalesnik (2016), Timing "Smart Beta" Strategies? Of Course! (Research Affiliates) (https://media-stg.researchaffiliates.com/541_timing_smart_beta_1bff61ee4d.pdf), for strategy_racontrarian.py
- bnpparibas_undated_momentum5_index_brochure.pdf — BNP Paribas Momentum Multi-Asset 5 Index brochure (https://momentum5index.bnpparibas.com/pdfDocuments/bnpparibas-momentum-5-index-brochure-1.pdf), for strategy_bnpmom5.py
- beaumont_undated_bcm_sector_rotation_brochure.pdf — Beaumont Capital Management, BCM Sector Rotation brochure (https://etf.investbcm.com/hubfs/Brochures/BCM%20Sector%20Brochure.pdf), for strategy_sector_bcm.py
- lewis_2016_ups_downs_sector_rotation.pdf — Lewis / Dorsey Wright (Dec 2016), The Ups and Downs of Sector Rotation (https://docs.pro.dorseywright.us-east-1.aws.nasdaq.com/X/j/f/Xjfmu27UfLzGUoP5.pdf), for strategy_sector_dorsey.py
- rulesbased_2025_sector_rotation_factsheet.pdf — Rules Based Investment, Sector Rotation factsheet (9/30/2025) (https://static.fmgsuite.com/media/documents/e99f9ab2-d4d4-411f-a2c2-7748adea3402.pdf), for strategy_sector_rbi.py
- osam_2024_market_leaders_value_factsheet.pdf — O'Shaughnessy Asset Mgmt, Market Leaders Value factsheet (1Q 2024) (https://www.osam.com/factsheets/), for strategy_oshaughnessy_mlv.py
- Not obtained: all SSRN ids (automated download blocked); MDPI jrfm/risks 11:105, 19:733, FinTech 5:29, JRFM 12:113 (403 to scripts); Chen-Jiang-Tu mysmu, Bulla scienpress, ISAIM Alqarni, Huatai 2017 (timeouts/truncated).

## 2026-10-15 ~14:40 PT — turbulence (Kritzman & Li 2010)
- kritzman_2010_skulls_financial_turbulence_and_risk.pdf — FAJ 66(5) via top1000funds.com mirror (HTTP 200 PDF). Suggested SOURCE Local PDF for strategy_turbulence.py (not applied; awaiting approval).

## 2026-10-15 ~14:47 PT — Park & Newaz (2023) sector TS predictability
- park_2023_time_series_predictability_for_sector.pdf — FAJ 79(3) 136–154 open-access PDF (DOI 10.1080/0015198X.2023.2208028), supplied by Maulin. Covers list T1-31 / strategy_sectorts.py. Suggested SOURCE Local PDF left for approval.

## 2026-10-18 ~10:45 PT — Baltussen/Martens/van der Linden (2025) DAR paper
- NOT downloaded: SSRN 5815464 "The Best Defensive Strategies: Two Centuries of Evidence" — anonymous PDF download blocked (Delivery.cfm returns the abstract page even with browser UA). Abstract page saved per the web convention at docs/literature/web/dar4020/ (source.md + paper-page.md + abstract-page.html). Full-page PDF snapshot (paper-page.pdf) still needs a live-browser capture. For research/sandbox/sandbox_strategy_dar4020.py.

## 2026-10-18 ~11:35 PT — volscale batch (3 papers, all PDFs blocked)

1. **Hsu & Lien (2026)** — "From Time-Series to Cross-Sectional Volatility Scaling: Extending Volatility Management to Sector Rotation," *Quarterly Review of Economics and Finance*, Vol. 107 (2026), Article 102138.
   - PDF: download-blocked (ScienceDirect, abstract-only, not open access).
   - Saved: `hsu_lien_crosssectional_volscaling_2026_abstract.html` (abstract page captured 2026-10-18; full introduction text included in page).
   - Rule details recovered from the abstract/introduction: 11 GICS sectors, monthly excess returns Sep 1989–May 2025; weights inversely proportional to each sector's recent realized volatility (daily log returns within each calendar month); downside-volatility (DVM) variant on negative return variation; long-only, fully invested; equal- and value-weighted aggregations.

2. **Rothe (2023)** — "Dynamic Sector Rotation" (SSRN 4573209, 50 pages, posted 11 Oct 2023).
   - PDF: download-blocked (SSRN login wall; Delivery.cfm returns JS challenge page).
   - Saved: `rothe_dynamic_sector_rotation_2023_abstract.html` (abstract page captured 2026-10-18).
   - Abstract: momentum + relative strength + risk-managed (volatility) methodology combined into a dynamic sector rotation model designed to beat the S&P 500 momentum index with lower drawdowns.

3. **Dolvin & Foltice (2023)** — "Using the Volatility Index (VIX) as a Trading Indicator," *Journal of Beta Investment Strategies* 14(4), p. 81.
   - PDF: paywalled (pm-research.com complete-issue PDF blocked; AAII article page bot-blocked).
   - Saved: `dolvin_foltice_vix_trading_indicator_2023_notes.md` (rule summary from the published abstract + AAII article 61391 summary, 2026-10-18).
   - Rule: VIX ≤ threshold → 100% SPY; VIX > threshold → 100% 10-yr bonds; thresholds 15–59; 2000–2021; leveraged variants (SSO/UPRO) at low thresholds.

## Downloaded 2026-10-18 — Volatility-management batch (7 papers)

### Full PDFs obtained
- bozovic_vix_managed_portfolios_2024.pdf — Božović (2024) "VIX-Managed Portfolios" (IRFA 95; SSRN 4507634). FMA Turin conference version (6 pp).
- bozovic_vix_managed_abstract.html — SSRN abstract page backup.

### Download-blocked (abstract saved, noted)
- grobys_risk_managed_industry_momentum_2018_abstract.html — Grobys, Ruotsalainen & Äijö (2018) "Risk-Managed Industry Momentum and Momentum Crashes" (QF 18(10)). Publisher PDF access-denied; SSRN delivery requires auth. Implementation follows the paper's stated Barroso–Santa-Clara scaling rule (σ_target=12%) documented in the related working-paper draft.
- schwarz_volmanaged_international_2025_abstract.html — Schwarz (2025) "On the Performance of Volatility-Managed Equity Factors — International and Further Evidence" (JEF 80). ScienceDirect PDF blocked; SSRN abstract saved. Open-access version exists per ORBi (not retrieved).
2026-10-18: zaremba_country_anomaly_momentum_2018.pdf — hrcak.srce.hr bot-blocked; abstract page saved as _abstract.html; key numbers from CXO Advisory summary (top-third Sharpe 0.80-0.99 vs 0.22-0.42, 1995-2015)
2026-10-18: chiao_country_etf_momentum_2024.pdf — digitalcommons.wcupa.edu direct PDF blocked; abstract saved as _ABSTRACT.md
2026-10-18: zaremba_country_selection_2015.pdf — DOI Cloudflare-blocked; abstract+methodology saved as _ABSTRACT.md; NOTE robustness caveat from Zaremba's own later work
2026-10-18: fieberg_cross_country_factor_momentum_2024.pdf — Elsevier blocked; abstract saved; earlier download was mislabeled Bartel/Stöckl 2022

### Download-blocked 2026-10-18 (abstract/summary saved, noted)
- almeida_farias_volscaling_multiasset_2026_abstract.html — Almeida & Farias (2026) "Volatility Scaling in Multi-Asset Portfolios" (SSRN). SSRN abstract ID not retrievable via search; saved QuantSeeker weekly recap documenting the paper's claims (0.75 vs 0.41 calm-regime Sharpe, 2020 V-recovery tradeoff).

### Downloaded 2026-10-19 — modular/ensemble momentum literature hunt
- deep_momentum_networks_lim_zohren_roberts_2019.pdf — Lim, Zohren & Roberts (2019) "Enhancing Time-Series Momentum Strategies Using Deep Neural Networks" (arXiv 1904.04912, 21 pp). Downloaded 2026-10-19 via arXiv direct PDF.

### Download-blocked 2026-10-19 (abstract/summary saved, noted)
- Renshaw, Gu, Candar & Ang (2026) "Diversification All the Way Down: Multifactor Investing Within Factors, Across Factors and Across Time" — no free PDF found (searched 2026-10-19; paper is July 2026, no SSRN abstract ID located). Key facts from Swedroe/Alpha Architect (Oct 16, 2026) summary + alpha-maven recap: IR 1.00 (2004–May 2026) vs enhanced value 0.94 / quality 0.73 / momentum 0.65 / cyclical value −0.20; benchmark STOXX US Universal Index; 1% ex-ante TE target; quarterly rebalance; 5% quarterly one-way turnover cap; Axioma optimizer. Momentum = price trend + idiosyncratic momentum + short interest + hedge fund positioning + analyst revisions + economic-profit momentum; quality = Axioma US5.1 Profit Quality factor. Rejected as data-blocked (proprietary inputs).

### Download-blocked 2026-10-21 (abstract/summary saved, noted)
- Chibane, Dobrynskaya & Ouzan (2026) "Value booms" (JBF 190(C), DOI 10.1016/j.jbankfin.2026.107745) — ScienceDirect full text PAYWALLED; abstract + introduction + Section-4 strategy text retrieved 2026-10-21; claims ledger saved at docs/literature/value_booms_2026/source.md (18.52% vs 5.51%/13.92%/9.59% avg annual returns 1928–2022; switch rule: WML if trailing 2y market return positive else VMG; Sharpe >3× value / +60% momentum).
- Baltussen, Dom, van Vliet & Vidojevic (2026) "Momentum factor investing: Evidence and evolution" (forthcoming JPM, SSRN 5561720) — full text PAYWALLED/SSRN-gated; CFA Institute summary page retrieved 2026-10-21; claims ledger saved at docs/literature/baltussen_riskmom_2026/source.md (RM_MOM: vol scaling at portfolio AND stock levels → ~18% ann, vol ≈ standard momentum, drawdowns cut nearly in half; standard momentum MaxDD −88%; EW_ALL 10-signal composite NOT public).

### Download-blocked 2026-10-21 (abstract/summary saved, noted)
- Tai, Leung & Jimenez (2026) "Dynamic Factor Allocation via Momentum-Based Regime Switching" (SSRN 6224058, posted 6 Mar 2026, 28 pp). SSRN download is LOGIN-GATED: Delivery.cfm/6224058.pdf returns HTTP 302 back to the abstract page for anonymous sessions (confirmed 2026-10-21 with fresh cookie jar; SSRN content API requires an auth token); no mirror copy exists on the open web (StashAway site, ResearchGate, DOI dx.doi.org/10.2139/ssrn.6224058 all resolve to the abstract page only). Abstract + tradingstrategy.ai summary claims saved in the REJECTED.md entry (Sharpe 0.66 vs 0.59 EW, 13.0% vs 11.3% ann, 1998–2025, 78.6% calendar-year hit rate, ~3x/yr turnover, z-score Bull/Bear regime ID t=1.98 p=0.047, Size/Growth p<0.01, Black-Litterman integration, ETF backtest).

### Committed 2026-10-22 — saved by the Oct 19–21 sweeps, previously unlogged here
- 2511.08571v1.pdf — Singha et al. (2025), forecast-to-fill gold (arXiv:2511.08571).
- 2607.27461v1.pdf / halperin2026_three_matrices.pdf — Halperin (2026) OMD portfolio paper (arXiv:2607.27461); the same PDF saved under two names.
- bsic_tsmom_macro_regime_2025.pdf (+ .txt) — BSIC x BAINSA TSMOM macro-regime report (Dec 2025).
- gayed_vix_sectors_2026_revised.pdf — Gayed (2026) VIX sector rotation, revised paper (SSRN 3718824).
- noguer-alonso-HPO-2026.pdf — Noguer-Alonso (2026), HPO.
- smart-predict-then-optimize-2026.pdf / spo_predict_then_optimize_2026/paper-page.pdf — predict-then-optimize (SPO) paper; the same PDF saved under two names.
- upsa_nber_w32004.pdf (+ .txt) — Kelly et al., NBER WP 32004.
- wen_feng_winners_glide_2026.pdf — Wen & Feng (2026), winners-glide momentum.
- schwarz_volmanaged_international_2025.pdf — Schwarz (2025); the actual PDF, superseding the 2026-10-18 "abstract only / open-access version not retrieved" note above.
- Source folders saved by the same sweeps (each with source.md): brandolini_colucci_risktaa_2011/, cirulli_hierarchical_momentum_2024/, gong_muller_etf_predictability_2026/, reno_pure_momentum_2026/, spo_predict_then_optimize_2026/, zarattini_trend_following_stocks_2025/, and web/{bestfolio-defensive-rotation-ballast, btcregime-quantconnect, ko_wang_yang_smad_2025, resolve-gem-ensemble, rosaa-optimalportfolios, tradequantix-minimom}/.

### Download-blocked 2026-10-22 (abstract saved, noted)
- Bali, Cakici & Whitelaw (2011) "Maxing out: Stocks as lotteries and the cross-section of expected returns" (JFE 99(2), 427-446; DOI 10.1016/j.jfineco.2010.08.014) — ScienceDirect full text PAYWALLED; no open PDF found 2026-10-22 (RePEc lists publisher-only access; StudyLib copy is sign-in gated). Abstract (verbatim, RePEc) saved in docs/literature/web/quantconnect-maxvix/source.md — the QuantConnect Research #20886 build that overlays it (VIX leverage scaling) is fully documented there (source.md + page-copy.md + paper-page.pdf). Paper claims: low-minus-high MAX decile raw and risk-adjusted spreads exceed 1%/mo (Jul 1962–Dec 2005, CRSP), robust to size/value/momentum/reversal/liquidity/skewness controls.

### Download-blocked 2026-10-22 (post + abstract saved, paper PDF not obtained)
- Kodithyala & Rebonato (2026) "Can one volatility-manage fixed-income portfolios?" (SSRN 7526798; Date Written: September 23, 2026) — PDF NOT downloaded: anonymous Delivery.cfm returns a JavaScript challenge page (not a PDF). Abstract page RETRIEVED 2026-10-22 and saved as docs/literature/kodithyala_rebonato_2026_abstract.html (Moreira & Muir 2017 vol-managed construction extended to US Treasuries; positive alpha; Sharpe significantly higher than buy-and-hold for every maturity; low leverage; strictly no-peek-ahead; survives conservative costs). CORRECTION to this entry as first committed: it originally claimed the abstract page served a different paper's abstract — that reading came from a /tmp scratch-file collision with a concurrent agent's SSRN fetch (Liu 2026 FX momentum), not from SSRN; the genuine abstract page was retrieved consistently on re-fetch. Semantic Scholar has no record for SSRN:7526798. Paper facts (MOVE + constant-maturity Treasuries, Apr 1988–May 2026; ΔMOVE negatively predicts next-day Treasury returns, strongest for large changes, weaker at the long end) are as reported/quoted in the QuantSeeker post saved at docs/literature/web/quantseeker-vxtlt-overlay/ (source.md + page-text.md). For research/sandbox/sandbox_strategy_vxtlt_overlay.py.

### Download-blocked 2026-10-22 (abstract saved, noted) — Liu FX momentum
- Liu, Yi (2026) "How to Maximize Momentum Returns in Foreign Exchange Markets?" (J. Int. Money & Finance 164(C), 103566; DOI 10.1016/j.jimonfin.2026.103566; PII S0261560626000513) — full text NOT obtained 2026-10-22: ScienceDirect paywalled + HTTP 403/Cloudflare to programmatic fetch, Elsevier API Cloudflare-blocked, RePEc publisher-only/restricted; the sole green-OA version per OpenAlex/Unpaywall/Semantic Scholar is the SSRN working paper 5321067 (45 pp, posted 26 Jun 2025), whose abstract page was captured (saved as docs/literature/liu_maximize_fx_momentum_2026_abstract.html) but whose Delivery.cfm PDF stalls at 0 bytes >180s anonymously (302 to abstract on bare HEAD; deliverypdf empty reply — the repo's known SSRN anonymous-delivery pattern; needs a logged-in/manual download). No mirror, author-page, university-repository or search-indexed full text found. GATE FAILED, no build (grid + headline numbers are full-text-only): both abstracts verbatim (they DISAGREE on the recession claim — SSRN: inconsistent/no improvement; published: consistent/robust improvement), full access-attempt ledger and the exact missing-items checklist saved at docs/literature/liu_maximize_fx_momentum_2026/source.md. Rule as far as accessible: 42 currencies, 6-month momentum, double sort by skewness or by kurtosis (volatility second sorts fail in-paper).
- Fan, Kearney, Li & Liu (2026) "Rethinking Currency Factors: The Case for Mean-Variance Optimisation" (J. Int. Money & Finance 167, 103636; SSRN 5240833) — full text OPEN via the University of Hull repository (hull-repository.worktribe.com/index.php/OutputFile/5720039) but the PDF returned HTTP 403 to programmatic fetch on 2026-10-22 (bot wall); specification + Table 1 / Figure 1 numbers extracted verbatim from the search-indexed full text; claims ledger + SSRN abstract saved at docs/literature/fan_kearney_currency_mv_2026/source.md. Retry the PDF download opportunistically.

### Download-blocked 2026-10-22 (abstract saved, noted) — CGH market states
- Cooper, Gutierrez & Hameed (2004) "Market States and Momentum" (Journal of Finance 59(3), 1345-1365; DOI 10.1111/j.1540-6261.2004.00665.x) — JF version PAYWALLED; academia.edu hosts a full-text copy (academia.edu/10521566) but serves a login wall to programmatic fetch (HTML returned, no PDF) on 2026-10-22. Published abstract retrieved verbatim from the academia.edu record and saved with the access note at docs/literature/cooper_gutierrez_hameed_2004/source.md. Headline: mean monthly momentum profit +0.93% after UP states vs −0.37% after DOWN states (1929–1995, 36-month market-state definition). Built as labeled factor-level form in research/sandbox/sandbox_strategy_cghstates.py (deep hunt, backward citation lane — cited by Sepp 2026).
- Ahn, Black, Huang, Lord, Rizova & Saito (2026) "Profit Growth and Expected Stock Returns" (Dimensional Fund Advisors; SSRN 7549838, 44 pp, posted 2 Oct 2026, rev. 9 Oct 2026) — full text NOT obtained 2026-10-23: SSRN Delivery.cfm returned HTML (login/paywall gate), not a PDF. Abstract verbatim + signal definition (YoY change in quarterly operating profits scaled by book equity; US Jul 1974–Dec 2024, intl Jan 2005–Dec 2024; strongest in small caps) saved at docs/literature/ahn_profit_growth_2026/source.md. Headline portfolio numbers are full-text-only — candidate held as PROVISIONAL pending a logged-in/manual download.
- Moskowitz, Sabbatucci, Tamoni & Uhl (2025) "Nonlinear Time Series Momentum" (AFA 2027 program; version 17 Dec 2025) — PDF SAVED 2026-10-23 from Lancaster FoFI 2026 mirror (wp.lancs.ac.uk/fofi2026/files/2026/03/FoFI-2026-056-Bjorn-Uhl.pdf) as docs/literature/moskowitz_sabbatucci_tamoni_uhl_nonlinear_tsmom_2025.pdf, %PDF header verified (489,896 bytes).
- Arnott, Brightman, Harvey, Nguyen & Shakernia (2026) "Fundamental Growth" (Financial Analysts Journal 82(2), 46–68; DOI 10.1080/0015198X.2026.2627219; open access CC BY-NC-ND) — PDF SAVED 2026-10-23 from Duke (people.duke.edu/~charvey/Research/Published_Papers/P179_Fundamental_growth.pdf) as docs/literature/arnott_brightman_harvey_nguyen_shakernia_fundamental_growth_2026.pdf, %PDF header verified (1,703,947 bytes).

## Staged 2026-11-28 — SSRN 5511318 and 7681385

The two PDFs are present in `docs/literature/` under canonical names:

- `ssrn-5511318.pdf` — Han, Liu, Xu & Zhou, “Sharpe Ratio Timing with Stop Loss and Reentry.”
  Git blob SHA: `eb9ef90f75a08729a47003d1cacb57e6466ab4bb`.
- `ssrn-7681385.pdf` — Feng, Huang & Li, “Momentum Timing and Leverage: Crash Signals, Exposure Caps, and Portfolio Performance.”
  Git blob SHA: `04f2d1b374f9213181ed47a68395b58e3c1ffc55`.

The filenames with the ` (1)` suffix were duplicate browser-download names; these canonical files have matching Git blob hashes and the suffix-free names are the indexed repository copies. This entry records repository presence only; it does not claim that the papers' equations have been extracted or that implementations are validated.

### Saved 2026-11-25 (supplied by Maulin)
- Klein, David (2011) "Credit-Informed Tactical Asset Allocation" (Capital Context; SSRN 2047514; Date Written: June 1, 2011; 13 pp) — PDF SAVED 2026-11-25 from the copy supplied by Maulin as docs/literature/SSRN-id2047514.pdf, %PDF header verified (1,132,102 bytes). Russell 2000 / BAML HY/B power model switching stocks vs short-term Treasuries; May 1997–May 2011 backtest $100 → $800+ vs ~$270 buy-and-hold; 65% upside / 21% downside capture. Note: the paper's Table 3 (same signal on other indices) is image-only in the PDF and its values are unrecoverable from the text layer.
