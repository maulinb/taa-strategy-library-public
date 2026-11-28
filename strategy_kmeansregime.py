#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MACRO REGIME DETECTION VIA K-MEANS — Oliveira et al., QF 2026.
==============================================================

SOURCE:
  - Paper: Oliveira et al. (2026), Quantitative Finance — macro regime
    detection with k-means on the FRED-MD panel (2025 working-paper
    version also exists). Second-tier academic candidate, concept-level
    spec: "FRED-MD macro dataset + k-means clustering -> discrete macro
    regimes -> regime-conditional return moments drive the allocation."
  - Status: LABELED RECONSTRUCTION. We do not have the authors' exact
    feature set, k, distance/labeling conventions, or allocation rule —
    only the concept above. Every choice below is ours and documented.
  - What we implemented (mode `kmeansregime`):
      * Macro panel: data/kmeans_fredmd.csv — a REDUCED FRED-MD panel
        (~50 series, stationary transforms) pulled series-by-series from
        FRED because the full FRED-MD vintage file is unreachable from
        this environment (HTTP 403). See data/pull_kmeans_fredmd.py for
        the series list, transforms, and the loud-failure contract.
      * Publication lag: the whole panel is shifted one month (signal at
        month-end t uses macro data through t-1). NOTE: FRED serves
        revised values, so this is not a true real-time vintage — same
        class of caveat as the growthcycle strategy.
      * Clustering: each December, k-means is fit on the trailing-20y
        standardized panel (December Y-21 -> November Y-1 in
        macro-vintage terms — panel labels January Y-20 -> December Y-1,
        since the panel is shifted one month for publication lag;
        z-scored on the training window only). Late-starting series (GS2 from 1976,
        MORTGAGE30US from 1971, TCU from 1967) are excluded from any
        training window where they are >10% NaN, and remaining gaps are
        filled with the training mean — no lookahead. k in {2..6} chosen by silhouette score
        (documented choice; the paper's method is undisclosed). Cluster
        labels are re-sorted each refit by centroid "growth score" (mean
        of the standardized INDPRO/PAYEMS/TCU components) so regime 0 is
        always the weakest-growth cluster — this kills label-switching
        across refits.
        [Oct 2026: changed from expanding window (1959->Y-1) to trailing
        20y — the expanding window made each refit O(n^2) slower until
        the backtest appeared hung (13+ min). Trailing windows are
        standard in regime-switching literature.]
      * Assignment: each month-end, the latest lagged observation is
        assigned to the nearest centroid (training-window standardization).
      * Allocation: regime-conditional mean/cov of monthly returns for
        SPY/IEF/TLT/GLD/SHY, shrunk (mu: 50% sample + 50% grand mean;
        Sigma: 70% sample + 30% diagonal), then max-Sharpe long-only
        (SLSQP, sum-to-1, rf = regime SHY mean; optimizer failure →
        equal weights for that regime only, counted — see PAPER-UNIQUE
        ITEMS).
        Regimes with < 18 months of history use grand moments.
      * Monthly rebalance, Convention A execution (no pre-shift; the
        runner's one-day lag applies).
  - Deviations: reduced panel (not the full ~128 FRED-MD series), k by
    silhouette, growth-sorted labels, shrinkage + max-Sharpe allocation —
    all ours. Backtest window 2005-01 -> present (GLD inception binds).

ALGORITHM INTUITION:
  Macro conditions come in a few persistent flavors (expansion, slowdown,
  stress, recovery). k-means on a broad standardized macro panel finds
  those flavors without imposing them; each flavor has its own
  risk/return trade-off, so the portfolio is re-optimized per flavor
  instead of using one all-weather mix.

WHEN IT WORKS:
  Regime-persistent markets: long expansions where the growth cluster's
  max-Sharpe mix rides equities (2006-2007, 2010, 2019); clean recessions
  (2008: -2.9% vs SPY -37%) where the stress cluster had already tilted to
  bonds/gold. 2022 (-2.4%) worked too: the growth-regime mix was 35% SPY /
  40% IEF / 15% TLT / 10% GLD — bond-heavy enough to dodge the equity
  drawdown.
  WHEN IT DOESN'T:
  V-shaped recoveries the annual clock can't follow (2009: -5.1% while
  parked defensive, missing the rebound); regime misclassification at
  turning points (2013: -9.8% — assigned weak-growth while US equities
  ripped +32%, the defensive mix lagged badly). Fast mid-year regime
  flips are invisible until the December refit.

PAPER-UNIQUE ITEMS:
  k is chosen by silhouette on the training window each December
  (typical pick: 3-4). The paper's k-selection is undisclosed; if the
  paper used an elbow or information criterion, our k may differ.
  Growth-sorted labeling, shrinkage intensities, max-Sharpe (vs any
  mean-variance or heuristic the paper may use) are our choices.
  Optimizer-failure contract (issue #26, QF-04): a failed regime optimization
  falls back to equal weights for that regime only, explicitly and counted
  (res.opt_failures / res.opt_failure_dates); the run raises if every regime
  fails in a single year or >25% of regime optimizations fail
  (OPT_FAIL_MAX_RATE). The QF-10 "too few months" equal weights are a data
  condition, not a failure, and are not counted.

DRAWDOWN ANATOMY (all episodes observed in-sample, 2005-01 -> 2026-10):
  - Episode: GFC, peak 2007 -> trough 2008-11-12, -18.4% (strategy MaxDD)
    Cause: credit crisis / recession
    Mechanism: the weak-growth cluster was heavily populated through
    2008 and its regime-conditional max-Sharpe mix (30% GLD / 29% TLT /
    33% SPY / 8% IEF) de-risked well before the September collapse —
    2008 printed only -2.9%. But the annual clock then kept the book
    defensive through 2009 (-5.1%), missing the V-recovery: regime
    persistence cuts both ways.
    Recovery: re-risked into the growth cluster in 2010 (+25.7%).
    Lesson: the strategy earns its keep in clean recessions and pays
    for it in the rebound year; the December refit is too slow for
    V-turns.
  - Episode: 2013, -9.8% calendar year
    Cause: regime misclassification at a turning point
    Mechanism: months were assigned to the weak-growth cluster while US
    equities ripped; the defensive regime-conditional mix sat out the
    rally. Nearest-centroid is a hard, noisy assignment at boundaries.
    Lesson: the cost of this strategy is not the crash — it's the
    whipsaw classification that follows one.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this build;
    add a row manually if you want this strategy mapped)
  - Full library run: data/final_summary_report.csv (after the next
    run_all_strategies.py pass)
  - Strategy-specific: data/kmeansregime_validation.csv (written by main())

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

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from taa_common.loaders import load_kmeans_inputs as _load_inputs
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GLD", "IEF", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": ["INDPRO", "PAYEMS", "TCU"],
    "parquet": [],
    "csv": ["kmeans_fredmd.csv", "kmeansregime_validation.csv", "taa_prices.csv"],
}

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ---- practitioner parameters (PAPER-UNIQUE: our choices, not the paper's)
K_GRID = (2, 3, 4, 5, 6)  # silhouette search range
TRAIN_START = "1959-01-31"  # panel start (earliest available)
TRAIN_WINDOW_YEARS = 20  # trailing training window for each refit.
# Oct 2026 fix: was expanding window (1959 -> Y-1), which grew to 792
# months x 46 features by 2025; 57 annual refits x ~14s each = 13+ min
# runtime (appeared "hung" in the backtest). Trailing 20y window is
# standard in regime-switching literature (old regimes are less
# relevant) and ~11x faster per refit (silhouette is O(n^2)).
MIN_TRAIN_YEARS = 10  # expanding training floor before first signal
MU_SHRINK = 0.5  # regime mean: 0.5 sample + 0.5 grand mean
COV_SHRINK = 0.3  # regime cov: (1-s) sample + s * diag
MIN_REGIME_MONTHS = 18  # else fall back to grand moments
KMEANS_SEED = 42

# QF-04: optimizer-failure contract. A failed regime optimization falls
# back to equal weights for that regime explicitly and is counted; the
# run raises if every regime fails in a single year or if more than this
# share of regime optimizations fail. (The QF-10 "too few months" equal
# weights are a data condition, not an optimizer failure, and are not
# counted.)
OPT_FAIL_MAX_RATE = 0.25
GROWTH_COLS = ("INDPRO", "PAYEMS", "TCU")  # growth-score components


# ============================================================
# MODE REGISTRY
# ============================================================
KMEANSREGIME_MODE_REGISTRY = {
    "kmeansregime": {
        "tickers": {
            "eq": "SPY",
            "bond1": "IEF",
            "bond2": "TLT",
            "gold": "GLD",
            "cash": "SHY",
        },
        "label": "Macro Regime Detection k-means (FRED-MD panel -> regime-conditional max-Sharpe)",
        "citation": (
            "Oliveira et al., QF 2026 (labeled reconstruction). Reduced "
            "FRED-MD panel (1m publication lag), annual k-means refit, k by "
            "silhouette in {2..6}, growth-sorted labels, regime-conditional "
            "shrunk max-Sharpe over SPY/IEF/TLT/GLD/SHY. Monthly."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"KMeansRegime": ["kmeansregime"]}


# ============================================================
# DATA
# ============================================================


# ============================================================
# CLUSTERING + ALLOCATION
# ============================================================
def _fit_regimes(train: pd.DataFrame):
    """Fit k-means on standardized training panel; return model bundle.

    Chooses k by silhouette over K_GRID; sorts clusters by centroid growth
    score so regime 0 = weakest growth (label-stability across refits).
    """
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    # Per-window column availability: late-starting series (GS2 from 1976,
    # MORTGAGE30US from 1971, TCU from 1967) are NaN in early windows.
    # Drop columns with >10% NaN in THIS training window; fill the rest
    # with the training mean (== 0 after standardization). No lookahead:
    # only training-window statistics are used.
    keep = train.columns[train.isna().mean() < 0.10]
    train = train[keep]
    mu = train.mean()
    sd = train.std().replace(0, np.nan)
    Z = (train - mu) / sd
    Z = Z.fillna(0.0)
    Z = Z.dropna(axis=1)
    if Z.shape[1] < 5:
        raise ValueError("too few usable macro features after cleaning")

    best_k, best_score, best_km = None, -np.inf, None
    for k in K_GRID:
        if len(Z) < 4 * k:
            continue
        km = KMeans(n_clusters=k, n_init=10, random_state=KMEANS_SEED)
        lab = km.fit_predict(Z.values)
        if len(np.unique(lab)) < 2:
            continue
        try:
            sc = silhouette_score(Z.values, lab)
        except ValueError:
            continue
        if sc > best_score:
            best_k, best_score, best_km = k, sc, km

    if best_km is None:
        raise ValueError("k-means failed for every k in K_GRID")

    centroids = best_km.cluster_centers_
    gcols = [c for c in GROWTH_COLS if c in Z.columns]
    growth = centroids[:, [Z.columns.get_loc(c) for c in gcols]].mean(axis=1)
    order = np.argsort(growth)  # weakest growth -> regime 0
    remap = {old: new for new, old in enumerate(order)}
    labels = pd.Series(best_km.labels_, index=train.index).map(remap)

    return {
        "k": best_k,
        "silhouette": best_score,
        "mu": mu,
        "sd": sd,
        "centroids": centroids[order],
        "columns": list(Z.columns),
        "labels": labels,
    }


def _assign(model, obs: pd.Series) -> int:
    z = (obs[model["columns"]] - model["mu"][model["columns"]]) / model["sd"][model["columns"]]
    z = z.fillna(0.0).values.astype(float)  # missing -> training mean
    d = ((model["centroids"] - z) ** 2).sum(axis=1)
    return int(np.argmin(d))


def _max_sharpe(mu: np.ndarray, cov: np.ndarray, rf: float) -> np.ndarray:
    from scipy.optimize import minimize

    # np.cov returns 0-d/1-d for single-asset windows; force 1-d/2-d so
    # w @ cov @ w works (QF-10).
    mu = np.atleast_1d(np.asarray(mu, dtype=float))
    cov = np.atleast_2d(np.asarray(cov, dtype=float))
    n = len(mu)
    if cov.shape != (n, n):
        raise ValueError(f"_max_sharpe: cov shape {cov.shape} does not match {n} assets")

    def neg_sharpe(w):
        vol = float(np.sqrt(w @ cov @ w))
        if vol < 1e-10:
            return 0.0
        return -float((w @ mu - rf) / vol)

    x0 = np.full(n, 1.0 / n)
    try:
        sol = minimize(
            neg_sharpe,
            x0,
            method="SLSQP",
            bounds=[(0.0, 1.0)] * n,
            constraints={"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)},
            options={"maxiter": 500, "ftol": 1e-9},
        )
    except Exception as e:  # noqa: BLE001 - counted failure, see caller
        logger.warning(f"[kmeansregime] optimizer failed ({e}); no weights")
        return None
    if sol.success and np.all(np.isfinite(sol.x)):
        w = np.clip(sol.x, 0, 1)
        s = w.sum()
        if s > 1e-12:
            return w / s
    # Unsuccessful result (or degenerate weights): no weights. The caller
    # substitutes equal weights for the regime explicitly and counts it
    # (QF-04) — never a silent fallback.
    logger.warning("[kmeansregime] optimizer unsuccessful; no weights")
    return None


# ============================================================
# K-MEANS REGIME STRATEGY
# ============================================================
class KMeansRegime(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "KMeansRegime":
        key = mode.lower()
        if key not in KMEANSREGIME_MODE_REGISTRY:
            raise ValueError(f"Unknown KMeansRegime registry mode: {mode}")
        cfg = KMEANSREGIME_MODE_REGISTRY[key].copy()
        return KMeansRegime(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="kmeansregime", config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.config = config if config is not None else {}
        t = self.config["tickers"]
        self.assets = [t["eq"], t["bond1"], t["bond2"], t["gold"], t["cash"]]
        self.cash_asset = t["cash"]
        self.mode = mode
        self.investable = sorted(set(self.assets))
        self._regime_info = {}

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, panel: pd.DataFrame, px: pd.DataFrame) -> pd.DataFrame:
        rets_m = month_end(px[self.assets], "last").pct_change(fill_method=None)
        months = rets_m.index

        # backtest starts when all assets have data
        first_valid = max(px[a].dropna().index[0] for a in self.assets)
        start = (first_valid + pd.offsets.MonthBegin(2)).normalize()
        start = months[months >= start][0]

        B = pd.DataFrame(0.0, index=months[months >= start], columns=self.investable)

        # QF-04: regime-optimizer failures are counted and explicit (see
        # OPT_FAIL_MAX_RATE). A failed regime optimization falls back to
        # equal weights for that regime only, and is recorded.
        attempts = 0
        failures = []
        first_signal_year = (pd.Timestamp(TRAIN_START) + pd.DateOffset(years=MIN_TRAIN_YEARS)).year
        for Y in range(first_signal_year, months[-1].year + 1):
            # NOTE: no dropna on rows here — _fit_regimes handles per-window
            # column availability (late-starting series) without lookahead.
            # Trailing window (not expanding): keeps each refit fast and
            # focuses on recent regime structure.
            if not (B.index.year == Y).any():
                continue  # year is before the backtest starts; nothing to set
            win_start = f"{Y - TRAIN_WINDOW_YEARS}-01-31"
            train = panel.loc[win_start : f"{Y - 1}-12-31"]
            if len(train) < 12 * MIN_TRAIN_YEARS:
                continue
            model = _fit_regimes(train)

            # regime-conditional moments from asset history through Dec Y-1
            hist = rets_m.loc[: f"{Y - 1}-12-31"].dropna(how="any")
            grand_mu = hist.mean().values
            regime_w = {}
            if len(hist) <= len(self.assets):
                # QF-10: too few months where all assets overlap to estimate
                # a covariance (np.cov on 1 row is not n x n). Hold equal
                # weight explicitly instead of crashing inside the optimizer.
                logger.warning(
                    "[kmeansregime] %d: only %d months of joint asset "
                    "history (need > %d); using equal weight for all regimes",
                    Y,
                    len(hist),
                    len(self.assets),
                )
                eq_w = np.full(len(self.assets), 1.0 / len(self.assets))
                regime_w = {r: eq_w for r in range(model["k"])}
            grand_cov = np.cov(hist.values, rowvar=False)
            for r in range(model["k"] if not regime_w else 0):
                idx = model["labels"][model["labels"] == r].index
                sub = hist.loc[hist.index.intersection(idx)]
                if len(sub) >= MIN_REGIME_MONTHS:
                    mu = MU_SHRINK * sub.mean().values + (1 - MU_SHRINK) * grand_mu
                    sc = np.cov(sub.values, rowvar=False)
                    cov = (1 - COV_SHRINK) * sc + COV_SHRINK * np.diag(np.diag(sc))
                    rf = float(sub[self.cash_asset].mean())
                else:
                    mu, cov = grand_mu, grand_cov
                    rf = float(hist[self.cash_asset].mean())
                attempts += 1
                w_r = _max_sharpe(mu, cov, rf)
                if w_r is None:
                    failures.append((Y, r))
                    w_r = np.full(len(self.assets), 1.0 / len(self.assets))
                regime_w[r] = w_r

            self._regime_info[Y] = {
                "k": model["k"],
                "silhouette": model["silhouette"],
                "n_labels": model["labels"].value_counts().to_dict(),
            }

            for m in B.index[B.index.year == Y]:
                if m not in panel.index or panel.loc[m].isna().any():
                    # missing macro -> hold previous month's weights
                    prev = B.index[B.index < m]
                    if len(prev):
                        B.loc[m] = B.loc[prev[-1]].values
                    else:
                        B.loc[m, self.cash_asset] = 1.0
                    continue
                r = _assign(model, panel.loc[m])
                w = regime_w[r]
                for a, wi in zip(self.assets, w, strict=False):
                    B.loc[m, a] = wi

        self._opt_failures = failures
        self._opt_attempts = attempts
        if failures:
            logger.warning(
                f"[kmeansregime] optimizer failed on {len(failures)}/{attempts} regime optimizations "
                f"({failures}); failed regimes use equal weights"
            )
            per_year = {}
            for yy, _r in failures:
                per_year[yy] = per_year.get(yy, 0) + 1
            for yy, n_fail in per_year.items():
                if n_fail >= self._regime_info[yy]["k"]:
                    raise RuntimeError(
                        f"[kmeansregime] optimizer failed for every regime in {yy}; failing loudly per QF-04"
                    )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[kmeansregime] optimizer failed on {len(failures)}/{attempts} regime optimizations "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-04"
                )

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, panel: pd.DataFrame, px: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        px = px[self.investable].sort_index()
        B_m = self._compute_monthly_weights(panel, px)
        px = px.loc[B_m.index[0] - pd.offsets.MonthBegin(1) :]

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined_index = B_m.index.union(px.index).sort_values()
        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. Do NOT pre-shift here.
        B_d = B_m.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"KMeansRegime daily weights do not sum to 1.0; first bad: {daily_sums.loc[active].index[bad][0]}"
                )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(getattr(self, "_opt_failures", []))
        res.opt_failure_dates = [f"{y}-regime{r}" for (y, r) in getattr(self, "_opt_failures", [])]
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        panel, px = _load_inputs()
        return self.run_daily_direct(panel, px)


# ============================================================
# MAIN
# ============================================================
def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in KMEANSREGIME_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = KMeansRegime.from_registry(mode)
            res = algo.run()
            active = res.B.sum(axis=1) > 1e-12
            first_active = active[active].index[0]
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
            equity = (1 + rets).cumprod()
            s = compute_stats(equity)
            print(
                f"  Window {equity.index[0].date()} -> {equity.index[-1].date()} | "
                f"CAGR {s['CAGR']:.2%} | Sharpe {s['Sharpe']:.2f} | "
                f"MaxDD {s['MaxDD']:.2%}"
            )
            ks = sorted({v["k"] for v in algo._regime_info.values()})
            print(f"  k chosen over refits: {ks}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(equity.index[0].date()),
                    "end": str(equity.index[-1].date()),
                    "k_values": ",".join(map(str, ks)),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "error": str(e)})
    out = os.path.join(DATA, "kmeansregime_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
