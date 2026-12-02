#!/usr/bin/env python3
"""Linked data-cache registry: caches that regenerate on demand.

A strategy that needs a cache calls::

    from data.ensure_cache import ensure_cache
    CACHE = ensure_cache("payout_cache.csv")

If the file exists and is non-empty, its path is returned immediately (no-op).
If not, the registered builder script is executed once to generate it, with a
clear notice printed so a long pull is never a silent surprise.

Register a new cache with one line in BUILDERS below:
    "my_cache.csv": "pull_my_cache.py",

Rules for builders:
- They live in this directory (data/) and write the cache next to themselves.
- They must accept being run fresh (no --resume needed for a missing file).
- They must not require secrets beyond what the repo's connectors provide
  (e.g. the custom.fmp connector via ~/workspace/skills/fmp/bin/fmp_get.py).

Caches with NO builder script (nothing registered here) cannot be
auto-generated; strategies using those must fail loudly with a message
naming the manual build step, never silently degrade.
"""

import logging
import os

os.environ.setdefault("TAA_OFFLINE", "1")  # bundled data only; set TAA_OFFLINE=0 to allow network
import subprocess
import sys
import time

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))

# cache filename -> builder script.
# A plain filename is resolved inside this directory (data/); a relative
# path with "/" that does NOT start with ".." is also resolved inside
# this directory (e.g. "membership/sp500.csv").
# A path starting with ".." is resolved relative to the repo root
# (e.g. "../skills/fmp/bin/pull_grades.py").
BUILDERS = {
    # --- 42 Macro KISS independent bottom-up GDP/CPI regime proxy ---
    "42macro_kiss_macro.csv": "pull_42macro_kiss_macro.py",
    "42macro_alfred_vintages.parquet": "pull_42macro_alfred_vintages.py",
    "payout_cache.csv": "pull_payout.py",
    "divyield_ttm.csv": "build_divyield_cache.py",
    "insider_stats_cache.csv": "insider_sentiment.py",
    "insider_transactions.csv": "pull_insider_transactions.py",
    # --- FINRA Reg SHO daily short-sale volume (short-demand proxy for the
    # --- short-interest strategy; see pull_finra_shortinterest.py docstring
    # --- for why position-level SI is not available free for NMS names) ---
    "finra_shortinterest.parquet": "pull_finra_shortinterest.py",
    "insider_opportunistic.csv": "build_opportunistic.py",
    "analyst_grades_cache.csv": "pull_analyst_grades.py",
    "earnrev_revision.parquet": "build_earnrev_revision.py",  # #5
    "pead_sue.parquet": "build_pead_sue.py",  # #5 follow-up
    "fredmd_current.csv": "pull_fredmd.py",
    # --- Broad FRED macro panel (ex group 6) for the Oliveira et al. 2025
    # --- modified-k-means regime strategy (strategy_taamacro25.py) -------
    "fredmd_full.csv": "pull_fredmd_full.py",
    "consolidated_tips_10yr_yield.csv": "pull_tips_yield.py",
    "bamlh0a0hym2_full.csv": "pull_baml_spread.py",
    "yieldcurve_spread.csv": "pull_yieldcurve_spread.py",
    # --- Goldman Sachs Bull/Bear Market Indicator (strategy_goldmanbb.py):
    # --- FRED series missing from fred_cache.csv (DGS3MO/CPILFESL/GSAVE/GPDI)
    "goldmanbb_cache.csv": "pull_goldmanbb.py",
    # --- Deuskar-Kumar-Poland margin credit (strategy_kumarmargin.py):
    # --- NYSE/FINRA margin frame, Philly Fed GDP vintages, Yahoo prices,
    # --- FRED DTB3, Shiller monthly (one builder writes all five) --------
    "kumarmargin_margin.csv": "build_kumarmargin_caches.py",
    "kumarmargin_gdp_vintages.csv": "build_kumarmargin_caches.py",
    "kumarmargin_prices.csv": "build_kumarmargin_caches.py",
    "kumarmargin_fred.csv": "build_kumarmargin_caches.py",
    "kumarmargin_shiller.csv": "build_kumarmargin_caches.py",
    # --- Nordea (2016) duration/credit TAA: monthly ETF closes + FRED series ---
    "nordea_cache.parquet": "pull_nordea_prices.py",
    # --- VIX term-structure: 3-month VIX index (slope input) + VIXM ETN (long-vol sleeve) ---
    "vix3m_cache.csv": "pull_vix3m_cache.py",
    "vixterm_cache.csv": "pull_vixterm_cache.py",
    # --- Oct-2026 Substack strategy batch: daily OHLC for SPY/QQQ/EFA/EEM/
    # --- GLD/TLT/DBC/^VIX/VIXY (Donchian MA, ATR timing, Cutler RSI) ---
    "substack_ohlc.parquet": "pull_substack_ohlc.py",
    # --- CBOE options-strategy indexes (BXM/PUT/PPUT/CLLZ/VXTH/CNDR/...) ---
    "cboe_optidx_cache.csv": "pull_cboe_optidx.py",
    # --- TradeQuantiX ETF Diversifier 20-ETF OHLCV (volume for the
    # --- $2M/day avg-dollar-volume screen; see data/pull_tqxdiv_ohlcv.py) ---
    "tqxdiv_ohlcv.parquet": "pull_tqxdiv_ohlcv.py",
    # --- French panels (Ken French data library) ---
    "french_48_industry_vw.parquet": "pull_french_panels.py",
    "french_48_industry_ew.parquet": "pull_french_panels.py",
    "french_ff5_monthly.parquet": "pull_french_panels.py",
    "french_ff3_monthly.parquet": "pull_french_ff3_monthly.py",
    # --- SSRN 5527080: shared U.S. portfolio panels already used by the
    # --- Softmax-Sharpe replication. The builder also creates its other caches.
    "french_softmax_size_beme_25_vw_monthly.parquet": "pull_french_softmax_monthly.py",
    "french_softmax_size_strev_25_vw_monthly.parquet": "pull_french_softmax_monthly.py",
    "french_softmax_size_ltrev_25_vw_monthly.parquet": "pull_french_softmax_monthly.py",
    "french_softmax_beme_op_25_vw_monthly.parquet": "pull_french_softmax_monthly.py",
    "french_softmax_beme_inv_25_vw_monthly.parquet": "pull_french_softmax_monthly.py",
    # --- SSRN 5527080: 13 additional monthly U.S. portfolio sorts.
    "french_5527080_size_accruals_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_market_beta_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_investment_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_net_share_issues_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_operating_profitability_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_momentum_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_residual_variance_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_variance_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_operating_profitability_investment_25_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_industry_30_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_beme_investment_32_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_beme_operating_profitability_32_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_5527080_size_operating_profitability_investment_32_vw_monthly.parquet": "pull_french_5527080_monthly.py",
    "french_49_industry_avg_firm_size_monthly.parquet": "pull_french_5527080_industry_capitalization.py",
    "french_49_industry_n_firms_monthly.parquet": "pull_french_5527080_industry_capitalization.py",

    # --- French 49-industry VW monthly panel (Comps split into
    # --- Hardw/Softw; decimals, sentinels as NaN) for AlgoEdge
    # --- Momentum 2.0 (strategy_momentum2.py). NOT interchangeable
    # --- with the 48 panel — see data/pull_french_49_monthly.py. ---
    "french_49_industry_vw_monthly.parquet": "pull_french_49_monthly.py",
    "french_mom_monthly.parquet": "pull_french_mom.py",
    "french_10_mom_monthly.parquet": "pull_french_mom_deciles.py",
    # --- Ouyang et al. (2026): 100 monthly portfolios sorted on size/BM and size/investment ---
    "french_ouyang_2026_size_bm_100_monthly.parquet": "pull_french_ouyang_2026.py",
    "french_ouyang_2026_size_investment_100_monthly.parquet": "pull_french_ouyang_2026.py",
    "french_ouyang_2026_international_europe_size_bm_op_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_europe_size_op_inv_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_japan_size_bm_op_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_japan_size_op_inv_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_asia_pacific_ex_japan_size_bm_op_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_asia_pacific_ex_japan_size_op_inv_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_north_america_size_bm_op_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "french_ouyang_2026_international_north_america_size_op_inv_32_monthly.parquet": "pull_french_ouyang_2026_international.py",
    "cashoverlay_inputs.csv": "pull_cashoverlay.py",
    # --- CNN Fear & Greed daily index (2011->present) + SPY/SSO/SHY
    # --- total-return closes for the Fear & Greed momentum/contrarian
    # --- systems (strategy_feargreed.py). CNN live endpoint needs
    # --- browser headers; a GitHub-Actions archive fills 2011-2025. ---
    "feargreed_cache.csv": "pull_feargreed.py",
    # --- Relief-gated QQQ-DIA rotation (Xiong 2026): QQQ/DIA/SPY/HYG/SHY +
    # --- VIX + 10y yield daily panel ---
    "reliefgate_inputs.csv": "pull_reliefgate.py",
    # --- Network momentum (Pu et al. 2023): liquid multi-asset ETF panel ---
    "networkmom_inputs.csv": "pull_networkmom.py",
    # --- French daily factor panels (Ken French data library) ---
    # --- Used by strategy_schwarzvol.py (Schwarz 2025 vol-managed factors) ---
    "french_ff5_daily.parquet": "pull_french_factors_daily.py",
    "french_mom_daily.parquet": "pull_french_factors_daily.py",
    # --- French daily industry panels + daily RF ---
    "french_30_industry_vw_monthly.parquet": "pull_french_30_industry_monthly.py",
    "french_30_industry_vw_daily.parquet": "pull_french_industry_daily.py",
    "french_30_industry_ew_daily.parquet": "pull_french_industry_daily.py",
    "french_48_industry_vw_daily.parquet": "pull_french_industry_daily.py",
    # --- SSRN 7318318: ten daily U.S. value-weighted characteristic datasets ---
    "french_tsmom_size_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_beme_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_op_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_inv_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_size_beme_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_size_op_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_size_inv_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_beme_op_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_beme_inv_vw_daily.parquet": "pull_french_tsmom_daily.py",
    "french_tsmom_op_inv_vw_daily.parquet": "pull_french_tsmom_daily.py",
    # --- PIT TTM fundamentals panel (monthly, month-end x ticker x field) ---
    "fundamentals_ttm_pit.parquet": "build_fundamentals_ttm_pit.py",
    # --- FCF Aristocrats PIT fiscal-year FCF panel (S&P Quality FCF
    # --- Aristocrats inputs: 5y FCF margin / 5y FCF ROIC / 10y positivity) ---
    "fcfaristocrats_pit.parquet": "build_fcfaristocrats_cache.py",
    # --- SG Trend Indicator ETF proxies: 12 liquid cross-asset ETFs, daily
    # --- OHLC (equities/bonds/commodities/FX sleeves) ---
    "sgtrend_etf_ohlc.parquet": "pull_sgtrend_etf_ohlc.py",
    # --- Overnight / intraday leg strategies (strategy_overnight.py):
    # --- daily OHLC for SPY/BIL + 11 sector ETFs, 2005+. Replaces the
    # --- live yf.download at run time (Nov 2026: the live pull bypassed
    # --- TAA_OFFLINE=1 via curl_cffi/libcurl and moved the End date
    # --- 11-13 -> 11-17 between runs). The panel file is TRACKED in git
    # --- (sgtrend_etf_ohlc.parquet precedent) so the vintage is pinned;
    # --- the builder tops it up on demand.
    # --- Olympus: adjusted daily OHLC for TQQQ/AVUV/AVDV/KMLM/GLD/IEF/QQQ;
    # --- next-session-open execution, live ETF history only. ---
    "olympus_ohlc.parquet": "pull_olympus_ohlc.py",
    "overnight_ohlc.parquet": "pull_overnight_ohlc.py",
    # --- Extended-vintage twin (1993+, lowdd _ext batch E2, Nov 2026):
    # --- separate builder/file so the _ext modes' earlier windows do not
    # --- extend the originals. The 2005-01-03 -> 2026-11-18 slice is
    # --- copied verbatim from overnight_ohlc.parquet on a full rebuild.
    "overnight_ohlc_ext.parquet": "pull_overnight_ohlc_ext.py",
    "french_48_industry_ew_daily.parquet": "pull_french_industry_daily.py",
    "french_rf_daily.parquet": "pull_french_industry_daily.py",
    "french_mkt_rf_daily.parquet": "pull_french_industry_daily.py",
    # --- Shiller monthly P/D/CPI; official workbook also carries real total-return price ---
    "shiller_sp500_price_monthly.csv": "pull_shiller_sp500_price_monthly.py",
    # --- SSRN 4217513: local-only Schwert/NBER/Shiller P&S price chronology ---
    "zakamulin_4217513_price_index_private.parquet": "pull_zakamulin_4217513_price_index.py",
    "french_1951931_size_total_monthly.parquet": "pull_french_1951931_monthly.py",
    "french_1951931_size_exdiv_monthly.parquet": "pull_french_1951931_monthly.py",
    "french_5618712_industry_12_vw_monthly.parquet": "pull_french_5618712_industry_monthly.py",
    "french_6376479_size_beme_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_accruals_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_beta_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_investment_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_ni_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_op_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_strev_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_mom_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_ltrev_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_resvar_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_var_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_op_inv_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_beme_op_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_beme_inv_25_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_industry_30_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_beme_inv_32_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_beme_op_32_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    "french_6376479_size_op_inv_32_vw_monthly.parquet": "pull_french_6376479_monthly.py",
    # --- SSRN 4217513: local-only Schwert history and historical U.S. RF ---
    "schwert_monthly_private.parquet": "pull_schwert_monthly.py",
    "historical_us_rf_monthly.parquet": "pull_historical_us_rf.py",
    # --- SSRN 7116239: daily size/B-M quintiles and ten value-weighted industries ---
    # --- SSRN 4282126: pinned December-2024 CRSP FIZ daily vintage ---
    "french_4282126_size_vw_fiz_daily.parquet": "pull_french_4282126_fiz.py",
    "french_4282126_size_ew_fiz_daily.parquet": "pull_french_4282126_fiz.py",
    "french_4282126_rf_fiz_daily.parquet": "pull_french_4282126_fiz.py",
    "french_7116239_size_vw_daily.parquet": "pull_french_7116239_daily.py",
    "french_7116239_size_ew_daily.parquet": "pull_french_7116239_daily.py",
    "french_7116239_beme_vw_daily.parquet": "pull_french_7116239_daily.py",
    "french_7116239_industry_vw_daily.parquet": "pull_french_7116239_daily.py",
    # --- French monthly 6-portfolio (2x3 size/B-M) panel (El Khatib &
    # --- Mukhamedova 2026 inverse-risk objective; sandbox qlambda) ---
    "french_6port_2x3_monthly.parquet": "pull_french_2x3_monthly.py",
    # --- Regimes factor-timing macro state variables (Mulliner et al. 2025) ---
    "regimes_macro_cache.parquet": "pull_regimes_macro.py",
    # --- Brodt (2025) macro regime-based factor timing ---
    "brodt_factors.parquet": "pull_brodt_factors.py",
    "brodt_macro.parquet": "pull_brodt_macro.py",
    # --- Newfound (2019) macro factor rotation: CFNAI only (PMI/ADS
    # --- unavailable headlessly; see pull_newfound_macro.py) ---------
    "newfound_macro.csv": "pull_newfound_macro.py",
    # --- Volatility Carry (Khalfallah & Tessaromatis 2026, listed proxy):
    # --- daily SVXY/VIXY adjusted closes ---
    "volcarry_etf_cache.csv": "pull_volcarry_cache.py",
    # --- SmartStack overlay ladder (BestFolio 2026): URE/EFO 2x leveraged
    # --- ETF daily closes (missing from taa_prices.csv) ---
    "smartstack_ure_efo_daily.csv": "pull_smartstack_ure_efo.py",
    # --- Macro Regime Detection k-means (Oliveira et al. 2026):
    # --- reduced FRED-MD monthly panel (stationary transforms) ---
    "kmeans_fredmd.csv": "pull_kmeans_fredmd.py",
    # --- membership / fundamentals / sentiment ---
    "sp500_constituents.csv": "pull_constituents.py",
    "sp500_sectors.csv": "build_sector_cache.py",
    "membership/sp500.csv": "pull_membership.py",
    "membership/nasdaq100.csv": "pull_membership.py",
    "membership/dow30.csv": "pull_membership.py",
    "sector_pe_cache.csv": "pull_sector_pe_adapter.py",
    "fundamentals_cache.csv": "pull_fundamentals.py",
    "fundamentals_quarterly.csv": "pull_fundamentals.py",
    "fundamentals_pit_q.csv": "pull_fundamentals_pit.py",
    "fundamentals_pit_annual.csv": "build_fundamentals_pit_annual.py",
    # --- 13F copy portfolios (Smolinski & Saridevi 2026, "The Buffett Effect"):
    # --- new-position events + daily close panel for the 46-fund roster ---
    "thirteenf_events.csv": "pull_13f.py",
    "thirteenf_prices.parquet": "pull_13f.py",
    "piotroski_fscores_pit.parquet": "pull_piotroski_fscores.py",
    "aaii_sentiment.csv": "pull_aaii.py",
    "epu.csv": "pull_epu.py",
    "pcr.csv": "pull_pcr.py",
    "pcr_equity.csv": "pull_pcr.py",
    # --- macro panels ---
    "fred_cache.csv": "pull_fred_cache.py",
    "fred_daily_cache.csv": "pull_fred_daily.py",
    # --- BSIC TSMOM macro-regime (2025): FRED OVX/FEDFUNDS/CPI/TCU --------
    # One builder writes both; see data/pull_bsic_macro.py for source
    # policy (FRED primary; labeled fallbacks: Yahoo ^OVX, repo
    # fred_cache.csv CPI, Fed H.15/G.17 direct for FEDFUNDS/TCU).
    "bsic_macro_daily.csv": "pull_bsic_macro.py",
    "bsic_macro_monthly.csv": "pull_bsic_macro.py",
    "fred_t5yie.csv": "pull_t5yie.py",
    "fred_cli_panel.csv": "pull_fred_cli_panel.py",
    "oecd_cli_monthly.csv": "pull_oecd_cli.py",
    "oecd_cli_diffusion_monthly.csv": "pull_oecd_cli.py",
    "carry_divyields.csv": "pull_divyields.py",
    "cape_monthly.csv": "pull_cape_monthly.py",
    "sacevs_earnings.csv": "pull_sacevs_earnings.py",
    "treasury_inputs.csv": "pull_treasury_inputs.py",
    "jtsjol.csv": "pull_jtsjol.py",
    "hec_macro_fred.csv": "pull_hec_macro.py",
    # --- G10 FX panel for conditional currency momentum (Iwanaga &
    # --- Sakemoto 2025): daily FRED DEX spot (USD per foreign) + monthly
    # --- FRED 3m interbank rates (CIP proxy for 1m forward discounts).
    # --- One builder writes both caches. -------------------------------
    "fx_g10_spot_daily.csv": "pull_fx_g10.py",
    "fx_g10_rates3m.csv": "pull_fx_g10.py",
    # --- Dahlquist & Hasseltoft (2020) country economic momentum:
    # --- OECD MEI macro panel (DBnomics mirror; FRED's MEI mirror is
    # --- partial -- see data/pull_countrymom_macro.py) + monthly FX
    # --- panel (DEM spliced to EUR pre-1999, JPY T-bill rate splice
    # --- pre-2002). One builder writes both caches. -------------------
    "countrymom_macro.csv": "pull_countrymom_macro.py",
    "countrymom_fx.csv": "pull_countrymom_macro.py",
    # --- EqER carry (Rubaszek et al. 2025, ECB WP 2731): US CPI
    # --- (FRED CPIAUCSL) for the PPP real-exchange-rate leg. --------
    "eqercarry_us_cpi.csv": "pull_eqercarry_us_cpi.py",
    # --- price panels ---
    "sector_etf_prices_11.parquet": "pull_sector_etf_11.py",
    "sector_etf_prices.parquet": "pull_sector_etf_6.py",
    "sp500_prices.parquet": "pull_sp500_prices.py",
    "ssrn_5511318_sp500_daily.parquet": "pull_ssrn_5511318_sp500_daily.py",
    "sp500_pit_prices.parquet": "pull_sp500_pit_prices.py",
    "sp500_removed_prices.parquet": "pull_sp500_removed_prices.py",
    "sp600_prices.parquet": "pull_sp600_prices.py",
    "sp500_ohlcv.parquet": "pull_ohlcv.py",
    "nasdaq100_ohlcv.parquet": "pull_ohlcv.py",  # #31: --index all (default) builds all four
    "dow30_ohlcv.parquet": "pull_ohlcv.py",
    "sp600_ohlcv.parquet": "pull_ohlcv.py",
    # Total-return OHLCV (dividends included): raw OHLCV x Yahoo TR-close
    # factor; built by build_ohlcv_tr.py from the panels above.
    "sp500_ohlcv_tr.parquet": "build_ohlcv_tr.py",
    "sp600_ohlcv_tr.parquet": "build_ohlcv_tr.py",
    "spy_daily.parquet": "pull_spy_daily.py",
    "taa_prices.csv": "pull_taa_prices.py",
    # --- TSM/ASML/BABA daily closes (not in the S&P 500 panel or
    # --- taa_prices.csv): Mag7 Breadth Gate + Chip Momentum Rotation.
    # --- Pinned 2026-11-22 by the daily sweep (yfinance, 2019-01-02 ->).
    "mag7breadth_extra_daily.csv": "pull_mag7breadth_extra.py",
    # --- NAAIM Exposure Index weekly survey (regime rule for
    # --- strategy_naaim.py). History via archived official xlsx +
    # --- live official chart embed; see pull_naaim.py docstring.
    "naaim_exposure.csv": "pull_naaim.py",
    # --- Daily Turtle ETF basket OHLC (SPY/EFA/TLT/GLD/USO/VNQ/BIL), 1993+ ---
    "turtle_etf_ohlc.parquet": "pull_turtle_etf_ohlc.py",
    # --- 19-country-ETF tactical universe + daily yields (Chua 2026,
    # --- SSRN 6965179; strategy_breadth_hmm.py). One builder writes both.
    "country_etf_panel.parquet": "pull_country_etf_panel.py",
    "country_etf_yields.parquet": "pull_country_etf_panel.py",
    # --- SPY/QQQ daily proxies for index regime filters (RAMP, SSRN 6980898)
    "regime_proxies.parquet": "pull_regime_proxies.py",
    "daa_prices.csv": "pull_daa_prices.py",
    "vaa_deep_mf_prices.csv": "pull_vaa_deep_mf_prices.py",
    "vix_cache.csv": "pull_vix_cache.py",
    # --- SOXL/SOXS 3x semiconductor pair + ^VIX daily (VIX-gated
    # --- short-pair decay harvest; strategy_soxlsoxspair.py) -----------
    "soxlsoxs_cache.csv": "pull_soxlsoxs.py",
    # --- BIL (SPDR Bloomberg 1-3 Month T-Bill ETF): cash parking leg -------
    "bil_cache.csv": "pull_bil_cache.py",
    # --- Delta-VXTLT bond-vol overlay (QuantSeeker 2026; Kodithyala &
    # --- Rebonato 2026, SSRN 7526798): SPY/TLT/^MOVE (Yahoo) + VXTLT
    # --- (Cboe official history CSV) + DTB3 (FRED) daily panel -----------
    "vxtlt_overlay_cache.csv": "pull_vxtlt_overlay.py",
    # --- ^TNX (CBOE 10Y Treasury yield) daily: strategy_growthdef.py -------
    "tnx_daily.csv": "pull_tnx_daily.py",
    "dbb_cache.csv": "pull_dbb_cache.py",
    "ovx_cache.csv": "pull_ovx_cache.py",
    "vfisx_daily.csv": "pull_vfisx_daily.py",
    "divstreak_cache.csv": "build_divstreak_cache.py",
    # --- Blitz & Van Vliet (2008) GTAA value panel ---
    "blitzvv_valuation.csv": "pull_blitzvv_valuation.py",
    # --- Crypto spot panel (Yahoo daily closes, 17 majors) for the
    # --- AvalonQuant crypto TSMOM spot approximation (sandbox) ---
    "crypto_spot_cache.csv": "pull_crypto_spot.py",
    # --- JPM rule-based duration signals: ISM manufacturing PMI (monthly) ---
    "jpmduration_macro.csv": "pull_jpmduration_macro.py",
    # --- Relative Total Return CAPE (Pelaez 2021 reconstruction; see
    # --- data/build_rtrc_cache.py and strategy_rtrc.py) --------------------
    "rtrc_cache.csv": "build_rtrc_cache.py",
    # --- MATF-CMA sandbox (Sepp/Hansen/Kastenholz 2026 reconstruction):
    # --- PSP daily closes (PE-premium factor proxy) and G10 3M interbank
    # --- rates (Carry G10 signal) -----------------------------------------
    "psp_daily.csv": "pull_psp_cache.py",
    "fx_g10_carry_rates.csv": "pull_g10_carry_rates.py",
    # --- Sadek SPY Band Timer + Out-of-Market (BestFolio Nov 2026):
    # --- VFSTX (IGSB stand-in pre-2007-01-11) + IGSB daily Adj Closes --
    "sadekoom_inputs.csv": "pull_sadekoom_inputs.py",
    # --- Scout-D Oct-27-2026 hunt (sandbox): daily adjusted OHLC for
    # --- FXI IBS short, Adaptive Hedge, Stacked Trend, Trinity As
    # --- Published (see data/pull_scoutd_oct2026.py) ----------------------
    "scoutd_oct2026_daily.parquet": "pull_scoutd_oct2026.py",
    # --- Scout-B Oct-27-2026 calendar builds (payday, preelection,
    # --- taxday): daily S&P 500 index closes (^GSPC, Yahoo) --------------
    "GSPC_daily.csv": "pull_gspc_daily.py",
    # --- Golden Ratio Dual Gate sandbox (BestFolio 2026): RYMFX daily
    # --- adjusted closes = managed-futures proxy for the pre-2019 DBMF
    # --- sleeve (BestFolio uses BTOP50; daily BTOP50 is not free) ---------
    "grdg_cta_proxy.csv": "pull_grdg_inputs.py",
    # --- TechRot (AlphaPilot 2026, promoted 2026-10-21): per-ticker
    # --- Yahoo daily frames for the 18-name tech universe. One builder
    # --- writes all 18 files. -------------------------------------------
    "techrot_AAPL_daily.csv": "pull_techrot_inputs.py",
    "techrot_MSFT_daily.csv": "pull_techrot_inputs.py",
    "techrot_GOOGL_daily.csv": "pull_techrot_inputs.py",
    "techrot_AMZN_daily.csv": "pull_techrot_inputs.py",
    "techrot_META_daily.csv": "pull_techrot_inputs.py",
    "techrot_NVDA_daily.csv": "pull_techrot_inputs.py",
    "techrot_TSLA_daily.csv": "pull_techrot_inputs.py",
    "techrot_AVGO_daily.csv": "pull_techrot_inputs.py",
    "techrot_AMD_daily.csv": "pull_techrot_inputs.py",
    "techrot_ORCL_daily.csv": "pull_techrot_inputs.py",
    "techrot_NOW_daily.csv": "pull_techrot_inputs.py",
    "techrot_PLTR_daily.csv": "pull_techrot_inputs.py",
    "techrot_COST_daily.csv": "pull_techrot_inputs.py",
    "techrot_NFLX_daily.csv": "pull_techrot_inputs.py",
    "techrot_QCOM_daily.csv": "pull_techrot_inputs.py",
    "techrot_MU_daily.csv": "pull_techrot_inputs.py",
    "techrot_INTC_daily.csv": "pull_techrot_inputs.py",
    "techrot_SMH_daily.csv": "pull_techrot_inputs.py",
    # --- CommShock (Quantpedia commodity inflation-shock momentum,
    # --- promoted 2026-10-22): 10 single-commodity ETF Yahoo frames.
    # --- KEY is the panel column; WHEAT file holds live ticker WEAT. ---
    "commshock_CANE_daily.csv": "pull_commshock_inputs.py",
    "commshock_CPER_daily.csv": "pull_commshock_inputs.py",
    "commshock_CORN_daily.csv": "pull_commshock_inputs.py",
    "commshock_GLD_daily.csv": "pull_commshock_inputs.py",
    "commshock_PALL_daily.csv": "pull_commshock_inputs.py",
    "commshock_PPLT_daily.csv": "pull_commshock_inputs.py",
    "commshock_SLV_daily.csv": "pull_commshock_inputs.py",
    "commshock_SOYB_daily.csv": "pull_commshock_inputs.py",
    "commshock_USO_daily.csv": "pull_commshock_inputs.py",
    "commshock_WHEAT_daily.csv": "pull_commshock_inputs.py",
    # --- FinLab momentum x breadth (promoted 2026-10-22): 6 ETF Yahoo
    # --- frames for the defensive/stop legs (TQQQ/TECL/QQQ/IEF/GLD/SHY).
    "finlabmombreadth_TQQQ_daily.csv": "pull_finlabmombreadth_inputs.py",
    "finlabmombreadth_TECL_daily.csv": "pull_finlabmombreadth_inputs.py",
    "finlabmombreadth_QQQ_daily.csv": "pull_finlabmombreadth_inputs.py",
    "finlabmombreadth_IEF_daily.csv": "pull_finlabmombreadth_inputs.py",
    "finlabmombreadth_GLD_daily.csv": "pull_finlabmombreadth_inputs.py",
    "finlabmombreadth_SHY_daily.csv": "pull_finlabmombreadth_inputs.py",
    # --- FinLab #02 short-term mean reversion (promoted 2026-11-14):
    # --- TECL daily Adj Close (the shared panel lacks TECL).
    "tecl_daily.csv": "pull_finlabmeanrev_inputs.py",
    # --- arrabitoster S&P 500 12-1 momentum sandbox (2026): fixed-100
    # --- universe (top-100 by mcap as of 2026-04-21) + its daily price
    # --- panel (2014-06-01+). One builder writes both. --------------------
    "arrabitomom_fixed100.csv": "build_arrabitomom_universe.py",
    "arrabitomom_prices.parquet": "build_arrabitomom_universe.py",
    # --- GAT (Garcia Martin et al. 2026, promoted 2026-10-26): the
    # --- source repo's own monthly price file + provenance metadata,
    # --- vendored verbatim (data/prices/dataset_extended.csv). The
    # --- strategy must NOT rebuild this from taa_prices.csv — the
    # --- paper's dataset (incl. pre-ETF proxy fills) is the only way
    # --- to reproduce its published numbers. -------------------------
    "gat_dataset_extended.csv": "pull_gat_inputs.py",
    "gat_dataset_metadata.csv": "pull_gat_inputs.py",
    # --- Prometheus Basic Trend (promoted 2026-11-08): daily closes for
    # --- SPY/TLT/GLD/BTC-USD/BIL from taa_prices.csv, 2002-07-01+.
    "prometheustrend_daily.csv": "pull_prometheustrend_inputs.py",
    # --- Supriadi Asym-Sticky-NCO sandbox (not a root strategy): pinned
    # --- monthly sector panel (90 rows, Jul 2018-Dec 2025). The builder
    # --- rebuilds it from taa_prices.csv to ~1e-6; the pinned file is
    # --- committed (see .gitignore) so the sandbox reproduces.
    "asymstickynco_monthly.csv": "pull_asymstickynco_inputs.py",
    # --- Victoria-Feser Robust Markowitz (promoted 2026-11-11): pinned
    # --- daily closes for SPY/EFA/EEM/TLT/GLD/VNQ/DBC/BIL from
    # --- taa_prices.csv, 2006-02-01+ (DBC inception).
    "robustmarkowitz_daily.csv": "pull_robustmarkowitz_inputs.py",
    # --- 2026-11-08 literature-scan sandbox caches. Yahoo first, FMP
    # --- only for names Yahoo cannot supply. One builder per file. ---
    "litscan_20261108_prices.csv": "pull_litscan_prices.py",
    "litscan_20261108_fred.csv": "pull_litscan_fred.py",
    "gold_lbma_daily.csv": "pull_gold_lbma.py",
}

