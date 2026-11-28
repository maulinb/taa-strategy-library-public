# Literature download list (2026-10-15 PT)

Papers Maulin can download by hand to close the gaps in `docs/LITERATURE_GAPS.md`: the 72 paywalled/SSRN-blocked
sources plus the 10 open-access sources whose scripted download failed, plus one wrong-file fix.
Save each file in `docs/literature/` under the suggested name, then add a `Local PDF:` line to the strategy's SOURCE block.

**Priority.** None of the 82 sit behind HAA/BAA/VAA/DAA/PAA/ACA/DGA/Defense First — those papers are already in
`docs/literature/`. Tier 1 = tactical/asset-allocation, regime and timing strategies; Tier 2 = stock-level factor/anomaly,
online-portfolio-selection and calendar papers. Within a tier, free (open-access) items come first.

**Verification.** SSRN and MDPI return 403 to scripts, so links were checked by resolving the DOI through Crossref and
comparing titles (SSRN DOIs are `10.2139/ssrn.<id>`). ✅ = title confirmed or link resolved; ⚠️ = resolves but title differs;
❌ = could not check. Several DOIs in the repo pointed to the **wrong paper** and are corrected here (see Notes).

## Tier 0 — fix the wrong file

| Strategy | Paper | Best link | Free copy | Suggested filename | Check | Notes |
|---|---|---|---|---|---|---|
| `strategy_capevalue.py`, `strategy_intlvalue.py` | Faber (2012), *Global Value: Building Trading Models with the 10-Year CAPE* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2129474 | https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id2129474.pdf | faber_2012_global_value_10yr_cape.pdf | ✅ title confirmed (web search) | Repo cites SSRN **2129475**, which is a different paper — that's why `ssrn-2129475.pdf` is a Kenya politics article. Correct id is **2129474**; fix SOURCE URL and map row, replace the file. |

## Tier 1 — allocation, timing and regime strategies

