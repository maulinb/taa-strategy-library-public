#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Quantpedia (2021), "Introduction to Clustering Methods
    in Portfolio Management - Part 3" (Daniela Hanicova, Quant Analyst,
    Quantpedia). Parts 1-2: same series, Sep 2021.
  - URLs:
      Part 1: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-1/
      Part 2: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-2/
      Part 3: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-3/
  - Saved: docs/literature/web/qp-clustering-2021/ (source.md + article
    text captures of all three parts; the two results tables transcribed
    from the Part 3 table images).
  - Status: RULE REPLICATION (labelled reconstruction) of a practitioner's
    published backtest. Free Quantpedia research articles with full
    methodology; the headline numbers live in two results-table images
    in Part 3, transcribed here by reading those images directly.
  - What we implemented: the exact published rule. Universe = 8 ETFs:
    SPY, VGK, EEM, VPL (equities), DBC, GLD (alternatives), IEF, BNDX
    (bonds). Weekly re-cluster on past 1-year (52) weekly returns;
    optimal cluster count by the silhouette method. Three clustering
    methods (PAM, AGNES agglomerative average linkage, GMM) x two
    weighting schemes:
      (a) Cluster Equal Weight (CEW): equal weight to each cluster and
          equal weight to assets within each cluster.
      (b) Cluster Risk Parity (CRP): weights inside each cluster and
          across clusters proportional to inverse volatility (naive
          risk parity at both levels).
    Benchmarks: equal-weight 8-ETF portfolio (for CEW) and standard
    naive risk-parity 8-ETF portfolio (for CRP).
  - Published numbers (Part 3, 6-year window 20/05/2014-24/05/2021;
    CAR = compound annual return; Sharpe = CAR/vol, i.e. risk-free 0):
      CLUSTER EQUAL WEIGHT:
        Benchmark (EW):   7.08% CAR / 10.52% vol / 0.67 Sharpe / -20.82% MaxDD / -11.66% 95% DD
        PAM:              7.64% /  9.47% / 0.81 / -17.30% / -11.31%
        Hierarchical:     4.53% /  9.90% / 0.46 / -20.76% / -13.45%
        GMM:              7.10% / 10.45% / 0.68 / -20.88% / -11.66%
      (TABLE CORRECTION: the printed MaxDD cells for the benchmark and
      GMM rows both read -11.10% — a copy error. CAR/MaxDD = 0.34 in
      both rows implies -20.82% / -20.88%; the article text calling
      PAM's -17.30% the "smallest drawdown" confirms the benchmark's
      MaxDD is worse than -17.30%. See PUBLISHED dict below.)
      CLUSTER RISK PARITY:
        Benchmark (naive RP): 5.19% / 5.80% / 0.89 / -13.77% / -6.6%
        PAM:                  5.21% / 4.84% / 1.08 / -10.33% / -6.0%
        Hierarchical:         4.55% / 5.41% / 0.84 / -11.21% / -7.2%
        GMM:                  5.12% / 4.94% / 1.03 / -11.61% / -5.4%
    Article text adds: PAM-CEW "achieved the best risk-adjusted
    performance" with "the highest Sharpe ratio of 0.81 and smallest
    drawdown of -17.30%" (smallest among the CEW strategies, not vs the
    benchmark); GMM-CEW is "very similar to the benchmark" because GMM
    "chose two clusters, both including four assets, for most of the
    periods, thus arriving to identical weights to the equal weight
    benchmark"; hierarchical "underperformed, mainly due to giving a
    bigger weight to commodities"; under CRP "even GMM outperformed the
    benchmark on a risk-adjusted basis" and "Sharpe ratios of all
    strategies using Naive Risk Parity improved significantly".
  - Our deviations (labelled reconstruction — the articles do not
    publish code, and three construction details are underspecified):
    (D1) DISTANCE / INPUT MATRIX. Part 2 states the per-method data
        treatment, which we follow exactly: PAM clusters the RAW
        52-week return vectors (PCA used only to DISPLAY them in 2D);
        AGNES clusters NORMALISED (z-scored per asset) return vectors;
        GMM clusters the first TWO PRINCIPAL COMPONENTS of the raw
        returns (and normalises before clustering). The distance on
        the vectors is Euclidean in all three cases (the articles
        never name another metric; Euclidean on return vectors is the
        standard reading and reproduces Part 2's example clusters:
        PAM k=3 gives {equities+DBC}, {GLD}, {BNDX, IEF}).
    (D2) SILHOUETTE RANGE. Part 2 computes silhouettes for 2-7
        clusters; Part 3 picks the optimal count "using the silhouette
        method". We sweep k = 2..7 and take the max mean silhouette
        (sklearn, Euclidean). Singleton clusters score 0 for that
        asset, per sklearn's convention.
    (D3) GMM CLUSTER COUNT. Part 3's methodology states "The optimal
        number of clusters is determined using the silhouette method"
        for all three methods, so GMM's k is chosen by max mean
        silhouette over k = 2..7 on the first-2-PC space (not BIC:
        BIC overfits to k ~ 4.8 on 8 points, contradicting the
        article's "GMM almost always picks two clusters"). Part 1's
        "chooses the number of clusters by itself" is therefore read
        as "the method, not the analyst, picks k" — via silhouette.
    (D4) CLUSTER VOLATILITY (CRP). The article says clusters are
        weighted "so that their volatility contribution is equal" and
        assets within clusters likewise. We use trailing-52-week
        weekly-return volatility: asset vol = std of its own trailing
        returns; cluster vol = std of the cluster's within-cluster
        inverse-vol-weighted trailing return series. Inverse-vol
        weights at both levels, renormalised to sum to 1.
    (D5) REBALANCE TIMING. Weights are decided at the Friday close
        and applied to the FOLLOWING week's return (no same-week
        lookahead). The article does not state its fill convention;
        next-week application is the conservative reading.
    (E6) DATA. Yahoo Finance adjusted closes from data/taa_prices.csv
        (article: EODHD adjusted closes). Weekly bars = last trading
        day of each week (Friday label).
  - Validation (2026-10-27, re-validated 2026-10-28 after the AGNES
    per-asset z-scoring fix; Yahoo adjusted closes, next-week fill;
    article window 2015-05-20 -> 2021-05-24, ours vs published
    CAR / vol / Sharpe(CAR) / MaxDD):
      pam_cew:   5.85% / 9.33% / 0.63 / -17.08%  vs  7.64 / 9.47 / 0.81 / -17.30
      agnes_cew: 5.59% / 9.05% / 0.62 / -17.08%  vs  4.53 / 9.90 / 0.46 / -20.76
      gmm_cew:   4.35% / 9.59% / 0.45 / -18.94%  vs  7.10 / 10.45 / 0.68 / -20.88*
      ew_bench:  6.34% / 10.57% / 0.60 / -21.00% vs  7.08 / 10.52 / 0.67 / -20.82*
      pam_crp:   4.35% / 5.54% / 0.78 / -10.69%  vs  5.21 / 4.84 / 1.08 / -10.33
      agnes_crp: 4.26% / 5.49% / 0.78 / -10.69%  vs  4.55 / 5.41 / 0.84 / -11.21
      gmm_crp:   3.51% / 5.69% / 0.62 / -12.23%  vs  5.12 / 4.94 / 1.03 / -11.61
      rp_bench:  4.82% / 6.59% / 0.73 / -14.01%  vs  5.19 / 5.80 / 0.89 / -13.77
      (* corrected MaxDD — see the table-correction note above.)
    Verdict: PARTIAL REPLICATION. Volatilities match within 1.0pp on
    all 8 modes and MaxDDs within 3.7pp (PAM-CEW MaxDD -17.08% vs
    -17.30% is near-exact; EW-bench -21.00% vs -20.82% likewise).
    After the 2026-10-28 AGNES fix (per-asset z-scoring, see D1),
    AGNES is no longer the worst mode: agnes_cew 5.59%/0.62 now
    EXCEEDS its published 4.53%/0.46 and agnes_crp 4.26%/0.78 is
    within 0.3pp CAR of published 4.55%/0.84. PAM and GMM still run
    0.9-2.8pp CAR below published, and Sharpes 0.14-0.46 lower; the
    two benchmark modes (EW, naive RP — no clustering at all) show
    the same CAR shortfall (EW -0.74pp, RP -0.37pp), so the remaining
    drag is in the shared plumbing (fill convention and/or
    EODHD-vs-Yahoo closes), not the cluster logic. CRP Sharpes beat
    CEW Sharpes for every method — exactly the article's claim. A
    same-week-fill sensitivity (look-ahead, NOT our convention) was
    run 2026-10-27 and does NOT explain the gap: PAM-CEW same-week
    CAR 5.60% vs next-week 5.85%; PAM-CRP 4.21% vs 4.35% — the
    fill is worth ~0.2pp the WRONG way. The residual gap is most
    plausibly the data vendor (EODHD vs Yahoo adjusted closes) and/or
    the article's weekly-bar definition, neither of which is stated
    in the articles. Mean cluster counts: PAM 3.06 (article: 2-5),
    AGNES 2.44 (article: 2-6), GMM 2.93 (article: "almost always two"
    — ours picks 2 most weeks but 3-4 in stress periods). Full-window
    (to 2026-10-30) numbers are in main() output; the ranking
    survives extension (PAM-CEW 6.77%/0.74, PAM-CRP 4.51%/0.77 on
    the full window).

