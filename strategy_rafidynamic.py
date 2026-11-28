#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Research Affiliates, RAFI Dynamic Multi-Factor Index
    methodology (2017; index family launched 2017, tracked e.g. by the
    PIMCO RAFI Dynamic Multi-Factor U.S. Equity ETF, MFUS, inception
    Aug 31 2017). Methodology described in the SEC prospectus filings
    for the PIMCO RAFI Dynamic Multi-Factor ETFs and the Solactive RAFI
    Multi-Factor Index Series guideline.
  - URLs:
    https://www.sec.gov/Archives/edgar/data/1479360/000119312517306900/d468821d497k.htm
    https://www.sec.gov/Archives/edgar/data/1479360/000119312518307893/d608807d497k.htm
  - Status: partial reconstruction. Factor construction (selection
    cutoffs, fundamental weighting, quarterly rebalance) follows the
    published prospectus language. The DYNAMIC tilt composite ("based on
    a calculation of a factor's standard momentum and long-term reversal
    signal relative to the other factors") is proprietary and
    undisclosed; our composite is a documented reconstruction (see
    PAPER-UNIQUE ITEMS).
  - What we implemented: RAFI fundamental weights from book value,
    5-year sales, 5-year cash flow, and dividends; five factor
    portfolios (value, low volatility, quality, momentum, size) selected
    by the published cutoffs and weighted by fundamental weight;
    quarterly rebalancing; dynamic factor allocation starting at 20%
    each plus a momentum/reversal tilt capped at +/-15% of equal weight.
  - Our deviations: (1) universe is the S&P 500 (PIT membership) rather
    than RAFI's broad top-98%-by-fundamental-weight US universe;
    (2) buybacks unavailable in our fundamentals cache, so the
    "dividends + buybacks" metric uses dividends only; (3) de-levering
    of sales/cash-flow (RAFI's proprietary adjustment) omitted;
    (4) low-volatility residual variance replaced by plain 5y return
    variance; (5) size factor rebuilt for an S&P 500 universe (bottom
    quartile by fundamental weight) since RAFI's 86-98% small-cap band
    does not map onto large-cap-only membership; (6) quarterly full
    rebalance instead of the staggered 4-tranche roll (turnover control
    only -- immaterial to a frictionless backtest); (7) dynamic tilt
    composite is our reconstruction (see PAPER-UNIQUE ITEMS).
  - Validation: no published point figures for the dynamic US index to
    replicate against (RAFI publishes index levels via licensees, not a
    free history). Research Affiliates/ETF commentary cites ~13.9% 10-yr
    annualized for the RAFI Multi-Factor U.S. index family vs 12.9% for
    median multi-factor peers (10y through ~2026). Ours (2021-07 ->
    2026-10, S&P 500 universe, no fees): see WHERE TO FIND RESULTS.
    Window and universe differ, so this is a plausibility check only.

ALGORITHM INTUITION:
  The bet: (a) weighting stocks by economic footprint (sales, cash
  flow, book value, dividends) instead of market price systematically
  buys more of what is cheap relative to its fundamentals -- the
  "fundamental index" value anchor; (b) five academically robust factors
  (value, low vol, quality, momentum, size) earn premia but arrive in
  painful multi-year droughts; (c) factors themselves exhibit momentum
  (12-month relative performance persists) and long-term reversal
  (5-year losers are cheap and rebound), so tilting the factor mix +/-
  15% toward factors that are both recently strong AND long-term cheap
  harvests factor timing without abandoning diversification. The
  dynamic sleeve is factor momentum + factor value, in one rule.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: factor rotations with follow-through -- e.g. value's 2021
    rebound after a 5-year drought (cheap + turning = max overweight);
    momentum riding sustained leadership; the fundamental-weight anchor
    harvesting rebalancing gains in choppy markets.
  - Doesn't: sharp factor reversals (momentum sleeve whipsaws; the
    tilt adds pro-cyclical exposure just as the factor breaks); long
    mega-cap momentum regimes where any value/low-vol tilt is a drag
    (the -15% cap bounds but does not eliminate it); narrow markets
    where the S&P 500-only universe misses the small-cap premium the
    published index captures.

PAPER-UNIQUE ITEMS:
  - Fundamental weight = mean of four metric shares (book value
    current; 5y average sales, cash flow, dividends) of the company's
    share of the eligible universe total per metric (RAFI: "current book
    value, last five years of de-levered sales, cash flow, and dividends
    plus buybacks"). Zero-dividend companies stay in the universe per
    the FTSE RAFI Ground Rules (5.7.1D/5.7.2): their dividend share is
    zero and their weight is the average of the three remaining metric
    shares. (An earlier version of this file silently excluded every
    non-dividend payer via an all-metrics-positive screen; corrected
    Nov 2026 — results changed, see WHERE TO FIND RESULTS.)
  - Factor definitions per the prospectus: value = high ratio of
    fundamental weight to market-cap weight; low volatility = low
    5-year risk measure; quality = high profitability + low investment;
    momentum = high momentum. Selection: value/low-vol/quality = rank
    by factor score, top 25% by fundamental weight; momentum = top 50%;
    size = equal weight of the small-company portions of the other
    four. All sub-portfolios weighted by fundamental weight.
  - Dynamic allocation: starts at equal weight (20% each) plus an
    additional weight "based on a calculation of a factor's standard
    momentum and long-term reversal signal relative to the other
    factors", capped at +15% / -15% relative to equal weighting (i.e.
    factor weights in [5%, 35%]).
  - RECONSTRUCTION (proprietary composite): momentum signal = 12-1
    month factor return relative to the 5-factor composite; reversal
    signal = negative of the trailing up-to-60-month (min 24m) factor
    return relative to the composite; tilt_f = 0.15 * (z_mom + z_rev) /
    max|z_mom + z_rev|, so tilts sum to zero and the strongest signal
    hits exactly +/-15%. This matches every published property of the
    rule (equal-weight start, momentum + reversal inputs, +/-15% caps,
    quarterly cadence) but the exact aggregation is ours.
  - Quarterly rebalance at calendar quarter-ends (RAFI uses last
    business day of Mar/Jun/Sep and 3rd Friday of Dec for the annual
    reconstitution cycle; we use quarter month-ends throughout and skip
    the staggered 4-tranche roll).

DRAWDOWN ANATOMY (observed from our 2021-2026 backtest):
  1. 2022 rate shock: peak 2022-04-20, trough 2022-10-12 (-17.37%),
     recovered 2023-07-24. Cause: joint multiple-compression and
     earnings drawdown; the value sleeve cushioned but quality/low-vol
     sleeves (fundamental weight keeps structurally cheap, often
     longer-duration names) and the momentum sleeve (rotating into
     energy late) drew down with the market. The dynamic tilt was slow
     to cut momentum as 12m signals decayed gradually, and the reversal
     (value) signal kept a value overweight into further multiple
     compression early in the episode.
     Lesson: factor diversification softens but does not dodge a joint
     stock drawdown; the tilt is quarterly and lags fast regime breaks.
  2. 2020-style V-events are outside our 2021+ window -- the
     backtest starts after the COVID crash, so no 2020 episode is
     observed. Marked "needs review": extend the fundamentals history
     if a longer PIT panel becomes available.
     Lesson: our drawdown sample is one regime (hiking cycle); treat
     the MaxDD as a lower bound on through-cycle risk.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (rafidynamic row) -- NOTE:
    do not edit via this file's tooling; row to be added by the map
    maintainer.
  - Full library run: data/final_summary_report.csv (RAFIDynamic mode).
  - Smoke validation (2021-03-31 -> 2026-10-09, S&P 500 PIT universe,
    Convention A shift): rafidynamic 15.58% CAGR / 1.14 Sharpe /
    -17.37% MaxDD vs SPY 14.51% / 0.87 / -24.50% on the same window.
    (Before the Nov 2026 zero-dividend fix: 15.63% / 1.16 / -17.33% on
    the payer-only universe; the runner-basis figures moved
    15.27% -> 15.58% CAGR, MaxDD -17.08% -> -17.37%.)
    Run `python strategy_rafidynamic.py` for per-mode stats.
  - Published reference: RAFI Multi-Factor U.S. ~13.9% 10-yr annualized
    (Research Affiliates/ETF commentary, 10y through ~2026; static
    multi-factor, not the dynamic variant).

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
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_prices.parquet"],
    "csv": ["divyield_ttm.csv", "membership/sp500.csv", "sp500.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

for _c in ("sp500_prices.parquet", "membership/sp500.csv", "fundamentals_ttm_pit.parquet", "divyield_ttm.csv"):
    ensure_cache(_c)

PX_PATH = os.path.join(DATA, "sp500_prices.parquet")
FUND_PATH = os.path.join(DATA, "fundamentals_ttm_pit.parquet")
DIVY_PATH = os.path.join(DATA, "divyield_ttm.csv")


# ============================================================
# RAFI DYNAMIC MULTI-FACTOR MODE REGISTRY
# ============================================================
RAFI_DYNAMIC_MODE_REGISTRY = {
    "rafidynamic": {
        "tickers": {"cash": "BIL"},
        "label": "RAFI Dynamic Multi-Factor (partial reconstruction)",
        "factors": ["value", "lowvol", "quality", "momentum", "size"],
        "citation": (
            "Research Affiliates, RAFI Dynamic Multi-Factor Index "
            "methodology (2017): fundamental-weighted value/low-vol/"
            "quality/momentum/size sleeves; dynamic factor allocation "
            "from equal weight +/-15% on factor momentum and long-term "
            "reversal signals. Tilt composite reconstructed (proprietary)."
        ),
    },
}
MODE_REGISTRY = {
    "rafidynamic": RAFI_DYNAMIC_MODE_REGISTRY["rafidynamic"],
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RAFIDynamicMultiFactor": ["rafidynamic"]}


FACTORS = ["value", "lowvol", "quality", "momentum", "size"]
BASE_W = 0.20  # equal-weight start per factor
TILT_CAP = 0.15  # +/-15% of equal weight (absolute points)
SEL_CUT = {"value": 0.25, "lowvol": 0.25, "quality": 0.25, "momentum": 0.50}
MIN_FUND_MONTHS = 36  # need >=3y of fundamentals before first formation
FIRST_FORMATION = "2019-03-31"
MOM_SKIP_D = 21  # 12-1 momentum: skip most recent month
MOM_D = 252
LOWVOL_D = 1260  # 5y daily window (std over available history in window; price-history eligibility floor is 200d, see ok_px in _form_factors)
REV_MIN_M = 24  # reversal signal needs >=24m of factor history
REV_MAX_M = 60


# ============================================================
# DATA
# ============================================================
def _load_inputs(prices_daily=None):
    """PIT prices, PIT fundamentals, div yields. S&P 500 membership
    via data.investable_universe.members_on (#33)."""
    if prices_daily is not None:
        px = prices_daily.sort_index()
    else:
        px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px = px.loc[:, ~px.columns.duplicated()]

    fund = pd.read_parquet(ensure_cache("fundamentals_ttm_pit.parquet"))
    fields = {}
    for f in ("equity", "rev_ttm", "cfo_ttm", "shares", "ta", "gp_ttm"):
        fields[f] = fund[f].copy()
        fields[f].columns = fields[f].columns.astype(str)
    divy = pd.read_csv(DIVY_PATH, index_col=0, parse_dates=True).sort_index()
    divy.columns = divy.columns.astype(str)
    return px, fields, divy


def _zscore(s: pd.Series) -> pd.Series:
    s = s.replace([np.inf, -np.inf], np.nan).dropna()
    if len(s) < 3 or s.std() == 0:
        return pd.Series(0.0, index=s.index)
    return (s - s.mean()) / s.std()


# ============================================================
# FUNDAMENTAL WEIGHTS + FACTOR FORMATION (quarterly)
# ============================================================
def _fundamental_weight(q, members, px_m, fields, divy):
    """RAFI fundamental weight at quarter-end q (PIT only).

    Mean of four metric shares: current book value (equity), 5y average
    sales (rev_ttm at Dec year-ends, min 3y), 5y average cash flow
    (cfo_ttm, min 3y), 5y average dividends $ (divyield*price*shares,
    min 3y; buybacks unavailable -> dividends only, documented).

    Zero-dividend treatment follows the FTSE RAFI Ground Rules
    (5.7.1D / 5.7.2): a company that paid no dividends in the 5y window
    is NOT excluded -- its dividend representation is zero and its
    fundamental weight is the average of the three remaining metric
    shares. Only the three footprint metrics (book / sales / cash flow)
    must be positive, since a share of the universe total is defined
    only for a positive measure.
    """
    cols = [t for t in members if t in fields["equity"].columns and t in px_m.columns]
    book = fields["equity"].loc[q, cols].astype(float)

    decs = [d for d in fields["rev_ttm"].index if d <= q and d.month == 12][-5:]
    if len(decs) < 3:
        return None
    sales = fields["rev_ttm"].reindex(columns=cols).loc[decs].astype(float).mean()
    cf = fields["cfo_ttm"].reindex(columns=cols).loc[decs].astype(float).mean()

    div_d = pd.DataFrame(0.0, index=decs, columns=cols)
    shares_m = fields["shares"].reindex(columns=cols)
    for d in decs:
        if d in divy.index and d in shares_m.index and d in px_m.index:
            dy = divy.reindex(columns=cols).loc[d].astype(float).fillna(0.0)
            sh = shares_m.loc[d].astype(float)
            pxx = px_m.loc[d, cols].astype(float)
            div_d.loc[d] = (dy * pxx * sh).fillna(0.0)
    div = div_d.mean()

    frame = pd.DataFrame({"book": book, "sales": sales, "cf": cf, "div": div})
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna()
    # Eligibility: positive footprint metrics (book/sales/cf). A zero
    # dividend does NOT exclude (FTSE RAFI 5.7.1D: representation zero).
    frame = frame[(frame[["book", "sales", "cf"]] > 0).all(axis=1) & (frame["div"] >= 0)]
    if len(frame) < 20:
        return None
    shares = frame.div(frame.sum(axis=0), axis=1)
    fundw = shares.mean(axis=1)
    # FTSE RAFI 5.7.2: zero-dividend companies average the three
    # remaining metric shares instead of the four-share mean.
    zero_div = frame["div"] == 0
    if zero_div.any():
        fundw.loc[zero_div] = shares.loc[zero_div, ["book", "sales", "cf"]].mean(axis=1)
    return fundw


def _form_factors(q, a_q, fundw, px, px_d, fields):
    """Form the five factor portfolios at quarter-end q (all PIT).

    Returns dict factor -> Series of stock weights (fundamental-weighted
    within the selection), plus the eligible ticker list.
    """
    uni = fundw.index.tolist()
    pxq = px.loc[a_q, uni].astype(float)

    # need price history for momentum / low-vol
    hist = px.loc[:a_q, uni]
    ok_px = hist.notna().iloc[-1] & (hist.notna().sum() >= 200)
    uni = [t for t in uni if ok_px.get(t, False)]
    if len(uni) < 20:
        return None, None
    fundw = fundw.loc[uni]
    pxq = pxq.loc[uni]

    # market-cap share for the value score (month-end PIT fundamentals)
    mkt = pxq * fields["shares"].reindex(columns=uni).loc[q].astype(float)
    mkt = mkt.fillna(0.0)
    mkt = mkt[mkt > 0]
    uni = mkt.index.tolist()
    fundw = fundw.loc[uni]
    mkt_share = mkt / mkt.sum()

    out = {}

    # ---- value: fundamental weight / market-cap weight ----
    vscore = (fundw / mkt_share.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).dropna()
    out["value"] = _select_by_fundw(vscore, fundw, SEL_CUT["value"])

    # ---- low volatility: inverse 5y daily variance ----
    rets = np.log(px.loc[:a_q, vscore.index].astype(float)).diff()
    vol = rets.iloc[-LOWVOL_D:].std() * np.sqrt(252)
    vol = vol[vol.notna() & (vol > 0)]
    lscore = (1.0 / vol).dropna()
    out["lowvol"] = _select_by_fundw(lscore, fundw, SEL_CUT["lowvol"])

    # ---- quality: profitability minus investment (month-end PIT) ----
    ta = fields["ta"].reindex(columns=uni).loc[q].astype(float)
    gp = fields["gp_ttm"].reindex(columns=uni).loc[q].astype(float)
    prof = gp / ta.replace(0, np.nan)
    q_12 = q - pd.DateOffset(months=12)
    d12 = fields["ta"].index[fields["ta"].index <= q_12]
    if len(d12):
        ta12 = fields["ta"].reindex(columns=uni).loc[d12.max()].astype(float)
        invest = (ta - ta12) / ta12.replace(0, np.nan)
        qscore = (_zscore(prof) - _zscore(invest)).dropna()
        out["quality"] = _select_by_fundw(qscore, fundw, SEL_CUT["quality"])
    else:
        out["quality"] = pd.Series(dtype=float)

    # ---- momentum: 12-1 month return ----
    idx = px.index.get_loc(a_q)
    i0 = max(0, idx - MOM_D)
    i1 = max(0, idx - MOM_SKIP_D)
    p0 = px.iloc[i0][uni].astype(float)
    p1 = px.iloc[i1][uni].astype(float)
    mom = ((p1 / p0.replace(0, np.nan)) - 1.0).replace([np.inf, -np.inf], np.nan).dropna()
    out["momentum"] = _select_by_fundw(mom, fundw, SEL_CUT["momentum"])

    # ---- size: small-company portions of the other four ----
    # RAFI's 86-98% small band does not map onto an S&P 500 universe;
    # reconstruction: bottom quartile by fundamental weight.
    small_cut = fundw.quantile(0.25)
    small = set(fundw[fundw <= small_cut].index)
    sleeves = []
    for f in ("value", "lowvol", "quality", "momentum"):
        sel = out[f]
        inter = [t for t in sel.index if t in small]
        if len(inter):
            w = fundw.loc[inter]
            sleeves.append(w / w.sum())
    if sleeves:
        size_w = pd.concat(sleeves, axis=1).fillna(0.0).mean(axis=1)
        size_w = size_w[size_w > 0]
        out["size"] = size_w / size_w.sum()
    else:
        out["size"] = pd.Series(dtype=float)

    return out, uni


def _select_by_fundw(score: pd.Series, fundw: pd.Series, cutoff: float) -> pd.Series:
    """Rank by factor score desc; take names until cumulative fundamental
    weight reaches `cutoff`; weight selected by fundamental weight."""
    score = score.dropna()
    if score.empty:
        return pd.Series(dtype=float)
    order = score.sort_values(ascending=False).index
    fw = fundw.reindex(order).fillna(0.0)
    cum = (fw / fw.sum()).cumsum()
    take = cum.index[cum <= cutoff]
    if len(take) == 0:
        take = order[:1]
    w = fw.loc[take]
    return w / w.sum()


# ============================================================
# FACTOR RETURNS + DYNAMIC TILTS
# ============================================================
def _factor_return_series(formations, px):
    """Daily factor returns, buy-and-hold within each quarter.

    Weights decided at quarter-end q apply from the next trading day
    (Convention A); holdings drift with prices until the next rebalance.
    """
    rets = {}
    dates = sorted(formations.keys())
    for f in FACTORS:
        segs = []
        for k, q in enumerate(dates):
            w = formations[q][f]
            if w is None or len(w) == 0:
                continue
            a_q = px.index[px.index <= q].max()
            i_start = px.index.get_loc(a_q) + 1
            q_next = dates[k + 1] if k + 1 < len(dates) else px.index[-1]
            a_next = px.index[px.index <= q_next].max()
            i_end = px.index.get_loc(a_next)
            if i_end < i_start:
                continue
            seg = px.iloc[i_start : i_end + 1][w.index].astype(float)
            seg = seg.dropna(axis=1)
            w = w.reindex(seg.columns)
            w = w / w.sum()
            vals = seg.mul(w.values, axis=1).sum(axis=1)
            r = vals / vals.shift(1) - 1.0
            segs.append(r.iloc[1:])
        if segs:
            rets[f] = pd.concat(segs).sort_index()
    return rets


def _dynamic_weights(q, factor_rets_m):
    """Dynamic factor allocation at quarter-end q (reconstruction).

    mom_f  = 12-1m factor return relative to the 5-factor composite.
    rev_f  = -(trailing up-to-60m, min 24m, relative return) (valuation).
    tilt_f = 0.15 * (z(mom) + z(rev)) / max|.| ; weight = 0.20 + tilt.
    Returns None if factor history is too short.
    """
    fr = factor_rets_m.loc[:q]
    if len(fr) < REV_MIN_M:
        return None
    comp = fr[FACTORS].mean(axis=1)

    def _relret(f, n, skip=0):
        seg = fr[f].iloc[-(n + skip) : len(fr) - skip if skip else None]
        cseg = comp.iloc[-(n + skip) : len(comp) - skip if skip else None]
        if len(seg) < n:
            return np.nan
        return (1 + seg).prod() / (1 + cseg).prod() - 1.0

    mom = pd.Series({f: _relret(f, 11, skip=1) for f in FACTORS})
    nrev = min(REV_MAX_M, len(fr))
    rev = pd.Series({f: -_relret(f, nrev) for f in FACTORS})
    if mom.isna().any() or rev.isna().any():
        return None
    s = _zscore(mom) + _zscore(rev)
    denom = s.abs().max()
    tilt = pd.Series(0.0, index=FACTORS) if denom == 0 else TILT_CAP * s / denom
    w = BASE_W + tilt
    return (w / w.sum()).clip(lower=0.0)


# ============================================================
# RAFI DYNAMIC MULTI-FACTOR
# ============================================================
class RAFIDynamicMultiFactor(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RAFIDynamicMultiFactor":
        key = mode.lower()
        if key not in RAFI_DYNAMIC_MODE_REGISTRY:
            raise ValueError(f"Unknown RAFI Dynamic registry mode: {mode}")
        cfg = RAFI_DYNAMIC_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return RAFIDynamicMultiFactor(config=cfg, mode=key, **kwargs)

    def __init__(self, config=None, mode="rafidynamic", **kwargs):
        super().__init__(min_history_months=MIN_FUND_MONTHS + 24, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._tilt_history = {}

    # --------------------------------------------------------
    # QUARTERLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily=None):
        px, fields, divy = _load_inputs(prices_daily)
        px_m = month_end(px[px.notna().any(axis=1)], "last")

        fund_qs = [d for d in fields["equity"].index if d >= pd.Timestamp(FIRST_FORMATION) and d.is_quarter_end]
        # month-end labels in the fundamentals panel
        fund_qs = sorted(set(fund_qs))

        formations = {}
        for q in fund_qs:
            a_q = px.index[px.index <= q].max()  # last trading day <= q
            members = [t for t in members_on("sp500", q) if t in px.columns]
            fundw = _fundamental_weight(q, members, px_m, fields, divy)
            if fundw is None:
                continue
            fac, _ = _form_factors(q, a_q, fundw, px, px_m, fields)
            if fac is None:
                continue
            formations[q] = fac

        if not formations:
            raise ValueError("No valid RAFI quarterly formations")

        # daily factor returns -> monthly -> dynamic tilts
        frets_d = _factor_return_series(formations, px)
        frets_m = pd.DataFrame({f: month_end(1 + r, "prod") - 1 for f, r in frets_d.items()})

        B_m = {}
        for q in sorted(formations.keys()):
            dw = _dynamic_weights(q, frets_m)
            if dw is None:
                continue
            self._tilt_history[q] = dw
            w = pd.Series(dtype=float)
            for f in FACTORS:
                sw = formations[q][f]
                if sw is not None and len(sw):
                    w = w.add(sw * dw[f], fill_value=0.0)
            w = w / w.sum()
            B_m[q] = w
        # NOTE: build from a dict (union of ticker indexes). Assigning
        # Series into an empty DataFrame column-by-column would align to
        # the FIRST quarter's index and silently drop later tickers.
        B_m = pd.DataFrame(B_m).T.sort_index()
        B_m = B_m.fillna(0.0)
        # forward-fill quarterly weights across months
        full_idx = pd.date_range(B_m.index.min(), px_m.index.max(), freq="ME")
        B_m = B_m.reindex(full_idx).ffill().fillna(0.0)
        # drop leading months before the first dynamic quarter
        B_m = B_m.loc[B_m.index >= B_m[B_m.sum(axis=1) > 1e-12].index.min()]
        return B_m, px

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: decision-date weights)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame = None, initial_wealth: float = 1.0) -> AlgoResult:
        if prices_daily is None:
            B_m, px = self._compute_monthly_weights(None)
        else:
            B_m, px = self._compute_monthly_weights(prices_daily)
        cols = B_m.columns.tolist()

        start = B_m.index.min()
        px = px[cols].loc[px.index >= start].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.reindex(columns=cols).fillna(1.0)

        B_d = B_m.reindex(px.index, method="ffill").fillna(0.0)
        B_d = B_d.reindex(columns=cols).fillna(0.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Self-contained: loads its own PIT panel (equity-strategy
        # convention in this repo).
        return self.run_daily_direct(None)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in RAFI_DYNAMIC_MODE_REGISTRY:
        algo = RAFIDynamicMultiFactor.from_registry(mode)
        print(f"\n>>> Running: {mode}", flush=True)
        res = algo.run(None)
        # Convention A: runner applies B.shift(1); mirror it here.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        rets = rets.loc[first:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        th = pd.DataFrame(algo._tilt_history).T
        if len(th):
            print("  Latest factor weights:")
            for f in FACTORS:
                print(f"    {f:9s}: {th[f].iloc[-1]:.1%}")
            print(f"  Avg |tilt| over history: {(th - 0.2).abs().mean().mean():.2%}")


if __name__ == "__main__":
    main()
