"""
Calluzzo Long-Hold Momentum (11-1 formation)
============================================

SOURCE:
  - Paper: Paul Calluzzo, Fabio Moneta & Selim Topaloglu (2026), "Momentum
    at Long Holding Periods."
  - File: docs/literature/ssrn-5199701.pdf
  - Status: LABELED RECONSTRUCTION (not a verified replication — the paper
    studies US single stocks 1965+; we apply the formation/holding logic to
    liquid ETFs where PIT single-stock data is unavailable in this build).
  - What we implemented: The paper's core insight — the 12-2 momentum
    definition excludes month t-1, so next month's momentum ranks are
    predictable today. Instead of forming on months t-12..t-2 and holding 1
    month (939% annual turnover), form on months t-11..t-1 ("11-1") and
    hold for 6 months. Modes:
      * calluzzo_11_1_6m: 11-1 formation, 6-month hold, long-only top
        tercile of ETF universe
      * calluzzo_11_1_3m: 11-1 formation, 3-month hold (intermediate)
      * calluzzo_12_2_1m: classic 12-2 formation, 1-month hold (benchmark)
    Monthly signals; overlapping portfolios (1/6th or 1/3rd rotated each
    month) to keep the hold period honest; next-open execution.
  - Our deviations: Paper uses CRSP US stocks, decile sorts, long-short.
    We use a liquid multi-asset ETF universe, tercile sorts, long-only
    (shorting ETFs long-term is not the paper's focus and our mandate
    avoids it). Turnover/cost claims are therefore directional, not level.
  - Validation: Paper Figure 1: monthly 12-2 = 15.52% gross at 939%
    turnover; 6-month hold of 12-2 = 10.72%; 11-1 at 6-month hold =
    12.63% (beats 12-2 at same frequency by 1.91pp, statistically
    significant). Testable claim: calluzzo_11_1_6m >= calluzzo_12_2_1m on
    net-of-turnover basis; 11-1 formation retains more return at long
    holds than 12-2.

ALGORITHM INTUITION:
  Standard momentum throws away month t-1 (short-term reversal). But that
  means today's 11-1 ranks predict next month's 12-2 ranks with 0.94
  correlation. So form the portfolio on 11-1 and hold it 6 months: you keep
  most of the momentum exposure while trading 6x less often. It's momentum
  for people who pay commissions.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: persistent cross-sectional trends where winners keep winning for
    quarters (sector rotation regimes, factor crowding).
  - Doesn't: momentum crashes (2009, 2020 rebound) — the 6-month lock-in
    holds losers-turned-winners short and winners-turned-losers long with
    no escape hatch; V-shaped reversals punish slow hands.

PAPER-UNIQUE ITEMS:
  - The 11-1 formation is NOT just "12-2 shifted" — it deliberately includes
    t-1 to capture the predictability of the skipped month, then the paper
    filters t-1 reversal stocks separately ("refined 11-1 ex t-1 reversal").
    Our ETF version skips the reversal filter (noisy at ETF level).
  - Paper's headline: +5pp net annual return vs monthly 12-2 under
    conservative cost assumptions; momentum's post-1993 decay is mitigated.

DRAWDOWN ANATOMY:
  - Observed (paper): momentum crash months hit long-short hard; long-only
    6-month hold rides drawdowns longer than monthly-rebalanced (no quick
    exit).
  - Inferred: 2008-09 — 6-month hold keeps 2008 winners (defensives) into
    the 2009 reversal, then holds 2009 losers-turned-winners out of the
    rebound. Recovery lags the monthly version by ~a quarter.
  - Lesson: turnover savings are real, but the holding period is a
    commitment device — size accordingly.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv rows for calluzzo_11_1_6m,
    calluzzo_11_1_3m, calluzzo_12_2_1m.
  - Full library run: data/final_summary_report.csv (filter Mode in
    (calluzzo_11_1_6m, calluzzo_11_1_3m, calluzzo_12_2_1m)).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs; mark "needs review" over
  wrong. The formation window (11-1 vs 12-2) and hold period are the paper's
  two parameters — changing either changes which paper claim is tested.
"""

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "GLD", "IEF", "IJR", "SPY", "TIP", "VEA", "VNQ", "VWO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CALLUZZO_UNIVERSE = {
    "us_lc": "SPY",
    "us_sc": "IJR",
    "intl_dev": "VEA",
    "intl_em": "VWO",
    "reit": "VNQ",
    "commod": "DBC",
    "gold": "GLD",
    "ust": "IEF",
    "tips": "TIP",
}


