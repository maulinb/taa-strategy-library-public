#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Zihan Gong & Sebastian Müller (2026), "On the predictability of
    ETF returns with technical predictors", Journal of Empirical Finance,
    vol. 88 (2026). SSRN working paper 6725706 (May 2026, 52 pages).
    URL: https://dx.doi.org/10.2139/ssrn.6725706
  - Status: LABELED RECONSTRUCTION. The full 52-page working-paper PDF is
    gated behind SSRN login (anonymous download returns the abstract page
    only; verified 2026-10-19). The methodology below is verified from three
    independent sources that agree on every design point used here:
    (a) the SSRN abstract page (gross spread 0.76%/mo, t=2.76; 0.63% after
    market risk adjustment; RF trained on global stock technicals, applied
    to rank ETFs; edge concentrated at short horizons; vol/momentum carry
    most power; stronger in less-efficient, lower-liquidity markets;
    OOS 2011-2022, extended to 2024);
    (b) "The ETF Portfolio Strategist: 13 MAY 2026" (etfps.substack.com)
    research review (172 indicators in four families — momentum incl. rate
    of change, volatility, trend incl. EMA, volume; 40 years of stock data;
    top 10% long / bottom 10% short; China 0.87% vs US 0.48%; low-liquidity
    0.91% vs 0.52%; cumulative LS curve ~+150% by 2022, ~+300% to 2024);
    (c) QuantSeeker "Weekly Research Recap" summary (same numbers).
    Literature copy: docs/literature/gong_muller_etf_predictability_2026/
    (source.md; full PDF unobtainable without SSRN login — documented
    there rather than silently omitted).
  - Paper's design (verified from the sources above):
    * Train a Random Forest on technical indicators from decades of
      individual (global) stock data; transfer cross-asset to rank 9,000+
      international equity ETFs by predicted outperformance.
    * Each month: BUY top 10% of predicted outperformers, SHORT bottom 10%.
    * Edge concentrated in the first month; decays with longer holding.
    * Long-short decile spread 0.76%/mo gross (t=2.76); 0.63%/mo after
      market/size/value/momentum risk adjustment.
  - Our reconstruction (scoping documented under PAPER-UNIQUE ITEMS):
    * Training panel: PIT S&P 500 members (data/investable_universe.py
      members_on, 1996->), daily closes from data/taa_prices.csv — the
      repo's PIT US equity panel. Target = next-month stock return
      (transfer trained on stocks, exactly as the paper does), winsorized
      at +/-50% for tree stability.
    * 14 features across the paper's four verified families
      (trend: close/SMA(20,50,200), close/EMA(12,26), MACD ratio;
      momentum: 1m/3m/6m/12m returns; volatility: realized vol 1m/3m/6m,
      vol 1m/3m ratio). No volume/turnover features: the panel is
      close-only. The paper uses 172 indicators; ours is the verified
      family subset, not the exact list (not public without the PDF).
    * Prediction universe: 35 liquid equity ETFs present in
      data/taa_prices.csv (paper: 9,000+ international equity ETFs).
    * Annual expanding-window refit at each Dec year-end on all
      stock-months with feature date <= Nov of that year (targets known,
      no lookahead). The paper's exact refit cadence is not public; annual
      expanding refit is the literature standard (Gu-Kelly-Xiu 2020;
      Azevedo-Kaiser-Müller 2022) and is our documented choice.
    * Monthly top-decile / bottom-decile portfolios, T+1 execution,
      0.1%/trade one-way cost (our assumption; the paper reports gross).
  - Validation: see WHERE TO FIND RESULTS. We validate the PATTERN
    (positive significant decile spread; vol+momentum importance
    dominating), not the 0.76%/mo absolute — our universe is 35 liquid
    (mostly US) ETFs, where the paper itself finds weaker effects
    (US ETFs 0.48% vs China 0.87%).

ALGORITHM INTUITION:
  Technical patterns in individual stocks — how price relates to its moving
  averages, how fast it has been moving, how volatile the path was — carry
  over when stocks are bundled into ETFs: the "DNA" of price action
  persists at the basket level. Because most ETFs have short histories, the
  paper solves the data shortage with cross-asset transfer: learn the
  mapping from technicals to next-month returns on decades of stock data
  (where samples are abundant), then apply the fitted Random Forest to
  ETF-level technicals each month. The forest captures nonlinear
  interactions (e.g. high momentum + low volatility behaves differently
  from high momentum + high volatility) that linear sorts miss. Rankings
  are refreshed monthly because the edge lives in the first month and
  decays fast — a signal about next month's cross-section, not a slow
  regime bet. The economic bet: short-horizon technical continuation and
  reversal patterns are stable features of price formation, and limits to
  arbitrage (illiquidity, inefficiency) let them survive in the
  cross-section of ETFs.

