#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TAA with Macro Regime Detection, 2025 version — Oliveira et al. (2025)
modified k-means on FRED macro data -> regime-conditional moments.

SOURCE:
  - Paper: Daniel Cunha Oliveira, Dylan Sandfelder, Andre Fujita,
    Xiaowen Dong & Mihai Cucuringu, "Tactical Asset Allocation with
    Macroeconomic Regime Detection", arXiv:2503.11499 [q-fin.PM] (Mar 2025).
  - Replication status: LABELED RECONSTRUCTION. The modified-k-means
    algorithm, the probability heuristic, the transition-matrix forecast,
    the naive regime-conditional forecaster and the mixed position sizer
    are implemented from the open arXiv text (v2). The macro panel is a
    labeled subset (see deviations).
  - What the paper does:
    (1) 127 FRED-MD variables (group 6 = interest/exchange rates excluded),
        t-code stationarity transforms, standardization, PCA to 95%
        variance (61 components);
    (2) MODIFIED K-MEANS: k-means(l2, k=2) -> the SMALLER cluster is
        Regime 0 ("outlier/economic difficulty" months); k-means(cosine,
        k=5, elbow) on the remaining months -> Regimes 1..5;
    (3) probabilistic assignments from centroid distances,
        P(C_i) = (1 - d_i/sum d_j) / sum_m(1 - d_m/sum d_j), with the
        Regime-0 mass re-scaled as P_R0 = -P_max * log2(1 - P(Regime 0))
        and renormalized;
    (4) regime transition matrix E from hard labels; next-month regime
        distribution p~_{t+1} = p~_t' E (Markov iteration);
    (5) NAIVE forecast: expected Sharpe of each ETF conditional on the most
        likely next regime, estimated on same-regime history;
    (6) MIXED (mx) sizing, l=3: long-only top-3 when the predicted regime
        is not Regime 0, long-or-short top-3-by-|forecast| when Regime 0
        (economic difficulty) is predicted; w_j = f_j / sum|f|.
    (7) Walk-forward, 48-month estimation window, 10 ETFs
        (SPY + 9 sector SPDRs), Feb 2000 - Dec 2022.
  - Published: ridge_lo_3 Sharpe 1.505 (best); naive_lo_4 Sharpe 1.065,
    MaxDD -6.72%; bl_lo_2 Sharpe 1.177. Our mode `taamacro25` implements the
    paper's parameter-free NAIVE forecaster + mx sizing (the core the paper
    uses to isolate the regime module's value); ridge/BL variants are
    documented but not built. Measured post regime-history leak fix
    (2026-10-13, seed=0, n_init=10): CAGR 8.28%, Sharpe 0.50,
    MaxDD -56.21% (2003-12-31 -> 2026-10-14). SEED SENSITIVITY:
    seeds 1/2 give 6.48%/0.38/-65.62% and 7.77%/0.48/-58.46% (mean:
    7.51%/0.45/-60.10%) — the walk-forward regime detection remains
    seed-sensitive (see deviations).
    Our numbers are measured on our own panel and window and stand alone.
  - Our deviations (all labeled): (a) macro panel: 127 FRED-MD series ->
    ~57 FRED series (FRED-MD group-6 excluded per the paper; the official
    FRED-MD bulk file is bot-blocked (HTTP 403) here, so series are pulled
    individually via fredgraph.csv; IDs/tcodes follow FRED-MD conventions,
    cross-checked against the MIT-licensed klmtseng replication);
    builder data/pull_fredmd_full.py, cache data/fredmd_full.csv via
    data.ensure_cache; (b) clustering window: the paper's 48-month FIXED
    rolling window, refit per signal month (walk-forward, PIT-strict).
    MEASURED CAVEAT (2026-10-13): refitting k-means per 48m window is
    seed-sensitive — seeds 0/1/2 (n_init=10) gave Sharpe 0.50/0.38/0.48
    and MaxDD -56.2%/-65.6%/-58.5% (mean 7.51%/0.45/-60.10% CAGR/Sharpe/
    MaxDD), measured AFTER the 2026-10-13 regime-history leak fix (each
    month's hard label now comes only from the window ending at that
    month, never overwritten by later windows; the pre-fix label
    rewrite let ~4y of future macro data into the same-regime samples).
    The paper fits clustering once on the
    full sample (more stable, but lookahead); an expanding-window variant
    was tested and REVERTED (it stabilized seeds but broke Regime-0
    semantics: R0 predicted ~230/275 months, MaxDD ~-61%). Hungarian
    label-matching across windows is kept as the consistency backstop
    (the paper's "matching clustering" is not detailed in the open text —
    ours is a labeled interpretation);
    (c) standardization+PCA are re-fit per window (causal; the paper fits
    once on the full sample — ours is the stricter PIT-clean choice);
    (d) regime-conditional moments use expanding history (min 12
    same-regime obs, else unconditional); (e) 1-month macro publication
    lag (FRED-MD is released ~1 month after the reference month);
    (f) the k=5 elbow result is taken as given, not re-run per window.
  - Relationship to strategy_kmeansregime.py: that file (the Oliveira QF
    2026 k-means strategy, built concurrently by another worker) implements
    the JOURNAL version from a concept-level spec: annual December refits,
    k by silhouette, growth-sorted labels, max-Sharpe on SPY/IEF/TLT/GLD/
    SHY. THIS file implements the 2025 arXiv WORKING PAPER's distinct,
    fully-specified algorithm: two-layer modified k-means (l2-outlier +
    cosine), probabilistic assignments (eq.1/eq.4), empirical transition
    matrix, Markov next-regime forecast, naive regime-conditional Sharpe
    forecasts, and mixed long-only/long-or-short sizing on 10 sector ETFs.
    Different paper version, different algorithm, different universe —
    NOT duplicates; they are complementary reconstructions.

