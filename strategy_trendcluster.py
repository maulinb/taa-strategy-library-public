#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Donovan Co Trend-Clustering (2023): hierarchical clustering trend-following
across a liquid multi-asset ETF universe.

SOURCE:
  - Paper: Donovan Co, "A New Approach To Trend-Following", Aug 2023.
  - URLs: https://www.researchgate.net/publication/373267634_A_New_Approach_To_Trend-Following
          (also SSRN 4545551).
  - Status: LABELED RECONSTRUCTION. We worked from the abstract-level
    description (improved multi-asset trend-following via distances between
    assets and downside risk through hierarchical clustering; merges ML
    techniques with a simple trend-following rule; claims outperformance
    vs traditional risk parity with lower turnover). The paper's exact
    clustering parameters, distance definition, and downside-risk metric
    are not public at the abstract level, so every choice below is ours
    and the paper's name must not be attached to measured results.
  - What we implemented (our spec, two modes):
      trendcluster_base   - 12-1 momentum trend filter; correlation-
                            distance hierarchical clustering (average
                            linkage, max 4 clusters) of the positive-
                            trend assets; equal weight within a cluster;
                            clusters weighted by inverse downside
                            semideviation (trailing 252 trading days).
      trendcluster_notrend - same clustering and weighting but WITHOUT
                            the trend filter (holds all 8 assets); a
                            comparison mode to isolate the filter's value.
  - Our deviations / choices (not from the paper):
      (1) Distance = sqrt(2*(1-corr)) correlation distance on trailing
          60 trading-day daily returns (PIT, ending at the month-end
          signal date). (2) Trend signal = 12-1 monthly momentum > 0
          (not the paper's rule, which is undisclosed). (3) Cluster risk
          = mean downside semideviation (vs 0) of the held members on
          trailing 252 trading days; cluster weight propto 1/risk.
          (4) n_clusters = 4 (spec range was 3-4).
  - Validation: NO published figures are available at the abstract level,
    so there is nothing to validate against. Keep as labeled
    reconstruction; do not quote alongside verified replications.
  - _ext mode (Nov 25, 2026; low-drawdown audit §3): trendcluster_base_ext —
    same rules; DBC leg chain-linked from PCRIX (PIMCO CommodityRealReturn,
    2002-07-01) at DBC's first valid date 2006-02-06 (PROXY, different
    index: PCRIX tracks the Bloomberg Commodity index vs DBC's DBIQ
    Optimum Yield index — never called a splice). Measured overlap cost
    PCRIX vs DBC −0.53pp/yr (2006–2026, audit §3.2; tracking error
    10.3%/yr). Next binder VNQ 2004-09-29 + 12m 12-1 momentum → audit-
    estimated start 2005-09-30; trial track starts 2005-12-30 (first
    valid signal month Dec 2005). Trial (Nov 25, 2026): overlap window
    reproduces the original to the digit (12-1 momentum, 60d corr and
    252d semidev windows fully post-seam at the original's Mar 2007
    start); full window 2005-12-30→2026-11-23, 6.65%/0.65/−20.25%/
    −16.77% (CAGR/Sharpe/MaxDD-d/MaxDD-m).

ALGORITHM INTUITION:
  Plain trend-following treats each asset independently and can end up
  concentrated in whatever is hot; plain risk parity spreads risk but
  ignores trend. The paper's idea: first group assets that *trend alike*
  (high pairwise return correlation -> small distance -> same cluster),
  so each cluster behaves like one "trend theme"; then allocate across
  clusters by inverse downside risk instead of total volatility, which
  penalizes left-tail behavior rather than upside wiggles. Within a
  cluster the assets are substitutes, so they split weight equally --
  that is where the turnover reduction comes from (rebalancing happens
  between a few stable clusters, not between eight twitchy assets).

WHEN IT WORKS:
  Sustained, differentiated multi-asset trends -- e.g. an equity bull
  leg where U.S./foreign/emerging stocks cluster together and bonds
  form their own defensive cluster, so the cross-cluster downside-risk
  weights tilt toward the less tail-exposed theme. Works best when the
  12-1 momentum filter is mostly right, i.e. trends persist longer than
  the ~1-month rebalance cadence.

WHEN IT DOESN'T:
  Correlated multi-asset selloffs (2008, 2020-03): correlations spike
  toward 1, the distance matrix collapses, and the clustering finds one
  effective blob -- the diversification the clusters promise vanishes
  exactly when it is needed, and the trend filter can whipsaw (the
  base mode sat out the 2009 rebound risk for one month like every
  monthly trend filter). Also suffers in choppy range-bound markets
  where 12-1 momentum oscillates around zero and the base mode flips
  between concentrated themes.

