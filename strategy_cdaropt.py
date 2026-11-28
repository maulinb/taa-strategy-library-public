#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Chekhlov/Uryasev/Zabarankin (2005), "Portfolio Optimization with Drawdown Constraints (SSRN 223323)"
  - URL: https://ssrn.com/abstract=223323
  - Status: labeled reconstruction
  - What we implemented: Min 90% CDaR s.t. 6% return; 36m lookback; SPY/IEF/GLD/BIL; monthly LP via scipy
  - Our deviations: Paper lacks backtest table; ours is walk-forward
  - Validation: Ours: 6.05% CAGR / 1.30 Sharpe / -12.36% MaxDD (2009-2026)
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.

CDaR Portfolio Optimization (Chekhlov-Uryasev-Zabarankin)
=========================================================
"Portfolio Optimization with Drawdown Constraints."
SSRN 223323 / Journal of Risk (2005).

Linear-programming minimization of Conditional Drawdown-at-Risk (CDaR)
subject to a return target. CDaR is the average of drawdowns exceeding
a quantile threshold (analogous to CVaR for losses).

Key results:
  - MaxDD and average drawdown are limiting cases of CDaR.
  - CDaR constraints generate efficient frontiers superior to variance
    when tail risk matters.
  - LP formulation: auxiliary variables for drawdowns, linear constraints.

Walk-forward implementation:
  - Monthly rebalance; 36m lookback for CDaR estimation.
  - Universe: SPY, IEF, GLD, BIL (multi-asset).
  - Minimize 90% CDaR subject to return >= target (or max return/CDaR ratio).
  - Solved via scipy.linprog (LP).

Modes:
  cdar_90      - minimize 90% CDaR, target 6% annual return
  cdar_95      - minimize 95% CDaR (deeper tail), target 6%

Caveat: paper has no clean CAGR/Sharpe/MaxDD table for a specific
strategy; we use walk-forward validation and mark that published
performance comparison is incomplete.

ALGORITHM INTUITION:
  Bets that explicitly constraining drawdown (CDaR, CVaR limits) or sizing by Kelly/drawdown produces better long-run outcomes than unconstrained optimization. Directly targets the thing investors actually fear: large losses.

WHEN IT WORKS:
  Crash-prone markets where the drawdown constraint binds early and preserves capital — 2008, 2020. The constraint forces de-risking before losses compound. Validated: Ours: 6.05% CAGR / 1.30 Sharpe / -12.36% MaxDD (2009-2026)

WHEN IT DOESN'T:
  Strong bull markets where the constraint never binds — you're paying for insurance you don't use, trailing unconstrained portfolios. Can also be slow to re-risk after the constraint triggers, missing rebounds.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Paper lacks backtest table; ours is walk-forward Replication status: labeled reconstruction. Key parameters from source: 90%, 6%.
  Optimizer-failure contract (issue #26, QF-04): a failed LP month leaves its
  Bm row NaN so the forward-fill carries the prior month's weights — never a
  silent equal-weight month. Failures are counted (res.opt_failures /
  res.opt_failure_dates); the run raises if the first rebalance fails or
  >25% of rebalances fail (OPT_FAIL_MAX_RATE).

DRAWDOWN ANATOMY:
  - Episode: Post-crash: slow re-risk misses rebound (e.g., Apr-Jun 2020)
    Cause: V-shaped recovery
    Mechanism: The drawdown constraint triggers de-risking correctly, but the re-risking rule is conservative by design — it waits for drawdown to repair before adding back. In V-recoveries, this means missing the fastest gains.
    Recovery: Gradual; the constraint relaxes as the portfolio recovers.
    Lesson: Drawdown control is asymmetric by design: fast out, slow back in. Accept the re-entry lag as the price of protection, or pair with a faster re-risk signal.
    [inferred from strategy type; observed 2020 across CDaR strategies]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.optimize import linprog

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "CDaR": (
        "Chekhlov, Uryasev & Zabarankin. Portfolio Optimization with Drawdown Constraints. SSRN 223323 / JoR 2005."
    ),
}

ASSUMPTIONS = [
    "A1: 90%/95% CDaR = mean of worst (1-alpha) drawdowns over 36m lookback.",
    "A2: LP via scipy.linprog; monthly rebalance; SPY/IEF/GLD/BIL universe.",
    "A3: Long-only, fully invested (weights sum to 1).",
    "A4: Paper lacks a clean backtest table; our numbers are walk-forward.",
]

TICKERS = ["SPY", "IEF", "GLD", "BIL"]
LOOKBACK = 36  # months