ALGORITHM INTUITION:
  Asset returns are noisy; macro data is slow-moving and regime-persistent.
  Cluster months by their macro state vector: first peel off the outlier
  months (l2 k-means finds the weird ones — crises look far away in
  Euclidean space), then split "normal" months by the DIRECTION of their
  macro vector (cosine distance ignores magnitude, which l2 already
  homogenized). The result is 6 interpretable regimes (economic difficulty,
  recovery, expansion, stagflation, pre-recession, reflationary boom).
  Because k-means gives hard labels, convert centroid distances into a soft
  regime distribution, push it one step forward through the empirical
  transition matrix, and ask: "conditional on the most likely next regime,
  which ETFs have the best historical Sharpe IN that regime?" Overweight
  those (long-only), except when the crisis regime is predicted — then go
  long-or-short on the strongest signals.

WHEN IT WORKS:
  The paper finds structured regime information improves Sharpe/Sortino/%
  positive across naive, ridge and BL forecasters (ridge gains most:
  p=0.004), with long-only low-dimension (l=2,3) specs best; mx sizing adds
  value exactly in Regime-0 (economic difficulty) months when shorts pay.
  Works when macro regimes are persistent and map cleanly onto sector
  leadership (e.g. reflationary boom -> cyclicals).
  [paper-observed]

