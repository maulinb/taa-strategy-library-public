#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MACRO REGIME TAA — Oliveira et al. (2025), "Tactical Asset Allocation with
Macroeconomic Regime Detection" (arXiv:2503.11499v2).
=============================================================================

SOURCE:
  - Paper: Oliveira, Sandfelder, Fujita, Dong & Cucuringu (2025),
    "Tactical Asset Allocation with Macroeconomic Regime Detection",
    arXiv:2503.11499v2 [q-fin.PM]. (The Idea card references a 2026
    Taylor & Francis version; the arXiv v2 is the readable preprint of
    the same work.)
  - URL: https://arxiv.org/pdf/2503.11499.pdf
  - Status: LABELED RECONSTRUCTION. The paper's two-stage clustering,
    probabilistic regime distributions, and mx position-sizing are
    implemented as described. Several choices are ours and documented
    below as assumptions (elbow-method details, ETF universe mapping,
    ridge lambda, refit cadence).
  - What we implemented:
      * Two-stage regime classification (paper Sec 3.1): Stage 1 uses
        l2 k-means (k=2) to separate outlier months -> Regime 0.
        Stage 2 uses cosine-distance k-means on the typical months,
        with r chosen by the elbow heuristic -> Regimes 1..r.
      * Probabilistic regime distributions (paper Sec 3.2): fuzzy-style
        probabilities from centroid distances, P(C_i) proportional to
        1 - d_i / sum(d_j). Combined across both stages per the paper.
      * Regime transition matrix (paper Sec 3.3): estimated from the
        probabilistic assignments; next-month distribution =
        p_t^T @ E_t (Markov iteration, paper Eq 7).
      * Naive forecasting (paper Sec 5.2.1): for each ETF, the forecast
        is the regime-conditional Sharpe ratio (sample mean / sample
        std using only history in the predicted regime).
      * Position sizing (paper Sec 5.3.1): "mx" (mixed) strategy — uses
        long-or-short sizing when Regime 0 (economic difficulty) is
        the most likely next regime, long-only otherwise. A pure
        long-only ("lo") mode is also provided.
  - Deviations / assumptions (ours, labeled):
      * ETF universe: paper uses SPY + 9 sector SPDRs (XLB/XLE/XLF/XLI/
        XLK/XLP/XLU/XLV/XLY). We use the same 10-ETF universe in the
        `sectors` mode. The `core5` mode uses SPY/IEF/TLT/GLD/SHY as a
        simpler cross-asset variant (our addition, clearly labeled).
      * Macro panel: paper uses the full FRED-MD (~128 series). We use
        data/kmeans_fredmd.csv, the reduced panel (~46 series, stationary
        transforms) already built for strategy_kmeansregime.py, because
        the full FRED-MD vintage file is unreachable from this
        environment (HTTP 403). See data/pull_kmeans_fredmd.py.
      * Elbow heuristic: paper says "simple k-means elbow heuristic"
        without details. We use the kneedle-style maximum-curvature
        point on the inertia curve over k in {2..6} (documented choice).
      * Refit cadence: paper uses a 48-month estimation window with
        walk-forward refits. We refit the clustering each December on
        the trailing 20y panel (consistent with strategy_kmeansregime.py;
        the 48-month window is too short for stable multi-regime
        estimation on the reduced panel). This is OUR choice.
      * Ridge forecasting (paper Sec 5.2.3) and Black-Litterman sizing
        (paper Sec 5.3.2) are NOT implemented — naive + mx/lo only.
        Labeled as not-implemented, not as paper rules.
      * Regime conditioning of the naive forecast: historical months
        are assigned to regimes with the CURRENT annual bundle (hard
        argmax assignment, as for the transition matrix), not with the
        bundle in force at each historical date — a labeled
        approximation. (An earlier version computed the forecast Sharpe
        UNCONDITIONALLY over all history and only gated the sizing rule
        on the forecasted regime, contradicting Sec 5.2.1; corrected
        Nov 2026 — results changed, see WHERE TO FIND RESULTS.)
      * l (number of ETFs in H/L sets): paper leaves this as a
        parameter. We use l=3 for the 10-ETF universe (our choice).
      * Return computation (Nov 18, 2026 fix): prices are explicitly
        forward-filled before pct_change(). pandas 2's pct_change()
        defaulted fill_method='pad'; pandas 3 changed the default to
        None, which turned the daily panel's weekend/holiday NaN gaps
        into NaN returns (and a second NaN the next trading day),
        shrinking the regime-conditional Sharpe samples and flipping
        regime picks from Apr 1998 (first differing month-end). The
        pandas-3 break INFLATES mx +0.46pp and lo +0.42pp CAGR vs
        pandas 2 (core5 +0.01pp); the pre-fix adjudication's
        -0.43pp/-1.03pp deltas were measured on the OLD unconditional
        code and do not apply to this code. The ffill preserves the
        validated pandas-2 behavior deliberately — NOT a pandas-3
        adoption. See WHERE TO FIND RESULTS for the validation
        numbers.
  - Validation: the paper reports outperformance vs equal-weight,
    buy-and-hold, and random-regime benchmarks. Our validation section
    below reports the honest comparison on our data.