| # | Strategy | Paper | Best link | Free copy | Suggested filename | Check | Notes |
|---|---|---|---|---|---|---|---|
| 1 | `strategy_cjtu_downside.py` | Chen, J.; Jiang, F.; Tu, J. (2014), *Dynamic Asset Allocation in Chinese Stock Market* | https://doi.org/10.3905/jpm.2014.41.5.071 | http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf | chen_2014_dynamic_asset_allocation_in_chinese.pdf | ✅ title confirmed (Crossref) | open access — retry; published as JPM 2015 "Asset Allocation in the Chinese Stock Market" |
| 2 | `strategy_cvar_dynamic.py` |  (2025), *Robustness of CVaR-Minimizing Dynamic Allocation: Evidence from Multi-Asset Portfolios Through 2025* | https://doi.org/10.3390/jrfm19090733 | https://www.mdpi.com/1911-8074/19/9/733/pdf | unknown_2025_robustness_of_cvar_minimizing_dynamic.pdf | ✅ title confirmed (Crossref) | open access — retry; open access |
| 3 | `strategy_huatai_sync.py` | Lin, X.; Liu, Z. (2017), *全球多市场择时配置初探 (A Preliminary Study on Global Multi-Market Timing Allocation)* | https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf |  | lin_2017_huatai_sync.pdf | ❌ not checked | open access — retry; free broker report, ~4.5MB+ download truncated |
| 4 | `strategy_portfolioinsurance.py` | Black & Perold / MDPI 2023 (1992), *Theory of CPPI / MDPI Risks 11(6):105* | https://www.mdpi.com/2227-9091/11/6/105/pdf |  | black_1992_theory_of_cppi_mdpi_risks.pdf | ✅ title confirmed (Crossref) | open access — retry; open access (MDPI Risks 11(6):105) |
| 5 | `strategy_treasurymedian.py` | Malhotra, Puppala & Pinsky (2026), *Duration Rotation in U.S. Treasury Fixed-Income ETFs: Evidence for a 'Median' Strategy (FinTech, MDPI)* | https://doi.org/10.3390/fintech5020029 | https://www.mdpi.com/2674-1032/5/2/29/pdf | malhotra_2026_duration_rotation_in_u_s.pdf | ✅ title confirmed (Crossref) | open access — retry; open access |
| 6 | `strategy_absorption.py` | Kritzman Li Page & Rigobon (2011), *Principal Components as a Measure of Systemic Risk* | https://doi.org/10.3905/jpm.2011.37.4.112 |  | page_2011_principal_components_as_a_measure.pdf | ✅ title confirmed (Crossref) |  |
| 7 | `strategy_asymma.py` | Chu (2017), *Asymmetric-MA crossover* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2903855 |  | chu_2017_asymmetric_ma_crossover.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Asymmetry between Uptrend and Downtrend Identification: A Tale of Movi" — confirm |
| 8 | `strategy_breakbadtrend.py` | Goulding, Harvey & Mazzoleni (2023), *Breaking Bad Trends* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3594888 |  | goulding_2023_breaking_bad_trends.pdf | ✅ title confirmed (Crossref) |  |
| 9 | `strategy_brodt_regime.py` | Brodt (2025), *Macro Regime-Based Factor Timing* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5131498 |  | brodt_2025_macro_regime_based_factor_timing.pdf | ❌ not checked (SSRN blocks scripts; id from repo) |  |
| 10 | `strategy_carrytsmom.py` | Molyboga et al. (2020), *Carry + TS Momentum conditioned on basis sign* | https://doi.org/10.3905/jai.2020.1.106 |  | molyboga_2020_carry_ts_momentum_conditioned_on.pdf | ✅ title confirmed (Crossref) | "Carry and Time-Series Momentum: A Match Made in Heaven" — confirm |
| 11 | `strategy_carter12.py` | David Alan Carter (2017), *The 12% Solution* | — (book / no DOI) |  | carter_2017_the_12_solution.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 12 | `strategy_commodityvalue.py` | Markwat, Quist & Zomerdijk (2020), *Value Investing for Commodities* | https://doi.org/10.3905/jai.2020.1.107 |  | markwat_2020_value_investing_for_commodities.pdf | ✅ title confirmed (Crossref) |  |
| 13 | `strategy_concealedcarry.py` | Andrews et al. (2024), *Concealed Carry* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3743205 |  | andrews_2024_concealed_carry.pdf | ✅ title confirmed (Crossref) |  |
| 14 | `strategy_crisisrot.py` | Sharma et al. (2022), *Sector Rotation in Times of Crises* | https://doi.org/10.3905/jpm.2022.1.379 |  | sharma_2022_sector_rotation_in_times_of.pdf | ✅ title confirmed (Crossref) |  |
| 15 | `strategy_downsideriskparity.py` | Luo et al. (2022), *Downside Risk Parity* | https://doi.org/10.3905/jpm.2022.1.332 |  | luo_2022_downside_risk_parity.pdf | ✅ title confirmed (Crossref) | repo cites crisisrot DOI; corrected (Downside Risk-Parity Portfolio) |
| 16 | `strategy_durham.py` | J. Benson Durham (2013), *Momentum and the Term Structure of Interest Rates* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2377379 |  | durham_2013_momentum_and_the_term_structure.pdf | ✅ title confirmed (Crossref) |  |
| 17 | `strategy_elm.py` | White & Haghani 2025 (2025), *Elm Market Navigator whitepaper* | — (book / no DOI) |  | white_2025_elm_market_navigator_whitepaper.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 18 | `strategy_fastslow.py` | Cheng et al. (2021), *Trending Fast and Slow* | https://doi.org/10.3905/jpm.2021.1.312 |  | cheng_2021_trending_fast_and_slow.pdf | ✅ title confirmed (Crossref) |  |
| 19 | `strategy_fko_voltime.py` | Jeff Fleming & Chris Kirby & Barbara Ostdiek (2001/2003), *The Economic Value of Volatility Timing (JF 2001); ... Using Realized Volatility (JFE 2003)* | https://doi.org/10.1111/0022-1082.00327 |  | fleming_2001_the_economic_value_of_volatility.pdf | ✅ title confirmed (Crossref) |  |
| 20 | `strategy_fxhedge.py` | Castro et al. (2024), *Best Strategies for FX Hedging* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5047797 |  | castro_2024_best_strategies_for_fx_hedging.pdf | ✅ title confirmed (Crossref) |  |
| 21 | `strategy_gzkelly.py` | Grossman & Zhou (1993), *Optimal Investment Strategies for Controlling Drawdowns (MF)* | https://doi.org/10.1111/j.1467-9965.1993.tb00044.x |  | grossman_1993_optimal_investment_strategies_for_controlling.pdf | ✅ title confirmed (Crossref) | repo DOI tb00038 is a different paper; corrected |
| 22 | `strategy_highvix.py` | Bansal & Stivers (2023), *Time-Varying Equity Premia with a High-VIX Threshold and Sentiment* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4477652 |  | bansal_2023_time_varying_equity_premia_with.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Predicting the Equity Premium with a High-Threshold Risk Level and the" — confirm |
| 23 | `strategy_inflationthreshold.py` | Valadkhani, O'Mahony & Marashdeh (2025), *Inflation Threshold Sector Rotation* | https://doi.org/10.3905/jai.2025.1.244 |  | valadkhani_2025_inflation_threshold_sector_rotation.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "An Analysis of Inflation Threshold Effects on Sectoral Equity Returns:" — confirm |
| 24 | `strategy_ivy_top3.py` | Mebane T. Faber & Eric W. Richardson (2009), *The Ivy Portfolio (Wiley) — Global Tactical Asset Allocation* | — (book / no DOI) |  | faber_2009_the_ivy_portfolio_global_tactical.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 25 | `strategy_multiindicator.py` | Schnetzer (2020), *How Good Is TAA Using Standard Indicators?* | https://doi.org/10.3905/jpm.2020.1.145 |  | schnetzer_2020_how_good_is_taa_using.pdf | ✅ title confirmed (Crossref) |  |
| 26 | `strategy_nrtz.py` | Neely, Rapach, Tu & Zhou (2010/2014), *Out-of-Sample Equity Premium Prediction: Fundamental vs. Technical Analysis / Forecasting the Equity Risk Premium: The Role of Technical Indicators* | https://doi.org/10.1287/mnsc.2013.1838 |  | neely_2010_out_of_sample_equity_premium.pdf | ✅ title confirmed (Crossref) |  |
| 27 | `strategy_paaa.py` | Bellu & Conversano (2020), *Protected Adaptive Asset Allocation* | https://doi.org/10.1016/j.frl.2019.01.007 |  | bellu_2020_protected_adaptive_asset_allocation.pdf | ✅ title confirmed (Crossref) |  |
| 28 | `strategy_prefomc.py` | Lucca, D. O.; Moench, E. (2015), *The Pre-FOMC Announcement Drift* | https://doi.org/10.1111/jofi.12196 |  | lucca_2015_the_pre_fomc_announcement_drift.pdf | ✅ title confirmed (Crossref) |  |
| 29 | `strategy_rangevoltiming.py` | Lehnert (2023), *Range-Based Volatility Timing* | https://doi.org/10.3905/jpm.2023.1.569 |  | lehnert_2023_range_based_volatility_timing.pdf | ✅ title confirmed (Crossref) |  |
| 30 | `strategy_rtrc.py` | Pelaez (2021), *Tactical Asset Allocation with the Relative Total Return CAPE* | https://doi.org/10.3905/jpm.2021.1.206 |  | pelaez_2021_tactical_asset_allocation_with_the.pdf | ✅ title confirmed (Crossref) |  |
| 31 | `strategy_sectorts.py` | Park & Newaz (2023), *Time-Series Predictability for Sector Investing* | https://doi.org/10.1080/0015198x.2023.2208028 |  | park_2023_time_series_predictability_for_sector.pdf | ✅ title confirmed (Crossref) | ✅ covered — FAJ OA PDF in docs/literature/ (2026-10-15) |
| 32 | `strategy_shorttrend.py` | Molyboga, Swedroe & Qian (2020), *Short-Term Trend: A Jewel Hidden in Daily Returns* | https://doi.org/10.3905/jpm.2020.1.186 |  | molyboga_2020_short_term_trend_a_jewel.pdf | ✅ title confirmed (Crossref) |  |
| 33 | `strategy_sinalittle.py` | Asness, Ilmanen & Maloney (AQR) (2017), *Market Timing: Sin a Little* | https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little |  | asness_2017_market_timing_sin_a_little.pdf | ✅ link resolves (HTTP 200) | AQR page (free PDF with registration); JOIM 2017 |
| 34 | `strategy_sop.py` | Miguel A. Ferreira & Pedro Santa-Clara (2011), *Forecasting Stock Market Returns: The Sum of the Parts is More than the Whole (JFE)* | https://doi.org/10.1016/j.jfineco.2011.02.003 |  | ferreira_2011_forecasting_stock_market_returns_the.pdf | ✅ title confirmed (Crossref) |  |
| 35 | `strategy_tfbeta.py` | Braun, Hoffstein & Jablecki (2025), *In Pursuit of Trend-Following Beta* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4990063 |  | braun_2025_in_pursuit_of_trend_following.pdf | ✅ title confirmed (Crossref) |  |
| 36 | `strategy_tscsblend.py` | Schmid & Wirth (2021), *Optimal Allocation to Time-Series and Cross-Sectional Momentum* | https://doi.org/10.3905/jpm.2021.1.213 |  | schmid_2021_optimal_allocation_to_time_series.pdf | ✅ title confirmed (Crossref) | repo cites Trending Fast and Slow DOI; corrected |
| 37 | `strategy_turbulence.py` | Kritzman & Li (2010), *Skulls Financial Turbulence and Risk Management* | https://doi.org/10.2469/faj.v66.n5.3 |  | kritzman_2010_skulls_financial_turbulence_and_risk.pdf | ✅ title confirmed (Crossref) |  |
| 38 | `strategy_vixbackreentry.py` | Fassas & Hourvouliades / Maulin (2019), *VIX Futures as a Market Timing Indicator* | https://doi.org/10.3390/jrfm12030113 | https://www.mdpi.com/1911-8074/12/3/113/pdf | fassas_2019_vix_futures_as_a_market.pdf | ✅ title confirmed (Crossref) | open access |
| 39 | `strategy_vixbackward.py` | Fassas & Hourvouliades (2019), *VIX Futures as a Market Timing Indicator* | https://doi.org/10.3390/jrfm12030113 | https://www.mdpi.com/1911-8074/12/3/113/pdf | fassas_2019_vix_futures_as_a_market.pdf | ✅ title confirmed (Crossref) | open access; same PDF as vixbackreentry |
| 40 | `strategy_volcarry.py` | Khalfallah & Tessaromatis (2026), *Volatility Carry Strategies Across Global Asset Classes* | https://doi.org/10.1080/0015198x.2026.2726134 |  | khalfallah_2026_volatility_carry_strategies_across_global.pdf | ✅ title confirmed (Crossref) |  |
| 41 | `strategy_volmanaged_multifactor.py` | DeMiguel et al. (2024), *A Multifactor Perspective on Volatility-Managed Portfolios* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3982504 |  | demiguel_2024_a_multifactor_perspective_on_volatility.pdf | ✅ title confirmed (Crossref) |  |
| 42 | `strategy_yccm.py` | Sihvonen (2024), *Yield Curve Momentum* | https://doi.org/10.1093/rof/rfae003 |  | sihvonen_2024_yield_curve_momentum.pdf | ✅ title confirmed (Crossref) |  |

