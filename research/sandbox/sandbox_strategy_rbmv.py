#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RISK-BUDGETED MEAN-VARIANCE (RBMV)
(Riva, Targino, and Freitas Paulo da Costa; April 6, 2025 version;
Brazilian Finance Society proceedings).

ETF ADAPTATION. The paper's equity experiment picks the 50 largest
US stocks each month from CRSP. This file runs the same convex
program on the nine original Select Sector SPDRs. It is not the
CRSP experiment.

SOURCE:
  - Paper: "Risk-Budgeted Mean-Variance Portfolios", Bernardo Freitas
    Paulo da Costa, Raul Riva, Rodrigo Targino. This version: April 6,
    2025. Conference page:
    https://doity.com.br/anais/25ebfin/trabalho/438378
    (PDF fetched 2026-11-08 and saved under
    docs/literature/riva_2025_rbmv/).
  - Replication status: LABELED ETF ADAPTATION of Definition 3 and
    the Section 4.2 monthly procedure. Not a CRSP top-50 replication.
    Historical all-market capitalization rankings are not in this repo.
  - What was implemented: nonnegative exposures v minimizing
    sigma(R(v)) subject to sum b_i log(v_i) >= 0,
    mu(R(v)) >= mu_min * sum v_i, and sigma(R(v)) <= sigma_max * sum v_i,
    then w = v / sum(v). b is equal (1/n). Moments are the sample mean
    and covariance of the last two calendar years of daily simple
    returns, annualized by 252. sigma_max = min(sigma_MinVol + 0.02, 0.20)
    exactly as written. mu_min,conservative = min(mu_MV - 0.05, 0.10)
    and mu_min,greedy = min(mu_MV - 0.05, 0.20), equations (17)-(18).
    Each month-end forms a cohort that is held 12 months. The book
    equal-weights the cohorts that are inside their holding window.
    Inside a cohort, weights drift. New weights earn the next session.
  - Feasibility, not a silent repair: if sigma_MinVol > 0.20, the
    written cap sigma_max = 0.20 is below the long-only minimum
    variance. The April 2025 text notes crisis minimum vol near 26%
    and still writes the min(., 0.20) cap. This code does not lift
    the cap. That month's cohort is cash (lagged DTB3), and main()
    counts the abstentions. A solver failure is the same abstention,
    not an equal-weight substitute.
  - Deviations: (D1) Nine sector ETFs, equal risk budget 1/9, not
    50 CRSP stocks with budget 1/50. (D2) No delisting returns and no
    market-cap sort. (D3) Cohorts are equal-weighted each day in the
    combined book. Table 2 of the paper instead averages each cohort's
    own 12-month return. Both are printed. (D4) Cash proxy is lagged
    DTB3/252. (D5) A 1e-8 ridge is added before the Cholesky factor
    when the sample covariance is numerically indefinite. If it is
    still not a factor, the month abstains.
  - Published Table 2, CRSP top 50, full sample 1990-2022, average of
    cohort 12-month results:
      Risk parity: return 9.68%, vol 15.69%, Sharpe 0.84.
      RBMV mu_min=0.10: return 10.29%, vol 15.98%, Sharpe 0.86.
      RBMV mu_min=0.20: return 10.50%, vol 16.70%, Sharpe 0.81.
      Mean-variance: return 10.20%, vol 22.28%, Sharpe 0.58.
    Those are stock-universe numbers. An ETF adaptation is not
    expected to match them. The paper's Sharpe column is the average
    of per-cohort realized Sharpes (mean daily / std daily, and the
    0.84 magnitude is consistent with an annualized figure, not a
    raw daily ratio). This file's book Sharpe is the ordinary
    annualized Sharpe of the combined daily book.

ALGORITHM INTUITION:
  Mean-variance piles into a few names. Risk parity spreads risk and
  ignores expected return. RBMV starts from the risk-budget problem
  and adds two constraints: a floor on expected return and a cap on
  volatility. Tightening the return floor pulls the portfolio toward
  mean-variance. Loosening it leaves the portfolio at risk parity.
  The weights are whatever the convex program returns, then scaled
  to sum to one.

