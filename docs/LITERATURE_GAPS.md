# Literature Gaps — backfill review (2026-10-15 PT)

Per AGENT_PROCEDURES §3.3 Step 5, every strategy should have its source in `docs/literature/`.
This report inventories all 517 `strategy_*.py` files against their docstring SOURCE section and
`data/paper_algorithm_map.csv`, and records what was obtained on branch `literature-backfill`.

**Method.** A strategy counts as *present* if its SOURCE text, paper-map rows or header name a local PDF, an
SSRN/arXiv/NBER id that matches a local filename, or a title that fuzzy-matches the first page of a local PDF.
Matching is heuristic: a few rows may be false negatives (three were caught by hand and are listed below).
Only legal sources were used (arXiv, NBER, university repositories, MPRA, MDPI open access, author/firm sites).
SSRN blocks automated download, so SSRN papers are listed as "not obtained" — they're free with a browser login.

## Summary

| Status | Strategies |
|---|---|
| Literature present before this branch | 133 |
| Missing before this branch | 384 |
| Obtained now (papers) | 19 |
| Web-archived now (official firm PDFs) | 5 |
| Paywalled / SSRN-blocked, not obtained | 72 |
| Open access, download failed — retry by hand | 10 |
| Web source (blog/BestFolio/Allocate Smartly/PortfolioDB), not archived | 172 |
| Unidentified source | 106 |

No strategy files and no paper-map rows were edited: `paper_algorithm_map.csv` has no local-PDF/path column
(columns: file … source_url …), so nothing applies there. Row count unchanged (1019 data rows).

## Repository hygiene findings

1. **`docs/literature/ssrn-2129475.pdf` is the wrong paper.** It's a political-science article ("Kenya's political
   'transition'…"), not Faber's *Global Value: Building Trading Models with the 10-Year CAPE* (SSRN 2129475) that
   `strategy_capevalue.py` / `strategy_intlvalue.py` cite. Replace with the correct SSRN download.
2. **Root `ssrn-5199701.pdf`** (Calluzzo, Moneta & Topaloglu, *Momentum at Long Holding Periods*) is byte-identical
   to `docs/literature/ssrn-5199701.pdf`. Suggest `git rm ssrn-5199701.pdf` at the root (left in place here).
3. **`research/volume_papers/`** holds `lee-swaminathan-2000.pdf` and `llorente-michaely-saar-wang-2002-volume-return.pdf`
   outside `docs/literature/`; suggest moving them (Lee–Swaminathan duplicates `LeSw00.pdf` in content).
4. **Duplicates in `docs/literature/`:** `main.pdf` and `1-s2.0-S0304405X16301490-main.pdf` (both Daniel & Moskowitz 2016);
   `Merton_69.pdf` and `merton1969.pdf`; `2402.05272v2.pdf`, `arxiv-2402_05272_strategy_shu_jump.pdf` and
   `Downside Risk Reduction Using Regime-Switching Signals_ A Statistical Jump Model Approach.pdf` (Shu, Yu & Mulvey);
   `13_HAA.pdf` vs `ssrn-*`/BestFolio copies. Keep one, named per convention.
5. **Names not following `author_year_shorttitle.pdf`:** most existing files (`ssrn-NNNN.pdf`, `main.pdf`, `ATT.pdf`,
   `DMR121203R.pdf`, files with spaces). A rename pass plus updating LITERATURE.md/SOURCE references is suggested.