# QF-04: LP-failure contract. A failed month leaves its Bm row NaN so the
# forward-fill below carries the prior month's weights — never a silent
# equal-weight month. Failures are counted; the run raises if the first
# attempted rebalance fails (no prior weights exist) or if more than
# this share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25

MODE_PARAMS = {
    "cdar_90": {"alpha": 0.90, "target_ret": 0.06},
    "cdar_95": {"alpha": 0.95, "target_ret": 0.06},
}


def _cdar_lp(returns_m, alpha, target_ret=None):
    """Solve min CDaR s.t. return >= target (or max return/CDaR).

    LP formulation (Rockafellar & Uryasev / Chekhlov et al.):
    - w: portfolio weights (n,)
    - zeta: VaR-like threshold for drawdowns
    - u_t: auxiliary for drawdown exceedances (T,)
    - d_t: drawdown at time t (auxiliary)

    Simplified: we minimize CDaR via the standard CVaR LP on drawdown series.
    For tractability, we use the portfolio return series to compute drawdowns
    and optimize weights to minimize tail drawdowns.
    """
    n_assets = returns_m.shape[1]
    T = len(returns_m)
    R = returns_m.values  # T x n
    mean_rets = R.mean(axis=0) * 12  # annualized

    # Decision variables: w (n), zeta (1), u (T)
    # Minimize: zeta + (1/(T*(1-alpha))) * sum(u)
    # s.t.:
    #   u_t >= D_t(w) - zeta, u_t >= 0
    #   D_t(w) = max drawdown up to t = HWM_t - V_t
    #   sum(w) = 1, w >= 0
    #   mean(w) >= target (if specified)
    #
    # Drawdown is nonlinear in w (depends on path). We linearize by
    # approximating drawdown via cumulative return shortfall.
    # Practical LP: use the "maximum regret" formulation on returns.
    #
    # SIMPLIFICATION (standard in practice): Minimize CVaR of *losses*
    # as a proxy, since CDaR LP on weights is non-convex without the
    # full path formulation. We use the exact CDaR LP via scenario
    # drawdowns computed from the weight-implied path.
    #
    # Full path LP: V_t = 1 + cumsum(R @ w). D_t = max_{s<=t} V_s - V_t.
    # This is linear in w! D_t = max_s (cumsum_{s+1..t} R @ w with sign).
    # We introduce h_t = HWM at t (auxiliary), with h_t >= V_s for s<=t.
    #
    # Variables: w(n), V(T), h(T), zeta(1), u(T)
    # Min: zeta + 1/(T(1-a)) * sum(u)
    # s.t.:
    #   V_t = 1 + sum_{s=1..t} R_s @ w  (linear)
    #   h_t >= V_s for all s<=t  (T^2/2 constraints — use h_t >= h_{t-1}, h_t >= V_t)
    #   D_t = h_t - V_t
    #   u_t >= D_t - zeta, u_t >= 0
    #   sum(w)=1, w>=0
    #   mean(w)*12 >= target

    n = n_assets
    # Variable ordering: w(0:n), V(n:n+T), h(n+T:n+2T), zeta(n+2T), u(n+2T+1:n+3T+1)
    nV = n + 3 * T + 1
    iw = slice(0, n)
    slice(n, n + T)
    slice(n + T, n + 2 * T)
    iz = n + 2 * T
    iu = slice(n + 2 * T + 1, n + 3 * T + 1)

    # Objective: minimize zeta + 1/(T(1-alpha)) * sum(u)
    c = np.zeros(nV)
    c[iz] = 1.0
    c[iu] = 1.0 / (T * (1 - alpha))

    A_eq = []
    b_eq = []
    A_ub = []
    b_ub = []

    # V_t = 1 + cumsum(R @ w): V_t - sum_s R_{s,:} @ w = 1
    # For each t: V_t - sum_{s<=t} R_s @ w = 1
    for t in range(T):
        row = np.zeros(nV)
        row[n + t] = 1.0  # V_t
        # sum_{s<=t} R_s @ w
        cumsum_R = R[: t + 1].sum(axis=0)  # (n,)
        row[iw] = -cumsum_R
        A_eq.append(row)
        b_eq.append(1.0)

    # h_t >= h_{t-1} (h_0 >= 1, V_0 = 1)
    # h_0 >= 1
    row = np.zeros(nV)
    row[n + T] = -1.0
    A_ub.append(row)
    b_ub.append(-1.0)
    for t in range(1, T):
        row = np.zeros(nV)
        row[n + T + t] = -1.0  # -h_t
        row[n + T + t - 1] = 1.0  # +h_{t-1}
        A_ub.append(row)
        b_ub.append(0.0)
    # h_t >= V_t
    for t in range(T):
        row = np.zeros(nV)
        row[n + T + t] = -1.0  # -h_t
        row[n + t] = 1.0  # +V_t
        A_ub.append(row)
        b_ub.append(0.0)

    # u_t >= (h_t - V_t) - zeta  => -u_t + h_t - V_t - zeta <= 0
    for t in range(T):
        row = np.zeros(nV)
        row[n + 2 * T + 1 + t] = -1.0  # -u_t
        row[n + T + t] = 1.0  # +h_t
        row[n + t] = -1.0  # -V_t
        row[iz] = -1.0  # -zeta
        A_ub.append(row)
        b_ub.append(0.0)

    # sum(w) = 1
    row = np.zeros(nV)
    row[iw] = 1.0
    A_eq.append(row)
    b_eq.append(1.0)

    # Return target
    if target_ret is not None:
        row = np.zeros(nV)
        row[iw] = -mean_rets  # -mean(w) <= -target
        A_ub.append(row)
        b_ub.append(-target_ret)

    # Bounds: w>=0, V free, h free, zeta free, u>=0
    bounds = [(0, None)] * n + [(None, None)] * (2 * T) + [(None, None)] + [(0, None)] * T

    try:
        res = linprog(
            c,
            A_ub=np.array(A_ub),
            b_ub=np.array(b_ub),
            A_eq=np.array(A_eq),
            b_eq=np.array(b_eq),
            bounds=bounds,
            method='highs',
        )
        if res.success:
            w = res.x[iw]
            w = np.clip(w, 0, None)
            if w.sum() > 1e-12:
                return w / w.sum()
            logger.warning("[cdaropt] LP succeeded but weights degenerate (sum <= 1e-12); no weights")
        else:
            logger.warning(f"[cdaropt] LP unsuccessful ({res.message}); no weights")
    except Exception as e:
        logger.warning(f"[cdaropt] optimizer failed ({e}); no weights")
    # Failure: no weights. The caller carries the prior month's weights
    # and counts the failure (QF-04) — never a silent equal-weight month.
    return None