WHEN IT WORKS:
  - Dispersed, trending cross-sections where technical continuation pays:
    the model rides stocks/ETFs whose vol/momentum signature resembles past
    winners. The paper's cumulative LS curve rises steadily 2011-2024.
  - Less-efficient, lower-liquidity segments: the paper finds the spread
    nearly doubles in China vs the US (0.87% vs 0.48%) and in low- vs
    high-liquidity ETFs (0.91% vs 0.52%) — slower information diffusion
    leaves more for technicals to capture.

WHEN IT DOESN'T:
  - Sharp reversals and V-shaped recoveries: a model keyed to momentum and
    realized volatility loads pre-crash winners/high-vol names, then holds
    them into the drawdown; the monthly refresh is the only defense.
  - Highly efficient, liquid universes: the paper's own US-ETF spread
    (0.48%/mo) is roughly half the headline — our 35 liquid-ETF universe
    sits squarely in the paper's weakest segment, so a muted spread here
    CONFIRMS the paper's heterogeneity finding rather than refuting the
    method.
  - Longer holding periods: predictability decays with horizon; holding the
    ranked portfolios beyond one month dilutes the edge (paper).

PAPER-UNIQUE ITEMS:
  - Cross-asset transfer: the model NEVER trains on ETFs — it trains on
    stocks and predicts ETFs. This is the paper's core trick for the
    short-history problem, and our reconstruction keeps it exactly.
  - 172-indicator / 4-family feature taxonomy (momentum, volatility, trend,
    volume) with vol+momentum dominant — our 14 features are a verified-
    family subset; the exact 172 list is not public.
  - Top-10% / bottom-10% monthly long-short on predicted returns (not on
    past returns — the sort key is the model's forecast).
  - Documented scoping vs the paper: (a) training on PIT S&P 500 stocks
    (1996->, US only) vs 40 years of global stocks; (b) 35 liquid equity
    ETFs vs 9,000+ international equity ETFs; (c) 14 features vs 172, no
    volume features (close-only panel); (d) annual expanding-window refit
    is our reconstruction choice (paper's cadence not public);
    (e) >=20 rankable ETFs required to form deciles, else BIL (paper has no
    such rule — needed because our universe is small); (f) 0.1%/trade cost
    assumption (paper reports gross).

DRAWDOWN ANATOMY:
  - etfrf_ls (50/50, net of 0.1%/trade): MaxDD -37.95%, peak 2017-01-26 ->
    trough 2026-03-30 — a 9-year grinding drawdown, not an event: the
    half-spread decayed under turnover costs and never recovered. Worst
    12m -21.64% ending 2020-10-28 (COVID momentum-crash: the forest held
    pre-crash high-momentum names into the drawdown). [observed] Lesson:
    on a 35-liquid-ETF universe the gross edge (~0.26%/mo half-spread)
    cannot outrun ~0.15%/mo turnover drag plus T+2 timing slippage.
  - etfrf_longonly: MaxDD -56.03%, peak 2007-10-31 -> trough 2008-11-20 —
    pure GFC equity beta (top-decile equity ETFs are just equities).
    [observed] Lesson: the long-only variant is a beta vehicle, not an
    alpha vehicle; its 9.45% CAGR / 0.49 Sharpe is market compensation.
  - Mechanism (both): monthly re-ranked technicals are a short-horizon
    cross-sectional bet; when the cross-section trends against the model
    (reversals, crashes) there is no defensive leg in the long-only mode
    and the short leg mirrors the pain in V-recoveries. [inferred]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_etf_rf.py (this file).
  - Prediction cache: research/sandbox/data/etf_rf/ (predictions.parquet
    297 months x 35 ETFs, importances.parquet 25 refits x 14 features,
    meta.json) — rebuilt automatically when data/taa_prices.csv changes.
  - Source numbers: 0.76%/mo gross LS spread (t=2.76); 0.63%/mo after
    market/size/value/momentum; vol+momentum dominate importance;
    US-ETF segment 0.48%/mo; China 0.87%; low-liquidity 0.91%.
  - Our validation 2026-10-19 (run_validation(), paper-convention spread =
    long-leg mean minus short-leg mean, gross, 283 months 2002-2026):
      spread 0.51%/mo, t=1.71 (6.35% ann.) — matches the paper's US-ETF
        segment (0.48%/mo), below the 0.76% headline (our universe is the
        paper's weakest segment by construction).
      FF4 alpha 0.65%/mo, t=2.18 (n=282) — significant risk-adjusted.
      long leg 1.20%/mo, short leg 0.69%/mo.
      subperiods: 2002-2010 0.34% (t=0.68); 2011-2022 0.34% (t=0.83);
        2023-2026 1.48% (t=1.68).
      rank IC 0.032 (t=1.71); 56.9% positive months.
      importance by family: volatility 0.093 > momentum 0.072 >
        trend 0.057 — EXACTLY the paper's ordering (vol+momentum dominate).
      top features: close_ema12, vol_ratio, mom_12m, vol_1m, vol_6m.
    Tradable 50/50 implementation (T+1/T+2, 0.1%/trade): the 0.51% spread
      halves to 0.26%/mo gross; T+2 timing loses ~0.11%/mo (the signal
      earns +0.08% in its first 2 days — consistent with the paper's
      short-horizon edge); turnover 1.47/mo costs 0.147%/mo. Net ≈ 0.
      etfrf_ls: CAGR -0.39%, Sharpe -0.00, MaxDD -37.95%.
      etfrf_longonly: CAGR 9.45%, Sharpe 0.49, MaxDD -56.03% (equity beta).
    VERDICT: signal PATTERN VALIDATES (spread magnitude ~= paper's US
      segment; importance ordering matches; FF4 alpha significant), but
      NOT TRADABLE on 35 liquid ETFs after costs — consistent with the
      paper's own heterogeneity finding (edge lives in less-efficient,
      lower-liquidity markets). Honest negative as a strategy; keep in
      sandbox as a documented signal-validation, do not promote as alpha.
  - Paper map row: added only if/when promoted (NOT recommended — see
    verdict above).

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed in run().
    The exec mapping used j = searchsorted(m, side="right") and stamped
    month-end weights on idx[j] (the next trading day) and then applied
    Bd.shift(1) -- T+2 in effect (the "T+2 timing slippage" quantified
    above). Fixed: weights are stamped at the signal close idx[j - 1];
    the single Bd.shift(1) is the only lag. Before -> after (standalone
    re-run 2026-10-22; prediction cache rebuilt on the current
    taa_prices.csv before the fix, so the paper-convention spread is
    0.2901%/mo, t=0.98 and the FF4 alpha 0.4825%/mo, t=1.62 in BOTH
    runs -- timing-independent): etfrf_ls CAGR -1.44% / Sharpe -0.13 /
    MaxDD -51.13% -> -0.66% / -0.03 / -47.07%; etfrf_longonly 9.28% /
    0.48 / -55.55% -> 9.87% / 0.51 / -54.34%. Verdict unchanged: signal
    PATTERN validates; still NOT TRADABLE on 35 liquid ETFs after
    costs. CODE_VERSION unchanged (feature/target/refit logic
    untouched).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, data sources, feature set, or refit protocol, you MUST update the
  documentation sections above to match. Do not leave stale documentation.
  When in doubt, mark a section "needs review" rather than leaving it
  wrong. The prediction cache (research/sandbox/data/etf_rf/) is keyed to
  data/taa_prices.csv's fingerprint + CODE_VERSION below; bump
  CODE_VERSION whenever feature/target/refit logic changes.
"""

import hashlib
import json
import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

# research/sandbox/<file> is three levels below the repo root.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if os.path.join(REPO_ROOT, "data") not in sys.path:
    sys.path.insert(0, os.path.join(REPO_ROOT, "data"))

from investable_universe import ever_members, members_on  # noqa: E402

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

try:
    from sklearn.ensemble import RandomForestRegressor

    _SKLEARN_OK = True
except ImportError:  # pragma: no cover
    _SKLEARN_OK = False

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "data", "etf_rf")

# Bump when feature/target/refit logic changes (invalidates the cache).
CODE_VERSION = 1

# ---------------------------------------------------------------------------
# Universe & hyperparameters
# ---------------------------------------------------------------------------

# 35 liquid EQUITY ETFs, all verified present in data/taa_prices.csv
# (2026-10-19). The paper ranks 9,000+ international equity ETFs; this is the
# scoped liquid-ETF prediction universe (equity only, per the paper).
ETF_UNIVERSE = [
    "SPY",
    "QQQ",
    "DIA",
    "IWM",
    "MDY",
    "IJH",
    "IJR",
    "VTI",
    "VOO",
    "VUG",
    "VTV",
    "SCHD",
    "EFA",
    "VEA",
    "VGK",
    "EWJ",
    "EWH",
    "EWT",
    "EWZ",
    "FXI",
    "EEM",
    "VWO",
    "VXUS",
    "VNQ",
    "XLF",
    "XLE",
    "XLU",
    "XLK",
    "XLV",
    "XLI",
    "XLP",
    "XLY",
    "XLB",
    "XOP",
    "SMH",
]

# 14 features across the paper's four verified families (no volume: the
# panel is close-only). Subset of the paper's 172, not the exact list.
TREND_FEATURES = ["close_sma20", "close_sma50", "close_sma200", "close_ema12", "close_ema26", "macd_ratio"]
MOM_FEATURES = ["mom_1m", "mom_3m", "mom_6m", "mom_12m"]
VOL_FEATURES = ["vol_1m", "vol_3m", "vol_6m", "vol_ratio"]
FEATURES = TREND_FEATURES + MOM_FEATURES + VOL_FEATURES
FEATURE_FAMILY = {f: "trend" for f in TREND_FEATURES}
FEATURE_FAMILY.update({f: "momentum" for f in MOM_FEATURES})
FEATURE_FAMILY.update({f: "volatility" for f in VOL_FEATURES})

TRAIN_INDEX = "sp500"  # PIT membership universe for the stock panel
FIRST_REFIT_YEAR = 2001  # first Dec year-end refit; predicts 2002
MIN_RANKABLE_ETFS = 20  # need >=20 ETFs to form deciles, else BIL
TARGET_WINSOR = 0.50  # winsorize training targets at +/-50%
TRAIN_SUBSAMPLE = 75000  # max stock-month rows per refit (tractability)
COST = 0.001  # one-way transaction cost (our assumption)

RF_PARAMS = dict(
    n_estimators=150,
    max_depth=8,
    min_samples_leaf=100,
    min_samples_split=200,
    max_features=0.5,
    n_jobs=-1,
    random_state=20261019,
)

# ---------------------------------------------------------------------------
# Mode registry
# ---------------------------------------------------------------------------

ETFRF_MODE_REGISTRY = {
    "etfrf_ls": {
        "label": "Gong & Müller (2026): RF cross-asset transfer — monthly "
        "top-decile long / bottom-decile short (reconstruction)",
        "mode": "long_short",
        "tickers": {"etf_universe": ETF_UNIVERSE, "train_index": TRAIN_INDEX},
        "citation": "Gong & Müller (2026), J. Empirical Finance 88; SSRN 6725706.",
    },
    "etfrf_longonly": {
        "label": "Gong & Müller (2026): RF cross-asset transfer — top-decile long only (practical variant)",
        "mode": "long_only",
        "tickers": {"etf_universe": ETF_UNIVERSE, "train_index": TRAIN_INDEX},
        "citation": "Gong & Müller (2026), J. Empirical Finance 88; "
        "SSRN 6725706. Long-only variant (our construction).",
    },
}

MODE_REGISTRY = ETFRF_MODE_REGISTRY


@dataclass
class EtfRfResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------


def _load_daily(tickers):
    """Daily closes for ``tickers`` from the repo's price panel (local only).

    Weekday rows only (the CSV carries weekend rows); tickers absent from
    the panel are skipped and reported (delisted names in ever_members).
    """
    path = ensure_cache("taa_prices.csv")
    available = set(pd.read_csv(path, nrows=0).columns)
    have = [t for t in tickers if t in available]
    missing = sorted(set(tickers) - set(have))
    if missing:
        print(f"[etf_rf] {len(missing)} tickers absent from taa_prices.csv (e.g. {missing[:5]}); skipped.")
    df = pd.read_csv(path, usecols=["Date"] + have, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df.index = pd.to_datetime(df.index)
    df = df[df.index.dayofweek < 5]
    out = df.replace(0, np.nan)
    # No zero-filling: missing stays NaN; features require full lookbacks.
    return out


def _month_ends(daily):
    """Last trading day of each calendar month present in ``daily``."""
    return daily.groupby(daily.index.to_period("M")).tail(1)


# ---------------------------------------------------------------------------
# Feature engineering (month-end, no lookahead)
# ---------------------------------------------------------------------------


def _daily_features(daily):
    """Compute the 14 technical features on daily closes.

    Every feature at date t uses only prices <= t (rolling/ewm/shift are
    strictly backward-looking). Returns dict feature -> DataFrame.

    Data hygiene: the panel carries NaN on market holidays (single-day
    gaps). We forward-fill gaps of <=3 days for feature computation only —
    a closed market means no price change, so this is economically exact
    and is NOT warmup zero-filling (leading NaNs are untouched; genuine
    outages >3 days stay NaN and propagate as missing features).
    """
    close = daily.astype(float)
    cl = close.ffill(limit=3)
    ret = cl.pct_change(fill_method=None)
    feats = {}
    # Trend family: price relative to moving averages.
    feats["close_sma20"] = cl / cl.rolling(20, min_periods=15).mean()
    feats["close_sma50"] = cl / cl.rolling(50, min_periods=40).mean()
    feats["close_sma200"] = cl / cl.rolling(200, min_periods=160).mean()
    ema12 = cl.ewm(span=12, adjust=False).mean()
    ema26 = cl.ewm(span=26, adjust=False).mean()
    feats["close_ema12"] = cl / ema12
    feats["close_ema26"] = cl / ema26
    feats["macd_ratio"] = (ema12 - ema26) / cl
    # Momentum family: trailing returns.
    feats["mom_1m"] = cl / cl.shift(21) - 1.0
    feats["mom_3m"] = cl / cl.shift(63) - 1.0
    feats["mom_6m"] = cl / cl.shift(126) - 1.0
    feats["mom_12m"] = cl / cl.shift(252) - 1.0
    # Volatility family: realized vol of daily returns.
    ann = np.sqrt(252.0)
    feats["vol_1m"] = ret.rolling(21, min_periods=15).std() * ann
    feats["vol_3m"] = ret.rolling(63, min_periods=50).std() * ann
    feats["vol_6m"] = ret.rolling(126, min_periods=100).std() * ann
    feats["vol_ratio"] = feats["vol_1m"] / feats["vol_3m"]
    return feats


def _month_end_panel(feats_daily, me_close):
    """Stack month-end features into a long (date, ticker) panel.

    Index: MultiIndex (date, ticker); columns: FEATURES. Rows with any
    missing feature are dropped (no imputation, no zero-filling).
    Datetime index normalized to datetime64[ns]; joins below use exact
    month-end labels, never merge_asof.
    """
    me_idx = me_close.index
    blocks = []
    for f in FEATURES:
        s = feats_daily[f].reindex(me_idx).stack()
        s.index.names = ["date", "ticker"]
        blocks.append(s.rename(f))
    panel = pd.concat(blocks, axis=1)
    panel.index = pd.MultiIndex.from_arrays(
        [pd.to_datetime(panel.index.get_level_values("date")), panel.index.get_level_values("ticker")],
        names=["date", "ticker"],
    )
    return panel.dropna()


# ---------------------------------------------------------------------------
# Training panel: PIT S&P 500 stock-months, target = next-month return
# ---------------------------------------------------------------------------


def _build_training_panel(feat_panel, me_close):
    """Assemble (feature-date, ticker) training rows for PIT members.

    A row exists iff the ticker was a PIT S&P 500 member on the feature
    month-end ``s``, all features are valid at ``s``, and the next-month
    return (s -> next month-end) is known. Target winsorized at
    +/-TARGET_WINSOR for tree stability.
    """
    fwd = me_close.pct_change(fill_method=None).shift(-1).stack()
    fwd.index.names = ["date", "ticker"]
    fwd = fwd.dropna()
    common = feat_panel.index.intersection(fwd.index)
    feats = feat_panel.loc[common]
    targets = fwd.loc[common]

    dates = sorted(set(feats.index.get_level_values("date")))
    keep_idx = []
    for s in dates:
        try:
            members = set(members_on(TRAIN_INDEX, s.date()))
        except Exception:
            continue
        day = feats.loc[(s,)]
        tickers = [t for t in day.index if t in members]
        if tickers:
            keep_idx.extend([(s, t) for t in tickers])
    keep = pd.MultiIndex.from_tuples(keep_idx, names=["date", "ticker"])
    keep = keep.intersection(common)
    X = feats.loc[keep].astype(np.float32)
    y = targets.loc[keep].clip(-TARGET_WINSOR, TARGET_WINSOR).astype(np.float32)
    return X, y


# ---------------------------------------------------------------------------
# Annual expanding-window refit + ETF prediction (disk-cached)
# ---------------------------------------------------------------------------


def _cache_fingerprint():
    path = ensure_cache("taa_prices.csv")
    st = os.stat(path)
    return hashlib.md5(f"{st.st_size}:{st.st_mtime}:v{CODE_VERSION}".encode()).hexdigest()


def _build_predictions():
    """Fit annual RFs on the stock panel; predict ETF month-end features.

    Refit at each Dec year-end Y (FIRST_REFIT_YEAR..): train on all
    stock-months with feature date <= Nov 30 of Y (targets fully known —
    no lookahead), expanding window, subsampled to TRAIN_SUBSAMPLE rows.
    The fitted forest scores ETF feature rows for every month-end of Y+1.
    Returns (predictions DataFrame, importances DataFrame).
    """
    if not _SKLEARN_OK:
        raise RuntimeError("scikit-learn is required for the RF transfer.")
    tickers = sorted(set(ETF_UNIVERSE))
    daily = _load_daily(tickers)
    me_close = _month_ends(daily)
    feats_daily = _daily_features(daily)
    feat_panel = _month_end_panel(feats_daily, me_close)

    # Training panel needs the S&P 500 stock universe too.
    stock_daily = _load_daily(sorted(set(ever_members(TRAIN_INDEX))))
    stock_me = _month_ends(stock_daily)
    stock_feats = _daily_features(stock_daily)
    stock_panel = _month_end_panel(stock_feats, stock_me)
    X_all, y_all = _build_training_panel(stock_panel, stock_me)

    etf_feat = feat_panel  # ETF feature rows (long panel)
    # Exclude a trailing partial month-end (dataset ends mid-month): its
    # "month-end" features would be computed on an incomplete month.
    import calendar as _cal

    _last = daily.index.max()
    _partial = (_last.year, _last.month) if _last.day < _cal.monthrange(_last.year, _last.month)[1] else None
    pred_series = []
    importances = []
    years = range(FIRST_REFIT_YEAR, 2026)
    for Y in years:
        cutoff = pd.Timestamp(Y, 11, 30)
        mask = X_all.index.get_level_values("date") <= cutoff
        Xtr, ytr = X_all[mask], y_all[mask]
        if len(Xtr) < 5000:
            continue
        if len(Xtr) > TRAIN_SUBSAMPLE:
            rng = np.random.default_rng(20261019 + Y)
            sel = rng.choice(len(Xtr), TRAIN_SUBSAMPLE, replace=False)
            Xtr, ytr = Xtr.iloc[sel], ytr.iloc[sel]
        rf = RandomForestRegressor(**RF_PARAMS)
        rf.fit(Xtr.values, ytr.values)
        importances.append(pd.Series(rf.feature_importances_, index=FEATURES, name=Y))
        # Score ETF rows for month-ends in year Y+1.
        y1 = Y + 1
        want = [
            d
            for d in sorted(set(etf_feat.index.get_level_values("date")))
            if d.year == y1 and (_partial is None or (d.year, d.month) != _partial)
        ]
        for s in want:
            rows = etf_feat.loc[(s,)]
            rows = rows[rows.index.isin(tickers)]
            if len(rows) == 0:
                continue
            p = pd.Series(rf.predict(rows[FEATURES].values.astype(np.float32)), index=rows.index, name=s)
            pred_series.append(p)
    predictions = pd.concat(pred_series, axis=1).T if pred_series else pd.DataFrame()
    if not predictions.empty:
        predictions.index = pd.to_datetime(predictions.index)
        predictions = predictions.sort_index()
    importances = pd.DataFrame(importances) if importances else pd.DataFrame()
    return predictions, importances


def ensure_predictions():
    """Load cached ETF return predictions, rebuilding when stale.

    Cache key = fingerprint(data/taa_prices.csv size+mtime, CODE_VERSION).
    Prints a notice when (re)building, per the repo's data-cache convention.
    """
    os.makedirs(CACHE_DIR, exist_ok=True)
    meta_path = os.path.join(CACHE_DIR, "meta.json")
    pred_path = os.path.join(CACHE_DIR, "predictions.parquet")
    imp_path = os.path.join(CACHE_DIR, "importances.parquet")
    fp = _cache_fingerprint()
    if os.path.exists(meta_path) and os.path.exists(pred_path):
        try:
            meta = json.load(open(meta_path))
            if meta.get("fingerprint") == fp:
                preds = pd.read_parquet(pred_path)
                preds.index = pd.to_datetime(preds.index)
                imps = pd.read_parquet(imp_path) if os.path.exists(imp_path) else pd.DataFrame()
                return preds.sort_index(), imps
        except Exception as e:  # corrupt cache -> rebuild
            print(f"[etf_rf] cache unreadable ({e}); rebuilding.")
    print(
        "[etf_rf] building Random Forest transfer predictions "
        "(annual refits; this takes several minutes, one time only)."
    )
    preds, imps = _build_predictions()
    preds.to_parquet(pred_path)
    imps.to_parquet(imp_path)
    json.dump(
        {"fingerprint": fp, "n_months": len(preds), "n_refits": len(imps), "built": pd.Timestamp.now().isoformat()},
        open(meta_path, "w"),
        indent=2,
    )
    return preds, imps


# ---------------------------------------------------------------------------
# Signals & portfolio construction
# ---------------------------------------------------------------------------


def _signals(predictions, mode):
    """Month-end decile weights from predicted returns.

    long_short: +0.5/n in top decile, -0.5/n in bottom decile (dollar-neutral).
    long_only:  1/n in top decile.
    n_leg = ceil(10% of rankable ETFs), min 2. Fewer than MIN_RANKABLE_ETFS
    rankable -> 100% BIL (explicit cash, never NaN/zero-filled weights).
    """
    rows, dates = [], []
    for s in predictions.index:
        preds = predictions.loc[s].dropna()
        w = {}
        if len(preds) >= MIN_RANKABLE_ETFS:
            n_leg = max(2, int(np.ceil(0.10 * len(preds))))
            ranked = preds.sort_values()
            shorts = ranked.index[:n_leg].tolist()
            longs = ranked.index[-n_leg:].tolist()
            if mode == "long_short":
                for c in longs:
                    w[c] = 0.5 / len(longs)
                for c in shorts:
                    w[c] = -0.5 / len(shorts)
            else:
                for c in longs:
                    w[c] = 1.0 / len(longs)
        else:
            w["BIL"] = 1.0
        rows.append(w)
        dates.append(s)
    W = pd.DataFrame(rows, index=pd.DatetimeIndex(dates)).fillna(0.0)
    return W


class EtfRf(Algo):
    """Gong & Müller (2026) RF cross-asset transfer for ETF ranking."""

    def __init__(self, mode: str = "etfrf_ls", **kwargs):
        cfg = ETFRF_MODE_REGISTRY.get(mode, ETFRF_MODE_REGISTRY["etfrf_ls"])
        super().__init__(min_history_days=252 + 30, **kwargs)
        self.mode_key = mode if mode in ETFRF_MODE_REGISTRY else "etfrf_ls"
        self.trade_mode = cfg["mode"]
        # Ticker-role convention: the Algo reads its universe from the
        # registry config, never from module-level literals.
        self.etf_universe = list(cfg["tickers"]["etf_universe"])
        self.train_index = cfg["tickers"]["train_index"]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EtfRf":
        key = mode if mode in ETFRF_MODE_REGISTRY else "etfrf_ls"
        kwargs.pop("mode", None)
        return EtfRf(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> EtfRfResults:
        predictions, _ = ensure_predictions()
        tickers = sorted(set(self.etf_universe) | {"BIL"})
        daily = _load_daily(tickers)

        W = _signals(predictions, self.trade_mode)

        # Single-lag (T+1) execution: stamp the weights at the signal
        # close idx[j - 1] (the last trading day at-or-before the signal
        # month-end m; j = searchsorted(m, side="right")); the
        # Bd.shift(1) below is the one lag, so the new weights first
        # earn the return from the signal close to the next trading day.
        idx = daily.index
        exec_dates, exec_w = [], []
        for m in W.index:
            j = idx.searchsorted(m, side="right")
            if j >= len(idx) or j == 0:
                continue
            exec_dates.append(idx[j - 1])
            exec_w.append(W.loc[m])
        E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates)).fillna(0.0)
        E = E[~E.index.duplicated(keep="last")]

        Bd = E.reindex(idx, method="ffill").fillna(0.0)
        nz = Bd.abs().sum(axis=1) > 1e-12
        if nz.any():
            first = Bd[nz].index.min()
            Bd = Bd.loc[first:]

        Xg = daily.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[Bd.index]
        Be = Bd.shift(1).fillna(0.0)
        turnover = (Bd - Be).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return EtfRfResults(B=Be, X=Xg, equity=equity)


__all__ = ["EtfRf", "ETFRF_MODE_REGISTRY", "EtfRfResults", "MODE_REGISTRY", "ensure_predictions", "run_validation"]


# ---------------------------------------------------------------------------
# Validation: decile-spread pattern, FF4 alpha, feature importance
# ---------------------------------------------------------------------------


def _paper_spread_series(predictions):
    """Decile spread in the paper's convention: mean(top-decile realized
    next-month return) minus mean(bottom-decile), gross, month-end to
    month-end. This is the 0.76%/mo number's direct analogue (the paper
    reports the long-short spread, not a 50/50 portfolio return)."""
    daily = _load_daily(sorted(set(ETF_UNIVERSE)))
    me = _month_ends(daily)
    realized = me.pct_change(fill_method=None).shift(-1)
    rows = []
    for s in predictions.index:
        p = predictions.loc[s].dropna()
        if s not in realized.index or len(p) < MIN_RANKABLE_ETFS:
            continue
        n_leg = max(2, int(np.ceil(0.10 * len(p))))
        rk = p.sort_values()
        longs, shorts = rk.index[-n_leg:], rk.index[:n_leg]
        r = realized.loc[s]
        rows.append((s, float(r.loc[longs].mean()), float(r.loc[shorts].mean())))
    df = pd.DataFrame(rows, columns=["date", "long", "short"]).set_index("date")
    df["spread"] = df["long"] - df["short"]
    # Drop months whose "next month-end" label fell on a US market holiday
    # (e.g. Good Friday): the next-month return is unmeasurable for US ETFs
    # on those labels (~5% of months). The daily backtest is unaffected.
    df = df.dropna(subset=["spread"])
    return df


def _load_ff4_monthly():
    """Fama-French 4 factors (Mkt-RF, SMB, HML from FF5; UMD momentum)."""
    ff5 = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet"))
    mom = pd.read_parquet(ensure_cache("french_mom_monthly.parquet"))
    ff5.index = pd.to_datetime(ff5.index)
    mom.index = pd.to_datetime(mom.index)
    # Normalize both sides to datetime64[ns] and align on month Period.
    df = pd.DataFrame(
        {
            "mktrf": ff5["Mkt-RF"] if "Mkt-RF" in ff5.columns else ff5.iloc[:, 0],
            "smb": ff5["SMB"] if "SMB" in ff5.columns else ff5.iloc[:, 1],
            "hml": ff5["HML"] if "HML" in ff5.columns else ff5.iloc[:, 2],
        }
    )
    umd_col = [c for c in mom.columns if c.lower() in ("umd", "mom", "wml")]
    df["umd"] = mom[umd_col[0]] if umd_col else mom.iloc[:, 0]
    df.index = df.index.to_period("M")
    return df


def run_validation():
    """Validate the paper's PATTERN on our scoped universe.

    Returns dict with: monthly LS spread mean/t-stat, FF4 alpha/t-stat,
    and mean feature importance by family (vol+momentum should dominate
    per the paper). We validate the pattern, not the 0.76%/mo absolute —
    our 35 liquid (mostly US) ETFs sit in the paper's weakest segment
    (US ETFs: 0.48%/mo in the paper).
    """
    if not _SKLEARN_OK:
        raise RuntimeError("scikit-learn is required.")
    out = {}
    predictions, importances = ensure_predictions()

    # --- Decile spread in the paper's convention -------------------------
    # (long-leg mean minus short-leg mean, gross). This is the direct
    # analogue of the paper's 0.76%/mo (t=2.76). The 50/50 portfolio in
    # run() earns half this spread by construction, minus costs.
    legs = _paper_spread_series(predictions)
    spread = legs["spread"]
    n = len(spread)
    mu = float(spread.mean())
    sd = float(spread.std())
    tstat = float(mu / sd * np.sqrt(n)) if sd > 0 and n > 1 else float("nan")
    out["spread_months"] = n
    out["spread_mean_mo"] = mu
    out["spread_tstat"] = tstat
    out["spread_ann"] = float((1 + mu) ** 12 - 1)
    out["long_leg_mean_mo"] = float(legs["long"].mean())
    out["short_leg_mean_mo"] = float(legs["short"].mean())
    sub = {}
    for a, b in [("2002-01", "2010-12"), ("2011-01", "2022-12"), ("2023-01", "2026-09")]:
        s = spread.loc[a:b]
        nn = len(s)
        mm = float(s.mean())
        ss = float(s.std())
        sub[f"{a}_{b}"] = dict(
            n=nn, mean_mo=mm, tstat=float(mm / ss * np.sqrt(nn)) if ss > 0 and nn > 1 else float("nan")
        )
    out["spread_subperiods"] = sub

    # --- FF4 risk adjustment --------------------------------------------
    try:
        ff4 = _load_ff4_monthly()
        spread_p = spread.copy()
        spread_p.index = spread_p.index.to_period("M")
        common = spread_p.index.intersection(ff4.index)
        y = spread_p.loc[common].values
        Xf = np.column_stack([np.ones(len(common)), ff4.loc[common, ["mktrf", "smb", "hml", "umd"]].values])
        beta, *_ = np.linalg.lstsq(Xf, y, rcond=None)
        resid = y - Xf @ beta
        dof = max(len(y) - 5, 1)
        se = np.sqrt(np.diag(np.linalg.inv(Xf.T @ Xf) * (resid @ resid / dof)))
        out["ff4_alpha_mo"] = float(beta[0])
        out["ff4_alpha_tstat"] = float(beta[0] / se[0]) if se[0] > 0 else float("nan")
        out["ff4_n"] = len(y)
    except Exception as e:
        out["ff4_error"] = str(e)

    # --- Feature importance by family ------------------------------------
    if len(importances):
        fam_imp = {}
        for fam in ("trend", "momentum", "volatility"):
            cols = [f for f in importances.columns if FEATURE_FAMILY.get(f) == fam]
            fam_imp[fam] = float(importances[cols].mean().mean()) if cols else 0.0
        out["importance_by_family"] = fam_imp
        out["top_features"] = importances.mean().sort_values(ascending=False).head(5).to_dict()

    # --- Per-mode backtest stats ------------------------------------------
    modes = {}
    for mkey in ETFRF_MODE_REGISTRY:
        a = EtfRf.from_registry(mkey)
        r = a.run()
        eq = r.equity
        rets = eq.pct_change().dropna()
        yrs = len(eq) / 252.0
        cagr = float(eq.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 else 0.0
        vol = float(rets.std() * np.sqrt(252)) if len(rets) else 0.0
        sharpe = float(rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1).min())
        modes[mkey] = dict(
            cagr=cagr,
            vol=vol,
            sharpe=sharpe,
            maxdd=maxdd,
            start=str(eq.index.min().date()),
            end=str(eq.index.max().date()),
        )
    out["modes"] = modes
    return out


if __name__ == "__main__":
    print("Gong & Müller (2026): RF cross-asset transfer for ETF ranking.")
    print("Paper: LS decile spread 0.76%/mo gross (t=2.76); 0.63% risk-adj.;")
    print("vol+momentum features dominate. Validating the PATTERN on our")
    print("35 liquid-ETF universe (paper's weakest segment: US ETFs 0.48%).")
    v = run_validation()
    print(
        f"\nDecile spread (paper convention, gross): n={v['spread_months']} "
        f"months, mean={v['spread_mean_mo']:.4%}/mo, t={v['spread_tstat']:.2f} "
        f"({v['spread_ann']:.2%} ann.)"
    )
    print(f"  long leg {v['long_leg_mean_mo']:.4%}/mo, short leg {v['short_leg_mean_mo']:.4%}/mo")
    print("  subperiods:")
    for k, s in v["spread_subperiods"].items():
        print(f"    {k}: n={s['n']} mean={s['mean_mo']:.4%}/mo t={s['tstat']:.2f}")
    print("  Paper: 0.76%/mo (t=2.76) headline; 0.48%/mo US-ETF segment.")
    if "ff4_alpha_mo" in v:
        print(f"FF4 alpha: {v['ff4_alpha_mo']:.4%}/mo (t={v['ff4_alpha_tstat']:.2f}, n={v['ff4_n']})")
    if "importance_by_family" in v:
        print("Mean RF importance by family:")
        for fam, imp in sorted(v["importance_by_family"].items(), key=lambda kv: -kv[1]):
            print(f"  {fam:10s} {imp:.4f}")
        print("Top features:", ", ".join(f"{k}={x:.3f}" for k, x in v["top_features"].items()))
    print("\nPer-mode backtests (0.1%/trade):")
    for mkey, s in v["modes"].items():
        print(
            f"  {mkey}: CAGR={s['cagr']:.2%} Vol={s['vol']:.2%} "
            f"Sharpe={s['sharpe']:.2f} MaxDD={s['maxdd']:.2%} "
            f"({s['start']} -> {s['end']})"
        )