WHEN IT WORKS:
  In the paper's CRSP sample, the conservative RBMV (mu floor capped
  at 10%) has a higher average cohort Sharpe than mean-variance
  (0.86 vs 0.58) because mean-variance's realized vol runs to 22%
  against a 20% cap. That is the claim. It is a stock-panel claim.

WHEN IT DOESN'T:
  The paper's own 2021-2022 panel: mean-variance returned 12.62%
  while both RBMV variants returned under 2%, because the
  concentrated book was long the names that worked. When the
  minimum-variance portfolio is already above the 20% cap, the
  written program is infeasible and this adaptation holds cash for
  that cohort instead of pretending a solution exists. On nine
  sector ETFs the moments are not the paper's 50-stock moments.

PAPER-UNIQUE ITEMS:
  - Program: Definition 3, exposures not weights, log budget, return
    floor, vol cap, then normalize.
  - sigma_max = min(sigma_MinVol + 0.02, 0.20), applied as written.
  - mu floors: equations (17) and (18). Headline is the conservative
    floor. Greedy is a second mode.
  - Two-year daily sample moments, annualized * 252.
  - 12-month overlapping cohorts. Not a one-month full rebalance.
  - Universe here: XLB XLE XLF XLI XLK XLP XLU XLV XLY. Adaptation.
  - Infeasible months: cash cohort. Counted. Cap is not raised.

DRAWDOWN ANATOMY:
  (observed, conservative ETF adaptation):
  1. 2007-10-12 to 2009-03-09, -48.46%, recovered 2011-04-26.
     Nine sector ETFs are still equities. The vol cap did not
     turn 2008 into a 20% drawdown.
  2. 2020-02-19 to 2020-03-23, -35.03%, recovered 2020-09-02.
  3. 2001-05-21 to 2002-07-23, -34.67%, recovered 2004-12-14.
  Book, 1999-01-04 to 2026-11-06: CAGR 8.68%, vol 16.01%,
  Sharpe 0.600, MaxDD -48.46%. Greedy is almost the same
  (CAGR 8.68%, vol 16.07%, Sharpe 0.598, MaxDD -48.50%): on this
  panel the two return floors rarely separated.
  Formations: 316 solved, 19 short-window abstentions, zero months
  where the 20% cap sat under minimum variance.
  Paper Table 2 conservative, CRSP top 50: return 10.29%, vol 15.98%,
  Sharpe 0.86. Verdict: MISMATCH against those stock numbers, as
  expected. This is an ETF demonstration of the program, not the
  CRSP experiment. The vol happening to land near 16% is not a
  replication.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_rbmv.py
  - Spec: docs/specs/strategy_rbmv.md
  - Source capture: docs/literature/riva_2025_rbmv/source.md
  - PDF: docs/literature/riva_2025_rbmv.pdf

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import cvxpy as cp
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.dirname(__file__))

from litscan_common import (  # noqa: E402
    SECTORS9,
    algo_result_from_weights,
    cash_simple_from_panel,
    drawdown_episodes,
    fmp_report,
    fmt_perf,
    load_etf,
    month_ends,
    names_from_tickers,
    perf,
    runner_simple_returns,
    tbill_daily,
)

from algo import Algo  # noqa: E402

RBMV_MODE_REGISTRY = {
    "conservative": {
        "tickers": {f"s{i}": s for i, s in enumerate(SECTORS9)},
        "params": {"variant": "conservative"},
        "description": "ETF adaptation, mu_min = min(mu_MV - 0.05, 0.10). Headline.",
    },
    "greedy": {
        "tickers": {f"s{i}": s for i, s in enumerate(SECTORS9)},
        "params": {"variant": "greedy"},
        "description": "ETF adaptation, mu_min = min(mu_MV - 0.05, 0.20).",
    },
}

DATA_SOURCES = {
    "yahoo": list(SECTORS9),
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv", "data/litscan_20261108_fred.csv"],
}


def _factor(sigma: np.ndarray) -> np.ndarray | None:
    ridge = sigma + 1e-8 * np.eye(sigma.shape[0])
    try:
        return np.linalg.cholesky(ridge)
    except np.linalg.LinAlgError:
        return None