# Caches with no builder: name -> manual build instructions shown in the
# loud failure. Add an entry here instead of letting pandas raise a bare
# FileNotFoundError.
# Caches shipped in data/ with this repository. Their builder scripts are not
# part of this distribution; ensure_cache() returns the bundled file.
BUNDLED_ONLY = {
    "analyst_grades_cache.csv",
    "cashoverlay_inputs.csv",
    "divstreak_cache.csv",
    "dow30_ohlcv.parquet",
    "fundamentals_cache.csv",
    "fundamentals_pit_annual.csv",
    "fundamentals_pit_q.csv",
    "fundamentals_quarterly.csv",
    "insider_opportunistic.csv",
    "insider_stats_cache.csv",
    "insider_transactions.csv",
    "membership/dow30.csv",
    "membership/nasdaq100.csv",
    "membership/sp500.csv",
    "nasdaq100_ohlcv.parquet",
    "payout_cache.csv",
    "regimes_macro_cache.parquet",
    "sector_pe_cache.csv",
    "sp500_constituents.csv",
    "sp500_ohlcv.parquet",
    "sp500_pit_prices.parquet",
    "sp500_sectors.csv",
    "sp600_ohlcv.parquet",
    "spy_daily.parquet",
    "thirteenf_events.csv",
    "thirteenf_prices.parquet",
    "tqxdiv_ohlcv.parquet",
    "vix3m_cache.csv",
    "volcarry_etf_cache.csv",
}

