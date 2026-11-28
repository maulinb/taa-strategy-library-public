#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: BNP Paribas, "Introducing the BNP Paribas Momentum
    Multi-Asset 5 Index" brochure (BNP Paribas Momentum 5 Index, ticker
    BNPIMOMA Index). Launched January 27, 2017; index start date
    December 31, 2002 (pre-launch history simulated).
  - URL: https://momentum5index.bnpparibas.com/pdfDocuments/bnpparibas-momentum-5-index-brochure-1.pdf
  - Status: labeled reconstruction (brochure-level detail). The daily
    rebalancing is driven by proprietary formulas BNP does not disclose;
    the brochure publishes only the selection/weighting/vol-target
    principles quoted below. Every reconstruction choice is documented
    in PAPER-UNIQUE ITEMS.
  - What we implemented: daily rebalance; each day select up to 8 of 14
    components by (averaged) risk-adjusted positive 6-month performance
    with a short-term-volatility-regime penalty; risk-parity weighting
    (equal volatility budget / long-term vol) among the selected;
    component max-weight caps and a 5pp/day per-component weight-change
    limit per the brochure footnotes; 5% annualized vol target at the
    index level via a non-remunerated hypothetical cash position;
    0.50%/yr fee charged daily; ETF legs in excess of 3-month USD LIBOR
    (proxied by the 3-month T-bill rate).
  - Dual cash (Nov 20, 2026): the `bnpmom5_tbill` mode is the
    library-principle variant — same selection/weighting/vol-target,
    but the hypothetical cash position earns the 3-month T-bill
    rate (TB3MS daily accrual, the same rate the excess legs are
    measured against) instead of 0. The `bnpmom5` mode keeps the
    brochure's non-remunerated cash bit-identical. Note the _tbill
    mode is NOT the brochure index (the brochure index is
    excess-return throughout); it is a total-return-on-cash variant,
    and under leverage (scale up to 1.5) a negative cash weight
    pays the T-bill rate as borrowing cost.
  - Our deviations: BNPP's 7 futures components are not investable via
    Yahoo; we substitute liquid ETF proxies (EWJ, IEF, BWX, IGOV, TLT,
    USO, GLD) -- documented in the substitution table below. The exact
    momentum-score formula, vol-regime penalty, averaging window, and
    realized-vol window are our reconstruction of the brochure text.
    The brochure does not state a leverage cap for the vol overlay; we
    cap exposure at 150%.
  - Validation: brochure (as of Apr 30, 2026): since Dec 31, 2002 --
    4.33% annualized return, 4.96% annualized vol, return/vol 0.87;
    1Y 8.68% (vol 4.68%); 5Y -0.94% (vol 4.92%). Ours (2010-02-01 ->
    2026-10-13, ETF proxies, excess-return construction): see WHERE TO
    FIND RESULTS. Windows, proxies, and fee treatment differ, so this is
    a shape/direction check (vol lands near the 5% target), not a
    point replication.
  - Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-10 panel,
    2010-04-13 -> 2026-11-10; 2 ran, 0 omitted): bnpmom5 2.51%/0.46/
    -14.78% bit-identical to the pre-change trial; bnpmom5_tbill
    figures are in WHERE TO FIND RESULTS below.

ALGORITHM INTUITION:
  The bet: cross-asset momentum persists at 6-month horizons, and a
  risk-parity sleeve of recent winners diversifies better than a
  single-asset trend bet. Each day the index asks "which 8 of these 14
  markets have the best risk-adjusted recent trend, penalized if their
  volatility just spiked?" -- that is the momentum sleeve. Risk parity
  (equal volatility budget per holding) then stops a single hot asset
  from dominating. The 5% vol target is a shock absorber: when the
  portfolio's realized volatility exceeds 5%, the index deleverages into
  (zero-yielding) cash; when vol is calm it levers back up, so the
  investor gets a roughly constant risk dial rather than a constant
  dollar exposure.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: sustained multi-asset trends (e.g. 2019-2021 equity/bond
    co-trends) -- the daily selector rides winners and the risk-parity
    weighting keeps any single blow-up small; the vol target compounds
    calmly in low-vol regimes by running above 100% exposure.
  - Doesn't: whipsaw rotations (selector churns daily at up to 5pp/day
    per component, bleeding turnover); joint stock/bond selloffs where
    nothing has positive momentum -- the index can sit near 100% cash
    and still pay the 0.50% fee; volatility spikes force deleveraging
    exactly when rebounds are sharpest (classic vol-target lag).