## Tier 2 — factor, anomaly, OLPS and calendar papers

| # | Strategy | Paper | Best link | Free copy | Suggested filename | Check | Notes |
|---|---|---|---|---|---|---|---|
| 1 | `strategy_lethalcombo.py` | Fama & French; Fama; Daniel, Hirshleifer & Sun (2015/2016/2020), *A five-factor asset pricing model (FF 2015); Choosing Factors (Fama 2016); Short- and Long-Horizon Behavioral Factors (DHS 2020)* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2668236 | https://faculty.chicagobooth.edu/-/media/faculty/eugene-fama/teaching/private/readings/choosing-factors.pdf | fama_2015_a_five_factor_asset_pricing.pdf | ✅ title confirmed (Crossref) | open access — retry; Fama & French "Choosing Factors"; FF5 = 10.1016/j.jfineco.2014.10.010 |
| 2 | `strategy_olps_extended.py` | Bin Li, Steven C. H. Hoi, Vivekanand Gopalkrishnan (2011), *CORN: Correlation-driven Nonparametric Learning Approach for Portfolio Selection* | https://doi.org/10.1145/1961189.1961193 |  | li_2011_corn_correlation_driven_nonparametric_learning.pdf | ⚠️ DOI resolves, title differs — confirm | open access — retry; CORN (Li, Hoi & Gopalkrishnan 2011) |
| 3 | `strategy_olps_finol.py` | Zhao-Rong Lai & Dao-Qing Dai & Chuan-Xian Ren & Ke-Kun Huang (2017/2018), *A Peak Price Tracking-Based Learning System for Portfolio Selection* | https://doi.org/10.1109/tnnls.2017.2705658 |  | lai_2017_a_peak_price_tracking_based.pdf | ✅ title confirmed (Crossref) | open access — retry |
| 4 | `strategy_riskconscious.py` | Sharifa Dafer Alqarni, Mehdi Mrad, Munevver Mine Subasi (2026), *Risk-Conscious and Investor-Centric Stock Portfolio Optimization Models* | https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf |  | alqarni_2026_risk_conscious_and_investor_centric.pdf | ❌ not checked | open access — retry; free; failed from script |
| 5 | `strategy_syyshort.py` | Stambaugh, Yu & Yuan (2015), *Arbitrage Asymmetry and the Idiosyncratic Volatility Puzzle* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2155491 | https://www.nber.org/papers/w18560 | stambaugh_2015_arbitrage_asymmetry_and_the_idiosyncratic.pdf | ✅ title confirmed (Crossref) | open access — retry |
| 6 | `strategy_52wkhigh.py` | George & Hwang (2004), *The 52-Week High and Momentum Investing* | https://doi.org/10.1111/j.1540-6261.2004.00695.x |  | george_2004_the_52_week_high_and.pdf | ✅ title confirmed (Crossref) |  |
| 7 | `strategy_aggregate.py` | Aggregation (2026), *Bates-Granger forecast combination (1969)* | — (book / no DOI) |  | aggregation_2026_bates_granger_forecast_combination.pdf | ❌ not checked | repo DOI 10.1093/rfs/15.5.1463 not registered; source unclear (Bates & Granger 1969 = 10.1057/jors.1969.103) |
| 8 | `strategy_anomalyhedge.py` | Elkamhi, Lee & Salerno (2022), *Financial Anomalies as Portfolio Hedge* | https://doi.org/10.3905/jpm.2022.1.422 |  | elkamhi_2022_financial_anomalies_as_portfolio_hedge.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Financial Anomalies in Asset Allocation: Risk Mitigation with Cross-Se" — confirm |
| 9 | `strategy_anomalyorient.py` | Anginer, Ray, Seyhun & Xu (2024), *Expensive anomalies and the cross-section of returns (title reconstructed from abstract)* | https://doi.org/10.1016/j.jempfin.2023.101440 |  | anginer_2024_expensive_anomalies_and_the_cross.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Expensive anomalies" — confirm |
| 10 | `strategy_aqrsize.py` | Asness et al. (2018), *Size Matters, If You Control Your Junk* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2632685 |  | asness_2018_size_matters_if_you_control.pdf | ✅ title confirmed (Crossref) |  |
| 11 | `strategy_babcrash.py` | Xu (2025), *Beta crashes in betting-against-beta (title reconstructed from abstract)* | https://doi.org/10.1016/j.jempfin.2024.101577 |  | xu_2025_beta_crashes_in_betting_against.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Market neutrality and beta crashes" — confirm |
| 12 | `strategy_bac.py` | Asness, Frazzini, Gormsen & Pedersen (2020), *Betting Against Correlation: Testing Theories of the Low-Risk Effect* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2913508 |  | asness_2020_betting_against_correlation_testing_theories.pdf | ✅ title confirmed (Crossref) |  |
| 13 | `strategy_bll1992.py` | Brock, W.; Lakonishok, J.; LeBaron, B. (1992), *Simple Technical Trading Rules and the Stochastic Properties of Stock Returns* | https://doi.org/10.1111/j.1540-6261.1992.tb04681.x |  | brock_1992_simple_technical_trading_rules_and.pdf | ✅ title confirmed (Crossref) | repo DOI tb04686 is a different paper; corrected |
| 14 | `strategy_crowddiv.py` | Zlotnikov et al. (2022), *Questioning the Wisdom of Crowds to Design Portfolio Diversification Strategies* | https://doi.org/10.3905/pa.2023.jaipa068 |  | zlotnikov_2022_questioning_the_wisdom_of_crowds.pdf | ✅ title confirmed (Crossref) |  |
| 15 | `strategy_earnings_breadth.py` | Womack; Chan, Jegadeesh & Lakonishok (1996), *Security Analysts' Earnings Forecasts; Momentum Strategies* | https://doi.org/10.1111/j.1540-6261.1996.tb05222.x | https://www.nber.org/papers/w5375 | womack_1996_security_analysts_earnings_forecasts.pdf | ✅ title confirmed (Crossref) | repo DOI tb02670 not registered; corrected |
| 16 | `strategy_earnrev.py` | Chan, Jegadeesh & Lakonishok (1996), *Momentum Strategies* | https://doi.org/10.1111/j.1540-6261.1996.tb05222.x | https://www.nber.org/papers/w5375 | chan_1996_momentum_strategies.pdf | ✅ title confirmed (Crossref) |  |
| 17 | `strategy_factormom.py` | Sina Ehsani & Juhani T. Linnainmaa (2022), *Factor Momentum and the Momentum Factor* | https://doi.org/10.1111/jofi.13131 |  | ehsani_2022_factor_momentum_and_the_momentum.pdf | ✅ title confirmed (Crossref) |  |
| 18 | `strategy_hestonsadka.py` | Heston & Sadka (2008), *Seasonality in the Cross-Section of Stock Returns* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=687022 |  | heston_2008_seasonality_in_the_cross_section.pdf | ✅ title confirmed (Crossref) |  |
| 19 | `strategy_idiomom.py` | Blitz, Huij & Martens (2011), *Residual Momentum* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2319861 |  | blitz_2011_residual_momentum.pdf | ✅ title confirmed (Crossref) |  |
| 20 | `strategy_indmom.py` | Moskowitz & Grinblatt (1999), *Do Industries Explain Momentum?* | https://doi.org/10.1111/0022-1082.00146 |  | moskowitz_1999_do_industries_explain_momentum.pdf | ✅ title confirmed (Crossref) |  |
| 21 | `strategy_insider.py` | Lakonishok & Lee (2001), *Are Insiders' Trades Informative?* | https://doi.org/10.1093/rfs/14.1.79 | https://www.nber.org/papers/w6656 | lakonishok_2001_are_insiders_trades_informative.pdf | ✅ title confirmed (Crossref) | repo DOI 0022-1082.00326 is a different paper; published in RFS 2001 |
| 22 | `strategy_ivol.py` | Ang, Hodrick, Xing & Zhang (2006), *The Cross-Section of Volatility and Expected Returns* | https://doi.org/10.1111/j.1540-6261.2006.00836.x | https://www.nber.org/papers/w10852 | ang_2006_the_cross_section_of_volatility.pdf | ✅ title confirmed (Crossref) |  |
| 23 | `strategy_liqmom.py` | Jegadeesh & Titman + original liquidity filter (2026), ** | — (book / no DOI) |  | jegadeesh_2026_liqmom.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 24 | `strategy_longterm_reversal.py` | De Bondt & Thaler (1985), *Does the Stock Market Overreact?* | https://doi.org/10.2307/2327804 |  | bondt_1985_does_the_stock_market_overreact.pdf | ✅ title confirmed (Crossref) |  |
| 25 | `strategy_minervini.py` | Mark Minervini (2013), ** | — (book / no DOI) |  | minervini_2013_minervini.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 26 | `strategy_multifactor_risk.py` | Clarke, de Silva & Thorley (2020), *Optimal Multifactor Portfolios and the Active Risk Target* | https://doi.org/10.1080/0015198x.2020.1756614 |  | clarke_2020_optimal_multifactor_portfolios_and_the.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title is "Risk Management and the Optimal Combination of Equity Market Factors" (Clarke, de Silva & Thorley) — update SOURCE title |
| 27 | `strategy_nightmom.py` | Victor Haghani, Vladimir Ragulin & Richard Dewey (2024), *Night Moves: Is the Overnight Drift the Grandmother of All Market Anomalies? (JoIM 22(2); SSRN 2022; Markowitz Award 2024)* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4139328 |  | haghani_2024_night_moves_is_the_overnight.pdf | ✅ title confirmed (Crossref) |  |
| 28 | `strategy_olps_classic.py` | Allan Borodin & Ran El-Yaniv & Vincent Gogan (2004), *Can We Learn to Beat the Best Stock?* | https://doi.org/10.1613/jair.1336 |  | borodin_2004_can_we_learn_to_beat.pdf | ✅ title confirmed (Crossref) |  |
| 29 | `strategy_olps_recent.py` | (Complexity authors) (2020), *A Novel Online Portfolio Selection Strategy with Multiperiodical Asymmetric Mean Reversion* | https://doi.org/10.1155/2020/5956146 |  | authors_2020_a_novel_online_portfolio_selection.pdf | ✅ title confirmed (Crossref) |  |
| 30 | `strategy_payout.py` | Boudoukh, Michaely, Richardson & Roberts (2007), *On the Importance of Measuring Payout Yield: Implications for Asset Pricing* | https://doi.org/10.1111/j.1540-6261.2007.01226.x | https://www.nber.org/papers/w10651 | boudoukh_2007_on_the_importance_of_measuring.pdf | ✅ title confirmed (Crossref) | repo DOI 01216 is a different paper; verify JF DOI on page |
| 31 | `strategy_pead.py` | Bernard & Thomas (1989), *Post-Earnings-Announcement Drift: Delayed Price Response or Risk Premium?* | https://doi.org/10.2307/2491062 |  | bernard_1989_post_earnings_announcement_drift_delayed.pdf | ✅ title confirmed (Crossref) |  |
| 32 | `strategy_preholiday.py` | Ariel, R. A. (1990), *High Stock Returns before Holidays: Existence and Evidence on Possible Causes* | https://doi.org/10.1111/j.1540-6261.1990.tb03731.x |  | ariel_1990_high_stock_returns_before_holidays.pdf | ✅ title confirmed (Crossref) |  |
| 33 | `strategy_secmom.py` | Antonio Piras (2020), *Concentrated Portfolios of Momentum Stocks* | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3695892 |  | piras_2020_concentrated_portfolios_of_momentum_stocks.pdf | ✅ title confirmed (Crossref) |  |
| 34 | `strategy_tco.py` | TCO paper (Quant. Finance 2017) (2017), *Transaction cost optimization for online portfolio selection* | https://doi.org/10.1080/14697688.2017.1357831 |  | unknown_2017_transaction_cost_optimization_for_online.pdf | ✅ title confirmed (Crossref) |  |
| 35 | `strategy_thinkv2.py` | Thinking v2 (2026), *Holdings-overlap penalized selection* | https://doi.org/10.2469/faj.v73.n4.4 |  | v_2026_holdings_overlap_penalized_selection.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Time to Change Your Investment Model" — confirm |
| 36 | `strategy_turnmonth.py` | Ariel; Lakonishok & Smidt (1987; 1988), *A Monthly Effect in Stock Returns; Are Seasonal Anomalies Real? A Ninety-Year Perspective* | https://doi.org/10.1016/0304-405X(87)90066-3 |  | ariel_1987_a_monthly_effect_in_stock.pdf | ✅ title confirmed (Crossref) | repo DOI 87)90040-8 not found; Ariel 1987 corrected; also Lakonishok & Smidt 1988 10.1093/rfs/1.4.403 |
| 37 | `strategy_turtle_multi.py` | Faith, C.; Covel, M. W. (2007), *Way of the Turtle / The Complete TurtleTrader* | — (book / no DOI) |  | faith_2007_way_of_the_turtle_the.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 38 | `strategy_vapswitch.py` | Ghazi, Schneider & Strauss (2025), *Volatility-amplified pessimism and the momentum anomaly (title reconstructed from abstract)* | https://doi.org/10.1016/j.jempfin.2025.101653 |  | ghazi_2025_volatility_amplified_pessimism_and_the.pdf | ⚠️ DOI resolves, title differs — confirm | DOI title differs: "Momentum is still there conditional on volatility-amplified pessimism" — confirm |
| 39 | `strategy_vcp.py` | Mark Minervini (2013), ** | — (book / no DOI) |  | minervini_2013_vcp.pdf | ❌ not checked | book/whitepaper — buy or library; no DOI |
| 40 | `strategy_weekend.py` | French, Kenneth R. (1980), *Stock Returns and the Weekend Effect* | https://doi.org/10.1016/0304-405X(80)90021-5 |  | french_1980_stock_returns_and_the_weekend.pdf | ✅ title confirmed (Crossref) |  |

