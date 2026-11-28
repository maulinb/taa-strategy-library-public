#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Goveas, Sahu & Tiwari (2026), "Limitations of Topological
    Signals in Mega-Cap Momentum Markets: An Iterative Network Analysis of
    Sector Rotation" (submitted to Physica A)
  - URL: https://github.com/saint-broseph/sector-rotation-via-graph-centrality (verified live; code public)
  - Status: fully specified + public code (construction below mirrors the
    authors' graph_builder.py/backtester.py)
  - What we implemented: 11 GICS SPDR ETFs; 60-day rolling Pearson
    correlation of LOG returns -> adjacency (1+rho)/2, zero diagonal ->
    Maximum Spanning Tree via Kruskal -> weighted eigenvector centrality
    (power iteration, 1000 iters) -> long top-2 equal-weight, monthly.
    Modes: graph_centrality (paper rule), graph_flightsafety (XLU/XLP in
    top-2 -> 100% cash), graph_price_momentum (paper's 60-trading-day
    momentum baseline, top-2 equal-weight monthly).
  - Our deviations: 2bps on turnover (paper: gross of costs, ~10-15bps
    round-trip noted); cash = synthetic zero-return series (paper used
    literal 0.0 monthly cash return); eligibility rule for XLC/XLRE
    pre-inception (documented below); window extended past 2023.
  - Dual cash (Nov 20, 2026): the three `*_bil` modes keep the same
    rules with cash in BIL, earning the 3-month T-bill rate per the
    library cash principle; the three paper modes keep the synthetic
    zero-return cash bit-identical. BIL starts 2007-05-30; the runner
    window starts 2018-06-29 (XLC binds), so no truncation.
  - Validation (2026-10-11, monthly signals; baseline mode gross like the
    paper, centrality modes net of 2bps; full-window figures re-run
    2026-11-15, data to 2026-11-10); paper window 2015-2023 gross:
      graph_centrality:     full 11.61%/0.56/-49.47%; 2015-23 13.74%/0.69/-35.38%
                            vs claimed 10.35%/0.45/-30.59%
      graph_flightsafety:   full 10.82%/0.55/-50.12%; 2015-23 13.57%/0.79/-27.01%
                            vs claimed 10.31%/0.45/-30.59%
      graph_price_momentum: full  9.30%/0.48/-51.62%; 2015-23 13.18%/0.68/-33.10%
                            vs claimed 11.81%/0.57/-21.08%
    Forensic note (2026-10-11): the authors' repo (backtester.py) was diffed
    line by line. Baseline lookback is 60 trading days (rolling sum of daily
    log returns), NOT 12 months - the figure caption is wrong, the code is
    authoritative; fixed 2026-10-11 (was 252d). Signal and month-by-month
    holdings verified IDENTICAL to the authors' code. The MaxDD gap is a
    MEASUREMENT artifact, not a strategy bug: the paper computes MaxDD on
    month-end-sampled equity, which misses the Mar-23-2020 intra-month
    trough; our month-end-sampled baseline MaxDD is -18.38% (vs paper
    -21.08%, residual = their (1+logret) monthly-compounding quirk, which
    slightly deepens their monthly figures). Their exact code re-run on our
    panel reproduces 11.97%/0.60/-21.08% - the paper's numbers are
    reproducible from their code, not misreported. Our daily-sampled MaxDDs
    (-33.10% baseline, -35.38% centrality) are the more honest risk figures.

Goveas-Sahu-Tiwari Sector Rotation via Graph Centrality (2026)
==============================================================
Hypothesis: "topology precedes price" - before a sector breaks out it
becomes structurally critical in the market's correlation web.

Paper construction (from the public repo, mirrored here):
  - Returns: continuous log returns r = ln(P_t/P_{t-1}), 60 trading days.
  - corr_matrix = 60-day Pearson correlation; adjacency = (1+corr)/2
    (affine map [-1,1]->[0,1], Perron-Frobenius); diagonal zeroed.
  - G_mst = maximum spanning tree (Kruskal) on that weighted graph.
  - centrality = eigenvector_centrality(G_mst, weight='weight') via power
    iteration (networkx normalizes by max; ranking identical to ours).
  - Monthly: long top-2 sectors by centrality, equal weight.
  - Regime switch: XLU or XLP in top-2 -> 100% cash ("flight to safety").
  - Velocity variant (dCentrality) FAILED in the paper - not built.

Headline (2015-2023, gross): MST centrality 10.35% / 0.45 / -30.59% vs
price-momentum baseline 11.81% / 0.57 / -21.08% vs SPY 9.16% / 0.47 /
-25.56%. Authors' verdict: "topology = risk oracle, not alpha."

Modes:
  graph_centrality      - paper rule (MST eigenvector centrality, top-2)
  graph_flightsafety    - + regime switch: XLU/XLP in top-2 -> 100% cash
  graph_price_momentum  - paper's baseline: top-2 by 60-trading-day
                          momentum (the "12-month" figure caption is
                          wrong; the authors' code uses lookback=60),
                          equal-weight, monthly, gross
  *_bil (Nov 20, 2026)  - same three rules, cash in BIL earning the
                          3-month T-bill rate (library cash principle)

ALGORITHM INTUITION:
  Correlation structure encodes where institutional capital is
  concentrated: a sector that correlates with everything (high
  eigenvector centrality on the market's backbone tree) is the node
  through which market-wide flows pass. The MST filter strips the
  "hairball" of spurious high correlations so centrality measures
  structural importance, not just beta. The bet is that structural
  importance leads price leadership by weeks.

WHEN IT WORKS / WHEN IT DOESN'T:
  Per the authors: works as a RISK ORACLE - it "reliably detects
  systemic stress and flight-to-safety rotations" (XLE's structural rise
  before the 2022 inflation shock; defensive cluster spike Mar 2020).
  Doesn't work as standalone alpha in mega-cap-dominated,
  liquidity-driven regimes (2019-2023): momentum "hugs" the dominant
  constituent (XLK/Mag-7) while topology correctly-but-early rotates
  away; the flight-to-safety switch dodges crashes but suffers severe
  cash drag in stimulus bull markets (2020-21). Correlation->1 in
  crashes makes every node look central.

PAPER-UNIQUE ITEMS:
  Mirrored from the authors' code (see SOURCE): log returns; 60-trading-
  day Pearson correlation; adjacency (1+rho)/2 with zeroed diagonal;
  Kruskal MAXIMUM spanning tree (edges added in descending weight
  order, union-find, N-1 edges); weighted eigenvector centrality by
  power iteration (tol 1e-8, max 1000 iters; ranking = paper's
  networkx-normalized version); top-2 equal-weight monthly.
  Baseline mode = the paper's run_momentum_baseline (backtester.py):
  top-2 by 60-trading-day rolling SUM of daily log returns
  (lookback=60 in the code - the "12-month" figure caption is wrong;
  code is authoritative), equal-weight, month-end signal held for the
  next calendar month. Costs: baseline mode is gross (cost_bps=0.0) to
  match the paper; centrality modes carry our 2bps deviation.
  OUR deviations: 2bps turnover cost (paper gross); synthetic zero-
  return cash leg (paper: literal 0.0); eligibility [SPEC]: a sector is
  usable at a month-end only with >=60 valid log-returns in the window
  (>=252 valid closes for the momentum mode) - so XLC (from Jun 2018)
  and XLRE (from Oct 2015) join when their history allows, never
  backfilled; no pre-history weights. Window runs to Oct 2026; the
  paper's 2015-2023 sub-window is reported separately for comparison.

DRAWDOWN ANATOMY:
  [Paper, 2015-2023, gross: MST centrality MaxDD -30.59% vs SPY -25.56%.
  Mechanism per authors: "still suffers drawdowns when the whole network
  falls together" - in Mar 2020 and 2022, correlation->1 and the
  top-centrality sectors fall with the market; centrality identifies the
  stress but the long-only portfolio cannot escape it except via the
  flight-to-safety switch.
  Observed 2026-10-11 validation (1999-01-04 -> 2026-10-09, 2bps):
  - graph_centrality: May 2008 -> Mar 2009, -49.47%, rec Apr 2010.
    Held XLY/XLK/XLI (35/23/20%). GFC: correlation->1, the most central
    nodes were cyclicals that fell with the market. Paper window missed
    2008 entirely - the -30.59% claim flatters the strategy.
  - graph_centrality: Feb 2020 -> Mar 2020, -35.38%, rec Aug 2020
    (paper-window worst). Held XLF/XLP/XLK. COVID crash: network
    tightened, centrality offered no escape for a long-only book.
  - graph_flightsafety: May 2008 -> Mar 2009, -50.12%, rec Apr 2011 -
    SLOWER recovery than plain centrality (cash drag). The switch fired
    late/partially (9% cash during episode) then sat out the rebound.
    Authors' own finding: "being right about risk doesn't help when
    liquidity overrides" - confirmed.
  - graph_price_momentum: Oct 2007 -> Mar 2009, -51.62%, rec Mar 2012.
    Held defensives+energy into the GFC on 60-day momentum, then whipsawed
    in the 2009 rebound (slowest recovery of the three modes). Paper-window
    MaxDD -33.10% (daily-sampled) vs paper's -21.08% (month-end-sampled):
    RESOLVED 2026-10-11 as measurement artifact - the paper's monthly
    sampling misses the Mar-23-2020 intra-month trough (daily peak
    2020-02-19 -> trough 2020-03-23); our month-end-sampled MaxDD is
    -18.38%, and the authors' exact code re-run on our panel reproduces
    11.97%/0.60/-21.08%. Not a strategy bug; our daily figures are the
    more honest risk read.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search graph)
  - Strategy-specific validation: data/graph_validation_20261115.csv
    (full window + 2015-2023 sub-window vs paper claims, incl.
    month-end-sampled MaxDD for apples-to-apples comparison with the
    paper's monthly metrics)
  - Inputs: data/sector_etf_prices_11.parquet (11 XL* daily closes)
  - Plots: data/plots/ (dashboard PNGs named by strategy)
  - Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-20 panel —
    the live panel had refreshed past Nov 10 by this strategy's turn;
    6 ran, 0 omitted): the three paper modes are bit-identical to the
    pre-change trial (graph_centrality 17.29%/0.84/-35.37%,
    graph_flightsafety 18.28%/1.01/-26.32%, graph_price_momentum
    11.64%/0.57/-33.10%, 2018-06-29 -> 2026-11-20); the three *_bil
    modes: graph_centrality_bil 17.35%/0.84/-35.37% (+0.06pp),
    graph_flightsafety_bil 18.46%/1.02/-26.32% (+0.18pp),
    graph_price_momentum_bil 11.70%/0.57/-33.10% (+0.06pp). Cash is
    rare here — the book is ~97% invested except the Jul-Sep 2018
    warmup (63 days with no 60-day window yet) and the flightsafety
    triggers (276 days, 13.1% mean BIL weight) — so the deltas land
    near the "10bps" expectation. Full record in the dual-cash file
    (~/workspace/goals/shared-github-strategy-repo/hidden_files/
    cash_dual_modes_2026-11-20.md)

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

import matplotlib

matplotlib.use("Agg")  # headless: never block on plt.show()
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from taa_common.loaders import read_panel_parquet

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "SPY",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
        "BIL",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [".csv"],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")

CORR_LB = 60  # rolling correlation window (trading days)
MOM_LB = 60  # price-momentum baseline lookback (trading days) -
# the paper's backtester.py uses lookback=60 (rolling
# sum of daily log returns), NOT 12 months despite the
# figure caption. Code is authoritative.
TOP_N = 2  # long top-N
COST_BPS = 0.0002  # 2bps on turnover for centrality modes (paper: gross)
EC_MAXITER = 1000
EC_TOL = 1e-8

SECTOR_ROLES = [
    "materials",
    "comm",
    "energy",
    "financials",
    "industrials",
    "tech",
    "staples",
    "utilities",
    "healthcare",
    "discretionary",
    "realestate",
]
DEFENSIVE_ROLES = ["utilities", "staples"]  # flight-to-safety triggers
CASH_ROLE = "cash"


# ============================================================
# DATA LOADERS
# ============================================================
def load_sector_panel():
    return read_panel_parquet(PANEL_11)


# ============================================================
# GRAPH MACHINERY (mirrors the paper's graph_builder.py)
# ============================================================
def _kruskal_max_st(corr: pd.DataFrame):
    """Maximum spanning tree (Kruskal) on adjacency (1+rho)/2.

    Returns (A, nodes): weighted symmetric adjacency of the MST.
    """
    nodes = list(corr.columns)
    n = len(nodes)
    adj = (1.0 + corr.values) / 2.0
    np.fill_diagonal(adj, 0.0)
    edges = [(adj[i, j], i, j) for i in range(n) for j in range(i + 1, n)]
    edges.sort(key=lambda e: -e[0])
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    A = np.zeros((n, n))
    for w, i, j in edges:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj
            A[i, j] = A[j, i] = w
    return A, nodes


def _eigenvector_centrality(A: np.ndarray) -> np.ndarray:
    """Principal eigenvector of nonneg symmetric A (power iteration)."""
    n = A.shape[0]
    x = np.full(n, 1.0 / n)
    for _ in range(EC_MAXITER):
        y = A @ x
        nrm = float(np.linalg.norm(y))
        if nrm == 0:
            break
        y = y / nrm
        if float(np.linalg.norm(y - x)) < EC_TOL:
            x = y
            break
        x = y
    return np.abs(x)


def _top2_centrality(logrets_window: pd.DataFrame):
    """Top-2 tickers by MST eigenvector centrality (eligible cols only)."""
    cols = [c for c in logrets_window.columns if logrets_window[c].notna().sum() >= CORR_LB]
    if len(cols) < 2:
        return []
    corr = logrets_window[cols].corr()
    A, nodes = _kruskal_max_st(corr)
    ec = _eigenvector_centrality(A)
    order = np.argsort(-ec)
    return [nodes[i] for i in order[:TOP_N]]


# ============================================================
# SIGNAL BUILDERS (month-end target weights)
# ============================================================
def build_monthly_targets(px: pd.DataFrame, tickers: dict, mode: str):
    """Month-end target weights for the three modes."""
    # _bil twins (Nov 20, 2026) share their paper twin's rule; the cash
    # leg differs (BIL vs synthetic zero), not the signal. Normalize
    # here so the dispatch below works for both suffixes.
    base_mode = mode[:-4] if mode.endswith("_bil") else mode
    sectors = [tickers[r] for r in SECTOR_ROLES]
    cash = tickers[CASH_ROLE]
    px = px[sectors]
    logrets = np.log(px / px.shift(1))
    # Paper's baseline: rolling 60-trading-day SUM of daily log returns
    # (backtester.py run_momentum_baseline(lookback=60)); default
    # min_periods=60, so a sector needs 60 valid log-returns to be eligible -
    # exactly the paper's behavior for XLC/XLRE pre-inception.
    mom60 = logrets.rolling(MOM_LB).sum()
    # Month-ends below are actual last trading days. The paper's
    # resample('ME').last() takes the last daily rolling-sum value in the
    # calendar month, i.e. the value at the last trading day - identical
    # to mom60.loc[dt] in the loop.

    # month-ends = actual last trading days (resample("ME") labels bins with
    # calendar month-ends, which need not be trading days)
    me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
    cols = sectors + [cash]
    Bm = pd.DataFrame(0.0, index=me, columns=cols)
    diag_rows = []
    for dt in me:
        win = logrets.loc[:dt].tail(CORR_LB)
        if base_mode == "graph_price_momentum":
            # Paper: month-end value of the 60-day rolling log-return sum
            # (their resample('ME').last()); dropna() enforces the 60-valid-
            # observation eligibility, mirroring their rolling().sum().
            m = mom60.loc[dt].dropna()
            picks = m.nlargest(TOP_N).index.tolist() if len(m) >= 2 else []
        else:
            picks = _top2_centrality(win)
        row = pd.Series(0.0, index=cols)
        trig = False
        if base_mode == "graph_flightsafety" and picks:
            defensive = {tickers[r] for r in DEFENSIVE_ROLES}
            if any(p in defensive for p in picks):
                trig = True
        if trig or not picks:
            row[cash] = 1.0
        else:
            for p in picks:
                row[p] = 1.0 / len(picks)
        Bm.loc[dt] = row
        diag_rows.append((dt, ",".join(picks), trig))
    Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]
    diag = pd.DataFrame(diag_rows, columns=["date", "top2", "cash_trigger"]).set_index("date").loc[Bm.index]
    return Bm, px, diag


# Per-algorithm ticker roles - the single place to update tickers.
# Algo logic reads ONLY self.config["tickers"]; no ticker literals in logic.
_TICKERS = {
    "materials": "XLB",
    "comm": "XLC",
    "energy": "XLE",
    "financials": "XLF",
    "industrials": "XLI",
    "tech": "XLK",
    "staples": "XLP",
    "utilities": "XLU",
    "healthcare": "XLV",
    "discretionary": "XLY",
    "realestate": "XLRE",
    "cash": "CASH_SYNTH",  # synthetic zero-return cash (paper used 0.0)
}

# BIL cash variant (Nov 20, 2026): same rules, cash earns the 3-month
# T-bill rate via the BIL fund (library cash principle). BIL starts
# 2007-05-30; the runner window starts 2018-06-29 (XLC binds), so no
# truncation. In the runner the BIL prices come from the panel; the
# standalone path (11-ETF parquet, no BIL) loads them from
# data/taa_prices.csv via ensure_cache — see _prepare.
_TICKERS_BIL = dict(_TICKERS, cash="BIL")

MODE_REGISTRY = {
    "graph_centrality": {
        "tickers": _TICKERS,
        "cost_bps": 0.0002,
        "label": ("MST eigenvector centrality, top-2 monthly (paper rule)"),
    },
    "graph_flightsafety": {
        "tickers": _TICKERS,
        "cost_bps": 0.0002,
        "label": ("+ flight-to-safety: XLU/XLP in top-2 -> 100% cash"),
    },
    "graph_price_momentum": {
        "tickers": _TICKERS,
        "cost_bps": 0.0,  # paper's baseline is gross of costs
        "label": ("Paper's baseline: top-2 by 60-day momentum, monthly, gross"),
    },
    # --- _bil twins (Nov 20, 2026): same rule, cash in BIL ---
    "graph_centrality_bil": {
        "tickers": _TICKERS_BIL,
        "cost_bps": 0.0002,
        "label": ("MST eigenvector centrality, top-2 monthly, BIL cash"),
    },
    "graph_flightsafety_bil": {
        "tickers": _TICKERS_BIL,
        "cost_bps": 0.0002,
        "label": ("+ flight-to-safety: XLU/XLP in top-2 -> 100% BIL cash"),
    },
    "graph_price_momentum_bil": {
        "tickers": _TICKERS_BIL,
        "cost_bps": 0.0,  # paper's baseline is gross of costs
        "label": ("Paper's baseline: top-2 by 60-day momentum, monthly, gross, BIL cash"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "GraphCentrality": [
        "graph_centrality",
        "graph_flightsafety",
        "graph_price_momentum",
        "graph_centrality_bil",
        "graph_flightsafety_bil",
        "graph_price_momentum_bil",
    ]
}


class GraphCentrality(Algo):
    """Goveas-Sahu-Tiwari (2026) graph-centrality sector rotation."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="graph_centrality", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown graph mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return GraphCentrality(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="graph_centrality", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._Bm = None
        self._px = None
        self._diag = None

    def _prepare(self, prices_daily=None):
        if self._Bm is not None:
            return
        t = self.config["tickers"]
        if prices_daily is not None:
            px = prices_daily
        else:
            px = load_sector_panel()
        Bm, pxs, diag = build_monthly_targets(px, t, self.mode)
        pall = pxs.copy()
        cash = t[CASH_ROLE]
        if cash in px.columns:
            # BIL cash mode in the runner: BIL prices ride in the panel
            # (DATA_SOURCES yahoo); reindex onto the sector panel.
            pall[cash] = px[cash].reindex(pall.index).ffill()
        elif cash == "CASH_SYNTH":
            pall[cash] = 1.0  # synthetic zero-return cash
        else:
            # Standalone fallback: the 11-ETF parquet carries no BIL.
            # Load BIL closes from the shared price panel (ensure_cache
            # builds it if missing; fails loudly if no builder exists).
            from data.ensure_cache import ensure_cache

            panel_path = ensure_cache("taa_prices.csv")
            bil = pd.read_csv(panel_path, index_col=0, parse_dates=True)["BIL"]
            pall[cash] = bil.reindex(pall.index).ffill()
        start = Bm.index[0]
        if cash != "CASH_SYNTH":
            # BIL cash: the track record starts when BIL exists
            # (2007-05-30); never let the cash leg silently earn 0%
            # before BIL's inception.
            first_bil = pall[cash].first_valid_index()
            if first_bil is None:
                raise ValueError("BIL cash mode: no BIL prices in panel")
            start = max(start, first_bil)
        self._px = pall.loc[start:].ffill()
        self._Bm = Bm
        self._diag = diag

    def compute_valid_start_date(self, prices_daily=None):
        self._prepare(prices_daily=prices_daily)
        return self._Bm.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        self._prepare(prices_daily=prices_daily)
        Bm, px = self._Bm, self._px
        cols = list(Bm.columns)
        px = px[cols]
        X_d = px.pct_change().add(1.0).fillna(1.0)
        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)[cols]
        B_exec = B_d.shift(1).fillna(0.0)
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        cost_bps = self.config.get("cost_bps", COST_BPS)
        port = (B_exec * (X_d - 1)).sum(axis=1) - turnover * cost_bps
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        res.diag_ = self._diag
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def _window_stats(port, start, end):
    from utils_plotting import compute_stats

    sub = port.loc[start:end].dropna()
    if len(sub) < 2:
        return None
    eq = (1 + sub).cumprod()
    return compute_stats(eq)


def main():
    import yfinance as yf

    from utils_plotting import compute_stats, plot_standard_dashboard

    px = load_sector_panel()
    print(f"Sector panel: {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")

    spy = yf.download("SPY", start="1998-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(spy.columns, pd.MultiIndex):
        spy.columns = spy.columns.get_level_values(-1)
    spy = spy.ffill()
    if isinstance(spy, pd.DataFrame):
        spy = spy.iloc[:, 0]
    spy = spy[spy.index.dayofweek < 5]

    PAPER = {  # 2015-2023, gross (survey #27)
        "graph_centrality": (0.1035, 0.45, -0.3059),
        "graph_flightsafety": (0.1031, 0.45, -0.3059),
        "graph_price_momentum": (0.1181, 0.57, -0.2108),
    }

    rows = []
    for mode in MODE_REGISTRY:
        algo = GraphCentrality.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        port = res.port_rets_.loc[first:]
        to = res.turnover_.loc[first:]
        B = res.B.loc[first:]
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to_yr = to.sum() / (len(to) / 252.0)
        bench = (spy / spy.loc[eq.index[0] :].iloc[0]).reindex(eq.index).ffill()
        sub = _window_stats(port, "2015-01-01", "2023-12-31")
        # _bil twins share their paper twin's published figures.
        base_mode = mode[:-4] if mode.endswith("_bil") else mode
        pc, ps, pm = PAPER[base_mode]
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  OUR full  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
        if sub is not None:
            print(f"  OUR 15-23 CAGR {sub['CAGR']:.2%}  Sharpe {sub['Sharpe']:.2f}  MaxDD {sub['MaxDD']:.2%}")
        print(
            f"  CLAIMED (2015-2023 gross): {pc:.2%} / {ps:.2f} / {pm:.2%} "
            f"(note: ours net of 2bps; Sharpe conventions may differ)"
        )
        print(f"  turnover/yr {to_yr:.1f}x")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                CAGR_2015_2023=sub["CAGR"] if sub else np.nan,
                Sharpe_2015_2023=sub["Sharpe"] if sub else np.nan,
                MaxDD_2015_2023=sub["MaxDD"] if sub else np.nan,
                turnover_yr=to_yr,
            )
        )
        plot_standard_dashboard(
            equity=eq, benchmark=bench, port_rets=port, weights=B, title=f"Graph centrality sector rotation ({mode})"
        )

    out = os.path.join(REPO_DATA, f"graph_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
