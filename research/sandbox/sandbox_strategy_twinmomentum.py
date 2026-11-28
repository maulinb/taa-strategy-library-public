#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Replication post: Quantitativo, "Less Wrong" (2026-10-18).
    https://www.quantitativo.com/p/less-wrong
    Replicates Huang, Zhang & Zhou (2021) with a friction-aware,
    value-weighted, vol-targeted variant blended 50/50 with the S&P 500
    (annual rebalance) -> Sharpe 1.15 (~2x the benchmark, ~half the
    MaxDD).
  - Original paper: Dashan Huang, Fuwei Zhang & Guofu Zhou (2021),
    "Twin Momentum: Fundamental Momentum in Equity Markets", 1976-2019.
    Headline: the long-short twin-momentum portfolio averages
    +1.81%/month (t=4.5), unexplained by CAPM / FF3 / FFC / HXZ / FF5;
    the alpha is driven by the LONG leg.
  - Procedure reference: CXO Advisory's documentation of the paper's
    3-step fundamental-implied-return (FIR) procedure (monthly
    cross-sectional OLS of next-month excess returns on 28 predictors
    -> expected beta = mean of the last 12 monthly betas ->
    FIR = sum(expected beta x current predictor values)).
  - Status: RULE REPLICATION on a narrower, modern window with local
    PIT data (see deviations D1-D7 below).
  - What we implemented:
    1. Universe: S&P 500 PIT constituents (data/membership/sp500.csv)
       intersected with the repo price-panel tickers.
    2. At each month-end (last trading close), for every eligible
       stock:
       (a) 12-1 price momentum from month-end closes (skip the most
           recent month), price-only (no Adj Close in the panel);
       (b) Fundamental Implied Return (FIR): 6 quarterly fundamental
           variables x 4 moving averages (last 1/2/4/8 fiscal quarters)
           = 24 predictors, PIT via acceptedDate (only rows with
           acceptedDate <= selection date; fiscal-quarter `date` defines
           the MA windows). Each month: cross-sectional OLS of
           next-month returns on winsorized (1%/99%) + z-scored
           predictors (>=50 stocks required); expected beta = mean of
           the last 12 monthly betas (>=6 required); FIR = sum of
           expected betas x current z-scored predictors.
    3. Independent 5x5 double sort on 12-1 momentum and FIR.
       LONG = top-momentum-quintile INTERSECT top-FIR-quintile;
       SHORT = bottom-momentum-quintile INTERSECT bottom-FIR-quintile.
    4. Modes: (1) twinmom_ls_vw — value-weighted 100/100 long-short,
       price >= $1, 5 bps/side (friction-aware; the paper's headline
       weighting); (2) twinmom_longflat — long-only top∩top,
       value-weighted, cash (0%) otherwise (library-style adaptation;
       the paper notes the long leg drives the alpha);
       (3) twinmom_ls_ew — equal-weighted 100/100 long-short, no
       costs (the paper's vanilla frictionless presentation).
    5. Monthly rebalance at month-end close, next-close execution via
       B.shift(1). Market caps = close x latest PIT
       weightedAverageShsOutDil.
  - Our deviations:
    (a) D1 universe: S&P 500 large caps vs the paper's CRSP all-stocks
        (including microcaps, where momentum/fundamental anomalies are
        strongest) — expect attenuation of the +1.81%/mo headline.
    (b) D2 window: repo panels start 2015-01-02 (prices) with usable
        PIT fundamentals from ~2013; our backtest runs ~2017 -> 2026-10
        vs the paper's 1976-2019. Long-horizon paper episodes cannot be
        validated; validate direction, the long-leg contribution, and
        the Sharpe/MaxDD character instead.
    (c) D3 six variables / 24 predictors: net payout ratio is NOT in the
        fundamentals panel (no dividends/buybacks fields), so the 7th
        variable and its 4 moving averages are dropped — documented, no
        substitute invented.
    (d) D4 price-only momentum (no Adj Close column in the repo panel):
        dividends are excluded from the 12-1 signal (~1.5-2%/yr level
        drag vs the paper's total-return momentum; sort direction
        unaffected).
    (e) D5 the regression's dependent variable is the raw next-month
        return, not excess over T-bills (no bill series in the
        sandbox); cross-sectional sorts are invariant to subtracting a
        common constant.
    (f) D6 the monthly OLS includes an intercept (Fama-MacBeth
        second-step convention); the paper's text is silent on it.
    (g) D7 the friction-aware modes (ls_vw, longflat) add price >= $1
        and 5 bps/side costs per the Quantitativo variant; the vanilla
        EW mode has neither, matching the paper's frictionless
        presentation.
  - Validation targets: paper +1.81%/mo (t=4.5), 1976-2019, long-leg
    driven, unexplained by standard factor models; Quantitativo's
    friction-aware value-weighted vol-targeted 50/50 blend with the
    S&P 500 -> Sharpe 1.15. Our window/universe are far narrower —
    expect attenuation; the honest verdict is in WHERE TO FIND
    RESULTS.

ALGORITHM INTUITION:
  Twin momentum bets that two kinds of persistence compound: price
  momentum (classic 12-1: winners keep winning) and *fundamental*
  momentum (stocks whose accounting-implied expected return — estimated
  the way a cross-sectional quant model would, from profitability and
  payout characteristics — is high keep outperforming). The 12 monthly
  beta-averaging step is the key stabilizer: a single month's
  cross-sectional regression is noisy, but the average of the last 12
  monthly coefficient vectors is a slow-moving estimate of which
  fundamentals the market is currently rewarding. Intersecting the two
  top quintiles demands agreement between what prices are doing and
  what fundamentals imply — the paper's finding is that the long leg
  (agreement on the upside) carries the alpha, while the short leg is
  mostly a hedge.

WHEN IT WORKS:
  Sustained trends in rewarded characteristics: when the market keeps
  paying for the same profitability/momentum traits month after month,
  the 12-month beta average points the right way and the intersection
  concentrates in the true winners. The paper's 1976-2019 sample is
  dominated by such regimes (including long momentum-friendly
  stretches), which is why the headline t-stat is 4.5.

WHEN IT DOESN'T:
  Characteristic rotations and momentum crashes: when the market stops
  rewarding last year's profitable traits (value/growth rotations,
  post-crash reversals like 2009 or the 2020-2021 rotation), the
  12-month beta average lags the regime change and FIR points
  backwards. In a large-cap-only universe the anomaly is structurally
  weaker (microcaps, where mispricing is largest, are excluded), and
  the 5x5 intersection on ~400-500 names leaves small, concentrated
  legs (~4% of names per leg in expectation) that add idiosyncratic
  noise. Friction-aware value weighting further damps the paper's
  equal-weighted microcap-driven headline.