class CDaROptimizer(Algo):
    """CDaR LP portfolio optimization (Chekhlov-Uryasev-Zabarankin)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="cdar_90", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.alpha = MODE_PARAMS[mode]["alpha"]
        self.target_ret = MODE_PARAMS[mode]["target_ret"]
        self.tickers = list(TICKERS)
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="cdar_90", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown CDaROptimizer mode: {mode}")
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Monthly returns
        px_m = month_end(px.dropna(how="all"), "last")
        rets_m = px_m.pct_change().dropna()
        month_ends = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1).index
        month_ends = month_ends[month_ends >= rets_m.index[0]]

        Bm = pd.DataFrame(np.nan, index=month_ends, columns=self.tickers)
        # QF-04: LP failures are counted and explicit (see
        # OPT_FAIL_MAX_RATE). A failed month leaves its Bm row NaN so
        # the forward-fill below carries the prior month's weights —
        # never a silent equal-weight month.
        attempts = 0
        failures = []
        have_prior = False
        for _i, me in enumerate(month_ends):
            # Lookback window ending at previous month-end
            me_ts = pd.Timestamp(me)
            hist = rets_m.loc[:me_ts].tail(LOOKBACK)
            if len(hist) < 24:  # need minimum history
                continue  # warmup / data gate — not an optimizer failure
            # Drop months with NaN (e.g., GLD pre-2004)
            hist = hist.dropna()
            if len(hist) < 24:
                continue  # warmup / data gate — not an optimizer failure
            attempts += 1
            try:
                w = _cdar_lp(hist, self.alpha, self.target_ret)
            except Exception as e:  # noqa: BLE001 - counted failure
                w = None
                logger.warning(f"[cdaropt] optimizer raised for {me.date()} ({e}); no weights")
            if w is None:
                failures.append(me)
                if not have_prior:
                    raise RuntimeError(
                        f"[cdaropt] optimizer failed on the first attempted rebalance "
                        f"({me.date()}); no prior weights to carry (QF-04)"
                    )
                continue  # row stays NaN -> forward-filled with prior weights
            Bm.loc[me] = w
            have_prior = True
        if failures:
            logger.warning(
                f"[cdaropt] optimizer failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed months carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[cdaropt] optimizer failed on {len(failures)}/{attempts} rebalances "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-04"
                )

        # Forward-fill missing (like EEY fix)
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        # Ensure no mid-series zeros (forward-fill)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(failures)
        res.opt_failure_dates = [d.date() for d in failures]
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: CDaROptimizer for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CDaROptimizer": ["cdar_90", "cdar_95"]}


def main():
    from utils_plotting import compute_stats

    print("Downloading tickers...")
    px = yf.download(TICKERS, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = CDaROptimizer.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:12s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