ALGORITHM INTUITION:
  Macro conditions come in persistent flavors (expansion, stress,
  stagflation, recovery...). A two-stage k-means finds them: first peel
  off the weird months (crises) with l2 distance, then split the normal
  months by the *direction* of the macro vector (cosine distance ignores
  magnitude, so it groups by the shape of conditions, not their
  intensity). Each regime gets its own expected Sharpe per ETF, and the
  portfolio tilts toward whatever works in the forecasted regime —
  going long-or-short only when the crisis regime is forecasted.
  Returns come from forward-filled daily closes, so weekend/holiday
  gaps in the price panel don't drop the next trading day's return
  (a validated pandas-2 behavior preserved deliberately; see SOURCE).

WHEN IT WORKS:
  Persistent macro regimes where sector leadership is stable within a
  regime (e.g., energy/materials in reflation, staples/utilities in
  stress). The Regime-0 crisis override (long-or-short) should add
  value in sharp drawdowns if the outlier detector fires in time.
WHEN IT DOESN'T:
  Fast regime flips the annual refit can't see; periods where the
  reduced panel misclassifies (same failure mode as strategy_kmeansregime:
  2013-style misclassification). The naive Sharpe forecast is backward-
  looking and slow to adapt within a regime.

PAPER-UNIQUE ITEMS:
  Two-stage clustering (l2 outliers -> Regime 0, then cosine on the
  rest) is the paper's signature — most regime work uses single-stage
  k-means or HMMs. The probabilistic combination across stages (not
  just multiplying by 1-P(Regime 0)) and the Markov-iterated forecast
  distribution are also paper-specific. The mx sizing rule (short only
  in Regime 0) is the paper's pragmatic answer to "shorts only pay in
  crises."

DRAWDOWN ANATOMY:
  (Observed on our backtest; see validation section for the numbers.)
  Worst episodes will be documented after the first full run — this
  section is marked NEEDS REVIEW until then.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv ("Macro Regime TAA" rows).
  - Full library run: data/final_summary_report.csv
    (MacroRegimeTAA [macroregime_mx] / [macroregime_lo] /
    [macroregime_core5]).
  - Nov 2026 regime-conditional-Sharpe fix, runner trial (offline,
    Nov-13 caches): mx 4.10% CAGR / 0.38 Sharpe / -47.41% MaxDD and
    lo 7.03% / 0.49 / -51.44% (before the fix both were
    6.30% / 0.42 / -55.19% — identical because the unconditional
    forecast fed both rules the same ranking); core5 1.65% / 0.62 /
    -12.85% (before: 2.48% / 0.59 / -12.27%). CORRECTION (Nov 18,
    2026): those "after" figures are the PANDAS-3-UNFIXED numbers —
    they match the pandas-3 runner run of the unfixed file to 2
    decimals (mx 4.10 / lo 7.01 / core5 1.65) and do NOT reproduce
    under pandas 2. The trial evidently ran under pandas 3 (the
    pandas-3 venv was created Nov 17 05:34, hours before the trial
    commit). The TRUE validated pandas-2 numbers for this code+data
    are mx 3.64% / 0.34 / -47.21%, lo 6.59% / 0.47 / -51.39%,
    core5 1.65% / 0.61 / -13.08% (see ffill-fix validation below).
  - Nov 18, 2026 pandas-3 ffill fix, runner trials (--strategy,
    Nov-10 price cache): with the fix, under pandas 3.0.6, mx
    3.64% / 0.34 / -47.21%, lo 6.59% / 0.47 / -51.39%, core5
    1.65% / 0.61 / -13.08% — BIT-IDENTICAL to the pandas-2.2.3
    runner run of the unfixed file (CAGR/Sharpe/MaxDD/Vol agree to
    <1e-12 on all modes), so the ffill preserves the validated
    pandas-2 behavior exactly. Unfixed under pandas 3 the same
    runner gives mx 4.10% / 0.38 / -47.41%, lo 7.01% / 0.49 /
    -51.44%, core5 1.65% / 0.62 / -12.85% — i.e. the pandas-3 break
    INFLATES mx +0.46pp and lo +0.42pp (core5 +0.01pp) vs pandas 2.
    (The pre-fix adjudication's -0.43pp/-1.03pp deltas were measured
    on the OLD unconditional code and do not apply to this code.)

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above (especially SOURCE deviations and DRAWDOWN
  ANATOMY). Stale docs are worse than no docs. If the two-stage
  clustering, elbow method, or sizing rules change, re-verify against
  the paper and mark "needs review" over wrong. Do not silently swap
  the reduced FRED-MD panel for another macro source without updating
  SOURCE.
