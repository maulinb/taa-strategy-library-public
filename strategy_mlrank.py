#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ML CROSS-SECTIONAL STOCK RANKING / SELECTION.

Predict next-month returns cross-sectionally, rank stocks, hold the top 20
equal-weight. Rebalanced monthly, traded at the next open.

SOURCE:
  - Gu, Kelly & Xiu (2020), "Empirical Asset Pricing via Machine Learning",
    Review of Financial Studies 33(5). The landmark study: ML return
    prediction on ~30,000 stocks / 60 years / 94 firm characteristics.
    Even Ridge regression found real out-of-sample signal (R^2 ~0.4%);
    gradient-boosted trees and neural nets did better (R^2 ~1-2%).
    Status: methodology adapted, NOT a replication -- G-K-X used 94
    characteristics (mostly accounting data) on the full CRSP cross-section;
    we use 16 price/volume-only features on index members (see deviations).
  - Ranking-vs-prediction literature: Hou et al. LSTM-DNN hybrid (returns as
    ranking signals for Top/Bottom long-short); "A Review of LSTM-Based Stock
    Prediction for Long-Short and Market-Neutral Portfolio Construction"
    (2026): "more accurate price predictions do not automatically guarantee
    stronger stock-picking abilities or higher portfolio returns" -- RankIC
    (Spearman rank correlation), not MSE, is the metric that matters.
  - ADX trend strength: Wilder (1978), New Concepts in Technical Trading.
  - Per-stock adaptive lookback, trend consistency (fraction of positive
    months, slope t-stat), and trend R^2 are original additions (2026-10-10,
    Maulin's direction: "don't just use fixed momentum windows -- look at
    trends per stock").
  - Fundamentals: FMP quarterly statements (income/balance/cash-flow),
    point-in-time via acceptedDate (filing date); 13 value/profitability/
    quality/growth features computed TTM or latest-quarter. Added 2026-10-10
    at Maulin's direction ("would FMP fundamental data help the ML ranking?
    G-K-X's edge came from 94 characteristics, mostly fundamental").
    mlrank_fundamental isolates fundamentals-only (Ridge, no price features).

ALGORITHM INTUITION:
  Two bets. (1) Cross-sectional return predictability exists at the monthly horizon: past winners keep winning (momentum), recent losers snap back (short-term reversal), calm stocks beat wild ones (low vol), and stocks in clean uptrends beat choppy ones. (2) Ranking is more robust than point forecasting: we only need the ORDER right, not the magnitudes. Each month-end the model scores every eligible stock, we buy the top 20 equal-weight and hold for a month. STACKED MODES (2026-10-10, Maulin's direction): standalone ML picking has RankIC~0 (mlrank_xgb 0.008, tra_k4 0.006), but ML may add value ranking WITHIN a momentum-selected set. mom50_xgb{10,20,30}: 12-1 momentum selects the top-50 pool, xgb ranks within it, hold top-N. xgb50_mom20 (reverse): xgb selects the top-50 pool, momentum...

WHEN IT WORKS:
  Trending, dispersive markets where momentum and trend-consistency features fire together (e.g. 2017, 2019, 2021 factor trends). Cross-sectional dispersion is the fuel: the wider the spread between winners and losers, the more rank signal is worth.

WHEN IT DOESN'T:
  Momentum crashes (Mar-2020 style V-reversals: the model loads up on pre-crash winners, then they collapse). Factor crowding / sudden leadership rotation (2022 growth-to-value flip). Low-dispersion grind markets where ranks are noise. Monthly turnover means whipsaw months cost real money even at 2bps.

PAPER-UNIQUE ITEMS (our deviations from G-K-X):
  - Features: 15 price/volume/trend features + 13 FMP fundamental features
    (28 total for mlrank_ridge/xgb/ensemble). Fundamentals are quarterly,
    PIT via acceptedDate (filing date; period-end + 45d fallback), TTM-summed
    flows, forward-filled to monthly -- documented staleness: up to ~4 months
    between filings. Still far fewer than their 94 characteristics.
  - Fundamental coverage: pulled for current S&P 500 members only (~500
    tickers, 60 quarters). Historical PIT members that left the index lack
    fundamentals -> training set tilts toward survivors in early years.
    Labeled survivorship bias; the price-only modes are unaffected.
  - Universe: S&P 500 / Nasdaq-100 / Dow-30 PIT members (not full CRSP).
    Concentrated large-cap cross-section: less dispersion, harder problem.
  - Target: raw next-21-trading-day return (they used monthly returns;
    equivalent).
  - Training: walk-forward, expanding window, refit every 12 months
    (they used a single 1987-2016 train / 1987-2021 test split with annual
    refits in later work). Minimum 12 labeled months before first fit.
  - Portfolio: top-20 equal-weight long-only (they studied decile sorts /
    long-short). No shorting: single-name short costs/constraints not modeled.
  - XGBoost: xgboost.XGBRegressor (their "GBRT" was sklearn-style boosted
    trees; XGBoost is the modern equivalent). XGB modes are fit with
    xgboost 3.4.1 in the pandas-3 environment (vs 2.1.3 in the Nov 16
    baseline venv); the pandas-3 numbers are the reference -- the delta
    is a library-version effect, not a code bug and not nondeterminism
    (adjudication Nov 18, 2026: p3 trial runs bit-identical).
  - mlrank_momonly: pure 12m-skip-1m momentum rank, no ML -- isolates
    whether the ML adds anything beyond naive momentum sorting.
  - mlrank_adaptivetrend: no ML at all -- per-stock adaptive trend score
    (best trailing window + consistency + regime), equal-weighted z-scores.

DRAWDOWN ANATOMY (observed, 2017-03-01 -> 2026-10-09, bias-free):
  - mlrank_xgb worst: -61.9% MaxDD. Mechanism: XGBoost overfits noisy
    monthly labels; concentrated top-20 amplifies stock-specific crashes.
    Highest turnover (7.0x/yr) compounds the damage.
  - mlrank_ridge: -45.3% MaxDD. Simpler model, less overfit than XGB, but
    the 28-feature set still loads on high-beta winners that crash together.
  - mlrank_momonly: -40.6% MaxDD. Pure momentum crash exposure (Mar-2020
    V-reversal: holds pre-crash winners into the hole).
  - mlrank_fundamental: -34.1% MaxDD, the shallowest. Value/profitability
    tilt is defensive; lowest turnover (2.3x/yr) avoids whipsaw.
  Lesson: on 2017-2026 large caps, ML complexity hurts -- the best
  risk-adjusted mode is either simple momentum (CAGR) or fundamentals-only
  (Sharpe/drawdown). RankIC ~0 everywhere: returns come from factor tilts,
  not true rank prediction.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_mlrank.py")
  - Validation: data/mlrank_validation_20261010.csv (per-mode CAGR/Sharpe/
    MaxDD/turnover/RankIC vs equal-weight benchmark)
  - Full library run: data/final_summary_report.csv
  - Plots: plots/ (dashboard PNGs named by mode)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, features, models, or data sources, you MUST update the
  documentation sections above to match. Specifically:
  - New/changed features: update PAPER-UNIQUE ITEMS + the FEATURES table.
  - New modes: add to MODES, MODE_REGISTRY, and the validation table.
  - Lookahead audit: every feature must use data available AT the month-end
    close. Training labels may use future data ONLY for month-ends strictly
    in the past. If you add a feature, prove its PIT status in comments.
  Stale docs are worse than no docs; mark "needs review" over wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge

try:
    import xgboost as xgb

    HAS_XGB = True
except ImportError:
    HAS_XGB = False

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
# MLRank self-loads its PIT OHLCV/fundamental panels (index="sp500");
# SPY is the non-empty panel the runner supplies per required_tickers().
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["fundamentals_pit_q.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------

GAMMA = 0.0002  # 2bps one-way transaction cost
TOP_K = 20  # stocks held
MIN_ELIGIBLE = 5  # below this, hold cash
FWD_DAYS = 21  # forward window ~= 1 month (trading days)
HIST_DAYS = 260  # price history required for eligibility (~12m + buffer)
MIN_TRAIN_MONTHS = 12  # labeled months before first model fit
REFIT_EVERY = 12  # refit cadence (months); expanding window
HITRATE_K = 12  # trailing months for per-stock window hit-rate
MOM_WINDOWS = {  # candidate momentum windows (trading days)
    "1m": 21,
    "3m": 63,
    "6m": 126,
    "12m": 252,  # computed skip-1m: C(t-21)/C(t-252)
}

MODE_PARAMS = {
    # features: "price" (15 price/volume/trend) | "fund" (13 fundamentals)
    #           | "all" (28 = price + fundamentals)
    "mlrank_ridge": {"model": "ridge", "features": "all"},
    "mlrank_xgb": {"model": "xgb", "features": "all"},
    "mlrank_ensemble": {"model": "ensemble", "features": "all"},
    "mlrank_momonly": {"model": "momonly", "features": "price"},
    "mlrank_adaptivetrend": {"model": "adaptivetrend", "features": "price"},
    "mlrank_fundamental": {"model": "ridge", "features": "fund"},
}

FEATURES = [
    # --- fixed-window momentum (relative) ---
    "ret_1m",  # 21d return (also the short-term reversal input)
    "ret_3m",  # 63d return
    "ret_6m",  # 126d return
    "ret_12m_skip",  # 252d return skipping most recent 21d (standard momentum)
    # --- risk ---
    "vol_3m",  # 63d realized vol, annualized
    # --- absolute momentum (signed, own trailing) ---
    "sma200_dist",  # C/SMA200 - 1 : distance above/below long trend
    "abs_trend200",  # 1{C > SMA200} : absolute uptrend flag
    "abs_12m_pos",  # 1{ret_12m_skip > 0} : absolute 12m winner flag
    # --- size ---
    "size_logdvol",  # log(63d mean dollar volume) : size proxy
    # --- adaptive per-stock trend (Maulin 2026-10-10) ---
    "mom_best",  # momentum at the stock's own best trailing window
    "best_hitrate",  # trailing hit-rate of that best window (confidence)
    "frac_pos_12m",  # fraction of last 12 monthly returns > 0 (persistence)
    "slope_tstat",  # t-stat of log-price-on-time slope, trailing 126d
    "r2_trend",  # R^2 of log-price on time, trailing 126d (clean vs choppy)
    "adx14",  # Wilder ADX(14) : trend strength 0-100
]

FUND_FEATURES = [
    # --- value (all PIT via acceptedDate; price = month-end close) ---
    "ey_ttm",  # earnings yield = TTM net income / market cap
    "bp",  # book/price = total equity / market cap
    "sp_ttm",  # sales/price = TTM revenue / market cap
    "ebitda_ev",  # TTM EBITDA / enterprise value
    # --- profitability ---
    "roe_ttm",  # TTM net income / total equity
    "roa_ttm",  # TTM net income / total assets
    "gross_margin",  # latest quarter gross profit / revenue
    "op_margin",  # latest quarter operating income / revenue
    # --- quality / leverage ---
    "debt_equity",  # total debt / total equity
    "current_ratio",  # current assets / current liabilities
    "fcf_yield",  # TTM free cash flow / market cap
    # --- growth ---
    "rev_growth_yoy",  # quarter revenue vs 4 quarters ago
    "earn_growth_yoy",  # quarter net income vs 4 quarters ago
]

FUND_CSV = os.path.join(HERE, "data", "fundamentals_pit_q.csv")


# ---------------------------------------------------------------------------
# Feature engineering (all PIT: uses data <= the as-of date only)
# ---------------------------------------------------------------------------


def _wilder_smooth(s, n):
    """Wilder's smoothing = ewm(alpha=1/n, adjust=False)."""
    return s.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def compute_adx(high, low, close, n=14):
    """Wilder ADX(n). PIT: uses high/low/close <= as-of date only."""
    up = high.diff()
    dn = -low.diff()
    plus_dm = pd.DataFrame(np.where((up > dn) & (up > 0), up, 0.0), index=high.index, columns=high.columns)
    plus_dm = plus_dm.where(high.notna(), np.nan)
    minus_dm = pd.DataFrame(np.where((dn > up) & (dn > 0), dn, 0.0), index=low.index, columns=low.columns)
    minus_dm = minus_dm.where(low.notna(), np.nan)
    # True Range = max(high-low, |high-prev close|, |low-prev close|)
    tr = pd.DataFrame(
        np.maximum.reduce(
            [
                (high - low).to_numpy(),
                (high - close.shift(1)).abs().to_numpy(),
                (low - close.shift(1)).abs().to_numpy(),
            ]
        ),
        index=high.index,
        columns=high.columns,
    )
    atr = _wilder_smooth(tr, n)
    plus_di = 100.0 * _wilder_smooth(plus_dm, n) / atr
    minus_di = 100.0 * _wilder_smooth(minus_dm, n) / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return _wilder_smooth(dx, n)


def build_daily_features(closes, highs, lows, volumes):
    """Vectorized daily feature panels. All outputs use data <= each date."""
    logc = np.log(closes)
    feats = {}
    feats["ret_1m"] = closes / closes.shift(21) - 1.0
    feats["ret_3m"] = closes / closes.shift(63) - 1.0
    feats["ret_6m"] = closes / closes.shift(126) - 1.0
    feats["ret_12m_skip"] = closes.shift(21) / closes.shift(252) - 1.0
    feats["vol_3m"] = logc.diff().rolling(63).std() * np.sqrt(252)
    sma200 = closes.rolling(200).mean()
    feats["sma200_dist"] = closes / sma200 - 1.0
    feats["abs_trend200"] = (closes > sma200).astype(float)
    feats["abs_12m_pos"] = (feats["ret_12m_skip"] > 0).astype(float)
    feats["size_logdvol"] = np.log((closes * volumes).rolling(63).mean())
    feats["adx14"] = compute_adx(highs, lows, closes, 14)
    return feats


def sample_monthly(daily_df, month_ends):
    """Sample a daily DataFrame at month-ends -> (n_months x n_tickers)."""
    return daily_df.loc[month_ends]


def trend_regression_stats(logc_window):
    """Slope t-stat and R^2 of log-price on time.

    logc_window: (T, N) array, T trailing closes (log), N stocks.
    Returns (tstat[N], r2[N]). NaN where insufficient data.
    PIT: caller passes only data <= as-of date.
    """
    T, N = logc_window.shape
    x = np.arange(T, dtype=float)
    x = x - x.mean()
    sxx = (x**2).sum()
    valid = ~np.isnan(logc_window).any(axis=0)
    tstat = np.full(N, np.nan)
    r2 = np.full(N, np.nan)
    if valid.any():
        Y = logc_window[:, valid]
        yc = Y - Y.mean(axis=0, keepdims=True)
        slope = (x[:, None] * yc).sum(axis=0) / sxx
        yhat = slope[None, :] * x[:, None]
        ss_res = ((yc - yhat) ** 2).sum(axis=0)
        ss_tot = (yc**2).sum(axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            r2v = 1.0 - ss_res / ss_tot
            se = np.sqrt(ss_res / max(T - 2, 1) / sxx)
            tv = slope / se
        r2[valid] = np.where(ss_tot > 0, r2v, 0.0)
        tstat[valid] = tv
    return tstat, r2


# ---------------------------------------------------------------------------
# Fundamental features (PIT via acceptedDate)
# ---------------------------------------------------------------------------


def _parse_fund_csv(path=FUND_CSV):
    """Load quarterly statements; derive the PIT as-of date per statement.

    PIT rule: a statement is usable at month-end t iff its filing date
    (acceptedDate) <= t. When acceptedDate is missing, fall back to
    period-end + 45 days (standard reporting lag). [LABELED assumption]
    """
    df = pd.read_csv(path)
    df["period_date"] = pd.to_datetime(df["date"])
    acc = pd.to_datetime(df["acceptedDate"], errors="coerce")
    fallback = df["period_date"] + pd.Timedelta(days=45)
    df["asof_date"] = acc.fillna(fallback)
    # numeric coercion
    num_cols = [
        "revenue",
        "grossProfit",
        "operatingIncome",
        "ebitda",
        "netIncome",
        "weightedAverageShsOutDil",
        "totalStockholdersEquity",
        "totalAssets",
        "totalCurrentAssets",
        "totalCurrentLiabilities",
        "totalDebt",
        "cashAndCashEquivalents",
        "operatingCashFlow",
        "capitalExpenditure",
    ]
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    # Merge the 3 statement rows (income/balance/cashflow) per filing:
    # one row per (symbol, period_date, asof_date), first valid value per
    # field. Different filings of the SAME period (restatements) stay as
    # separate rows so the vintage logic can pick the right one per as-of
    # date -- collapsing them would leak restated values backwards. [PIT]
    df["asof_key"] = df["asof_date"].astype(str)
    agg = {c: "first" for c in num_cols if c in df.columns}
    df = df.groupby(["symbol", "period_date", "asof_key"], as_index=False).agg(agg)
    df["asof_date"] = pd.to_datetime(df["asof_key"])
    return df.sort_values(["symbol", "asof_date"]).reset_index(drop=True)


def _vintage_field(s, field):
    """Per-period latest-known values as a function of as-of time.

    Returns (asof_dates, periods, values): values[k, p] = value of `field`
    for fiscal period p as known at asof_dates[k] (latest filing with
    filing date <= asof_dates[k]). This is vintage-correct: restatements
    filed later do NOT leak into earlier as-of dates. [PIT]
    """
    s = s.sort_values("asof_date")
    asofs = pd.DatetimeIndex(s["asof_date"].unique())
    periods = pd.DatetimeIndex(sorted(s["period_date"].unique()))
    # last filing per (asof, period): pivot then ffill along asof
    piv = s.pivot_table(index="asof_date", columns="period_date", values=field, aggfunc="last")
    piv = piv.reindex(asofs).ffill()
    piv = piv.reindex(columns=periods)
    return asofs, periods, piv.to_numpy(dtype=float)


# FX-FUNDPANEL-CACHE-01: in-process memo. The panels depend only on the
# fundamentals CSV, the ticker set, the month-ends and the month-end closes,
# none of which vary by mode, so build once per process (shared by mlrank and
# qlib_tra). Callers mutate the returned frames, so hand out copies.
_FUND_PANEL_CACHE = {}
_FUND_PANEL_STATS = {"hits": 0, "misses": 0}


def _fund_panel_key(closes, month_ends):
    me = pd.DatetimeIndex(month_ends)
    try:
        src = (FUND_CSV, os.path.getmtime(FUND_CSV))
    except OSError:
        src = (FUND_CSV, None)
    cl = closes.reindex(me).to_numpy(dtype=float)
    return (src, tuple(closes.columns), tuple(me.asi8), hash(np.ascontiguousarray(cl).tobytes()))


def build_fundamental_panels(fund_df, closes, month_ends):
    """Memoized wrapper around _build_fundamental_panels (see FUND_CSV).

    fund_df must be the parsed FUND_CSV (as at the only call site)."""
    key = _fund_panel_key(closes, month_ends)
    hit = _FUND_PANEL_CACHE.get(key)
    if hit is None:
        _FUND_PANEL_STATS["misses"] += 1
        hit = _build_fundamental_panels(fund_df, closes, month_ends)
        _FUND_PANEL_CACHE[key] = hit
    else:
        _FUND_PANEL_STATS["hits"] += 1
    if os.environ.get("TAA_FUNDPANEL_CACHE_DEBUG"):
        print(f"[fundpanel-cache] {_FUND_PANEL_STATS}", flush=True)
    return {f: df.copy() for f, df in hit.items()}


def _build_fundamental_panels(fund_df, closes, month_ends):
    """PIT fundamental feature panels: (n_months x n_tickers) per feature.

    Vintage-correct: for month-end t, each fiscal period contributes the
    values from its latest filing with filing date <= t (restatements do
    not leak backwards). TTM flow variables = sum of the 4 quarterly
    periods ending at the latest known period (required to span <= 400
    days, else NaN). YoY compares the latest quarter to the quarter
    ~365 days prior (300-430d window). Market cap uses the month-end
    close (known at t) times diluted shares from the latest filing.
    """
    tickers = list(closes.columns)
    me = pd.DatetimeIndex(month_ends)
    # Perf (timeout fix): fill numpy arrays positionally and wrap them in
    # DataFrames at the end; per-cell .loc setitem (14 per ticker-month) and
    # a full-table symbol scan per ticker dominated the runtime.
    out_np = {f: np.full((len(me), len(tickers)), np.nan) for f in FUND_FEATURES}
    _rows_by_sym = fund_df.groupby("symbol", sort=False).indices

    flow = ["revenue", "netIncome", "ebitda", "operatingCashFlow", "capitalExpenditure"]
    point = [
        "grossProfit",
        "operatingIncome",
        "totalStockholdersEquity",
        "totalAssets",
        "totalCurrentAssets",
        "totalCurrentLiabilities",
        "totalDebt",
        "cashAndCashEquivalents",
        "weightedAverageShsOutDil",
    ]
    me_np = me.to_numpy()

    for ti, tkr in enumerate(tickers):
        _pos = _rows_by_sym.get(tkr)
        if _pos is None:
            continue
        s = fund_df.iloc[_pos]
        # vintage matrices per field: (asof x period)
        vin = {}
        asofs = periods = None
        for fld in flow + point:
            a, p, v = _vintage_field(s, fld)
            vin[fld] = v
            asofs, periods = a, p
        if len(asofs) == 0 or len(periods) == 0:
            continue
        # month-end -> vintage row: latest asof <= t
        vrow = np.searchsorted(asofs.to_numpy(), me_np, side="right") - 1
        per_np = periods.to_numpy()
        cl = closes[tkr].loc[me].to_numpy(dtype=float)
        for j in range(len(me)):
            r = vrow[j]
            if r < 0:
                continue
            # latest 5 known periods (by period end date)
            known = ~np.isnan(vin["revenue"][r])
            if known.sum() < 4:
                continue
            pidx = np.where(known)[0][-5:]
            plast = pidx[-1]
            # TTM span check: 4 quarters ending at plast within 400 days
            span = (per_np[plast] - per_np[pidx[-4]]).astype("timedelta64[D]").astype(float)
            if span > 400 or span < 0:
                continue
            ttm = {c: np.nansum(vin[c][r, pidx[-4:]]) for c in flow}
            # require all 4 quarters present per flow field
            for c in flow:
                if np.isnan(vin[c][r, pidx[-4:]]).any():
                    ttm[c] = np.nan
            px = cl[j]
            if not np.isfinite(px) or px <= 0:
                continue
            shares = vin["weightedAverageShsOutDil"][r, plast]
            if not np.isfinite(shares) or shares <= 0:
                continue
            mktcap = px * shares
            eq = vin["totalStockholdersEquity"][r, plast]
            if not np.isfinite(eq) or eq <= 0:
                continue  # negative book: ratios meaningless -> NaN
            debt = vin["totalDebt"][r, plast]
            cash = vin["cashAndCashEquivalents"][r, plast]
            debt = 0.0 if not np.isfinite(debt) else debt
            cash = 0.0 if not np.isfinite(cash) else cash
            ev = mktcap + debt - cash
            rev_q = vin["revenue"][r, plast]
            # YoY vs 4 periods back (~365d)
            yoy = {}
            for c in ["revenue", "netIncome"]:
                yoy[c] = np.nan
                if len(pidx) == 5:
                    gap = (per_np[plast] - per_np[pidx[0]]).astype("timedelta64[D]").astype(float)
                    base = vin[c][r, pidx[0]]
                    cur = vin[c][r, plast]
                    if 300 <= gap <= 430 and np.isfinite(base) and base != 0 and np.isfinite(cur):
                        yoy[c] = (cur - base) / abs(base)
            assets = vin["totalAssets"][r, plast]
            vals = {
                "ey_ttm": ttm["netIncome"] / mktcap,
                "bp": eq / mktcap,
                "sp_ttm": ttm["revenue"] / mktcap,
                "ebitda_ev": ttm["ebitda"] / ev if ev > 0 else np.nan,
                "roe_ttm": ttm["netIncome"] / eq,
                "roa_ttm": ttm["netIncome"] / assets,
                "gross_margin": vin["grossProfit"][r, plast] / rev_q if rev_q else np.nan,
                "op_margin": vin["operatingIncome"][r, plast] / rev_q if rev_q else np.nan,
                "debt_equity": debt / eq,
                "current_ratio": vin["totalCurrentAssets"][r, plast] / vin["totalCurrentLiabilities"][r, plast],
                "fcf_yield": (ttm["operatingCashFlow"] - ttm["capitalExpenditure"]) / mktcap,
                "rev_growth_yoy": yoy["revenue"],
                "earn_growth_yoy": yoy["netIncome"],
            }
            for f, v in vals.items():
                out_np[f][j, ti] = v
    return {f: pd.DataFrame(out_np[f], index=me, columns=tickers) for f in FUND_FEATURES}


# ---------------------------------------------------------------------------
# Strategy
# ---------------------------------------------------------------------------


class MLRank(Algo):
    """ML cross-sectional rank selector: predict, rank, hold top-20."""

    PRICE_TYPE = "absolute"

    def __init__(
        self,
        mode="mlrank_ridge",
        index="sp500",
        gamma=GAMMA,
        top_k=TOP_K,
        ridge_alpha=1.0,
        start=None,
        xgb_params=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30", "sp600"):
            raise ValueError("index must be sp500|nasdaq100|dow30|sp600")
        if MODE_PARAMS[mode]["model"] == "xgb" and not HAS_XGB:
            raise ImportError("xgboost not installed; cannot use mlrank_xgb")
        self.mode = mode
        self.model_kind = MODE_PARAMS[mode]["model"]
        self.feature_set = MODE_PARAMS[mode]["features"]
        self.index = index
        self.gamma = gamma
        self.top_k = top_k
        self.ridge_alpha = ridge_alpha
        # start: optional "YYYY-MM-DD"; no trades before this date (used to
        # force a common validation window across modes with different
        # data requirements).
        self.start = pd.Timestamp(start) if start else None
        self.xgb_params = xgb_params or dict(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            n_jobs=-1,
            random_state=42,
        )
        # fitted state (walk-forward)
        self._fitted = None
        self._fitted_through = -1

    @classmethod
    def from_registry(cls, mode="mlrank_ridge", **kwargs):
        return cls(mode=mode, **kwargs)

    def _feature_list(self):
        if self.feature_set == "price":
            return FEATURES
        if self.feature_set == "fund":
            return FUND_FEATURES
        return FEATURES + FUND_FEATURES

    # -- data ------------------------------------------------------------
    def _load_ohlcv(self):
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}. Generate it with:\n  python3 data/pull_ohlcv.py --index {self.index}")
        df = pd.read_parquet(path)
        return (df["Open"], df["High"], df["Low"], df["Close"], df["Volume"])

    def _month_ends(self, closes):
        return closes.groupby([closes.index.year, closes.index.month]).tail(1).index

    def _eligible(self, closes, volumes, asof_pos, members):
        """PIT members at the rebalance date with >= HIST_DAYS of history.

        PIT: members_on(asof) uses membership spells only; the history
        requirement uses closes/volumes up to and including asof.
        """
        win_c = closes.iloc[max(0, asof_pos - HIST_DAYS + 1) : asof_pos + 1]
        win_v = volumes.iloc[max(0, asof_pos - HIST_DAYS + 1) : asof_pos + 1]
        ok_hist = win_c.notna().all() & (win_v.fillna(0) > 0).all() & (win_c > 0).all()
        cand = [t for t in members if t in closes.columns]
        return [t for t in cand if ok_hist.get(t, False)]

    # -- features ----------------------------------------------------------
    def _assemble_monthly(self, closes, highs, lows, volumes, month_ends, members_by_me):
        """Build monthly feature panels + forward returns. All PIT.

        Returns dict of (n_months x n_tickers) DataFrames, aligned to
        month_ends, plus fwd_ret panel. A ticker-month cell is NaN when the
        ticker was ineligible that month (not a PIT member or short history).
        """
        feats = build_daily_features(closes, highs, lows, volumes)
        mp = {k: sample_monthly(v, month_ends) for k, v in feats.items()}
        # monthly returns (month-end to month-end) for frac_pos_12m
        me_close = sample_monthly(closes, month_ends)
        mret = me_close.pct_change()
        mp["frac_pos_12m"] = (mret > 0).rolling(12).mean()
        # forward 21-trading-day return, positional (PIT label for training)
        pos = {d: i for i, d in enumerate(closes.index)}
        fwd = pd.DataFrame(np.nan, index=month_ends, columns=closes.columns)
        cp = closes.to_numpy()
        for j, d in enumerate(month_ends):
            i = pos[d]
            if i + FWD_DAYS < len(closes):
                fwd.iloc[j] = cp[i + FWD_DAYS] / cp[i] - 1.0
        mp["fwd_ret"] = fwd
        # slope t-stat / R^2 of log-price on time, trailing 126d, per month-end
        logc = np.log(closes.to_numpy())
        tstat = pd.DataFrame(np.nan, index=month_ends, columns=closes.columns)
        r2 = pd.DataFrame(np.nan, index=month_ends, columns=closes.columns)
        for j, d in enumerate(month_ends):
            i = pos[d]
            if i + 1 >= 126:
                ts, r = trend_regression_stats(logc[i - 125 : i + 1])
                tstat.iloc[j] = ts
                r2.iloc[j] = r
        mp["slope_tstat"] = tstat
        mp["r2_trend"] = r2
        # per-stock best momentum window by trailing hit-rate (adaptive)
        mom_panels = {
            "1m": mp["ret_1m"],
            "3m": mp["ret_3m"],
            "6m": mp["ret_6m"],
            "12m": mp["ret_12m_skip"],
        }
        best, hit = self._best_window_panels(mom_panels, fwd)
        mp["mom_best"] = best
        mp["best_hitrate"] = hit
        # fundamental panels (PIT via acceptedDate), if the CSV exists
        if os.path.exists(FUND_CSV):
            fund_df = _parse_fund_csv(FUND_CSV)
            fund_panels = build_fundamental_panels(fund_df, closes, month_ends)
            mp.update(fund_panels)
        # eligibility mask -> NaN out ineligible ticker-months
        for j, d in enumerate(month_ends):
            elig = set(self._eligible(closes, volumes, pos[d], members_by_me[j]))
            drop = [t for t in mp["ret_1m"].columns if t not in elig]
            for k in mp:
                if k == "fwd_ret":
                    continue
                mp[k].iloc[j, mp[k].columns.get_indexer(drop)] = np.nan
        return mp

    def _best_window_panels(self, mom_panels, fwd):
        """Per-stock optimal momentum window by trailing sign hit-rate.

        For month-end j and window w: hit-rate = fraction of the past
        HITRATE_K months s (with realized forward return known by j) where
        sign(mom_w(s)) == sign(fwd(s)). Best window = argmax hit-rate
        (ties -> longest window). All inputs are PIT at j.
        """
        keys = list(mom_panels.keys())
        months = mom_panels[keys[0]].index
        cols = mom_panels[keys[0]].columns
        mom_best_arr = np.full((len(months), len(cols)), np.nan)
        best_hit_arr = np.full((len(months), len(cols)), np.nan)
        fwd_sign = np.sign(fwd.to_numpy())
        mom_sign = {k: np.sign(mom_panels[k].to_numpy()) for k in keys}
        # window length for tie-breaking (longest wins)
        wlen = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}
        for j in range(len(months)):
            s0 = max(0, j - HITRATE_K)
            if j - s0 < 6:  # need >=6 signal months; else NaN (fall back later)
                continue
            hits = {}
            for k in keys:
                agree = mom_sign[k][s0:j] == fwd_sign[s0:j]
                valid = ~np.isnan(mom_sign[k][s0:j]) & ~np.isnan(fwd_sign[s0:j])
                with np.errstate(invalid="ignore"):
                    hits[k] = np.where(valid.sum(axis=0) >= 6, (agree & valid).sum(axis=0) / valid.sum(axis=0), np.nan)
            hitmat = np.column_stack([hits[k] for k in keys])  # (K, n)
            # argmax with tie -> longest window: add tiny epsilon by length
            eps = np.array([wlen[k] for k in keys]) * 1e-9
            with np.errstate(invalid="ignore"):
                hit_f = np.where(np.isnan(hitmat), -np.inf, hitmat)
            best_idx = np.argmax(hit_f + eps[None, :], axis=1)
            best_idx = np.where(np.isnan(hitmat).all(axis=1), -1, best_idx)
            momstack = np.column_stack([mom_panels[k].to_numpy()[j] for k in keys])
            take = best_idx >= 0
            mom_best_arr[j, take] = momstack[take, best_idx[take]]
            best_hit_arr[j, take] = hitmat[take, best_idx[take]]
        return (
            pd.DataFrame(mom_best_arr, index=months, columns=cols),
            pd.DataFrame(best_hit_arr, index=months, columns=cols),
        )

    # -- models ------------------------------------------------------------
    def _fit_one(self, kind, X, y):
        """Fit a single model on stacked (months x stocks) training data."""
        if kind == "ridge":
            m = Ridge(alpha=self.ridge_alpha)
        elif kind == "xgb":
            m = xgb.XGBRegressor(**self.xgb_params)
        else:
            raise ValueError(kind)
        m.fit(X, y)
        return m

    def _predict(self, fitted, key, X):
        return fitted[key].predict(X)

    def _maybe_refit(self, mp, j):
        """Annual expanding-window refit. Returns fitted model or None."""
        if self.model_kind in ("momonly", "adaptivetrend"):
            return None
        if j - self._fitted_through < REFIT_EVERY and self._fitted is not None:
            return self._fitted
        # stack all labeled months strictly before j
        Xs, ys = [], []
        for s in range(j):
            row = mp["fwd_ret"].iloc[s]
            ok = row.notna()
            if ok.sum() < 10:
                continue
            feats = self._feature_list()
            fmat = pd.DataFrame({f: mp[f].iloc[s] for f in feats})
            fmat = fmat.loc[ok].dropna()  # per-stock complete cases
            if len(fmat) < 50:
                continue
            # z-score each feature across stocks within month s (PIT)
            z = (fmat - fmat.mean()) / fmat.std().replace(0, np.nan)
            Xs.append(z.clip(-3, 3).fillna(0.0).to_numpy())
            ys.append(row.loc[fmat.index].to_numpy())
        if len(Xs) < MIN_TRAIN_MONTHS or not Xs:
            return None
        X = np.vstack(Xs)
        y = np.concatenate(ys)
        # drop any residual NaN rows (shouldn't happen, but be safe)
        good = ~(np.isnan(X).any(axis=1) | np.isnan(y))
        X, y = X[good], y[good]
        if len(y) < 500:
            return None
        kinds = ("ridge", "xgb") if self.model_kind == "ensemble" else (self.model_kind,)
        self._fitted = {k: self._fit_one(k, X, y) for k in kinds}
        self._fitted_through = j
        return self._fitted

    # -- scoring -----------------------------------------------------------
    def _score_month(self, mp, j, fitted):
        """Return (scores Series indexed by ticker, eligible tickers).

        Scores are cross-sectional; higher = more attractive. PIT: uses
        features at month-end j only (model fitted on months < j).
        """
        feats = self._feature_list()
        fmat = pd.DataFrame({f: mp[f].iloc[j] for f in feats})
        # eligible = rows where the core features exist
        core = [f for f in ("ret_12m_skip", "ret_1m", "vol_3m") if f in feats] or feats[:3]
        elig = fmat.dropna(subset=core).index
        if len(elig) < MIN_ELIGIBLE:
            return None, []
        fmat = fmat.loc[elig]

        kind = self.model_kind
        if kind in ("ridge", "xgb", "ensemble"):
            fmat = fmat.dropna()
            if len(fmat) < MIN_ELIGIBLE or fitted is None:
                return None, []
            z = (fmat - fmat.mean()) / fmat.std().replace(0, np.nan)
            X = z[self._feature_list()].clip(-3, 3).fillna(0.0).to_numpy()
            if kind in ("ridge", "xgb"):
                scores = pd.Series(self._predict(fitted, kind, X), index=fmat.index)
            else:  # ensemble: average of ranks from both models
                from scipy.stats import rankdata

                pr = self._predict(fitted, "ridge", X)
                px = self._predict(fitted, "xgb", X)
                scores = pd.Series((rankdata(pr) + rankdata(px)) / 2.0, index=fmat.index)
            return scores, list(fmat.index)

        if kind == "momonly":
            # Pure momentum rank: 12m return skipping most recent month.
            return mp["ret_12m_skip"].iloc[j].loc[elig], list(elig)

        if kind == "adaptivetrend":
            # No ML: equal-weighted z-scores of adaptive trend components.
            # mom_best falls back to ret_12m_skip where hit-rate history
            # is too short (<6 months). [LABELED fallback]
            comp = pd.DataFrame(
                {
                    "mom_best": mp["mom_best"].iloc[j].loc[elig].fillna(mp["ret_12m_skip"].iloc[j].loc[elig]),
                    "frac_pos_12m": mp["frac_pos_12m"].iloc[j].loc[elig],
                    "slope_tstat": mp["slope_tstat"].iloc[j].loc[elig],
                    "r2_trend": mp["r2_trend"].iloc[j].loc[elig],
                    "adx14": mp["adx14"].iloc[j].loc[elig],
                }
            ).dropna()
            if len(comp) < MIN_ELIGIBLE:
                return None, []
            z = (comp - comp.mean()) / comp.std().replace(0, np.nan)
            scores = z.clip(-3, 3).fillna(0.0).sum(axis=1)
            return scores, list(comp.index)

        raise ValueError(kind)

    # -- engine ------------------------------------------------------------
    def _run_monthly(self, initial_wealth=1.0):
        """Monthly rebalance, next-open execution (Maulin's rule).

        At month-end close t: compute scores from data <= t, select top-K.
        Next trading day d: old portfolio earns overnight (O_d/C_t), trade to
        new weights at the open paying gamma on turnover, new portfolio earns
        intraday (C_d/O_d). Hold (buy-and-hold) until next rebalance.
        """
        opens, highs, lows, closes, volumes = self._load_ohlcv()
        dates = closes.index
        n_days = len(dates)
        pos = {d: i for i, d in enumerate(dates)}
        month_ends = self._month_ends(closes)
        M = len(month_ends)
        members_by_me = [members_on(self.index, d.date().isoformat()) for d in month_ends]
        mp = self._assemble_monthly(closes, highs, lows, volumes, month_ends, members_by_me)

        # common start: first month-end where every mode could trade
        first_j = self._first_tradable(mp, month_ends)
        if first_j is None or first_j >= M - 1:
            raise RuntimeError("No tradable month found")

        tickers_u = sorted(
            set().union(*[set(mp["ret_1m"].columns[mp["ret_1m"].iloc[j].notna()]) for j in range(first_j, M)])
        )
        tpos = {t: k for k, t in enumerate(tickers_u)}
        n_u = len(tickers_u)

        rets = np.zeros(n_days)  # exact daily net returns
        turnover = np.zeros(n_days)
        B = np.zeros((n_days, n_u))  # daily weights (runner convention)
        rankic = {}  # month-end -> spearman rho
        # equal-weight benchmark over the same eligible universe
        rets_bm = np.zeros(n_days)
        B_bm = np.zeros((n_days, n_u))

        w = np.zeros(n_u)  # current strategy weights
        w_bm = np.zeros(n_u)  # current benchmark weights
        prev_trade = None

        for j in range(first_j, M):
            t = month_ends[j]
            d_pos = pos[t] + 1
            if d_pos >= n_days:
                break
            fitted = self._maybe_refit(mp, j)
            scores, elig = self._score_month(mp, j, fitted)
            if scores is None:
                continue
            k = min(self.top_k, len(elig))
            picks = scores.nlargest(k).index.tolist()
            w_new = np.zeros(n_u)
            w_new[[tpos[p] for p in picks]] = 1.0 / k
            # benchmark: equal-weight over eligible
            w_bm_new = np.zeros(n_u)
            w_bm_new[[tpos[p] for p in elig]] = 1.0 / len(elig)

            # --- trade day accounting (exact) ---
            o = opens.iloc[d_pos].to_numpy()
            c_t = closes.iloc[pos[t]].to_numpy()
            c_d = closes.iloc[d_pos].to_numpy()
            # restrict to union tickers (align arrays)
            col_ix = closes.columns.get_indexer(tickers_u)
            o, c_t, c_d = o[col_ix], c_t[col_ix], c_d[col_ix]
            with np.errstate(divide="ignore", invalid="ignore"):
                o_rel = np.where(c_t > 0, o / c_t, 1.0)
                c_rel = np.where(o > 0, c_d / o, 1.0)
            o_rel = np.nan_to_num(o_rel, nan=1.0, posinf=1.0, neginf=1.0)
            c_rel = np.nan_to_num(c_rel, nan=1.0, posinf=1.0, neginf=1.0)

            for w_cur, w_nxt, rarr, _Barr, _tag in (
                (w, w_new, rets, B, "strat"),
                (w_bm, w_bm_new, rets_bm, B_bm, "bench"),
            ):
                had = w_cur.sum() > 0
                ov = float(w_cur @ o_rel) if had else 1.0
                w_drift = w_cur * o_rel / ov if (had and ov > 0) else w_cur
                if not had:
                    to = float(np.abs(w_nxt).sum())  # entry: full notional
                else:
                    to = float(np.abs(w_nxt - w_drift).sum()) / 2.0
                intra = float(w_nxt @ c_rel)
                rarr[d_pos] = ov * (1.0 - self.gamma * to) * intra - 1.0
                turnover[d_pos] = max(turnover[d_pos], to)

            # RankIC: rank correlation of scores vs realized forward returns
            fwd = mp["fwd_ret"].iloc[j].reindex(scores.index)
            ok = fwd.notna()
            if ok.sum() >= 10:
                rho = spearmanr(scores[ok], fwd[ok]).statistic
                rankic[t] = float(rho) if np.isfinite(rho) else np.nan

            # buy-and-hold stretch until next trade day
            nxt = pos[month_ends[j + 1]] + 1 if j + 1 < M else n_days
            nxt = min(nxt, n_days)
            if d_pos + 1 < nxt:
                seg = closes.iloc[d_pos + 1 : nxt, col_ix].to_numpy()
                prev = closes.iloc[d_pos : nxt - 1, col_ix].to_numpy()
                with np.errstate(divide="ignore", invalid="ignore"):
                    rel = np.where(prev > 0, seg / prev, 1.0)
                rel = np.nan_to_num(rel, nan=1.0, posinf=1.0, neginf=1.0)
                rets[d_pos + 1 : nxt] = rel @ w_new - 1.0
                rets_bm[d_pos + 1 : nxt] = rel @ w_bm_new - 1.0
                B[d_pos + 1 : nxt] = w_new
                B_bm[d_pos + 1 : nxt] = w_bm_new
            B[d_pos] = w_new
            B_bm[d_pos] = w_bm_new
            w, w_bm = w_new, w_bm_new
            prev_trade = d_pos

        if prev_trade is None:
            raise RuntimeError("Strategy never traded")
        # trim pre-trade period: no weights before data (repo rule)
        first = int(np.nonzero((B != 0).any(axis=1))[0][0])
        equity = pd.Series(np.cumprod(1.0 + rets) * initial_wealth, index=dates)
        equity_bm = pd.Series(np.cumprod(1.0 + rets_bm) * initial_wealth, index=dates)
        B_d = pd.DataFrame(B, index=dates, columns=tickers_u)
        X_d = closes[tickers_u].pct_change().add(1.0).fillna(1.0)
        to_s = pd.Series(turnover, index=dates)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = equity
        res.benchmark_equity = equity_bm
        res.daily_turnover = to_s
        res.rankic = pd.Series(rankic).sort_index()
        res.tickers_used = tickers_u
        res.first_trade_date = dates[first]
        res._last_result = res
        self._last_result = res
        return res

    def _first_tradable(self, mp, month_ends):
        """First month-end where the mode can trade (common start logic).

        ML modes need a fitted model (>= MIN_TRAIN_MONTHS labeled months);
        all modes need >= MIN_ELIGIBLE eligible stocks with core features.
        """
        for j in range(len(month_ends)):
            if self.start is not None and month_ends[j] < self.start:
                continue
            core = mp["ret_12m_skip"].iloc[j].notna().sum()
            if core < MIN_ELIGIBLE:
                continue
            if self.model_kind in ("ridge", "xgb", "ensemble"):
                if self._maybe_refit(mp, j) is None:
                    continue
            return j
        return None

    def required_tickers(self):
        # run() self-loads its OHLCV universe; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S, n_jobs=1, log_progress=True, opens=None):
        # Universe/features come from this index's OHLCV panel (PIT via
        # members_on inside the engine); S is not used beyond the call
        # signature the runner expects.
        return self._run_monthly()


MODE_REGISTRY = {k: MLRank for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "MLRank": [
        "mlrank_ridge",
        "mlrank_xgb",
        "mlrank_ensemble",
        "mlrank_momonly",
        "mlrank_adaptivetrend",
        "mlrank_fundamental",
    ],
    "MLRankStacked": ["mom50_xgb10", "mom50_xgb20", "mom50_xgb30", "xgb50_mom20"],
}

# ---------------------------------------------------------------------------
# Stacked modes: ML as a filter on momentum (Maulin 2026-10-10).
#
# Hypothesis: standalone ML stock picking has RankIC~0 (confirmed twice:
# mlrank_xgb 0.008, tra_k4 0.006 on monthly S&P 500), but ML may add value
# ranking WITHIN a momentum-selected set. Two-stage selection, both PIT:
#   stage 1 selects a pool (top `pool` by 12-1 momentum, or top `pool` by
#   xgb score); stage 2 ranks within the pool; the engine holds top_k.
# The engine takes nlargest(top_k) of the returned scores, so returning
# pool-restricted scores implements the stack with no engine changes.
# xgb scores are z-scored over the FULL eligible set (matches the training
# distribution), then restricted to the pool tickers.
# Additive: base modes and their logic are untouched.
# ---------------------------------------------------------------------------

STACKED_PARAMS = {
    "mom50_xgb10": {
        "stage1": "mom",
        "stage2": "xgb",
        "pool": 50,
        "top_k": 10,
        "label": "12-1 momentum top-50 pool, xgb ranks within, hold 10",
    },
    "mom50_xgb20": {
        "stage1": "mom",
        "stage2": "xgb",
        "pool": 50,
        "top_k": 20,
        "label": "12-1 momentum top-50 pool, xgb ranks within, hold 20",
    },
    "mom50_xgb30": {
        "stage1": "mom",
        "stage2": "xgb",
        "pool": 50,
        "top_k": 30,
        "label": "12-1 momentum top-50 pool, xgb ranks within, hold 30",
    },
    "xgb50_mom20": {
        "stage1": "xgb",
        "stage2": "mom",
        "pool": 50,
        "top_k": 20,
        "label": "xgb top-50 pool, 12-1 momentum ranks within, hold 20",
    },
}


class MLRankStacked(MLRank):
    """Two-stage momentum <-> xgb stack. Additive; base modes untouched."""

    def __init__(self, mode="mom50_xgb20", **kwargs):
        if mode not in STACKED_PARAMS:
            raise ValueError(f"Unknown stacked mode {mode}; choose from {list(STACKED_PARAMS)}")
        cfg = STACKED_PARAMS[mode]
        kwargs.setdefault("top_k", cfg["top_k"])
        # model_kind="xgb" so the walk-forward xgb refit machinery
        # (_maybe_refit / _first_tradable) works unchanged; features "all".
        super().__init__(mode="mlrank_xgb", **kwargs)
        self.mode = mode

    @classmethod
    def from_registry(cls, mode="mom50_xgb20", **kwargs):
        return cls(mode=mode, **kwargs)

    def _xgb_scores(self, mp, j, fitted, tickers, elig):
        """xgb predictions for `tickers`; z-scored over full eligible set."""
        if fitted is None:
            return None
        feats = self._feature_list()
        fmat = pd.DataFrame({f: mp[f].iloc[j] for f in feats})
        zfull = (fmat.loc[elig] - fmat.loc[elig].mean()) / fmat.loc[elig].std().replace(0, np.nan)
        fm = zfull.loc[tickers].dropna()
        if len(fm) < MIN_ELIGIBLE:
            return None
        X = fm[self._feature_list()].clip(-3, 3).fillna(0.0).to_numpy()
        return pd.Series(self._predict(fitted, "xgb", X), index=fm.index)

    def _score_month(self, mp, j, fitted):
        cfg = STACKED_PARAMS[self.mode]
        pool_n = cfg["pool"]
        feats = self._feature_list()
        fmat = pd.DataFrame({f: mp[f].iloc[j] for f in feats})
        # eligibility: same core-feature rule as the base engine
        core = [f for f in ("ret_12m_skip", "ret_1m", "vol_3m") if f in feats]
        elig = fmat.dropna(subset=core).index
        if len(elig) < MIN_ELIGIBLE:
            return None, []
        mom = mp["ret_12m_skip"].iloc[j].loc[elig]

        s1, s2 = cfg["stage1"], cfg["stage2"]
        # --- stage 1: select the pool ---
        if s1 == "mom":
            pool = mom.nlargest(min(pool_n, len(mom))).index
        elif s1 == "xgb":
            sc = self._xgb_scores(mp, j, fitted, elig, elig)
            if sc is None:
                return None, []
            pool = sc.nlargest(min(pool_n, len(sc))).index
        else:
            raise ValueError(f"unknown stage1 {s1}")
        # --- stage 2: rank within the pool ---
        if s2 == "mom":
            scores = mom.loc[pool]
        elif s2 == "xgb":
            scores = self._xgb_scores(mp, j, fitted, pool, elig)
            if scores is None:
                return None, []
        else:
            raise ValueError(f"unknown stage2 {s2}")
        return scores, list(pool)


MODE_REGISTRY.update({k: MLRankStacked for k in STACKED_PARAMS})

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        try:
            _smoke_algo = MODE_REGISTRY[_smoke_mode].from_registry(_smoke_mode)
        except Exception as _e:  # e.g. optional xgboost missing for mlrank_xgb
            print(f"SKIP: {_smoke_mode} ({type(_e).__name__}: {_e})")
        else:
            print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
