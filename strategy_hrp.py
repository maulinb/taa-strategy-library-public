#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hierarchical Risk Parity (HRP) -- Marcos Lopez de Prado (2016).

SOURCE:
  - Marcos Lopez de Prado, "Building Diversified Portfolios that
    Outperform Out of Sample," Journal of Portfolio Management, 2016
    (doi 10.3905/jpm.2016.42.4.059).
  - Status: RECONSTRUCTION FROM PAPER TEXT (open-access preprint read;
    no local PDF). The three-phase procedure below follows the paper's
    Sections 2-4 and the well-known reference implementation (mlfinlab);
    formulas were transcribed 2026-10-12.
  - What was implemented:
      hrp_252  HRP on S&P 500, 252-trading-day trailing covariance,
               monthly rebalance.
      hrp_126  Same with 126-day covariance (more responsive).
      hrp_63   Same with 63-day covariance (most responsive).
  - Deviations / reconstruction choices:
      * Paper is a framework paper (Monte Carlo horse-races vs CLA), not
        a single backtest recipe: lookback, rebalance frequency and
        universe are OUR choices (monthly rebalance, S&P 500 PIT members
        with complete history). There is no single "published number" to
        replicate; validation is internal (see below).
      * Paper assumes close-to-close execution; we use Maulin's
        next-OPEN execution (signal at month-end close t, trade at
        open t+1).
      * Covariance estimated from daily LOG returns over the lookback;
        paper is silent on estimator details for a live implementation.
      * Universe: PIT S&P 500 members at the test start intersected with
        names having complete open AND close history (like
        strategy_olps_modern.py), NOT the paper's simulated data.

ALGORITHM INTUITION:
  Markowitz optimization inverts the covariance matrix, which blows up
  estimation error -- the optimizer "hallucinates" precision it does not
  have. HRP never inverts anything. It first clusters assets by how
  similarly they behave (correlation distance), then splits the portfolio
  recursively: at each split, the two halves get capital in inverse
  proportion to their variance (computed with naive inverse-variance
  weights inside each half). The result is a diversified portfolio that
  is stable out of sample because every step only uses variances and a
  tree ordering, never a matrix inverse.

WHEN IT WORKS:
  Any market where diversification across imperfectly correlated assets
  pays -- which is most of the time. HRP shines when correlations are
  unstable (the tree re-clusters) and when some sleeves are much more
  volatile than others (recursive bisection down-weights them
  gracefully). It behaves like a "smart" risk parity that respects the
  correlation structure instead of assuming independence.

WHEN IT DOESN'T:
  Strong single-factor trends (e.g. 2020-2021 mega-cap momentum): HRP's
  diversification is a drag versus concentration, by construction.
  Flash crashes: the trailing covariance underestimates the new regime
  for the whole lookback window. Like all risk-based allocators, it
  cannot see a crash coming; it only rebalances after volatility
  reprices.

PAPER-UNIQUE ITEMS:
  - Correlation distance: d_ij = sqrt(0.5 * (1 - rho_ij)).
  - Single-linkage hierarchical clustering on the distance matrix, then
    quasi-diagonalization (leaf ordering) of the covariance matrix.
  - Recursive bisection: at each binary split, allocation between halves
    is inverse to their cluster variances, where each cluster's variance
    is computed with inverse-variance (1/diag) weights inside the
    cluster. No matrix inversion anywhere.
  - Lopez de Prado's key claim vs CLA (Critical Line Algorithm): HRP is
    more stable out of sample because it does not invert Sigma.