class CalluzzoMomentumAlgo(Algo):
    """11-1 formation, long-hold momentum (Calluzzo, Moneta & Topaloglu 2026)."""

    def __init__(self, formation="11_1", hold_months=6):
        self.formation = formation
        self.hold_months = hold_months
        tickers = dict(CALLUZZO_UNIVERSE)
        tickers["cash"] = "BIL"
        super().__init__(tickers=tickers)
        self.investable = list(CALLUZZO_UNIVERSE.values())

    @classmethod
    def from_registry(cls, mode="calluzzo_11_1_6m", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown Calluzzo mode: {mode}")
        cfg = MODE_REGISTRY[key]
        params = dict(cfg.get("params", {}))
        params.update(kwargs)
        return cls(**params)

    @staticmethod
    def _month_end_closes(px):
        # Last TRADING day of each month (AGENT_PROCEDURES 2.2), not calendar month-end.
        px = px[px.notna().any(axis=1)]
        return px.groupby(px.index.to_period("M")).tail(1)

    def _compute_monthly_weights(self, prices_daily):
        prices_m = self._month_end_closes(prices_daily[self.investable])
        rets = prices_m.pct_change()

        # Formation returns: 11-1 = months t-11..t-1 ; 12-2 = t-12..t-2
        if self.formation == "11_1":
            form = (1 + rets.shift(1).rolling(11).apply(np.prod, raw=True)) - 1
        else:  # 12_2
            form = (1 + rets.shift(2).rolling(11).apply(np.prod, raw=True)) - 1

        # Top tercile long-only
        ranks = form.rank(axis=1, ascending=False, pct=True)
        picks = ranks <= (1.0 / 3.0)

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        # Overlapping portfolios: each month form a new sleeve held hold_months;
        # each row holds the sum of active sleeves, normalized to fully invested.
        n = len(prices_m)
        active = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for i in range(n):
            pk = picks.iloc[i]
            chosen = pk[pk].index.tolist()
            if not chosen:
                continue
            w = 1.0 / len(chosen)
            for t in chosen:
                for j in range(self.hold_months):
                    if i + j < n:
                        # accumulate sleeve weights; normalize later
                        active.iloc[i + j, active.columns.get_loc(t)] += w
        # Normalize each row to sum to 1 (equal across overlapping sleeves)
        row_sums = active.sum(axis=1).replace(0, np.nan)
        B = active.div(row_sums, axis=0)
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        # Fix 2026-10-15 (study AttributeError 'step'): the class only had
        # _compute_monthly_weights, so base Algo.run fell through to step().
        # Decision-date weights; the runner applies the 1-day shift (Convention A).
        monthly_weights = self._compute_monthly_weights(prices_daily).astype(float)
        first_sig = monthly_weights.index[monthly_weights.fillna(0.0).abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals -- insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = getattr(self, "mode", None)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {
    "calluzzo_11_1_6m": {
        "algo": CalluzzoMomentumAlgo,
        "params": {"formation": "11_1", "hold_months": 6},
        "tickers": dict(CALLUZZO_UNIVERSE, cash="BIL"),
        "description": "Calluzzo et al. (2026): 11-1 momentum formation, 6-month hold, top tercile long-only, overlapping sleeves.",
    },
    "calluzzo_11_1_3m": {
        "algo": CalluzzoMomentumAlgo,
        "params": {"formation": "11_1", "hold_months": 3},
        "tickers": dict(CALLUZZO_UNIVERSE, cash="BIL"),
        "description": "Calluzzo et al. (2026): 11-1 momentum formation, 3-month hold, top tercile long-only, overlapping sleeves.",
    },
    "calluzzo_12_2_1m": {
        "algo": CalluzzoMomentumAlgo,
        "params": {"formation": "12_2", "hold_months": 1},
        "tickers": dict(CALLUZZO_UNIVERSE, cash="BIL"),
        "description": "Classic 12-2 momentum, 1-month hold benchmark (Calluzzo et al. 2026 comparison leg).",
    },
}
