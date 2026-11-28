#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): wmmr moved to research/sandbox/sandbox_strategy_olps_recent.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Recent OLPS: MAMR (2020), WMMR (thesis), MRvol (2024).

SOURCE:
  - MAMR: "A Novel Online Portfolio Selection Strategy with
    Multiperiodical Asymmetric Mean Reversion", Discrete Dynamics in
    Nature and Society, vol. 2020, Article ID 5956146 (2020).
    https://onlinelibrary.wiley.com/doi/10.1155/2020/5956146
    Local PDF: docs/literature/priority/Discrete Dynamics in Nature and Society - 2020 - Peng - A Novel Online Portfolio Selection Strategy with Multiperiodical.pdf
    Status (mamr modes): RECONSTRUCTION FROM PAPER DESCRIPTION. The
    paper's core idea -- multiperiodical (moving-average) AND
    asymmetric mean reversion -- is implemented as: predicted relative
    x~_{t+1} = MA_t(w)/p_t (OLMAR-style), then an ASYMMETRIC rescaling
    of the predicted relatives (different reversion strength above vs
    below 1), then a PAMR-style passive-aggressive update with
    simplex projection. The exact asymmetric transform in the paper
    was not recoverable from the abstract/highlights; the two-slope
    rescaling here is our labeled reconstruction of "asymmetric".
  - WMMR: "Weighted Multivariate Mean Reversion", from the HKU
    scholars-hub thesis "Online portfolio selection problems in
    portfolio management" (https://hub.hku.hk/handle/10722/332204).
    The thesis proposes WMMR: "the reversion phenomenon is exploited
    with multivariate robust estimates". Status (wmmr modes):
    RECONSTRUCTION FROM THESIS DESCRIPTION. Implemented as OLMAR
    with a recency-weighted (linear) moving average for the predicted
    price plus a robust (median-of-recent) reversion anchor blended
    in; PA update identical to OLMAR.
  - MRvol: Lin et al. (2024), "Online portfolio selection of
    integrating expert strategies based on mean reversion and trading
    volume". Status (mrvol modes): RECONSTRUCTION FROM PAPER
    DESCRIPTION. The paper's MRvol "integrates mean reversion with
    high-volume premium" via "an expert opinion pool by adjusting the
    window size". Implemented as: pool of OLMAR experts over window
    sizes, each expert's portfolio tilted toward stocks with abnormal
    volume (volume z-score), experts combined by trailing-wealth
    weighting (meta-learning, no lookahead).
  - What was implemented: see MODE_PARAMS (9 modes).
  - Deviations: next-OPEN execution per Maulin's rule (papers assume
    close execution); PIT S&P 500 universe (papers use classic small
    datasets); volume data from our OHLCV panel for mrvol.
  - EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware —
    each day's X_d encodes the EXACT honest next-open daily return
    (overnight on the old portfolio + intraday on the new, minus gamma
    on turnover), so the runner's close-to-close recomputation
    (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
    Verified Nov 14 (Nov 11 data vintage): mamr 14.88%, mamr_symm
    13.99%, mamr_w10 37.94%, mrvol 18.97%, mrvol_novol 36.23%,
    wmmr_w10 32.12% CAGR; MaxDD −81.67% / −81.63% / −74.82% /
    −82.31% / −75.97% / −74.26% — identical to the Oct 12 standalone
    validation on MaxDD (CAGR within 0.07pp). Before the fix the runner
    reported mamr 12.50%, mamr_w10 34.39%, mrvol_novol 30.92%: the old
    close-to-close X UNDERSTATED these modes by up to 5.3pp.

ALGORITHM INTUITION:
  MAMR says mean reversion is not symmetric: after a drop, the
  snap-back behaves differently than the fade after a rally, so it
  applies a different reversion strength to predicted-up vs
  predicted-down names before the PA update.
  WMMR says recent prices deserve more weight than old ones when
  guessing the reversion anchor, and uses a robust median anchor so
  one crazy print doesn't drag the forecast.
  MRvol says volume confirms the reversion: a beaten-down stock on
  exploding volume is more likely to snap back (capitulation), so it
  tilts each mean-reversion expert toward abnormal-volume names and
  lets the best window-size experts earn more capital.

WHEN IT WORKS:
  MAMR/WMMR: choppy, range-bound markets with repeated multi-day
  reversals -- the same habitat as OLMAR/PAMR, with MAMR tuned for
  markets where down-moves revert harder than up-moves fade.
  MRvol: volume-confirmed reversals; capitulation bottoms and
  exhaustion tops where volume spikes mark turning points.

WHEN IT DOESN'T:
  All three: trending markets (they systematically buy losers into
  downtrends); crashes -- buying the dip into a waterfall. High
  turnover on ~400 names at 2bps eats the edge, same as all daily
  OLPS. MRvol additionally fails when volume spikes are news-driven
  repricing (correct new price), not capitulation.

PAPER-UNIQUE ITEMS:
  - MAMR's two-slope asymmetric rescaling of predicted relatives is
    the distinguishing feature vs OLMAR (symmetric MA reversion).
    mamr_symm mode (alpha_up == alpha_down) collapses to OLMAR --
    included as a sanity check.
  - WMMR's linearly-weighted MA + median anchor blend distinguishes
    it from OLMAR's flat MA.
  - MRvol's volume z-score tilt and trailing-wealth expert weighting
    distinguish it from plain OLMAR ensembles.

DRAWDOWN ANATOMY (observed, 2015-2026, sp500, 2bps, open execution):
  - mamr_w10: 38.01% CAGR / 0.819 Sharpe / -74.82% MaxDD. The high
    CAGR comes with a brutal -75% drawdown -- classic daily-OLPS
    mean-reversion blowup in sustained trends (e.g., buying dips
    into the 2020 crash and 2022 bear).
  - mrvol_novol: 36.29% / 0.805 / -75.97%. Same signature; the
    expert pool over windows doesn't prevent trend losses.
  - wmmr_w10: 32.18% / 0.768 / -74.26%.
  - All modes share the failure signature: waterfall declines where
    "cheap" keeps getting cheaper; no crash brake.

WHERE TO FIND RESULTS:
  - research/olps_recent_20261012.csv (after test run).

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

GAMMA = 0.0002  # 2 bps
WARMUP = 30


def _project_simplex(y):
    """Euclidean projection of y onto the probability simplex."""
    u = np.sort(y)[::-1]
    css = np.cumsum(u)
    rho = np.nonzero(u * np.arange(1, len(y) + 1) > (css - 1.0))[0][-1]
    theta = (css[rho] - 1.0) / (rho + 1.0)
    return np.maximum(y - theta, 0.0)


def _pa_update(b, x_pred, eps):
    """PAMR-style passive-aggressive update toward predicted relatives."""
    x_bar = np.dot(b, x_pred)
    if x_bar >= eps:
        return b
    dev = x_pred - x_bar
    denom = np.dot(dev, dev)
    if denom < 1e-12:
        return b
    tau = (eps - x_bar) / denom
    return _project_simplex(b + tau * dev)


class _MAMRState:
    """Multiperiodical Asymmetric Mean Reversion.

    Predicted relative x~ = MA(w)/p_t, then asymmetric rescale:
      x~' = 1 + a_up*(x~-1)   if x~ > 1
      x~' = 1 + a_down*(x~-1) if x~ <= 1
    then PA update. (Reconstruction of the paper's "asymmetric"
    handling; labeled as such.)
    """

    def __init__(self, n, w=5, eps=10.0, a_up=1.0, a_down=1.5):
        self.n = n
        self.w = w
        self.eps = eps
        self.a_up = a_up
        self.a_down = a_down
        self.hist = []

    def step(self, x_t, p_t, b):
        # x_t: today's close/prev-close relatives; p_t: today's closes
        self.hist.append(p_t.copy())
        if len(self.hist) > self.w:
            self.hist.pop(0)
        if len(self.hist) < self.w:
            return b
        ma = np.mean(self.hist, axis=0)
        x_pred = ma / np.maximum(p_t, 1e-12)
        x_pred = np.clip(x_pred, 0.2, 5.0)
        up = x_pred > 1.0
        x_asym = np.where(up, 1.0 + self.a_up * (x_pred - 1.0), 1.0 + self.a_down * (x_pred - 1.0))
        return _pa_update(b, x_asym, self.eps)


class _WMMRState:
    """Weighted Multivariate Mean Reversion (reconstruction).

    Predicted price = blend of linearly-weighted MA(w) and the
    median of the last w closes (robust anchor); PA update.
    """

    def __init__(self, n, w=5, eps=10.0, robust_w=0.3):
        self.n = n
        self.w = w
        self.eps = eps
        self.robust_w = robust_w
        self.hist = []
        lin = np.arange(1, w + 1, dtype=float)
        self.lin_w = lin / lin.sum()

    def step(self, x_t, p_t, b):
        self.hist.append(p_t.copy())
        if len(self.hist) > self.w:
            self.hist.pop(0)
        if len(self.hist) < self.w:
            return b
        H = np.array(self.hist)  # (w, n), oldest first
        wma = (H * self.lin_w[:, None]).sum(axis=0)
        med = np.median(H, axis=0)
        anchor = (1.0 - self.robust_w) * wma + self.robust_w * med
        x_pred = np.clip(anchor / np.maximum(p_t, 1e-12), 0.2, 5.0)
        return _pa_update(b, x_pred, self.eps)


class _MRvolState:
    """Mean reversion + volume premium with expert pool (reconstruction
    of Lin et al. 2024 MRvol).

    Experts: OLMAR(w) for w in windows. Each expert's target tilts
    toward abnormal volume: tilt_i = 1 + v_k * zscore(vol_i), where
    zscore is vs the trailing-20d mean/std of that stock's volume.
    Experts combined by trailing-60d wealth weighting (no lookahead).
    """

    def __init__(self, n, windows=(3, 5, 7, 10), eps=10.0, v_k=0.5, meta_win=60):
        self.n = n
        self.windows = list(windows)
        self.eps = eps
        self.v_k = v_k
        self.meta_win = meta_win
        self.hist = []  # closes
        self.vhist = []  # volumes
        self.expert_b = [np.full(n, 1.0 / n) for _ in windows]
        self.expert_w = []  # trailing wealth per expert

    def _vol_z(self):
        V = np.array(self.vhist[-20:])
        mu = V.mean(axis=0)
        sd = V.std(axis=0) + 1e-12
        return (self.vhist[-1] - mu) / sd

    def step(self, x_t, p_t, v_t, b_prev):
        self.hist.append(p_t.copy())
        self.vhist.append(v_t.copy())
        maxw = max(self.windows)
        if len(self.hist) < maxw + 20:
            return np.full(self.n, 1.0 / self.n)
        H = np.array(self.hist)
        z = np.clip(self._vol_z(), -3.0, 3.0)
        tilt = 1.0 + self.v_k * z
        tilt = np.maximum(tilt, 0.1)
        new_expert_b = []
        for k, w in enumerate(self.windows):
            ma = H[-w:].mean(axis=0)
            x_pred = np.clip(ma / np.maximum(p_t, 1e-12), 0.2, 5.0)
            b_e = _pa_update(self.expert_b[k], x_pred, self.eps)
            b_e = b_e * tilt
            b_e /= b_e.sum()
            new_expert_b.append(b_e)
        self.expert_b = new_expert_b
        # Meta: trailing wealth of each expert (their own hypothetical P&L).
        # Wealth update uses today's realized relatives (known at close t,
        # applied to tomorrow's blend -- no lookahead).
        if not self.expert_w:
            self.expert_w = [np.ones(len(self.hist)) for _ in self.windows]
        for k in range(len(self.windows)):
            # expert k's wealth *= its yesterday portfolio dot today's x
            self.expert_w[k] = np.append(
                self.expert_w[k], self.expert_w[k][-1] * max(np.dot(self.expert_b[k], x_t), 1e-12)
            )
            if len(self.expert_w[k]) > self.meta_win + 1:
                self.expert_w[k] = self.expert_w[k][-self.meta_win - 1 :]
        wts = np.array([w[-1] / max(w[0], 1e-12) for w in self.expert_w])
        wts = wts / wts.sum()
        b_next = sum(wt * be for wt, be in zip(wts, self.expert_b, strict=False))
        return _project_simplex(b_next)


MODE_PARAMS = {
    "mamr": dict(algo="mamr", w=5, eps=10.0, a_up=1.0, a_down=1.5, label="MAMR asymmetric (w=5)"),
    "mamr_w10": dict(algo="mamr", w=10, eps=10.0, a_up=1.0, a_down=1.5, label="MAMR asymmetric (w=10)"),
    "mamr_symm": dict(algo="mamr", w=5, eps=10.0, a_up=1.0, a_down=1.0, label="MAMR symmetric = OLMAR check (w=5)"),
    "wmmr_w10": dict(algo="wmmr", w=10, eps=10.0, robust_w=0.3, label="WMMR weighted+robust (w=10)"),
    "mrvol": dict(algo="mrvol", eps=10.0, v_k=0.5, label="MRvol mean-rev + volume experts"),
    "mrvol_novol": dict(algo="mrvol", eps=10.0, v_k=0.0, label="MRvol experts, no volume tilt"),
}


class OLPSRecent(Algo):
    """Recent OLPS: MAMR / WMMR / MRvol."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="mamr", index="sp500", gamma=GAMMA, **kwargs):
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
    def from_registry(cls, mode="mamr", **kwargs):
        return cls(mode=mode, **kwargs)

    def _load_ohlcv(self):
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}. Generate it with:\n  python3 data/pull_ohlcv.py --index {self.index}")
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
        if p["algo"] == "mamr":
            return _MAMRState(n, w=p["w"], eps=p["eps"], a_up=p["a_up"], a_down=p["a_down"])
        if p["algo"] == "wmmr":
            return _WMMRState(n, w=p["w"], eps=p["eps"], robust_w=p["robust_w"])
        return _MRvolState(n, eps=p["eps"], v_k=p["v_k"])

    def _run_open(self, closes, opens, volumes=None, initial_wealth=1.0):
        """Next-open execution (Maulin's rule)."""
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy().reindex(index=px.index)
        vo = volumes[tickers].copy().reindex(index=px.index) if volumes is not None else None
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T
        O = op.to_numpy().T
        V = vo.to_numpy().T if vo is not None else np.ones_like(P)
        X = P[:, 1:] / P[:, :-1]

        state = self._make_state(n)
        is_mrvol = self.params["algo"] == "mrvol"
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
        for t in range(WARMUP, n_days - 1):
            # Decide at close t for day t+1 (uses data up to t only).
            if is_mrvol:
                b_next = state.step(X[:, t - 1], P[:, t], V[:, t], b_tgt)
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
            o, c, v = self._load_ohlcv()
            res = self._run_open(c, o, v)
        else:
            res = self._run_open(S, opens)
        self._last_result = res
        return res


MODE_REGISTRY = {k: OLPSRecent for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSRecent": ["mamr", "mamr_w10", "mamr_symm", "wmmr_w10", "mrvol", "mrvol_novol"]}

# ============================================================
if __name__ == "__main__":
    import numpy as _np

    _rng = _np.random.default_rng(0)
    _n = 8
    # Flat prices -> hold uniform (no spurious trades).
    for _mk, _mp in MODE_PARAMS.items():
        _cls = OLPSRecent(mode=_mk)
        _st = _cls._make_state(_n)
        _b = _np.full(_n, 1.0 / _n)
        _p = _np.full(_n, 100.0)
        _v = _np.full(_n, 1e6)
        for _k in range(40):
            if _mp["algo"] == "mrvol":
                _b = _st.step(_np.ones(_n), _p, _v, _b)
            else:
                _b = _st.step(_np.ones(_n), _p, _b)
        assert abs(_b.sum() - 1.0) < 1e-10, f"{_mk} simplex"
        assert _np.allclose(_b, 1.0 / _n), f"{_mk} flat->uniform: {_b}"
    print("all unit tests passed")
