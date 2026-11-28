#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONSTRAINED MAX DRAWDOWN (Dorador 2024)
=======================================

1. SOURCE
   Paper: Albert Dorador, "Constrained Max Drawdown: a Fast and Robust
   Portfolio Optimization Approach", Univ. of Wisconsin-Madison,
   arXiv:2401.02601 (Jan 2024).
   URL: https://export.arxiv.org/pdf/2401.02601
   Replication status: LABELED RECONSTRUCTION -- faithful
   implementation of the paper's Model 5 ("Maximum Drawdown portfolio
   optimization"), solved EXACTLY as a linear program (the paper's own
   formulation), run walk-forward on ETFs.
   What was implemented (paper Model 5, epigraph LP):
     max  y
     s.t. y <= r_t = sum_i r_it x_i   for t = 1..T   (worst-day return)
          sum_i mean_i x_i >= rho                     (min exp. return)
          sum_i x_i = 1                               (fully invested)
          0 <= x_i <= 0.5                             (50% ceiling kills
            the trivial 100%-in-one-asset solution)
   i.e. maximize the minimum daily portfolio return over the trailing
   window -- the paper's linearization of "minimize maximum drawdown".
   Walk-forward: monthly rebalance, trailing 252 trading days,
   universe SPY/IEF/GLD/BIL, next-close daily execution (Convention A:
   the month-end signal applies from the next trading day's close on
   close-to-close returns -- B.shift(1) in the code, NOT next-open).
   Paper's Model 6 (MILP refinement: x_i >= 0.05 z_i, x_i <= 0.5 z_i
   binary -- minimum 5% allocation if held) is DOCUMENTED but not
   implemented: no MILP solver in this environment, and the build spec
   calls for the tractable version. Model 5 is the paper's headline
   "Constrained Max Drawdown" contribution; Model 6 is its robustness
   refinement (3.7% vs 47.1% allocation change under perturbation).
   DISTINCT FROM strategy_cdaropt.py (Chekhlov/Uryasev/Zabarankin
   2005): CDaR minimizes the AVERAGE of drawdowns exceeding the
   alpha-quantile (CVaR of the drawdown distribution, with auxiliary
   drawdown-path variables). Dorador is MINIMAX: it maximizes the
   single worst daily portfolio return via an epigraph LP with only
   T+2 functional constraints and no drawdown-path variables at all.
   Different risk functional (worst-day vs tail-average), different
   LP, different behavior.
   Deviations (all labeled):
     [D1] Universe: 4 ETFs instead of the paper's ~400 S&P 500 stocks.
     [D2] rho = 0.0 (require non-negative expected daily return);
          paper's rho is a per-day minimum-return parameter.
     [D3] Walk-forward monthly (paper: one 3-month train / 3-month
          test split, Feb-May 2020 -> May-Aug 2020).
     [D4] Model 6 MILP not implemented (see above).
     [D5] Fallback chain (Nov 14, 2026, issue #27; QF-02 counting):
          (1) if the LP is infeasible (HiGHS status 2), retry ONCE
          with rho relaxed to just below the max achievable trailing
          mean under the 50% ceiling (greedy fill by descending mu at
          max_w, minus 1e-12); (2) only if the retry also fails, the
          previous month's weights are reused, counted, and logged
          (QF-02); the run raises if the first attempted rebalance
          fails (the initial equal-weight vector is not a real prev)
          or if >25% of attempted rebalances fail. NOTE: the issue's
          literal patch (rho_eff = mu.max()) does NOT work -- with the
          0.5 ceiling the max achievable mean is below mu.max() unless
          the top two means tie, so the literal retry stays infeasible
          on all four 2022 months; the corrected relaxation (max
          achievable mean) is what is implemented. Cause: rho=0 while
          the 50% ceiling forces a second holding whose trailing-252d
          mean is negative, so max achievable mu.x < 0 (BIL's mean is
          slightly positive; SPY/IEF/GLD are negative in those months).
          Retry count depends on the panel: main() on the raw CSV
          fires 5 retries (Jul-Oct 2022, Feb 2023); the runner fires 3
          (Aug-Oct 2022 only) because its panel (ffill + weekday
          filter) retains ~171 ffilled market-holiday rows, so the
          252-row window spans ~243 trading days and Jul 2022 /
          Feb 2023 solve at rho=0 there. Same-panel before/after:
          raw 2.82%/0.845/-14.58% -> 2.88%/0.839/-14.89%; runner
          2.79%/0.838/-15.36% -> 2.81%/0.839/-15.31%.
   Validation: paper Table 2 (OOS, COVID crash window): MD 9.4%
   3-month return / -3.3% max drawdown vs Markowitz 5.7% / -6.1%;
   MD-constrained (MILP) 8.5% / -3.3%. No long-horizon CAGR table
   exists to match; ours is walk-forward OOS -- see WHERE TO FIND
   RESULTS. Honest caveat (the paper's own): the LP maximizes the
   worst DAILY return, a proxy for peak-to-trough max drawdown, not
   the drawdown itself.

2. ALGORITHM INTUITION
   Variance penalizes upside and downside equally; investors only fear
   the downside, and specifically the single worst day that starts a
   drawdown. The epigraph trick turns "make the worst day as good as
   possible" into a linear program: one auxiliary variable y pinned
   below every day's portfolio return, then push y up. The 50%
   ceiling forces at least two holdings, so the optimizer must find
   assets whose bad days DON'T coincide -- diversification emerges
   from the objective itself, not from a covariance matrix. The bet:
   the asset mix that best survived every single day of the last year
   is the mix most likely to keep the next drawdown shallow.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works: in crisis-prone markets the minimax objective loads the
   assets with the shallowest worst days (T-bills, then bonds/gold),
   cutting drawdown depth sharply vs mean-variance -- the paper's
   COVID test is the canonical case (MD -3.3% vs Markowitz -6.1%).
   [paper]
   Doesn't: in strong bull markets the worst-day focus is
   over-insurance -- it will sit in low-worst-day assets while
   equities compound, lagging badly (minimax is not return-seeking);
   with rho=0 the return constraint never binds, so nothing forces
   equity exposure. Also fragile to a single outlier bad day
   dominating the epigraph (the paper's own robustness critique,
   motivating Model 6). [paper + inferred]

4. PAPER-UNIQUE ITEMS
   - Minimax-on-daily-return epigraph LP (T+2 constraints, n+1
     variables) as a "linearization of Markowitz" -- vs Konno-Yamazaki
     MAD (2T+2 constraints) and vs CDaR (tail-average drawdown).
   - The 50% per-asset ceiling as the anti-triviality device (at
     least 2 holdings without integer variables).
   - Model 6: minimum-allocation MILP as a robustness device (3.7%
     allocation perturbation vs 47.1% for the LP).

5. DRAWDOWN ANATOMY (observed; run `python3 strategy_maxddopt.py`;
   maxddopt 2008-05-30->2026-11-14: 2.88% / 0.839 / -14.89%. Average
   mix: BIL 0.50 (at the ceiling) / IEF 0.36 / SPY 0.09 / GLD 0.05 --
   minimax on worst daily return pins the lowest-worst-day asset.)
   - Worst: -14.89%, peak 2020-08-06 -> trough 2022-09-26 ->
     recovered 2024-08-13 (observed). The 2022 rate shock: IEF, the
     main risk asset in the mix, drew down ~-18%; the 50% BIL ceiling
     capped the hedge. Mechanism: minimax protects against the worst
     DAY, not a grinding multi-month rate repricing -- no single day
     was catastrophic, so the optimizer never fled duration.
   - Second: -5.37%, peak 2008-08-28 -> trough 2008-10-27 ->
     recovered 2008-12-11 (observed). GFC: the portfolio sat in
     BIL/IEF going in; shallow by construction.
   - Third: -4.37%, peak 2020-02-21 -> trough 2020-03-18 ->
     recovered 2020-07-07 (observed). COVID crash: the objective's
     home turf -- worst-day minimization dodged the March gap days.
   Lesson (inferred): the minimax objective delivers what it promises
   (-14.89% worst drawdown across GFC + COVID + 2022) at the price of
   return (2.88% CAGR): it is over-insurance in bull markets, and it
   guards single bad days better than slow grinds.

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv is NOT edited by this
     build (per build spec); add a maxddopt row separately if wanted.
   - Validation: data/maxddopt_validation_20261013.csv.
   - Full library run: data/final_summary_report.csv.

7. MAINTENANCE NOTE FOR AI AGENTS
   Modifying logic/thresholds/universe/rebalance/data MUST update the
   matching sections above; stale docs are worse than no docs. If a
   change makes any section wrong, mark it "needs review" rather than
   leaving it silently stale.
"""

import logging
import os

import numpy as np
import pandas as pd
from scipy.optimize import linprog

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["maxddopt_validation_20261013.csv", "taa_prices.csv"],
}

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

MODE_REGISTRY = {
    "maxddopt": {
        # role -> ticker(s); per-algorithm roles (no global CASH alias).
        # Same universe as strategy_cdaropt.py on purpose: the optimizer
        # is what differs (minimax vs tail-average drawdown).
        "tickers": {"universe": ["SPY", "IEF", "GLD", "BIL"]},
        "lookback": 252,  # trailing trading days per LP
        "rho": 0.0,  # [D2] min expected daily return
        "max_w": 0.5,  # paper's 50% anti-triviality ceiling
        "description": (
            "Dorador (2024) Model 5: epigraph LP maximizing "
            "the worst trailing daily portfolio return, "
            "50% per-asset ceiling, monthly walk-forward."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MaxDDOpt": ["maxddopt"]}


# QF-02: LP-failure contract. A failed month reuses the previous
# month's weights explicitly and is counted; the run raises if the first
# attempted rebalance fails (no real prev exists) or if more than this
# share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25


def _max_achievable_mean(mu: np.ndarray, max_w: float) -> float:
    """Max portfolio mean return attainable under the per-asset ceiling.

    Greedy fill: take the highest-mean assets at max_w until the weights
    sum to 1. This is the feasibility ceiling for the mu.x >= rho
    constraint -- no feasible x can beat it.
    """
    order = np.argsort(-mu)
    remaining = 1.0
    total = 0.0
    for i in order:
        take = min(max_w, remaining)
        total += take * mu[i]
        remaining -= take
        if remaining <= 1e-12:
            break
    return total


def _md_lp(R: np.ndarray, rho: float, max_w: float) -> np.ndarray | None:
    """Solve Dorador Model 5 exactly via LP. R: (T, n) daily returns.

    Returns weight vector or None if infeasible/unbounded.

    #27 (Nov 14, 2026): if the LP is infeasible (status 2), retry ONCE
    with rho relaxed to just below the max achievable mean return under
    the ceiling. NOTE on the issue's literal patch (rho_eff = mu.max()):
    it cannot work -- the max_w ceiling forces at least two holdings,
    so the max achievable mean is 0.5*mu_(1) + 0.5*mu_(2), which is below
    mu.max() whenever the top two means differ. Measured Aug-Oct 2022:
    BIL mu ~ +0.00001..0.00003 (max) but GLD/SPY/IEF all negative, so the
    max achievable mean is ~ -0.0001 < rho = 0 and the literal retry stays
    infeasible (verified in scratch: status 2 for all four months).
    The corrected relaxation solves all four months.
    """
    T, n = R.shape
    mu = R.mean(axis=0)
    # variables: x_1..x_n, y.  minimize -y.
    c = np.zeros(n + 1)
    c[-1] = -1.0
    A_ub = np.zeros((T + 1, n + 1))
    b_ub = np.zeros(T + 1)
    for t in range(T):
        A_ub[t, :n] = -R[t]
        A_ub[t, n] = 1.0  # -R_t.x + y <= 0
    A_eq = np.zeros((1, n + 1))
    A_eq[0, :n] = 1.0
    b_eq = np.ones(1)
    bounds = [(0.0, max_w)] * n + [(None, None)]

    def _solve(rho_eff: float):
        A_ub[T, :n] = -mu  # -mu.x <= -rho_eff
        b_ub[T] = -rho_eff
        try:
            return linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
        except Exception as e:
            logger.warning(f"[maxddopt] LP solver failed ({e}); returning None")
            return None

    def _weights(res):
        if res is None or res.status != 0:
            return None
        w = np.clip(res.x[:n], 0.0, max_w)
        s = w.sum()
        return w / s if s > 1e-12 else None

    w = _weights(_solve(rho))
    if w is not None:
        return w
    # Infeasible: the y-rows can never bind (y is free below) and the
    # simplex/bounds are feasible for n >= 2, so status 2 means the
    # return constraint is unreachable -- relax it to feasibility.
    rho_eff = _max_achievable_mean(mu, max_w) - 1e-12
    if rho_eff < rho:
        logger.warning(
            f"[maxddopt] LP infeasible at rho={rho:.6f} "
            f"(mu.max()={mu.max():.6f}, max achievable={rho_eff + 1e-12:.6f}); "
            f"#27 retry with rho_eff={rho_eff:.6f}"
        )
        w = _weights(_solve(rho_eff))
        if w is not None:
            return w
    return None


class MaxDDOpt(Algo):
    """Dorador (2024) constrained-max-drawdown LP, walk-forward."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MaxDDOpt":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown MaxDDOpt mode: {key}")
        cfg = MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        params = {k: v for k, v in cfg.items() if k not in ("tickers", "description")}
        return MaxDDOpt(tickers=tickers, mode=key, **params, **kwargs)

    def __init__(self, tickers, mode="maxddopt", lookback=252, rho=0.0, max_w=0.5, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.universe = list(self.tickers["universe"])
        self.mode = mode
        self.lookback = int(lookback)
        self.rho = float(rho)
        self.max_w = float(max_w)
        self.investable = list(self.universe)

    def _monthly_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        tickers = self.universe
        dret = px[tickers].pct_change(fill_method=None)
        month_ends = px[tickers].groupby(px[tickers].index.to_period("M")).tail(1).index
        Wm = pd.DataFrame(np.nan, index=month_ends, columns=tickers)
        prev = np.full(len(tickers), 1.0 / len(tickers))
        # QF-02: LP failures are counted and explicit. A failed month
        # reuses the previous month's weights (never silently), and the
        # run raises if the first attempted rebalance fails (the initial
        # equal-weight vector is not a real prev) or if >25% of
        # attempted rebalances fail.
        attempts = 0
        failures = []
        have_prior = False
        for me in month_ends:
            loc = dret.index.get_loc(me)
            if loc < self.lookback:
                continue
            R = dret[tickers].iloc[loc - self.lookback + 1 : loc + 1].values
            if np.isnan(R).any():
                continue
            attempts += 1
            w = _md_lp(R, self.rho, self.max_w)
            if w is None:  # [D5] fallback chain
                failures.append(me)
                if not have_prior:
                    raise RuntimeError(
                        f"[maxddopt] LP failed on the first attempted rebalance "
                        f"({me.date()}); no previous weights to reuse (QF-02)"
                    )
                logger.warning(f"[maxddopt] LP failed for {me.date()}; reusing previous weights (counted)")
                w = prev
            prev = w
            have_prior = True
            Wm.loc[me] = w
        self._opt_failures = failures
        self._opt_attempts = attempts
        if failures:
            logger.warning(
                f"[maxddopt] LP failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed months reuse previous weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[maxddopt] LP failed on {len(failures)}/{attempts} rebalances "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-02"
                )
        return Wm.dropna(how="all")

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px = prices_daily
        else:
            px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        tickers = self.universe
        px = px[tickers].dropna(how="all")
        first_ok = px.dropna().index
        if len(first_ok) == 0:
            raise RuntimeError("MaxDDOpt: no overlapping price history.")
        px = px.loc[first_ok[0] :]
        Bm = self._monthly_weights(px)
        if len(Bm) == 0:
            raise RuntimeError("MaxDDOpt: no valid monthly weights.")
        # Convention A: Bm[t] = signal decided at month-end close t.
        # Daily ffill; the runner's B.shift(1) applies execution lag.
        # Leading NaNs stay NaN (no zero-fill through warmup), then trim.
        B_d = Bm.reindex(px.index).ffill()
        ok = B_d.notna().all(axis=1)
        if not ok.any():
            raise RuntimeError("MaxDDOpt: no valid daily weights.")
        B_d = B_d.loc[ok.idxmax() :]
        X_d = px[tickers].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B_d.index]
        res = AlgoResult(X_d, B_d[tickers], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(getattr(self, "_opt_failures", []))
        res.opt_failure_dates = [d.date() for d in getattr(self, "_opt_failures", [])]
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


from taa_common.metrics import drawdown_episodes as _drawdown_episodes


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("CONSTRAINED MAX DRAWDOWN (Dorador 2024, Model 5 LP)")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = MaxDDOpt.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift applies -- lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            eq = eq.dropna()
            s = compute_stats(eq)
            rows.append(
                {
                    "mode": mode,
                    "cagr": s["CAGR"],
                    "sharpe": s["Sharpe"],
                    "maxdd": s["MaxDD"],
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
            print(
                f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
                f"CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  "
                f"MaxDD {s['MaxDD']:.2%}",
                flush=True,
            )
            for pk, tr, rc, dp in _drawdown_episodes(eq):
                rc_s = rc.date() if rc is not None else "no-recovery"
                print(f"    DD {dp:.2%}  peak {pk.date()}  trough {tr.date()}  recovered {rc_s}", flush=True)
        except Exception as e:  # noqa
            import traceback

            traceback.print_exc()
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "start": "", "end": ""})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "maxddopt_validation_20261013.csv"), index=False)
    print("\nwrote data/maxddopt_validation_20261013.csv")


if __name__ == "__main__":
    main()