DRAWDOWN ANATOMY (observed, 2016-2026, sp500, 2bps, open execution;
exact depths per mode: data/hrp_validation_20261012.csv):
  - COVID crash (peak 2020-02-14, trough 2020-03-23, -36.36% on
    hrp_252, recovered 2020-08-10): trailing 252d covariance was tuned
    to the low-vol 2019 regime; the tree held equity-concentrated
    clusters into the crash. Mechanism: backward-looking risk model,
    no crash brake. (Observed.)
  - 2022 grinding bear: correlations spiked toward 1, compressing the
    tree -- diversification benefit evaporated exactly when needed.
    Mechanism: correlation breakdown under stress. (Observed.)
  - Lesson: HRP diversifies *estimated* risk; it cannot diversify a
    regime change in the estimates themselves. MaxDD -35.0% to -36.4%
    across modes (vs -55% for cap-weighted SPY on the same window).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (HRP / Lopez de Prado 2016).
  - Full-library run: data/final_summary_report.csv (modes hrp_252,
    hrp_126, hrp_63) -- post-fix re-run pending at time of writing.
  - Mode-level validation: data/hrp_validation_20261012.csv.
  - Plots: plots/<mode>_*.png via utils_plotting.plot_standard_dashboard.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  recursive-bisection split rule (inverse cluster variance) and the
  single-linkage quasi-diagonal ordering are the paper's load-bearing
  choices -- do not "simplify" to plain inverse-variance without
  renaming the strategy. Lookback/rebalance are OUR parameters, not the
  paper's. Mark "needs review" over wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage
from scipy.spatial.distance import squareform

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult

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

GAMMA = 0.0002  # default transaction cost rate (2bps)

MODE_PARAMS = {
    "hrp_252": {"lookback": 252},
    "hrp_126": {"lookback": 126},
    "hrp_63": {"lookback": 63},
}

HRP_MODE_REGISTRY = {
    mode: {
        "label": f"HRP (Lopez de Prado 2016), {p['lookback']}d covariance, monthly",
        "lookback": p["lookback"],
        # Ticker ROLES (per-algorithm, not global): HRP's "universe" role is
        # the PIT index whose members form the allocation set.
        "tickers": {"universe": "sp500"},
    }
    for mode, p in MODE_PARAMS.items()
}
# Back-compat alias (older files expose MODE_REGISTRY).
MODE_REGISTRY = HRP_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HRP": ["hrp_252", "hrp_126", "hrp_63"]}


# --------------------------------------------------------------------------
# HRP core (Lopez de Prado 2016, Sec. 2-4)
# --------------------------------------------------------------------------


def _quasi_diag_order(link):
    """Leaf ordering from single-linkage (quasi-diagonalization)."""
    link = link.astype(int)
    sort_ix = pd.Series([link[-1, 0], link[-1, 1]])
    n = link[-1, 3]
    while sort_ix.max() >= n:
        sort_ix.index = range(0, sort_ix.shape[0] * 2, 2)
        df0 = sort_ix[sort_ix >= n]
        i = df0.index
        j = df0.values - n
        sort_ix[i] = link[j, 0]
        df1 = pd.Series(link[j, 1], index=i + 1)
        sort_ix = pd.concat([sort_ix, df1]).sort_index()
        sort_ix.index = range(sort_ix.shape[0])
    return sort_ix.tolist()


def _cluster_var_np(cov_np, idx):
    """Variance of a cluster (by integer indices) under inverse-variance
    weights. cov_np: numpy array. No matrix inversion."""
    sub = cov_np[np.ix_(idx, idx)]
    d = np.diag(sub)
    iv = 1.0 / np.maximum(d, 1e-16)
    iv = iv / iv.sum()
    return float(iv @ sub @ iv)