MANUAL_STEPS = {
    "litscan_sp500_ohlcv.parquet": "Not shipped with this repository (research-only cache); supply your own copy in data/litscan_sp500_ohlcv.parquet.",
    "fomc_dates.csv": (
        "Scheduled FOMC announcement dates (1994+). Rebuild: scheduled "
        "meetings from federalreserve.gov/monetarypolicy/fomccalendars.htm "
        "plus the returnandrisk 1994-2015 scrape; save as "
        "data/fomc_dates.csv with columns announcement_date,scheduled,source."
    ),
    "nyse_scheduled_holidays.csv": (
        "Scheduled NYSE holidays. Rebuild with pandas_market_calendars "
        "NYSE schedule 1990-2030, dropping one-off closures (9/11/2001, "
        "Sandy 2012, national days of mourning); save as "
        "data/nyse_scheduled_holidays.csv with column date."
    ),
    "nyse_ad.csv": (
        "No free automated NYSE advance/decline feed exists. Drop a real "
        "NYSE A/D series into data/nyse_ad.csv with columns "
        "date,advances,declines (see strategy_zweig.py docstring A1); "
        "until then the strategy uses its SPY up-day fallback."
    ),
    "erp_inputs.csv": (
        "Multi-source splice (Shiller ie_data.xls + multpl P/E + FRED DGS10) "
        "with undocumented return-leg formulas — cannot be reconstructed "
        "without inventing methodology. Rebuild by hand from the original "
        "sources and save as data/erp_inputs.csv."
    ),
    "membership/sp600.csv": (
        "FMP has no sp600-constituent endpoint (verified 404); the current "
        "file is a one-off Wikipedia snapshot. Refresh by hand and save as "
        "data/membership/sp600.csv with columns ticker,date_added,"
        "date_removed,source."
    ),
}