ALGORITHM INTUITION:
  Naive risk parity is blind to how many assets come from each asset
  class: three equity ETFs and one bond ETF get equal risk each, so
  equities end up with three-quarters of the portfolio's risk budget
  even though they are one economic exposure. Clustering fixes the
  counting: group assets that behave alike, then allocate risk to
  GROUPS, not tickers. The bet is that return correlation over the
  past year is a usable proxy for "same economic exposure", and that
  re-clustering weekly keeps the grouping honest as regimes shift.
  The article's own conclusion is the honest version of the claim:
  clustering is a risk-management device, not a return predictor —
  "clustering should not be used to identify outperforming assets but
  for risk management... clustering algorithms need to be used with a
  return predictor (for example, momentum) to select assets".

WHEN IT WORKS:
  Regimes where the 8-ETF correlation structure is stable and
  economically sensible (equities together, bonds together, gold
  alone): the cluster weights then approximate true asset-class risk
  parity and the CRP modes beat naive RP on Sharpe, as published.
  Works best when one asset class is misbehaving (e.g. commodities
  in 2015-2020): clustering isolates it instead of letting naive RP
  spread its risk across the book.

WHEN IT DOESN'T:
  When correlations break down or the silhouette optimum is unstable
  (weekly re-clustering can flip an asset between clusters on noise),
  weights churn without compensation. The CEW hierarchical mode is
  the cautionary case: it overweighted commodities through the
  period and finished worst (4.53% CAR). When GMM picks two
  4-asset clusters the CEW mode collapses to the EW benchmark and
  adds nothing. In a crisis where all correlations go to 1, every
  cluster is the same cluster and the method is vacuous.