PAPER-UNIQUE ITEMS:
  - Daily rebalancing with per-component 5pp/day weight-change limits
    (brochure footnote): unselected components glide to zero rather
    than dropping out instantly -- our reconstruction clips each day's
    step toward the risk-parity target starting from zero holdings, and
    the glide residual is absorbed by the hypothetical cash position
    (components are never renormalized, so the 5pp limit holds
    exactly). Transiently more than 8 components can be held during
    glides, as the brochure's footnote anticipates.
  - Momentum score = 6-month excess performance / long-term vol,
    multiplied by min(1, LTvol/STvol) so a short-term vol spike vs the
    long-term vol reduces the score; averaged over the trailing 5
    trading days ("averaged momentum score ... avoiding large
    discrepancies ... from one day to the next", brochure footnote 2).
    BNPP's exact formula is proprietary; this is our reconstruction.
  - Risk parity = equal volatility budget: weight_i proportional to
    1/long-term-vol among selected (brochure: "the weight of each
    component is determined by the ratio of its volatility budget and
    its long term volatility such that each component contributes the
    same level of risk").
  - Component max weights (brochure): equity ETFs 25% each, Japan
    equity futures 25%, commodity futures 25% each, bond futures 50%
    each, HYG 25%, EMB 15%, IYR 25%. Applied via iterative water-fill
    at the risk-parity step (Step 2). The 5% vol overlay scales all
    components proportionally afterward, so post-overlay effective
    weights can exceed the nominal caps when the overlay levers above
    100% -- this matches the brochure's ordering (caps in the
    component-weighting footnote; the vol mechanism described
    separately as scaling "exposure to each component").
  - 5% annualized vol target; realized vol = trailing 60-day (min 20d)
    annualized vol of the unlevered portfolio; scale = min(1.5,
    0.05/realized_vol). Leverage cap 150% is OUR assumption (brochure
    allows leverage at zero borrowing cost but states no cap).
  - Excess-return index: ETF legs enter as (total return - 3m USD LIBOR
    proxied by the 3m T-bill rate); futures legs enter unadjusted (no
    money-market interest per brochure). Hypothetical cash earns 0 in
    the `bnpmom5` mode; the `bnpmom5_tbill` mode pays the same 3m
    T-bill rate on the cash sleeve (X[TBILL] = 1 + rf_d, rf_d from
    TB3MS — the rate already used for the excess legs).
    0.50%/yr fee charged daily as a flat drag on the index level.
  - rf-leg repair (Nov 2026, PR #183 follow-up): the monthly TB3MS rate
    must apply EVERY trading day (rf_d = monthly rate / 252). The old
    line `rf_m.reindex(px.index, method="ffill")` did NOT do that:
    pandas reindex(method="ffill") is positional on the index, so on the
    dense fred_cache index (a row most days, TB3MS NaN except the 1sts)
    it returned NaN -- hence 0 after fillna -- on every day except
    1st-of-month trading days, and months whose 1st fell on a
    weekend/holiday contributed no rf at all (rf applied ~12 days/yr,
    ~3% of the intended drag). PR #183's +0.8bp bnpmom5 move (3.3614% ->
    3.3694% CAGR) was the difference between two broken variants: the
    trading-day grid lets every month contribute its one day (562 vs 397
    nonzero rf days). The repair drops the NaNs first --
    `rf_m.dropna().reindex(px.index, method="ffill")` -- so the monthly
    rate carries forward daily on EITHER cache grid (verified
    bit-identical results on the old calendar-daily grid and the #183
    trading-day grid). The simpler `.reindex().ffill()` was rejected: on
    the old grid a Saturday-1st stamp is dropped by reindex and that
    month silently keeps the previous month's rate (CAGR -0.6bp vs the
    repair). Effect of the repair on current data (window 2010-04-13 ->
    2026-11-10): CAGR 3.37% -> 2.51%, Sharpe 0.61 -> 0.46, MaxDD
    -10.71% -> -14.78%.
  - Component substitution table (brochure component -> our proxy):
      SPY (SPDR S&P 500 ETF Trust)            -> SPY  (direct)
      EFA (iShares MSCI EAFE ETF)             -> EFA  (direct)
      EEM (iShares MSCI Emerging Markets)    -> EEM  (direct)
      IWM (iShares Russell 2000 ETF)         -> IWM  (direct)
      BNPP Japan Equity Futures (BNPIFJP)    -> EWJ  (Japan equity ETF)
      BNPP USD 10Y Futures (BNPIFU10)        -> IEF  (7-10y Treasury ETF)
      BNPP EUR 10Y Futures (BNPIFE10)        -> BWX  (intl Treasury ETF)
      BNPP JPY 10Y Futures (BNPIFJ10)        -> IGOV (intl Treasury ETF)
      BNPP USD Long Term Treasury (BNPIFU30) -> TLT  (20y+ Treasury ETF)
      HYG (iShares iBoxx HY Corporate)       -> HYG  (direct)
      EMB (iShares JPM USD EM Bond)          -> EMB  (direct)
      S&P GSCI Crude Oil ER (SPGSCLP)        -> USO  (WTI crude ETF)
      S&P GSCI Gold ER (SPGSGCP)             -> GLD  (gold ETF)
      IYR (iShares US Real Estate)           -> IYR  (direct)
    Caps are mapped 1:1 onto the proxies (e.g. EWJ gets the 25% Japan
    equity-futures cap, USO/GLD the 25% commodity-futures caps,
    IEF/BWX/IGOV/TLT the 50% bond-futures caps).

