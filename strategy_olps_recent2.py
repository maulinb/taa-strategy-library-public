#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): load_k8 moved to research/sandbox/sandbox_strategy_olps_recent2.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Recent OLPS II: LOAD (2019), EGAB (2024), D-EG (original).

SOURCE:
  - LOAD: Guan & An (2019), "Local Adaptive Learning System for
    Online Portfolio Selection". Cited in Lin et al. (2024) with
    parameters w=5, alpha=0.5, eps=0.1.
    Status (load modes): RECONSTRUCTION FROM PAPER DESCRIPTION. The
    paper's "local adaptive learning" trains separate portfolio
    models on clusters of similar historical market windows and
    routes each day to its nearest cluster's model. Implemented as:
    k-means (k=5) on z-scored trailing-w price-relative windows;
    each cluster keeps its own OLMAR-style PA portfolio; the day's
    portfolio = the assigned cluster's portfolio (hard assignment,
    no lookahead -- clusters fit on history only, refit monthly).
  - EGAB: "Generalized Exponentiated Gradient Algorithms and Their
    Application to On-Line Portfolio Selection", arXiv:2406.00655
    (2024). Introduces EG updates from Alpha-Beta divergence
    regularization, unifying standard EG and mean-reversion
    directions, with hyperparameters (alpha, beta, eta).
    Status (egab modes): RECONSTRUCTION FROM PAPER DESCRIPTION
    (abstract + highlights). Implemented as a parameterized
    multiplicative update family:
      b_{t+1,i} propto b_{t,i} * psi(-eta * g_{t,i}; alpha, beta),
      g_t = -x_t / (b_t . x_t),
    where psi is the AB-deformed exponential
      psi(z) = [1 + (1-alpha)*z]_{+}^{1/(1-alpha)}   (alpha != 1),
      psi(z) = exp(z)                                (alpha -> 1),
    with beta controlling a power pre-transform of the weights.
    egab_std (alpha->1, beta=1) collapses to standard EG -- included
    as a sanity check against strategy_olps_extended.py's eg mode.
  - Deviations: next-OPEN execution per Maulin's rule; PIT S&P 500
    universe; k-means refit monthly (not in paper; keeps it online).
  - EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware —
    each day's X_d encodes the EXACT honest next-open daily return
    (overnight on the old portfolio + intraday on the new, minus gamma
    on turnover), so the runner's close-to-close recomputation
    (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
    Verified Nov 14 (Nov 11 data vintage): deg 10.51%, deg_agg 10.52%,
    egab 10.56%, egab_agg 10.60%, egab_std 10.56%, load 1.52% CAGR;
    MaxDD −40.77% / −40.69% / −40.60% / −40.41% / −40.59% / −88.63% —
    identical to the Oct 12 standalone validation. Before the fix the
    runner reported load 5.40% (overstated by 3.9pp) and the egab
    family ~10.4%.

ALGORITHM INTUITION:
  LOAD says markets have regimes and one global model is wrong:
  cluster past market windows by shape, learn a separate
  mean-reversion portfolio per cluster, and each day use the
  portfolio of the cluster today looks like.
  EGAB says the exponentiated gradient is one member of a bigger
  family: by deforming the exponential (alpha) you interpolate
  between aggressive multiplicative updates and gentler additive
  ones, and beta reshapes how confident the current weights are.

WHEN IT WORKS:
  LOAD: markets with recurring, distinguishable regimes (calm grind
  vs volatile chop) where the right local model beats a global one.
  EGAB: same habitat as EG -- trending/rotational markets where
  multiplicative follow-the-winner works; the deformation adds
  robustness knobs.

WHEN IT DOESN'T:
  LOAD: cluster assignments flip daily in noisy markets (whipsaw);
  k-means on 400-d windows is unstable -- the "regimes" may be
  noise. Crashes: no brake.
  EGAB: efficient markets where EG just hugs the index while paying
  turnover; strong mean-reversion regimes (it's follow-the-winner).

PAPER-UNIQUE ITEMS:
  - LOAD's per-cluster PA portfolios + monthly k-means refit.
  - EGAB's (alpha, beta, eta) triple; egab_std must match standard
    EG behavior (cross-check, not exact: different codebase).

DRAWDOWN ANATOMY (observed, 2015-2026, sp500, 2bps, open execution):
  - egab family: ~10.6% CAGR / 0.64 Sharpe / -40.6% MaxDD across all
    five modes (egab_std/egab/egab_agg/deg/deg_agg nearly identical
    -- the deformations don't change much on this universe).
  - load: 1.52% / 0.358 / -88.63%; load_k8: -2.25% / 0.284 / -93.35%.
    The k-means cluster routing whipsaws -- "regimes" are mostly
    noise on daily data; documented negative result.
  - EGAB failure signature: slow bleed in choppy markets (EG hugs
    the index while paying turnover); no crash brake.

WHERE TO FIND RESULTS:
  - research/olps_recent2_20261012.csv (after test run).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections; stale docs are worse than no docs; mark "needs
  review" over wrong.
"""

import os

import numpy as np
import pandas as pd

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["_ohlcv.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

try:
    from algo import Algo
    from result import AlgoResult
except ImportError:  # pragma: no cover
    from .algo import Algo
    from .result import AlgoResult

try:
    from data.investable_universe import members_on
except ImportError:  # pragma: no cover
    members_on = None

GAMMA = 0.0002
WARMUP = 60


def _project_simplex(y):
    u = np.sort(y)[::-1]
    css = np.cumsum(u)
    rho = np.nonzero(u * np.arange(1, len(y) + 1) > (css - 1.0))[0][-1]
    theta = (css[rho] - 1.0) / (rho + 1.0)
    return np.maximum(y - theta, 0.0)


def _pa_update(b, x_pred, eps):
    x_bar = np.dot(b, x_pred)
    if x_bar >= eps:
        return b
    dev = x_pred - x_bar
    denom = np.dot(dev, dev)
    if denom < 1e-12:
        return b
    tau = (eps - x_bar) / denom
    return _project_simplex(b + tau * dev)


def _kmeans_pp(X, k, rng, iters=10):
    """Tiny k-means (k-means++ init). X: (n_samples, dim)."""
    n = X.shape[0]
    centers = [X[rng.integers(n)]]
    for _ in range(1, k):
        d2 = np.min(np.stack([((X - c) ** 2).sum(axis=1) for c in centers]), axis=0)
        probs = d2 / d2.sum() if d2.sum() > 0 else None
        centers.append(X[rng.choice(n, p=probs)])
    C = np.array(centers)
    assign = np.zeros(n, dtype=int)
    for _ in range(iters):
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        new_assign = d.argmin(axis=1)
        if np.array_equal(new_assign, assign):
            break
        assign = new_assign
        for j in range(k):
            if (assign == j).any():
                C[j] = X[assign == j].mean(axis=0)
    return assign, C


class _LOADState:
    """Local Adaptive Learning System (reconstruction).

    Clusters trailing-w price-relative windows (z-scored, PCA-free;
    dim reduced by per-stock mean over the window -> n-dim feature).
    Each cluster holds its own OLMAR-style PA portfolio.
    """

    def __init__(self, n, w=5, k=5, eps=10.0, refit=21, seed=0):
        self.n = n
        self.w = w
        self.k = k
        self.eps = eps
        self.refit = refit
        self.rng = np.random.default_rng(seed)
        self.hist = []
        self.cluster_b = [np.full(n, 1.0 / n) for _ in range(k)]
        self.centers = None
        self.scaler = None
        self.days_since_refit = 0

    def _features(self, H):
        # H: (T, n) closes -> per-stock window means of relatives
        R = H[1:] / np.maximum(H[:-1], 1e-12)
        feats = []
        for s in range(len(R) - self.w + 1):
            win = R[s : s + self.w]
            feats.append(win.mean(axis=0))
        return np.array(feats)

    def _refit_clusters(self):
        H = np.array(self.hist)
        F = self._features(H)
        if len(F) < self.k + 1:
            return
        mu, sd = F.mean(axis=0), F.std(axis=0) + 1e-12
        Fz = (F - mu) / sd
        assign, C = _kmeans_pp(Fz, self.k, self.rng)
        self.centers = C
        self.scaler = (mu, sd)
        self.days_since_refit = 0

    def step(self, x_t, p_t, b):
        self.hist.append(p_t.copy())
        if len(self.hist) > 252:
            self.hist.pop(0)
        need = self.w + 30
        if len(self.hist) < need:
            return b
        self.days_since_refit += 1
        if self.centers is None or self.days_since_refit >= self.refit:
            self._refit_clusters()
        if self.centers is None:
            return b
        # Current window feature -> nearest cluster.
        H = np.array(self.hist)
        R = H[1:] / np.maximum(H[:-1], 1e-12)
        f = R[-self.w :].mean(axis=0)
        mu, sd = self.scaler
        fz = (f - mu) / sd
        j = int(np.argmin(((self.centers - fz) ** 2).sum(axis=1)))
        # Update that cluster's PA portfolio with OLMAR prediction.
        ma = H[-self.w :].mean(axis=0)
        x_pred = np.clip(ma / np.maximum(p_t, 1e-12), 0.2, 5.0)
        self.cluster_b[j] = _pa_update(self.cluster_b[j], x_pred, self.eps)
        return self.cluster_b[j]


def _ab_psi(z, alpha):
    """AB-deformed exponential (reconstruction of EGAB's update)."""
    if abs(alpha - 1.0) < 1e-6:
        return np.exp(np.clip(z, -50, 50))
    arg = 1.0 + (1.0 - alpha) * z
    return np.power(np.maximum(arg, 1e-12), 1.0 / (1.0 - alpha))


class _DEGState:
    """Damped Exponential Gradient (original research).

    Applies the DONS paper's damping + uniform-mixing idea to EG:
    the EG exponent is damped by lam (0<lam<=1), and the output is
    mixed with uniform: u = (1-1/T)*b + 1/(n*T), T = horizon proxy.
    lam=1, T=inf recovers standard EG.
    """

    def __init__(self, n, eta=0.05, lam=0.5, horizon=252):
        self.n = n
        self.eta = eta
        self.lam = lam
        self.horizon = horizon

    def step(self, x_t, b):
        denom = max(np.dot(b, x_t), 1e-12)
        g = -x_t / denom
        b_new = b * np.exp(np.clip(-self.eta * self.lam * g, -50, 50))
        s = b_new.sum()
        b_new = b_new / s if s > 0 else np.full(self.n, 1.0 / self.n)
        mix = 1.0 / self.horizon
        return (1.0 - mix) * b_new + mix / self.n


class _EGABState:
    """Generalized Exponentiated Gradient (reconstruction).

    b_{t+1} propto psi_b(b_t) .* psi(-eta * g_t; alpha),
    g_t = -x_t/(b_t.x_t). beta power-shapes current weights.
    """

    def __init__(self, n, eta=0.05, alpha=1.0, beta=1.0):
        self.n = n
        self.eta = eta
        self.alpha = alpha
        self.beta = beta

    def step(self, x_t, b):
        denom = max(np.dot(b, x_t), 1e-12)
        g = -x_t / denom
        w_pow = np.power(np.maximum(b, 1e-12), self.beta)
        mult = _ab_psi(-self.eta * g, self.alpha)
        b_new = w_pow * mult
        s = b_new.sum()
        return b_new / s if s > 0 else np.full(self.n, 1.0 / self.n)


MODE_PARAMS = {
    "load": dict(algo="load", w=5, k=5, eps=10.0, label="LOAD local-adaptive (w=5,k=5)"),
    "egab_std": dict(algo="egab", eta=0.05, alpha=1.0, beta=1.0, label="EGAB standard-EG check"),
    "egab": dict(algo="egab", eta=0.05, alpha=0.5, beta=1.0, label="EGAB deformed (a=0.5)"),
    "egab_agg": dict(algo="egab", eta=0.10, alpha=0.0, beta=1.0, label="EGAB aggressive (a=0.0,eta=0.10)"),
    "deg": dict(algo="deg", eta=0.05, lam=0.5, horizon=252, label="Damped EG (lam=0.5)"),
    "deg_agg": dict(algo="deg", eta=0.10, lam=0.7, horizon=252, label="Damped EG aggressive"),
}


class OLPSRecent2(Algo):
    """Recent OLPS II: LOAD / EGAB."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="load", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        self.params = MODE_PARAMS[mode]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="load", **kwargs):
        return cls(mode=mode, **kwargs)

    def _load_ohlcv(self):
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}.")
        df = pd.read_parquet(path)
        return df["Open"], df["Close"], df["Volume"]

    def _universe(self, closes, opens):
        start = closes.index[0].date().isoformat()
        members = members_on(self.index, start) if members_on else []
        if not members and members_on:
            members = members_on(self.index, "1996-01-01")
        avail = [t for t in members if t in closes.columns and t in opens.columns]
        sub_c = closes.loc[:, avail]
        sub_o = opens.loc[:, avail]
        return [t for t in avail if sub_c[t].notna().all() and sub_o[t].notna().all()]

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    def _make_state(self, n):
        p = self.params
        if p["algo"] == "load":
            return _LOADState(n, w=p["w"], k=p["k"], eps=p["eps"])
        if p["algo"] == "deg":
            return _DEGState(n, eta=p["eta"], lam=p["lam"], horizon=p["horizon"])
        return _EGABState(n, eta=p["eta"], alpha=p["alpha"], beta=p["beta"])

    def _run_open(self, closes, opens, initial_wealth=1.0):
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy().reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T
        O = op.to_numpy().T
        X = P[:, 1:] / P[:, :-1]

        state = self._make_state(n)
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        for d in range(1, min(WARMUP + 1, n_days)):
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        b_tgt = uni.copy()
        is_mult = self.params["algo"] in ("egab", "deg")
        for t in range(WARMUP, n_days - 1):
            if is_mult:
                b_next = state.step(X[:, t - 1], b_tgt)
            else:
                b_next = state.step(X[:, t - 1], P[:, t], b_tgt)
            o_rel = O[:, t + 1] / P[:, t]
            on_rets[t + 1] = np.dot(b_hat, o_rel)
            b_open = self._drift(o_rel, b_hat)
            turnover[t + 1] = np.abs(b_next - b_open).sum() / 2.0
            c_rel = P[:, t + 1] / O[:, t + 1]
            id_rets[t + 1] = np.dot(b_next, c_rel)
            b_hat = self._drift(c_rel, b_next)
            b_tgt = b_next
            B_d.iloc[t, :] = b_next

        B_d = B_d.ffill().fillna(1.0 / n)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth
        # Fill-aware X (fixed 2026-11-14 per #100 Pattern-A; same issue
        # class as #177 darvas / #178 defabsret / #165 nr7). The honest
        # engine compounds overnight (close->open) and intraday
        # (open->close) separately, and trades at the OPEN of the day
        # after the signal close t (overnight gap belongs to the OLD
        # portfolio, the new weights earn intraday only, minus gamma on
        # turnover). The runner always computes (B.shift(1)*(X-1)) with
        # X as close-to-close, which (a) credits the new weights with
        # the overnight gap they never earned, and (b) misses the
        # overnight/intraday compounding split. Instead, encode the
        # EXACT honest daily return R[d] uniformly into X_d[d] so that
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        # B_d is always simplex here (uniform warmup, simplex b_next),
        # so w_sum == 1 and no trade-to-cash delay is needed — the
        # zero-weight case below is a guard only.
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in px.index:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = rets_net.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 so the runner records 0, but the honest return is
                # non-zero. Cannot be encoded with zero weights; the
                # runner will miss it. (Guard only — B_d is simplex.)
                n_cash_mismatch += 1

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
        res.equity_net = equity_net
        res.tickers_used = tickers
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S, n_jobs=1, log_progress=True, opens=None):
        if opens is None:
            o, c, _ = self._load_ohlcv()
            res = self._run_open(c, o)
        else:
            res = self._run_open(S, opens)
        self._last_result = res
        return res


MODE_REGISTRY = {k: OLPSRecent2 for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSRecent2": ["load", "egab_std", "egab", "egab_agg", "deg", "deg_agg"]}

# ============================================================
if __name__ == "__main__":
    import numpy as _np

    _n = 8
    for _mk, _mp in MODE_PARAMS.items():
        _cls = OLPSRecent2(mode=_mk)
        _st = _cls._make_state(_n)
        _b = _np.full(_n, 1.0 / _n)
        _p = _np.full(_n, 100.0)
        for _k in range(80):
            if _mp["algo"] in ("egab", "deg"):
                _b = _st.step(_np.ones(_n), _b)
            else:
                _b = _st.step(_np.ones(_n), _p, _b)
        assert abs(_b.sum() - 1.0) < 1e-10, f"{_mk} simplex"
    # EGAB standard must match EG direction on a simple case.
    _e = _EGABState(3, eta=0.05, alpha=1.0, beta=1.0)
    _b0 = _np.full(3, 1.0 / 3)
    _x = _np.array([1.02, 1.0, 0.98])
    _b1 = _e.step(_x, _b0)
    assert _b1[0] > _b1[2], "EGAB std tilts to winner"
    print("all unit tests passed")