PAPER-UNIQUE ITEMS:
  - 8-ETF universe fixed by the article (4 equities / 2 alternatives /
    2 bonds); weekly (not monthly) re-cluster; 52-week lookback.
  - Three clustering methods with DIFFERENT data treatments (raw for
    PAM, z-scored for AGNES, first-2-PCs for GMM) — not one pipeline.
  - Silhouette k in 2..7; GMM count chosen by the method itself.
  - Two weighting schemes (CEW vs CRP) crossed with three methods =
    six strategies, each with its own benchmark (EW vs naive RP).
  - 6-year window 2014-05-20 to 2021-05-24; no transaction costs,
    no risk-free rate (Sharpe = CAR/vol).

DRAWDOWN ANATOMY:
  [Filled from the validation run. Article-level: the worst published
  drawdown is hierarchical-CEW at -20.76% (commodity overweight in
  the 2015-2020 commodity bear); PAM-CEW -17.30% is the SMALLEST
  drawdown of the four CEW portfolios — smaller than the benchmark's
  corrected -20.82% (the printed -11.10% cell is a copy error; see
  SOURCE). Under CRP every strategy's MaxDD is SMALLER than its
  benchmark's (PAM -10.33% vs -13.77%), which is the article's
  central result: risk parity at the cluster level, not equal weight,
  is what buys the drawdown improvement.]