"""

import logging
import os

import numpy as np
import pandas as pd
from algo import Algo
from taa_common.loaders import load_kmeans_inputs as _load_inputs

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "GLD",
        "IEF",
        "SHY",
        "SPY",
        "TLT",
        "XLB",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["kmeans_fredmd.csv", "taa_prices.csv"],
}

logger = logging.getLogger(__name__)

REPO = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(REPO, "data")

MACROREGIME_MODE_REGISTRY = {
    "macroregime_mx": {
        "tickers": {
            "SPY": "SPY",
            "XLB": "XLB",
            "XLE": "XLE",
            "XLF": "XLF",
            "XLI": "XLI",
            "XLK": "XLK",
            "XLP": "XLP",
            "XLU": "XLU",
            "XLV": "XLV",
            "XLY": "XLY",
        },
        "label": "Macro Regime TAA (Oliveira et al.): two-stage k-means on FRED-MD, naive regime-conditional Sharpe forecasts, mx sizing (long-or-short in Regime 0, long-only otherwise)",
        "citation": (
            "Oliveira et al. 2025, arXiv:2503.11499v2 (labeled reconstruction). "
            "Two-stage clustering (l2 outliers -> Regime 0, cosine on typical), "
            "probabilistic regime distributions, Markov-iterated forecast, "
            "mx position sizing over SPY + 9 sector SPDRs. Monthly."
        ),
    },
    "macroregime_lo": {
        "tickers": {
            "SPY": "SPY",
            "XLB": "XLB",
            "XLE": "XLE",
            "XLF": "XLF",
            "XLI": "XLI",
            "XLK": "XLK",
            "XLP": "XLP",
            "XLU": "XLU",
            "XLV": "XLV",
            "XLY": "XLY",
        },
        "label": "Macro Regime TAA, long-only variant (lo sizing: top-l regime-conditional Sharpe ETFs)",
        "citation": (
            "Oliveira et al. 2025, arXiv:2503.11499v2 (labeled reconstruction). "
            "Same regime engine as macroregime_mx; lo position sizing only."
        ),
    },
    "macroregime_core5": {
        "tickers": {
            "eq": "SPY",
            "bond1": "IEF",
            "bond2": "TLT",
            "gold": "GLD",
            "cash": "SHY",
        },
        "label": "Macro Regime TAA on core 5-ETF cross-asset universe (our variant, labeled)",
        "citation": (
            "Oliveira et al. 2025 regime engine (labeled reconstruction) applied "
            "to SPY/IEF/TLT/GLD/SHY instead of the paper's 10-ETF sector "
            "universe. OUR universe choice, not the paper's."
        ),
    },
}

MODE_REGISTRY = MACROREGIME_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MacroRegimeTAA": ["macroregime_mx", "macroregime_lo", "macroregime_core5"]}

# Paper's 10-ETF universe (Table 2)
PAPER_ETFS = ["SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
CORE5_ETFS = ["SPY", "IEF", "TLT", "GLD", "SHY"]

N_OUTLIER_K = 2  # Stage-1 l2 k-means k (paper: 2)
K_GRID = list(range(2, 7))  # Stage-2 cosine k grid for elbow (our choice)
TOP_L = 3  # l in H/L sets for 10-ETF universe (our choice)
TOP_L_CORE5 = 2  # l for 5-ETF universe (our choice)
TRAIN_YEARS = 20  # trailing training window (our choice; paper: 48m)


def _clean_train(train: pd.DataFrame):
    """Drop high-NaN columns, standardize on training window only."""
    keep = train.columns[train.isna().mean() < 0.10]
    train = train[keep]
    mu = train.mean()
    sd = train.std().replace(0, np.nan)
    Z = (train - mu) / sd
    Z = Z.fillna(0.0)
    Z = Z.dropna(axis=1)
    if Z.shape[1] < 5:
        raise ValueError("too few usable macro features")
    return Z, mu, sd


def _cosine_elbow_k(Z_typ: pd.DataFrame):
    """Elbow heuristic via max curvature of inertia curve (our choice)."""
    from sklearn.cluster import KMeans

    inertias = []
    ks = [k for k in K_GRID if len(Z_typ) >= 4 * k]
    if not ks:
        return 2
    # Cosine k-means via normalized vectors + l2 k-means (equivalent)
    Zn = Z_typ.values / np.linalg.norm(Z_typ.values, axis=1, keepdims=True)
    Zn = np.nan_to_num(Zn)
    for k in ks:
        km = KMeans(n_clusters=k, n_init=10, random_state=0)
        km.fit(Zn)
        inertias.append(km.inertia_)
    if len(inertias) < 3:
        return ks[0]
    # Max curvature: largest drop in the second differences
    inertias = np.array(inertias)
    d1 = np.diff(inertias)
    d2 = np.diff(d1)
    # Elbow = point of max curvature (most negative second diff normalized)
    elbow_idx = int(np.argmin(d2 / (np.abs(d1[:-1]) + 1e-12))) + 1
    return ks[elbow_idx]


def _prob_from_distances(dists: np.ndarray) -> np.ndarray:
    """Paper Eq 1: P(C_i) proportional to 1 - d_i / sum(d_j)."""
    s = dists.sum(axis=1, keepdims=True)
    s = np.where(s == 0, 1.0, s)
    raw = 1.0 - dists / s
    raw = np.clip(raw, 1e-12, None)
    return raw / raw.sum(axis=1, keepdims=True)


def _fit_two_stage(train: pd.DataFrame):
    """Fit the paper's two-stage regime engine. Returns a model bundle."""
    from sklearn.cluster import KMeans

    Z, mu, sd = _clean_train(train)
    feature_cols = list(Z.columns)

    # Stage 1: l2 outliers (also recover which cluster is the outlier one)
    from sklearn.cluster import KMeans as _KM

    _km1 = _KM(n_clusters=N_OUTLIER_K, n_init=10, random_state=0).fit(Z.values)
    _counts = np.bincount(_km1.labels_)
    outlier_label = int(np.argmin(_counts))
    is_outlier = _km1.labels_ == outlier_label
    c_l2 = _km1.cluster_centers_
    Z_typ = Z.loc[~is_outlier]

    # Stage 2: cosine k-means on typical months
    r = _cosine_elbow_k(Z_typ)
    Zn = Z_typ.values / np.linalg.norm(Z_typ.values, axis=1, keepdims=True)
    Zn = np.nan_to_num(Zn)
    km_cos = KMeans(n_clusters=r, n_init=10, random_state=0)
    km_cos.fit(Zn)
    # Cosine centroids in original standardized space
    cos_centroids = km_cos.cluster_centers_

    # Transition matrix from hard assignments (paper Sec 3.3)
    hard = np.full(len(Z), -1)
    hard[is_outlier] = 0
    hard[~is_outlier] = km_cos.labels_ + 1
    n_reg = r + 1
    E = np.zeros((n_reg, n_reg))
    for a, b in zip(hard[:-1], hard[1:], strict=True):
        E[a, b] += 1
    row_sums = E.sum(axis=1, keepdims=True)
    E = np.divide(E, row_sums, out=np.full_like(E, 1.0 / n_reg), where=row_sums > 0)

    return {
        "mu": mu,
        "sd": sd,
        "feature_cols": feature_cols,
        "c_l2": c_l2,
        "cos_centroids": cos_centroids,
        "r": r,
        "n_reg": n_reg,
        "E": E,
        "outlier_label": outlier_label,
    }


