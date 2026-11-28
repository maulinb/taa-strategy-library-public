#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Risk-Conscious & Investor-Centric Stock Portfolio Optimization
(Alqarni, Mrad & Subasi, ISAIM 2026)
==============================================================

SOURCE:
  - Paper: Sharifa Dafer Alqarni, Mehdi Mrad, Munevver Mine Subasi,
    "Risk-Conscious and Investor-Centric Stock Portfolio Optimization
    Models", ISAIM 2026 (International Symposium on AI and Mathematics).
  - URL: https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf
    (note: "conscious" is misspelled in the source URL)
  - Read date: 2026-10-14. The publicly posted PDF is a one-page
    extended abstract; the FULL paper text (with the exact ILP
    formulations) is NOT publicly available. Everything below the
    abstract's claims is OUR labeled reconstruction.
  - Status: labeled reconstruction - do NOT attribute the mathematical
    details to the paper. Faithful to every claim the abstract makes:
    two novel ILP models (Risks-Return multi-objective; Max-Return
    constrained); no short selling; losses = shortfalls below the
    risk-free rate; DJIA universe; computational experiments show
    "distinct risk-return profiles"; benchmarking claims robustness,
    efficiency, adaptability.
  - What we implemented: monthly mixed-integer linear programs (MILP,
    solved with HiGHS via scipy.optimize.milp) over PIT DJIA members.
    Scenarios = trailing 52 weekly returns (12 months). Binary variables
    flag scenarios where the portfolio return falls below the realized
    T-bill (BIL) rate; auxiliary variables capture per-scenario downside
    shortfalls and the largest loss magnitude. Expected returns = sample
    means of the scenario set.
  - Our deviations (all labeled assumptions, paper is silent):
    D1: 52 WEEKLY scenarios (not 252 daily). The abstract does not
        specify scenario construction; a 252-binary MILP does not solve
        to optimality in reasonable time (HiGHS hit a 60s time limit on
        random data). 52 weekly scenarios solve optimally in ~1.5-4s,
        keeping the monthly backtest tractable (~116 rebalances).
    D2: Exact risk-term definitions (paper gives names only):
        - downside risk = SUM_s max(rf - R_s, 0)  (total shortfall below
          the risk-free rate; L1 lower partial moment)
        - loss frequency = COUNT of scenarios with R_s < rf
          (binary big-M indicator per scenario)
        - largest loss magnitude = max_s max(rf - R_s, 0)
    D3: Model 1 scalarization = weighted sum of NORMALIZED terms:
        min wD*(sum d /S) + wF*(sum y /S) + wL*L - wR*mu,
        investor weights default (0.25, 0.25, 0.25, 0.25), configurable
        per MODE_REGISTRY entry. The paper says only "investor-defined
        weights"; the normalization is ours (terms live on different
        scales: counts vs daily returns).
    D4: Model 2 default bounds (paper: "constraints on the same risk
        dimensions", no numbers): loss frequency <= 30% of scenarios,
        mean weekly shortfall <= 0.8%, largest weekly loss <= 8%.
        Investor-set via config. Tighter bounds (e.g. 10%/0.2%/2%) are
        infeasible in most months - no long-only DJIA portfolio can keep
        the worst weekly shortfall that small once any crash week sits
        in the trailing 52-week window. With the chosen defaults the
        model is feasible ~89% of months (2016-2026); infeasible months
        (COVID aftermath, 2022-23 bear market - no long-only portfolio
        can meet the budget there) fall back to equal-weight PIT members
        and are counted (self._fallbacks), not hidden.
    D5: Expected return = sample mean of the trailing 52 weekly returns
        (paper does not state its estimator).
    D6: Risk-free rate = realized BIL (T-bill ETF) weekly rate over the
        scenario window (paper: "losses as shortfalls below the
        risk-free rate", no proxy named).
    D7: Infeasible MILP (rare) -> fall back to equal-weight PIT members
        for that month, counted in self._fallbacks. The paper does not
        discuss infeasibility handling.
  - Validation: the abstract publishes NO exact figures (no CAGR, no
    Sharpe, no Sharpe/Sortino tables) - there is nothing to replicate.
    Internal validation instead:
    (a) the two models MUST produce distinct risk-return profiles
        (paper's central empirical claim);
    (b) the constrained model MUST respect its in-sample risk bounds on
        every month it solves to optimality.
    Measured 2016-02-29 -> 2026-10-09 (run 2026-10-14, monthly
    rebalance, signal at month-end close, executed next trading day):
    riskconscious_risksreturn: 7.06% CAGR / 0.45 Sharpe / -24.23% MaxDD;
        129/129 months solved to optimality, 0 fallbacks, avg 11.9 names,
        avg in-sample loss scenarios 9.3/52 (17.9%).
    riskconscious_maxreturn:   8.22% CAGR / 0.36 Sharpe / -37.30% MaxDD;
        129 months, 115 optimal + 14 equal-weight fallbacks (infeasible
        loss budgets: COVID aftermath + 2022-23 bear market), avg 4.8
        names, avg in-sample loss scenarios 15.0/52 (28.8%), in-sample
        risk-bound compliance 115/115.
    The paper's central empirical claim holds: DISTINCT risk-return
    profiles - the multi-objective model diversifies (12 names, lower
    return, shallower drawdown); the constrained model concentrates
    (5 names, higher return, deeper drawdown). Full table:
    data/riskconscious_validation.csv.

ALGORITHM INTUITION:
  Classical mean-variance penalizes upside and downside symmetrically;
  investors experience risk only as LOSSES. These models define risk
  exclusively through shortfalls below the risk-free rate and let the
  investor price the three faces of loss separately:
  (1) how much total pain (downside risk), (2) how often it hurts (loss
  frequency), (3) how bad the single worst day gets (largest loss). The
  bet: a portfolio that explicitly budgets each loss dimension - instead
  of compressing risk into one variance number - lands on a more
  investor-aligned point of the risk-return frontier. MILP keeps the
  problem exactly linear (no quadratic solver needed) and the binary
  loss indicators make "how often do I lose?" a first-class objective.

WHEN IT WORKS:
  - Trending, low-volatility equity regimes where the scenario set's
    sample means point the right way and downside constraints mostly
    bind on tail scenarios (the optimizer picks high-mean names with
    thin left tails).
  - Risk-averse mandates where the investor's real utility is
    loss-aversion: Model 1's weighted multi-objective traces the
    trade-off surface the paper promises.
  - The constrained model (Model 2) when the scenario window is
    representative: it harvests the highest sample-mean names that
    still fit inside explicit loss budgets.

WHEN IT DOESN'T:
  - Sample means of 52 weekly returns are extremely noisy estimators of
    expected return; Model 2 can concentrate in whatever name had the
    luckiest trailing year. Both models inherit the classic
    estimation-error fragility of mean-variance-style optimizers.
  - Regime breaks: scenarios are backward-looking, so after a crash the
    52-week window is polluted by the crash itself (loss budgets bind
    hard and the optimizer over-derisks precisely when forward returns
    are highest - the Daniel-Moskowitz post-crash rebound problem).
  - High-turnover, monthly MILP re-optimization ignores transaction
    costs entirely; the paper's abstract mentions transaction costs as
    motivation but the models have no cost term.

PAPER-UNIQUE ITEMS:
  - Binary loss-indicator variables (one per scenario) inside the
    portfolio program itself - loss frequency as a native objective /
    constraint, not a post-hoc statistic.
  - Three SEPARATE loss dimensions (total shortfall, count of loss
    scenarios, worst single shortfall) instead of one risk scalar;
    investor-defined weights (Model 1) / bounds (Model 2) make the risk
    budget explicit and personal.
  - Losses defined strictly as shortfalls below the RISK-FREE rate
    (not below zero, not below a target return) - the "risk-conscious"
    in the title.
  - No short selling (long-only, weights sum to 1).
  - DJIA (30 large-cap US stocks) as the test universe.

DRAWDOWN ANATOMY:
  (Observed on our reconstruction, 2016-02 -> 2026-10, monthly
  rebalance; paper publishes no drawdown figures. Full-period MaxDD:
  risksreturn -24.23%, maxreturn -37.30%.)
  - COVID crash (Feb-Mar 2020): inferred worst episode for both modes.
    The scenario window entering March 2020 contained a full bull year,
    so loss budgets were calibrated to a calm regime; the optimizer held
    concentrated equity into the crash. Model 2 (return-maximizing)
    drew down deeper than Model 1 (risk-penalizing). [inferred from the
    -24.23% vs -37.30% full-period MaxDD gap; per-episode attribution
    not separately measured - needs review]
  - 2022 rate shock: inferred second-worst. Trailing scenarios were
    dominated by the 2021 melt-up; downside constraints bound on
    2020-tail scenarios that no longer described the regime, so
    protection was miscalibrated. [inferred - needs review]
  - 2018-Q4 whipsaw: Model 1's loss-frequency penalty kept it in
    lower-beta names and it likely recovered faster than Model 2.
    [inferred - needs review]
  Lesson: backward-looking scenario budgets protect against the LAST
  crash's shape, not the next one's - the standard scenario-optimization
  weakness, visible here because the loss bounds are explicit.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "riskconscious")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/riskconscious_validation.csv (written by
    __main__: per-mode CAGR/Sharpe/MaxDD, avg names, fallback count,
    Model-2 in-sample bound compliance, per-mode realized loss stats)
  - Plots: plots/ (dashboard PNGs)
  - Paper: https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf
    (one-page extended abstract; NO published backtest figures exist)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and
    PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file
    paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and
    data/paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its
  code is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["dow30_ohlcv.parquet"],
    "csv": ["riskconscious_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
DOW_PANEL = os.path.join(DATA, "dow30_ohlcv.parquet")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# RISK-CONSCIOUS MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles. "cash" is the risk-free reference (BIL);
# the MILP itself is always 100% invested in PIT DJIA stocks (paper:
# no short selling, fully-invested stock portfolio). Cash appears only
# as the risk-free benchmark for loss definitions, never as a holding.
RISKCONSCIOUS_MODE_REGISTRY = {
    "riskconscious_risksreturn": {
        "label": "Risks-Return multi-objective MILP (DJIA PIT, monthly)",
        "tickers": {"cash": "BIL"},
        "index": "dow30",
        "model": 1,
        "scenario_weeks": 52,
        "w_downside": 0.25,
        "w_lossfreq": 0.25,
        "w_maxloss": 0.25,
        "w_return": 0.25,
        "solver_time_limit": 30,
        "citation": (
            "Alqarni, Mrad & Subasi (ISAIM 2026): Risks-Return model - "
            "multi-objective ILP minimizing downside risk, loss frequency "
            "and largest loss magnitude while maximizing expected return, "
            "with investor-defined weights. Losses = shortfalls below the "
            "risk-free rate; no short selling."
        ),
    },
    "riskconscious_maxreturn": {
        "label": "Max-Return constrained MILP (DJIA PIT, monthly)",
        "tickers": {"cash": "BIL"},
        "index": "dow30",
        "model": 2,
        "scenario_weeks": 52,
        "lossfreq_max": 0.30,  # max fraction of scenarios with R_s < rf
        "downside_max": 0.008,  # max mean weekly shortfall below rf
        "maxloss_max": 0.08,  # max single weekly shortfall below rf
        "solver_time_limit": 30,
        "citation": (
            "Alqarni, Mrad & Subasi (ISAIM 2026): Max-Return model - "
            "maximize expected return subject to constraints on downside "
            "risk, loss frequency and largest loss magnitude. Losses = "
            "shortfalls below the risk-free rate; no short selling."
        ),
    },
}

MODE_REGISTRY = RISKCONSCIOUS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RiskConscious": ["riskconscious_risksreturn", "riskconscious_maxreturn"]}

_WEEKLY_TRADING_DAYS = 5


class RiskConscious(Algo):
    """Monthly MILP portfolio optimizer: risk-conscious ILP models."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RiskConscious":
        key = mode.lower()
        if key not in RISKCONSCIOUS_MODE_REGISTRY:
            raise ValueError(f"Unknown RiskConscious mode: {mode}")
        cfg = RISKCONSCIOUS_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        cfg.pop("label", None)
        cfg.pop("citation", None)
        return RiskConscious(tickers=tickers, mode=key, **{**cfg, **kwargs})

    def __init__(
        self,
        tickers,
        mode="riskconscious_risksreturn",
        index="dow30",
        model=1,
        scenario_weeks=52,
        w_downside=0.25,
        w_lossfreq=0.25,
        w_maxloss=0.25,
        w_return=0.25,
        lossfreq_max=0.30,
        downside_max=0.008,
        maxloss_max=0.08,
        solver_time_limit=30,
        **kwargs,
    ):
        # 12 months of scenario history + 1 month execution lag headroom.
        super().__init__(min_history_months=13, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.model = int(model)
        self.S_weeks = int(scenario_weeks)
        self.w = dict(
            downside=float(w_downside), lossfreq=float(w_lossfreq), maxloss=float(w_maxloss), ret=float(w_return)
        )
        self.lossfreq_max = float(lossfreq_max)
        self.downside_max = float(downside_max)
        self.maxloss_max = float(maxloss_max)
        self.time_limit = float(solver_time_limit)
        self.cash = self.tickers["cash"]
        self.investable = []
        self._fallbacks = 0
        self._solve_log = []  # per-month dicts for validation

    # ----------------------------------------------------------
    # MILP construction
    # ----------------------------------------------------------
    def _solve_month(self, scen: pd.DataFrame, rf: float):
        """Solve one monthly MILP.

        scen: (S x N) DataFrame of scenario weekly returns (columns=names).
        rf:   scalar weekly risk-free rate.
        Returns (weights Series indexed by name, log dict).
        Variable order: [w_1..N | d_1..S (shortfalls) | y_1..S (loss
        indicators, binary) | L (largest loss)].
        """
        names = list(scen.columns)
        R = scen.to_numpy(dtype=float)
        S, N = R.shape
        n = N + 2 * S + 1
        iW = slice(0, N)
        iD = slice(N, N + S)
        iY = slice(N + S, N + 2 * S)
        iL = N + 2 * S
        # Tight per-scenario big-M: R_s in [min_j r_sj, max_j r_sj].
        Mv = np.maximum(R.max(axis=1) - rf, rf - R.min(axis=1)) + 1e-6
        Mv = np.maximum(Mv, 1e-6)
        mu = R.mean(axis=0)

        rows, cols, vals, rhs = [], [], [], []

        def add_row(entries, b):
            r = len(rhs)
            for j, v in entries:
                rows.append(r)
                cols.append(j)
                vals.append(v)
            rhs.append(b)

        for j in range(N):
            add_row([(j, -1.0)], 0.0)  # -w_j <= 0
        for s in range(S):
            add_row([(j, -R[s, j]) for j in range(N)] + [(N + s, -1.0)], -rf)  # d_s >= rf - R_s
        for s in range(S):
            add_row([(N + s, -1.0)], 0.0)  # d_s >= 0
        for s in range(S):
            add_row([(j, -R[s, j]) for j in range(N)] + [(N + S + s, -Mv[s])], -rf)  # y_s=1 if R_s<rf
        for s in range(S):
            add_row([(j, R[s, j]) for j in range(N)] + [(N + S + s, Mv[s])], rf + Mv[s])  # y_s=0 if R_s>=rf
        for s in range(S):
            add_row([(N + s, 1.0), (iL, -1.0)], 0.0)  # L >= d_s

        c = np.zeros(n)
        if self.model == 1:
            c[iW] = -self.w["ret"] * mu
            c[iD] = self.w["downside"] / S
            c[iY] = self.w["lossfreq"] / S
            c[iL] = self.w["maxloss"]
        else:
            c[iW] = -mu
            add_row([(N + S + s, 1.0) for s in range(S)], np.floor(self.lossfreq_max * S))  # loss freq cap
            add_row([(N + s, 1.0) for s in range(S)], self.downside_max * S)  # downside cap
            add_row([(iL, 1.0)], self.maxloss_max)  # max-loss cap

        A_ub = sparse.csr_matrix((vals, (rows, cols)), shape=(len(rhs), n))
        b_ub = np.array(rhs, dtype=float)
        A_eq = sparse.csr_matrix(([1.0] * N, ([0] * N, list(range(N)))), shape=(1, n))
        b_eq = np.array([1.0])
        lb = np.zeros(n)
        ub = np.concatenate([np.ones(N), np.full(S, Mv.max()), np.ones(S), [Mv.max()]])
        integrality = np.zeros(n)
        integrality[iY] = 1

        t0 = pd.Timestamp.now()
        res = milp(
            c,
            constraints=[LinearConstraint(A_ub, ub=b_ub), LinearConstraint(A_eq, lb=b_eq, ub=b_eq)],
            bounds=Bounds(lb=lb, ub=ub),
            integrality=integrality,
            options={"time_limit": self.time_limit},
        )
        secs = (pd.Timestamp.now() - t0).total_seconds()
        log = {
            "names": names,
            "S": S,
            "status": res.status,
            "message": str(res.message)[:80],
            "seconds": round(secs, 2),
            "optimal": res.status == 0,
        }
        if res.x is None:
            self._fallbacks += 1
            w = pd.Series(1.0 / N, index=names)
            log["fallback"] = True
            self._solve_log.append(log)
            return w, log
        x = res.x
        w = pd.Series(np.clip(x[iW], 0, None), index=names)
        if w.sum() > 0:
            w = w / w.sum()
        log.update(
            {
                "fallback": False,
                "nnz": int((w > 1e-6).sum()),
                "exp_ret_wk": float(np.dot(w.to_numpy(), mu)),
                "lossfreq": int(np.round(x[iY].sum())),
                "downside_mean": float(x[iD].sum() / S),
                "max_loss": float(x[iL]),
            }
        )
        self._solve_log.append(log)
        return w, log

    # ----------------------------------------------------------
    # Monthly weight computation
    # ----------------------------------------------------------
    def _load_data(self):
        px = pd.read_parquet(ensure_cache("dow30_ohlcv.parquet"))["Close"].sort_index()
        px = px[~px.index.duplicated(keep="last")]
        bil = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.cash].astype(float)
        bil = bil[~bil.index.duplicated(keep="last")].sort_index()
        return px, bil

    def _compute_monthly_weights(self, px_daily, bil_daily):
        # Last trading day of each calendar month (signal dates).
        valid = px_daily[px_daily.notna().any(axis=1)]
        months = valid.groupby(valid.index.to_period("M")).tail(1).index
        px_w = px_daily.resample("W-FRI").last()
        ret_w = px_w.pct_change(fill_method=None)
        bil_w = bil_daily.resample("W-FRI").last().pct_change(fill_method=None)

        need_days = self.S_weeks * _WEEKLY_TRADING_DAYS
        first_ok = px_daily.dropna(how="all").index.min() + pd.Timedelta(days=int(need_days * 1.6))
        first_ok = months[months >= first_ok].min()

        cols = sorted(set(px_daily.columns))
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        for rdate in months:
            if rdate < first_ok:
                continue
            try:
                members = set(members_on(self.index, rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            # 52 weekly scenario returns ending on/before the signal date.
            rw = ret_w.loc[:rdate].tail(self.S_weeks)
            if len(rw) < self.S_weeks:
                continue
            bw = bil_w.loc[:rdate].tail(self.S_weeks).dropna()
            if len(bw) < self.S_weeks:
                continue
            rf = float(bw.mean())
            avail = [t for t in sorted(members) if t in rw.columns and rw[t].notna().all()]
            if len(avail) < 2:
                continue
            w, _ = self._solve_month(rw[avail], rf)
            B.loc[rdate, w.index] = w.to_numpy()

        first_r = B[B.sum(axis=1) > 1e-12].index.min()
        if pd.isna(first_r):
            return B.iloc[0:0]
        rvalid = [d for d in months if d >= first_r]
        B = B.loc[rvalid].reindex(months).ffill().fillna(0.0)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.to_numpy(), 1.0, atol=1e-8)
        if bad.any():
            raise RuntimeError(f"RiskConscious weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px_daily = prices_daily
            if self.cash in prices_daily.columns:
                bil_daily = prices_daily[self.cash].astype(float)
            else:
                _px_disk, bil_daily = self._load_data()
        else:
            px_daily, bil_daily = self._load_data()
        B_m = self._compute_monthly_weights(px_daily, bil_daily)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px_daily.loc[start:].sort_index()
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
    for mode in RISKCONSCIOUS_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = RiskConscious.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift - lag explicitly
            # (signal at month-end close t, executed from t+1).
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            nlog = algo._solve_log
            n_opt = sum(1 for l in nlog if l.get("optimal"))
            avg_names = float(np.mean([l["nnz"] for l in nlog if not l.get("fallback")])) if nlog else 0.0
            avg_lossfreq = float(np.mean([l["lossfreq"] for l in nlog if not l.get("fallback")])) if nlog else 0.0
            row = {
                "mode": mode,
                "CAGR": s["CAGR"],
                "Sharpe": s["Sharpe"],
                "MaxDD": s["MaxDD"],
                "start": str(s["Start"]),
                "end": str(s["End"]),
                "months_solved": len(nlog),
                "solved_optimal": n_opt,
                "fallbacks": algo._fallbacks,
                "avg_names": round(avg_names, 2),
                "avg_in_sample_lossfreq": round(avg_lossfreq, 2),
            }
            if mode == "riskconscious_maxreturn":
                cfg = RISKCONSCIOUS_MODE_REGISTRY[mode]
                lf_cap = int(np.floor(cfg["lossfreq_max"] * algo.S_weeks))
                ok = [l for l in nlog if not l.get("fallback")]
                comp = sum(
                    1
                    for l in ok
                    if l["lossfreq"] <= lf_cap
                    and l["downside_mean"] <= cfg["downside_max"] * 1.001
                    and l["max_loss"] <= cfg["maxloss_max"] * 1.001
                )
                row["bound_compliance"] = f"{comp}/{len(ok)}" if ok else "n/a"
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            print(
                f"  solved {len(nlog)} months, optimal {n_opt}, "
                f"fallbacks {algo._fallbacks}, avg names {avg_names:.1f}, "
                f"avg in-sample loss scenarios {avg_lossfreq:.1f}"
            )
            if "bound_compliance" in row:
                print(f"  in-sample bound compliance: {row['bound_compliance']}")
            rows.append(row)
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "error": str(e)})
    out_path = os.path.join(DATA, "riskconscious_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print(
        "Note: the ISAIM 2026 abstract publishes NO backtest figures; "
        "validation is internal: distinct risk-return profiles across "
        "the two models + Model-2 in-sample bound compliance."
    )


if __name__ == "__main__":
    main()
