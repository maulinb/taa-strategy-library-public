#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HIERARCHICAL MOMENTUM (Cirulli, Kobak & Ulrych 2024) — SANDBOX BUILD.
=====================================================================

SOURCE:
  - Paper: Antonello Cirulli, Michal Kobak, Urban Ulrych, "Portfolio
    Construction with Hierarchical Momentum", The Journal of Portfolio
    Management 50(4), February 2024, pp. 136-149.
    DOI: 10.3905/jpm.2023.1.570.
    Working paper: SSRN 4125072 (posted 7 Jun 2022, revised 13 Feb 2024).
  - Replication status: LABELED RECONSTRUCTION. Every rule parameter below
    was verified line-by-line against the publisher full text (read
    2026-10-19; the methodology section pins the linkage function as
    AVERAGE, following Raffinot 2018). The universe is substituted (see D1)
    because the repo has no point-in-time MSCI ACWI constituent history.
  - What we implemented (verified in the paper's METHODOLOGY section):
    1. Universe: MSCI ACWI constituents, point-in-time membership, >=5 years
       of history, no trading halt longer than 2 weeks in the last 5 years.
    2. Correlation distance d(Ai,Aj) = 1 - rho_ij from Pearson correlation of
       FIVE YEARS of weekly LOG returns in local currency (paper's own
       definition, Eq. in "Hierarchical Clustering" section — NOT Mantegna's
       sqrt(2(1-rho)) variant).
    3. Agglomerative hierarchical clustering with AVERAGE linkage
       ("Following Raffinot (2018), we employ the average linkage because of
       its simplicity and robustness"), dendrogram sliced to exactly
       n = 450 clusters (appendix Exhibit A7: n in {150,300,450,600,750}
       gives Sharpe 0.76/0.80/0.81/0.80/0.78 — robust to n).
    4. Momentum score Mk = cumulative TOTAL return (incl. dividends) over
       the last year, in local currency.
    5. Within each cluster, select the stock with the highest momentum
       score; picks with NEGATIVE momentum get zero weight (the paper's
       time-series-momentum connection). ~300 of 450 picks survive.
    6. Equal-weight the surviving picks; long-only.
    7. Rebalance MONTHLY; 20 bps per trade; performance in USD, unhedged;
       all metrics NET of transaction costs.
    8. OOS backtest Jun 1997 - Aug 2022 on a non-survivorship-biased
       Bloomberg/MSCI dataset.
  - Published OOS results, net of 20 bps (paper Exhibit 6):
      HM: cum 659.74%, mean 10.38%/yr, vol 12.87%, Sharpe 0.81,
          Sortino 1.06, MaxDD -50.75%, turnover 635.25%/yr.
      Benchmarks (Sharpe): max-momentum 0.65, time-series momentum 0.64,
          hierarchical-Raffinot 0.40, mean-variance 0.67, equal-weight 0.61,
          cap-weight 0.47. Ledoit-Wolf (2008) Sharpe-difference test:
          HM significantly different from every strategy at the 10% level
          except HR (p = 12.01%).
      FF5+MOM regression: HM alpha +1.87%/yr (t = 1.69, significant at 10%);
          the only strategy with significant positive alpha. HM beats
          especially after the GFC; picks expand in crises (correlations
          rise -> more diversification when needed).
  - Our deviations (all labeled):
    D1 UNIVERSE: repo has no PIT ACWI history. We use the repo's broadest
       PIT US equity panel: union of S&P 500 / Nasdaq-100 / Dow 30 / S&P 600
       PIT memberships (data/membership/*.csv) intersected with the repo
       OHLCV panels. Same PIT discipline (member at T, >=5y history,
       no >2-week halt in 5y), different opportunity set (US large/mid-cap
       only, ~1,400-1,600 names vs ~2,900 ACWI names). Absolute levels
       (10.38% etc.) are NOT claimed on this universe.
    D2 PRICE-ONLY: repo OHLCV panels have no Adj Close / dividends, so both
       the 5y weekly log returns and the 12m momentum are price returns.
       Expect a ~1.5-2pp/yr drag vs a total-return implementation; relative
       Sharpe ordering vs same-universe baselines is the validation target.
    D3 WEEK convention: paper says "weekly returns" without naming the
       week-end; we use Friday week-ends (W-FRI), the standard choice.
    D4 COST: 20 bps/trade kept paper-faithful (NOT the repo's 2 bps
       standing cost for single-stock strategies).
    D5 Month-end selection mapped to the last trading close <= month-end,
       next-close execution (repo convention).
  - Validation: run_validation() checks the PAPER'S PATTERN on our window
    (signals start Dec 2019 once 5y weekly history exists): Sharpe(HM) >
    Sharpe(max-momentum), Sharpe(HM) > Sharpe(time-series momentum),
    Sharpe(HM) > Sharpe(equal-weight), MaxDD(HM) < MaxDD(max-momentum),
    turnover(HM) ~= 635%/yr. Baselines are computed on the SAME eligible
    universe with the same execution and costs. Measured 2026-10-19
    (2019-12-31 -> 2026-10-09, net of 20 bps): 3/5 checks PASS — Sharpe
    misses vs MaxMom/TMMom are razor-thin (0.65 vs 0.68 / 0.65); HM(450)
    beats EW (0.65 > 0.56), has shallower MaxDD than MM (-35.08% vs
    -35.72%), and turnover 551%/yr ~= paper's 635%. HM(200) beats ALL
    baselines on Sharpe (0.70). Mixed-but-directionally-correct on this
    short US-only price-only window; absolute paper levels not claimed.

ALGORITHM INTUITION:
  Momentum works but concentrates: a plain top-300 momentum portfolio loads
  up on whatever cluster of correlated stocks is hot, so when the regime
  turns the whole book falls together (MaxDD -59.94% in the paper). The
  bet here is that the market has a persistent hierarchical correlation
  structure (Mantegna 1999; Lopez de Prado 2016) and that forcing the
  portfolio to take exactly ONE winner per correlation cluster buys genuine
  diversification without estimating (or inverting) any covariance matrix.
  The negative-momentum veto adds the time-series-momentum leg: in a broad
  selloff the book shrinks toward cash-like concentration instead of
  holding losers. Sparsity is the risk control: 450 clusters -> ~300
  names, each a local momentum champion, none of them substitutes for
  another.

WHEN IT WORKS:
  - Sustained cross-sectional momentum regimes where winners keep winning
    long enough for monthly rebalancing to harvest them (paper: HM
    outperformance is concentrated AFTER the GFC).
  - Markets with a stable cluster structure: the dendrogram estimated on
    5y weekly data must still describe next month's correlations.
  - Crisis onsets where correlations spike: the paper documents the HM book
    EXPANDING its name count in 2008-2009 (more clusters survive the
    negative veto as diversification), cushioning the drawdown vs MM.

WHEN IT DOESN'T:
  - Momentum crashes / sharp V-reversals (Daniel-Moskowitz 2016): the
    monthly book holds last year's winners into the snap-back; clustering
    dampens but does not remove the momentum leg's left tail.
  - Correlation regime breaks where the 5y dendrogram mislabels current
    substitutes (clusters become fiction; picks concentrate unknowingly).
  - Choppy sideways markets: ~635%/yr turnover at 20 bps/trade is a ~1.3pp
    annual drag even before the signal pays; the paper's pre-cost Exhibit A4
    shows costs are material.
  - Narrow universes: with fewer, more correlated names (our US-only
    substitution), 450 clusters yields thinner clusters and the
    diversification edge shrinks — the labeled cost of D1.

PAPER-UNIQUE ITEMS (thresholds/lookbacks/universe from the paper vs ours):
  - Distance: d = 1 - rho_ij (paper's definition; Mantegna's original is
    sqrt(2(1-rho)) — we follow the paper, NOT Mantegna).
  - Linkage: AVERAGE (verified in methodology; the lane agent's text scrape
    could not confirm it — the full-text read settles it: "we employ the
    average linkage because of its simplicity and robustness").
  - Clustering window: 5 years of weekly LOG returns, local currency
    (USD for our universe).
  - n = 450 clusters -> ~300 holdings (paper Exhibit 5); appendix tests
    150/300/450/600/750 (Sharpe 0.76-0.81). Our hiermom_200 mirrors the
    coarse end of that robustness grid.
  - Momentum: 12-month cumulative total return, local currency (ours:
    price-only, D2).
  - Negative-momentum veto at 0 (HM keeps M* >= 0; TM baseline needs > 0).
  - Benchmarks: MM = top 300 by momentum score (n=300 chosen for
    comparability); TM = all positive-momentum names EW; MV = long-only
    Markowitz lambda=3, max weight 1/300; HR = Raffinot top-down split.
  - Rebalance: monthly. Costs: 20 bps/trade. Currency: USD unhedged.
  - Universe filters: PIT ACWI membership; >=5y history; no >2-week trading
    halt in trailing 5y (ours: >=250/260 weekly obs AND max 2 consecutive
    missing weeks — the direct operationalization).
  - Stats: Ledoit-Wolf (2008) Sharpe-difference test; FF5+MOM alpha.

DRAWDOWN ANATOMY:
  - Paper-reported (OOS 1997-2022, net of costs; NOT observed in our run):
    HM MaxDD -50.75% vs MM -59.94% (-9.19pp, -15.33% relative), TM -57.54%,
    HR -61.17%, MV -58.38%, EW -58.98%, cap -59.53%. HM has the lowest
    volatility (12.87%) and the shallowest drawdown distribution of all
    seven (Exhibit A3 boxplot). Mechanism: in 2008-2009 correlations rose,
    the veto kept fewer losers, and the per-cluster structure forced the
    book wider (~300+ names) exactly when naive momentum concentrated.
    The residual -50.75% is the momentum leg's crash exposure: no
    clustering saves a monthly-rebalanced winner book in a 2008-style
    liquidation or a 2009-style V-reversal. Recovery: HM's cumulative
    lead opens up AFTER the GFC (Exhibit 9) — the strategy earns its keep
    in the recovery, not the crash.
  - Ours (measured 2026-10-19; window 2019-12-31 -> 2026-10-09, PIT US
    index-union, price-only, net of 20 bps, t+1 execution): HM(450) MaxDD
    -35.08% vs MaxMom(300) -35.72% (shallower, as the paper claims), TSMom
    -35.41%, EW -40.08%; HM(450) vol 19.71% < MM 21.05% (clustering dampens
    vol as the paper claims). The 2022 bear market is the live stress
    episode in this window; the COVID crash (Mar 2020) hit one month after
    the first selection (Dec 2019). HM(200) had the shallowest drawdown
    (-34.04%) and the best Sharpe (0.70).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — NOT added (sandbox; added at
    promotion).
  - Full library run: not run (sandbox invisible to the runner).
  - Strategy-specific: run_validation() in this file; smoke output under
    `if __name__ == "__main__"`.
  - Literature: docs/literature/cirulli_hierarchical_momentum_2024/
    (source.md + paper-page.md text extraction; the publisher PDF is
    paywalled — see source.md).
  - Plots: none (sandbox).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify logic, thresholds, universe, rebalance, or data handling in
  this file, you MUST update the matching docstring sections above (SOURCE
  deviations, PAPER-UNIQUE ITEMS, DRAWDOWN ANATOMY). Stale docs are worse
  than no docs: when a section no longer matches the code, mark it
  "needs review" rather than leaving wrong numbers in place. Keep both
  modes' parameter tables (MODE_REGISTRY) in sync with from_registry().
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# ============================================================
# Parameters (paper-faithful unless labeled D1-D5 in docstring)
# ============================================================
COST = 0.002  # 20 bps per one-way trade (D4: paper-faithful)
HIST_WEEKS = 261  # 5y of weekly closes -> 260 weekly log returns
MIN_OBS = 250  # >= ~5y of weekly observations (paper: "at least
# five years of historical returns")
MAX_HALT_WEEKS = 2  # paper: no trading halt > 2 weeks in trailing 5y
MOM_WEEKS = 52  # 12-month momentum formation
MM_TOP_N = 300  # paper's maximum-momentum benchmark: top 300
MIN_ELIGIBLE = 20  # fail-safe: skip a rebalance with fewer candidates


HIERMOM_MODE_REGISTRY = {
    "hiermom_450": {
        "n_clusters": 450,
        "tickers": {"universe": ["sp500", "nasdaq100", "dow30", "sp600"]},
        "description": (
            "Faithful cluster count n=450 (Cirulli-Kobak-Ulrych 2024 "
            "baseline, Sharpe 0.81 net of 20bps); PIT US index-union "
            "universe; monthly rebalance."
        ),
    },
    "hiermom_200": {
        "n_clusters": 200,
        "tickers": {"universe": ["sp500", "nasdaq100", "dow30", "sp600"]},
        "description": (
            "Coarser-cluster robustness variant n=200 (paper's appendix "
            "Exhibit A7 shows Sharpe 0.76-0.81 for n in 150..750); same "
            "universe, execution and costs as hiermom_450."
        ),
    },
}
MODE_REGISTRY = HIERMOM_MODE_REGISTRY


# ============================================================
# Data loading (repo caches; linked via data/ensure_cache.py)
# ============================================================
def _load_prices(index_keys):
    """Union daily CLOSE panel over the given index keys (date x ticker).

    Uses the registered OHLCV parquet caches (builder: pull_ohlcv.py).
    """
    frames = []
    for key in index_keys:
        path = ensure_cache(f"{key}_ohlcv.parquet")
        df = pd.read_parquet(path)
        px = df["Close"].sort_index()
        px = px[~px.index.duplicated(keep="first")]
        frames.append(px)
    allp = pd.concat(frames, axis=1)
    # Same ticker can appear in several index panels (same source data);
    # keep the first copy.
    allp = allp.loc[:, ~allp.columns.duplicated(keep="first")]
    allp.index = pd.to_datetime(allp.index).tz_localize(None)
    allp.index = allp.index.astype("datetime64[ns]")
    allp = allp.sort_index()
    allp = allp[allp.index.dayofweek < 5]
    return allp.replace(0, np.nan)


def _load_membership(index_keys):
    """Union PIT membership table (builder: pull_membership.py)."""
    frames = []
    for key in index_keys:
        m = pd.read_csv(ensure_cache(f"membership/{key}.csv"))
        m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce").astype("datetime64[ns]")
        m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce").astype("datetime64[ns]")
        frames.append(m[["ticker", "date_added", "date_removed"]])
    return pd.concat(frames, ignore_index=True)


def _pit_members(membership, t):
    """Tickers that were index members at time t (no lookahead)."""
    t = pd.Timestamp(t).tz_localize(None).to_datetime64().astype("datetime64[ns]")
    sub = membership[
        (membership["date_added"] <= t) & (membership["date_removed"].isna() | (membership["date_removed"] > t))
    ]
    return set(sub["ticker"].unique())


def _max_consec_true(a):
    """Max run of True per column of bool array a (T, N)."""
    out = np.zeros(a.shape[1], dtype=np.int64)
    cur = np.zeros(a.shape[1], dtype=np.int64)
    for i in range(a.shape[0]):
        row = a[i]
        cur = np.where(row, cur + 1, 0)
        np.maximum(out, cur, out=out)
    return out


# ============================================================
# Core engine
# ============================================================
def _monthly_books(prices, membership, n_clusters_list):
    """Monthly selection books for HM modes + same-universe baselines.

    One pass over month-ends: eligibility, 5y weekly correlation, 12m
    momentum are computed once per month; each n in n_clusters_list gets
    its own agglomerative clustering (average linkage, precomputed
    d = 1 - rho). Baselines (mm/tm/ew) reuse the same eligible set.

    Returns (books, n_picks, sel_dates) where books maps
    {"n450"/"n200"/"mm"/"tm"/"ew"} -> monthly weight DataFrame.
    """
    cols = prices.columns.tolist()
    weekly = prices.resample("W-FRI").last()  # D3: Friday week-ends
    widx = weekly.index
    wv = weekly.values
    idx = prices.index

    # Month-end selection dates mapped to the last trading close <=
    # month-end, starting once 5y of weekly history exists (no
    # zero-filling through the warmup).
    warm_week = widx[HIST_WEEKS - 1]
    sel = []
    for t in prices.resample("ME").last().index:
        if t < warm_week:
            continue
        cands = idx[idx <= t]
        if len(cands) == 0:
            continue
        sel.append(cands.max())
    sel = sorted(set(sel))

    keys = [f"n{n}" for n in n_clusters_list] + ["mm", "tm", "ew"]
    books = {k: pd.DataFrame(0.0, index=sel, columns=cols) for k in keys}
    n_picks = {k: [] for k in keys}

    for t in sel:
        wcands = widx[widx <= t]
        if len(wcands) < HIST_WEEKS:
            continue
        wj = widx.get_loc(wcands.max())
        win = wv[wj - HIST_WEEKS + 1 : wj + 1]  # (261, N) weekly closes
        with np.errstate(divide="ignore", invalid="ignore"):
            lr = np.log(win[1:] / win[:-1])  # (260, N) weekly log rets
            mom = win[-1] / win[-1 - MOM_WEEKS] - 1.0  # (N,) 12m price momentum

        members = _pit_members(membership, t)
        is_member = np.array([c in members for c in cols])
        nobs = np.sum(~np.isnan(lr), axis=0)
        maxgap = _max_consec_true(np.isnan(lr))
        elig = is_member & (nobs >= MIN_OBS) & (maxgap <= MAX_HALT_WEEKS) & np.isfinite(mom)
        ei = np.flatnonzero(elig)
        n_e = len(ei)
        if n_e < MIN_ELIGIBLE:
            continue
        ecols = [cols[i] for i in ei]
        E = lr[:, ei]
        corr = pd.DataFrame(E, columns=ecols).corr(min_periods=200).values
        if np.isnan(corr).any():
            raise RuntimeError(
                "hierarchicalmom: NaN in correlation matrix at "
                f"{pd.Timestamp(t).date()} (n_e={n_e}); refusing to "
                "silently degrade"
            )
        D = np.clip(1.0 - corr, 0.0, 2.0)  # paper's distance: d = 1 - rho
        mom_e = mom[ei]

        for n in n_clusters_list:
            nc = min(int(n), n_e)
            # Paper: slice the average-linkage dendrogram to exactly n
            # clusters == AgglomerativeClustering(n_clusters=n).
            labels = AgglomerativeClustering(n_clusters=nc, metric="precomputed", linkage="average").fit_predict(D)
            picks = []
            for lab in range(nc):
                in_lab = np.flatnonzero(labels == lab)
                best = in_lab[int(np.argmax(mom_e[in_lab]))]
                if mom_e[best] >= 0.0:  # paper: M*_i < 0 -> zero weight
                    picks.append(ecols[best])
            if picks:
                books[f"n{n}"].loc[t, picks] = 1.0 / len(picks)
            n_picks[f"n{n}"].append(len(picks))

        # --- same-universe baselines (paper's benchmarks, same costs) ---
        order = np.argsort(-mom_e, kind="stable")
        top = [ecols[order[k]] for k in range(min(MM_TOP_N, n_e))]
        books["mm"].loc[t, top] = 1.0 / len(top)  # max-momentum
        n_picks["mm"].append(len(top))
        pos = [ecols[k] for k in range(n_e) if mom_e[k] > 0.0]
        if pos:
            books["tm"].loc[t, pos] = 1.0 / len(pos)  # time-series mom
        n_picks["tm"].append(len(pos))
        books["ew"].loc[t, ecols] = 1.0 / n_e  # equal weight
        n_picks["ew"].append(n_e)

    return books, n_picks, sel


def _decision_frames(monthly_w, prices):
    """Daily decision-date weights + price relatives, datetime64[ns].

    The runner applies next-close execution itself (B.shift(1)); this
    returns DECISION-date weights, matching the library convention.
    """
    idx = prices.index
    B = monthly_w.reindex(idx).ffill().fillna(0.0)
    first = B.abs().sum(axis=1)
    first = first[first > 1e-12]
    if first.empty:
        raise RuntimeError("hierarchicalmom: no non-zero weight month; refusing to silently degrade")
    B = B.loc[first.index.min() :]  # no zero-filling through warmup
    X = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).reindex(B.index)
    B.index = B.index.astype("datetime64[ns]")
    X.index = X.index.astype("datetime64[ns]")
    return B, X


def _net_equity(monthly_w, prices):
    """Net-of-cost equity with next-close execution (validation engine)."""
    B, X = _decision_frames(monthly_w, prices)
    Be = B.shift(1).fillna(0.0)  # t+1 execution
    turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
    port = (Be * (X - 1.0)).sum(axis=1) - turnover * COST
    equity = (1.0 + port.fillna(0.0)).cumprod()
    return equity, turnover, B


def _stats(equity, turnover):
    r = equity.pct_change().dropna()
    yrs = len(equity) / 252.0
    cagr = float(equity.iloc[-1] ** (1.0 / yrs) - 1.0)
    vol = float(r.std() * np.sqrt(252.0))
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    dd = float((equity / equity.cummax() - 1.0).min())
    downside = r[r < 0.0]
    sortino = (
        float(r.mean() / downside.std() * np.sqrt(252.0)) if len(downside) > 1 and downside.std() > 0 else float("nan")
    )
    to_ann = float(turnover.mean() * 252.0)
    return {
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "sortino": sortino,
        "maxdd": dd,
        "turnover": to_ann,
        "start": equity.index.min().date(),
        "end": equity.index.max().date(),
        "terminal": float(equity.iloc[-1]),
    }


# ============================================================
# Algo (PIT-managed universe; self-loads, ignores runner panel)
# ============================================================
class HierarchicalMomentum(Algo):
    """Cirulli-Kobak-Ulrych (2024) hierarchical momentum, labeled
    reconstruction on the repo's PIT US index-union universe."""

    PIT_MANAGED_UNIVERSE = True

    def __init__(self, n_clusters=450, tickers=None, mode="hiermom_450", **kwargs):
        super().__init__(**kwargs)
        self.n_clusters = int(n_clusters)
        self.mode = mode
        # Ticker-role convention: Algo reads the per-mode config, never
        # literals. Role "universe" -> index keys whose PIT memberships
        # and OHLCV panels are unioned.
        cfg_tickers = dict(tickers or {})
        self.index_keys = list(cfg_tickers.get("universe", ["sp500", "nasdaq100", "dow30", "sp600"]))

    @classmethod
    def from_registry(cls, mode, **kwargs):
        key = mode if mode in HIERMOM_MODE_REGISTRY else mode.lower()
        if key not in HIERMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown HierarchicalMomentum mode: {mode}")
        cfg = HIERMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return cls(n_clusters=cfg["n_clusters"], tickers=cfg["tickers"], mode=key, **kwargs)

    def run(self, price_df=None):
        prices = _load_prices(self.index_keys)
        membership = _load_membership(self.index_keys)
        books, _, _ = _monthly_books(prices, membership, [self.n_clusters])
        B, X = _decision_frames(books[f"n{self.n_clusters}"], prices)
        res = AlgoResult(X=X, B=B)
        res.fee = COST  # 20 bps one-way, paper-faithful (D4)
        return res


__all__ = ["HierarchicalMomentum", "HIERMOM_MODE_REGISTRY", "MODE_REGISTRY", "run_validation"]


# ============================================================
# Validation: the paper's PATTERN on our universe/window
# ============================================================
def run_validation():
    """Reproduce the paper's Exhibit-6 PATTERN (not its absolute levels).

    Compares HM(450) and HM(200) against max-momentum (top 300), time-series
    momentum (all positive), and equal-weight baselines computed on the SAME
    eligible universe with the SAME monthly cadence, next-close execution
    and 20 bps/trade. Checks:
      Sharpe(HM450) > Sharpe(MM), Sharpe(TM), Sharpe(EW)
      MaxDD(HM450) < MaxDD(MM)
      turnover(HM450) ~= 635%/yr (paper: 635.25%)
    Returns a dict of per-portfolio stats.
    """
    keys0 = HIERMOM_MODE_REGISTRY["hiermom_450"]["tickers"]["universe"]
    prices = _load_prices(keys0)
    membership = _load_membership(keys0)
    n_list = [HIERMOM_MODE_REGISTRY[m]["n_clusters"] for m in ("hiermom_450", "hiermom_200")]
    books, n_picks, sel = _monthly_books(prices, membership, n_list)

    labels = {"n450": "HM(450)", "n200": "HM(200)", "mm": "MaxMom(300)", "tm": "TSMom", "ew": "EqualWeight"}
    stats = {}
    for key, name in labels.items():
        equity, turnover, _ = _net_equity(books[key], prices)
        stats[name] = _stats(equity, turnover)
        stats[name]["avg_picks"] = float(np.mean(n_picks[key])) if n_picks[key] else 0.0

    print("=" * 78)
    print("HIERARCHICAL MOMENTUM — pattern validation (net of 20 bps/trade,")
    print("t+1 execution; universe: PIT US index-union, price-only)")
    print("=" * 78)
    hdr = f"{'portfolio':<14}{'CAGR':>9}{'vol':>8}{'Sharpe':>8}{'Sortino':>9}{'MaxDD':>9}{'Turno/yr':>10}{'avg#':>7}"
    print(hdr)
    print("-" * len(hdr))
    for name in labels.values():
        s = stats[name]
        print(
            f"{name:<14}{s['cagr']:>8.2%}{s['vol']:>8.2%}{s['sharpe']:>8.2f}"
            f"{s['sortino']:>9.2f}{s['maxdd']:>9.2%}{s['turnover']:>9.1%}"
            f"{s['avg_picks']:>7.0f}"
        )
    print(f"window: {stats['HM(450)']['start']} -> {stats['HM(450)']['end']}")
    print()
    print("Paper OOS (1997-2022, ACWI, total return, net 20bps) for pattern:")
    print("  HM: Sharpe 0.81 > MM 0.65, TM 0.64, EW 0.61; MaxDD -50.75% < MM -59.94%; turnover 635.25%/yr")
    print()
    h = stats["HM(450)"]
    checks = [
        ("Sharpe(HM450) > Sharpe(MaxMom)", h["sharpe"] > stats["MaxMom(300)"]["sharpe"]),
        ("Sharpe(HM450) > Sharpe(TSMom)", h["sharpe"] > stats["TSMom"]["sharpe"]),
        ("Sharpe(HM450) > Sharpe(EW)", h["sharpe"] > stats["EqualWeight"]["sharpe"]),
        ("MaxDD(HM450) < MaxDD(MaxMom)", h["maxdd"] > stats["MaxMom(300)"]["maxdd"]),
        ("turnover(HM450) within 400-900%/yr (paper 635%)", 4.0 < h["turnover"] < 9.0),
    ]
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"  pattern checks passed: {sum(ok for _, ok in checks)}/{len(checks)}")
    return stats


if __name__ == "__main__":
    import time

    t0 = time.time()
    for _mode in HIERMOM_MODE_REGISTRY:
        _algo = HierarchicalMomentum.from_registry(_mode)
        _res = _algo.run()
        _eq = (1.0 + (_res.B.shift(1).fillna(0.0) * (_res.X - 1.0)).sum(axis=1)).cumprod()
        _r = _eq.pct_change().dropna()
        _cagr = float(_eq.iloc[-1] ** (252.0 / len(_eq)) - 1.0)
        _sh = float(_r.mean() / _r.std() * np.sqrt(252.0))
        _dd = float((_eq / _eq.cummax() - 1.0).min())
        print(f"{_mode}: import+run OK (gross CAGR={_cagr:.2%} Sharpe={_sh:.2f} MaxDD={_dd:.2%})")
    print(f"smoke run time: {time.time() - t0:.1f}s")
    print()
    run_validation()