## Counts

- Items: 82 strategies (72 paywalled/SSRN + 10 failed open-access) + 1 wrong-file fix
- Tier 1: 42; Tier 2: 40
- Link verified: 61; title differs: 10; not checked / no link: 11


## Status update — 2026-10-15 PT (after Maulin's uploads)

**Uploaded by Maulin on main (`7b35171`, 14 PDFs, covers 15 list items):** Tier 0 CAPE fix (`SSRN-id2129474.pdf`); Tier 1 #1, #2, #4, #5, #7, #8, #13, #16, #20, #22, #33, #38/#39 (same paper), #41.

**Found free legal copies — committed to `docs/literature/` on this branch (20 PDFs, 21 items):**

| List # | Strategy | File | Source (verified HTTP 200 PDF) |
|---|---|---|---|
| T1-3 | huatai_sync | lin_2017_huatai_sync.pdf | Huatai Securities (publisher) |
| T1-6 | absorption | page_2011_principal_components_as_a_measure.pdf | MIT Sloan WP 4785-10 — https://web.mit.edu/finlunch/Fall10/PCASystemicRisk.pdf |
| T1-19 | fko_voltime | fleming_2001_the_economic_value_of_volatility.pdf | Author homepage (Rice) — https://www.ruf.rice.edu/~jfleming/pub/jf0102.pdf (JF 2001 only; JFE 2003 still missing) |
| T1-26 | nrtz | neely_2014_forecasting_equity_risk_premium_technical.pdf | St. Louis Fed WP 2010-008H — https://files.stlouisfed.org/files/htdocs/wp/2010/2010-008.pdf |
| T1-28 | prefomc | lucca_2015_the_pre_fomc_announcement_drift.pdf | NY Fed Staff Report 512 |
| T1-34 | sop | ferreira_2011_forecasting_stock_market_returns_the.pdf | NBER w14571 |
| T1-42 | yccm | sihvonen_2024_yield_curve_momentum.pdf | Bank of Finland DP 15/2021 |
| T2-5 | syyshort | stambaugh_2015_arbitrage_asymmetry_and_the_idiosyncratic.pdf | NBER w18560 |
| T2-6 | 52wkhigh | george_2004_the_52_week_high_and.pdf | Author homepage (UH Bauer) |
| T2-10 | aqrsize | asness_2018_size_matters_if_you_control.pdf | CBS repository |
| T2-12 | bac | asness_2020_betting_against_correlation_testing_theories.pdf | CBS repository (accepted manuscript) |
| T2-15/16 | earnings_breadth, earnrev | chan_1996_momentum_strategies.pdf | NBER w5375 (scanned). Womack (1996) still missing for #15 |
| T2-17 | factormom | ehsani_2022_factor_momentum_and_the_momentum.pdf | NBER w25551 |
| T2-18 | hestonsadka | heston_2008_seasonality_in_the_cross_section.pdf | NYU Stern seminar WP (2006) |
| T2-19 | idiomom | blitz_2011_residual_momentum.pdf | Erasmus RePub |
| T2-21 | insider | lakonishok_2001_are_insiders_trades_informative.pdf | NBER w6656 (scanned) |
| T2-22 | ivol | ang_2006_the_cross_section_of_volatility.pdf | NBER w10852 |
| T2-27 | nightmom | haghani_2024_night_moves_is_the_overnight.pdf | Elm Wealth (authors) |
| T2-28 | olps_classic | borodin_2004_can_we_learn_to_beat.pdf | JAIR (open access) |
| T2-30 | payout | boudoukh_2007_on_the_importance_of_measuring.pdf | NBER w10651 |