6. **PDFs no strategy references** (research context or unused): ATT.pdf, Cavicchioli 2026, DMR121203R, Dangl & Halling,
   Dejavol_prepub, LeSw00, Liu (Li & Liu optimal momentum), Stylized facts HMM, arxiv-2501_07135 (not implemented),
   bertrand-prigent-2021, city-18733 Sarwar, cross-section vs time-series pricing, frazzini-pedersen 2010 draft,
   jrfm-15-00230, markov-switching GARCH, risks-14-00084, ssrn-3406068, ssrn-3887512, ssrn-4801115, ssrn-4955388,
   ssrn-7379989, 1609.07363v2, 2406.09578v2, and priority/ archives for PAA, VAA-Balanced, Virag MBB, HAA, UIS
   (their strategy SOURCE lines don't name the archive — add the Local PDF line).

## Suggested docstring convention

Add one line to each SOURCE block so the link is machine-checkable:

```
  - Local PDF: docs/literature/<file>.pdf   (or: none — paywalled / web source / unidentified; checked YYYY-MM-DD)
```

## Per-strategy gaps and suggested SOURCE edits

| Strategy | Status | Source | URL / id | Local PDF |
|---|---|---|---|---|
| `strategy_barbelltrend.py` | obtained | Etienne, Ohana, Benhamou et al. (2025), Revisiting the Structure of Trend Premia | https://arxiv.org/abs/2510.23150 | etienne_2025_structure_of_trend_premia.pdf |
| `strategy_blitzvv.py` | obtained | Blitz & van Vliet (2008), Global Tactical Cross-Asset Allocation (ERIM ERS-2008-033) | https://repub.eur.nl/pub/12598/ | blitz_2008_global_tactical_cross_asset.pdf |
| `strategy_buffetteffect.py` | obtained | Smolinski & Saridevi (2026), The Buffett Effect | https://arxiv.org/abs/2610.17231 | smolinski_2026_buffett_effect.pdf |
| `strategy_bulla_ms.py` | obtained | Bulla, Mergner, Bulla, Sesboüé & Chesneau (2010), Markov-switching Asset Allocation: Do Profitable Strategies Exist? (MPRA 21154) | https://mpra.ub.uni-muenchen.de/21154/ | bulla_2010_markov_switching_asset_allocation.pdf |
| `strategy_flexshort.py` | obtained | Fahlenbrach, Rageth & Stulz (2020), How Valuable Is Financial Flexibility When Revenue Stops? (NBER w27106) | https://www.nber.org/papers/w27106 | fahlenbrach_2020_financial_flexibility_covid.pdf |
| `strategy_lmms.py` | obtained | Estrada (2026), The Lazy Man's Momentum Strategy | https://blog.iese.edu/jestrada/files/2026/02/LMMS.pdf | estrada_2026_lazy_mans_momentum.pdf |
| `strategy_mediansector.py` | obtained | JRFM 19(2):70 (2026), Sector Rotation Strategies in the TSX 60 | https://www.mdpi.com/1911-8074/19/2/70 | mdpi_2026_tsx60_sector_rotation.pdf |
| `strategy_networkmom.py` | obtained | Pu, Roberts, Dong & Zohren (2023), Network Momentum across Asset Classes | https://arxiv.org/abs/2308.11294 | pu_2023_network_momentum_asset_classes.pdf |
| `strategy_olps_meta.py` | obtained | Li & Hoi (2013/2014), Online Portfolio Selection: A Survey | https://arxiv.org/abs/1212.2129 | li_2013_online_portfolio_selection_survey.pdf |
| `strategy_olps_modern2.py` | obtained | Mhammedi & Rakhlin (2022), Damped Online Newton Step for Portfolio Selection | https://arxiv.org/abs/2202.07574 | mhammedi_2022_damped_online_newton_step.pdf |
| `strategy_olps_pattern.py` | obtained | Li & Hoi (2013/2014), Online Portfolio Selection: A Survey | https://arxiv.org/abs/1212.2129 | li_2013_online_portfolio_selection_survey.pdf |
| `strategy_olps_recent2.py` | obtained | Lin et al. (2024), Generalized Exponentiated Gradient algorithms (cites Guan & An LOAD) | https://arxiv.org/abs/2406.00655 | lin_2024_generalized_exponentiated_gradient.pdf |
| `strategy_olps_relp.py` | obtained | Tsang, Sit & Wong (2022), Adaptive Robust Online Portfolio Selection | https://arxiv.org/abs/2206.01064 | tsang_2022_adaptive_robust_olps.pdf |
| `strategy_physmom.py` | obtained | Tripurana et al. (2023), Physical Momentum in the Indian Stock Market | https://arxiv.org/abs/2302.13245 | tripurana_2023_physical_momentum_india.pdf |
| `strategy_profitability.py` | obtained | Novy-Marx & Medhat (2025), Profitability Retrospective: What Have We Learned? (NBER w33601) | https://www.nber.org/papers/w33601 | novymarx_2025_profitability_retrospective.pdf |
| `strategy_racontrarian.py` | obtained | Arnott, Beck & Kalesnik (2016), Timing "Smart Beta" Strategies? Of Course! (Research Affiliates) | https://media-stg.researchaffiliates.com/541_timing_smart_beta_1bff61ee4d.pdf | arnott_2016_timing_smart_beta.pdf |
| `strategy_sector_salotra.py` | obtained | Salotra & Pinsky (2026), Do RL Agents Improve Commodity Sector Rotation? (Risks 14:188) | https://www.mdpi.com/2227-9091/14/8/188 | salotra_2026_rl_commodity_sector_rotation.pdf |
| `strategy_sepplucic.py` | obtained | Sepp & Lucic (2026), The Science and Practice of Trend-Following Systems | https://arxiv.org/abs/2607.19497 | sepp_2026_trend_following_systems.pdf |
| `strategy_taamacro25.py` | obtained | Oliveira et al. (2025), Tactical Asset Allocation with Macroeconomic Regime Detection | https://arxiv.org/abs/2503.11499 | oliveira_2025_taa_macro_regime_detection.pdf |
| `strategy_cjtu_downside.py` | open access but download failed/timed out — retry manually | Chen, J. | http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf | — |
| `strategy_cvar_dynamic.py` | open access but download failed/timed out — retry manually | V.C., P.W. & T.K. (2025), "Robustness of CVaR-Minimizing | https://www.mdpi.com/1911-8074/19/9/733 ;https://www.mdpi.com/1911-8074/19/9/733 | — |
| `strategy_huatai_sync.py` | open access but download failed/timed out — retry manually | Lin, X. | https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f0 | — |
| `strategy_lethalcombo.py` | open access but download failed/timed out — retry manually | Fama & French (2015, JFE); Fama (2016) "Choosing | choosing-factors.pdf (given); DHS via journal. https://faculty.chicagobooth.edu/-/media/faculty/eugene-fama/teaching/private/readings/choosing-factors.pdf;n/a ( | — |
| `strategy_olps_extended.py` | open access but download failed/timed out — retry manually | Bin Li, Steven C. H. Hoi, Vivekanand Gopalkrishnan 2011 CORN: Correlation-driven Nonparametric Learning Approach for Portfolio Selection | https://doi.org/10.1145/1961189.1961193;https://storage.googleapis.com/lacuna-pdfs-lunar-airport-385023/pdfs/2f/38/2f38f0ae3e0ce3d93565a664d7c1e16d699a803842b57 | — |
| `strategy_olps_finol.py` | open access but download failed/timed out — retry manually | Y. Singer 1997 Switching Portfolios | Computational Economics 50(1):141-159;IEEE Trans. Neural Networks and Learning Systems; ref code https://github.com/laizhr/ppt;Int'l Journal of Neural Systems;  | — |
| `strategy_portfolioinsurance.py` | open access but download failed/timed out — retry manually | Black & Perold / MDPI 2023 (1992), "Theory of CPPI / MDPI Risks 11(6):105" | https://www.mdpi.com/2227-9091/11/6/105 https://www.mdpi.com/2227-9091/11/6/105 | — |
| `strategy_riskconscious.py` | open access but download failed/timed out — retry manually | Sharifa Dafer Alqarni, Mehdi Mrad, Munevver Mine Subasi 2026 Risk-Conscious and Investor-Centric Stock Portfolio Optimization Models | https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf | — |
| `strategy_syyshort.py` | open access but download failed/timed out — retry manually | Stambaugh, Yu & Yuan 2015 Arbitrage Asymmetry and the Idiosyncratic Volatility Puzzle | https://tevgeniou.github.io/EquityRiskFactors/bibliography/ https://tevgeniou.github.io/EquityRiskFactors/bibliography/IdiosyncraticVolatilityFactor.pdf | — |
| `strategy_treasurymedian.py` | open access but download failed/timed out — retry manually | Malhotra, Puppala & Pinsky, "Duration Rotation in U.S. | https://www.mdpi.com/2674-1032/5/2/29 https://www.mdpi.com/2674-1032/5/2/29 | — |
| `strategy_2ytrend.py` | web source, not archived (record URL + access date) | Quantpedia 2026 2-Year Note Futures Trend from FOMC Cycles | https://quantpedia.com/ | — |
| `strategy_aahide.py` | web source, not archived (record URL + access date) | Alpha Architect (Empirical Finance LLC), "Alpha Architect | https://www.mutualfunds.com/etfs/hide-alpha-architect-high-inflation-and-deflation-etf/ https://alphaarchitect.com/hide/ | — |
| `strategy_aapl_earnings.py` | web source, not archived (record URL + access date) | Practitioner synthesis — StockEarnings.com Ride-the-Wave rules applied | https://stocksearning.com/stocks/AAPL/stock-chart https://stocksearning.com/stocks/AAPL/stock-chart | — |
| `strategy_aca_daily.py` | web source, not archived (record URL + access date) | Stoken / BestFolio (2026), "Stoken's ACA Daily (BestFolio card)" | https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca | — |
| `strategy_aca_goldsleeve.py` | web source, not archived (record URL + access date) | Stoken / BestFolio (variant of Stoken 2012 ACA) (2026), "ACA Gold Sleeve (BestFolio card)" | https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca | — |
| `strategy_aca_reitsleeve.py` | web source, not archived (record URL + access date) | Stoken / BestFolio (variant of Stoken 2012 ACA) (2026), "ACA REIT Sleeve (BestFolio card)" | https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca | — |
| `strategy_aca_stockssleeve.py` | web source, not archived (record URL + access date) | Stoken / BestFolio (variant of Stoken 2012 ACA) (2026), "ACA Stocks Sleeve (BestFolio card)" | https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca | — |
| `strategy_acquirers_multiple.py` | web source, not archived (record URL + access date) | Carlisle, T.E. 2014 Deep Value (book) | https://finbox.com/blog/what-is-the-acquirers-multiple-review-performance-backtest/ | — |
| `strategy_ahlspeed.py` | web source, not archived (record URL + access date) | Man AHL, "The Need for Speed in Trend-Following Strategies" | https://www.man.com/maninstitutional (Man Institute research https://www.man.com/maninstitute/need-for-speed | — |
| `strategy_allweather.py` | web source, not archived (record URL + access date) | Ray Dalio / Bridgewater Associates (2014), "Risk-parity retail implementation (via Robbins Money: Master the Game; Faber Global Asset Allocation)" | https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio | — |
| `strategy_antonacci_parity.py` | web source, not archived (record URL + access date) | Gary Antonacci, Dual Momentum Investing (2014), Appendix B — | https://www.turingtrader.com/portfolios/antonacci-dual-momentum/ https://www.turingtrader.com/portfolios/antonacci-dual-momentum/ | — |
| `strategy_atrtiming.py` | web source, not archived (record URL + access date) | TradeIntel (Substack), "ATR backtests on SPY and QQQ | https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth | — |
| `strategy_awea.py` | web source, not archived (record URL + access date) | u/Separate-Ad-9633 (r/LETFs) (2026), "AWEA — All Weather Experimental Adventure (BestFolio card)" | https://bestfolio.app/strategies/awea https://bestfolio.app/strategies/awea | — |
| `strategy_awesome.py` | web source, not archived (record URL + access date) | je-suis-tm/quant-trading, "Awesome Oscillator | https://github.com/je-suis-tm/quant-trading | — |
| `strategy_benfelixtiming.py` | web source, not archived (record URL + access date) | Ben Felix (PWL Capital) (2025), "Ben Felix Model Portfolio (factor framework); timing overlay via PortfolioDB" | https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing | — |
| `strategy_bfsector.py` | web source, not archived (record URL + access date) | Both/BestFolio (2026), "GTAA and sector rotation use the same filter" | https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice | — |
| `strategy_bollinger.py` | web source, not archived (record URL + access date) | je-suis-tm/quant-trading, "Bollinger Bands Pattern | https://github.com/je-suis-tm/quant-trading | — |
| `strategy_bondui1.py` | web source, not archived (record URL + access date) | Paul Novell, investingforaliving.us — "Enhancing Returns | investingforaliving.us (see CITATIONS in header) https://investingforaliving.us/2019/07/18/enhancing-returns-of-taa-bond-strategies/;https://investingforaliving | — |
| `strategy_capitalmind_chase.py` | web source, not archived (record URL + access date) | Deepak Shenoy / Capitalmind (India) 2021-2023 Capitalmind Chase — Nifty index trend-following | https://www.capitalmind.in/podcasts/podcast-31-how-trend-following-can-make-buy-and-hold-better | — |
| `strategy_carlsonadapt6040.py` | web source, not archived (record URL + access date) | Tom Carlson 2025 Tom Carlson's Adaptive 60/40 Portfolio: Momentum-based Selection of Stock Diversifiers | https://portfoliooptimizer.io/blog/tom-carlson-adaptive-60-40-portfolio-momentum-based-selection-of-stock-diversifiers/ https://portfoliooptimizer.io/blog/tom-c | — |
| `strategy_cashtranche.py` | web source, not archived (record URL + access date) | valuecodes/market-simulation-lab (MIT) 2026 Portfolio Research Lab — tactical cash deployment | https://github.com/valuecodes/market-simulation-lab | — |
| `strategy_catbrake.py` | web source, not archived (record URL + access date) | BestFolio (2026), "A simple safety brake for leveraged portfolios" | https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios | — |
| `strategy_cboe_optidx.py` | web source, not archived (record URL + access date) | CBOE (index methodologies) + Keller & Keuning (2023) HAA-Simple | https://www.cboe.com | — |
| `strategy_chimeric.py` | web source, not archived (record URL + access date) | u/Separate-Ad-9633 (r/LETFs); structure: Keller & Keuning 2023; ranking: Vitral Advisors (2026), "Chimeric Asset Allocation (BestFolio card)" | https://bestfolio.app/strategies/chimeric-asset-allocation https://bestfolio.app/strategies/chimeric-asset-allocation | — |
| `strategy_commdualmom.py` | web source, not archived (record URL + access date) | Quantpedia (2026), "Dual vs. Single Momentum in Commodities: | https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filtering/ https://quantpedia.com/dual-vs-s | — |
| `strategy_compositemomentum.py` | web source, not archived (record URL + access date) | BestFolio Research (2024), "Composite Momentum (BestFolio card)" | https://bestfolio.app/strategies/composite-momentum https://bestfolio.app/strategies/composite-momentum | — |
| `strategy_conover.py` | web source, not archived (record URL + access date) | Conover et al (2008), "Sector Rotation and Monetary Conditions (JoI)" | https://paperswithbacktest.com/api/paper/sector-rotation-and-monetary-conditions/pdf https://paperswithbacktest.com/api/paper/sector-rotation-and-monetary-condi | — |
| `strategy_correlation.py` | web source, not archived (record URL + access date) | Varadi, Kapler & Bee (2012), "The Minimum Correlation | https://cssanalytics.wordpress.com/;https://daaport.com/strategy-varadi-min-correlation?lang=en;https://www.thierry-roncalli.com/;https://www.tobam.fr/ | — |
| `strategy_cpiaccel.py` | web source, not archived (record URL + access date) | Quantpedia, "Using Inflation Data for Systematic Gold and | https://quantpedia.com/using-inflation-data-for-systematic-gold-and-treasury-investment-strategies/ https://quantpedia.com/ | — |
| `strategy_crisisalpha.py` | web source, not archived (record URL + access date) | Aleksandr Melnyk, "Crisis-Proof Alpha Portfolio" | paperswithbacktest.com (2025-05-05) | — |
| `strategy_defensiverotation.py` | web source, not archived (record URL + access date) | BestFolio Research (2026), "Defensive Rotation (BestFolio card)" | https://bestfolio.app/strategies/defensive-rotation https://bestfolio.app/blog/ballast-sleeves-tactical-portfolio;https://bestfolio.app/strategies/defensive-rot | — |
| `strategy_desert.py` | web source, not archived (record URL + access date) | (practitioner portfolio; PortfolioDB) (n/a), "Static 30/60/10 risk-parity-inspired" | https://www.portfoliodb.com/portfolios/desert-portfolio https://www.portfoliodb.com/portfolios/desert-portfolio | — |
| `strategy_dga.py` | web source, not archived (record URL + access date) | Paul Choi (2023), "Dividend & Growth Allocation" | AllocateSmartly AllocateSmartly | — |
| `strategy_dmdualroc.py` | web source, not archived (record URL + access date) | Quantpedia article #6080, "Active Dual Momentum GTAA" | https://quantpedia.com (article id 6080; rules reproduced from https://quantpedia.com/active-dual-momentum-gtaa-strategy/ | — |
| `strategy_dms_triad.py` | web source, not archived (record URL + access date) | Randy Harris / Dual Momentum Systems, "Triad" (via | https://bestfolio.app/strategies/dms-triad https://bestfolio.app/strategies/dms-triad;— | — |
| `strategy_dmsbamboo.py` | web source, not archived (record URL + access date) | Randy Harris / Dual Momentum Systems, "Bamboo" (via | https://bestfolio.app/strategies/dms-bamboo https://bestfolio.app/strategies/dms-bamboo;https://bestfolio.app/strategies/dms-bamboo?variant=dms-bamboo-plus;http | — |
| `strategy_dmsblends.py` | web source, not archived (record URL + access date) | Dual Momentum Systems (2026), "DMS Permanent Portfolio" | https://dualmomentumsystems.com/strategies/permanent-portfolio-dms https://dualmomentumsystems.com/strategies/lowkey;https://dualmomentumsystems.com/strategies/ | — |
| `strategy_dmscarrier.py` | web source, not archived (record URL + access date) | Dual Momentum Systems (2026), "DMS Carrier" | https://dualmomentumsystems.com/strategies/carrier https://dualmomentumsystems.com/strategies/carrier | — |
| `strategy_dmscatalyst.py` | web source, not archived (record URL + access date) | Randy Harris / Dual Momentum Systems (2026), "Catalyst: Macro Regime ETF Strategy" | https://dualmomentumsystems.com/strategies/catalyst https://dualmomentumsystems.com/strategies/catalyst | — |
| `strategy_dmsglobalnav.py` | web source, not archived (record URL + access date) | Randy Harris / Dual Momentum Systems (2026), "Global Navigator: Dual Momentum ETF Strategy" | https://dualmomentumsystems.com/strategies/global-navigator https://dualmomentumsystems.com/strategies/global-navigator | — |
| `strategy_dmsltgain.py` | web source, not archived (record URL + access date) | Dual Momentum Systems (Randy Harris) — "LT Gain 200", | https://dualmomentumsystems.com/strategies/lt-gain-200;https://dualmomentumsystems.com/strategies/lt-gain-300 | — |
| `strategy_dmstriadplusplus.py` | web source, not archived (record URL + access date) | Dual Momentum Systems (Randy Harris) — "Triad" page | https://dualmomentumsystems.com/blog/2022-05-07-tdl-and-the-triad-trio;https://dualmomentumsystems.com/strategies/triad/ | — |
| `strategy_dualgate.py` | web source, not archived (record URL + access date) | u/HBCTIA (r/TQQQ) (—), "TQQQ/TLT Dual-Gate (BestFolio card)" | https://bestfolio.app/strategies/tqqq-tlt-dual-gate https://bestfolio.app/strategies/tqqq-tlt-dual-gate | — |
| `strategy_dualthrust.py` | web source, not archived (record URL + access date) | Michael Chalek | https://steemit.com/fmz/@fmz.com/implementation-of-dual-thrust-trading-algorithm-by-using-mylanguage-on-fmz-quant-platform | — |
| `strategy_dynamicmacro.py` | web source, not archived (record URL + access date) | Bill Sadek / BestFolio (2026), "Dynamic Macro Allocation (BestFolio card — rules NOT public)" | https://bestfolio.app/strategies/dynamic-macro-allocation https://bestfolio.app/strategies/dynamic-macro-allocation | — |
| `strategy_econmoat.py` | web source, not archived (record URL + access date) | S&P Dow Jones Indices 2024 S&P 500 Economic Moat Index | https://www.spglobal.com/spdji/ | — |
| `strategy_efaspyspread.py` | web source, not archived (record URL + access date) | Quantpedia 2026 EFA-SPY Spread Momentum | https://quantpedia.com/ | — |
| `strategy_efficiente.py` | web source, not archived (record URL + access date) | J.P. Morgan Efficiente Index strategy guide (SEC | https://allocatesmartly.com/testing-efficiente-index/ | — |
| `strategy_electiondrift.py` | web source, not archived (record URL + access date) | Dujava 2026 Multi-Asset Drift Around U.S. Elections | https://quantpedia.com/trading-the-multi-asset-drift-around-u-s-elections/ https://quantpedia.com/ | — |
| `strategy_emus_spread.py` | web source, not archived (record URL + access date) | Quantpedia research article, 2026. | Quantpedia research article (2026) | — |
| `strategy_equity_pct.py` | web source, not archived (record URL + access date) | Solow, Kitces & Locatelli (2011), "Improving Risk-Adjusted Returns Using Market-Valuation-Based TAA" | https://www.financialplanningassociation.org/ https://www.financialplanningassociation.org/;https://www.institutionalinvestor.com/article/2bsveqbi3jymvik6quz9c/ | — |
| `strategy_equitymanagedfutures.py` | web source, not archived (record URL + access date) | BestFolio Research (2026), "Equity + Managed Futures (BestFolio card)" | https://bestfolio.app/strategies/equity-managed-futures https://bestfolio.app/strategies/equity-managed-futures | — |
| `strategy_ern12.py` | web source, not archived (record URL + access date) | Early Retirement Now, "SWR Series Part 63: Momentum / | https://earlyretirementnow.com/2025/11/12/momentum-trend-following-swr-series-part-63/; https://github.com/wae505/momentum | — |
| `strategy_eydynamic.py` | web source, not archived (record URL + access date) | White & Haghani (Elm Wealth) (2024), "Excess Earnings Yield Dynamic (via AllocateSmartly)" | https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/ https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/ | — |
| `strategy_fcfaristocrats.py` | web source, not archived (record URL + access date) | S&P Dow Jones Indices 2024 S&P Quality FCF Aristocrats Index | https://www.spglobal.com/spdji/ | — |
| `strategy_feargreed.py` | web source, not archived (record URL + access date) | backtest (Substack) 2026 CNN Fear and Greed Index Strategy: Reddit Backtest Revisited | https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit | — |
| `strategy_fidcycle.py` | web source, not archived (record URL + access date) | Fidelity Investments 2025 Business Cycle Approach to Sector Investing | https://institutional.fidelity.com | — |
| `strategy_freefincal_dmma.py` | web source, not archived (record URL + access date) | freefincal (M. Pattabiraman, Indian quant/personal-finance | https://freefincal.com/this-buy-high-sell-low-market-timing-strategy-surprisingly-works/ | — |
| `strategy_fxxsmr.py` | web source, not archived (record URL + access date) | Quantpedia 2024 How to Build Mean Reversion Strategies in Currencies | https://quantpedia.com/how-to-build-mean-reversion-strategies-in-currencies/ https://quantpedia.com/ | — |
| `strategy_gayedlrs.py` | web source, not archived (record URL + access date) | Michael A. Gayed & Charlie Bilello 2016 Leverage for the Long Run | Paper PDF in repo; https://github.com/whiplash9102/Long-run-signal-LRS-strategy | — |
| `strategy_gem_em.py` | web source, not archived (record URL + access date) | Gary Antonacci (framework); PortfolioDB practitioner variant (2014), "Dual Momentum Investing; PortfolioDB variant splits EM out" | https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum | — |
| `strategy_gemvolcap.py` | web source, not archived (record URL + access date) | donjuanbonbon/dual-momentum-bot (Antonacci dual momentum core) 2026 Dual Momentum Bot with vol cap and put hedge | https://github.com/donjuanbonbon/dual-momentum-bot | — |
| `strategy_ggce.py` | web source, not archived (record URL + access date) | Grzegorz Link, "Momentum Enhanced" | https://grzegorz.link/momentum-enhanced | — |
| `strategy_goldbtc_dualmom.py` | web source, not archived (record URL + access date) | Radovan Vojtko & Cyril Dujava (Quantpedia), "Dual Momentum | https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/ https://quantpedia.com/dual-momentum-allocation-between-physical | — |
| `strategy_goldxmomentum.py` | web source, not archived (record URL + access date) | Cyril Dujava (Quantpedia) (—), "Cross-Asset Price-Based Regimes for Gold" | https://allocatesmartly.com/gold-cross-asset-momentum/ https://allocatesmartly.com/gold-cross-asset-momentum/ | — |
| `strategy_gonzalez.py` | web source, not archived (record URL + access date) | Gonzalez & Guevara; Michaillat & Saez (2025/2024), "Beating Buy & Hold (LinkedIn); A New Keynesian Model of Unemployment" | https://www.linkedin.com/pulse/beating-buy-hold-tactical-allocation-model-built-signals-gonz%C3%A1lez-f7uve https://www.linkedin.com/pulse/beating-buy-hold-tact | — |
| `strategy_gpmv.py` | web source, not archived (record URL + access date) | Dual Momentum Systems (2022), "GPMv" | dualmomentumsystems.com dualmomentumsystems.com | — |
| `strategy_growthcycle.py` | web source, not archived (record URL + access date) | Grzegorz Link (2025), "Global Growth Cycle Enhanced Momentum" | https://bestfolio.app/strategies/ggcem https://bestfolio.app/strategies/ggcem | — |
| `strategy_gscore.py` | web source, not archived (record URL + access date) | Mohanram 2005 Separating Winners from Losers among Low Book-to-Market Stocks using Financial Statement Analysis | https://www.scribd.com/document/40907227/Mohanram-on-Winners-in-Growth | — |
| `strategy_haa_gold.py` | web source, not archived (record URL + access date) | BestFolio (variant of Keller & Keuning 2023 HAA) (2026), "HAA Gold (BestFolio card)" | https://bestfolio.app/strategies/haa https://bestfolio.app/strategies/haa | — |
| `strategy_haa_gold2x.py` | web source, not archived (record URL + access date) | BestFolio (variant of HAA) (2026), "HAA Leveraged 2x Gold (BestFolio card)" | https://bestfolio.app/strategies/haa https://bestfolio.app/strategies/haa | — |
| `strategy_haa_simple2x.py` | web source, not archived (record URL + access date) | BestFolio (variant of HAA-Simple) (2026), "HAA-Simple Leveraged 2x (BestFolio card)" | https://bestfolio.app/strategies/haa https://allocatesmartly.com/nlx-finances-hybrid-asset-allocation-60-40/;https://bestfolio.app/strategies/haa | — |
| `strategy_heikinashi.py` | web source, not archived (record URL + access date) | je-suis-tm/quant-trading, "Heikin-Ashi backtest.py" | https://github.com/je-suis-tm/quant-trading | — |
| `strategy_hfea_real.py` | web source, not archived (record URL + access date) | Bogleheads (2019), "Hedgefundie's Excellent Adventure (real tickers)" | https://www.bogleheads.org/forum/viewtopic.php?t=272007 ;https://www.bogleheads.org/forum/viewtopic.php?t=272007 | — |
| `strategy_highswitch.py` | web source, not archived (record URL + access date) | Meb Faber (2019), "Faber's 12-Month High Switch (BestFolio card)" | https://bestfolio.app/strategies/faber-12m-high https://bestfolio.app/strategies/faber-12m-high | — |
| `strategy_holygrail.py` | web source, not archived (record URL + access date) | Linda Bradford Raschke & Larry Connors 1995 Street Smarts: High Probability Short-Term Trading Strategies (Ch. Holy Grail) | https://tradersmastermind.com/linda-raschke-trading-strategy/ https://tradersmastermind.com/linda-raschke-trading-strategy/ | — |
| `strategy_ichimoku.py` | web source, not archived (record URL + access date) | Ichimoku Kinko Hyo (Gochi Hosoda, 1960s) as | https://github.com/sakshamverma2030/algorithmic-trading-framework-in-crypto-python | — |
| `strategy_intramonth.py` | web source, not archived (record URL + access date) | Dujava 2026 Sectoral Intramonth Momentum Cycle | https://quantpedia.com/sectoral-intramonth-momentum-cycle/ https://quantpedia.com/ | — |
| `strategy_jetsholiday.py` | web source, not archived (record URL + access date) | Pauchlyova 2026 JETS Around U.S. Holidays | https://quantpedia.com/do-airline-stocks-take-off-around-u-s-holidays/ https://quantpedia.com/ | — |
| `strategy_kalmantrend.py` | web source, not archived (record URL + access date) | QuanterLab (Girgin) 2026 Kalman-filter trend rule | https://quanterlab.com/research/a-stochastic-model-against-a-geometric-rule-the-kalman-filter-and-the-200-day QuanterLab Sep 2026 | — |
| `strategy_kda.py` | web source, not archived (record URL + access date) | Ilya Kipnis (2019), "Defensive Adaptive Asset Allocation" | https://allocatesmartly.com/ilya-kipnis-defensive-adaptive-asset-allocation/ https://allocatesmartly.com/ilya-kipnis-defensive-adaptive-asset-allocation/ | — |
| `strategy_keltner.py` | web source, not archived (record URL + access date) | fincell-xaviers/keltner-channels-indicator | https://github.com/fincell-xaviers/keltner-channels-indicator | — |
| `strategy_kissmomentum.py` | web source, not archived (record URL + access date) | Community research (Reddit) (2024), "KISS Momentum (BestFolio card)" | https://bestfolio.app/strategies/kiss-momentum https://bestfolio.app/strategies/kiss-momentum | — |
| `strategy_lean_examples.py` | web source, not archived (record URL + access date) | QuantConnect (Lean) 2026 CapmAlphaRankingFrameworkAlgorithm (QuantConnect Lean, Apache 2.0) | https://github.com/QuantConnect/Lean/blob/master/Algorithm.Python/CapmAlphaRankingFrameworkAlgorithm.py;https://github.com/QuantConnect/Lean/blob/master/Algorit | — |
| `strategy_madistance.py` | web source, not archived (record URL + access date) | Aligrithm (Avramov/Kaplanski/Subrahmanyam) 2026 Moving Average Distance: The Technical Indicator That Passed the Cross-Section | https://aligrithm.com/moving-average-distance-the-technical-indicator-that-passed-the-cross-section/ | — |
| `strategy_magicquality.py` | web source, not archived (record URL + access date) | Serhat Girgin (QuanterLab) 2026 One Half of the Magic Formula Beat the Whole Thing: Greenblatt's Two Ranks, Tested Apart | https://quanterlab.com/research/one-half-of-the-magic-formula-beat-the-whole-thing-greenblatt-s-two-ranks-tested | — |
| `strategy_mamabear.py` | web source, not archived (record URL + access date) | Brian Livingston (2018), "Mama Bear Portfolio" | https://bestfolio.app/strategies/mama-bear https://bestfolio.app/strategies/mama-bear | — |
| `strategy_margrabe.py` | web source, not archived (record URL + access date) | Ardia, Boudt, Hartmann & Nguyen 2022 Margrabe Best-of-Two Dynamic Allocation (IRFA vol. 81) | https://ideas.repec.org/a/eee/finana/v81y2022ics105752191830190x.html https://ideas.repec.org/a/eee/finana/v81y2022ics105752191830190x.html | — |
| `strategy_maxsharpe.py` | web source, not archived (record URL + access date) | AllocateSmartly, "Testing Popular Portfolio Optimization Techniques" (chart write-up, from 1975 with mutual-fund stand-ins) | https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/ https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/ | — |
| `strategy_mctriplet.py` | web source, not archived (record URL + access date) | BestFolio Research (2024), "Momentum-Correlation Triplet (BestFolio card)" | https://bestfolio.app/strategies/momentum-correlation-triplet https://bestfolio.app/strategies/momentum-correlation-triplet | — |
| `strategy_momentumseq.py` | web source, not archived (record URL + access date) | helmans13 (TradingView) 2026 Momentum Sequence Strategy+ [Herman] (Pine Script v6) | https://www.tradingview.com/script/mmrInMTp-Momentum-Sequence-Strategy-Herman/ | — |
| `strategy_movement.py` | web source, not archived (record URL + access date) | AllocateSmartly, "Movement Capital's Composite Strategy: Balancing Strategy and Asset Risk" (bottom-up batch; a simplified version of Movement Capital's actual  | https://allocatesmartly.com/movement-capitals-composite-strategy-balancing-strategy-and-asset-risk/ https://allocatesmartly.com/movement-capitals-composite-stra | — |
| `strategy_msci_condrebal.py` | web source, not archived (record URL + access date) | MSCI 2025 MSCI Momentum Indexes Methodology (Appendix III) | https://www.msci.com/index-methodology | — |
| `strategy_naaim.py` | web source, not archived (record URL + access date) | Aggregators lane candidate spec (2026). Rule: the | https://www.naaim.org/programs/naaim-exposure-index/ https://www.naaim.org/ | — |
| `strategy_newfound_duration.py` | web source, not archived (record URL + access date) | Newfound Research / Corey Hoffstein (Oct 2018), Carry-Trend-Hedge duration timing | n/a (Newfound Research blog) https://blog.thinknewfound.com/2018/10/a-carry-trend-hedge-approach-to-duration-timing/amp/ | — |
| `strategy_ninesig.py` | web source, not archived (record URL + access date) | Jason Kelly's 9Sig (Signal) system via BestFolio ("9Sig Backtest: Kelly's TQQQ Rules Since 1999"; "9Sig reached practical ruin... 200-day override...") | https://bestfolio.app/blog/kelly-signal-danger https://bestfolio.app/blog/9sig-deep-history-sma-override;https://bestfolio.app/blog/kelly-signal-danger | — |
| `strategy_nordea.py` | web source, not archived (record URL + access date) | Nordea Investment Management 2016 Nordea 1 - Flexible Fixed Income Fund (deck, Oct 2016, slides 22-25/30: duration and credit TAA models) | https://www.slideshare.net/slideshow/presentacin-nordea-funds-experience-2016/67334287 | — |
| `strategy_novelltacticalbond.py` | web source, not archived (record URL + access date) | AllocateSmartly, "Paul Novell's Tactical Bond Strategy" (tracked version); Paul Novell, "TAA Bond Strategy on AllocateSmartly" (investingforaliving.us, 2017) | https://allocatesmartly.com/paul-novells-tactical-bond-strategy/ https://allocatesmartly.com/paul-novells-tactical-bond-strategy/ | — |
| `strategy_nr7.py` | web source, not archived (record URL + access date) | Toby Crabel, "Day Trading with Short Term Price Patterns" | https://therobusttrader.com/title-nr7-trading-strategy-the-narrow-range-7-by-toby-crabel/ | — |
| `strategy_oops.py` | web source, not archived (record URL + access date) | Larry Williams 1999 Long-Term Secrets to Short-Term Trading (OOPS pattern) | https://brameshtechanalysis.com/2012/11/24/oops-trading-system/ https://brameshtechanalysis.com/2012/11/24/oops-trading-system/ | — |
| `strategy_pairedswitch.py` | web source, not archived (record URL + access date) | Lewis Glenn (2018), "SSRN switching-strategy paper (paired switching)" | https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn | — |
| `strategy_pairtrade.py` | web source, not archived (record URL + access date) | je-suis-tm/quant-trading, "Pair trading backtest.py" | https://github.com/je-suis-tm/quant-trading | — |
| `strategy_papabear.py` | web source, not archived (record URL + access date) | Brian Livingston (2018), "Muscular Portfolios (BenBella Books)" | https://www.portfoliodb.com/portfolios/papa-bear-portfolio https://www.portfoliodb.com/portfolios/papa-bear-portfolio | — |
| `strategy_parabolicsar.py` | web source, not archived (record URL + access date) | je-suis-tm/quant-trading, "Parabolic SAR backtest.py" | https://github.com/je-suis-tm/quant-trading | — |
| `strategy_percentilechannels.py` | web source, not archived (record URL + access date) | AllocateSmartly, "David Varadi's Percentile Channels"; | https://allocatesmartly.com/david-varadis-percentile-channels/ https://allocatesmartly.com/david-varadis-percentile-channels/ | — |
| `strategy_permgave.py` | web source, not archived (record URL + access date) | Charles Gave (2026), "Permanent Portfolio (Gave) (BestFolio card)" | https://bestfolio.app/strategies/permanent-portfolio-gave https://bestfolio.app/strategies/permanent-portfolio-gave | — |
| `strategy_permlequeux.py` | web source, not archived (record URL + access date) | Nicolas Lequeux (2026), "Permanent Portfolio (Lequeux) (BestFolio card)" | https://bestfolio.app/strategies/permanent-portfolio-lequeux https://bestfolio.app/strategies/permanent-portfolio-lequeux | — |
| `strategy_piardseasonality.py` | web source, not archived (record URL + access date) | AllocateSmartly, "Piard's Annual Seasonality" | https://allocatesmartly.com/ (seasonality archive) https://allocatesmartly.com/piards-annual-seasonality/ | — |
| `strategy_qtaasectors.py` | web source, not archived (record URL + access date) | Meb Faber (2006/2007/2013), "A Quantitative Approach to Tactical Asset Allocation (sector rotation)" | https://bestfolio.app/strategies/sector-rotation https://bestfolio.app/strategies/sector-rotation | — |
| `strategy_quadrantstack.py` | web source, not archived (record URL + access date) | u/Separate-Ad-9633 (r/LETFs) (2026), "TQQQ Quadrant Stack (BestFolio card)" | https://bestfolio.app/strategies/tqqq-quadrant-stack https://bestfolio.app/strategies/tqqq-quadrant-stack | — |
| `strategy_quantmom_fip.py` | web source, not archived (record URL + access date) | Gray & Vogel 2016 Quantitative Momentum: A Practitioner's Guide to Building a Momentum-Based Stock Selection System | https://www.valuewalk.com/gray-vogel-quantitative-momentum/ | — |
| `strategy_quantpedia_gtaa.py` | web source, not archived (record URL + access date) | Quantpedia, "Active Dual Momentum GTAA Strategy" (Apr 2026) | https://quantpedia.com/active-dual-momentum-gtaa-strategy/ | — |
| `strategy_quintswitch.py` | web source, not archived (record URL + access date) | Lewis Glenn (2018), "SSRN switching-strategy paper (quint switching with unanimity filter)" | https://www.portfoliodb.com/portfolios/quint-switching-filtered https://www.portfoliodb.com/portfolios/quint-switching-filtered | — |
| `strategy_rbreaker.py` | web source, not archived (record URL + access date) | Eike Busch | https://medium.com/@emily19980210/r-breaker-for-stocks-forex-and-gold-how-to-turn-real-time-market-data-into-a-scalable-trading-pipeline | — |
| `strategy_rebalflow.py` | web source, not archived (record URL + access date) | Concretum Group (Substack), "Can We Exploit Predictable | https://concretumgroup.substack.com/p/can-we-exploit-predictable-institutional https://concretumgroup.substack.com/p/can-we-exploit-predictable-institutional | — |
| `strategy_reitseas.py` | web source, not archived (record URL + access date) | Quantpedia 2026 REIT seasonality composite | https://quantpedia.com/anomaly-based-trading-strategies-in-the-real-estate-sector-can-the-market-be-beaten/ https://quantpedia.com/ | — |
| `strategy_riskparitytf.py` | web source, not archived (record URL + access date) | n/a — original research (risk-parity + trend-filter | https://allocatesmartly.com/taa-strategy-combining-risk-parity-trend-following/ | — |
| `strategy_riskpremia.py` | web source, not archived (record URL + access date) | Damodaran (2024), "Implied Equity Risk Premium (NYU Stern, updated monthly)" | https://pages.stern.nyu.edu/~adamodar/ https://pages.stern.nyu.edu/~adamodar/ | — |
| `strategy_robustaa.py` | web source, not archived (record URL + access date) | Wesley Gray / Jack Vogel (Alpha Architect) (2017), "The Robust Asset Allocation (RAA) Index" | https://www.portfoliodb.com/portfolios/robust-asset-allocation-balanced https://www.portfoliodb.com/portfolios/robust-asset-allocation-aggressive;https://www.po | — |
| `strategy_rp3.py` | web source, not archived (record URL + access date) | Beyond Passive / BestFolio (2026), "RP3 Trend-Tilted Core" | https://bestfolio.app/strategies/rp3-trend-tilted-core https://bestfolio.app/strategies/rp3-trend-tilted-core | — |
| `strategy_rpgoldscv.py` | web source, not archived (record URL + access date) | Schwoerer (2025), "RP Gold+SCV (BestFolio card)" | https://bestfolio.app/strategies/schwoerer-rp-gold-scv https://bestfolio.app/strategies/schwoerer-rp-gold-scv | — |
| `strategy_rvolshifter.py` | web source, not archived (record URL + access date) | u/Wongkok (Reddit) (2024), "A-RVol Shifter (BestFolio card)" | https://bestfolio.app/strategies/rvol-shifter https://bestfolio.app/strategies/rvol-shifter | — |
| `strategy_sacevs.py` | web source, not archived (record URL + access date) | Steve LeCompte / CXO Advisory, SACEVS — Simple Asset Class ETF Value Strategy | https://cxoadvisory.com/value-strategy/ (tracked since 2015; backtest from Jul 2002) https://www.cxoadvisory.com/value-strategy/ | — |
| `strategy_saltydog.py` | web source, not archived (record URL + access date) | Richard Webb (Saltydog Investor, UK) 2024-2026 Saltydog Investor weekly sector methodology | https://saltydog.zendesk.com/hc/en-gb/articles/360008905437-The-two-indicators-for-moving-your-money-a-significant-trend-and-out-performance | — |
| `strategy_sector_asalpha.py` | web source, not archived (record URL + access date) | AllocateSmartly, "Sector Rotation with Fama-French | https://allocatesmartly.com/sector-rotation-fama-french-alphas/ https://allocatesmartly.com/sector-rotation | — |
| `strategy_sector_blacklitterman.py` | web source, not archived (record URL + access date) | l3wisdang (2025), "black-litterman-sector-rotation" (GitHub). | https://github.com/l3wisdang/black-litterman-sector-rotation https://github.com/l3wisdang/black-litterman-sector-rotation | — |
| `strategy_sector_finimize.py` | web source, not archived (record URL + access date) | Finimize, "Sector Momentum Edge" (Dec 2024; strategies | https://finimize.com/content/strategies-update-december-2024-after-a-strong-month-time-to-shake-things-up | — |
| `strategy_sector_graph.py` | web source, not archived (record URL + access date) | Goveas, Sahu & Tiwari (2026), "Limitations of Topological | https://github.com/saint-broseph/sector-rotation-via-graph-centrality (verified live; code public) | — |
| `strategy_sector_hec.py` | web source, not archived (record URL + access date) | HEC Lausanne, "Macro-Driven Sector Rotation Strategy" | https://github.com/flashlasagna/alternative-investments-sector-rotation-strategy | — |
| `strategy_sector_mg99.py` | web source, not archived (record URL + access date) | Moskowitz & Grinblatt 1999 Do Industries Explain Momentum? | https://EconPapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290 https://EconPapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290 | — |
| `strategy_sector_varadi.py` | web source, not archived (record URL + access date) | David Varadi (2025), "Growth and Inflation Sector Timing" | https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ (verified live) https://allocatesmartly.com/david-varadis-grow | — |
| `strategy_sellinmay.py` | web source, not archived (record URL + access date) | Bouman & Jacobsen (2002) Halloween effect; | https://allocatesmartly.com/category/taa-analysis/seasonality/ https://allocatesmartly.com/category/taa-analysis/seasonality/ | — |
| `strategy_sentiment_canary.py` | web source, not archived (record URL + access date) | AAII; CBOE; Baker (EPU) (n/a), "AAII Sentiment Survey; CBOE put/call; Economic Policy Uncertainty index" | https://www.aaii.com/sentimentsurvey https://www.aaii.com/sentimentsurvey;n/a | — |
| `strategy_sgtrend.py` | web source, not archived (record URL + access date) | Societe Generale Prime Services 2024 SG Trend Indicator | https://www.sgtrendindex.com/ | — |
| `strategy_shareholder_yield.py` | web source, not archived (record URL + access date) | Faber, M.T. 2007 Shareholder Yield: A Better Approach to Dividend Investing | https://www.fool.com/investing/etf/2014/02/11/maximize-your-returns-with-shareholder-yield.aspx | — |
| `strategy_shootingstar.py` | web source, not archived (record URL + access date) | je-suis-tm/quant-trading, "Shooting Star backtest.py" | https://github.com/je-suis-tm/quant-trading | — |
| `strategy_shortinterest.py` | web source, not archived (record URL + access date) | Asquith, Pathak & Ritter | https://www.finra.org/finra-data/browse-catalog/short-sale-volume-data/daily-short-sale-volume-files | — |
| `strategy_sigdays.py` | web source, not archived (record URL + access date) | Quantpedia 2022 Significant-Days SPY mean-reversion | https://quantpedia.com/ | — |
| `strategy_siliconsatoshi.py` | web source, not archived (record URL + access date) | Cyril Dujava (Quantpedia), "Silicon vs. Satoshi: Tactical | https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/ https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotat | — |
| `strategy_soxlsoxspair.py` | web source, not archived (record URL + access date) | Trade Intelligent (Substack) 2026 Member Backtest Request: Timing SOXS / SOXL Pair Trades | https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs | — |
| `strategy_spectralarb.py` | web source, not archived (record URL + access date) | Raymond Leung's stat-arb grid, written up by Aligrithm | https://aligrithm.com/stat-arb-is-a-clustering-problem-multi-view-spectral-any-signal/ - | — |
| `strategy_spfrecession.py` | web source, not archived (record URL + access date) | AllocateSmartly reinterpretation of Sun (SSRN) SPF | https://allocatesmartly.com/navigating-economic-downturns-with-survey-based-recession-indicators/ | — |
| `strategy_splitlookback.py` | web source, not archived (record URL + access date) | BestFolio Research (2026), "Split-Lookback Momentum Pair (BestFolio card)" | https://bestfolio.app/blog/five-momentum-strategies-1928 https://bestfolio.app/blog/five-momentum-strategies-1928 | — |
| `strategy_spycomp.py` | web source, not archived (record URL + access date) | Novell (AllocateSmartly) SPY-COMP composite | https://allocatesmartly.com/paul-novells-bond-comp-tactical-bond-strategy/;https://allocatesmartly.com/paul-novells-flagship-strategy-spy-comp/ | — |
| `strategy_stockpick_pit.py` | web source, not archived (record URL + access date) | Piotroski (2000, JAR) F-score; Jegadeesh-Titman | https://www.jstor.org/stable/2672906 | — |
| `strategy_stressreversal.py` | web source, not archived (record URL + access date) | Quantpedia original research, "Short-Term Correlated | https://quantpedia.com/short-term-correlated-stress-reversal-trading/ https://quantpedia.com/short-term-correlated-stress-reversal-trading/ | — |
| `strategy_sts.py` | web source, not archived (record URL + access date) | Sy Harding, "Seasonal Timing Strategy" (STS), Street Smart | http://kirklindstrom.com/Charts/SyHardingMACD.html | — |
| `strategy_supplychain.py` | web source, not archived (record URL + access date) | Cohen & Frazzini (2008) basis | J. Finance (2008); https://github.com/MauveAndromeda/Alpha-Research | — |
| `strategy_taylor3day.py` | web source, not archived (record URL + access date) | George Douglass Taylor 1950 The Taylor Trading Technique (Book Method) | https://www.smbtraining.com/blog/the-taylor-rhythm (method https://www.smbtraining.com/blog/the-taylor-rhythm | — |
| `strategy_tdseq.py` | web source, not archived (record URL + access date) | Tom DeMark, "The New Science of Technical Analysis" | https://oxfordstrat.com/indicators/td-sequential-2/ | — |
| `strategy_threeway.py` | web source, not archived (record URL + access date) | Ned Davis (via Mebane Faber) (2015), "Ned Davis three-way model (via Faber)" | https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis | — |
| `strategy_tqqqband.py` | web source, not archived (record URL + access date) | XXXMrHOLLYWOOD (r/TQQQ) (—), "TQQQ/QQQ 200MA Band (BestFolio card)" | https://bestfolio.app/blog/taa-scoreboard-2026-09 https://bestfolio.app/blog/taa-scoreboard-2026-09;https://bestfolio.app/blog/volatility-scaled-trend-band | — |
| `strategy_tqqquptrend.py` | web source, not archived (record URL + access date) | BestFolio (2024), "TQQQ/UPRO Trend SMA (BestFolio card)" | https://bestfolio.app/strategies/tqqq-trend https://bestfolio.app/strategies/tqqq-trend | — |
| `strategy_treasuryreturns.py` | web source, not archived (record URL + access date) | Baltussen, Martens & Penninga (—), "Predicting Bond Returns: 70 Years of International Evidence (ETF implementation 2020)" | https://bestfolio.app/strategies/predicting-treasury https://bestfolio.app/strategies/predicting-treasury | — |
| `strategy_trendbonds.py` | web source, not archived (record URL + access date) | Paul Novell (2019), "Tactical bond strategy (investingforaliving.us); rules per AllocateSmartly" | https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell | — |
| `strategy_trending_value.py` | web source, not archived (record URL + access date) | O'Shaughnessy 2012 What Works on Wall Street (Trending Value, Ch. 27) | https://www.quant-investing.com/strategies/oshaughnessy-trending-value-investment-strategy | — |
| `strategy_trendycmacro.py` | web source, not archived (record URL + access date) | AllocateSmartly, "Testing TrendYCMacro from Durian | https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-of-quantpedia/ https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-o | — |
| `strategy_trinity.py` | web source, not archived (record URL + access date) | Mebane Faber (2026), "Trinity Portfolio (BestFolio card)" | https://bestfolio.app/strategies/trinity https://bestfolio.app/strategies/trinity | — |
| `strategy_triplet15x.py` | web source, not archived (record URL + access date) | BestFolio (variant of Momentum-Correlation Triplet) (2026), "Triplet SmartLeverage 1.5x (BestFolio card)" | https://bestfolio.app/strategies/momentum-correlation-triplet https://bestfolio.app/strategies/momentum-correlation-triplet | — |
| `strategy_turntuesday.py` | web source, not archived (record URL + access date) | TradeQuantiX 2026 Market Effect Research: Turnaround Tuesday Effect | https://www.tradequantixnewsletter.com/p/market-effect-research-turnaround https://www.tradequantixnewsletter.com/p/market-effect-research-turnaround | — |
| `strategy_uis.py` | web source, not archived (record URL + access date) | Frank Grossmann (Logical Invest) 2015 Universal Investment Strategy (Seeking Alpha 2015) | https://www.r-bloggers.com/2015/02/the-logical-invest-universal-invest-strategy-a-walk-forward-process-on-spy-and-tlt/ | — |
| `strategy_usdma.py` | web source, not archived (record URL + access date) | Quantpedia — "Evaluating Long-Term Performance of Equities, | https://quantpedia.com/evaluating-long-term-performance-of-equities-bonds-and-commodities-relative-to-strength-of-the-us-dollar/) https://quantpedia.com/ | — |
| `strategy_utilrs.py` | web source, not archived (record URL + access date) | AllocateSmartly/Dow (2024), "Beware strategies that fall down on good data" | https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/ https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/ | — |
| `strategy_v19d.py` | web source, not archived (record URL + access date) | rarejae (GitHub regime-engine) 2026 V19d Production Specification (LOCKED 2026-04-13) | https://github.com/rarejae/regime-engine/blob/HEAD/research/context/V19D_PRODUCTION_SPEC.md | — |
| `strategy_varadigrowthinflation.py` | web source, not archived (record URL + access date) | David Varadi (CSS Analytics), "Growth and Inflation | https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ https://allocatesmartly.com/david-varadis-growth-and-inflation | — |
| `strategy_verdad_countercyclical.py` | web source, not archived (record URL + access date) | Verdad Capital (Dan Rasmussen et al.), "Designing a | https://verdadcap.com/archive/designing-a-countercyclical-strategy https://verdadcap.com/archive/designing-a-countercyclical-strategy | — |
| `strategy_vixburst.py` | web source, not archived (record URL + access date) | Concretum Group (Substack), "You Can Trade (Almost) | https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney | — |
| `strategy_vixshield.py` | web source, not archived (record URL + access date) | BestFolio Original (2025), "VIX Shield (BestFolio card)" | https://bestfolio.app/strategies/vix-shield https://bestfolio.app/strategies/vix-shield | — |
| `strategy_volweightedmom.py` | web source, not archived (record URL + access date) | PortfolioDB (strategy author not named) (2024+), "Volatility-Weighted Global Momentum Portfolio" | https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum-portfolio https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum- | — |
| `strategy_wdppo.py` | web source, not archived (record URL + access date) | vipvipvip/swingtraderandoptimizer 2026 SwingTraderAndOptimizer (FINDINGS.md) | https://github.com/vipvipvip/swingtraderandoptimizer | — |
| `strategy_yieldcurve.py` | web source, not archived (record URL + access date) | Practitioner synthesis. Predictive power of the yield curve | https://www.frbsf.org/research-and-insights/publications/economic-letter/2018/03/information-in-the-yield-curve-about-future-recessions https://www.frbsf.org/re | — |
| `strategy_zakamulin_indrot.py` | web source, not archived (record URL + access date) | Valeriy Zakamulin 2026 Industry Rotation Using Market-State Similarity | https://www.cxoadvisory.com/category/technical-trading/ | — |
| `strategy_bnpmom5.py` | web-archived (official PDF) | BNP Paribas Momentum Multi-Asset 5 Index brochure | https://momentum5index.bnpparibas.com/pdfDocuments/bnpparibas-momentum-5-index-brochure-1.pdf | bnpparibas_undated_momentum5_index_brochure.pdf |
| `strategy_oshaughnessy_mlv.py` | web-archived (official PDF) | O'Shaughnessy Asset Mgmt, Market Leaders Value factsheet (1Q 2024) | https://www.osam.com/factsheets/ | osam_2024_market_leaders_value_factsheet.pdf |
| `strategy_sector_bcm.py` | web-archived (official PDF) | Beaumont Capital Management, BCM Sector Rotation brochure | https://etf.investbcm.com/hubfs/Brochures/BCM%20Sector%20Brochure.pdf | beaumont_undated_bcm_sector_rotation_brochure.pdf |
| `strategy_sector_dorsey.py` | web-archived (official PDF) | Lewis / Dorsey Wright (Dec 2016), The Ups and Downs of Sector Rotation | https://docs.pro.dorseywright.us-east-1.aws.nasdaq.com/X/j/f/Xjfmu27UfLzGUoP5.pdf | lewis_2016_ups_downs_sector_rotation.pdf |
| `strategy_sector_rbi.py` | web-archived (official PDF) | Rules Based Investment, Sector Rotation factsheet (9/30/2025) | https://static.fmgsuite.com/media/documents/e99f9ab2-d4d4-411f-a2c2-7748adea3402.pdf | rulesbased_2025_sector_rotation_factsheet.pdf |
| `strategy_52wkhigh.py` | paywalled, not obtained | George & Hwang 2004 The 52-Week High and Momentum Investing | Journal of Finance 59(5), pp. 313-336 | — |
| `strategy_absorption.py` | paywalled, not obtained | Kritzman Li Page & Rigobon 2011 Principal Components as a Measure of Systemic Risk | https://doi.org/10.3905/jpm.2011.37.4.112 https://doi.org/10.3905/jpm.2011.37.4.112 | — |
| `strategy_aggregate.py` | paywalled, not obtained | Aggregation (2026), "Bates-Granger forecast combination (1969)" | n/a ;https://doi.org/10.1093/rfs/15.5.1463 | — |
| `strategy_anomalyhedge.py` | paywalled, not obtained | Elkamhi, R., Lee, J.-H. & Salerno, D., "Financial Anomalies | https://doi.org/10.3905/jpm.2022.1.422 | — |
| `strategy_anomalyorient.py` | paywalled, not obtained | Anginer, Ray, Seyhun & Xu 2024 Expensive anomalies and the cross-section of returns (title reconstructed from abstract) | https://doi.org/10.1016/j.jempfin.2023.101440 | — |
| `strategy_aqrsize.py` | paywalled, not obtained | Asness, C., Frazzini, A., Israel, R., Moskowitz, T. & | https://www.aqr.com/Insights/Research/Journal-Article/Size-Matters-If-You-Control-Your-Junk | — |
| `strategy_babcrash.py` | paywalled, not obtained | Xu 2025 Beta crashes in betting-against-beta (title reconstructed from abstract) | https://doi.org/10.1016/j.jempfin.2024.101577 | — |
| `strategy_bll1992.py` | paywalled, not obtained | Brock, W. | https://doi.org/10.1111/j.1540-6261.1992.tb04686.x https://doi.org/10.1111/j.1540-6261.1992.tb04686.x | — |
| `strategy_breakbadtrend.py` | paywalled, not obtained | Goulding, Harvey & Mazzoleni 2023 Breaking Bad Trends | Financial Analysts Journal (via people.duke.edu) | — |
| `strategy_carrytsmom.py` | paywalled, not obtained | Molyboga et al. 2020 Carry + TS Momentum conditioned on basis sign | Journal of Alternative Investments (2020) | — |
| `strategy_carter12.py` | paywalled, not obtained | David Alan Carter 2017 The 12% Solution | Book (CreateSpace, Sep 2017); rules from secondary summaries (Jason Kelly review, DividendGrowthForum) | — |
| `strategy_commodityvalue.py` | paywalled, not obtained | Markwat, T., Quist, R. & Zomerdijk, T., "Value Investing | https://doi.org/10.3905/jai.2020.1.107 | — |
| `strategy_concealedcarry.py` | paywalled, not obtained | Andrews et al. 2024 Concealed Carry | Journal of Financial Economics (2024) | — |
| `strategy_crisisrot.py` | paywalled, not obtained | Sharma et al. 2022 Sector Rotation in Times of Crises | https://doi.org/10.3905/jpm.2022.1.379 | — |
| `strategy_crowddiv.py` | paywalled, not obtained | Zlotnikov et al. 2022 Questioning the Wisdom of Crowds to Design Portfolio Diversification Strategies | https://www.econbiz.de/Record/questioning-the-wisdom-of-crowds-to-design-portfolio-diversification-strategies-zlotnikov-vadim/10014231015 https://doi.org/10.390 | — |
| `strategy_downsideriskparity.py` | paywalled, not obtained | Luo et al. 2022 Downside Risk Parity | https://doi.org/10.3905/jpm.2022.1.379 | — |
| `strategy_earnings_breadth.py` | paywalled, not obtained | Womack; Chan, Jegadeesh & Lakonishok (1996), "Security Analysts' Earnings Forecasts; Momentum Strategies" | https://doi.org/10.1111/j.1540-6261.1996.tb02670.x https://doi.org/10.1111/j.1540-6261.1996.tb02670.x | — |
| `strategy_earnrev.py` | paywalled, not obtained | Louis K. C. Chan, Narasimhan Jegadeesh & Josef Lakonishok | n/a (journal); summary consulted at https://blankcapitalresearch.com/learn/chan-jegadeesh-lakonishok-earnings-momentum | — |
| `strategy_elm.py` | paywalled, not obtained | White & Haghani 2025 (2025), "Elm Market Navigator whitepaper" | https://elmwealth.com/ https://elmwealth.com/;https://elmwealth.com/elms-strategy-in-the-journal-of-portfolio-management/ | — |
| `strategy_factormom.py` | paywalled, not obtained | Sina Ehsani & Juhani T. Linnainmaa 2022 Factor Momentum and the Momentum Factor | https://doi.org/10.1111/jofi.13131 | — |
| `strategy_fastslow.py` | paywalled, not obtained | Eddie Cheng, Nazar Kostyuchyk, Wai Lee, Pai Liu & Chenfei Ma | https://jpm.pmresearch.com (paywalled); working PDF verified via https://doi.org/10.3905/jpm.2021.1.312 | — |
| `strategy_fko_voltime.py` | paywalled, not obtained | Jeff Fleming & Chris Kirby & Barbara Ostdiek 2001/2003 The Economic Value of Volatility Timing (JF 2001) | https://doi.org/10.1111/0022-1082.00327 (2001); https://doi.org/10.1111/0022-1082.00327 | — |
| `strategy_gzkelly.py` | paywalled, not obtained | Grossman & Zhou (1993), "Optimal Investment Strategies for Controlling Drawdowns (MF)" | https://doi.org/10.1111/j.1467-9965.1993.tb00038.x https://doi.org/10.1111/j.1467-9965.1993.tb00038.x | — |
| `strategy_hestonsadka.py` | paywalled, not obtained | Heston & Sadka 2008 Seasonality in the Cross-Section of Stock Returns | Heston & Sadka (2008, JFE) | — |
| `strategy_idiomom.py` | paywalled, not obtained | Blitz, Huij & Martens 2011 Residual Momentum | Journal of Empirical Finance 18(3), 506-521; via Kakushadze & Serur (2018) §3.7 | — |
| `strategy_indmom.py` | paywalled, not obtained | Tobias J. Moskowitz & Mark Grinblatt (1999), "Do Industries | n/a (journal). | — |
| `strategy_inflationthreshold.py` | paywalled, not obtained | Valadkhani, A., O'Mahony, M. & Marashdeh, H., | https://doi.org/10.3905/jai.2025.1.244 | — |
| `strategy_insider.py` | paywalled, not obtained | Lakonishok & Lee (2001), "Are Insiders' Trades Informative?" | https://doi.org/10.1111/0022-1082.00326 https://doi.org/10.1111/0022-1082.00326 | — |
| `strategy_ivol.py` | paywalled, not obtained | Ang, Hodrick, Xing & Zhang 2006 The Cross-Section of Volatility and Expected Returns | Journal of Finance 61(1), pp. 259-299 | — |
| `strategy_ivy_top3.py` | paywalled, not obtained | Mebane T. Faber & Eric W. Richardson, The Ivy Portfolio | — Book (Wiley, 2009) | — |
| `strategy_liqmom.py` | paywalled, not obtained | Jegadeesh & Titman (1993, JF) — "Returns to Buying Winners | n/a (journal). | — |
| `strategy_longterm_reversal.py` | paywalled, not obtained | De Bondt & Thaler 1985 Does the Stock Market Overreact? | Journal of Finance 40(3), pp. 793-805 | — |
| `strategy_minervini.py` | paywalled, not obtained | Mark Minervini, "Trade Like a Stock Market Wizard" (2013, | n/a (books) | — |
| `strategy_multifactor_risk.py` | paywalled, not obtained | Clarke, R., de Silva, H. & Thorley, S., "Optimal | https://doi.org/10.1080/0015198x.2020.1756614 | — |
| `strategy_multiindicator.py` | paywalled, not obtained | Schnetzer 2020 How Good Is TAA Using Standard Indicators? | Journal of Portfolio Management (2020) | — |
| `strategy_nrtz.py` | paywalled, not obtained | Neely, Rapach, Tu & Zhou (2010), "Out-of-Sample Equity | https://fraser.stlouisfed.org/title/9029/item/716554 https://doi.org/10.1287/mnsc.2013.1838;https://fraser.stlouisfed.org/title/9029/item/716554 | — |
| `strategy_olps_classic.py` | paywalled, not obtained | Allan Borodin & Ran El-Yaniv & Vincent Gogan 2004 Can We Learn to Beat the Best Stock? | COLT 2006 / JMLR 2006;Journal of Artificial Intelligence Research 21 (2004) 579-594 | — |
| `strategy_olps_recent.py` | paywalled, not obtained | (Complexity authors) 2020 A Novel Online Portfolio Selection Strategy with Multiperiodical Asymmetric Mean Reversion | Complexity, vol. 2020, Art. ID 5956146; https://onlinelibrary.wiley.com/doi/10.1155/2020/5956146;HKU scholars-hub thesis; https://hub.hku.hk/handle/10722/332204 | — |
| `strategy_paaa.py` | paywalled, not obtained | Bellu & Conversano 2020 Protected Adaptive Asset Allocation | Finance Research Letters 32; DOI 10.1016/j.frl.2019.01.007 | — |
| `strategy_payout.py` | paywalled, not obtained | Boudoukh, Michaely, Richardson & Roberts (2007), "On the Importance of Measuring Payout Yield: Implications for Asset Pricing" (Journal of Finance) | https://doi.org/10.1111/j.1540-6261.2007.01216.x | — |
| `strategy_pead.py` | paywalled, not obtained | Bernard & Thomas (1989, JAE) — "Post-Earnings-Announcement | n/a (journal). Secondary replications consulted via web search, | — |
| `strategy_prefomc.py` | paywalled, not obtained | Lucca, D. O. | https://doi.org/10.1111/jofi.12196 (NBER draft: https://doi.org/10.1111/jofi.12196 | — |
| `strategy_preholiday.py` | paywalled, not obtained | Ariel, R. A. 1990 High Stock Returns before Holidays: Existence and Evidence on Possible Causes | https://doi.org/10.1111/j.1540-6261.1990.tb03731.x https://doi.org/10.1111/j.1540-6261.1990.tb03731.x | — |
| `strategy_rangevoltiming.py` | paywalled, not obtained | Lehnert, T., "Range-Based Volatility Timing", Journal of | https://doi.org/10.3905/jpm.2023.1.569 | — |
| `strategy_rtrc.py` | paywalled, not obtained | Pelaez 2021 Tactical Asset Allocation with the Relative Total Return CAPE | https://www.pm-research.com/content/iijpormgmt/47/4/180 https://doi.org/10.3905/jpm.2021.1.206 | — |
| `strategy_sectorts.py` | paywalled, not obtained | Park & Newaz 2023 Time-Series Predictability for Sector Investing | Financial Analysts Journal 79(3) | — |
| `strategy_shorttrend.py` | paywalled, not obtained | Molyboga, Swedroe & Qian (2020), "Short-Term Trend: | https://doi.org/10.3905/jpm.2020.1.186 | — |
| `strategy_sinalittle.py` | paywalled, not obtained | Clifford Asness, Antti Ilmanen & Thomas Maloney, | https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Littl | — |
| `strategy_sop.py` | paywalled, not obtained | Miguel A. Ferreira & Pedro Santa-Clara 2011 Forecasting Stock Market Returns: The Sum of the Parts is More than the Whole (JFE) | https://doi.org/10.1016/j.jfineco.2011.02.003 (working https://doi.org/10.1016/j.jfineco.2011.02.003 | — |
| `strategy_tco.py` | paywalled, not obtained | TCO paper (Quant. Finance 2017) 2017 Transaction cost optimization for online portfolio selection | https://doi.org/10.1080/14697688.2017.1357831 | — |
| `strategy_thinkv2.py` | paywalled, not obtained | Thinking v2 (2026), "Holdings-overlap penalized selection" | n/a ;https://doi.org/10.2469/faj.v73.n4.4;https://doi.org/10.3905/jpm.2017.44.1.060;https://insight.factset.com/ | — |
| `strategy_tscsblend.py` | paywalled, not obtained | Olivier Schmid & Patrick Wirth (2021), "Optimal Allocation | https://www.pm-research.com/content/iijpormgmt/47/4/160 https://doi.org/10.3905/jpm.2021.1.312 | — |
| `strategy_turbulence.py` | paywalled, not obtained | Kritzman & Li 2010 Skulls Financial Turbulence and Risk Management | https://doi.org/10.2469/faj.v66.n5.3 https://doi.org/10.2469/faj.v66.n5.3 | — |
| `strategy_turnmonth.py` | paywalled, not obtained | Ariel | https://doi.org/10.1016/0304-405X(87)90040-8 | — |
| `strategy_turtle_multi.py` | paywalled, not obtained | Faith, C. | n/a (books) | — |
| `strategy_vapswitch.py` | paywalled, not obtained | Ghazi, Schneider & Strauss 2025 Volatility-amplified pessimism and the momentum anomaly (title reconstructed from abstract) | https://doi.org/10.1016/j.jempfin.2025.101653 | — |
| `strategy_vcp.py` | paywalled, not obtained | Minervini (2013, 2017) — practitioner books, not academic | n/a (books). Secondary rule summaries consulted via web search, | — |
| `strategy_vixbackreentry.py` | paywalled, not obtained | Fassas & Hourvouliades / Maulin / Sahm 2019 VIX Futures as a Market Timing Indicator + Sahm Rule | https://doi.org/10.3390/jrfm12030113 | — |
| `strategy_vixbackward.py` | paywalled, not obtained | Fassas & Hourvouliades (2019), "VIX Futures as a Market | JRFM 12(3), 113; DOI: 10.3390/jrfm12030113 | — |
| `strategy_volcarry.py` | paywalled, not obtained | Khalfallah & Tessaromatis 2026 Volatility Carry Strategies Across Global Asset Classes | Financial Analysts Journal (2026) | — |
| `strategy_volmanaged_multifactor.py` | paywalled, not obtained | Victor DeMiguel, Alberto Martin-Utrera & Raman Uppal (2024), | https://lbsresearch.london.edu/id/eprint/3716/ (working PDF Journal of Finance (Oct 2024) | — |
| `strategy_weekend.py` | paywalled, not obtained | French, Kenneth R. (1980), "Stock Returns and the Weekend | https://doi.org/10.1016/0304-405X(80)90021-5 (paywalled; https://doi.org/10.1016/0304-405X(80)90021-5 | — |
| `strategy_yccm.py` | paywalled, not obtained | Sihvonen (2024), "Yield Curve Momentum," Review of Finance 28(3), 805-830 | https://doi.org/10.1093/rof/rfae003 | — |
| `strategy_asymma.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Chu, "Asymmetry between Uptrend and Downtrend Identification: | SSRN 2903855 (via Quantpedia) | — |
| `strategy_bac.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Asness, Frazzini, Gormsen & Pedersen 2020 Betting Against Correlation: Testing Theories of the Low-Risk Effect | Journal of Financial Economics 135(3); https://ssrn.com/abstract=2913508 | — |
| `strategy_brodt_regime.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Brodt 2025 Macro Regime-Based Factor Timing | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5131498 | — |
| `strategy_durham.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | J. Benson Durham (2013), "Momentum and the Term Structure of Interest Rates," FRB of New York Staff Report No. 657 | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2377379 | — |
| `strategy_fxhedge.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Castro et al. 2024 Best Strategies for FX Hedging | https://ssrn.com/abstract=5047797 https://ssrn.com/abstract=5047797 | — |
| `strategy_highvix.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Bansal & Stivers (2023), "Time-Varying Equity Premia with | SSRN 4477652 | — |
| `strategy_nightmom.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Victor Haghani, Vladimir Ragulin & Richard Dewey. | https://dx.doi.org/10.2139/ssrn.4139328 https://dx.doi.org/10.2139/ssrn.4139328 | — |
| `strategy_secmom.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Antonio Piras 2020 Concentrated Portfolios of Momentum Stocks | SSRN 3695892; https://ssrn.com/abstract=3695892 | — |
| `strategy_tfbeta.py` | paywalled, not obtained (SSRN blocks automated download; free with SSRN login) | Braun, Hoffstein & Jablecki 2025 In Pursuit of Trend-Following Beta | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4990063 https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4990063 | — |
| `strategy_200dmadefense.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research / practitioner synthesis. The 200-day MA |  | — |
| `strategy_aca.py` | unidentified (no URL/DOI in SOURCE or paper map) | Dick Stoken (2012), "Survival of the Fittest for Investors (book)" | — — | — |
| `strategy_accruals.py` | unidentified (no URL/DOI in SOURCE or paper map) | Richard G. Sloan 1996 Do Stock Prices Fully Reflect Information in Accruals and Cash Flows about Future Earnings? (TAR 71(3)) |  | — |
| `strategy_adapmom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — user's 4m/4m momentum idea with vol-adaptive overlay (Oct 10, 2026) | n/a | — |
| `strategy_adaptive.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — vol-adaptive momentum window idea (no | n/a | — |
| `strategy_adaptive_canary.py` | unidentified (no URL/DOI in SOURCE or paper map) | Our spec (Oct 2026) (2026), "Regime-conditional canary weights" | n/a n/a | — |
| `strategy_adaptivemom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — cross-sectional adaptive momentum experiment | n/a (original research) | — |
| `strategy_assetgrowth.py` | unidentified (no URL/DOI in SOURCE or paper map) | Michael J. Cooper, Huseyin Gulen, Michael J. Schill 2008 Asset Growth and the Cross-Section of Stock Returns (JF 63(4)) |  | — |
| `strategy_asymmetric.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original combination (Oct 2026) — Bollerslev, Tauchen & Zhou (2009, RFS) VRP + ensemble stress throttle | n/a | — |
| `strategy_attribselect.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — attribution-aware meta-learner (Oct 2026) | n/a | — |
| `strategy_bearfade.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research (Maulin, 2026-10-11) 2026 Bear-fade: trading the fakes — oversold bounce system | n/a (original research); components: Connors RSI(2), Bollinger %b | — |
| `strategy_bondclass_mom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original synthesis (no single paper publishes ETF-level | n/a (synthesis) | — |
| `strategy_bondintl.py` | unidentified (no URL/DOI in SOURCE or paper map) | none — original synthesis (labeled). Framework: Antonacci | n/a (synthesis) | — |
| `strategy_breadth.py` | unidentified (no URL/DOI in SOURCE or paper map) | Sherman & Marian McClellan (1989), "Patterns for Profit" | n/a | — |
| `strategy_breakdown.py` | unidentified (no URL/DOI in SOURCE or paper map) | none — ORIGINAL RESEARCH. Idea from Maulin, Oct 13 2026 | n/a (original research) | — |
| `strategy_canslim.py` | unidentified (no URL/DOI in SOURCE or paper map) | William J. O'Neil 1988/2009 How to Make Money in Stocks (McGraw-Hill, 4th ed. 2009) |  | — |
| `strategy_carrymom2.py` | unidentified (no URL/DOI in SOURCE or paper map) | - 2022 Carry Momentum | none (no exact-titled paper identified in the open literature). - | — |
| `strategy_cefmarkov.py` | unidentified (no URL/DOI in SOURCE or paper map) | Alexander et al. 2026 Markov Process of Clustered Efficient Frontier Coefficients | - | — |
| `strategy_comcarry.py` | unidentified (no URL/DOI in SOURCE or paper map) | Practitioner synthesis (no single source) 2026 Commodity carry rotation (practitioner synthesis) | n/a (synthesis) | — |
| `strategy_commsat.py` | unidentified (no URL/DOI in SOURCE or paper map) | Stadtmueller, Auer & Schuhmacher (2024), commodity momentum satellite, Journal of Asset Management | n/a | — |
| `strategy_commsat_defrot.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research 2026 CommSat/DefRot 50/50: fixed-weight blend of commodity momentum satellite and defensive rotation ballast (exhaustive combo search 2026-10- |  | — |
| `strategy_corrregime.py` | unidentified (no URL/DOI in SOURCE or paper map) | Our spec (Oct 2026) (2026), "Cross-asset correlation regime TAA" | n/a n/a | — |
| `strategy_creditime.py` | unidentified (no URL/DOI in SOURCE or paper map) | NONE. This is an ORIGINAL SYNTHESIS authored for this | n/a (original) | — |
| `strategy_ctascratch.py` | unidentified (no URL/DOI in SOURCE or paper map) | "Trend Following Made Easy: How to Create a CTA from | - | — |
| `strategy_darvas.py` | unidentified (no URL/DOI in SOURCE or paper map) | Nicolas Darvas 1960 How I Made $2,000,000 in the Stock Market (Harper & Row) |  | — |
| `strategy_defabsret.py` | unidentified (no URL/DOI in SOURCE or paper map) | Cavaglia et al. 2022 Defensive Absolute Return portfolio | FAJ 2026 survey | — |
| `strategy_defcyc.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — user's defensive/cyclical spread direction (Oct 10, 2026) | n/a | — |
| `strategy_defrot.py` | unidentified (no URL/DOI in SOURCE or paper map) | ORIGINAL SYNTHESIS — no publication specifies this rule. | n/a (original synthesis) n/a (original) | — |
| `strategy_delongis.py` | unidentified (no URL/DOI in SOURCE or paper map) | de Longis & Ellis (2023), macro regime tactical asset allocation | n/a | — |
| `strategy_dfzweig.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original combination (Oct 2026) — Carlson Defense First + Zweig Breadth Thrust (Zweig 1986) | n/a | — |
| `strategy_divstreak.py` | unidentified (no URL/DOI in SOURCE or paper map) | practitioner literature; the canonical tradable version is | n/a | — |
| `strategy_dm3.py` | unidentified (no URL/DOI in SOURCE or paper map) | Gary Antonacci (2014), "Dual Momentum Investing (book)" | — — | — |
| `strategy_dogsofthedow.py` | unidentified (no URL/DOI in SOURCE or paper map) | Michael B. O'Higgins with John Downes 1991 Beating the Dow |  | — |
| `strategy_donchian.py` | unidentified (no URL/DOI in SOURCE or paper map) | Turtle Trading rules — Richard Dennis / William Eckhardt (1980s); documented in Curtis Faith, "Way of the Turtle" (McGraw-Hill, 2007) | n/a | — |
| `strategy_downsidevol.py` | unidentified (no URL/DOI in SOURCE or paper map) | Qiao, Yan & Deng, "Downside Volatility-Managed |  | — |
| `strategy_elder.py` | unidentified (no URL/DOI in SOURCE or paper map) | Alexander Elder (1993) |  | — |
| `strategy_ensemble_goc.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research 2026 GOC Ensemble: fixed-weight blend of GGCE, Overnight momentum, and CDaR optimizer (ensemble study 2026-10-12) |  | — |
| `strategy_equalrisk_factors.py` | unidentified (no URL/DOI in SOURCE or paper map) | original research synthesis. Intuition from Asness- |  | — |
| `strategy_erptiming.py` | unidentified (no URL/DOI in SOURCE or paper map) | Cliff Asness |  | — |
| `strategy_faber_hysteresis.py` | unidentified (no URL/DOI in SOURCE or paper map) | Practitioner variants of Meb Faber's 10-month SMA timing | — Capital Spectator (Picerno) | — |
| `strategy_gh_credit.py` | unidentified (no URL/DOI in SOURCE or paper map) | Greenwood & Hanson (2013), credit rotation, Review of Financial Studies — OUR ADAPTATION | n/a | — |
| `strategy_goldencross.py` | unidentified (no URL/DOI in SOURCE or paper map) | practitioner literature (no single canonical paper). The | n/a | — |
| `strategy_goldmanbb.py` | unidentified (no URL/DOI in SOURCE or paper map) | Goldman Sachs Global Investment Research, "Bear Market | GS Global Investment Research (client-only; reconstructed from secondary coverage) | — |
| `strategy_goldsilver.py` | unidentified (no URL/DOI in SOURCE or paper map) | none (PRACTITIONER SYNTHESIS) | n/a (synthesis) | — |
| `strategy_haavrp.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original combination (Oct 2026) — HAA Gold + variance risk premium early entry (Bollerslev, Tauchen & Zhou 2009, RFS) | n/a | — |
| `strategy_hymom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Jostova, Nikolova, Philipov & Stahel (2013), high-yield bond momentum | n/a | — |
| `strategy_investclock.py` | unidentified (no URL/DOI in SOURCE or paper map) | Merrill Lynch 2004 The Investment Clock |  | — |
| `strategy_istec.py` | unidentified (no URL/DOI in SOURCE or paper map) | CFM 2019 IS Trends Equity Capped | CFM fund disclosures (public descriptions) | — |
| `strategy_ivy.py` | unidentified (no URL/DOI in SOURCE or paper map) | Meb Faber (2007/2009), "The Ivy Portfolio (book)" | — — | — |
| `strategy_jpmduration.py` | unidentified (no URL/DOI in SOURCE or paper map) | J.P. Morgan Asset Management, "JPM View", April 2024 | n/a (no public copy located; web search Oct 2026 found no Leaked PDF (unverifiable) | — |
| `strategy_kisssimple.py` | unidentified (no URL/DOI in SOURCE or paper map) | "KISS" (Keep It Simple, Stupid) momentum — the generic |  | — |
| `strategy_kmeansregime.py` | unidentified (no URL/DOI in SOURCE or paper map) | Oliveira et al. 2026 TAA with macroeconomic regime detection | Quantitative Finance (2026) | — |
| `strategy_lazy.py` | unidentified (no URL/DOI in SOURCE or paper map) |  |  | — |
| `strategy_ma_adaptive.py` | unidentified (no URL/DOI in SOURCE or paper map) | Perry J. Kaufman, "Smarter Trading" (McGraw-Hill, 1995) |  | — |
| `strategy_ma_envelope.py` | unidentified (no URL/DOI in SOURCE or paper map) | TEXTBOOK — moving-average envelopes, Murphy (1999) |  | — |
| `strategy_ma_guppy.py` | unidentified (no URL/DOI in SOURCE or paper map) | Daryl Guppy, "Trend Trading" (1998) — the GMMA charting |  | — |
| `strategy_ma_hull.py` | unidentified (no URL/DOI in SOURCE or paper map) | Alan Hull, "Hull Moving Average" — newsletter, 2005. |  | — |
| `strategy_ma_multitimeframe.py` | unidentified (no URL/DOI in SOURCE or paper map) | LABELED RECONSTRUCTION / ADAPTATION of Elder's Triple |  | — |
| `strategy_ma_triple.py` | unidentified (no URL/DOI in SOURCE or paper map) | TEXTBOOK — John J. Murphy, "Technical Analysis of the |  | — |
| `strategy_macroholdings.py` | unidentified (no URL/DOI in SOURCE or paper map) | Thinking (2026), "Macro-aware SATzilla" | n/a | — |
| `strategy_mavote.py` | unidentified (no URL/DOI in SOURCE or paper map) | ORIGINAL RESEARCH — Maulin's idea, 2026-10-12. No paper |  | — |
| `strategy_maxddopt.py` | unidentified (no URL/DOI in SOURCE or paper map) | Dorador 2024 Constrained Max Drawdown | - | — |
| `strategy_medianduration.py` | unidentified (no URL/DOI in SOURCE or paper map) | MDPI (Journal of Risk Finance) — median duration rotation, Treasury companion paper | n/a | — |
| `strategy_momscale.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — 13612 component-scaling experiment, follow-up to strategy_adapmom.py (Oct 10, 2026) | n/a — | — |
| `strategy_multicanary.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original combination (Oct 2026) — four-canary ensemble vote (Keller & Keuning HAA canary + stress + VIX + HY) | n/a | — |
| `strategy_netnet.py` | unidentified (no URL/DOI in SOURCE or paper map) | Benjamin Graham (1949) |  | — |
| `strategy_olps_ftl.py` | unidentified (no URL/DOI in SOURCE or paper map) | Agarwal et al | n/a | — |
| `strategy_olps_ktpt_scrp.py` | unidentified (no URL/DOI in SOURCE or paper map) | Gaivoronski & Stella 2000 Stochastic Nonstationary Optimization for Finding Universal Portfolios | FinOL benchmark (shenrun/finol); Data Mining and Knowledge Discovery;Paper citation (no open URL in docstring) | — |
| `strategy_olps_tco.py` | unidentified (no URL/DOI in SOURCE or paper map) | Zhao-Rong Lai, Pei-Yi Yang, Liangda Fang, Xiaotian Wu 2018 Reweighted Price Relative Tracking System for Automatic Portfolio Optimization | IEEE; open ref impl Marigold/universal-portfolios universal/algos/rprt.py;SMU SIS research paper; open ref impl Marigold/universal-portfolios universal/algos/tc | — |
| `strategy_oshaughnessy.py` | unidentified (no URL/DOI in SOURCE or paper map) | James P. O'Shaughnessy 2012 What Works on Wall Street, 4th ed. (McGraw-Hill) |  | — |
| `strategy_overnight.py` | unidentified (no URL/DOI in SOURCE or paper map) | Multiple — see header: Yang & Zhang (2000, JoB) vol estimator; Heston, Korajczyk & Sadka (2010, JF) intraday patterns (background only); Lou, Polk & Skouras (20 | n/a (see header citations) | — |
| `strategy_pcp.py` | unidentified (no URL/DOI in SOURCE or paper map) | Acanto (2026), "Persistent Coincidental Prediction" (Adaptive All Asset 8) — practitioner whitepaper (not peer-reviewed) | n/a | — |
| `strategy_piotroski.py` | unidentified (no URL/DOI in SOURCE or paper map) | Piotroski 2000  |  | — |
| `strategy_prepeak.py` | unidentified (no URL/DOI in SOURCE or paper map) | Busing, Mohrschladt & Siedhoff — pre-peak momentum |  | — |
| `strategy_profiler.py` | unidentified (no URL/DOI in SOURCE or paper map) | Framework (2026), "Strategy introspection for meta-learners" | n/a | — |
| `strategy_qvm.py` | unidentified (no URL/DOI in SOURCE or paper map) | practitioner factor literature. The quality-value-momentum | n/a | — |
| `strategy_rafidynamic.py` | unidentified (no URL/DOI in SOURCE or paper map) | Research Affiliates, RAFI Dynamic Multi-Factor Index | RAFI methodology | — |
| `strategy_robeco_dsa.py` | unidentified (no URL/DOI in SOURCE or paper map) | Robeco "Expected Returns" annual outlook (16th ed., |  | — |
| `strategy_rsi2.py` | unidentified (no URL/DOI in SOURCE or paper map) | Connors & Alvarez, "Short Term Trading Strategies |  | — |
| `strategy_russelldms.py` | unidentified (no URL/DOI in SOURCE or paper map) | Dual Momentum Systems (Randy) (2021), "The Russell (DMS fact sheet)" | — — | — |
| `strategy_sacems.py` | unidentified (no URL/DOI in SOURCE or paper map) | Steve LeCompte (CXO Advisory)   |  | — |
| `strategy_sectordef.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — defensive/cyclical sector spread with | n/a | — |
| `strategy_sentinel.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — regime-aware canary TAA (Oct 2026; synthesizes canary forensics, no paper) | n/a n/a | — |
| `strategy_skewtrade.py` | unidentified (no URL/DOI in SOURCE or paper map) | Vojtko/Lievaj 2025 Multi-Asset Skewness Trading | - | — |
| `strategy_spillover.py` | unidentified (no URL/DOI in SOURCE or paper map) | Gebhardt, Hvidkjaer & Swaminathan (2005), equity → bond momentum spillover, Journal of Financial Economics | n/a | — |
| `strategy_stockmom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — configurable momentum stock-selection | n/a (original research) | — |
| `strategy_stockmom2.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — extension of strategy_stockmom.py | n/a (original research) | — |
| `strategy_stockmom3.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — direct follow-on to | n/a (original research) | — |
| `strategy_stockpick.py` | unidentified (no URL/DOI in SOURCE or paper map) | Piotroski (2000, JAR) F-score; price momentum |  | — |
| `strategy_stress_ensemble.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — ensemble market-stress regime detector (Oct 2026) | n/a | — |
| `strategy_streversal.py` | unidentified (no URL/DOI in SOURCE or paper map) | Narasimhan Jegadeesh (1990). "Evidence of Predictable | n/a (standard academic citations) | — |
| `strategy_trendfactor.py` | unidentified (no URL/DOI in SOURCE or paper map) | Han, Zhou & Zhu 2016 Trend Factor | Han, Zhou & Zhu (2016, RFS) | — |
| `strategy_tsmom_factor.py` | unidentified (no URL/DOI in SOURCE or paper map) | Hurst, Ooi & Pedersen (2017), cross-asset time-series momentum factor | n/a | — |
| `strategy_ttmsqueeze.py` | unidentified (no URL/DOI in SOURCE or paper map) | John Carter (Mastering the Trade Ch.11) | TradingView SQZMOM_LB (Pine Script) | — |
| `strategy_turtlesoup.py` | unidentified (no URL/DOI in SOURCE or paper map) | Connors, L. |  | — |
| `strategy_virag.py` | unidentified (no URL/DOI in SOURCE or paper map) | Mark Virag (2014), "Momentum Based Balancing (NAAIM Wagner Award)" | — — | — |
| `strategy_vixbottom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Giot (2005), VIX-quantile bottom / "buy fear" re-entry, Journal of Portfolio Management | n/a | — |
| `strategy_vixterm.py` | unidentified (no URL/DOI in SOURCE or paper map) | PRACTITIONER SYNTHESIS — do NOT attribute to a published | n/a (synthesis) | — |
| `strategy_volofvol.py` | unidentified (no URL/DOI in SOURCE or paper map) | NONE. This is an ORIGINAL SYNTHESIS authored for this | n/a (original) | — |
| `strategy_volretro.py` | unidentified (no URL/DOI in SOURCE or paper map) | Original research — vol-adaptive retrofit experiment (Oct 10, 2026) | n/a | — |
| `strategy_volume2.py` | unidentified (no URL/DOI in SOURCE or paper map) | Richard W. Arms Jr., Ease of Movement (EMV) |  | — |
| `strategy_vrp.py` | unidentified (no URL/DOI in SOURCE or paper map) | Bollerslev, Tauchen & Zhou (2009), variance risk premium, Review of Financial Studies | n/a | — |
| `strategy_waffr.py` | unidentified (no URL/DOI in SOURCE or paper map) | Morningstar, "Morningstar Target Value and Momentum | Morningstar (2022) | — |
| `strategy_weinstein.py` | unidentified (no URL/DOI in SOURCE or paper map) | Stan Weinstein 1988 Stan Weinstein's Secrets for Profiting in Bull and Bear Markets (Dow Jones-Irwin) |  | — |
| `strategy_xsmom.py` | unidentified (no URL/DOI in SOURCE or paper map) | Maulin (idea) + Jegadeesh & Titman + Daniel & Moskowitz 2026  |  | — |
| `strategy_zweig.py` | unidentified (no URL/DOI in SOURCE or paper map) | Zweig (1986), "Winning on Wall Street" — Zweig Breadth Thrust | n/a | — |
| `strategy_carry.py` | present (matcher missed) | Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry," Journal of Financial Economics 127(2) | https://doi.org/10.1016/j.jfineco.2017.11.002 https://doi.org/10.1016/j.jfineco.2017.11.002 | koijen-moskowitz-pedersen-vrugt-2012-carry-draft.pdf (2012 draft; JFE 2018 version paywalled) |
| `strategy_dmrebound.py` | present (matcher missed) | Daniel & Moskowitz (2016), "Momentum Crashes," Journal of Financial Economics | https://doi.org/10.1016/j.jfineco.2016.06.002 https://doi.org/10.1016/j.jfineco.2016.06.002 | daniel-moskowitz-2016-momentum-crashes-published.pdf |
| `strategy_tutor_student_keller.py` | present (matcher missed) | Original research — Choi & Kim (2024) tutor-student applied to Keller's strategies (Oct 2026) | n/a https://doi.org/10.1016/j.knosys.2024.111739 | choi-kim-2024-tutor-student.pdf |

## Suggested SOURCE-line edits (copy into each file's SOURCE block)

- `strategy_barbelltrend.py`:
  ```
  - Local PDF: docs/literature/etienne_2025_structure_of_trend_premia.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2510.23150)
  ```
- `strategy_blitzvv.py`:
  ```
  - Local PDF: docs/literature/blitz_2008_global_tactical_cross_asset.pdf (obtained 2026-10-15 from https://repub.eur.nl/pub/12598/)
  ```
- `strategy_buffetteffect.py`:
  ```
  - Local PDF: docs/literature/smolinski_2026_buffett_effect.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2610.17231)
  ```
- `strategy_bulla_ms.py`:
  ```
  - Local PDF: docs/literature/bulla_2010_markov_switching_asset_allocation.pdf (obtained 2026-10-15 from https://mpra.ub.uni-muenchen.de/21154/)
  ```
- `strategy_flexshort.py`:
  ```
  - Local PDF: docs/literature/fahlenbrach_2020_financial_flexibility_covid.pdf (obtained 2026-10-15 from https://www.nber.org/papers/w27106)
  ```
- `strategy_lmms.py`:
  ```
  - Local PDF: docs/literature/estrada_2026_lazy_mans_momentum.pdf (obtained 2026-10-15 from https://blog.iese.edu/jestrada/files/2026/02/LMMS.pdf)
  ```
- `strategy_mediansector.py`:
  ```
  - Local PDF: docs/literature/mdpi_2026_tsx60_sector_rotation.pdf (obtained 2026-10-15 from https://www.mdpi.com/1911-8074/19/2/70)
  ```
- `strategy_networkmom.py`:
  ```
  - Local PDF: docs/literature/pu_2023_network_momentum_asset_classes.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2308.11294)
  ```
- `strategy_olps_meta.py`:
  ```
  - Local PDF: docs/literature/li_2013_online_portfolio_selection_survey.pdf (obtained 2026-10-15 from https://arxiv.org/abs/1212.2129)
  ```
- `strategy_olps_modern2.py`:
  ```
  - Local PDF: docs/literature/mhammedi_2022_damped_online_newton_step.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2202.07574)
  ```
- `strategy_olps_pattern.py`:
  ```
  - Local PDF: docs/literature/li_2013_online_portfolio_selection_survey.pdf (obtained 2026-10-15 from https://arxiv.org/abs/1212.2129)
  ```
- `strategy_olps_recent2.py`:
  ```
  - Local PDF: docs/literature/lin_2024_generalized_exponentiated_gradient.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2406.00655)
  ```
- `strategy_olps_relp.py`:
  ```
  - Local PDF: docs/literature/tsang_2022_adaptive_robust_olps.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2206.01064)
  ```
- `strategy_physmom.py`:
  ```
  - Local PDF: docs/literature/tripurana_2023_physical_momentum_india.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2302.13245)
  ```
- `strategy_profitability.py`:
  ```
  - Local PDF: docs/literature/novymarx_2025_profitability_retrospective.pdf (obtained 2026-10-15 from https://www.nber.org/papers/w33601)
  ```
- `strategy_racontrarian.py`:
  ```
  - Local PDF: docs/literature/arnott_2016_timing_smart_beta.pdf (obtained 2026-10-15 from https://media-stg.researchaffiliates.com/541_timing_smart_beta_1bff61ee4d.pdf)
  ```
- `strategy_sector_salotra.py`:
  ```
  - Local PDF: docs/literature/salotra_2026_rl_commodity_sector_rotation.pdf (obtained 2026-10-15 from https://www.mdpi.com/2227-9091/14/8/188)
  ```
- `strategy_sepplucic.py`:
  ```
  - Local PDF: docs/literature/sepp_2026_trend_following_systems.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2607.19497)
  ```
- `strategy_taamacro25.py`:
  ```
  - Local PDF: docs/literature/oliveira_2025_taa_macro_regime_detection.pdf (obtained 2026-10-15 from https://arxiv.org/abs/2503.11499)
  ```
- `strategy_cjtu_downside.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf (checked 2026-10-15)
  ```
- `strategy_cvar_dynamic.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://www.mdpi.com/1911-8074/19/9/733 ;https://www.mdpi.com/1911-8074/19/9/733 (checked 2026-10-15)
  ```
- `strategy_huatai_sync.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf (checked 2026-10-15)
  ```
- `strategy_lethalcombo.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source choosing-factors.pdf (given); DHS via journal. https://faculty.chicagobooth.edu/-/media/faculty/eugene-fama/teaching/private/readings/choosing-factors.pdf;n/a (journal) (checked 2026-10-15)
  ```
- `strategy_olps_extended.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://doi.org/10.1145/1961189.1961193;https://storage.googleapis.com/lacuna-pdfs-lunar-airport-385023/pdfs/2f/38/2f38f0ae3e0ce3d93565a664d7c1e16d699a803842b571484245ac0dea01e9c6.pdf;https://sup13a9yorn.vcchmael.xyz/doc/statistics/decision/1991-cover.pdf (checked 2026-10-15)
  ```
- `strategy_olps_finol.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source Computational Economics 50(1):141-159;IEEE Trans. Neural Networks and Learning Systems; ref code https://github.com/laizhr/ppt;Int'l Journal of Neural Systems; update per Li & Hoi OLPS survey arXiv:1212.2129 (Singer 1997 Eq.6);JMLR vol.19 no.63; ref code https://github.com/laizhr/sspo;Knowledge-Based Systems 234:107533 (checked 2026-10-15)
  ```
- `strategy_portfolioinsurance.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://www.mdpi.com/2227-9091/11/6/105 https://www.mdpi.com/2227-9091/11/6/105 (checked 2026-10-15)
  ```
- `strategy_riskconscious.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf (checked 2026-10-15)
  ```
- `strategy_syyshort.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://tevgeniou.github.io/EquityRiskFactors/bibliography/ https://tevgeniou.github.io/EquityRiskFactors/bibliography/IdiosyncraticVolatilityFactor.pdf (checked 2026-10-15)
  ```
- `strategy_treasurymedian.py`:
  ```
  - Local PDF: none — open access but download failed/timed out — retry manually; source https://www.mdpi.com/2674-1032/5/2/29 https://www.mdpi.com/2674-1032/5/2/29 (checked 2026-10-15)
  ```
- `strategy_2ytrend.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_aahide.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.mutualfunds.com/etfs/hide-alpha-architect-high-inflation-and-deflation-etf/ https://alphaarchitect.com/hide/ (checked 2026-10-15)
  ```
- `strategy_aapl_earnings.py`:
  ```
  - Local PDF: none — web source, not archived; source https://stocksearning.com/stocks/AAPL/stock-chart https://stocksearning.com/stocks/AAPL/stock-chart (checked 2026-10-15)
  ```
- `strategy_aca_daily.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca (checked 2026-10-15)
  ```
- `strategy_aca_goldsleeve.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca (checked 2026-10-15)
  ```
- `strategy_aca_reitsleeve.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca (checked 2026-10-15)
  ```
- `strategy_aca_stockssleeve.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/aca https://bestfolio.app/strategies/aca (checked 2026-10-15)
  ```
- `strategy_acquirers_multiple.py`:
  ```
  - Local PDF: none — web source, not archived; source https://finbox.com/blog/what-is-the-acquirers-multiple-review-performance-backtest/ (checked 2026-10-15)
  ```
- `strategy_ahlspeed.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.man.com/maninstitutional (Man Institute research https://www.man.com/maninstitute/need-for-speed (checked 2026-10-15)
  ```
- `strategy_allweather.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio (checked 2026-10-15)
  ```
- `strategy_antonacci_parity.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.turingtrader.com/portfolios/antonacci-dual-momentum/ https://www.turingtrader.com/portfolios/antonacci-dual-momentum/ (checked 2026-10-15)
  ```
- `strategy_atrtiming.py`:
  ```
  - Local PDF: none — web source, not archived; source https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth (checked 2026-10-15)
  ```
- `strategy_awea.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/awea https://bestfolio.app/strategies/awea (checked 2026-10-15)
  ```
- `strategy_awesome.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/je-suis-tm/quant-trading (checked 2026-10-15)
  ```
- `strategy_benfelixtiming.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing (checked 2026-10-15)
  ```
- `strategy_bfsector.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice (checked 2026-10-15)
  ```
- `strategy_bollinger.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/je-suis-tm/quant-trading (checked 2026-10-15)
  ```
- `strategy_bondui1.py`:
  ```
  - Local PDF: none — web source, not archived; source investingforaliving.us (see CITATIONS in header) https://investingforaliving.us/2019/07/18/enhancing-returns-of-taa-bond-strategies/;https://investingforaliving.us/2019/08/06/adding-zero-yield-assets-to-taa-bond-strategies/ (checked 2026-10-15)
  ```
- `strategy_capitalmind_chase.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.capitalmind.in/podcasts/podcast-31-how-trend-following-can-make-buy-and-hold-better (checked 2026-10-15)
  ```
- `strategy_carlsonadapt6040.py`:
  ```
  - Local PDF: none — web source, not archived; source https://portfoliooptimizer.io/blog/tom-carlson-adaptive-60-40-portfolio-momentum-based-selection-of-stock-diversifiers/ https://portfoliooptimizer.io/blog/tom-carlson-adaptive-60-40-portfolio-momentum-based-selection-of-stock-diversifiers/ (checked 2026-10-15)
  ```
- `strategy_cashtranche.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/valuecodes/market-simulation-lab (checked 2026-10-15)
  ```
- `strategy_catbrake.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios (checked 2026-10-15)
  ```
- `strategy_cboe_optidx.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.cboe.com (checked 2026-10-15)
  ```
- `strategy_chimeric.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/chimeric-asset-allocation https://bestfolio.app/strategies/chimeric-asset-allocation (checked 2026-10-15)
  ```
- `strategy_commdualmom.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filtering/ https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filtering/ (checked 2026-10-15)
  ```
- `strategy_compositemomentum.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/composite-momentum https://bestfolio.app/strategies/composite-momentum (checked 2026-10-15)
  ```
- `strategy_conover.py`:
  ```
  - Local PDF: none — web source, not archived; source https://paperswithbacktest.com/api/paper/sector-rotation-and-monetary-conditions/pdf https://paperswithbacktest.com/api/paper/sector-rotation-and-monetary-conditions/pdf (checked 2026-10-15)
  ```
- `strategy_correlation.py`:
  ```
  - Local PDF: none — web source, not archived; source https://cssanalytics.wordpress.com/;https://daaport.com/strategy-varadi-min-correlation?lang=en;https://www.thierry-roncalli.com/;https://www.tobam.fr/ (checked 2026-10-15)
  ```
- `strategy_cpiaccel.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/using-inflation-data-for-systematic-gold-and-treasury-investment-strategies/ https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_crisisalpha.py`:
  ```
  - Local PDF: none — web source, not archived; source paperswithbacktest.com (2025-05-05) (checked 2026-10-15)
  ```
- `strategy_defensiverotation.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/defensive-rotation https://bestfolio.app/blog/ballast-sleeves-tactical-portfolio;https://bestfolio.app/strategies/defensive-rotation (checked 2026-10-15)
  ```
- `strategy_desert.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/desert-portfolio https://www.portfoliodb.com/portfolios/desert-portfolio (checked 2026-10-15)
  ```
- `strategy_dga.py`:
  ```
  - Local PDF: none — web source, not archived; source AllocateSmartly AllocateSmartly (checked 2026-10-15)
  ```
- `strategy_dmdualroc.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com (article id 6080; rules reproduced from https://quantpedia.com/active-dual-momentum-gtaa-strategy/ (checked 2026-10-15)
  ```
- `strategy_dms_triad.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/dms-triad https://bestfolio.app/strategies/dms-triad;— (checked 2026-10-15)
  ```
- `strategy_dmsbamboo.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/dms-bamboo https://bestfolio.app/strategies/dms-bamboo;https://bestfolio.app/strategies/dms-bamboo?variant=dms-bamboo-plus;https://bestfolio.app/strategies/dms-bamboo?variant=dms-bamboo-plus-plus (checked 2026-10-15)
  ```
- `strategy_dmsblends.py`:
  ```
  - Local PDF: none — web source, not archived; source https://dualmomentumsystems.com/strategies/permanent-portfolio-dms https://dualmomentumsystems.com/strategies/lowkey;https://dualmomentumsystems.com/strategies/permanent-portfolio-dms;https://dualmomentumsystems.com/strategies/quiet-compounding (checked 2026-10-15)
  ```
- `strategy_dmscarrier.py`:
  ```
  - Local PDF: none — web source, not archived; source https://dualmomentumsystems.com/strategies/carrier https://dualmomentumsystems.com/strategies/carrier (checked 2026-10-15)
  ```
- `strategy_dmscatalyst.py`:
  ```
  - Local PDF: none — web source, not archived; source https://dualmomentumsystems.com/strategies/catalyst https://dualmomentumsystems.com/strategies/catalyst (checked 2026-10-15)
  ```
- `strategy_dmsglobalnav.py`:
  ```
  - Local PDF: none — web source, not archived; source https://dualmomentumsystems.com/strategies/global-navigator https://dualmomentumsystems.com/strategies/global-navigator (checked 2026-10-15)
  ```
- `strategy_dmsltgain.py`:
  ```
  - Local PDF: none — web source, not archived; source https://dualmomentumsystems.com/strategies/lt-gain-200;https://dualmomentumsystems.com/strategies/lt-gain-300 (checked 2026-10-15)
  ```
- `strategy_dmstriadplusplus.py`:
  ```
  - Local PDF: none — web source, not archived; source https://dualmomentumsystems.com/blog/2022-05-07-tdl-and-the-triad-trio;https://dualmomentumsystems.com/strategies/triad/ (checked 2026-10-15)
  ```
- `strategy_dualgate.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/tqqq-tlt-dual-gate https://bestfolio.app/strategies/tqqq-tlt-dual-gate (checked 2026-10-15)
  ```
- `strategy_dualthrust.py`:
  ```
  - Local PDF: none — web source, not archived; source https://steemit.com/fmz/@fmz.com/implementation-of-dual-thrust-trading-algorithm-by-using-mylanguage-on-fmz-quant-platform (checked 2026-10-15)
  ```
- `strategy_dynamicmacro.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/dynamic-macro-allocation https://bestfolio.app/strategies/dynamic-macro-allocation (checked 2026-10-15)
  ```
- `strategy_econmoat.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.spglobal.com/spdji/ (checked 2026-10-15)
  ```
- `strategy_efaspyspread.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_efficiente.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/testing-efficiente-index/ (checked 2026-10-15)
  ```
- `strategy_electiondrift.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/trading-the-multi-asset-drift-around-u-s-elections/ https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_emus_spread.py`:
  ```
  - Local PDF: none — web source, not archived; source Quantpedia research article (2026) (checked 2026-10-15)
  ```
- `strategy_equity_pct.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.financialplanningassociation.org/ https://www.financialplanningassociation.org/;https://www.institutionalinvestor.com/article/2bsveqbi3jymvik6quz9c/portfolio/market-timing-is-back-in-the-hunt-for-investors;https://www.ukvalueinvestor.com/;n/a (checked 2026-10-15)
  ```
- `strategy_equitymanagedfutures.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/equity-managed-futures https://bestfolio.app/strategies/equity-managed-futures (checked 2026-10-15)
  ```
- `strategy_ern12.py`:
  ```
  - Local PDF: none — web source, not archived; source https://earlyretirementnow.com/2025/11/12/momentum-trend-following-swr-series-part-63/; https://github.com/wae505/momentum (checked 2026-10-15)
  ```
- `strategy_eydynamic.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/ https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/ (checked 2026-10-15)
  ```
- `strategy_fcfaristocrats.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.spglobal.com/spdji/ (checked 2026-10-15)
  ```
- `strategy_feargreed.py`:
  ```
  - Local PDF: none — web source, not archived; source https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit (checked 2026-10-15)
  ```
- `strategy_fidcycle.py`:
  ```
  - Local PDF: none — web source, not archived; source https://institutional.fidelity.com (checked 2026-10-15)
  ```
- `strategy_freefincal_dmma.py`:
  ```
  - Local PDF: none — web source, not archived; source https://freefincal.com/this-buy-high-sell-low-market-timing-strategy-surprisingly-works/ (checked 2026-10-15)
  ```
- `strategy_fxxsmr.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/how-to-build-mean-reversion-strategies-in-currencies/ https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_gayedlrs.py`:
  ```
  - Local PDF: none — web source, not archived; source Paper PDF in repo; https://github.com/whiplash9102/Long-run-signal-LRS-strategy (checked 2026-10-15)
  ```
- `strategy_gem_em.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum (checked 2026-10-15)
  ```
- `strategy_gemvolcap.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/donjuanbonbon/dual-momentum-bot (checked 2026-10-15)
  ```
- `strategy_ggce.py`:
  ```
  - Local PDF: none — web source, not archived; source https://grzegorz.link/momentum-enhanced (checked 2026-10-15)
  ```
- `strategy_goldbtc_dualmom.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/ https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/ (checked 2026-10-15)
  ```
- `strategy_goldxmomentum.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/gold-cross-asset-momentum/ https://allocatesmartly.com/gold-cross-asset-momentum/ (checked 2026-10-15)
  ```
- `strategy_gonzalez.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.linkedin.com/pulse/beating-buy-hold-tactical-allocation-model-built-signals-gonz%C3%A1lez-f7uve https://www.linkedin.com/pulse/beating-buy-hold-tactical-allocation-model-built-signals-gonz%C3%A1lez-f7uve (checked 2026-10-15)
  ```
- `strategy_gpmv.py`:
  ```
  - Local PDF: none — web source, not archived; source dualmomentumsystems.com dualmomentumsystems.com (checked 2026-10-15)
  ```
- `strategy_growthcycle.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/ggcem https://bestfolio.app/strategies/ggcem (checked 2026-10-15)
  ```
- `strategy_gscore.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.scribd.com/document/40907227/Mohanram-on-Winners-in-Growth (checked 2026-10-15)
  ```
- `strategy_haa_gold.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/haa https://bestfolio.app/strategies/haa (checked 2026-10-15)
  ```
- `strategy_haa_gold2x.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/haa https://bestfolio.app/strategies/haa (checked 2026-10-15)
  ```
- `strategy_haa_simple2x.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/haa https://allocatesmartly.com/nlx-finances-hybrid-asset-allocation-60-40/;https://bestfolio.app/strategies/haa (checked 2026-10-15)
  ```
- `strategy_heikinashi.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/je-suis-tm/quant-trading (checked 2026-10-15)
  ```
- `strategy_hfea_real.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.bogleheads.org/forum/viewtopic.php?t=272007 ;https://www.bogleheads.org/forum/viewtopic.php?t=272007 (checked 2026-10-15)
  ```
- `strategy_highswitch.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/faber-12m-high https://bestfolio.app/strategies/faber-12m-high (checked 2026-10-15)
  ```
- `strategy_holygrail.py`:
  ```
  - Local PDF: none — web source, not archived; source https://tradersmastermind.com/linda-raschke-trading-strategy/ https://tradersmastermind.com/linda-raschke-trading-strategy/ (checked 2026-10-15)
  ```
- `strategy_ichimoku.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/sakshamverma2030/algorithmic-trading-framework-in-crypto-python (checked 2026-10-15)
  ```
- `strategy_intramonth.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/sectoral-intramonth-momentum-cycle/ https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_jetsholiday.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/do-airline-stocks-take-off-around-u-s-holidays/ https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_kalmantrend.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quanterlab.com/research/a-stochastic-model-against-a-geometric-rule-the-kalman-filter-and-the-200-day QuanterLab Sep 2026 (checked 2026-10-15)
  ```
- `strategy_kda.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/ilya-kipnis-defensive-adaptive-asset-allocation/ https://allocatesmartly.com/ilya-kipnis-defensive-adaptive-asset-allocation/ (checked 2026-10-15)
  ```
- `strategy_keltner.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/fincell-xaviers/keltner-channels-indicator (checked 2026-10-15)
  ```
- `strategy_kissmomentum.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/kiss-momentum https://bestfolio.app/strategies/kiss-momentum (checked 2026-10-15)
  ```
- `strategy_lean_examples.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/QuantConnect/Lean/blob/master/Algorithm.Python/CapmAlphaRankingFrameworkAlgorithm.py;https://github.com/QuantConnect/Lean/blob/master/Algorithm.Python/ETFGlobalRotationAlgorithm.py (checked 2026-10-15)
  ```
- `strategy_madistance.py`:
  ```
  - Local PDF: none — web source, not archived; source https://aligrithm.com/moving-average-distance-the-technical-indicator-that-passed-the-cross-section/ (checked 2026-10-15)
  ```
- `strategy_magicquality.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quanterlab.com/research/one-half-of-the-magic-formula-beat-the-whole-thing-greenblatt-s-two-ranks-tested (checked 2026-10-15)
  ```
- `strategy_mamabear.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/mama-bear https://bestfolio.app/strategies/mama-bear (checked 2026-10-15)
  ```
- `strategy_margrabe.py`:
  ```
  - Local PDF: none — web source, not archived; source https://ideas.repec.org/a/eee/finana/v81y2022ics105752191830190x.html https://ideas.repec.org/a/eee/finana/v81y2022ics105752191830190x.html (checked 2026-10-15)
  ```
- `strategy_maxsharpe.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/ https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/ (checked 2026-10-15)
  ```
- `strategy_mctriplet.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/momentum-correlation-triplet https://bestfolio.app/strategies/momentum-correlation-triplet (checked 2026-10-15)
  ```
- `strategy_momentumseq.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.tradingview.com/script/mmrInMTp-Momentum-Sequence-Strategy-Herman/ (checked 2026-10-15)
  ```
- `strategy_movement.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/movement-capitals-composite-strategy-balancing-strategy-and-asset-risk/ https://allocatesmartly.com/movement-capitals-composite-strategy-balancing-strategy-and-asset-risk/ (checked 2026-10-15)
  ```
- `strategy_msci_condrebal.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.msci.com/index-methodology (checked 2026-10-15)
  ```
- `strategy_naaim.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.naaim.org/programs/naaim-exposure-index/ https://www.naaim.org/ (checked 2026-10-15)
  ```
- `strategy_newfound_duration.py`:
  ```
  - Local PDF: none — web source, not archived; source n/a (Newfound Research blog) https://blog.thinknewfound.com/2018/10/a-carry-trend-hedge-approach-to-duration-timing/amp/ (checked 2026-10-15)
  ```
- `strategy_ninesig.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/blog/kelly-signal-danger https://bestfolio.app/blog/9sig-deep-history-sma-override;https://bestfolio.app/blog/kelly-signal-danger (checked 2026-10-15)
  ```
- `strategy_nordea.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.slideshare.net/slideshow/presentacin-nordea-funds-experience-2016/67334287 (checked 2026-10-15)
  ```
- `strategy_novelltacticalbond.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/paul-novells-tactical-bond-strategy/ https://allocatesmartly.com/paul-novells-tactical-bond-strategy/ (checked 2026-10-15)
  ```
- `strategy_nr7.py`:
  ```
  - Local PDF: none — web source, not archived; source https://therobusttrader.com/title-nr7-trading-strategy-the-narrow-range-7-by-toby-crabel/ (checked 2026-10-15)
  ```
- `strategy_oops.py`:
  ```
  - Local PDF: none — web source, not archived; source https://brameshtechanalysis.com/2012/11/24/oops-trading-system/ https://brameshtechanalysis.com/2012/11/24/oops-trading-system/ (checked 2026-10-15)
  ```
- `strategy_pairedswitch.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn (checked 2026-10-15)
  ```
- `strategy_pairtrade.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/je-suis-tm/quant-trading (checked 2026-10-15)
  ```
- `strategy_papabear.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/papa-bear-portfolio https://www.portfoliodb.com/portfolios/papa-bear-portfolio (checked 2026-10-15)
  ```
- `strategy_parabolicsar.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/je-suis-tm/quant-trading (checked 2026-10-15)
  ```
- `strategy_percentilechannels.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/david-varadis-percentile-channels/ https://allocatesmartly.com/david-varadis-percentile-channels/ (checked 2026-10-15)
  ```
- `strategy_permgave.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/permanent-portfolio-gave https://bestfolio.app/strategies/permanent-portfolio-gave (checked 2026-10-15)
  ```
- `strategy_permlequeux.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/permanent-portfolio-lequeux https://bestfolio.app/strategies/permanent-portfolio-lequeux (checked 2026-10-15)
  ```
- `strategy_piardseasonality.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/ (seasonality archive) https://allocatesmartly.com/piards-annual-seasonality/ (checked 2026-10-15)
  ```
- `strategy_qtaasectors.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/sector-rotation https://bestfolio.app/strategies/sector-rotation (checked 2026-10-15)
  ```
- `strategy_quadrantstack.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/tqqq-quadrant-stack https://bestfolio.app/strategies/tqqq-quadrant-stack (checked 2026-10-15)
  ```
- `strategy_quantmom_fip.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.valuewalk.com/gray-vogel-quantitative-momentum/ (checked 2026-10-15)
  ```
- `strategy_quantpedia_gtaa.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/active-dual-momentum-gtaa-strategy/ (checked 2026-10-15)
  ```
- `strategy_quintswitch.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/quint-switching-filtered https://www.portfoliodb.com/portfolios/quint-switching-filtered (checked 2026-10-15)
  ```
- `strategy_rbreaker.py`:
  ```
  - Local PDF: none — web source, not archived; source https://medium.com/@emily19980210/r-breaker-for-stocks-forex-and-gold-how-to-turn-real-time-market-data-into-a-scalable-trading-pipeline (checked 2026-10-15)
  ```
- `strategy_rebalflow.py`:
  ```
  - Local PDF: none — web source, not archived; source https://concretumgroup.substack.com/p/can-we-exploit-predictable-institutional https://concretumgroup.substack.com/p/can-we-exploit-predictable-institutional (checked 2026-10-15)
  ```
- `strategy_reitseas.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/anomaly-based-trading-strategies-in-the-real-estate-sector-can-the-market-be-beaten/ https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_riskparitytf.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/taa-strategy-combining-risk-parity-trend-following/ (checked 2026-10-15)
  ```
- `strategy_riskpremia.py`:
  ```
  - Local PDF: none — web source, not archived; source https://pages.stern.nyu.edu/~adamodar/ https://pages.stern.nyu.edu/~adamodar/ (checked 2026-10-15)
  ```
- `strategy_robustaa.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/robust-asset-allocation-balanced https://www.portfoliodb.com/portfolios/robust-asset-allocation-aggressive;https://www.portfoliodb.com/portfolios/robust-asset-allocation-balanced (checked 2026-10-15)
  ```
- `strategy_rp3.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/rp3-trend-tilted-core https://bestfolio.app/strategies/rp3-trend-tilted-core (checked 2026-10-15)
  ```
- `strategy_rpgoldscv.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/schwoerer-rp-gold-scv https://bestfolio.app/strategies/schwoerer-rp-gold-scv (checked 2026-10-15)
  ```
- `strategy_rvolshifter.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/rvol-shifter https://bestfolio.app/strategies/rvol-shifter (checked 2026-10-15)
  ```
- `strategy_sacevs.py`:
  ```
  - Local PDF: none — web source, not archived; source https://cxoadvisory.com/value-strategy/ (tracked since 2015; backtest from Jul 2002) https://www.cxoadvisory.com/value-strategy/ (checked 2026-10-15)
  ```
- `strategy_saltydog.py`:
  ```
  - Local PDF: none — web source, not archived; source https://saltydog.zendesk.com/hc/en-gb/articles/360008905437-The-two-indicators-for-moving-your-money-a-significant-trend-and-out-performance (checked 2026-10-15)
  ```
- `strategy_sector_asalpha.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/sector-rotation-fama-french-alphas/ https://allocatesmartly.com/sector-rotation (checked 2026-10-15)
  ```
- `strategy_sector_blacklitterman.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/l3wisdang/black-litterman-sector-rotation https://github.com/l3wisdang/black-litterman-sector-rotation (checked 2026-10-15)
  ```
- `strategy_sector_finimize.py`:
  ```
  - Local PDF: none — web source, not archived; source https://finimize.com/content/strategies-update-december-2024-after-a-strong-month-time-to-shake-things-up (checked 2026-10-15)
  ```
- `strategy_sector_graph.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/saint-broseph/sector-rotation-via-graph-centrality (verified live; code public) (checked 2026-10-15)
  ```
- `strategy_sector_hec.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/flashlasagna/alternative-investments-sector-rotation-strategy (checked 2026-10-15)
  ```
- `strategy_sector_mg99.py`:
  ```
  - Local PDF: none — web source, not archived; source https://EconPapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290 https://EconPapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290 (checked 2026-10-15)
  ```
- `strategy_sector_varadi.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ (verified live) https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ (checked 2026-10-15)
  ```
- `strategy_sellinmay.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/category/taa-analysis/seasonality/ https://allocatesmartly.com/category/taa-analysis/seasonality/ (checked 2026-10-15)
  ```
- `strategy_sentiment_canary.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.aaii.com/sentimentsurvey https://www.aaii.com/sentimentsurvey;n/a (checked 2026-10-15)
  ```
- `strategy_sgtrend.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.sgtrendindex.com/ (checked 2026-10-15)
  ```
- `strategy_shareholder_yield.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.fool.com/investing/etf/2014/02/11/maximize-your-returns-with-shareholder-yield.aspx (checked 2026-10-15)
  ```
- `strategy_shootingstar.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/je-suis-tm/quant-trading (checked 2026-10-15)
  ```
- `strategy_shortinterest.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.finra.org/finra-data/browse-catalog/short-sale-volume-data/daily-short-sale-volume-files (checked 2026-10-15)
  ```
- `strategy_sigdays.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_siliconsatoshi.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/ https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/ (checked 2026-10-15)
  ```
- `strategy_soxlsoxspair.py`:
  ```
  - Local PDF: none — web source, not archived; source https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs (checked 2026-10-15)
  ```
- `strategy_spectralarb.py`:
  ```
  - Local PDF: none — web source, not archived; source https://aligrithm.com/stat-arb-is-a-clustering-problem-multi-view-spectral-any-signal/ - (checked 2026-10-15)
  ```
- `strategy_spfrecession.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/navigating-economic-downturns-with-survey-based-recession-indicators/ (checked 2026-10-15)
  ```
- `strategy_splitlookback.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/blog/five-momentum-strategies-1928 https://bestfolio.app/blog/five-momentum-strategies-1928 (checked 2026-10-15)
  ```
- `strategy_spycomp.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/paul-novells-bond-comp-tactical-bond-strategy/;https://allocatesmartly.com/paul-novells-flagship-strategy-spy-comp/ (checked 2026-10-15)
  ```
- `strategy_stockpick_pit.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.jstor.org/stable/2672906 (checked 2026-10-15)
  ```
- `strategy_stressreversal.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/short-term-correlated-stress-reversal-trading/ https://quantpedia.com/short-term-correlated-stress-reversal-trading/ (checked 2026-10-15)
  ```
- `strategy_sts.py`:
  ```
  - Local PDF: none — web source, not archived; source http://kirklindstrom.com/Charts/SyHardingMACD.html (checked 2026-10-15)
  ```
- `strategy_supplychain.py`:
  ```
  - Local PDF: none — web source, not archived; source J. Finance (2008); https://github.com/MauveAndromeda/Alpha-Research (checked 2026-10-15)
  ```
- `strategy_taylor3day.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.smbtraining.com/blog/the-taylor-rhythm (method https://www.smbtraining.com/blog/the-taylor-rhythm (checked 2026-10-15)
  ```
- `strategy_tdseq.py`:
  ```
  - Local PDF: none — web source, not archived; source https://oxfordstrat.com/indicators/td-sequential-2/ (checked 2026-10-15)
  ```
- `strategy_threeway.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis (checked 2026-10-15)
  ```
- `strategy_tqqqband.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/blog/taa-scoreboard-2026-09 https://bestfolio.app/blog/taa-scoreboard-2026-09;https://bestfolio.app/blog/volatility-scaled-trend-band (checked 2026-10-15)
  ```
- `strategy_tqqquptrend.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/tqqq-trend https://bestfolio.app/strategies/tqqq-trend (checked 2026-10-15)
  ```
- `strategy_treasuryreturns.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/predicting-treasury https://bestfolio.app/strategies/predicting-treasury (checked 2026-10-15)
  ```
- `strategy_trendbonds.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell (checked 2026-10-15)
  ```
- `strategy_trending_value.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.quant-investing.com/strategies/oshaughnessy-trending-value-investment-strategy (checked 2026-10-15)
  ```
- `strategy_trendycmacro.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-of-quantpedia/ https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-of-quantpedia/ (checked 2026-10-15)
  ```
- `strategy_trinity.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/trinity https://bestfolio.app/strategies/trinity (checked 2026-10-15)
  ```
- `strategy_triplet15x.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/momentum-correlation-triplet https://bestfolio.app/strategies/momentum-correlation-triplet (checked 2026-10-15)
  ```
- `strategy_turntuesday.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.tradequantixnewsletter.com/p/market-effect-research-turnaround https://www.tradequantixnewsletter.com/p/market-effect-research-turnaround (checked 2026-10-15)
  ```
- `strategy_uis.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.r-bloggers.com/2015/02/the-logical-invest-universal-invest-strategy-a-walk-forward-process-on-spy-and-tlt/ (checked 2026-10-15)
  ```
- `strategy_usdma.py`:
  ```
  - Local PDF: none — web source, not archived; source https://quantpedia.com/evaluating-long-term-performance-of-equities-bonds-and-commodities-relative-to-strength-of-the-us-dollar/) https://quantpedia.com/ (checked 2026-10-15)
  ```
- `strategy_utilrs.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/ https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/ (checked 2026-10-15)
  ```
- `strategy_v19d.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/rarejae/regime-engine/blob/HEAD/research/context/V19D_PRODUCTION_SPEC.md (checked 2026-10-15)
  ```
- `strategy_varadigrowthinflation.py`:
  ```
  - Local PDF: none — web source, not archived; source https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ (checked 2026-10-15)
  ```
- `strategy_verdad_countercyclical.py`:
  ```
  - Local PDF: none — web source, not archived; source https://verdadcap.com/archive/designing-a-countercyclical-strategy https://verdadcap.com/archive/designing-a-countercyclical-strategy (checked 2026-10-15)
  ```
- `strategy_vixburst.py`:
  ```
  - Local PDF: none — web source, not archived; source https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney (checked 2026-10-15)
  ```
- `strategy_vixshield.py`:
  ```
  - Local PDF: none — web source, not archived; source https://bestfolio.app/strategies/vix-shield https://bestfolio.app/strategies/vix-shield (checked 2026-10-15)
  ```
- `strategy_volweightedmom.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum-portfolio https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum-portfolio (checked 2026-10-15)
  ```
- `strategy_wdppo.py`:
  ```
  - Local PDF: none — web source, not archived; source https://github.com/vipvipvip/swingtraderandoptimizer (checked 2026-10-15)
  ```
- `strategy_yieldcurve.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.frbsf.org/research-and-insights/publications/economic-letter/2018/03/information-in-the-yield-curve-about-future-recessions https://www.frbsf.org/research-and-insights/publications/economic-letter/2018/03/information-in-the-yield-curve-about-future-recessions (checked 2026-10-15)
  ```
- `strategy_zakamulin_indrot.py`:
  ```
  - Local PDF: none — web source, not archived; source https://www.cxoadvisory.com/category/technical-trading/ (checked 2026-10-15)
  ```
- `strategy_bnpmom5.py`:
  ```
  - Local PDF: docs/literature/bnpparibas_undated_momentum5_index_brochure.pdf (obtained 2026-10-15 from https://momentum5index.bnpparibas.com/pdfDocuments/bnpparibas-momentum-5-index-brochure-1.pdf)
  ```
- `strategy_oshaughnessy_mlv.py`:
  ```
  - Local PDF: docs/literature/osam_2024_market_leaders_value_factsheet.pdf (obtained 2026-10-15 from https://www.osam.com/factsheets/)
  ```
- `strategy_sector_bcm.py`:
  ```
  - Local PDF: docs/literature/beaumont_undated_bcm_sector_rotation_brochure.pdf (obtained 2026-10-15 from https://etf.investbcm.com/hubfs/Brochures/BCM%20Sector%20Brochure.pdf)
  ```
- `strategy_sector_dorsey.py`:
  ```
  - Local PDF: docs/literature/lewis_2016_ups_downs_sector_rotation.pdf (obtained 2026-10-15 from https://docs.pro.dorseywright.us-east-1.aws.nasdaq.com/X/j/f/Xjfmu27UfLzGUoP5.pdf)
  ```
- `strategy_sector_rbi.py`:
  ```
  - Local PDF: docs/literature/rulesbased_2025_sector_rotation_factsheet.pdf (obtained 2026-10-15 from https://static.fmgsuite.com/media/documents/e99f9ab2-d4d4-411f-a2c2-7748adea3402.pdf)
  ```
- `strategy_52wkhigh.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Finance 59(5), pp. 313-336 (checked 2026-10-15)
  ```
- `strategy_absorption.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jpm.2011.37.4.112 https://doi.org/10.3905/jpm.2011.37.4.112 (checked 2026-10-15)
  ```
- `strategy_aggregate.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a ;https://doi.org/10.1093/rfs/15.5.1463 (checked 2026-10-15)
  ```
- `strategy_anomalyhedge.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jpm.2022.1.422 (checked 2026-10-15)
  ```
- `strategy_anomalyorient.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1016/j.jempfin.2023.101440 (checked 2026-10-15)
  ```
- `strategy_aqrsize.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://www.aqr.com/Insights/Research/Journal-Article/Size-Matters-If-You-Control-Your-Junk (checked 2026-10-15)
  ```
- `strategy_babcrash.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1016/j.jempfin.2024.101577 (checked 2026-10-15)
  ```
- `strategy_bll1992.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/j.1540-6261.1992.tb04686.x https://doi.org/10.1111/j.1540-6261.1992.tb04686.x (checked 2026-10-15)
  ```
- `strategy_breakbadtrend.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Financial Analysts Journal (via people.duke.edu) (checked 2026-10-15)
  ```
- `strategy_carrytsmom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Alternative Investments (2020) (checked 2026-10-15)
  ```
- `strategy_carter12.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Book (CreateSpace, Sep 2017); rules from secondary summaries (Jason Kelly review, DividendGrowthForum) (checked 2026-10-15)
  ```
- `strategy_commodityvalue.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jai.2020.1.107 (checked 2026-10-15)
  ```
- `strategy_concealedcarry.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Financial Economics (2024) (checked 2026-10-15)
  ```
- `strategy_crisisrot.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jpm.2022.1.379 (checked 2026-10-15)
  ```
- `strategy_crowddiv.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://www.econbiz.de/Record/questioning-the-wisdom-of-crowds-to-design-portfolio-diversification-strategies-zlotnikov-vadim/10014231015 https://doi.org/10.3905/jai.2022.1.178 (checked 2026-10-15)
  ```
- `strategy_downsideriskparity.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jpm.2022.1.379 (checked 2026-10-15)
  ```
- `strategy_earnings_breadth.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/j.1540-6261.1996.tb02670.x https://doi.org/10.1111/j.1540-6261.1996.tb02670.x (checked 2026-10-15)
  ```
- `strategy_earnrev.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (journal); summary consulted at https://blankcapitalresearch.com/learn/chan-jegadeesh-lakonishok-earnings-momentum (checked 2026-10-15)
  ```
- `strategy_elm.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://elmwealth.com/ https://elmwealth.com/;https://elmwealth.com/elms-strategy-in-the-journal-of-portfolio-management/ (checked 2026-10-15)
  ```
- `strategy_factormom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/jofi.13131 (checked 2026-10-15)
  ```
- `strategy_fastslow.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://jpm.pmresearch.com (paywalled); working PDF verified via https://doi.org/10.3905/jpm.2021.1.312 (checked 2026-10-15)
  ```
- `strategy_fko_voltime.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/0022-1082.00327 (2001); https://doi.org/10.1111/0022-1082.00327 (checked 2026-10-15)
  ```
- `strategy_gzkelly.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/j.1467-9965.1993.tb00038.x https://doi.org/10.1111/j.1467-9965.1993.tb00038.x (checked 2026-10-15)
  ```
- `strategy_hestonsadka.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Heston & Sadka (2008, JFE) (checked 2026-10-15)
  ```
- `strategy_idiomom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Empirical Finance 18(3), 506-521; via Kakushadze & Serur (2018) §3.7 (checked 2026-10-15)
  ```
- `strategy_indmom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (journal). (checked 2026-10-15)
  ```
- `strategy_inflationthreshold.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jai.2025.1.244 (checked 2026-10-15)
  ```
- `strategy_insider.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/0022-1082.00326 https://doi.org/10.1111/0022-1082.00326 (checked 2026-10-15)
  ```
- `strategy_ivol.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Finance 61(1), pp. 259-299 (checked 2026-10-15)
  ```
- `strategy_ivy_top3.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source — Book (Wiley, 2009) (checked 2026-10-15)
  ```
- `strategy_liqmom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (journal). (checked 2026-10-15)
  ```
- `strategy_longterm_reversal.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Finance 40(3), pp. 793-805 (checked 2026-10-15)
  ```
- `strategy_minervini.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (books) (checked 2026-10-15)
  ```
- `strategy_multifactor_risk.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1080/0015198x.2020.1756614 (checked 2026-10-15)
  ```
- `strategy_multiindicator.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Portfolio Management (2020) (checked 2026-10-15)
  ```
- `strategy_nrtz.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://fraser.stlouisfed.org/title/9029/item/716554 https://doi.org/10.1287/mnsc.2013.1838;https://fraser.stlouisfed.org/title/9029/item/716554 (checked 2026-10-15)
  ```
- `strategy_olps_classic.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source COLT 2006 / JMLR 2006;Journal of Artificial Intelligence Research 21 (2004) 579-594 (checked 2026-10-15)
  ```
- `strategy_olps_recent.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Complexity, vol. 2020, Art. ID 5956146; https://onlinelibrary.wiley.com/doi/10.1155/2020/5956146;HKU scholars-hub thesis; https://hub.hku.hk/handle/10722/332204;Paper citation (no open URL in docstring) (checked 2026-10-15)
  ```
- `strategy_paaa.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Finance Research Letters 32; DOI 10.1016/j.frl.2019.01.007 (checked 2026-10-15)
  ```
- `strategy_payout.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/j.1540-6261.2007.01216.x (checked 2026-10-15)
  ```
- `strategy_pead.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (journal). Secondary replications consulted via web search, (checked 2026-10-15)
  ```
- `strategy_prefomc.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/jofi.12196 (NBER draft: https://doi.org/10.1111/jofi.12196 (checked 2026-10-15)
  ```
- `strategy_preholiday.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1111/j.1540-6261.1990.tb03731.x https://doi.org/10.1111/j.1540-6261.1990.tb03731.x (checked 2026-10-15)
  ```
- `strategy_rangevoltiming.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jpm.2023.1.569 (checked 2026-10-15)
  ```
- `strategy_rtrc.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://www.pm-research.com/content/iijpormgmt/47/4/180 https://doi.org/10.3905/jpm.2021.1.206 (checked 2026-10-15)
  ```
- `strategy_sectorts.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Financial Analysts Journal 79(3) (checked 2026-10-15)
  ```
- `strategy_shorttrend.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3905/jpm.2020.1.186 (checked 2026-10-15)
  ```
- `strategy_sinalittle.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little (checked 2026-10-15)
  ```
- `strategy_sop.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1016/j.jfineco.2011.02.003 (working https://doi.org/10.1016/j.jfineco.2011.02.003 (checked 2026-10-15)
  ```
- `strategy_tco.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1080/14697688.2017.1357831 (checked 2026-10-15)
  ```
- `strategy_thinkv2.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a ;https://doi.org/10.2469/faj.v73.n4.4;https://doi.org/10.3905/jpm.2017.44.1.060;https://insight.factset.com/ (checked 2026-10-15)
  ```
- `strategy_tscsblend.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://www.pm-research.com/content/iijpormgmt/47/4/160 https://doi.org/10.3905/jpm.2021.1.312 (checked 2026-10-15)
  ```
- `strategy_turbulence.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.2469/faj.v66.n5.3 https://doi.org/10.2469/faj.v66.n5.3 (checked 2026-10-15)
  ```
- `strategy_turnmonth.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1016/0304-405X(87)90040-8 (checked 2026-10-15)
  ```
- `strategy_turtle_multi.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (books) (checked 2026-10-15)
  ```
- `strategy_vapswitch.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1016/j.jempfin.2025.101653 (checked 2026-10-15)
  ```
- `strategy_vcp.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source n/a (books). Secondary rule summaries consulted via web search, (checked 2026-10-15)
  ```
- `strategy_vixbackreentry.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.3390/jrfm12030113 (checked 2026-10-15)
  ```
- `strategy_vixbackward.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source JRFM 12(3), 113; DOI: 10.3390/jrfm12030113 (checked 2026-10-15)
  ```
- `strategy_volcarry.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Financial Analysts Journal (2026) (checked 2026-10-15)
  ```
- `strategy_volmanaged_multifactor.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://lbsresearch.london.edu/id/eprint/3716/ (working PDF Journal of Finance (Oct 2024) (checked 2026-10-15)
  ```
- `strategy_weekend.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1016/0304-405X(80)90021-5 (paywalled; https://doi.org/10.1016/0304-405X(80)90021-5 (checked 2026-10-15)
  ```
- `strategy_yccm.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://doi.org/10.1093/rof/rfae003 (checked 2026-10-15)
  ```
- `strategy_asymma.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source SSRN 2903855 (via Quantpedia) (checked 2026-10-15)
  ```
- `strategy_bac.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source Journal of Financial Economics 135(3); https://ssrn.com/abstract=2913508 (checked 2026-10-15)
  ```
- `strategy_brodt_regime.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5131498 (checked 2026-10-15)
  ```
- `strategy_durham.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2377379 (checked 2026-10-15)
  ```
- `strategy_fxhedge.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://ssrn.com/abstract=5047797 https://ssrn.com/abstract=5047797 (checked 2026-10-15)
  ```
- `strategy_highvix.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source SSRN 4477652 (checked 2026-10-15)
  ```
- `strategy_nightmom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://dx.doi.org/10.2139/ssrn.4139328 https://dx.doi.org/10.2139/ssrn.4139328 (checked 2026-10-15)
  ```
- `strategy_secmom.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source SSRN 3695892; https://ssrn.com/abstract=3695892 (checked 2026-10-15)
  ```
- `strategy_tfbeta.py`:
  ```
  - Local PDF: none — paywalled, not obtained; source https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4990063 https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4990063 (checked 2026-10-15)
  ```
- `strategy_200dmadefense.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_aca.py`:
  ```
  - Local PDF: none — unidentified; source — — (checked 2026-10-15)
  ```
- `strategy_accruals.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_adapmom.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_adaptive.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_adaptive_canary.py`:
  ```
  - Local PDF: none — unidentified; source n/a n/a (checked 2026-10-15)
  ```
- `strategy_adaptivemom.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original research) (checked 2026-10-15)
  ```
- `strategy_assetgrowth.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_asymmetric.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_attribselect.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_bearfade.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original research); components: Connors RSI(2), Bollinger %b (checked 2026-10-15)
  ```
- `strategy_bondclass_mom.py`:
  ```
  - Local PDF: none — unidentified; source n/a (synthesis) (checked 2026-10-15)
  ```
- `strategy_bondintl.py`:
  ```
  - Local PDF: none — unidentified; source n/a (synthesis) (checked 2026-10-15)
  ```
- `strategy_breadth.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_breakdown.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original research) (checked 2026-10-15)
  ```
- `strategy_canslim.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_carrymom2.py`:
  ```
  - Local PDF: none — unidentified; source none (no exact-titled paper identified in the open literature). - (checked 2026-10-15)
  ```
- `strategy_cefmarkov.py`:
  ```
  - Local PDF: none — unidentified; source - (checked 2026-10-15)
  ```
- `strategy_comcarry.py`:
  ```
  - Local PDF: none — unidentified; source n/a (synthesis) (checked 2026-10-15)
  ```
- `strategy_commsat.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_commsat_defrot.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_corrregime.py`:
  ```
  - Local PDF: none — unidentified; source n/a n/a (checked 2026-10-15)
  ```
- `strategy_creditime.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original) (checked 2026-10-15)
  ```
- `strategy_ctascratch.py`:
  ```
  - Local PDF: none — unidentified; source - (checked 2026-10-15)
  ```
- `strategy_darvas.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_defabsret.py`:
  ```
  - Local PDF: none — unidentified; source FAJ 2026 survey (checked 2026-10-15)
  ```
- `strategy_defcyc.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_defrot.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original synthesis) n/a (original) (checked 2026-10-15)
  ```
- `strategy_delongis.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_dfzweig.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_divstreak.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_dm3.py`:
  ```
  - Local PDF: none — unidentified; source — — (checked 2026-10-15)
  ```
- `strategy_dogsofthedow.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_donchian.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_downsidevol.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_elder.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ensemble_goc.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_equalrisk_factors.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_erptiming.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_faber_hysteresis.py`:
  ```
  - Local PDF: none — unidentified; source — Capital Spectator (Picerno) (checked 2026-10-15)
  ```
- `strategy_gh_credit.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_goldencross.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_goldmanbb.py`:
  ```
  - Local PDF: none — unidentified; source GS Global Investment Research (client-only; reconstructed from secondary coverage) (checked 2026-10-15)
  ```
- `strategy_goldsilver.py`:
  ```
  - Local PDF: none — unidentified; source n/a (synthesis) (checked 2026-10-15)
  ```
- `strategy_haavrp.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_hymom.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_investclock.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_istec.py`:
  ```
  - Local PDF: none — unidentified; source CFM fund disclosures (public descriptions) (checked 2026-10-15)
  ```
- `strategy_ivy.py`:
  ```
  - Local PDF: none — unidentified; source — — (checked 2026-10-15)
  ```
- `strategy_jpmduration.py`:
  ```
  - Local PDF: none — unidentified; source n/a (no public copy located; web search Oct 2026 found no Leaked PDF (unverifiable) (checked 2026-10-15)
  ```
- `strategy_kisssimple.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_kmeansregime.py`:
  ```
  - Local PDF: none — unidentified; source Quantitative Finance (2026) (checked 2026-10-15)
  ```
- `strategy_lazy.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ma_adaptive.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ma_envelope.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ma_guppy.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ma_hull.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ma_multitimeframe.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_ma_triple.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_macroholdings.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_mavote.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_maxddopt.py`:
  ```
  - Local PDF: none — unidentified; source - (checked 2026-10-15)
  ```
- `strategy_medianduration.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_momscale.py`:
  ```
  - Local PDF: none — unidentified; source n/a — (checked 2026-10-15)
  ```
- `strategy_multicanary.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_netnet.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_olps_ftl.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_olps_ktpt_scrp.py`:
  ```
  - Local PDF: none — unidentified; source FinOL benchmark (shenrun/finol); Data Mining and Knowledge Discovery;Paper citation (no open URL in docstring) (checked 2026-10-15)
  ```
- `strategy_olps_tco.py`:
  ```
  - Local PDF: none — unidentified; source IEEE; open ref impl Marigold/universal-portfolios universal/algos/rprt.py;SMU SIS research paper; open ref impl Marigold/universal-portfolios universal/algos/tco.py (checked 2026-10-15)
  ```
- `strategy_oshaughnessy.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_overnight.py`:
  ```
  - Local PDF: none — unidentified; source n/a (see header citations) (checked 2026-10-15)
  ```
- `strategy_pcp.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_piotroski.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_prepeak.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_profiler.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_qvm.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_rafidynamic.py`:
  ```
  - Local PDF: none — unidentified; source RAFI methodology (checked 2026-10-15)
  ```
- `strategy_robeco_dsa.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_rsi2.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_russelldms.py`:
  ```
  - Local PDF: none — unidentified; source — — (checked 2026-10-15)
  ```
- `strategy_sacems.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_sectordef.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_sentinel.py`:
  ```
  - Local PDF: none — unidentified; source n/a n/a (checked 2026-10-15)
  ```
- `strategy_skewtrade.py`:
  ```
  - Local PDF: none — unidentified; source - (checked 2026-10-15)
  ```
- `strategy_spillover.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_stockmom.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original research) (checked 2026-10-15)
  ```
- `strategy_stockmom2.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original research) (checked 2026-10-15)
  ```
- `strategy_stockmom3.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original research) (checked 2026-10-15)
  ```
- `strategy_stockpick.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_stress_ensemble.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_streversal.py`:
  ```
  - Local PDF: none — unidentified; source n/a (standard academic citations) (checked 2026-10-15)
  ```
- `strategy_trendfactor.py`:
  ```
  - Local PDF: none — unidentified; source Han, Zhou & Zhu (2016, RFS) (checked 2026-10-15)
  ```
- `strategy_tsmom_factor.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_ttmsqueeze.py`:
  ```
  - Local PDF: none — unidentified; source TradingView SQZMOM_LB (Pine Script) (checked 2026-10-15)
  ```
- `strategy_turtlesoup.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_virag.py`:
  ```
  - Local PDF: none — unidentified; source — — (checked 2026-10-15)
  ```
- `strategy_vixbottom.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_vixterm.py`:
  ```
  - Local PDF: none — unidentified; source n/a (synthesis) (checked 2026-10-15)
  ```
- `strategy_volofvol.py`:
  ```
  - Local PDF: none — unidentified; source n/a (original) (checked 2026-10-15)
  ```
- `strategy_volretro.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_volume2.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_vrp.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_waffr.py`:
  ```
  - Local PDF: none — unidentified; source Morningstar (2022) (checked 2026-10-15)
  ```
- `strategy_weinstein.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_xsmom.py`:
  ```
  - Local PDF: none — unidentified; source [identify] (checked 2026-10-15)
  ```
- `strategy_zweig.py`:
  ```
  - Local PDF: none — unidentified; source n/a (checked 2026-10-15)
  ```
- `strategy_carry.py`:
  ```
  - Local PDF: docs/literature/koijen-moskowitz-pedersen-vrugt-2012-carry-draft.pdf
  ```
- `strategy_dmrebound.py`:
  ```
  - Local PDF: docs/literature/daniel-moskowitz-2016-momentum-crashes-published.pdf
  ```
- `strategy_tutor_student_keller.py`:
  ```
  - Local PDF: docs/literature/choi-kim-2024-tutor-student.pdf
  ```