def hrp_weights(cov):
    """Hierarchical Risk Parity weights from a covariance DataFrame.

    cov: pd.DataFrame (n x n), assets as index/columns.
    Returns pd.Series of weights summing to 1, all >= 0.
    Zero-variance / non-finite assets are dropped before clustering.
    """
    # Drop zero-variance assets (undefined correlation).
    var = np.diag(cov.values)
    ok = np.isfinite(var) & (var > 1e-12)
    if ok.sum() < 2:
        # Degenerate: uniform over the valid assets (or all if none).
        valid = [a for a, o in zip(cov.columns, ok, strict=False) if o] or list(cov.columns)
        w = pd.Series(0.0, index=cov.columns)
        w[valid] = 1.0 / len(valid)
        return w
    assets = [a for a, o in zip(cov.columns, ok, strict=False) if o]
    cov_np = cov.values[np.ix_(ok, ok)]
    std = np.sqrt(np.diag(cov_np))
    corr = cov_np / np.outer(std, std)
    corr = np.clip(corr, -1.0, 1.0)
    corr[~np.isfinite(corr)] = 0.0
    dist = np.sqrt(np.maximum(0.0, 0.5 * (1.0 - corr)))
    np.fill_diagonal(dist, 0.0)
    link = linkage(squareform(dist, checks=False), method="single")
    order = _quasi_diag_order(link)

    w = np.ones(len(assets))
    # Iterative bisection on index lists (numpy hot loop).
    stack = [order]
    while stack:
        cl = stack.pop()
        if len(cl) <= 1:
            continue
        split = len(cl) // 2
        c1, c2 = cl[:split], cl[split:]
        v1 = _cluster_var_np(cov_np, c1)
        v2 = _cluster_var_np(cov_np, c2)
        denom = v1 + v2
        a1 = 1.0 - v1 / denom if denom > 0 else 0.5
        w[c1] *= a1
        w[c2] *= 1.0 - a1
        stack.append(c1)
        stack.append(c2)
    w = w / w.sum()
    # w[i] is the weight for assets[i].
    out = pd.Series(0.0, index=cov.columns)
    for i, a in enumerate(assets):
        out[a] = w[i]
    return out


# --------------------------------------------------------------------------
# Strategy
# --------------------------------------------------------------------------


