#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Meta-learning OLPS: AA / Fast Universalization / OGU / ONU / FLH.

SOURCE:
  - V. Vovk, "Aggregating strategies," 1990; Vovk & Watkins (1998).
    Aggregating Algorithm (AA): wealth-weighted mixture over a finite
    expert set of constant rebalanced portfolios.
    Status (aa modes): RECONSTRUCTION FROM SURVEY DESCRIPTION (Li &
    Hoi, arXiv:1212.2129, Sec. 3.5). Experts = uniform + single-stock
    CRPs; weights proportional to hypothetical wealth (eta=1).
  - K. Akcoglu et al., "Fast universalization" (2002, 2004): like UP
    but experts are sampled efficiently; we implement the expert-mixture
    form over a Dirichlet CRP pool with performance-weighted
    aggregation.
    Status (fu modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
  - P. Das, N. Banerjee, "Online gradient updates / Online Newton
    updates" (2011): first- and second-order online updates for the
    log-wealth objective.
    Status (ogu / onu modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
    OGU: b_{t+1} = proj_simplex(b_t + eta * x_t/(b_t.x_t)), eta=0.5.
    ONU: b_{t+1} = proj^A_t(b_t + (1/beta) A_t^{-1} x_t/(b_t.x_t)),
    A_t = sum x_tau x_tau^T/(b_tau.x_tau)^2 + I, beta=1.
  - E. Hazan, C. Seshadhri, "Efficient learning algorithms for
    changing environments" (2009). Follow the Leading History (FLH):
    maintain ONS instances started at different times; each period
    output the wealth-weighted average, pruning weak starters.
    Status (flh modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
    Base learner = ONS-style second-order update; max 8 live instances.
  - What was implemented: see MODE_PARAMS below (7 modes).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * REPORTING BASIS -- KNOWN DISCREPANCY (disclosed Nov 17, 2026,
        verdict burn-down batch B1): the next-open execution above is
        the engine's INTERNAL accounting. Its equity_net compounds the
        overnight + intraday legs and charges gamma (2bps) on
        turnover. The library-reported results (final_summary_report.csv,
        dashboards) are NOT that series: the runner recomputes
        performance from the returned B_d / X_d arrays, and X_d here
        is plain close-to-close relatives, so the reported series is
        close-execution and costless (Convention A). equity_net is
        attached to the result as a validation reference only; the
        runner never reads it. The two series differ day by day, so
        the distinction is results-changing even where headline
        CAGR / Sharpe / MaxDD currently land close. The DRAWDOWN
        ANATOMY and WHERE TO FIND RESULTS figures below are the
        runner-reported (close-basis) numbers, per their provenance
        (the Nov 14-15 2026 runner trial). Sibling OLPS files
        (olps_meanreversion, olps_modern2, olps_pattern, olps_recent,
        olps_recent2, olps_tco) encode equity_net into X_d (fill-aware
        X, #100 Pattern-A), so their reported series matches their
        docstrings; this file's rolling-PIT mask/renorm engine was
        not converted, and this note is the disclosure until it is.
      * Universe (Nov 14, 2026, issue #21): ROLLING PIT S&P 500
        membership -- a name is held only while it is an index member
        as of the decision date with valid open+close data for the
        trade day; delisted names exit with weight redistributed on
        their last valid close. 613 names ever active (396-505/day).
        Previously (pre-#21): PIT members at panel start intersected
        with tickers having complete full-sample history -- a
        survivorship-biased universe of 397 names that excluded every
        mid-sample delisting (ogu_agg 37.55% CAGR on that universe).
        Still NOT the papers' benchmark datasets.
      * AA/FU expert sets are finite (uniform + m single-stock + 50
        Dirichlet CRPs); the papers' theory uses richer sets.
      * FLH base learners use the ONS update from strategy_olps_classic
        (Agarwal et al.); pruning keeps the top-8 by wealth.
      * Warmup 30 trading days (uniform hold); papers do not specify.
  - Validation: honest -- the papers' datasets are unavailable, so no
    verified replication is claimed. Our 2015->2026 S&P 500 numbers are
    in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  All five are "don't pick a strategy, mix over strategies."
  AA and FU keep a zoo of fixed-mix experts and let hypothetical
  wealth decide who to trust -- the mixture automatically tilts toward
  whatever fixed mix is winning lately. OGU/ONU skip the zoo: they
  directly hill-climb the log-wealth objective, OGU with first-order
  steps (projected gradient) and ONU with second-order steps
  (Newton-like, using the accumulated outer-product matrix). FLH is
  the adaptive one: it runs many ONS learners started at different
  dates, so when the market regime changes, a recently-started learner
  takes over -- strongly adaptive regret without knowing the change
  points in advance.

WHEN IT WORKS:
  AA/FU: volatile sideways markets where the best fixed mix wins by
  volatility pumping -- the mixture tracks it.
  OGU/ONU: smooth log-wealth landscapes where gradient/Newton steps
  converge quickly to the moving optimum.
  FLH: markets with regime changes -- fresh learners adapt while old
  ones are pruned.

WHEN IT DOESN'T:
  AA/FU: strong trends -- the mixture dilutes the winner (same
  pathology as UP); expert-set choice drives everything.
  OGU: the projected-gradient step whipsaws in chop; eta is arbitrary.
  ONU: the A_t matrix over ~613 assets is heavy and can go stale.
  FLH: calm markets -- the learner zoo is pure overhead vs plain ONS.

PAPER-UNIQUE ITEMS:
  - AA: expert weights proportional to wealth (eta=1); Vovk 1990.
  - FU: Dirichlet CRP pool, performance-weighted; Akcoglu et al.
  - OGU: projected gradient on log-wealth, eta=0.5; Das & Banerjee.
  - ONU: Newton-style with A_t accumulation, beta=1; Das & Banerjee.
  - FLH: multi-start ONS learners, wealth-weighted, prune to 8 (flh)
    or 16 (flh_wide); Hazan & Seshadhri 2009.

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 rolling-PIT run, Nov 14-15 2026,
  issue #21; runner-reported basis -- close-execution, costless; see
  REPORTING BASIS in SOURCE and WHERE TO FIND RESULTS.)
  - aa / fu (11.74% CAGR / 0.609 Sharpe / -37.03% MaxDD): worst is
    COVID, peak 2020-02-19 -> trough 2020-03-23 -> recovered
    2020-08-28, -37.03% -- the expert zoo collectively mis-tracked
    the crash/recovery; no fixed mix helped. 2nd: -28.93%,
    2021-12-27 -> 2022-10-14 -> 2024-02-02 (2022 bear grind).
    3rd: -21.73%, 2024-12-04 -> 2025-04-08 -> 2025-07-03.
  - ogu (11.23% / 0.345 / -58.82%): worst is a 4-year grind, peak
    2020-06-08 -> trough 2024-04-15 -> recovered 2026-01-22,
    -58.82% -- the projected-gradient step kept chasing a moving
    optimum through the 2022 bear and 2023-24 chop. 2nd: COVID,
    -35.64%.
  - ogu_agg (3.94% / 0.104 / -73.81%): worst, peak 2020-06-08 ->
    trough 2024-11-18 -> recovered 2026-05-29, -73.81% -- eta=1.0
    gradient concentrates in winners and then rides them down; the
    pre-#21 37.55% CAGR was almost entirely survivorship bias.
  - onu (5.40% / 0.208 / -60.21%): worst, peak 2020-01-16 -> trough
    2025-04-08 -> recovered 2025-11-10, -60.21% -- the stale A_t
    matrix (second-order state over ~613 names) could not adapt
    through the 2022 bear and 2025 correction. 2nd: -38.52%,
    2015-02-25 -> 2016-01-20 -> 2017-06-19. 3rd: -30.44%,
    2018-01-26 -> 2018-12-24 -> 2019-04-22.
  - flh / flh_wide (9.50% / 0.522 / -40.12%): worst is COVID, peak
    2020-02-12 -> trough 2020-03-23 -> recovered 2020-11-09,
    -40.12% -- regime break before fresh learners took over.
    2nd: -21.76%, 2022-01-04 -> 2022-09-30 -> 2024-02-15.
    3rd: -19.86%, 2018-09-21 -> 2018-12-24 -> 2019-04-12.
    flh and flh_wide are near-identical (CAGR differs by 0.00007);
    the wider learner pool does not change the wealth-weighted
    average meaningfully.
  Lesson: the pre-#21 fixed 397-name universe flattered every mode,
  most of all ogu_agg; on the rolling-PIT universe all seven modes
  draw down deeper than the benchmark's -55.19% in the worst case
  (ogu_agg -73.81%) and none beats the S&P 500's 10.74% CAGR.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_meta.py
    rows; ogu_agg and flh_wide have no rows -- out of scope for #21).
  - Full library run: data/final_summary_report.strategy_olps_meta.csv
    (runner trial Nov 14-15 2026, issue #21, 7/7 modes, 0 skipped).
  - Before/after, runner-reported basis (close-execution, costless;
    see REPORTING BASIS in SOURCE), 2015-01-02 -> 2026-10-09
    (before = Nov 11 2026 full run on the survivorship-biased
    397-name universe; after = rolling-PIT 613-name universe):
      aa:       13.97% / 0.74 / -26.34%  ->  11.74% / 0.609 / -37.03%
      fu:       13.97% / 0.74 / -26.32%  ->  11.74% / 0.609 / -37.03%
      ogu:      29.73% / 0.49 / -44.33%  ->  11.23% / 0.345 / -58.82%
      ogu_agg:  37.55% / 0.53 / -43.34%  ->   3.94% / 0.104 / -73.81%
      onu:      10.47% / 0.27 / -44.07%  ->   5.40% / 0.208 / -60.21%
      flh:      10.40% / 0.56 / -29.04%  ->   9.50% / 0.522 / -40.12%
      flh_wide: 10.40% / 0.56 / -29.04%  ->   9.51% / 0.522 / -40.12%
    (CAGR / Sharpe / MaxDD.) The 37.55% ogu_agg figure was almost
    entirely survivorship bias, as issue #21 predicted.
  - Golden: tests/fixtures/expected/olps_meta.json (mode aa,
    regenerated Nov 15 2026 for the #21 logic change: CAGR 11.76% /
    0.674 Sharpe / -37.03% MaxDD on the fixture panel; the golden
    measures res.equity, the close-to-close proxy, not equity_net).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above; stale docs are worse than no docs.
  If a section becomes wrong and you cannot verify the correction, mark
  it "needs review" rather than leaving it silently stale.
"""

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from utils import simplex_proj

logger = logging.getLogger(__name__)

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
WARMUP = 30  # uniform-hold days before trading


# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "aa": dict(algo="aa", eta=1.0, n_rand=50, label="Aggregating Algorithm (Vovk, wealth-weighted CRPs)"),
    "fu": dict(algo="fu", eta=1.0, n_rand=50, label="Fast Universalization (expert mixture)"),
    "ogu": dict(algo="ogu", eta=0.5, n_rand=0, label="Online Gradient Updates (Das & Banerjee)"),
    "ogu_agg": dict(algo="ogu", eta=1.0, n_rand=0, label="Online Gradient Updates (eta=1.0)"),
    "onu": dict(algo="onu", eta=1.0, n_rand=0, label="Online Newton Updates (Das & Banerjee)"),
    "flh": dict(algo="flh", eta=1.0, n_rand=0, label="Follow the Leading History (Hazan & Seshadhri)"),
    "flh_wide": dict(algo="flh", eta=1.0, n_rand=0, max_live=16, label="Follow the Leading History (16 learners)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSMeta",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSMeta": ["aa", "fu", "ogu", "ogu_agg", "onu", "flh", "flh_wide"]}


# ============================================================
# State classes
# ============================================================
class _ExpertMixtureState:
    """Wealth-weighted mixture over CRP experts (AA / FU).

    Experts: uniform + m single-stock + n_rand Dirichlet(1) CRPs.
    Log-wealth bookkeeping (max-subtracted) avoids underflow.
    AA and FU differ in the papers' weighting details; we implement the
    common wealth-weighted form and label the reconstruction.
    """

    def __init__(self, n, n_rand=50, eta=1.0, seed=0):
        self.n = n
        rng = np.random.default_rng(seed)
        experts = [np.full(n, 1.0 / n)]
        for i in range(n):
            e = np.zeros(n)
            e[i] = 1.0
            experts.append(e)
        for _ in range(n_rand):
            experts.append(rng.dirichlet(np.ones(n)))
        self.experts = np.array(experts)  # (E, n)
        self.logW = np.zeros(len(experts))  # log hypothetical wealth
        self.eta = eta
        self._update_b()

    def _update_b(self):
        lw = self.logW - self.logW.max()
        w = np.exp(self.eta * lw)
        w /= w.sum()
        self.b = w @ self.experts
        self.b = simplex_proj(self.b)

    def step(self, x):
        # expert returns on today's relatives
        r = self.experts @ x  # (E,)
        self.logW += np.log(np.maximum(r, 1e-12))
        # recenter to avoid drift
        self.logW -= self.logW.max()
        self._update_b()
        return self.b


class _OGUState:
    """Online Gradient Updates: projected gradient on log-wealth."""

    def __init__(self, n, eta=0.5):
        self.n = n
        self.eta = eta
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        bx = np.dot(self.b, x)
        grad = x / max(bx, 1e-12)
        self.b = simplex_proj(self.b + self.eta * grad)
        return self.b


class _ONUState:
    """Online Newton Updates: second-order update with A_t accumulation."""

    def __init__(self, n, beta=1.0):
        self.n = n
        self.beta = beta
        self.b = np.full(n, 1.0 / n)
        self.A = np.eye(n)

    def step(self, x):
        bx = np.dot(self.b, x)
        inv = 1.0 / max(bx, 1e-12)
        self.A += np.outer(x, x) * inv * inv
        try:
            step = np.linalg.solve(self.A, x * inv) / self.beta
        except np.linalg.LinAlgError:
            step = x * inv / self.beta
        # project onto simplex in the A-norm: approximate with Euclidean
        # projection of (b + step) -- documented simplification
        self.b = simplex_proj(self.b + step)
        return self.b


class _ONSLearner:
    """Single ONS learner for FLH (Agarwal et al. update)."""

    def __init__(self, n, beta=1.0, delta=0.125):
        self.n = n
        self.beta = beta
        self.delta = delta
        self.b = np.full(n, 1.0 / n)
        self.A = np.eye(n)
        self.logW = 0.0

    def step(self, x):
        bx = np.dot(self.b, x)
        inv = 1.0 / max(bx, 1e-12)
        self.A += np.outer(x, x) * inv * inv
        # p_t accumulation done incrementally via gradient sum
        if not hasattr(self, "_p"):
            self._p = np.zeros(self.n)
        self._p += x * inv
        try:
            raw = np.linalg.solve(self.A, self._p)
        except np.linalg.LinAlgError:
            raw = self._p
        self.b = simplex_proj(self.delta * raw)
        self.logW += np.log(max(bx, 1e-12))
        return self.b


class _FLHState:
    """Follow the Leading History: multi-start ONS learners."""

    def __init__(self, n, max_live=8):
        self.n = n
        self.max_live = max_live
        self.learners = [_ONSLearner(n)]
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        # start a new learner each period (pruned below)
        self.learners.append(_ONSLearner(self.n))
        for L in self.learners:
            L.step(x)
        # prune to max_live by wealth
        if len(self.learners) > self.max_live:
            ws = np.array([L.logW for L in self.learners])
            keep = np.argsort(-ws)[: self.max_live]
            self.learners = [self.learners[i] for i in keep]
        # wealth-weighted average
        ws = np.array([L.logW for L in self.learners])
        ws -= ws.max()
        w = np.exp(ws)
        w /= w.sum()
        B = np.array([L.b for L in self.learners])
        self.b = simplex_proj(w @ B)
        return self.b


# ============================================================
# Algo
# ============================================================
class OLPSMeta(Algo):
    """Meta-learning OLPS family with next-open execution."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="aa", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.eta = p["eta"]
        self.n_rand = p.get("n_rand", 0)
        self.max_live = p.get("max_live", 8)
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="aa", **kwargs):
        cfg = MODE_REGISTRY.get(mode, {})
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

    def _rolling_universe(self, closes, opens):
        """Rolling point-in-time index membership (#21, Nov 14 2026).

        Returns (tickers, D, H):
        - tickers: union of names ever decision-active during the run
          (sorted, deterministic).
        - D: boolean DataFrame (dates x tickers). D[t] = names the decision
          at close t may BUY: members as of t with valid open AND close at
          t+1, so the trade at open t+1 is possible.
        - H: boolean DataFrame. H[t] = names that may be HELD overnight
          past close t: members as of t with valid close at t AND at t+1.
          A name whose last valid close is t drops out of H[t] -- its
          weight is redistributed at that close ("exit on last valid
          close", issue #21 option (a)).

        This replaces the old fixed universe (PIT members at panel start
        intersected with tickers having complete full-sample history),
        which only ever held survivors: it excluded every name that
        delisted mid-sample (its history ends -> NaN -> excluded) while
        keeping the 68 names that had left the index by the end. Measured
        on the 2015-2026 panel: old universe 397 names, all complete
        history; new union 613 names, 396-505 active per day.
        Membership date convention: as of the DECISION date t (the
        membership known when the decision is made); data validity is
        as of the trade/hold dates. Ticker renames are mapped via
        canonical_alias (FB -> META) so a rename does not look like an
        exit/re-entry.
        """
        from data.investable_universe import _load_spells, canonical_alias

        idx = closes.index
        cols = list(closes.columns)
        col_idx = {t: i for i, t in enumerate(cols)}
        n_days, n_col = len(idx), len(cols)
        M = np.zeros((n_days, n_col), dtype=bool)
        for ticker, da, dr in _load_spells(self.index):
            t2 = canonical_alias(ticker)
            if t2 not in col_idx:
                continue
            j = col_idx[t2]
            s = idx.searchsorted(pd.Timestamp(da))
            e = idx.searchsorted(pd.Timestamp(dr)) if dr else n_days
            if s < e:
                M[s:e, j] = True
        C = closes.notna().values
        O = opens.reindex(index=idx).notna().values
        D = np.zeros((n_days, n_col), dtype=bool)
        H = np.zeros((n_days, n_col), dtype=bool)
        D[:-1] = M[:-1] & O[1:] & C[1:]
        H[:-1] = M[:-1] & C[:-1] & C[1:]
        union = D.any(axis=0)
        tickers = [c for c, u in zip(cols, union, strict=True) if u]
        D = pd.DataFrame(D[:, union], index=idx, columns=tickers)
        H = pd.DataFrame(H[:, union], index=idx, columns=tickers)
        n_active = D.sum(axis=1)
        # Last row of D is all-False by construction (no t+1 to trade
        # into); exclude it from the min so the log is not misleading.
        logger.info(
            f"[olps_meta] rolling PIT universe: {len(tickers)} names ever active; "
            f"active/day min {int(n_active.iloc[:-1].min())} / median {int(n_active.median())} "
            f"/ max {int(n_active.max())} (old fixed universe: 397)"
        )
        return tickers, D, H

    @staticmethod
    def _mask_renorm(b: np.ndarray, active: np.ndarray) -> np.ndarray:
        """Zero weights on inactive names, redistribute pro-rata over active.

        Falls back to uniform over the active set if the input puts no
        weight on any active name; uniform over everything if (defensively)
        nothing is active that day.
        """
        b = np.where(active, b, 0.0)
        s = b.sum()
        if s > 1e-12:
            return b / s
        if active.any():
            return np.where(active, 1.0 / active.sum(), 0.0)
        return np.full_like(b, 1.0 / len(b))

    def _make_state(self, n):
        if self.algo_kind == "aa":
            return _ExpertMixtureState(n, n_rand=self.n_rand, eta=self.eta)
        if self.algo_kind == "fu":
            return _ExpertMixtureState(n, n_rand=self.n_rand, eta=self.eta, seed=1)
        if self.algo_kind == "ogu":
            return _OGUState(n, eta=self.eta)
        if self.algo_kind == "onu":
            return _ONUState(n, beta=1.0)
        if self.algo_kind == "flh":
            return _FLHState(n, max_live=self.max_live)
        raise ValueError(f"Unknown algo {self.algo_kind}")

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Next-open execution (Maulin's rule), same structure as
        strategy_olps_extended.py. Universe is rolling PIT (#21): at
        every decision the state portfolio is masked to the names active
        that day and renormalised (delisted / exited names are
        redistributed, never held past their last valid close). Names
        that are not trading on a day observe a flat (1.0) relative so
        the state never sees a NaN."""
        tickers, D, H = self._rolling_universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy().reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T
        O = op.to_numpy().T
        # Close-to-close relatives; NaN (name not trading that day) -> 1.0.
        with np.errstate(invalid="ignore", divide="ignore"):
            X = P[:, 1:] / P[:, :-1]  # X[:,d] = close_{d+1}/close_d
        X = np.nan_to_num(X, nan=1.0, posinf=1.0, neginf=1.0)
        Dv = D.to_numpy().T  # (n, T) decision-active
        Hv = H.to_numpy().T  # (n, T) hold-active

        state = self._make_state(n)
        uni = np.full(n, 1.0 / n)
        # Held portfolio at close WARMUP (start of the main loop).
        b_hat = self._mask_renorm(uni, Hv[:, WARMUP])

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        def _rel(num, den):
            with np.errstate(invalid="ignore", divide="ignore"):
                r = num / den
            return np.nan_to_num(r, nan=1.0, posinf=1.0, neginf=1.0)

        # Warmup: observe, hold uniform over the names active each day.
        for d in range(1, min(WARMUP + 1, n_days)):
            state.step(X[:, d - 1])
            held = self._mask_renorm(uni, Hv[:, d - 1])
            on_rets[d] = np.dot(held, _rel(O[:, d], P[:, d - 1]))
            id_rets[d] = np.dot(held, _rel(P[:, d], O[:, d]))
            B_d.iloc[d - 1, :] = self._mask_renorm(uni, Dv[:, d - 1])

        for t in range(WARMUP, n_days - 1):
            b_next = self._mask_renorm(state.b.copy(), Dv[:, t])

            # Overnight t -> t+1 on the old portfolio.
            o_rel = _rel(O[:, t + 1], P[:, t])
            on_rets[t + 1] = np.dot(b_hat, o_rel)
            # Trade at the open from the drifted portfolio.
            b_open = self._drift(o_rel, b_hat)
            turnover[t + 1] = np.abs(b_next - b_open).sum() / 2.0
            # Intraday t+1 on the new weights.
            c_rel = _rel(P[:, t + 1], O[:, t + 1])
            id_rets[t + 1] = np.dot(b_next, c_rel)
            b_hat = self._drift(c_rel, b_next)
            # Delisted / exited names leave at this close: redistribute
            # their drifted weight over the names still held past t+1.
            b_hat = self._mask_renorm(b_hat, Hv[:, t + 1])

            # Observe day t+1's close-to-close move for tomorrow's decision.
            state.step(X[:, t])

            B_d.iloc[t, :] = b_next

        B_d = B_d.ffill().fillna(1.0 / n)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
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
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSMeta.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit tests on synthetic data.
    _rng = np.random.default_rng(0)
    _n, _T = 5, 60
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    for _cls, _kw in [(_ExpertMixtureState, {}), (_OGUState, {}), (_ONUState, {}), (_FLHState, {})]:
        _s = _cls(_n, **_kw)
        for _t in range(_T):
            _b = _s.step(_X[_t])
        assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
        print(f"{type(_s).__name__}: OK")
    print("meta unit tests passed")