PAPER-UNIQUE ITEMS:
  - Correlation distance on trailing 60 trading-day daily returns,
    average linkage, maxclust=4 (spec said 3-4; we fixed 4). Clusters
    with fewer than 2 members are trivially handled (1 asset = 100%).
  - Downside semideviation computed on trailing 252 trading-day daily
    returns, negative deviations vs 0; epsilon floor guards zero-risk
    clusters. Cluster risk = mean semidev of its HELD members.
  - Base mode holds zero (flat, earns nothing) in months where no asset
    passes the trend filter; notrend mode is always fully invested.
  - Universe fixed at SPY, EFA, EEM, TLT, IEF, GLD, DBC, VNQ. DBC binds
    the start: first valid signal month is March 2007 (DBC monthly data
    starts Feb 2006; 12-1 momentum needs 13 bars). No weights before
    data availability -- no zero-filling through warmup (per plotting
    rule).
  - Monthly month-end signals; daily B is the monthly weights ffilled
    and shifted by 1 (Convention A: signal at close t executes next
    open -- same treatment as strategy_haa3.py).
  - What distinguishes this file: the ONLY library file doing
    hierarchical clustering on a correlation-distance matrix for
    multi-asset trend-following (cluster-then-inverse-downside-risk
    weighting).

DRAWDOWN ANATOMY (observed, 2007-2026, measured on the PIT window):
  - Episode 1 (trendcluster_base): peak 2016-07-29, trough 2019-01-03,
    -16.20%, recovered 2019-05-30. Cause: grinding 2018 bear -- the
    12-1 filter rotated into bonds but clustering kept a bond-heavy
    theme that bled through the late-2018 rate selloff; the monthly
    cadence was too slow to catch the December capitulation. [observed]
  - Episode 2 (trendcluster_base): peak 2008-12-30, trough 2009-06-10,
    -12.34%. Cause: GFC whipsaw -- the filter dodged the worst of the
    crash but sat in the wrong cluster mix for the sharp 2009 rebound.
    [observed]
  - Episode 1 (trendcluster_notrend): peak 2008-07-14, trough
    2008-10-27, -20.14%, recovered 2009-11-16. Cause: always-invested
    variant rode the GFC down; correlation spike collapsed the clusters
    into one blob, so downside-risk weighting had nothing to diversify
    across. [observed]
  - Episode 2 (trendcluster_notrend): peak 2020-02-21, trough
    2020-03-18, -12.40% -- COVID crash, same mechanism on fast forward.
    [observed]
  Lesson: correlation-distance clustering diversifies across *normal-
  regime* themes; in a crisis the themes merge and the strategy inherits
  the drawdown of whatever the merged cluster holds. The trend filter
  is worth ~4pp of MaxDD vs the always-invested variant.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_trendcluster.py -- NOT YET ADDED; this file is new,
    add a row on the next map update)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: run `python3 strategy_trendcluster.py` (prints
    CAGR/Sharpe/MaxDD per mode over the full PIT window)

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

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope
from taa_common.loaders import read_price_csv

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EFA", "GLD", "IEF", "PCRIX", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