DRAWDOWN ANATOMY (all observed from our 2010-2026 backtest; the index
  is excess-return, so levels are net of cash rates):
  1. 2022-2025 grind: peak 2022-03-08, trough 2025-04-08 (-14.78%),
     not recovered by 2026-10-13. Cause: the 2022 joint stock/bond
     selloff left almost no positive-momentum components, parking the
     index in zero-yield cash while the 0.50% fee accrued (in the
     `bnpmom5_tbill` mode the same stretch earns the T-bill rate on
     the cash sleeve instead); the
     subsequent low-trend years offered few selectable trends, so the
     index ground sideways net of fees. Mechanism: a momentum
     selector's "defense" is cash, not hedges -- in regimes where
     nothing trends up, the index earns ~0% gross and bleeds the fee.
     Lesson: expect multi-year flat-to-down stretches; the brochure's
     own 5Y figure (-0.94% ann.) shows the same.
  2. 2018 vol spike: peak 2018-01-26, trough 2019-01-21 (-10.27%),
     recovered 2020-01-15. Cause: Feb-2018 vol explosion forced the
     vol target to delever into cash, then the selector churned
     through the Q4-2018 equity selloff and was slow to re-lever into
     the 2019 recovery -- classic vol-target whipsaw (protection
     first, participation late).
     Lesson: daily vol targeting buys drawdown protection at the cost
     of rebound participation.
  3. 2015-2016 commodity/EM stress: peak 2015-04-24, trough
     2015-11-09 (-8.74%), recovered 2016-06-24. Cause: USO/GLD/EEM
     kept failing the positive-momentum screen, so the index
     concentrated in Treasuries/DM equities via risk parity.
     Lesson: the up-to-8 selection plus risk parity is what keeps a
     single crashing component from dominating -- MaxDD stayed in
     single digits while crude fell ~50%.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (bnpmom5 row) -- NOTE: do
    not edit via this file's tooling; row to be added by the map
    maintainer.
  - Full library run: data/final_summary_report.csv (BNPMomentum5 mode).
  - Smoke validation (repaired rf leg, Nov 2026; standalone trial on
    origin/main code, local taa_prices through 2026-11-10, weekday
    calendar, Convention A shift): window 2010-04-13 -> 2026-11-10:
    bnpmom5 2.51% CAGR / 0.46 Sharpe / -14.78% MaxDD; realized vol
    5.51% (vs the 5% target); avg component exposure 72.4%, avg cash
    27.6%. Pre-repair (defective rf leg) on the same window/data:
    3.37% / 0.61 / -10.71% (new-cache grid; 3.36% on the old grid --
    the PR #183 +0.8bp was the grid difference between two broken
    variants). The previously recorded 2.91% / 0.53 / -14.78%
    (2010-04-28 -> 2026-10-13) is superseded; its MaxDD already
    matched the repaired code, not the shipped code. Run
    `python strategy_bnpmom5.py` for per-mode stats.
  - Published reference: BNP brochure as of Apr 30, 2026 (see SOURCE):
    since-start 4.33%/4.96% vol; 1Y 8.68%; 5Y -0.94%.
  - Dual-cash (Nov 20, 2026; runner FILE_FILTER, Nov-10 panel,
    2010-04-13 -> 2026-11-10; 2 ran, 0 omitted): bnpmom5_tbill
    3.14%/0.57/-9.97% vs bnpmom5 2.51%/0.46/-14.78% (+0.63pp CAGR,
    MaxDD 4.81pp shallower). Mean cash weight 27.6%; realized
    gross T-bill yield on cash days 1.75%/yr; 18.1% of days the
    cash leg is negative (levered — those days pay the T-bill rate
    as borrowing cost). The earning leg moves this strategy ~6x
    Maulin's "10bps" expectation: the cash share is large and
    concentrated in the 2022-2025 grind when rates were high, so
    the delta exceeds cash share x average yield. Full record in
    the dual-cash file (see the record path in the trial note
    above).

  - pandas 3 compatibility (2026-11-16): _daily_targets() writes into
    an explicit .values.copy() and rebuilds the target frame from it
    (pandas 3 hands out read-only views under Copy-on-Write; the
    in-place row writes raised "assignment destination is read-only",
    and under pandas 2 the .values view shared memory with the frame
    it now copies). Semantics-preserving; no logic change.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BWX",
        "EEM",
        "EFA",
        "EMB",
        "EWJ",
        "GLD",
        "HYG",
        "IEF",
        "IGOV",
        "IWM",
        "IYR",
        "SPY",
        "TLT",
        "USO",
    ],
    "fmp": [],
    "fred": ["TB3MS"],
    "parquet": [],
    "csv": ["fred_cache.csv", "taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


# ============================================================
# BNP MOMENTUM MULTI-ASSET 5 MODE REGISTRY
# ============================================================
BNP_MOM5_MODE_REGISTRY = {
    "bnpmom5": {
        "tickers": {
            "components": [
                "SPY",
                "EFA",
                "EEM",
                "IWM",
                "EWJ",
                "IEF",
                "BWX",
                "IGOV",
                "TLT",
                "HYG",
                "EMB",
                "USO",
                "GLD",
                "IYR",
            ],
            "cash": "CASH",
        },
        "label": "BNP Paribas Momentum Multi-Asset 5 (labeled reconstruction)",
        "citation": (
            "BNP Paribas 'Introducing the BNP Paribas Momentum Multi-Asset "
            "5 Index' brochure (BNPIMOMA Index, launched Jan 27 2017): "
            "daily rebalance; up to 8 of 14 components selected by "
            "risk-adjusted positive momentum; risk-parity weighting; "
            "5% vol target; 0.50%/yr fee; excess-return over 3m USD LIBOR; "
            "hypothetical cash is non-remunerated (earns 0)."
        ),
    },
    "bnpmom5_tbill": {
        "tickers": {
            "components": [
                "SPY",
                "EFA",
                "EEM",
                "IWM",
                "EWJ",
                "IEF",
                "BWX",
                "IGOV",
                "TLT",
                "HYG",
                "EMB",
                "USO",
                "GLD",
                "IYR",
            ],
            "cash": "TBILL",
        },
        "label": "BNP Momentum Multi-Asset 5, T-bill cash (labeled reconstruction + library cash principle)",
        "citation": (
            "Same BNP Momentum 5 rule as bnpmom5; the hypothetical cash "
            "position earns the 3-month T-bill rate (TB3MS daily accrual) "
            "per the library cash principle (Nov 20, 2026) — NOT the "
            "brochure's non-remunerated cash. A total-return-on-cash "
            "variant of an excess-return index, not the brochure index."
        ),
    },
}
MODE_REGISTRY = {
    "bnpmom5": BNP_MOM5_MODE_REGISTRY["bnpmom5"],
    "bnpmom5_tbill": BNP_MOM5_MODE_REGISTRY["bnpmom5_tbill"],
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BNPMomentumMultiAsset5": ["bnpmom5", "bnpmom5_tbill"]}


# 14 components: brochure component -> proxy ticker
PROXIES = {
    "SPY": "SPY",  # SPDR S&P 500 ETF Trust
    "EFA": "EFA",  # iShares MSCI EAFE ETF
    "EEM": "EEM",  # iShares MSCI Emerging Markets ETF
    "IWM": "IWM",  # iShares Russell 2000 ETF
    "EWJ": "EWJ",  # proxy: BNPP Japan Equity Futures Index (BNPIFJP)
    "IEF": "IEF",  # proxy: BNPP USD 10Y Futures Index (BNPIFU10)
    "BWX": "BWX",  # proxy: BNPP EUR 10Y Futures Index (BNPIFE10)
    "IGOV": "IGOV",  # proxy: BNPP JPY 10Y Futures Index (BNPIFJ10)
    "TLT": "TLT",  # proxy: BNPP USD Long Term Treasury Futures (BNPIFU30)
    "HYG": "HYG",  # iShares iBoxx High Yield Corporate Bond ETF
    "EMB": "EMB",  # iShares JPM USD Emerging Markets Bond ETF
    "USO": "USO",  # proxy: S&P GSCI Crude Oil ER Index (SPGSCLP)
    "GLD": "GLD",  # proxy: S&P GSCI Gold Index ER (SPGSGCP)
    "IYR": "IYR",  # iShares US Real Estate ETF
}
# ETF legs (excess return over 3m rate); the rest are futures proxies
# (no money-market interest per brochure).
ETF_LEGS = {"SPY", "EFA", "EEM", "IWM", "HYG", "EMB", "IYR"}

COMPONENTS = list(PROXIES.keys())

# Brochure max-weight caps, mapped onto proxies.
MAX_W = {
    "SPY": 0.25,
    "EFA": 0.25,
    "EEM": 0.25,
    "IWM": 0.25,  # equity ETFs
    "EWJ": 0.25,  # Japan equity futures
    "IEF": 0.50,
    "BWX": 0.50,
    "IGOV": 0.50,
    "TLT": 0.50,  # bond futures
    "HYG": 0.25,
    "EMB": 0.15,
    "IYR": 0.25,  # bond ETFs / RE
    "USO": 0.25,
    "GLD": 0.25,  # commodity futures
}

N_SELECT = 8  # up to 8 of 14 components
PERF_D = 126  # 6-month performance window (trading days)
VOL_LT_D = 252  # long-term volatility window
VOL_ST_D = 63  # short-term volatility window
SCORE_AVG_D = 5  # momentum-score averaging window (brochure fn. 2)
VOL_TARGET = 0.05  # 5% annualized vol target
VOL_REAL_D = 60  # realized-vol window for the vol target
MAX_LEVERAGE = 1.5  # vol-overlay leverage cap (OUR assumption)
MAX_DW = 0.05  # 5pp/day per-component weight-change limit
ANNUAL_FEE = 0.005  # 0.50%/yr charged daily
CASH = "CASH"  # hypothetical non-remunerated cash position
TRADING_DAYS = 252


# ============================================================
# DATA
# ============================================================
def _load_inputs(components=None):
    """Daily adjusted closes for the 14 proxies + 3m T-bill rate.

    Raises loudly if a required file/ticker is missing (never silently
    degrades to a smaller universe).
    """
    if components is None:
        components = list(COMPONENTS)
    taa_path = ensure_cache("taa_prices.csv")
    if not os.path.exists(taa_path):
        raise FileNotFoundError(f"BNP Momentum 5 needs {taa_path}; refresh via data/pull_taa_prices.py")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True).sort_index()
    # Runner convention (run_all_strategies.py): weekday calendar only.
    # The shared CSV carries all-NaN weekend rows; drop them, then carry
    # the last close across exchange holidays so no NaN poisons the
    # rolling windows below.
    px = px[px.index.dayofweek < 5]
    missing = [t for t in components if t not in px.columns]
    if missing:
        raise ValueError(f"BNP Momentum 5 missing price columns: {missing}")
    px = px[components].astype(float).ffill()

    fred_path = ensure_cache("fred_cache.csv")
    if not os.path.exists(fred_path):
        raise FileNotFoundError(
            f"BNP Momentum 5 needs {fred_path} (TB3MS) for the excess-return "
            "leg; refresh via data/pull_fredmd.py or the FRED pull script"
        )
    fred = pd.read_csv(fred_path, index_col=0, parse_dates=True)
    fred.index = pd.to_datetime(fred.index)
    if "TB3MS" not in fred.columns:
        raise ValueError("fred_cache.csv lacks TB3MS for the LIBOR proxy leg")
    rf_m = fred["TB3MS"].astype(float) / 100.0
    rf_d = rf_m.dropna().reindex(px.index, method="ffill") / TRADING_DAYS
    rf_d = rf_d.fillna(0.0)
    return px, rf_d


def _excess_returns(px: pd.DataFrame, rf_d: pd.Series) -> pd.DataFrame:
    """Daily returns; ETF legs minus the 3m-rate proxy (excess return).

    Futures-proxy legs enter unadjusted (no money-market interest, per
    the brochure's excess-return definition).
    """
    r = px.pct_change(fill_method=None)
    for t in ETF_LEGS:
        r[t] = r[t] - rf_d
    return r


# ============================================================
# SELECTION + RISK PARITY
# ============================================================
def _momentum_scores(rx: pd.DataFrame) -> pd.DataFrame:
    """Averaged momentum score per component per day.

    score = (6m excess return / long-term vol) * min(1, LTvol/STvol),
    then averaged over the trailing SCORE_AVG_D days (brochure fn. 2:
    "averaged momentum score ... avoiding large discrepancies in the
    expected returns estimation from one day to the next").
    """
    # NaN-robust 6m cumulative return via log-sum (skips NaN; a single
    # missing print must not poison the whole 126-day window).
    perf = np.log1p(rx).rolling(PERF_D, min_periods=100).sum().apply(np.expm1)
    lt_vol = rx.rolling(VOL_LT_D, min_periods=126).std() * np.sqrt(TRADING_DAYS)
    st_vol = rx.rolling(VOL_ST_D, min_periods=21).std() * np.sqrt(TRADING_DAYS)
    with np.errstate(divide="ignore", invalid="ignore"):
        base = perf / lt_vol.replace(0.0, np.nan)
        penalty = (lt_vol / st_vol.replace(0.0, np.nan)).clip(upper=1.0)
        score = base * penalty
    score = score.rolling(SCORE_AVG_D, min_periods=1).mean()
    return score


def _water_fill(raw: pd.Series) -> pd.Series:
    """Apply brochure max-weight caps via iterative redistribution."""
    caps = pd.Series(MAX_W).reindex(raw.index)
    w = raw.copy()
    for _ in range(20):
        over = w > caps
        if not bool(over.any()):
            break
        excess = (w - caps).where(over, 0.0).sum()
        w = w.where(~over, caps)
        headroom = (caps - w).clip(lower=0.0)
        tot = headroom.sum()
        if tot <= 1e-12:
            break
        w = w + headroom / tot * excess
    return w / w.sum()


def _daily_targets(score: pd.DataFrame, lt_vol: pd.DataFrame) -> pd.DataFrame:
    """Risk-parity target weights among the selected components, daily.

    Select up to N_SELECT components with the highest positive averaged
    momentum score; weight selected by (1/LTvol) normalized, then caps.
    """
    idx, cols = score.index, score.columns
    target = pd.DataFrame(0.0, index=idx, columns=cols)
    s_vals = score.values
    v_vals = lt_vol.values
    t_vals = target.values.copy()  # pandas 3: .values is a read-only view (CoW); the loop writes into it
    for i in range(len(idx)):
        s = s_vals[i]
        ok = np.isfinite(s) & (s > 0) & np.isfinite(v_vals[i]) & (v_vals[i] > 0)
        if not ok.any():
            continue
        order = np.argsort(-s[ok])
        names = cols[ok][order[:N_SELECT]]
        inv = 1.0 / v_vals[i][cols.get_indexer(names)]
        raw = pd.Series(inv / inv.sum(), index=names)
        t_vals[i, cols.get_indexer(raw.index)] = _water_fill(raw).values
    # t_vals is a copy (see above), so rebuild the frame from it --
    # under pandas 2 the .values view shared memory with `target`.
    return pd.DataFrame(t_vals, index=idx, columns=cols)


def _apply_change_limit(target: pd.DataFrame) -> pd.DataFrame:
    """Brochure fn.1: |daily weight change| <= 5pp per component.

    Starts from zero (components begin unheld) and clips every day's
    step toward the risk-parity target. The residual vs the target
    (weights not summing to 1 during glides) is absorbed by the
    hypothetical cash position downstream -- components are never
    renormalized, so neither the 5pp limit nor the max-weight caps are
    broken by rescaling.
    """
    w = target.values.copy()
    prev = np.zeros(w.shape[1])
    for i in range(len(w)):
        step = np.clip(w[i] - prev, -MAX_DW, MAX_DW)
        row = prev + step
        w[i] = row
        prev = row
    return pd.DataFrame(w, index=target.index, columns=target.columns)


# ============================================================
# BNP MOMENTUM MULTI-ASSET 5
# ============================================================
class BNPMomentumMultiAsset5(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BNPMomentumMultiAsset5":
        key = mode.lower()
        if key not in BNP_MOM5_MODE_REGISTRY:
            raise ValueError(f"Unknown BNP Momentum 5 registry mode: {mode}")
        cfg = BNP_MOM5_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return BNPMomentumMultiAsset5(config=cfg, mode=key, **kwargs)

    def __init__(self, config=None, mode="bnpmom5", **kwargs):
        # 252d long-term vol + 6m performance warmup, handled explicitly
        # in run_daily_direct (data-driven start date).
        super().__init__(min_history_days=VOL_LT_D, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        t = self.config.get("tickers") or {}
        self.components = list(t.get("components", COMPONENTS))
        self.cash = t.get("cash", CASH)
        self.investable = list(self.components)

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: decision-date weights)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame = None, initial_wealth: float = 1.0) -> AlgoResult:
        px, rf_d = _load_inputs(self.components)
        if prices_daily is not None:
            px = prices_daily

        # Start once every component has valid data (IGOV binds: 2009).
        first_all = px.dropna().index.min()
        px = px.loc[first_all:].sort_index()
        rf_d = rf_d.reindex(px.index).ffill().fillna(0.0)

        rx = _excess_returns(px, rf_d)

        score = _momentum_scores(rx)
        lt_vol = rx.rolling(VOL_LT_D, min_periods=126).std() * np.sqrt(TRADING_DAYS)

        target = _daily_targets(score, lt_vol)
        w_comp = _apply_change_limit(target)

        # ---- 5% vol-target overlay ----
        r_unlevered = (w_comp * rx).sum(axis=1)
        realized = r_unlevered.rolling(VOL_REAL_D, min_periods=20).std() * np.sqrt(TRADING_DAYS)
        scale = (VOL_TARGET / realized.replace(0.0, np.nan)).clip(upper=MAX_LEVERAGE).fillna(1.0)
        # scale <= 0 guard (realized vol NaN early on -> fillna 1.0 above)
        scale = scale.clip(lower=0.0)

        B = w_comp.mul(scale, axis=0)
        B[self.cash] = 1.0 - B.sum(axis=1)

        # Warmup: weights need 252d of vol history + 20d realized vol.
        start = px.index[VOL_LT_D + VOL_REAL_D]
        B = B.loc[start:]
        cols = self.components + [self.cash]
        B = B.reindex(columns=cols).fillna(0.0)

        # X: excess-return relatives for components, 1.0 for cash,
        # minus the 0.50%/yr fee charged daily on the index level
        # (flat drag since weights sum to 1). The _tbill mode pays
        # the 3m T-bill rate on the cash sleeve instead (X[TBILL] =
        # 1 + rf_d, the same daily rate the excess legs are measured
        # against); the fee subtraction below still applies to it.
        X = pd.DataFrame(1.0, index=B.index, columns=cols)
        X[self.components] = (1.0 + rx.reindex(B.index)[self.components]).fillna(1.0)
        if self.cash == "TBILL":
            X[self.cash] = 1.0 + rf_d.reindex(B.index).fillna(0.0)
        X = X - ANNUAL_FEE / TRADING_DAYS

        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Self-contained: loads its own panel (follows the equity/daily
        # strategy convention in this repo).
        return self.run_daily_direct(None)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in BNP_MOM5_MODE_REGISTRY:
        algo = BNPMomentumMultiAsset5.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        res = algo.run(None)
        # Convention A: runner applies B.shift(1); mirror it here.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        active = res.B[algo.components].sum(axis=1)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(
            f"  Avg component exposure: {active.mean():.1%} | "
            f"Avg cash: {res.B[algo.cash].mean():.1%} | "
            f"Realized vol (ann.): "
            f"{rets.std() * np.sqrt(252):.2%}"
        )


if __name__ == "__main__":
    main()