def _min_var(chol: np.ndarray) -> np.ndarray | None:
    n = chol.shape[0]
    w = cp.Variable(n, nonneg=True)
    prob = cp.Problem(cp.Minimize(cp.norm(chol @ w, 2)), [cp.sum(w) == 1])
    try:
        prob.solve(solver=cp.CLARABEL, verbose=False)
    except cp.SolverError:
        return None
    if w.value is None:
        return None
    return np.asarray(w.value, dtype=float).ravel()


def _max_return(mu: np.ndarray, chol: np.ndarray, sigma_max: float) -> np.ndarray | None:
    n = len(mu)
    w = cp.Variable(n, nonneg=True)
    prob = cp.Problem(cp.Maximize(mu @ w), [cp.sum(w) == 1, cp.norm(chol @ w, 2) <= sigma_max])
    try:
        prob.solve(solver=cp.CLARABEL, verbose=False)
    except cp.SolverError:
        return None
    if w.value is None:
        return None
    return np.asarray(w.value, dtype=float).ravel()


def _rbmv(mu: np.ndarray, chol: np.ndarray, mu_min: float, sigma_max: float) -> np.ndarray | None:
    """Definition 3. Returns normalized weights, or None if infeasible."""
    n = len(mu)
    b = np.full(n, 1.0 / n)
    v = cp.Variable(n)
    vol = cp.norm(chol @ v, 2)
    cons = [
        v >= 1e-4,
        b @ cp.log(v) >= 0,
        mu @ v >= mu_min * cp.sum(v),
        vol <= sigma_max * cp.sum(v),
    ]
    prob = cp.Problem(cp.Minimize(vol), cons)
    try:
        prob.solve(solver=cp.CLARABEL, verbose=False)
    except cp.SolverError:
        return None
    if v.value is None or not np.isfinite(v.value).all():
        return None
    raw = np.asarray(v.value, dtype=float).ravel()
    if raw.sum() <= 0:
        return None
    return raw / raw.sum()


def formation_weights(window: pd.DataFrame, variant: str) -> tuple[np.ndarray | None, str]:
    """Annualized sample moments on ``window``. None means abstain."""
    x = window.dropna(how="any")
    if len(x) < 400:
        return None, "short_window"
    rets = x.pct_change().dropna()
    if len(rets) < 400:
        return None, "short_window"
    mu = rets.mean().to_numpy(dtype=float) * 252.0
    cov = rets.cov().to_numpy(dtype=float) * 252.0
    chol = _factor(cov)
    if chol is None:
        return None, "chol"
    w_mv_min = _min_var(chol)
    if w_mv_min is None:
        return None, "minvar"
    sig_min = float(np.linalg.norm(chol @ w_mv_min))
    sigma_max = min(sig_min + 0.02, 0.20)
    if sigma_max < sig_min - 1e-8:
        # Written cap is below the attainable minimum. Do not lift it.
        return None, "sigma_cap_below_minvol"
    w_mvo = _max_return(mu, chol, sigma_max)
    if w_mvo is None:
        return None, "mvo_infeasible"
    mu_mv = float(mu @ w_mvo)
    cap = 0.10 if variant == "conservative" else 0.20
    mu_min = min(mu_mv - 0.05, cap)
    w = _rbmv(mu, chol, mu_min, sigma_max)
    if w is None:
        return None, "rbmv_infeasible"
    return w, "ok"