REPO_ROOT = os.path.dirname(HERE)


def validate_cache_file(path, name):
    """Return True if the cache file is readable and non-empty.

    Cheap check: parquet metadata + first row group, or CSV row count.
    Catches corrupt partials from previously crashed builder runs (#20),
    including builders that wrote a header-only CSV when a download failed.

    Public (renamed from _validate_cache_file, Nov 14 2026): the runner's
    prebuild re-verification (run_all_strategies._collect_prebuild_result)
    applies this same standard to externally-healed caches.
    """
    try:
        if name.endswith(".parquet"):
            import pyarrow.parquet as _pq

            _pf = _pq.ParquetFile(path)
            assert _pf.metadata.num_rows > 0, "zero rows"
            _pf.read_row_group(0)  # validates first row group is intact
        else:
            import csv as _csv

            import pandas as _pd

            # Draft-ticket fix: a crashed download can leave a header-only
            # CSV, which passes a readability check but poisons strategies.
            # Require at least one data row beyond the header.
            # FX-CSV-01: also reject rows whose field count != header length
            # (corrupt partial from concurrent writers; ticket proposed_tickets).
            with open(path, "r", newline="", encoding="utf-8", errors="replace") as _f:
                _reader = _csv.reader(_f)
                # Skip preamble comment lines: builders like pull_pcr.py write
                # '# ...' header comments via atomic_write_preamble_csv, and
                # readers parse them with comment="#". The real header is the
                # first non-comment row. (Oct 16, 2026: validator treated the
                # comment as the header and rejected a good pcr.csv.)
                _header = None
                for _row in _reader:
                    if _row and not (_row[0] or "").lstrip().startswith("#"):
                        _header = _row
                        break
                if _header is None:
                    return False
                _n_header = len(_header)
                _n_data = 0
                for _row in _reader:
                    if not _row:
                        continue
                    _n_data += 1
                    assert len(_row) == _n_header, (
                        f"CSV column-count mismatch: row has {len(_row)} fields, header has {_n_header}"
                    )
                    if _n_data >= 50:
                        break  # cheap sample; full audit via tools/check_csv_columns.py
            assert _n_data > 0, "header-only CSV"
            _pd.read_csv(path, nrows=5)
        return True
    except Exception:
        return False