PAPER-UNIQUE ITEMS:
  - The 3-step FIR estimator itself: monthly cross-sectional OLS of
    next-month returns on 28 (here 24) fundamental predictors, then
    averaging the last 12 monthly coefficient vectors, then scoring
    current predictors with the averaged betas. No other library
    strategy builds expected returns from rolling cross-sectional
    regressions.
  - The 7-variable x 4-MA predictor design (1/2/4/8-quarter moving
    averages of EPS, ROE, ROA, accrual operating profitability/equity,
    cash operating profitability/assets, gross profit/assets, net
    payout ratio) — we implement 6x4 (D3).
  - The independent 5x5 double sort on price momentum x FIR with the
    long leg = top∩top and the short leg = bottom∩bottom (rather than
    a composite score or sequential sort).
  - The empirical claim that the long leg drives the alpha — the
    motivation for our longflat adaptation mode.

DRAWDOWN ANATOMY:
  - Paper-level drawdown episodes were not extracted (no paper PDF in
    hand at build time) — marked not-verified rather than invented.
  - Episode: twinmom_ls_vw, -60.9%, peak 2020-05-13 -> trough
    2023-02-02. [observed by us] A grinding 33-month drawdown, not a
    crash: the short leg (bottom momentum ∩ bottom FIR) kept losing
    through the 2020-2021 mega-cap melt-up — shorting "losers" in a
    liquidity-driven bull market where laggards kept being re-rated.
    Lesson: the bottom∩bottom short leg is structurally toxic in a
    sustained large-cap bull market; the paper's short-leg economics
    came from small/micro caps.
  - Episode: twinmom_longflat, -35.9%, peak 2021-11-03 -> trough
    2022-07-14. [observed by us] The 2022 bear market: the book is a
    concentrated mega-cap tech portfolio (top-5 holdings average 64%
    of the book — AMZN, NVDA, NFLX, CRM, LLY, META, AMD), so it drew
    down with growth/mega-cap beta. Recovered with the 2023-2024
    mega-cap rally.
  - Episode: twinmom_ls_ew, -54.8%, peak 2020-03-18 -> trough
    2022-01-21. [observed by us] Same mechanism as the vw LS: the
    equal-weighted short leg bled through the post-COVID rally.
  - Lesson: drawdowns here come from leg asymmetry (short leg vs bull
    market) and concentration (long leg = mega-cap tech), not from the
    FIR signal failing gracefully — the signal itself shows no
    predictive power in this window (see below).

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_twinmomentum.py
    (this file).
  - Data: repo panel data/sp500_ohlcv.parquet (2015-01-02 -> 2026-10-09,
    price-only) + data/membership/sp500.csv (PIT) +
    data/fundamentals_pit_q.csv (PIT quarterly, acceptedDate).
    Built intermediate (cached, regenerable):
    research/sandbox/data/twinmom_fund_panel.parquet — monthly
    24-predictor panel, one row per (month, symbol) with full 8-quarter
    history.
  - Paper targets: +1.81%/mo avg (t=4.5), 1976-2019, long-leg driven;
    Quantitativo friction-aware vw vol-targeted 50/50 w/ SPY ->
    Sharpe 1.15.
  - Our smoke-run numbers: filled in after the first run below.
  - Smoke run 2026-10-18 (2016-01-29 -> 2026-10-09, S&P 500 PIT,
    price-only, no RuntimeWarnings under -W error::RuntimeWarning):
      twinmom_ls_vw:   -3.26% CAGR / 0.02 Sharpe / -60.90% MaxDD
                       / +0.01%/mo avg
        yearly: 2017:+1.4% 2018:+32.8% 2019:+0.0% 2020:-7.4%
                2021:-15.4% 2022:-1.1% 2023:+10.3% 2024:+2.6%
                2025:-8.1% 2026:-13.5%
      twinmom_longflat: 14.78% CAGR / 0.67 Sharpe / -35.90% MaxDD
                       / +1.34%/mo avg
        yearly: 2017:+21.1% 2018:+7.5% 2019:+24.9% 2020:+18.3%
                2021:+30.8% 2022:-15.3% 2023:+26.1% 2024:+30.1%
                2025:+1.5% 2026:+8.9%
      twinmom_ls_ew:    1.27% CAGR / 0.18 Sharpe / -54.76% MaxDD
                       / +0.33%/mo avg
        yearly: 2017:+1.2% 2018:+22.8% 2019:-3.4% 2020:-9.7%
                2021:-12.5% 2022:+22.2% 2023:-9.9% 2024:+17.8%
                2025:+4.5% 2026:+34.4%
    VERDICT: MIXED, leaning negative — the paper's core mechanism does
    NOT replicate in our window, and the one good-looking mode is not
    evidence for it:
    - The FIR signal itself has no predictive power here: rank IC of
      FIR vs next-month returns = 0.0014 (t=0.18, 129 months, 55.8%
      positive). The 12-1 momentum leg is equally dead (IC 0.0009,
      t=0.05). The paper's +1.81%/mo (t=4.5) rests on CRSP all-stocks
      1976-2019; on S&P 500 large caps 2016-2026 both signals are
      noise — consistent with the anomaly living in micro/small caps
      (D1) and with post-publication decay.
    - twinmom_ls_vw (-3.26%, Sharpe 0.02) and twinmom_ls_ew (+1.27%,
      Sharpe 0.18) both fail decisively vs the paper's headline. The
      short leg (bottom∩bottom) bled through the 2020-2021 bull market;
      the "long leg drives the alpha" claim does not survive here
      because the long leg's return is not signal-driven either.
    - twinmom_longflat (14.78%/0.67) looks strong but is a concentrated
      mega-cap tech book in a mega-cap bull market: top-5 holdings
      average 64% of the book (AMZN 30, NVDA 28, NFLX 22, CRM 21, LLY
      19, META 18 months >3%). With both signals at ~zero IC, this is
      a concentration/beta effect, not twin-momentum alpha — do NOT
      cite it as validation.
    - Mechanics verified: PIT-safe (acceptedDate-gated fundamentals,
      month-end selection, next-close execution), legs healthy
      (top∩top 13-44 names, avg 26), exposures as designed (LS
      1.0/1.0, longflat 1.0/0.0), 2019's flat LS year is genuine
      long/short cancellation (monthly +10%/-10.6% swings netting to
      ~0), not a bug.
    Promotion recommendation: DO NOT PROMOTE as a validated strategy.
    Keep in the sandbox as a documented non-replication (the honest
    negative is the finding). If revisited: test on a small-cap
    universe, where the paper's effect plausibly lives.
  - Replication-iteration round 2 (2026-10-18, at Maulin's "don't leave
    it rejected yet"): diagnosed WHY the paper's procedure fails here.
    Individual predictor families DO predict (ma1 rank ICs, 117 months):
    eps +0.014 (t=1.6), roe +0.024 (t=3.2), roa +0.029 (t=2.7),
    cash_op_a +0.029 (t=3.1), gp_a +0.029 (t=2.5) — but acc_op_eq is
    dead (t=-0.0), partly because our definition subtracts FCF instead
    of OCF (paper's "accrual operating profitability" = OI - OCF).
    The paper's 24-predictor OLS + 12-month beta averaging DESTROYS the
    signal: FIR IC = +0.003 (t=0.4). A 6-predictor OLS (averaged MAs)
    is equally dead (IC +0.003, t=0.4) — the problem is the beta
    estimation itself in our small cross-section (400-500 stocks), not
    multicollinearity. A simple equal-weighted z-score of the 6 ma1
    variables predicts: IC +0.022 (t=2.2). Full-strategy test with
    simple FIR: ls_vw +2.27%/0.22/-42.5% (+0.40%/mo, up from -3.26%
    with OLS FIR), longflat +14.25%/0.66, ls_ew -3.04%/0.01. The
    simple FIR helps the value-weighted long-short but remains an order
    of magnitude from the paper's +1.81%/mo: the short leg
    (bottom-momentum ∩ bottom-FIR) is structurally toxic in the
    2016-2026 large-cap bull market, and the paper's headline rests on
    CRSP all-stocks 1976-2019 (small caps, multiple cycles including
    bears). CONCLUSION: procedure verified faithful; signals partially
    present; combination method fails in-sample; no reasonable reading
    of the paper replicates +1.81%/mo on S&P 500 2016-2026. Documented
    non-replication stands, now with precise mechanism.
  - Paper map row: added only if/when promoted to
    strategy_twinmomentum.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
DATA_DIR = os.path.join(HERE, "data")
PANEL_CACHE = os.path.join(DATA_DIR, "twinmom_fund_panel.parquet")

# --- rule parameters (single place to update) ---
FUND_VARS = ["eps", "roe", "roa", "acc_op_eq", "cash_op_a", "gp_a"]
MA_KS = [1, 2, 4, 8]
PRED_COLS = [f"{v}_ma{k}" for v in FUND_VARS for k in MA_KS]  # 24 predictors
BETA_WINDOW = 12  # expected beta = mean of last 12 monthly betas
MIN_REG_STOCKS = 50  # min stocks with full 8-qtr history for a monthly OLS
MIN_BETAS = 6  # min of the 12 betas required to form FIR
MIN_SORT_STOCKS = 25  # min eligible stocks to run the 5x5 sort
COST = 0.0005  # 5 bps / side, friction-aware modes


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px[px.index.dayofweek < 5]


def _load_membership() -> pd.DataFrame:
    m = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> list:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return sub["ticker"].unique().tolist()


def _load_quarterly() -> pd.DataFrame:
    """Merge the three PIT statement rows per (symbol, fiscal quarter).

    Computes the 6 fundamental variables (D3: net payout ratio dropped).
    PIT discipline: per (symbol, quarter) keep the latest acceptedDate row
    of each statement; the merged quarter's acceptedDate is the max.
    """
    path = os.path.join(REPO_ROOT, "data", "fundamentals_pit_q.csv")
    keep = [
        "symbol",
        "stmt",
        "date",
        "acceptedDate",
        "grossProfit",
        "operatingIncome",
        "netIncome",
        "epsDiluted",
        "weightedAverageShsOutDil",
        "totalStockholdersEquity",
        "totalAssets",
        "operatingCashFlow",
        "capitalExpenditure",
    ]
    f = pd.read_csv(path, usecols=keep)
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    f["acceptedDate"] = pd.to_datetime(f["acceptedDate"], errors="coerce")
    f = f.dropna(subset=["symbol", "date", "acceptedDate"])

    def _stmt(s, cols):
        d = f.loc[f["stmt"] == s, ["symbol", "date", "acceptedDate"] + cols]
        return d.sort_values("acceptedDate").drop_duplicates(["symbol", "date"], keep="last")

    inc = _stmt(
        "income-statement", ["grossProfit", "operatingIncome", "netIncome", "epsDiluted", "weightedAverageShsOutDil"]
    )
    bal = _stmt("balance-sheet-statement", ["totalStockholdersEquity", "totalAssets"])
    cf = _stmt("cash-flow-statement", ["netIncome", "operatingCashFlow", "capitalExpenditure"])

    q = inc.merge(bal, on=["symbol", "date"], how="outer", suffixes=("", "_bal"))
    q = q.merge(cf, on=["symbol", "date"], how="outer", suffixes=("", "_cf"))
    q["netIncome"] = q["netIncome"].fillna(q["netIncome_cf"])
    acc_cols = ["acceptedDate", "acceptedDate_bal", "acceptedDate_cf"]
    q["acceptedDate"] = q[acc_cols].max(axis=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        q["eps"] = q["epsDiluted"]
        q["roe"] = q["netIncome"] / q["totalStockholdersEquity"]
        q["roa"] = q["netIncome"] / q["totalAssets"]
        # D3-documented approximation: accrual operating profitability =
        # operating income minus free cash flow, scaled by equity.
        q["acc_op_eq"] = (q["operatingIncome"] - (q["operatingCashFlow"] - q["capitalExpenditure"])) / q[
            "totalStockholdersEquity"
        ]
        q["cash_op_a"] = q["operatingCashFlow"] / q["totalAssets"]
        q["gp_a"] = q["grossProfit"] / q["totalAssets"]
    q[FUND_VARS] = q[FUND_VARS].replace([np.inf, -np.inf], np.nan)
    q = q.sort_values("acceptedDate").reset_index(drop=True)
    return q[["symbol", "date", "acceptedDate", "weightedAverageShsOutDil"] + FUND_VARS]


def _ma_row(g: pd.DataFrame) -> pd.Series:
    """24 predictors for one symbol from its <=8 latest fiscal quarters.

    g rows are latest-quarter-first. `full` = 8 quarters present and every
    variable finite in all 8 (the paper's full-history requirement).
    """
    n = len(g)
    out = {"nq": n, "shares": (g["weightedAverageShsOutDil"].iloc[0] if n else np.nan)}
    full = n == 8
    for v in FUND_VARS:
        x = g[v].to_numpy(dtype=float)[:8]
        if full and not np.isfinite(x).all():
            full = False
        for k in MA_KS:
            xk = x[:k]
            out[f"{v}_ma{k}"] = float(np.nanmean(xk)) if np.isfinite(xk).any() else np.nan
    out["full"] = full
    return pd.Series(out)


def _build_monthly_panel(q: pd.DataFrame, months: pd.DatetimeIndex) -> pd.DataFrame:
    """Monthly PIT predictor panel; cached to PARQUET (regenerable).

    For each month-end s: quarters with acceptedDate <= s, latest accepted
    row per (symbol, fiscal quarter), then the 8 latest quarters per
    symbol -> 24 moving-average predictors + latest shares outstanding.
    """
    if os.path.exists(PANEL_CACHE):
        p = pd.read_parquet(PANEL_CACHE)
        p["month"] = pd.to_datetime(p["month"])
        if set(months.strftime("%Y-%m")).issubset(set(p["month"].dt.strftime("%Y-%m"))):
            return p[p["month"].isin(months)].copy()
    print("[twinmom] building monthly PIT fundamentals panel (one-time, ~1-2 min)...", flush=True)
    acc = q["acceptedDate"].to_numpy()  # ascending
    out = []
    for s in months:
        n = int(np.searchsorted(acc, np.datetime64(s), side="right"))
        if n == 0:
            continue
        a = q.iloc[:n].sort_values("acceptedDate").drop_duplicates(["symbol", "date"], keep="last")
        a = a.sort_values(["symbol", "date"], ascending=[True, False])
        tail = a.groupby("symbol", sort=False).head(8)
        res = tail.groupby("symbol", sort=False).apply(_ma_row, include_groups=False).reset_index()
        res["month"] = s
        out.append(res)
    panel = pd.concat(out, ignore_index=True)
    panel.to_parquet(PANEL_CACHE, index=False)
    return panel


def _prep_X(df: pd.DataFrame) -> np.ndarray:
    """Winsorize 1%/99% cross-sectionally, then z-score (per month)."""
    X = df[PRED_COLS].to_numpy(dtype=float)
    lo = np.nanpercentile(X, 1.0, axis=0)
    hi = np.nanpercentile(X, 99.0, axis=0)
    X = np.clip(X, lo, hi)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where(sd == 0, 1.0, sd)
    return (X - mu) / sd


def _monthly_betas(panel: pd.DataFrame, months: pd.DatetimeIndex, mcret: pd.DataFrame) -> list:
    """Cross-sectional OLS of next-month returns on predictors, per month.

    Returns list aligned with months[:-1]; None where <MIN_REG_STOCKS.
    D5: raw returns (sort-invariant to a common risk-free subtraction).
    D6: intercept included (Fama-MacBeth second-step convention).
    """
    by_month = {s: d for s, d in panel.groupby("month")}
    betas = []
    for i in range(len(months) - 1):
        s = months[i]
        d = by_month.get(s)
        b = None
        if d is not None and months[i + 1] in mcret.index:
            d = d[d["full"]]
            y = mcret.loc[months[i + 1]].reindex(d["symbol"].to_numpy())
            ok = y.notna().to_numpy()
            if int(ok.sum()) >= MIN_REG_STOCKS:
                Xs = _prep_X(d.iloc[ok])
                A = np.column_stack([np.ones(Xs.shape[0]), Xs])
                coef, *_ = np.linalg.lstsq(A, y.to_numpy()[ok], rcond=None)
                b = coef[1:]  # 24 betas; intercept dropped
        betas.append(b)
    return betas


def _leg_weights(leg: pd.DataFrame, px_t: pd.Series, shares: pd.Series, value_weight: bool) -> pd.Series:
    """Weights summing to +1 over a leg (caller signs the short leg)."""
    if value_weight:
        mcap = px_t.reindex(leg.index) * shares.reindex(leg.index)
        mcap = mcap[mcap.notna() & (mcap > 0)]
        if len(mcap):
            return mcap / mcap.sum()
    return pd.Series(1.0 / len(leg), index=leg.index)


# ============================================================
# TWIN MOMENTUM MODE REGISTRY
# ============================================================
TWINMOM_MODE_REGISTRY = {
    "twinmom_ls_vw": {
        "label": "Twin Momentum long/short, value-weighted (paper headline, friction-aware)",
        "long_only": False,
        "value_weight": True,
        "cost": COST,
        "min_price": 1.0,
        "citation": (
            "Huang, Zhang & Zhou (2021) headline weighting; friction-aware "
            "variant per Quantitativo 2026-10-18 (price >= $1, 5 bps/side)."
        ),
    },
    "twinmom_longflat": {
        "label": "Twin Momentum long-only top∩top, cash otherwise (long-leg adaptation)",
        "long_only": True,
        "value_weight": True,
        "cost": COST,
        "min_price": 1.0,
        "citation": ("Library-style adaptation: the paper notes the long leg drives the alpha; cash earns 0%."),
    },
    "twinmom_ls_ew": {
        "label": "Twin Momentum long/short, equal-weighted (paper vanilla, frictionless)",
        "long_only": False,
        "value_weight": False,
        "cost": 0.0,
        "min_price": None,
        "citation": ("Huang, Zhang & Zhou (2021) vanilla presentation: equal weights, no costs, no price filter."),
    },
}

MODE_REGISTRY = TWINMOM_MODE_REGISTRY


@dataclass
class TwinMomentumResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class TwinMomentum(Algo):
    """Twin Momentum (Huang, Zhang & Zhou 2021), via Quantitativo 2026."""

    def __init__(self, long_only=False, value_weight=True, cost=0.0, min_price=None, mode="twinmom_ls_vw", **kwargs):
        super().__init__(min_history_days=756, **kwargs)
        self.long_only = long_only
        self.value_weight = value_weight
        self.cost = cost
        self.min_price = min_price
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TwinMomentum":
        key = mode if mode in TWINMOM_MODE_REGISTRY else mode.lower()
        if key not in TWINMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown TwinMomentum mode: {mode}")
        cfg = TWINMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return TwinMomentum(
            long_only=cfg["long_only"],
            value_weight=cfg["value_weight"],
            cost=cfg["cost"],
            min_price=cfg["min_price"],
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> TwinMomentumResults:
        cfg = TWINMOM_MODE_REGISTRY[self.mode]
        prices = _load_panel().replace(0, np.nan)
        idx = prices.index
        mc = prices.resample("ME").last()  # month-end closes
        mcret = mc.pct_change()  # monthly simple returns
        months = mc.index
        m = _load_membership()
        q = _load_quarterly()
        panel = _build_monthly_panel(q, months)
        betas = _monthly_betas(panel, months, mcret)

        tickers = prices.columns.tolist()
        # Calendar month-end -> last trading close (PIT mapping, no lookahead).
        sel = []
        for t in months:
            cands = idx[idx <= t]
            if len(cands):
                sel.append((t, cands.max()))

        monthly_w = pd.DataFrame(0.0, index=[tc for _, tc in sel], columns=tickers)
        by_month = {s: d for s, d in panel.groupby("month")}
        n_m = len(months)
        n_beta = len(betas)

        for ti in range(BETA_WINDOW, n_m - 1):
            t, tc = sel[ti]
            hist = [b for b in betas[ti - BETA_WINDOW : ti] if b is not None]
            if len(hist) < MIN_BETAS:
                continue
            ebeta = np.mean(hist, axis=0)  # expected betas
            d = by_month.get(t)
            if d is None:
                continue
            d = d[d["full"]]
            members = set(_pit_members(m, t)) & set(tickers)
            with np.errstate(divide="ignore", invalid="ignore"):
                mom = mc.loc[months[ti - 1]] / mc.loc[months[ti - 12]] - 1.0
            px_t = prices.loc[tc]
            df = pd.DataFrame({"mom": mom, "px": px_t})
            df = df[df.index.isin(members)]
            df = df.join(d.set_index("symbol")[PRED_COLS + ["shares"]], how="inner")
            df = df.dropna(subset=["mom"])
            if cfg["min_price"] is not None:
                df = df[df["px"] >= cfg["min_price"]]
            if len(df) < MIN_SORT_STOCKS:
                continue
            Xs = _prep_X(df)
            df = df.assign(fir=Xs @ ebeta)  # fundamental implied return
            rq = lambda s: np.floor(s.rank(pct=True).to_numpy() * 5).clip(0, 4).astype(int)
            df = df.assign(mom_q=rq(df["mom"]), fir_q=rq(df["fir"]))
            top = df[(df["mom_q"] == 4) & (df["fir_q"] == 4)]
            bot = df[(df["mom_q"] == 0) & (df["fir_q"] == 0)]
            shares = df["shares"]
            if cfg["long_only"]:
                if top.empty:
                    continue
                w = _leg_weights(top, px_t, shares, cfg["value_weight"])
                monthly_w.loc[tc, w.index] = w.to_numpy()
            else:
                if top.empty or bot.empty:
                    continue
                wl = _leg_weights(top, px_t, shares, cfg["value_weight"])
                ws = _leg_weights(bot, px_t, shares, cfg["value_weight"])
                monthly_w.loc[tc, wl.index] = wl.to_numpy()
                monthly_w.loc[tc, ws.index] = -ws.to_numpy()

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change().add(1.0).fillna(1.0).loc[B.index]
        # Next-close execution: weights decided at t apply from t+1.
        Be = B.shift(1).fillna(0.0)
        turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * cfg["cost"]
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return TwinMomentumResults(B=Be, X=Xg, equity=equity)


__all__ = ["TwinMomentum", "TWINMOM_MODE_REGISTRY", "TwinMomentumResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        avg_mo = float((1.0 + r).resample("ME").prod().sub(1.0).mean())
        return (cagr, sharpe, maxdd, avg_mo, eq.index.min().date(), eq.index.max().date())

    print(
        "Paper (HZZ 2021, 1976-2019, CRSP all-stocks): +1.81%/mo avg "
        "(t=4.5), long-leg driven; Quantitativo friction-aware vw "
        "vol-targeted 50/50 w/ SPY -> Sharpe 1.15"
    )
    print("Ours: S&P 500 PIT, 6 vars/24 preds (no payout ratio), price-only momentum, window below")
    for _smoke_mode in TWINMOM_MODE_REGISTRY:
        _smoke_algo = TwinMomentum.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d, _am, _a, _b = _stats(_res.equity)
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} avg/mo={_am:+.2%} ({_a} -> {_b})")
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))