def compute_returns(
    prices: pd.DataFrame, variant: str = "conservative", cash_simple: pd.Series | None = None
) -> pd.Series:
    px = prices[SECTORS9].dropna(how="any").sort_index()
    rets = px.pct_change()
    cash = cash_simple.reindex(px.index) if cash_simple is not None else tbill_daily(px.index)
    rets = rets.copy()
    rets["CASH"] = cash
    me = list(month_ends(px.index))
    # Cohort paths keyed by formation date.
    paths: list[pd.Series] = []
    notes = []
    books: dict[pd.Timestamp, list[pd.Series]] = {}
    loc = {dt: i for i, dt in enumerate(px.index)}
    for i, dt in enumerate(me):
        if i + 1 >= len(me):
            break
        start_cal = dt - pd.DateOffset(years=2)
        window = px.loc[start_cal:dt]
        w, note = formation_weights(window, variant)
        notes.append((dt, note))
        if w is None:
            weights = pd.Series(0.0, index=SECTORS9)
            weights["CASH"] = 1.0
        else:
            weights = pd.Series(w, index=SECTORS9)
            weights["CASH"] = 0.0
        end = me[i + 12] if i + 12 < len(me) else px.index[-1]
        i0 = loc[dt]
        # last index at or before end
        i1 = int(px.index.searchsorted(end, side="right") - 1)
        w_cur = weights.astype(float).copy()
        # Decision at the formation close. The runner applies it the next session.
        books.setdefault(px.index[i0], []).append(w_cur.copy())
        vals = []
        dates = []
        for j in range(i0 + 1, i1 + 1):
            r = rets.iloc[j]
            if r.isna().any():
                vals.append(np.nan)
                dates.append(px.index[j])
                w_cur = None
                continue
            if w_cur is None:
                vals.append(np.nan)
                dates.append(px.index[j])
                continue
            port = float((w_cur * r).sum())
            vals.append(port)
            gross = w_cur * (1.0 + r)
            total = float(gross.sum())
            w_cur = gross / total if total != 0 else w_cur
            books.setdefault(px.index[j], []).append(w_cur.copy())
            dates.append(px.index[j])
        paths.append(pd.Series(vals, index=pd.DatetimeIndex(dates)))
    if not paths:
        return pd.Series(dtype=float)
    mat = pd.concat(paths, axis=1)
    # Equal-weight the cohorts that are inside their window. NaN cohorts
    # are not treated as zero.
    book = mat.mean(axis=1, skipna=True)
    book = book.where(mat.notna().any(axis=1))
    book.name = variant
    book.attrs["notes"] = notes
    book.attrs["paths"] = paths
    if books:
        ordered = sorted(books)
        rows = [pd.concat(books[dt], axis=1).mean(axis=1) for dt in ordered]
        book.attrs["weights"] = pd.DataFrame(rows, index=pd.DatetimeIndex(ordered))
    return book


class RBMV(Algo):
    """ETF adaptation of the risk-budgeted mean-variance program."""

    SELF_LOADING = True

    def __init__(self, mode: str = "conservative"):
        super().__init__()
        if mode not in RBMV_MODE_REGISTRY:
            raise ValueError(f"Unknown rbmv mode: {mode}")
        self.mode = mode
        cfg = RBMV_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = RBMV_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = RBMV(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            ensure_cache("litscan_20261108_fred.csv")
            prices_daily = load_etf(names_from_tickers(self.tickers))
            rate = tbill_daily(prices_daily.index)
        elif "DTB3" in prices_daily.columns:
            rate = cash_simple_from_panel(prices_daily, prices_daily.index)
        else:
            rate = tbill_daily(prices_daily.index)
        series = compute_returns(prices_daily, cash_simple=rate, **self.params)
        weights = series.attrs.get("weights")
        if weights is None or weights.empty:
            raise RuntimeError("rbmv produced no decision weights")
        result = algo_result_from_weights(
            prices_daily, weights, initial_wealth, cash_simple=rate.reindex(weights.index)
        )
        result.mode = self.mode
        result.notes = series.attrs.get("notes", [])
        result.research_returns = series
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-09) run() used to wrap the result in a bare RBMVResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead. .notes lives on the
        AlgoResult itself (set by run_daily_direct).
        """
        return self.run_daily_direct(prices)


def main():
    from collections import Counter

    print("=" * 78)
    print("RBMV — ETF adaptation of Riva / Targino / Freitas Paulo da Costa 2025")
    print("Paper Table 2 is CRSP top-50, not this nine-sector book.")
    print("Conservative paper: return 10.29% vol 15.98% Sharpe 0.84 (cohort average).")
    print("Infeasible months abstain to cash. The 20% cap is not lifted.")
    print("=" * 78)
    px = load_etf(names_from_tickers(RBMV_MODE_REGISTRY["conservative"]["tickers"]))
    for mode in RBMV_MODE_REGISTRY:
        res = RBMV.from_registry(mode).run(px)
        r = runner_simple_returns(res).dropna()
        print(f"{mode}: {fmt_perf(perf(r))}")
        counts = Counter(note for _, note in res.notes)
        print(f"  formation outcomes: {dict(counts)}")
        if mode == "conservative":
            for ep in drawdown_episodes(r, 3):
                print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()