def ensure_cache(name, builders=None, fatal=True):
    """Return the path to a data cache, generating it if missing.

    Raises FileNotFoundError if no builder is registered for `name`;
    raises RuntimeError if the registered builder fails (unless fatal=False,
    in which case warns and returns None).

    Uses a file lock to prevent concurrent builders from racing on the same
    cache file (e.g., runner + test running simultaneously).
    """
    import fcntl

    path = os.path.join(HERE, name)
    lock_path = path + ".lock"
    # Use a lock file to serialize concurrent builds of the same cache.
    with open(lock_path, "w") as lock_file:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            return _ensure_cache_locked(name, path, builders, fatal)
        finally:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except OSError as e:
                logger.warning("ensure_cache: failed to release lock for %s: %s", name, e)


def _ensure_cache_locked(name, path, builders, fatal):
    """Inner implementation of ensure_cache, called with the file lock held."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        # Validate pre-existing files too (#20 ext): a builder crashed in a
        # PREVIOUS run leaves a corrupt partial that the size check accepts.
        # If unreadable, delete and fall through to rebuild.
        if validate_cache_file(path, name):
            return path
        print(f"[ensure_cache] {name} exists but is unreadable; rebuilding...", flush=True)
        try:
            os.remove(path)
        except OSError:
            pass
    if os.environ.get("TAA_OFFLINE", "").strip().lower() in ("1", "true", "yes", "on") or (
        os.environ.get("TAA_DATA_DIR") and os.environ.get("TAA_OFFLINE") is None
    ):
        # Frozen test-data mode (taa_testdata.py): never launch a builder.
        raise FileNotFoundError(
            f"Data cache not found: {path} (offline test-data mode; rebuild the snapshot with tools/build_testdata.py)"
        )
    if name in BUNDLED_ONLY and builders is None:
        raise FileNotFoundError(
            f"Data cache not found: {path}. It ships with the repository; restore data/{name} from a fresh clone."
        )
    registry = builders if builders is not None else BUILDERS
    script = registry.get(name)
    if script is None:
        hint = MANUAL_STEPS.get(name, "Generate it manually and retry.")
        raise FileNotFoundError(
            f"Data cache not found: {path}, and no builder is registered for it in data/ensure_cache.py. {hint}"
        )
    if script.startswith(".."):
        script_path = os.path.normpath(os.path.join(REPO_ROOT, script))
        script_label = os.path.relpath(script_path, REPO_ROOT)
    else:
        script_path = os.path.join(HERE, script)
        script_label = f"data/{script}"
    print(
        f"[ensure_cache] {name} not found - generating via {script_label} (this may take several minutes)...",
        flush=True,
    )
    _t0 = time.time()
    # Stream the builder's output live (Oct 17, 2026): the builders print
    # their own progress, but capture_output=True swallowed it all, leaving
    # users staring at silence for 10+ minutes during first-run cache builds.
    # Inheriting stdout/stderr shows progress as it happens; on failure the
    # output is already visible above, so no stderr tail is needed.
    # Heartbeat: if a single builder goes quiet for >60s (long downloads),
    # print elapsed time so it's clear the build is alive, not stuck.
    proc = subprocess.Popen([sys.executable, script_path])
    while True:
        try:
            proc.wait(timeout=60)
            break
        except subprocess.TimeoutExpired:
            _el = time.time() - _t0
            print(f"[ensure_cache] {name} still building... {_el:.0f}s elapsed", flush=True)
    _dt = time.time() - _t0
    if proc.returncode != 0 or not (os.path.exists(path) and os.path.getsize(path) > 0):
        msg = (
            f"[ensure_cache] builder {script_label} failed to produce {name} "
            f"(exit {proc.returncode}, after {_dt:.0f}s). "
            f"Run manually: python3 {script_label}"
        )
        if fatal:
            raise RuntimeError(msg)
        print(f"WARNING: {msg}", flush=True)
        print(f"[ensure_cache] continuing without {name}; strategies needing it will skip.", flush=True)
        return None
    print(f"[ensure_cache] {name} generated in {_dt:.0f}s.", flush=True)
    # Validate the output is readable (#20): a builder killed mid-write
    # leaves a non-empty partial file that the existence+size check would
    # otherwise accept as complete, silently poisoning downstream strategies.
    if not validate_cache_file(path, name):
        try:
            os.remove(path)
        except OSError:
            pass
        msg = f"[ensure_cache] builder {script_label} produced an unreadable {name}; removed partial file."
        if fatal:
            raise RuntimeError(msg)
        print(f"WARNING: {msg}", flush=True)
        return None
    return path