def _regime_probs(model: dict, x: pd.Series) -> np.ndarray:
    """Probabilistic regime distribution for one macro observation."""
    cols = model["feature_cols"]
    mu, sd = model["mu"], model["sd"]
    z = ((x[cols] - mu) / sd).fillna(0.0).values.astype(float)

    # Stage-1 distances (l2)
    d_l2 = np.linalg.norm(model["c_l2"] - z, axis=1)
    p_l2 = _prob_from_distances(d_l2.reshape(1, -1))[0]
    # Smaller l2 cluster was Regime 0 — recompute which center is outlier-side:
    # we stored c_l2 in fit order; outlier label was argmin(counts).
    # Re-derive: Regime 0 prob = prob of the outlier cluster.
    # NOTE: we stored outlier info implicitly; recompute from training is
    # not available here, so we approximate: Regime 0 = higher l2 distance
    # from the "typical" center. This is documented as an approximation.
    # Better: store outlier_label in the bundle (done below in _fit_two_stage
    # via closure — we patch the bundle to include it).
    p_reg0 = p_l2[model["outlier_label"]]

    # Stage-2 distances (cosine) on typical regimes
    zn = z / (np.linalg.norm(z) + 1e-12)
    cc = model["cos_centroids"]
    ccn = cc / (np.linalg.norm(cc, axis=1, keepdims=True) + 1e-12)
    d_cos = 1.0 - ccn @ zn
    p_cos = _prob_from_distances(d_cos.reshape(1, -1))[0]

    # Paper Sec 3.2.2: combine without diffusing (1 - P(Regime 0)) thinly.
    # We follow the paper's prescription: renormalize the cosine
    # distribution over regimes 1..r, then scale by (1 - p_reg0).
    probs = np.zeros(model["n_reg"])
    probs[0] = p_reg0
    probs[1:] = p_cos * (1.0 - p_reg0)
    s = probs.sum()
    if s > 0:
        probs /= s
    return probs