**Also committed on this pass (2026-10-15 ~14:40 PT):**
| List # | Strategy | File | Source (verified PDF) |
|---|---|---|---|
| T1-37 | turbulence | kritzman_2010_skulls_financial_turbulence_and_risk.pdf | top1000funds.com mirror of FAJ 2010 |

**Also committed on this pass (2026-10-15 ~14:47 PT) — user-supplied PDF:**
| List # | Strategy | File | Source (verified PDF) |
|---|---|---|---|
| T1-31 | sectorts | park_2023_time_series_predictability_for_sector.pdf | FAJ open-access PDF (Taylor & Francis), DOI 10.1080/0015198X.2023.2208028; user attachment (Wiley epdf URL pointed elsewhere) |

**Found but still not committed (script/bot blocked; download by hand):**
- T2-2 CORN: https://ink.library.smu.edu.sg/context/sis_research/article/3265/viewcontent/CORN_Correlation_driven_Nonparametric_Learning_Approach_for_Portfolio_Selection.pdf
- T2-29 MAMR (Discrete Dynamics in Nature and Society, not Complexity): https://downloads.hindawi.com/journals/ddns/2020/5956146.pdf
- T2-34 TCO: https://ink.library.smu.edu.sg/cgi/viewcontent.cgi?article=4761&context=sis_research (alt: https://ink.library.smu.edu.sg/context/sis_research/article/4779/viewcontent/Transaction_cost_optimization_for_online_portfolio_selection.pdf)

**Still unavailable (~41):** remaining journal-only / SSRN-only / books in the tables above.