WHEN IT DOESN'T:
  Regime information "primarily enhances return generation rather than
  downside risk management" — MaxDD improvements are insignificant in the
  paper. Long-short variants are worse than long-only ("added complexity
  introduces more noise than signal"). Rare regimes have thin samples, so
  conditional estimates are noisy; rapid macro pivots (2020, 2022) arrive
  faster than the 1-month-lagged macro panel can re-cluster.
  [paper-observed]

PAPER-UNIQUE ITEMS:
  - Two-layer clustering: l2 k=2 (smaller = Regime 0) then cosine k=5 on
    the rest; probability heuristic P(C_i) and the P_R0 = -P_max log2(1-P0)
    rescaling; transition matrix E; p~_{t+1} = p~_t' E.
  - Naive forecaster: regime-conditional Sharpe per ETF; mx sizing with
    l=3 (top-3 long-only, or top-3 |forecast| long-or-short in Regime 0).
  - 48-month rolling clustering window (paper spec); 1-month macro
    publication lag; Hungarian centroid matching across windows (labeled).
  - Macro cache: data/fredmd_full.csv via data.ensure_cache (builder
    data/pull_fredmd_full.py); ETFs: SPY,XLB,XLE,XLF,XLI,XLK,XLP,XLU,XLV,XLY
    from data/taa_prices.csv; cash = BIL.
  - Monthly month-end signals, next-trading-day execution (Convention A,
    no pre-shift inside).

DRAWDOWN ANATOMY:
  - Episode: GFC, Sep 2008 -> Aug 2009 (observed). MaxDD -56.21%
    (peak 2008-05-20, trough 2009-05-08); worst month 2008-10 (-17.84%).
    Over the Sep-2008 -> Aug-2009 episode the book lost -45.60%. The book
    was long-only into the crisis and the Regime-0 (economic difficulty)
    prediction arrived with the 1-month macro lag, so the Sep-Oct 2008
    collapse was fully participated; with causal-only regime labels
    (2026-10-13 leak fix) the same-regime Sharpe samples stayed in
    crisis/post-crisis regimes and the forecasts lagged the rebound,
    so the drawdown deepened into May 2009.
    Cause: systemic credit crisis.
    Mechanism: 48-month clustering window + 1-month publication lag =
    slow regime recognition; long-only sizing outside Regime 0 has no
    hedge.
    Lesson: the mx short leg only helps AFTER Regime 0 is predicted;
    expect full participation in the first 1-2 months of any fresh crisis.
    [observed 2003-2026 backtest, seed=0]
  - Episode: Dec 2018 (-11.58% month), Sep 2011 (-11.06%), Jun 2022
    (-10.03%) (observed). Fast risk-off pivots the lagged macro panel
    cannot re-cluster in time; the paper likewise finds regime information
    helps returns more than drawdown control (MaxDD improvements
    insignificant in their tests).
    [observed 2003-2026 backtest, seed=0; seeds 1/2 range to -66% MaxDD —
    see seed-sensitivity caveat in SOURCE]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "taamacro25") — DO NOT
    EDIT (maintained by the map tooling).
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/taamacro25_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Macro data arrives as the whole fredmd_full.csv panel (individual FRED
# series IDs are not loaded by this file), so it is declared under "csv".
DATA_SOURCES = {
    "yahoo": ["SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["fredmd_full.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
FREDMD_PANEL = ensure_cache("fredmd_full.csv")

# ============================================================
# TAAMACRO25 MODE REGISTRY
# ============================================================
TAAMACRO25_MODE_REGISTRY = {
    "taamacro25": {
        "label": "Oliveira et al. 2025: modified k-means macro regimes -> "
        "naive regime-conditional Sharpe + mixed (mx) sizing",
        "tickers": {"cash": "BIL"},
        "universe": ["SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "window": 48,  # rolling clustering window (months)
        "k_cosine": 5,  # elbow result from the paper (fixed)
        "l": 3,  # sizing dimension
        "macro_lag": 1,  # FRED publication lag (months)
        "pca_var": 0.95,
        "seed": 0,  # k-means seed (deterministic; sensitivity tested)
        "expanding": False,  # 48m fixed rolling window = the paper's spec.
        # (An expanding window was tested 2026-10-13: it
        # stabilizes seeds but breaks Regime-0 semantics —
        # R0 predicted in ~230/275 months — and MaxDD
        # worsens to ~-61%. Reverted.)
        "citation": (
            "Oliveira, Sandfelder, Fujita, Dong & Cucuringu (2025) "
            "arXiv:2503.11499: modified k-means (l2 outlier layer + cosine "
            "layer) on FRED-MD -> regime distribution -> Markov forecast "
            "-> naive regime-conditional Sharpe -> mixed long-only / "
            "long-or-short sizing. Published ridge_lo_3 Sharpe 1.505; "
            "naive_lo_4 1.065 / MaxDD -6.72%."
        ),
    },
}

MODE_REGISTRY = TAAMACRO25_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TaaMacro25": ["taamacro25"]}

N_REGIMES = 6  # Regime 0 (outliers) + Regimes 1..5


def load_macro_panel():
    df = pd.read_csv(FREDMD_PANEL, index_col=0)
    df = df.drop(index="TCODE")
    df.index = pd.to_datetime(df.index)
    df = df.sort_index().astype(float)
    # drop the current partial month (resample labels the latest daily
    # observation as month-end; it is not a complete macro month)
    today = pd.Timestamp.today().normalize()
    if (df.index.max().year, df.index.max().month) >= (today.year, today.month):
        df = df.iloc[:-1]
    return df


def _pca95(X, var=0.95, seed=0, n_fixed=20):
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    Xs = StandardScaler().fit_transform(X)
    Xs = np.nan_to_num(Xs, nan=0.0)
    # Fixed component count (labeled): the 95%-variance rule gives 23-24
    # components on this panel but varies window to window, which breaks
    # cross-window centroid matching. n_fixed=20 is the stable choice.
    n = max(2, min(n_fixed, Xs.shape[0] - 1, Xs.shape[1]))
    return PCA(n_components=n, random_state=seed).fit_transform(Xs)


def _prob_from_dist(d):
    """Paper eq. (1): distance -> probability distribution."""
    d = np.asarray(d, dtype=float)
    s = d.sum()
    if not np.isfinite(s) or s <= 0:
        return np.full_like(d, 1.0 / len(d))
    u = 1.0 - d / s
    tot = u.sum()
    if not np.isfinite(tot) or tot <= 0:
        return np.full_like(d, 1.0 / len(d))
    return u / tot


def two_layer_kmeans(Z, k_cos=5, seed=0):
    """Modified k-means: l2 k=2 (smaller -> Regime 0), cosine k=5 (1..5).

    Returns hard labels (0..5), l2 centroids, cosine centroids (unit norm),
    and the outlier mask.
    """
    from sklearn.cluster import KMeans

    km1 = KMeans(n_clusters=2, n_init=10, random_state=seed).fit(Z)
    sizes = np.bincount(km1.labels_, minlength=2)
    out_lab = int(np.argmin(sizes))
    # guard: outlier cluster must be a minority but non-trivial
    frac = sizes[out_lab] / len(Z)
    if frac < 0.02 or frac > 0.35:
        dist = np.linalg.norm(Z - Z.mean(axis=0), axis=1)
        thr = np.percentile(dist, 90)
        out_mask = dist >= thr
    else:
        out_mask = km1.labels_ == out_lab
    Zn = Z[~out_mask]
    nrm = np.linalg.norm(Zn, axis=1, keepdims=True)
    Znn = Zn / np.clip(nrm, 1e-12, None)
    km2 = KMeans(n_clusters=k_cos, n_init=10, random_state=seed).fit(Znn)
    labels = np.zeros(len(Z), dtype=int)
    labels[~out_mask] = km2.labels_ + 1
    cos_c = km2.cluster_centers_.copy()
    cos_c = cos_c / np.clip(np.linalg.norm(cos_c, axis=1, keepdims=True), 1e-12, None)
    return labels, km1.cluster_centers_, cos_c, out_mask


class TaaMacro25(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TaaMacro25":
        key = mode.lower()
        if key not in TAAMACRO25_MODE_REGISTRY:
            raise ValueError(f"Unknown taamacro25 mode: {mode}")
        cfg = TAAMACRO25_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TaaMacro25(
            tickers=tickers,
            mode=key,
            universe=kwargs.pop("universe", cfg["universe"]),
            window=kwargs.pop("window", cfg["window"]),
            k_cosine=kwargs.pop("k_cosine", cfg["k_cosine"]),
            l=kwargs.pop("l", cfg["l"]),
            macro_lag=kwargs.pop("macro_lag", cfg["macro_lag"]),
            pca_var=kwargs.pop("pca_var", cfg["pca_var"]),
            seed=kwargs.pop("seed", cfg.get("seed", 0)),
            expanding=kwargs.pop("expanding", cfg.get("expanding", False)),
            **kwargs,
        )

    def __init__(
        self,
        tickers,
        mode="taamacro25",
        universe=None,
        window=48,
        k_cosine=5,
        l=3,
        macro_lag=1,
        pca_var=0.95,
        seed=0,
        expanding=False,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.universe = list(universe)
        self.window = window
        self.k_cosine = k_cosine
        self.l = l
        self.macro_lag = macro_lag
        self.pca_var = pca_var
        self.seed = seed
        self.expanding = expanding
        self.cash = self.tickers["cash"]
        self.investable = []
        self._regime_hist = {}  # Timestamp -> hard regime label
        self._pred_regime = {}  # signal date -> predicted regime

    def _match_labels(self, prev_cos, cur_cos, prev_out_c, cur_out_c):
        """Hungarian matching of regimes 1..5 across windows (labeled)."""
        from scipy.optimize import linear_sum_assignment

        sim = prev_cos @ cur_cos.T
        ri, ci = linear_sum_assignment(-sim)
        perm = np.zeros(self.k_cosine, dtype=int)
        perm[ci] = ri
        return perm  # cur label j (1-based) -> prev label perm[j-1]+1

    def _compute_monthly_weights(self, px_daily, macro):
        uni = [t for t in self.universe if t in px_daily.columns]
        td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        px_m = px_daily[uni].reindex(td)
        rets_m = px_m.pct_change(fill_method=None)

        # month-end macro index aligned to trading-day labels
        macro_me = macro.copy()
        macro_me.index = macro_me.index.to_period("M")

        cols = uni + [self.cash]
        B = pd.DataFrame(0.0, index=td, columns=cols)
        self.investable = cols
        # trading-day month-end per calendar month (for regime-history keys)
        td_by_per = {d.to_period("M"): d for d in td}

        W, L = self.window, self.l
        etf_start = max(px_m[c].dropna().index.min() for c in uni)
        first_signal = max(
            etf_start + pd.DateOffset(months=60),
            macro.index[W + self.macro_lag - 1],
        )
        prev_cos = None
        prev_out_c = None

        for rdate in td:
            if rdate < first_signal:
                continue
            per = rdate.to_period("M")
            # latest macro month usable under the publication lag
            m_end = (per - self.macro_lag).to_timestamp("M")
            if self.expanding:
                # all macro history <= m_end (causal; stabilizes clustering)
                win_idx = macro_me.index[macro_me.index <= m_end.to_period("M")]
            else:
                win_idx = pd.period_range(end=m_end.to_period("M"), periods=W, freq="M")
            Xw = macro_me.reindex(win_idx).to_numpy(dtype=float)
            if not np.isfinite(Xw).all():
                continue
            Z = _pca95(Xw, var=self.pca_var, seed=self.seed)
            labels, c_l2, c_cos, out_mask = two_layer_kmeans(Z, k_cos=self.k_cosine, seed=self.seed)

            # --- label matching across windows (consistency over time) ---
            # Regime-0 centroid = l2 centroid nearest the outlier months
            z_out = Z[out_mask].mean(axis=0) if out_mask.any() else Z.mean(axis=0)
            out_c = c_l2[int(np.argmin(np.linalg.norm(c_l2 - z_out, axis=1)))]
            if prev_cos is not None:
                perm = self._match_labels(prev_cos, c_cos, prev_out_c, out_c)
                remap = np.zeros(N_REGIMES, dtype=int)
                remap[0] = 0
                for j in range(self.k_cosine):
                    remap[j + 1] = int(perm[j]) + 1
                labels = remap[labels]
                c_cos = c_cos[np.argsort(perm)]
            prev_cos, prev_out_c = c_cos, out_c

            # Record the hard label for the window's LAST month only
            # (causal: month m's label must come from the window ending at
            # m; recording the full window would rewrite month m's label
            # from windows ending up to ~4 years later, leaking future
            # macro data into the "same-regime" samples of the naive
            # forecaster). Never overwrite a previously recorded label.
            # Keys are trading-day month-ends (macro history predates
            # them).
            tdd = td_by_per.get(win_idx[-1])
            if tdd is not None and tdd not in self._regime_hist:
                self._regime_hist[tdd] = int(labels[-1])

            # --- regime distribution for the latest macro month ---
            z = Z[-1]
            d_l2 = np.linalg.norm(c_l2 - z, axis=1)
            # which l2 centroid is the outlier one?
            out_k = int(np.argmin(np.linalg.norm(c_l2 - z_out, axis=1)))
            p_l2 = _prob_from_dist(d_l2)
            p0_raw = float(np.clip(p_l2[out_k], 0.0, 1.0 - 1e-9))
            zn = z / max(np.linalg.norm(z), 1e-12)
            d_cos = 1.0 - (c_cos @ zn)  # cosine distance
            p_rest = _prob_from_dist(d_cos)
            p_max = float(p_rest.max())
            p_r0 = -p_max * np.log2(1.0 - p0_raw)  # paper eq. (4)
            probs = np.concatenate([[p_r0], p_rest])
            probs = probs / probs.sum()

            # --- transition matrix from the window's hard labels ---
            E = np.zeros((N_REGIMES, N_REGIMES))
            for a, b in zip(labels[:-1], labels[1:], strict=True):
                E[a, b] += 1
            row = E.sum(axis=1, keepdims=True)
            E = np.divide(E, row, out=np.full_like(E, 1.0 / N_REGIMES), where=row > 0)

            # --- next-month regime forecast: p~_{t+1} = p~_t' E ---
            p_next = probs @ E
            i_star = int(np.argmax(p_next))
            self._pred_regime[rdate] = i_star

            # --- naive forecast: regime-conditional Sharpe per ETF ---
            hist = rets_m.loc[:rdate].iloc[:-1]  # through t-1
            fc = {}
            for t in uni:
                r = hist[t].dropna()
                same = [d for d in r.index if self._regime_hist.get(d, -1) == i_star]
                rs = r.loc[same] if len(same) >= 12 else r
                mu, sd = rs.mean(), rs.std()
                fc[t] = float(mu / sd) if sd and sd > 0 else 0.0

            # --- mixed (mx) sizing ---
            w = {}
            if i_star == 0:
                # long-or-short on the l largest-|forecast| ETFs
                ranked = sorted(fc, key=lambda t: -abs(fc[t]))[:L]
                S = sum(abs(fc[t]) for t in ranked)
                if S > 1e-12:
                    for t in ranked:
                        w[t] = fc[t] / S
            else:
                pos = sorted([t for t in fc if fc[t] > 0], key=lambda t: -fc[t])[:L]
                # "scale the size of H down accordingly": fewer/no
                # positives -> smaller book / cash
                if pos:
                    S = sum(fc[t] for t in pos)
                    for t in pos:
                        w[t] = fc[t] / S
            if w:
                for t, x in w.items():
                    B.loc[rdate, t] = x
            else:
                B.loc[rdate, self.cash] = 1.0

        first = B.abs().sum(axis=1)
        first = first[first > 1e-12]
        if len(first):
            B = B.loc[first.index.min() :]
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        macro = load_macro_panel()
        if prices_daily is not None:
            px = prices_daily.astype(float).sort_index()
        else:
            px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
        B_m = self._compute_monthly_weights(px, macro)
        px = px.loc[B_m.index.min() :].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in TAAMACRO25_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = TaaMacro25.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            n_r0 = sum(1 for v in algo._pred_regime.values() if v == 0)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  Regime-0 months {n_r0}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "regime0_months": n_r0,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "taamacro25_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print(
        "Note: paper's ridge_lo_3 Sharpe 1.505 / naive_lo_4 1.065 are "
        "2000-2022 on the full 127-variable FRED-MD panel; ours is the "
        "naive+mx core on a ~57-series labeled-subset panel and stands "
        "alone as a labeled reconstruction."
    )


if __name__ == "__main__":
    main()