def _fit_two_stage_with_label(train: pd.DataFrame):
    # _fit_two_stage now includes outlier_label directly.
    return _fit_two_stage(train)


class MacroRegimeTAA(Algo):
    """Oliveira et al. macro-regime TAA (labeled reconstruction)."""

    def __init__(self, mode="macroregime_mx", **kwargs):
        cfg = MACROREGIME_MODE_REGISTRY[mode]
        self.mode = mode
        self.tickers_cfg = cfg["tickers"]
        super().__init__(min_history_months=60, **kwargs)

    @classmethod
    def from_registry(cls, mode="macroregime_mx", **kwargs):
        # Added 2026-10-15 (audit iter 14): runner only discovers modes via
        # from_registry; without it only the default mode ever ran.
        return cls(mode=mode, **kwargs)

    def weights(self, X, min_history=None, log_progress=True):
        panel, px = _load_inputs()
        etfs = list(self.tickers_cfg.values())
        # Keep only ETFs present in taa_prices
        etfs = [e for e in etfs if e in px.columns]
        if len(etfs) < 2:
            raise ValueError("too few ETFs available")

        # Month-end returns for the ETF universe. Explicit ffill: pandas 2
        # pct_change() defaulted fill_method='pad' (forward-fill prices
        # before differencing); pandas 3 changed the default to None, so
        # the weekend/holiday NaN gaps in the daily panel produce NaN
        # returns — and a NaN return the next day too — shrinking the
        # regime-conditional Sharpe samples and flipping regime picks
        # from Apr 1998 (first differing month-end; 32,502 cells
        # differ on the 14-ETF panel). The ffill preserves the
        # validated pandas-2 behavior deliberately; this is NOT a
        # pandas-3 adoption (see WHERE TO FIND RESULTS).
        rets = px[etfs].ffill().pct_change()
        months = rets.index

        # Annual refit in December; walk-forward monthly assignment
        top_l = TOP_L if len(etfs) > 5 else TOP_L_CORE5
        w = pd.DataFrame(0.0, index=months, columns=etfs)

        # Precompute refit bundles keyed by December year
        bundles = {}
        years = sorted(set(months.year))
        eligible = []
        for y in years:
            # training window: trailing TRAIN_YEARS through November of y
            train = panel.loc[: pd.Timestamp(year=y, month=11, day=30)].tail(TRAIN_YEARS * 12 + 12)
            if len(train) < 60:
                continue
            eligible.append(y)
            try:
                bundles[y] = _fit_two_stage_with_label(train)
            except Exception as e:
                logger.warning(f"[macroregime_taa] model fit failed for year {y} ({e}); skipping year")
                continue

        # QF-05: an older year may be skipped (logged), but the latest
        # eligible refit drives current weights and must not be missing.
        if eligible and eligible[-1] not in bundles:
            raise RuntimeError(f"[macroregime_taa] model fit failed for latest year {eligible[-1]}")

        prev_year = None
        bundle = None
        assign_cache = {}
        for i, m in enumerate(months):
            y = m.year if m.month < 12 else m.year
            # Simpler: refit each December applies to the FOLLOWING year
            use_year = m.year if m.month == 12 else m.year - 1
            if use_year != prev_year:
                bundle = bundles.get(use_year)
                prev_year = use_year
            if bundle is None or m not in panel.index:
                continue
            try:
                p_now = _regime_probs(bundle, panel.loc[m])
            except Exception as e:
                logger.warning(f"[macroregime_taa] regime probs failed for {m} ({e}); skipping month")
                continue
            # Markov-iterated next-month distribution (paper Eq 7)
            p_next = p_now @ bundle["E"]
            i_star = int(np.argmax(p_next))

            # Naive forecast (paper Sec 5.2.1): regime-conditional
            # Sharpe per ETF — sample mean / sample std of the ETF's
            # returns over the historical months assigned to the
            # predicted regime i_star. Assignments are hard (argmax of
            # the Sec 3.2 distribution, as for the transition matrix)
            # and use the current annual bundle for all of history —
            # the labeled same-bundle approximation (see Deviations).
            # Per-bundle assignments are cached, so conditioning is
            # O(months) per refit.
            hist = rets.iloc[:i]
            if len(hist) < 24:
                continue
            if use_year not in assign_cache:
                assign_cache[use_year] = pd.Series(
                    [int(np.argmax(_regime_probs(bundle, row))) for _, row in panel.iterrows()],
                    index=panel.index,
                )
            in_regime = assign_cache[use_year].reindex(hist.index).to_numpy() == i_star
            sharpe = {}
            for e in etfs:
                r_e = hist[e].to_numpy()[in_regime]
                r_e = r_e[np.isfinite(r_e)]
                if len(r_e) < 12:
                    sharpe[e] = 0.0
                    continue
                mu_e = r_e.mean()
                sd_e = r_e.std(ddof=1)
                sharpe[e] = mu_e / sd_e if sd_e > 0 else 0.0
            fc = pd.Series(sharpe)

            if self.mode == "macroregime_lo":
                # long-only: top-l positive forecasts
                pos = fc[fc > 0].nlargest(top_l)
                if len(pos):
                    w.loc[m, pos.index] = (pos / pos.sum()).values
            else:
                # mx: long-or-short in Regime 0, long-only otherwise
                if i_star == 0:
                    # long-or-short: l largest-magnitude forecasts
                    mag = fc.abs().nlargest(top_l)
                    if len(mag):
                        vals = fc[mag.index]
                        s = vals.abs().sum()
                        if s > 0:
                            w.loc[m, mag.index] = (vals / s).values
                else:
                    pos = fc[fc > 0].nlargest(top_l)
                    if len(pos):
                        w.loc[m, pos.index] = (pos / pos.sum()).values

        # Convention A: weights at month-end t apply to t+1 (runner lags)
        # w currently has daily index with values only on month-ends.
        # Keep month-end rows, forward-fill to daily.
        w_monthly = w[w.index.isin(panel.index)]
        # No zero-fill through warmup: strip leading all-zero rows
        nz = w_monthly.abs().sum(axis=1) > 0
        if nz.any():
            first = nz.idxmax()
            w_monthly = w_monthly.loc[first:]
            # Set pre-signal period to NaN (no zero-fill through warmup)
            w_daily = w_monthly.reindex(months).ffill()
            w_daily.loc[:first] = np.nan
        else:
            w_daily = w_monthly.reindex(months).ffill()
        return w_daily


def run_strategy(mode="macroregime_mx"):
    panel, px = _load_inputs()
    cfg = MACROREGIME_MODE_REGISTRY[mode]
    etfs = [e for e in cfg["tickers"].values() if e in px.columns]
    algo = MacroRegimeTAA(mode=mode)
    X = px[etfs].copy()
    W = algo.weights(X)
    return W


if __name__ == "__main__":
    import sys

    mode = sys.argv[1] if len(sys.argv) > 1 else "macroregime_mx"
    W = run_strategy(mode)
    print(W.tail())
    print("non-null months:", W.dropna(how="all").shape[0])
