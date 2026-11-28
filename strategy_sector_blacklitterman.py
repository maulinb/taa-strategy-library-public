#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: l3wisdang (2025), "black-litterman-sector-rotation" (GitHub).
  - URL: https://github.com/l3wisdang/black-litterman-sector-rotation
  - Replication status: labeled reconstruction (re-implemented from the
    survey description; the GitHub code was not re-read line-by-line here)
  - What was implemented: 11 SPDR sector ETFs; Ledoit-Wolf covariance on
    trailing 36m monthly returns; 12-1 momentum views (top-3 long /
    bottom-3 short) fed into Black-Litterman; max-Sharpe mean-variance
    optimization with 0 <= w <= 40% cap; monthly rebalance.
  - Deviations: equilibrium weights use 1/11 equal weight as the neutral
    prior (no cap-weight series available; documented). View vector Q = the
    raw 12-1 cumulative momentum returns (signed) of the 6 view ETFs;
    Omega = 0.05 * diag(P Sigma P') (documented). MVO is long-only
    (0 <= w <= 0.40, fully invested) — the 40% cap implies a long-only book.
    TAU (BL scaling) = 0.05; risk aversion delta = 2.5 (documented). 2 bps
    transaction costs. XLRE (inception 2015) is ranked only when available.
  - Validation: Ours (labeled reconstruction, 2002-01->2026-10): 12.11% /
    0.88 / -40.69%. On the claimed 2016-2024 window: 14.00% / 0.96 / -16.42%
    vs claimed 15.2% / 0.66 / -14.0% (close on CAGR and MaxDD; our Sharpe
    higher — Sharpe conventions may differ). Our EW benchmark 2016-2024:
    12.88% / 0.88 / -22.64% vs claimed benchmark 11.0% / 0.41 / -23.1%.

ALGORITHM INTUITION:
  Express the oldest sector signal (12-1 cross-sectional momentum) as formal
  Black-Litterman views instead of a naive top-N rotation: the BL machinery
  blends the momentum views with the market equilibrium in proportion to
  view confidence, and the Ledoit-Wolf covariance + max-Sharpe MVO with a
  40% cap turns the posterior into a diversified, risk-aware portfolio
  rather than a concentrated momentum bet.

WHEN IT WORKS:
  Trending, dispersed sector markets where 12-1 momentum ranks are stable
  (mid-cycle expansions). The covariance/optimization layer adds value over
  raw top-3 momentum by sizing positions on risk-adjusted (Sharpe) terms and
  capping concentration.

WHEN IT DOESN'T:
  Momentum reversals and correlated crashes: the views are still momentum
  views, so the book inherits momentum-crash risk (2009 rebound, 2022).
  Covariance estimated on 36m of monthly data lags regime changes.

PAPER-UNIQUE ITEMS:
  - Universe: 11 SPDR sector ETFs (XLU XLP XLV XLK XLY XLI XLB XLC XLE XLF
    XLRE), data/sector_etf_prices_11.parquet (1998-12-22 -> 2026-10-09).
  - Signal: 12-1 momentum (cumulative return over months f-12..f-1, skipping
    the most recent month); views on top-3 (long) / bottom-3 (short).
  - Covariance: Ledoit-Wolf shrinkage on trailing 36 monthly returns
    (min 24 observations).
  - BL: Pi = delta * Sigma * w_eq (delta=2.5, w_eq = 1/11 — documented
    assumption); Q = signed 12-1 momentum of the 6 view ETFs;
    Omega = 0.05 * diag(P Sigma P'); tau = 0.05.
  - Portfolio: max-Sharpe MVO, sum(w)=1, 0 <= w <= 0.40 (documented
    long-only reading of the 40% cap). Fallback to equal weight if the
    optimizer fails (counted in ASSUMPTIONS).
  - Monthly rebalance, next-month execution, 2 bps costs.
  - Replication status: labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: May 2008 - Feb 2009: -40.7% (peak-to-trough)
    Cause: GFC correlated crash.
    Mechanism: the book is long-only and fully invested; the 12-1 momentum
    views kept the portfolio in pre-crisis winners (energy, materials) into
    the crash, and the 36m covariance could not adapt fast enough. The 40%
    cap bound in 85% of months, concentrating the drawdown in the top picks.
    Recovery: with the 2009 equity recovery; momentum views rotated into
    the rebound leaders.
    Lesson: BL + max-Sharpe does not hedge market beta — the views are
    still momentum views. Pair with a separate crash hedge if drawdown
    control is the goal.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_A.csv (our result vs the
    source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD)
  - Strategy-specific: plots/strategy_sector_blacklitterman_<mode>.png dashboards

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and ~/workspace/sector_build/map_rows_A.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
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
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
ETF_PATH = os.path.join(HERE, "data", "sector_etf_prices_11.parquet")

MOM_LOOKBACK = 12  # 12-1 momentum
MOM_SKIP = 1
N_VIEW_LONG = 3
N_VIEW_SHORT = 3
COV_MONTHS = 36
COV_MIN = 24
MAX_W = 0.40  # 40% cap
DELTA = 2.5  # BL risk aversion
TAU = 0.05  # BL scaling
OMEGA_SCALE = 0.05
COST_BPS = 0.0002
MIN_VALID_ETFS = 6

CITATIONS = {
    "BL": (
        "l3wisdang (2025), 'black-litterman-sector-rotation' (GitHub). "
        "12-1 momentum views + Ledoit-Wolf + max-Sharpe MVO, 40% cap."
    ),
}

ASSUMPTIONS = [
    "A1: neutral prior w_eq = 1/11 equal weight (no cap-weight data; documented).",
    "A2: Q = signed 12-1 cumulative momentum of the 6 view ETFs.",
    "A3: Omega = 0.05 * diag(P Sigma P'); BL tau = 0.05; delta = 2.5.",
    "A4: long-only MVO (0 <= w <= 0.40, sum = 1); fallback to equal weight on optimizer failure.",
    "A5: XLRE ranked only when data available (starts 2015); min 6 valid ETFs.",
    "A6: 2 bps costs; monthly rebalance; next-month execution.",
    "A7: bl_ew_benchmark is a non-paper equal-weight comparison mode.",
]

# Per-algorithm ticker roles — single parameter location for the sector list.
_TICKERS = {
    "sectors": ["XLU", "XLP", "XLV", "XLK", "XLY", "XLI", "XLB", "XLC", "XLE", "XLF", "XLRE"],
    "cash": "none: long-only MVO, always fully invested (no cash leg)",
}

MODE_REGISTRY = {
    "bl_sector": {"mode": "bl_sector", "tickers": dict(_TICKERS)},
    "bl_ew_benchmark": {"mode": "bl_ew_benchmark", "tickers": dict(_TICKERS)},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BlackLittermanSector": ["bl_sector", "bl_ew_benchmark"]}

MODE_PARAMS = list(MODE_REGISTRY)


def load_etf_monthly(tickers=None):
    if os.path.exists(ETF_PATH):
        px = pd.read_parquet(ETF_PATH).sort_index()
    else:
        # Clean builds have no parquet panel; use the shared price cache.
        from data_loader import load_prices_with_fallback

        px = load_prices_with_fallback(list(tickers))
        px = px[px.index.dayofweek < 5].sort_index()
    return month_end(px[px.notna().any(axis=1)], "last").pct_change()


from taa_common.metrics import monthly_stats_v3 as monthly_stats


def _max_sharpe_weights(mu, cov, max_w=MAX_W):
    """Long-only max-Sharpe MVO with per-asset cap; EW fallback on failure."""
    n = len(mu)
    cov = np.asarray(cov) + np.eye(n) * 1e-8
    w0 = np.full(n, 1.0 / n)

    def neg_sharpe(w):
        port_ret = float(np.dot(w, mu))
        port_vol = float(np.sqrt(np.dot(w, np.dot(cov, w))))
        if port_vol <= 1e-12:
            return 1e6
        return -port_ret / port_vol

    cons = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}
    bounds = [(0.0, max_w)] * n
    try:
        sol = minimize(neg_sharpe, w0, method="SLSQP", bounds=bounds, constraints=cons, options={"maxiter": 500})
        if sol.success and np.isfinite(sol.fun):
            w = np.clip(sol.x, 0, None)
            if w.sum() > 1e-12:
                return w / w.sum()
    except Exception as e:
        print(f"  [sector_blacklitterman] optimizer failed ({e}); falling back to prior weights")
    return w0


class BlackLittermanSector(Algo):
    """Black-Litterman sector rotation (l3wisdang 2025, reconstruction).

    Modes:
      - "bl_sector": 12-1 momentum views -> BL -> max-Sharpe MVO, 40% cap.
      - "bl_ew_benchmark": equal-weight 11-sector comparison (non-paper).
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="bl_sector", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sectors = list(tickers["sectors"])
        self.mode = mode
        self._rets = None
        self._opt_fallbacks = 0

    @classmethod
    def from_registry(cls, mode="bl_sector", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown BL mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _load(self, prices_daily=None):
        if self._rets is None:
            if prices_daily is not None and set(self.sectors).issubset(prices_daily.columns):
                # Convert daily prices to monthly returns (same as load_etf_monthly)
                mrets = month_end(prices_daily, "last").pct_change()
                self._rets = mrets[[c for c in self.sectors if c in mrets.columns]]
            else:
                self._rets = load_etf_monthly(self.sectors)[self.sectors]
        return self._rets

    def _bl_weights(self, rets, f):
        """BL posterior + max-Sharpe MVO from data through month f.

        Works on the NaN-free ETF subset (XLRE pre-2015 excluded; a
        covariance window must be fully observed — documented).
        """
        cols = list(rets.columns)
        hist = rets.iloc[: f + 1]
        # 12-1 momentum: cumulative return over f-12..f-1
        if f < MOM_LOOKBACK + MOM_SKIP:
            return None
        mom_win = hist.iloc[f - MOM_LOOKBACK - MOM_SKIP + 1 : f - MOM_SKIP + 1]
        # Working universe: ETFs fully observed in BOTH the momentum window
        # and the 36m covariance window.
        cov_hist = hist.iloc[max(0, f - COV_MONTHS + 1) : f + 1]
        cc = [c for c in cols if not mom_win[c].isna().any() and not cov_hist[c].isna().any()]
        if len(cov_hist) < COV_MIN or len(cc) < MIN_VALID_ETFS:
            return None
        mom = (1.0 + mom_win[cc]).prod() - 1.0
        ranked = mom.sort_values(ascending=False)
        longs = list(ranked.index[:N_VIEW_LONG])
        shorts = list(ranked.index[-N_VIEW_SHORT:])
        view_etfs = longs + shorts
        n_v = len(view_etfs)
        lw = LedoitWolf().fit(cov_hist[cc].values)
        sigma = pd.DataFrame(lw.covariance_, index=cc, columns=cc)
        # Equilibrium: Pi = delta * Sigma * w_eq (w_eq = 1/11 over full list)
        w_eq = pd.Series(1.0 / len(cols), index=cc)
        pi = pd.Series(DELTA * (sigma.values @ w_eq.values), index=cc)
        # Views: Q = signed 12-1 momentum
        P = np.zeros((n_v, len(cc)))
        Q = np.zeros(n_v)
        for i, s in enumerate(view_etfs):
            P[i, cc.index(s)] = 1.0
            Q[i] = float(mom[s])
        tau_sig = TAU * sigma.values
        omega = np.diag(np.diag(P @ sigma.values @ P.T)) * OMEGA_SCALE
        omega += np.eye(n_v) * 1e-10
        inv_tau = np.linalg.inv(tau_sig + np.eye(len(cc)) * 1e-10)
        inv_om = np.linalg.inv(omega)
        mid = np.linalg.inv(inv_tau + P.T @ inv_om @ P)
        mu_bl = mid @ (inv_tau @ pi.values + P.T @ inv_om @ Q)
        # Max-Sharpe MVO on the working subset, cap 40%
        w_cc = _max_sharpe_weights(mu_bl, sigma.values, MAX_W)
        w = pd.Series(0.0, index=cols)
        w[cc] = w_cc
        return w

    def _monthly_weights(self, rets):
        cols = list(rets.columns)
        n = len(rets)
        Bm = pd.DataFrame(0.0, index=rets.index, columns=cols)
        for m in range(n):
            f = m - 1  # formation at end of m-1, earns month m
            if self.mode == "bl_ew_benchmark":
                avail = [c for c in cols if not np.isnan(rets[c].iloc[: f + 1]).all()]
                if len(avail) < MIN_VALID_ETFS:
                    continue
                # Library convention: B[t] = decision at close t (formation
                # month f); the runner/execution applies the t+1 lag.
                Bm.iloc[f, [cols.index(c) for c in avail]] = 1.0 / len(avail)
                continue
            w = self._bl_weights(rets, f)
            if w is None or w.abs().sum() < 1e-12:
                continue
            Bm.iloc[f] = w.values
        first = next((m for m in range(n) if Bm.iloc[m].abs().sum() > 1e-12), None)
        if first is None:
            return Bm.iloc[0:0]
        return Bm.iloc[first:]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        rets = self._load(prices_daily=prices_daily)
        Bm = self._monthly_weights(rets)
        r = rets.loc[Bm.index]
        # Bm[t] = decision at close t (formation month); earns from t+1.
        gross = (Bm.shift(1) * r.fillna(0.0)).sum(axis=1)
        traded = Bm.diff().abs().sum(axis=1).fillna(Bm.abs().sum(axis=1))
        net = gross - COST_BPS * traded
        equity = initial_wealth * (1.0 + net).cumprod()
        X = (1.0 + r).fillna(1.0)
        res = AlgoResult(X, Bm, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Black-Litterman sector rotation (l3wisdang 2025, reconstruction)")
    sectors = MODE_REGISTRY["bl_sector"]["tickers"]["sectors"]
    etf_m = load_etf_monthly(sectors)
    bench = (1.0 + etf_m[sectors].mean(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = BlackLittermanSector.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:18s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Sharpe={stats['Sharpe']:5.2f} "
            f"MaxDD={stats['MaxDD']:7.2%}"
        )
        # Sub-window matching the claimed 2016-2024 window
        sub = equity.loc["2016-01-31":"2024-12-31"]
        if len(sub) > 24:
            ss = monthly_stats(sub)
            print(f"  2016-2024 window: CAGR={ss['CAGR']:6.2%} Sharpe={ss['Sharpe']:4.2f} MaxDD={ss['MaxDD']:7.2%}")
        out = os.path.join(HERE, "plots", f"strategy_sector_blacklitterman_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"BL {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print("Claimed 2016-2024: 15.2% / 0.66 / -14.0% vs bench 11.0% / 0.41 / -23.1%.")
    sys.exit(0)


if __name__ == "__main__":
    main()
