#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Network Momentum across asset classes (Pu, Roberts, Dong & Zohren 2023).

SOURCE:
  - Paper: Xingyue (Stacy) Pu, Stephen Roberts, Xiaowen Dong, Stefan
    Zohren, "Network Momentum across Asset Classes", working paper,
    Oxford-Man Institute of Quantitative Finance, Aug 2023.
    URL: https://arxiv.org/abs/2308.11294 (open access; full text read
    via the arXiv HTML version).
  - Replication status: LABELED RECONSTRUCTION (simplified graph
    learning). The paper's pipeline is: (1) 8 individual momentum
    features per asset (5 volatility-scaled returns over 1/21/63/126/252
    days + 3 Baz et al. normalized MACD signals over (8,24)/(16,48)/
    (32,96) days, winsorized at 5 EWM s.d., half-life 252); (2) a
    convex smooth-graph-learning problem (Kalofolias/Dong et al.) that
    learns a sparse non-negative symmetric adjacency from stacked
    momentum features over lookbacks {252,...,1260} days, ensembled and
    D^{-1/2}AD^{-1/2}-normalized, re-learned daily; (3) network momentum
    features u~_i,t = sum_j A~_ij,t u_j,t; (4) pooled cross-sectional OLS
    y_i,t = u~_i,t'β + b (retrained every 5 years on expanding data)
    targeting the next-day volatility-scaled return; (5) long/short
    x_i,t = sign(y_i,t) with per-asset vol scaling to a 15% portfolio
    vol target. Paper result: GMOM Sharpe 1.51 / 22% annualized (scaled
    to 15% vol), 2000-2022 OOS on 64 continuous futures; raw-signal
    Sharpe 1.36 vs 0.94 for the own-momentum OLS baseline (LinReg).
  - What we implement faithfully: the 8 momentum features with the
    paper's exact definitions (EWM-60d vol, MACD normalization windows,
    5-s.d. half-life-252 winsorization); network propagation
    u~ = A~u with symmetric-normalized adjacency; pooled OLS on network
    features targeting next-period vol-scaled return; x = sign(y) with
    inverse-vol position sizing.
  - Our deviations / simplifications (all documented, all causal):
    (a) GRAPH LEARNING: the paper's convex graph-learning optimization
        (MOSEK/CVXPY, daily, 5-lookback ensemble) is replaced by a
        cross-asset LEAD-LAG CORRELATION network on trailing momentum
        ranks, refreshed ANNUALLY: at each year-end, for each pair
        (i,j), A_ij = max(0, mean(corr(rank_i[t-1], rank_j[t]),
        corr(rank_j[t-1], rank_i[t]))) over the trailing 252 trading
        days (rank = cross-sectional rank of the composite 8-feature
        momentum); top-5 neighbors per asset kept, symmetrized, then
        D^{-1/2}AD^{-1/2}-normalized like the paper. Assets with <200
        valid observations in the window are isolated (no edges).
    (b) UNIVERSE: 17 liquid ETFs in 4 classes (equities SPY/QQQ/IWM/EFA/
        EEM; rates TLT/IEF/SHY/LQD/HYG/TIP; commodities GLD/DBC/USO; FX
        UUP/FXE/FXY) instead of 64 continuous futures. First OOS
        2012-01 (limited by HYG/UUP/FXY inceptions + feature warmup +
        36-month OLS training).
    (c) REBALANCE: month-end signals held for the following month
        (library Convention A) instead of daily trading.
    (d) OLS refit ANNUALLY (expanding, >=36 months) instead of every 5
        years; target is the next-MONTH vol-scaled return
        (r_{t->t+1m} / (sigma_t*sqrt(21))).
    (e) POSITION SIZING: gross exposure normalized to 1.0
        (w_i = x_i/sigma_i / sum_j(1/sigma_j)) instead of the paper's
        (1/N)*x_i*(0.15/sigma_i), so the book is comparable with other
        library long/short strategies; the inverse-vol tilt is kept.
    (f) No portfolio-level 15% vol rescaling and no transaction costs
        (repo convention: gross).
    (g) OLS TRAINING PROPAGATION (fixed Nov 17, 2026): each training
        month's features are propagated with the graph in effect at
        that month (the year-end graph then in force); training rows
        whose in-effect graph does not exist yet are skipped. Before
        the fix, every historical training month was propagated with
        the refit year's year-end graph — a future-graph lookahead in
        coefficient estimation that contradicted the "all causal"
        claim above (the out-of-sample signal path was already
        causal). Results changed; see Validation.
  - Validation: run `python3 strategy_networkmom.py`; per-mode CSV at
    data/networkmom_validation_*.csv (gitignored, regenerable).
    Measured 2011-12 -> 2026-10 (monthly, __main__ path): networkmom
    1.82% CAGR / 0.52 Sharpe / -12.31% MaxDD vs ownmom 1.18% / 0.37 /
    -11.48% (after the Nov 17, 2026 causal-propagation fix (g);
    pre-fix networkmom measured 1.52% / 0.48 / -7.31% on the same
    path; ownmom is unaffected by the fix and identical pre/post).
    The paper's 1.51 vs 1.13 Sharpe gap does NOT reproduce on this
    universe/period - documented negative (see WHEN IT DOESN'T).

ALGORITHM INTUITION:
  Momentum spills over: an asset's trend predicts not only its own next
  move but also the next moves of assets whose momentum co-moves with a
  lag (supply chains, shared risk factors, cross-asset risk appetite).
  The paper learns this spillover network from price data alone via
  graph learning; we approximate it with lead-lag correlations of
  momentum ranks - assets whose relative momentum leadership yesterday
  predicts another's leadership today get an edge. Each asset's signal
  then blends its own 8 momentum features with its neighbors'
  (edge-weighted), and a pooled OLS maps the 8 network features to a
  next-month vol-scaled return forecast. Positions are the sign of the
  forecast, sized by inverse volatility. The ownmom baseline runs the
  identical pipeline on un-propagated (own) features, isolating the
  value added by the network.

WHEN IT WORKS:
  In the paper, persistent multi-asset trends with stable cross-asset
  leadership (e.g. 2008 crisis, 2020-2022 inflation regime): GMOM's
  Sharpe 1.51 vs 0.94-1.13 for individual-momentum baselines, with
  smaller MaxDD and shorter drawdown duration. The network helps most
  when inter-class edges (equity <-> bond, commodity -> equity) carry
  the spillover. [paper claims - NOT reproduced here; see below]

WHEN IT DOESN'T (observed):
  Our reconstruction earns ~zero on the 17-ETF universe, 2012-2026:
  networkmom 1.82% CAGR / 0.52 Sharpe / -12.31% MaxDD vs ownmom 1.18% /
  0.37 / -11.48% - the network adds little over the own-momentum
  baseline (a modest Sharpe gap bought with a deeper drawdown), and a
  daily-frequency diagnostic on the pre-fix build was outright
  negative (networkmom -0.70 / ownmom -0.30 Sharpe). The 2021 monthly
  information coefficient averaged -0.016 on the pre-fix build: the
  lead-lag rank graph carries no demonstrated predictive power here.
  Likely causes: (1) 17 equity-beta-
  dominated ETFs vs the paper's 64 diverse futures - little genuine
  cross-asset spillover to learn; (2) 2012-2026 is a secular bull market
  with few of the crisis regimes where the paper's edge concentrates;
  (3) our lead-lag correlation proxy is far cruder than the paper's
  smooth-graph-learning optimization. A naive 12m time-series momentum
  on the same universe earns 0.41 Sharpe, so momentum itself is not
  dead here - the 8-feature OLS + crude graph is. Keep as a documented
  negative; do NOT present as a working strategy. [observed]

PAPER-UNIQUE ITEMS:
  - Momentum SPILLOVER as a network: edges = learned similarity of
    momentum features (here: lead-lag rank correlation), not price
    correlation or fundamental ties.
  - Eight risk-adjusted momentum features (vol-scaled returns at 5
    horizons + 3 normalized MACDs), winsorized, propagated through the
    graph before any regression - the paper's advance over model-free
    "average neighbors' past returns" network momentum.
  - Pooled cross-sectional OLS on network features lets the regression
    discover reversals (negative short-horizon coefficients) instead of
    assuming momentum at every horizon.
  - Symmetric non-negative adjacency with D^{-1/2}AD^{-1/2}
    normalization so highly-connected assets don't dominate.

DRAWDOWN ANATOMY (observed; re-measured Nov 17, 2026 on the
  causal-propagation-fixed build — the pre-fix curve's MaxDD was
  -7.31% over a different episode shape):
  Monthly 2011-12-30 -> 2026-10-12, networkmom mode (1.82% CAGR /
  0.52 Sharpe). Drawdowns are shallow because the book is return-free,
  not because it hedges well:
  1. 2021-07-30 -> 2022-09-30 (-12.31%, MaxDD) -> recovered 2025-06-30.
     The 2022 bear market: the long-biased book (pooled OLS intercept
     captures the bull-market drift) bled as equity trends broke; the
     network's short signals did not compensate.
  2. 2014-06-30 -> 2016-01-29 (-4.55%) -> recovered 2016-06-30. A
     grinding underwater period in a directionless market - the
     network flips positions on noise (107% annualized turnover
     post-fix; 324% pre-fix) with no compensating edge.
  3. 2020-01-31 -> 2020-03-31 (-3.39%) -> recovered 2020-07-31. COVID
     whipsaw: monthly signals could not react to the vertical crash
     and snapback.
  Lesson: without a real spillover edge, the machinery (graph +
  OLS + sign) is an expensive way to hold a noisy, turnover-heavy
  near-market-neutral book. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "networkmom";
    parent batches this file - do not edit here)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/networkmom_validation_*.csv (written by
    __main__; gitignored, regenerate with `python3 strategy_networkmom.py`)
  - Inputs cache: data/networkmom_inputs.csv (via
    data/pull_networkmom.py, registered in data/ensure_cache.py)
  - Plots: plots/ (dashboard PNGs named by strategy)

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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBC",
        "EEM",
        "EFA",
        "FXE",
        "FXY",
        "GLD",
        "HYG",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SHY",
        "SPY",
        "TIP",
        "TLT",
        "USO",
        "UUP",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["networkmom_inputs.csv", "networkmom_validation_20261013.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ---- Paper feature parameters ----
RET_DELTAS = (1, 21, 63, 126, 252)  # vol-scaled return horizons (days)
VOL_SPAN = 60  # EWM vol span (days)
MACD_PAIRS = ((8, 24), (16, 48), (32, 96))
MACD_PSTD_WIN = 63  # trailing price-std window (days)
MACD_NSTD_WIN = 252  # trailing MACD_norm-std window (days)
WINSOR_HALFLIFE = 252  # winsorization EWM half-life (days)
WINSOR_NSD = 5.0
# ---- Reconstruction parameters ----
GRAPH_LOOKBACK = 252  # trailing days for lead-lag network
GRAPH_MIN_OBS = 200
GRAPH_TOPK = 5  # neighbors kept per asset
OLS_MIN_MONTHS = 36  # min training months per refit
REFIT_START_YEAR = 2011  # first year-end refit

UNIVERSE = {
    "equities": ["SPY", "QQQ", "IWM", "EFA", "EEM"],
    "rates": ["TLT", "IEF", "SHY", "LQD", "HYG", "TIP"],
    "commodities": ["GLD", "DBC", "USO"],
    "fx": ["UUP", "FXE", "FXY"],
}
ASSETS = [t for grp in UNIVERSE.values() for t in grp]


def _load_inputs() -> pd.DataFrame:
    from data.ensure_cache import ensure_cache

    path = ensure_cache("networkmom_inputs.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True).astype(float)
    return px.sort_index()


def _momentum_features(px: pd.DataFrame) -> dict:
    """The paper's 8 individual momentum features (daily, winsorized).

    Returns dict feature_name -> DataFrame (days x assets).
    """
    rets = px.pct_change()
    vol = rets.ewm(span=VOL_SPAN, min_periods=VOL_SPAN).std()
    feats = {}
    for d in RET_DELTAS:
        f = px.pct_change(d) / (vol * np.sqrt(d))
        feats[f"ret{d}"] = f
    for S, L in MACD_PAIRS:
        mS = px.ewm(alpha=1.0 / S, min_periods=S).mean()
        mL = px.ewm(alpha=1.0 / L, min_periods=L).mean()
        macd = mS - mL
        macd_norm = macd / px.rolling(MACD_PSTD_WIN, min_periods=MACD_PSTD_WIN).std()
        y = macd_norm / macd_norm.rolling(MACD_NSTD_WIN, min_periods=MACD_NSTD_WIN).std()
        feats[f"macd{S}_{L}"] = y
    # Winsorize at +-5 EWM s.d. (half-life 252), per the paper.
    out = {}
    for name, f in feats.items():
        mu = f.ewm(halflife=WINSOR_HALFLIFE, min_periods=60).mean()
        sd = f.ewm(halflife=WINSOR_HALFLIFE, min_periods=60).std()
        out[name] = f.clip(mu - WINSOR_NSD * sd, mu + WINSOR_NSD * sd)
    return out


def _learn_graph(rank: pd.DataFrame) -> pd.DataFrame:
    """Lead-lag correlation network on trailing momentum ranks.

    rank: DataFrame (days x assets) of cross-sectional momentum ranks.
    Edge i->j strength = max(0, mean lead-lag corr both directions);
    top-GRAPH_TOPK neighbors kept per asset, symmetrized, then
    D^{-1/2} A D^{-1/2} normalized (paper eq. 6).
    """
    assets = list(rank.columns)
    n = len(assets)
    R = rank.values
    A = np.zeros((n, n))
    ok_counts = np.isfinite(R).sum(axis=0)
    for i in range(n):
        if ok_counts[i] < GRAPH_MIN_OBS:
            continue
        for j in range(i + 1, n):
            if ok_counts[j] < GRAPH_MIN_OBS:
                continue
            ri, rj = R[:, i], R[:, j]
            m = np.isfinite(ri) & np.isfinite(rj)
            if m.sum() < GRAPH_MIN_OBS:
                continue
            ri, rj = ri[m], rj[m]
            # lead-lag both directions (1-day lag)
            c1 = np.corrcoef(ri[:-1], rj[1:])[0, 1]
            c2 = np.corrcoef(rj[:-1], ri[1:])[0, 1]
            if not (np.isfinite(c1) and np.isfinite(c2)):
                continue
            w = max(0.0, 0.5 * (c1 + c2))
            A[i, j] = w
            A[j, i] = w
    # Sparsify: top-K neighbors per asset (no self-edges).
    np.fill_diagonal(A, 0.0)
    for i in range(n):
        row = A[i]
        if (row > 0).sum() > GRAPH_TOPK:
            thr = np.sort(row)[-GRAPH_TOPK]
            row[row < thr] = 0.0
    A = np.maximum(A, A.T)  # symmetrize
    d = A.sum(axis=1)
    dinv = np.where(d > 0, 1.0 / np.sqrt(d), 0.0)
    An = (A * dinv[:, None]) * dinv[None, :]
    return pd.DataFrame(An, index=assets, columns=assets)


NETWORKMOM_MODE_REGISTRY = {
    "networkmom": {
        "tickers": {"universe": ASSETS},
        "label": "Network momentum (lead-lag rank graph + OLS)",
        "citation": (
            "Pu, Roberts, Dong & Zohren (2023), arXiv:2308.11294. "
            "Labeled reconstruction: lead-lag correlation graph "
            "(annual refresh) replaces the paper's convex graph "
            "learning; 17-ETF proxy universe; monthly rebalance."
        ),
    },
    "ownmom": {
        "tickers": {"universe": ASSETS},
        "label": "Own-momentum OLS baseline (paper's LinReg analog)",
        "citation": (
            "Same pipeline with identity graph (no propagation); the paper's LinReg individual-momentum benchmark."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NetworkMomentum": ["networkmom", "ownmom"]}


class NetworkMomentum(Algo):
    """Network momentum on a lead-lag momentum-rank graph (monthly)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "NetworkMomentum":
        key = mode.lower()
        if key not in NETWORKMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown NetworkMomentum mode: {key}")
        cfg = NETWORKMOM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return NetworkMomentum(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="networkmom", **kwargs):
        super().__init__(min_history_months=54, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.universe = list(self.tickers["universe"])
        self.investable = list(self.universe)

    # ---------------- pipeline ----------------
    def _month_ends(self, idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
        # Actual last trading day of each month (not calendar month-end,
        # which can fall on a weekend and miss the price panel).
        s = pd.Series(idx, index=idx)
        return pd.DatetimeIndex(s.groupby(pd.Grouper(freq="ME")).max().values)

    def _propagate(self, Ud: np.ndarray, A: np.ndarray) -> np.ndarray:
        """Network propagation Ud (n_assets x 8) via adjacency A.

        Rows whose own features are NaN, or that have a NaN neighbor
        with positive edge weight, come back all-NaN (skipped downstream).
        For kept rows the propagation is exact: invalid neighbors can
        only carry zero-weight edges by construction.
        """
        valid = np.isfinite(Ud).all(axis=1)
        bad = (A > 0) @ (~valid).astype(float) > 0
        ok = valid & ~bad
        Uf = np.where(valid[:, None], Ud, 0.0)
        out = np.full_like(Ud, np.nan)
        out[ok] = (A @ Uf)[ok]
        return out

    def _compute_monthly_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        px = px[self.universe]
        assets = [a for a in self.universe if a in px.columns]
        ai = {a: i for i, a in enumerate(assets)}
        len(assets)
        feats = _momentum_features(px)
        names = list(feats.keys())
        days = px.index
        # 3-D feature cube: (day x asset x 8).
        Uarr = np.stack([np.stack([feats[k][a].values for a in assets], axis=1) for k in names], axis=-1)
        comp = np.nanmean(Uarr, axis=-1)  # (day x asset); NaN-aware
        # Cross-sectional ranks per day (for the graph).
        order = np.argsort(np.argsort(comp, axis=1), axis=1)
        cnt = np.isfinite(comp).sum(axis=1, keepdims=True)
        rank = np.where(np.isfinite(comp), (order + 1) / cnt, np.nan)

        rets = px[assets].pct_change().values
        vol = pd.DataFrame(rets, index=days).ewm(span=VOL_SPAN, min_periods=VOL_SPAN).std().values
        month_ends = self._month_ends(days)
        me_pos = np.array([days.get_loc(t) for t in month_ends])

        # Graphs learned at EVERY year-end (the training fix below needs
        # the graph that was in effect at each historical training month,
        # not just refit years >= REFIT_START_YEAR). Windows are identical
        # to before for every year.
        rank_df = pd.DataFrame(rank, index=days, columns=assets)
        graphs = {}
        for y in range(days[0].year, days[-1].year + 1):
            ye = pd.Timestamp(f"{y}-12-31")
            d0 = ye - pd.offsets.BDay(GRAPH_LOOKBACK * 2)
            rwin = rank_df.loc[d0:ye].tail(GRAPH_LOOKBACK)
            graphs[y] = _learn_graph(rwin).values

        # Annual OLS refits at year-ends >= REFIT_START_YEAR.
        betas = {}
        for y in range(REFIT_START_YEAR, days[-1].year + 1):
            # Pooled OLS training: month-ends up to Nov of year y.
            t1 = pd.Timestamp(f"{y}-11-30")
            tr = me_pos[month_ends <= t1]
            tr_dates = month_ends[month_ends <= t1]
            Xrows, yrows = [], []
            for (p0, p1), t0 in zip(zip(tr[:-1], tr[1:], strict=True), tr_dates[:-1], strict=True):
                Ud = Uarr[p0]
                if self.mode == "networkmom":
                    # CAUSAL PROPAGATION (fixed Nov 17, 2026): propagate
                    # this training month's features with the graph in
                    # effect at that month — the same graph the signal
                    # path would have used (year-end graph of year yy_p).
                    # Before the fix, ALL historical training months were
                    # propagated with the refit year's graph (learned from
                    # data through Dec y) — a future-graph lookahead in
                    # coefficient estimation. Rows whose in-effect graph
                    # does not exist or has no edges are skipped: their
                    # network features cannot be formed causally.
                    yy_p = t0.year if t0.month == 12 else t0.year - 1
                    A_p = graphs.get(yy_p)
                    if A_p is None or not (A_p > 0).any():
                        continue
                    Ud = self._propagate(Ud, A_p)
                ok = np.isfinite(Ud).all(axis=1)
                if not ok.any():
                    continue
                r_next = px[assets].values[p1] / px[assets].values[p0] - 1.0
                s = vol[p0]
                tgt_ok = ok & np.isfinite(r_next) & np.isfinite(s) & (s > 0)
                if not tgt_ok.any():
                    continue
                Xrows.append(Ud[tgt_ok])
                yrows.append(r_next[tgt_ok] / (s[tgt_ok] * np.sqrt(21)))
            if Xrows:
                Xd = np.vstack(Xrows)
                yd = np.concatenate(yrows)
                if len(yd) >= OLS_MIN_MONTHS * 5:
                    Xd1 = np.column_stack([Xd, np.ones(len(Xd))])
                    beta, *_ = np.linalg.lstsq(Xd1, yd, rcond=None)
                    betas[y] = beta  # 8 coefs + intercept
                    continue
            betas[y] = None

        # Month-end signals: graph+beta from the latest completed year-end.
        B = pd.DataFrame(0.0, index=month_ends, columns=assets)
        for t, p0 in zip(month_ends, me_pos, strict=False):
            yy = t.year if t.month == 12 else t.year - 1
            if yy not in betas or betas[yy] is None:
                continue
            beta = betas[yy]
            Ud = Uarr[p0]
            if self.mode == "networkmom":
                Ud = self._propagate(Ud, graphs[yy])
            ok = np.isfinite(Ud).all(axis=1)
            if not ok.any():
                continue
            yhat = Ud[ok] @ beta[:8] + beta[8]
            x = np.sign(yhat)
            nz = x != 0
            if not nz.any():
                continue
            ivol = 1.0 / (vol[p0][ok][nz] * np.sqrt(252))  # 1/ann vol
            if not np.all(np.isfinite(ivol)) or ivol.sum() <= 0:
                continue
            w = x[nz] * ivol / ivol.sum()
            cols = [ai[a] for a in np.array(assets)[ok][nz]]
            B.iloc[B.index.get_loc(t), cols] = w
        B = B.loc[(B.abs().sum(axis=1) > 1e-12)]
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else _load_inputs()
        Bm = self._compute_monthly_weights(px)
        if len(Bm) == 0:
            raise RuntimeError("NetworkMomentum: no valid weights.")
        me = self._month_ends(px.index)
        Pm = px[self.investable].loc[me]
        Xm = Pm.pct_change(fill_method=None).add(1.0).fillna(1.0)
        Xm = Xm.loc[Bm.index]
        res = AlgoResult(Xm, Bm[self.investable], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in NETWORKMOM_MODE_REGISTRY:
        algo = NetworkMomentum.from_registry(mode)
        res = algo.run(None)
        B = res.B
        X = res.X
        # Runner convention: B[t] decided at month-end t -> next month.
        rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        first = rets.index[0]
        rets = rets.loc[first:]
        eq = (1 + rets).cumprod()
        st = compute_stats(eq)
        turn = (B.diff().abs().sum(axis=1) / 2).mean() * 12
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "CAGR": round(float(st["CAGR"]), 4),
                "Sharpe": round(float(st["Sharpe"]), 3),
                "MaxDD": round(float(st["MaxDD"]), 4),
                "ann_turnover": round(float(turn), 3),
            }
        )
        print(
            f"{mode:12s} {eq.index[0].date()}->{eq.index[-1].date()} "
            f"CAGR {st['CAGR']:.2%} Sharpe {st['Sharpe']:.2f} "
            f"MaxDD {st['MaxDD']:.2%} turn {turn:.0%}",
            flush=True,
        )
    out = pd.DataFrame(rows)
    path = os.path.join(DATA, "networkmom_validation_20261013.csv")
    out.to_csv(path, index=False)
    print("wrote", path)


if __name__ == "__main__":
    main()