class HRP(Algo):
    """Hierarchical Risk Parity (Lopez de Prado 2016), monthly rebalance."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, mode="hrp_252", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        self.lookback = MODE_PARAMS[mode]["lookback"]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="hrp_252", **kwargs):
        cfg = HRP_MODE_REGISTRY.get(mode, {})
        kw = dict(kwargs)
        kw.setdefault("index", cfg.get("tickers", {}).get("universe", "sp500"))
        return cls(mode=mode, **kw)

    # -- data ------------------------------------------------------------
    def _load_ohlcv(self):
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}. Generate it with:\n  python3 data/pull_ohlcv.py --index {self.index}")
        df = pd.read_parquet(path)
        return df["Open"], df["Close"]

    def _universe(self, closes, opens):
        """PIT index members at the first date, intersected with tickers
        having complete open AND close history."""
        start = closes.index[0].date().isoformat()
        members = members_on(self.index, start)
        if not members:
            members = members_on(self.index, "1996-01-01")
        avail = [t for t in members if t in closes.columns and t in opens.columns]
        sub_c = closes.loc[:, avail]
        sub_o = opens.loc[:, avail]
        return [t for t in avail if sub_c[t].notna().all() and sub_o[t].notna().all()]

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Monthly rebalance, next-open execution (Maulin's rule).

        Signal at the LAST TRADING day of each calendar month (derived
        from the price index itself, never calendar month-end labels):
        HRP weights from the trailing `lookback` daily log-returns.
        Trade at the next open; hold shares (drift) between rebalances.
        """
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy().sort_index()
        op = opens[tickers].copy().reindex(index=px.index)

        # Last trading day of each calendar month, from the price index.
        last_td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        # First signal needs `lookback` days of history.
        first_ok = px.index[self.lookback]

        rebal = {}
        logret_np = np.log(px.values / np.roll(px.values, 1, axis=0))
        logret_np[0, :] = np.nan
        # Integer positions of signal dates for O(1) window slicing.
        pos_of = {d: i for i, d in enumerate(px.index)}
        for d in last_td:
            if d < first_ok:
                continue
            i = pos_of[d]
            # Trailing `lookback` log-returns ending ON date d (inclusive),
            # matching the old logret.loc[:d].tail(lookback).
            window = logret_np[i - self.lookback + 1 : i + 1, :]
            if window.shape[0] < self.lookback:
                continue
            cov = pd.DataFrame(np.cov(window.T), index=tickers, columns=tickers)
            # Guard: drop zero-variance names (shouldn't happen w/ filter).
            nz = np.diag(cov.values) > 1e-12
            if nz.sum() < 2:
                continue
            use = [t for t, ok in zip(tickers, nz, strict=False) if ok]
            w = hrp_weights(cov.loc[use, use])
            rebal[d] = w.reindex(tickers).fillna(0.0)

        if not rebal:
            raise ValueError("No rebalance dates; check data/universe.")

        start_date = min(rebal)
        # We trade at the open AFTER the signal; find first tradable open.
        idx = px.index
        pos = idx.get_loc(start_date)
        first_trade = idx[pos + 1] if pos + 1 < len(idx) else None
        if first_trade is None:
            raise ValueError("Signal on last available date; nothing to run.")
        self._start_date = first_trade

        px = px.loc[first_trade:].sort_index()
        op = op.loc[first_trade:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # Map signal date -> next trading day (execution at open).
        exec_dates = {}
        for sig in rebal:
            if sig < first_trade:
                continue
            p = idx.get_loc(sig)
            if p + 1 < len(idx):
                exec_dates[idx[p + 1]] = rebal[sig]

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        shares = pd.Series(0.0, index=tickers)
        current_value = initial_wealth
        allocated = False
        turnover = pd.Series(0.0, index=px.index)
        equity_gross = pd.Series(index=px.index, dtype=float)

        for date in px.index:
            if date in exec_dates:
                w_target = exec_dates[date]
                if w_target.abs().sum() > 0:
                    # Drifted weights at the open, pre-trade.
                    if allocated and current_value > 0:
                        w_pre = (shares * op.loc[date]) / ((shares * op.loc[date]).sum())
                    else:
                        w_pre = pd.Series(0.0, index=tickers)
                    turnover.loc[date] = (w_target - w_pre).abs().sum() / 2.0
                    dollar_alloc = w_target * current_value
                    shares = (dollar_alloc / op.loc[date].replace(0.0, np.nan)).fillna(0.0)
                    allocated = True
            if allocated:
                current_value = (shares * px.loc[date]).sum()
                B_d.loc[date] = (shares * px.loc[date]) / current_value if current_value > 0 else 0.0
            else:
                B_d.loc[date] = 0.0
            equity_gross.loc[date] = current_value

        # Net returns: gross equity path with gamma charged on turnover.
        rets_net = (equity_gross / equity_gross.shift(1)).fillna(1.0)
        rets_net = rets_net * (1.0 - self.gamma * turnover)
        # Day 1: no prior equity; start from initial wealth, no cost.
        rets_net.iloc[0] = 1.0
        equity_net = rets_net.cumprod() * initial_wealth

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = turnover
        res.equity_net = equity_net
        res.tickers_used = tickers
        return res

    def run(self, S, n_jobs=1, log_progress=True, opens=None):
        if opens is None:
            opens, closes = self._load_ohlcv()
            res = self._run_open(closes, opens)
        else:
            res = self._run_open(S, opens)
        self._last_result = res
        return res


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in HRP_MODE_REGISTRY:
        _smoke_algo = HRP.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit test: diagonal covariance -> inverse-variance weights.
    _rng = np.random.default_rng(0)
    _n = 8
    _vars = _rng.uniform(0.5, 2.0, _n)
    _cov = pd.DataFrame(np.diag(_vars), index=[f"A{i}" for i in range(_n)], columns=[f"A{i}" for i in range(_n)])
    _w = hrp_weights(_cov)
    _iv = (1.0 / _vars) / (1.0 / _vars).sum()
    assert np.allclose(_w.values, _iv, atol=1e-10), "HRP != IVP on diagonal cov"
    assert abs(_w.sum() - 1.0) < 1e-12 and (_w >= 0).all()
    print("unit test OK: diagonal covariance -> inverse-variance weights")