# ============================================================
# MODE REGISTRY
# ============================================================
TRENDCLUSTER_MODE_REGISTRY = {
    "trendcluster_base": {
        "label": "Trend-clustering (Donovan Co 2023 reconstruction): "
        "12-1 momentum trend filter, correlation-distance "
        "hierarchical clustering, equal weight within cluster, "
        "clusters weighted by inverse downside semideviation",
        "citation": "Donovan Co (Aug 2023), 'A New Approach To "
        "Trend-Following' (ResearchGate/SSRN 4545551). "
        "LABELED RECONSTRUCTION -- abstract-level "
        "description; no published figures to validate.",
        "trend_filter": True,
        "n_clusters": 4,
        "tickers": {
            "universe": ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"],
        },
    },
    "trendcluster_notrend": {
        "label": "Trend-clustering without trend filter: same clustering "
        "and downside-risk weighting, always holds all 8 assets; "
        "comparison mode to isolate the filter's value",
        "citation": "Donovan Co (Aug 2023) reconstruction variant; LABELED RECONSTRUCTION.",
        "trend_filter": False,
        "n_clusters": 4,
        "tickers": {
            "universe": ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"],
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendCluster": ["trendcluster_base", "trendcluster_notrend", "trendcluster_base_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# trendcluster_base_ext: same rules; the DBC leg is chain-linked from PCRIX
# at 2006-02-06 (PROXY, different index). Overlap window reproduces the
# original to the digit. Earliest honest start 2005-09-30.
_TRENDCLUSTER_EXT = dict(TRENDCLUSTER_MODE_REGISTRY["trendcluster_base"])
_TRENDCLUSTER_EXT["label"] = (
    "Trend-clustering (Donovan Co 2023 reconstruction): 12-1 momentum trend filter, "
    "correlation-distance hierarchical clustering, equal weight within cluster, "
    "clusters weighted by inverse downside semideviation [extended: DBC<-PCRIX proxy]"
)
_TRENDCLUSTER_EXT["_ext_splice"] = {"DBC": "PCRIX"}
TRENDCLUSTER_MODE_REGISTRY["trendcluster_base_ext"] = _TRENDCLUSTER_EXT
del _TRENDCLUSTER_EXT

UNIVERSE = ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]
CORR_WINDOW = 60  # trading days of daily returns for the distance matrix
SEMI_WINDOW = 252  # trading days of daily returns for downside semidev
_EPS = 1e-12


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = read_price_csv(ensure_cache("taa_prices.csv"), UNIVERSE)
    _px_cache["px"] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class TrendCluster(Algo):
    """Hierarchical-clustering trend-following on a multi-asset ETF
    universe (Donovan Co 2023, labeled reconstruction)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrendCluster":
        key = mode.lower()
        if key not in TRENDCLUSTER_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendCluster mode: {key}")
        cfg = TRENDCLUSTER_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        algo = TrendCluster(mode=key, **cfg, **kwargs)
        algo.tickers = tickers
        return algo

    def __init__(self, mode="trendcluster_base", trend_filter=True, n_clusters=4, **kwargs):
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        # Popped before super().__init__ so it never lands in self.kwargs
        # (from_registry passes the whole registry cfg as **cfg).
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        super().__init__(
            min_history_months=13,  # 12-1 momentum needs 13 monthly bars
            **kwargs,
        )
        self.mode = mode
        self.trend_filter = bool(trend_filter)
        self.n_clusters = int(n_clusters)
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the DBC leg
        from PCRIX, then restrict to UNIVERSE and trim to the common valid
        period. Originals keep the runner's exact panel: required_tickers()
        columns (UNIVERSE), common valid period (column scope). run() does
        not strip, so the column restriction is what keeps the module trim
        from re-binding the mode."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, UNIVERSE)
        return scope_like_runner(panel, UNIVERSE, column_scope=True)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _monthly_signals(self, prices_daily: pd.DataFrame):
        """Month-end (PIT) signals: 12-1 momentum, trailing-60d return
        frame for correlation distances, trailing-252d return frame for
        downside semideviation."""
        px = prices_daily[UNIVERSE]
        # Month-end closes: last *trading day* of each month (weekend
        # month-end bug fix: filter to trading days first)
        trading = px.index[px[UNIVERSE[0]].notna()]
        me = pd.DatetimeIndex(trading.to_series().groupby(trading.to_period("M")).tail(1)).sort_values()
        prices_m = px.reindex(me)

        mom = prices_m.pct_change(12).shift(1)  # 12-1, PIT at month-end

        # Feature windows must be TRADING days: taa_prices.csv carries
        # weekend rows, so tail(60) on the raw frame would only hold ~40
        # trading days. Slice to days where the whole universe traded,
        # then take trailing windows (all PIT at the signal date).
        tdays = px.index[px[UNIVERSE].notna().all(axis=1)]
        rets_td = px.loc[tdays].pct_change(fill_method=None)
        # trailing return frames ending at each month-end close (PIT:
        # everything in the window is known at the signal date)
        ret60 = {d: rets_td.loc[:d].tail(CORR_WINDOW) for d in prices_m.index}
        ret252 = {d: rets_td.loc[:d].tail(SEMI_WINDOW) for d in prices_m.index}
        return prices_m, mom, ret60, ret252

    @staticmethod
    def _downside_semidev(rets: pd.Series) -> float:
        neg = rets[rets < 0].dropna()
        if len(neg) < 2:
            return _EPS
        return max(float(neg.std(ddof=1)), _EPS)

    def _cluster_weights(self, assets, rets60: pd.DataFrame) -> dict:
        """Correlation-distance hierarchical clustering -> cluster ids.
        Average linkage on sqrt(2*(1-corr)) condensed distances."""
        n = len(assets)
        if n == 1:
            return {assets[0]: 1}
        corr = rets60[assets].corr()
        # guard: degenerate windows (constant series) -> fall back to
        # equal single cluster
        if corr.isna().any().any():
            return {a: 1 for a in assets}
        dist = np.sqrt(2.0 * (1.0 - corr.clip(-1.0, 1.0)))
        # pandas 3 (CoW always on): .corr().values is a read-only view,
        # and np.sqrt() of a DataFrame returns a DataFrame whose .values
        # inherits the read-only flag, so np.fill_diagonal() on it raises
        # ValueError ("underlying array is read-only"). Take an explicit
        # writable copy first; values are unchanged (verified identical
        # vs pandas 2 on the same data, Nov 2026).
        dist = dist.to_numpy(copy=True)
        np.fill_diagonal(dist, 0.0)
        condensed = squareform(dist, checks=False)
        if not np.all(np.isfinite(condensed)) or (condensed < 0).any():
            return {a: 1 for a in assets}
        Z = linkage(condensed, method="average")
        k = min(self.n_clusters, n)
        labels = fcluster(Z, t=k, criterion="maxclust")
        return dict(zip(assets, labels, strict=False))

    def _month_weights(self, date, mom_row, rets60, rets252):
        """Weight vector for one month-end signal date (PIT)."""
        mom_row = mom_row.dropna()
        if self.trend_filter:
            eligible = mom_row[mom_row > 0].index.tolist()
        else:
            eligible = mom_row.index.tolist()

        w = pd.Series(0.0, index=UNIVERSE)
        if not eligible:
            return w  # flat month: nothing passes the trend filter

        clu = self._cluster_weights(eligible, rets60)
        clusters = {}
        for a, c in clu.items():
            clusters.setdefault(c, []).append(a)

        # cluster risk = mean downside semidev of held members
        cluster_risk = {}
        for c, members in clusters.items():
            risks = [self._downside_semidev(rets252[a]) for a in members]
            cluster_risk[c] = float(np.mean(risks))

        inv = {c: 1.0 / max(r, _EPS) for c, r in cluster_risk.items()}
        tot = sum(inv.values())
        for c, members in clusters.items():
            cw = inv[c] / tot  # across clusters
            for a in members:
                w[a] = cw / len(members)  # equal within cluster
        return w

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m, mom, ret60, ret252 = self._monthly_signals(prices_daily)
        B = pd.DataFrame(0.0, index=prices_m.index, columns=UNIVERSE)
        first_valid = None
        for date in prices_m.index:
            r60 = ret60[date]
            r252 = ret252[date]
            # require full feature windows for every asset: no weights
            # before data availability (no zero-filling through warmup)
            if len(r60.dropna()) < CORR_WINDOW or len(r252.dropna()) < SEMI_WINDOW:
                continue
            mrow = mom.loc[date]
            if mrow.isna().any():
                continue
            if first_valid is None:
                first_valid = date
            B.loc[date] = self._month_weights(date, mrow, r60, r252)

        sums = B.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-8)
            if bad.any():
                raise RuntimeError(
                    f"TrendCluster monthly weights do not sum to 1.0. First bad date: {sums.loc[active].index[bad][0]}"
                )
        return B, first_valid

    def required_tickers(self):
        return list(UNIVERSE)

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = _load_prices() if prices_daily is None else prices_daily
        px = px[UNIVERSE].sort_index()

        monthly_weights, first_valid = self._compute_monthly_weights(px)
        if first_valid is None:
            raise RuntimeError("TrendCluster: no valid signal month found")
        self._start_date = first_valid

        px = px.loc[first_valid:].sort_index()
        # Filter to trading days BEFORE pct_change: weekend rows are all-NaN
        # for these tickers, and pct_change().fillna(1.0) would zero out
        # every Monday's true return.
        px = px[px.index.dayofweek < 5]
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B holds DECISION-date weights (unshifted); the
        # runner applies B.shift(1) for the one trading-day execution
        # lag. Do NOT shift here — an internal shift would double-lag
        # in the runner.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index).fillna(0.0).reindex(columns=UNIVERSE)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.start_date = str(first_valid.date())
        res.invested_frac = float((B_d.sum(axis=1) > 1e-12).mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# TEST / VALIDATION
# ============================================================
def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("DONOVAN CO TREND-CLUSTERING (2023) -- labeled reconstruction")
    print("No published figures available; nothing to validate against.")
    print("=" * 72)
    for mode in TRENDCLUSTER_MODE_REGISTRY:
        algo = TrendCluster.from_registry(mode)
        res = algo.run_daily_direct()
        # Convention A: B holds decision-date weights; the runner applies
        # B.shift(1). main() previously used unshifted B (1-day lookahead
        # in the printed stats; the engine was already correct).
        rets = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(f"  {mode:22s} [{s['Start']} -> {s['End']}]")
        print(
            f"    CAGR {s['CAGR']:6.2%}  Vol {s['Vol']:5.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"invested {res.invested_frac:.1%}"
        )
    print()


if __name__ == "__main__":
    main()