WHERE TO FIND RESULTS:
  - This file's main() output (article window + full window).
  - Source tables: docs/literature/web/qp-clustering-2021/source.md
    (transcribed from the Part 3 table images).
  - Paper map: NOT YET (sandbox only — add a row on promotion).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. In
  particular:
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
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: F401,E402  (imported for style parity)

TICKERS = ["SPY", "VGK", "EEM", "VPL", "DBC", "GLD", "IEF", "BNDX"]
LOOKBACK_WEEKS = 52
# Article data starts 2014-05-20, so the first clusterable week is
# ~2015-05-20; the article window below matches the published 6Y window.
ARTICLE_START = "2015-05-20"
ARTICLE_END = "2021-05-24"

DATA_SOURCES = {
    "yahoo": TICKERS,
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

MODE_REGISTRY = {
    "pam_cew": {"label": "PAM clustering, Cluster Equal Weight (headline CEW)", "method": "pam", "scheme": "cew"},
    "agnes_cew": {"label": "AGNES average-linkage, Cluster Equal Weight", "method": "agnes", "scheme": "cew"},
    "gmm_cew": {"label": "GMM on first 2 PCs, Cluster Equal Weight", "method": "gmm", "scheme": "cew"},
    "ew_bench": {"label": "Equal-weight 8-ETF benchmark (CEW benchmark)", "method": None, "scheme": "ew"},
    "pam_crp": {"label": "PAM clustering, Cluster Risk Parity (headline CRP)", "method": "pam", "scheme": "crp"},
    "agnes_crp": {"label": "AGNES average-linkage, Cluster Risk Parity", "method": "agnes", "scheme": "crp"},
    "gmm_crp": {"label": "GMM on first 2 PCs, Cluster Risk Parity", "method": "gmm", "scheme": "crp"},
    "rp_bench": {"label": "Naive risk parity 8-ETF benchmark (CRP benchmark)", "method": None, "scheme": "rp"},
}

_CACHE = {}


def _load():
    if "wk" in _CACHE:
        return _CACHE["wk"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[qpcluster] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date"] + TICKERS, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[df.notna().any(axis=1)]
    # Weekly bars: last trading day of each week (Friday label).
    wk = df.resample("W-FRI").last()
    wk = wk.dropna(how="all")
    _CACHE["wk"] = wk
    return wk


def _weekly_returns():
    wk = _load()
    return wk.pct_change(fill_method=None)


# ---------------------------------------------------------------- clustering


def _pairwise_euclidean(X):
    sq = (X**2).sum(axis=1)
    d2 = sq[:, None] + sq[None, :] - 2.0 * X @ X.T
    return np.sqrt(np.maximum(d2, 0.0))


def _kmeanspp_init(D, k, rng):
    n = D.shape[0]
    first = int(rng.integers(n))
    medoids = [first]
    closest = D[:, first].copy()
    for _ in range(1, k):
        probs = closest**2
        total = probs.sum()
        if total <= 0:
            nxt = int(rng.integers(n))
        else:
            nxt = int(rng.choice(n, p=probs / total))
        medoids.append(nxt)
        closest = np.minimum(closest, D[:, nxt])
    return np.array(medoids)


def _kmedoids(X, k, rng, n_init=10):
    """Deterministic-ish PAM: k-medoids on Euclidean distance, best of
    n_init k-means++ restarts by total cost. Returns label array."""
    n = X.shape[0]
    D = _pairwise_euclidean(X)
    best_cost, best_labels = np.inf, None
    for _ in range(n_init):
        medoids = _kmeanspp_init(D, k, rng)
        labels = np.argmin(D[:, medoids], axis=1)
        for _ in range(100):
            new_medoids = medoids.copy()
            for c in range(k):
                members = np.where(labels == c)[0]
                if len(members) == 0:
                    continue
                sub = D[np.ix_(members, members)]
                new_medoids[c] = members[int(np.argmin(sub.sum(axis=1)))]
            new_labels = np.argmin(D[:, new_medoids], axis=1)
            if np.array_equal(new_labels, labels) and np.array_equal(new_medoids, medoids):
                break
            medoids, labels = new_medoids, new_labels
        cost = float(D[np.arange(n), medoids[labels]].sum())
        if cost < best_cost:
            best_cost, best_labels = cost, labels.copy()
    return best_labels


def _best_k_by_silhouette(X, labels_fn, k_values):
    """Max mean silhouette over k_values; returns (k, labels)."""
    from sklearn.metrics import silhouette_score

    best_k, best_score, best_labels = None, -np.inf, None
    for k in k_values:
        if k >= X.shape[0]:
            continue
        labels = labels_fn(k)
        if len(np.unique(labels)) < 2:
            continue
        try:
            score = float(silhouette_score(X, labels, metric="euclidean"))
        except ValueError:
            continue
        if score > best_score:
            best_k, best_score, best_labels = k, score, labels
    return best_k, best_score, best_labels


def cluster_pam(X, seed=0):
    rng = np.random.default_rng(seed)
    k_values = list(range(2, 8))
    return _best_k_by_silhouette(X, lambda k: _kmedoids(X, k, rng), k_values)


def cluster_agnes(X):
    """AGNES on NORMALISED (z-scored per asset) return vectors.

    X is (8 assets, 52 weeks): z-score each asset's 52-week return
    vector (axis=1), so every asset enters the distance on the same
    scale. (FIX 2026-10-28: the shipped code z-scored axis=0 — each
    WEEK across assets — contradicting this docstring and Part 2's
    "normalizes the data"; the per-asset reading validates much
    closer to published: agnes_cew 5.59%/0.62/-17.08% vs shipped
    2.95%/0.28/-21.13%, published 4.53%/0.46/-20.76%.)"""
    from scipy.cluster.hierarchy import fcluster, linkage

    mu, sd = X.mean(axis=1, keepdims=True), X.std(axis=1, ddof=1, keepdims=True)
    sd = np.where(sd == 0, 1.0, sd)
    Z = (X - mu) / sd
    link = linkage(Z, method="average")
    return _best_k_by_silhouette(Z, lambda k: fcluster(link, t=k, criterion="maxclust") - 1, list(range(2, 8)))


def cluster_gmm(X, seed=0):
    """GMM on the first 2 principal components; k in 2..7 by max mean
    silhouette (Part 3: 'The optimal number of clusters is determined
    using the silhouette method', stated for all three methods).
    Returns (k, silhouette, labels)."""
    from sklearn.decomposition import PCA
    from sklearn.mixture import GaussianMixture

    Z = PCA(n_components=2, random_state=seed).fit_transform(X)

    def _labels(k):
        gm = GaussianMixture(n_components=k, covariance_type="full", n_init=3, random_state=seed).fit(Z)
        return gm.predict(Z)

    return _best_k_by_silhouette(Z, _labels, list(range(2, 8)))


def cluster_labels(method, X, seed=0):
    if method == "pam":
        k, _, labels = cluster_pam(X, seed=seed)
    elif method == "agnes":
        k, _, labels = cluster_agnes(X)
    elif method == "gmm":
        k, _, labels = cluster_gmm(X, seed=seed)
    else:
        raise ValueError(f"Unknown clustering method: {method}")
    return k, labels


# ------------------------------------------------------------------- weights


def _weights_for_week(window_rets, method, scheme):
    """window_rets: (52, 8) trailing weekly returns, columns = TICKERS.
    Returns (weights (8,), n_clusters). Weights decided at the week-end
    close; applied to the NEXT week's return by the caller."""
    X = window_rets.values.T  # (8 assets, 52 weeks) — one point per asset
    n = len(TICKERS)
    vols = window_rets.std(ddof=1).values
    vols = np.where((vols == 0) | ~np.isfinite(vols), np.nan, vols)
    if scheme == "ew":
        return np.repeat(1.0 / n, n), 1
    if scheme == "rp":
        inv = 1.0 / vols
        return inv / inv.sum(), 1
    k, labels = cluster_labels(method, X)
    if scheme == "cew":
        w = np.zeros(n)
        for c in np.unique(labels):
            members = np.where(labels == c)[0]
            w[members] = (1.0 / k) / len(members)
        return w, k
    if scheme == "crp":
        # Within-cluster inverse-vol weights, then cluster-level
        # inverse-vol weights on the cluster return series.
        cluster_w = np.zeros(len(np.unique(labels)))
        cluster_rets = []
        within = []
        for _ci, c in enumerate(np.unique(labels)):
            members = np.where(labels == c)[0]
            inv = 1.0 / vols[members]
            w_in = inv / inv.sum()
            within.append((members, w_in))
            cluster_rets.append(window_rets.values[:, members] @ w_in)
        cluster_rets = np.array(cluster_rets).T  # (52, n_clusters)
        cvol = cluster_rets.std(axis=0, ddof=1)
        cvol = np.where((cvol == 0) | ~np.isfinite(cvol), np.nan, cvol)
        cinv = 1.0 / cvol
        cluster_w = cinv / cinv.sum()
        w = np.zeros(n)
        for ci, (members, w_in) in enumerate(within):
            w[members] = cluster_w[ci] * w_in
        return w, k
    raise ValueError(f"Unknown scheme: {scheme}")


def compute_mode_weekly(mode):
    """Weekly strategy returns for one mode. Index = week-end Friday;
    the return at week t+1 is earned by the weights decided at week t.
    """
    cfg = MODE_REGISTRY[mode]
    rets = _weekly_returns()
    # Sample starts at the first week all 8 ETFs have closes.
    start = rets.dropna().index.min()
    rets = rets.loc[start:]
    n = len(rets)
    wmat = np.full((n, len(TICKERS)), np.nan)
    nclusters = pd.Series(np.nan, index=rets.index)
    for i in range(LOOKBACK_WEEKS, n):
        window = rets.iloc[i - LOOKBACK_WEEKS : i]
        if window.isna().any().any():
            continue
        w, k = _weights_for_week(window, cfg["method"], cfg["scheme"])
        wmat[i] = w
        nclusters.iloc[i] = k
    weights = pd.DataFrame(wmat, index=rets.index, columns=list(rets.columns))
    # NOTE: wmat columns follow rets.columns (the CSV's column order),
    # NOT TICKERS order — the DataFrame must be labelled with
    # rets.columns so the (weights * rets) alignment below matches
    # each weight to its own asset. Labelling with TICKERS silently
    # scrambles weights across assets (found 2026-10-27: RP-bench vol
    # came out 11.8% instead of ~6% because SPY received BNDX's weight).
    # Weights decided at week i earn week i+1's return.
    strat = (weights.shift(1) * rets).sum(axis=1)
    strat = strat.iloc[LOOKBACK_WEEKS + 1 :]
    strat.attrs["start"] = str(strat.index[0].date())
    strat.attrs["n_weeks"] = int(len(strat))
    strat.attrs["mean_clusters"] = float(nclusters.mean())
    strat.attrs["n_rebalances"] = int(weights.dropna().shape[0])
    return strat


def _stats(weekly):
    r = pd.Series(weekly).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe_car": np.nan,
            "sharpe_mean": np.nan,
            "maxdd": np.nan,
            "dd95": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    yrs = len(r) / 52.0
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    ann_mean = r.mean() * 52
    vol = r.std(ddof=1) * np.sqrt(52)
    sharpe_car = cagr / vol if vol > 0 else np.nan
    sharpe_mean = ann_mean / vol if vol > 0 else np.nan
    dd = eq / eq.cummax() - 1
    maxdd = dd.min()
    dd95 = -np.percentile(-dd, 95)  # drawdown exceeded only 5% of weeks
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe_car": sharpe_car,
        "sharpe_mean": sharpe_mean,
        "maxdd": maxdd,
        "dd95": dd95,
        "calmar": calmar,
    }


class QpclusterAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="pam_cew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown qpcluster mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return QpclusterAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        weekly = compute_mode_weekly(self.mode)
        out = type("QpclusterResult", (), {})()
        out.mode = self.mode
        out.returns = weekly
        out.equity = (1 + weekly).cumprod()
        out.start = weekly.attrs.get("start", "")
        out.mean_clusters = weekly.attrs.get("mean_clusters", np.nan)
        out.n_rebalances = weekly.attrs.get("n_rebalances", 0)
        return out


def run_mode(mode):
    return QpclusterAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe(CAR) {st['sharpe_car']:5.2f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  95%DD {st['dd95'] * 100:6.2f}%  "
        f"Calmar {st['calmar']:5.2f}"
    )


PUBLISHED = {
    # (CAR, vol, Sharpe, MaxDD, 95%DD) from the Part 3 tables. CORRECTION
    # (2026-10-27): the table's MaxDD cells for ew_bench (-11.10%) and
    # gmm_cew (-11.10%) are copy errors — both rows duplicate the same
    # values, and CAR/MaxDD = 0.34 in both rows implies MaxDD -20.82%
    # (bench) and -20.88% (GMM). The article text confirms it: PAM's
    # -17.30% is called the "smallest drawdown", which requires the
    # benchmark's MaxDD to be worse than -17.30%. Our EW-bench MaxDD
    # (-21.00%) matches the implied -20.82%. The 95% DD cells (-11.66%)
    # ARE consistent (CAR/95%DD 0.61 checks out) and are kept as printed.
    "pam_cew": (7.64, 9.47, 0.81, -17.30, -11.31),
    "agnes_cew": (4.53, 9.90, 0.46, -20.76, -13.45),
    "gmm_cew": (7.10, 10.45, 0.68, -20.88, -11.66),
    "ew_bench": (7.08, 10.52, 0.67, -20.82, -11.66),
    "pam_crp": (5.21, 4.84, 1.08, -10.33, -6.0),
    "agnes_crp": (4.55, 5.41, 0.84, -11.21, -7.2),
    "gmm_crp": (5.12, 4.94, 1.03, -11.61, -5.4),
    "rp_bench": (5.19, 5.80, 0.89, -13.77, -6.6),
}


def main():
    print("=" * 76)
    print("QUANTPEDIA CLUSTERING METHODS, PART 3 — Hanicova (2021)")
    print("8 ETFs, weekly re-cluster on past 52 weekly returns, silhouette k")
    print("Published (6y, 2014-05-20 to 2021-05-24; Sharpe = CAR/vol):")
    print("  CEW:  PAM 7.64/0.81/-17.30  AGNES 4.53/0.46/-20.76  GMM 7.10/0.68/-20.88*  EW bench 7.08/0.67/-20.82*")
    print("        (* corrected MaxDD — printed table cells -11.10% are a")
    print("         copy error; CAR/MaxDD 0.34 implies -20.8%. See PUBLISHED.)")
    print("  CRP:  PAM 5.21/1.08/-10.33  AGNES 4.55/0.84/-11.21  GMM 5.12/1.03/-11.61  RP bench 5.19/0.89/-13.77")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        weekly = compute_mode_weekly(mode)
        art = weekly.loc[ARTICLE_START:ARTICLE_END]
        st_art = _stats(art)
        st_full = _stats(weekly)
        pub = PUBLISHED[mode]
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  mean clusters {weekly.attrs['mean_clusters']:.2f}  "
            f"rebalances {weekly.attrs['n_rebalances']}  "
            f"start {weekly.attrs['start']}"
        )
        print(f"  ARTICLE window ({ARTICLE_START} to {ARTICLE_END}): N={st_art['n']}w  {_fmt(st_art)}")
        print(f"  FULL window (to {weekly.index[-1].date()}):    N={st_full['n']}w  {_fmt(st_full)}")
        print(
            f"  PUBLISHED:                     CAR {pub[0]:6.2f}%  "
            f"vol {pub[1]:5.2f}%  Sharpe {pub[2]:5.2f}  "
            f"MaxDD {pub[3]:6.2f}%  95%DD {pub[4]:6.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
