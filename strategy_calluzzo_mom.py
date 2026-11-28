"""
Calluzzo Long-Hold Momentum (11-1 / 12-2 formation)
============================================

SOURCE:
  - Paper: Paul Calluzzo, Fabio Moneta & Selim Topaloglu (2026), "Momentum
    at Long Holding Periods."
  - File: docs/literature/ssrn-5199701.pdf
  - Status: LABELED RECONSTRUCTION (not a verified replication — the paper
    studies US single stocks 1965+; we apply the formation/holding logic to
    liquid ETFs where PIT single-stock data is unavailable in this build).
    Math fixed 2026-11-19 (#217): formation returns are the compounded
    product of GROSS monthly returns; the prior code applied np.prod to RAW
    monthly returns, which collapses to ~0, so formation ranks were ~noise.
    Run path (run_daily_direct/run per Convention A) was wired 2026-10-15.
  - What we implemented: The paper's core insight — the 12-2 momentum
    definition excludes month t-1, so next month's momentum ranks are
    predictable today. Instead of forming on months t-12..t-2 and holding 1
    month (939% annual turnover), form on months t-11..t-1 ("11-1") and
    hold for 6 months. Modes:
      * calluzzo_11_1_6m: 11-1 formation, 6-month hold, long-only top
        tercile of ETF universe
      * calluzzo_11_1_3m: 11-1 formation, 3-month hold (intermediate)
      * calluzzo_12_2_1m: classic 12-2 formation, 1-month hold (benchmark)
      * calluzzo_12_2_6m: classic 12-2 formation, 6-month hold — the
        paper's exact comparator (Table 1, horizon 6: 10.72% gross,
        9.15% net, 313% turnover, net Sharpe 0.399); added 2026-11-20
        so the headline +1.91pp edge (11-1 vs 12-2 at the SAME 6-month
        hold) is testable in the library at all.
    Monthly signals; overlapping portfolios (1/6th or 1/3rd rotated each
    month) to keep the hold period honest; Convention-A close execution
    (signals at month-end close, applied next trading day).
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
    Fixed-window check (Nov 19, 2026, same runner/data vintage through
    2026-11-10, equity computed on the full panel, stats windowed to
    2010-01-01..2024-12-31): 11_1_6m 7.95%/0.60/-26.24%,
    11_1_3m 7.79%/0.56/-30.90%, 12_2_1m 8.09%/0.57/-30.37%.
    KNOWN DISCREPANCY: the paper's headline figures are FULL-SAMPLE
    (US stocks Jan 1927-Dec 2021) — the paper publishes no 2010-2024
    subperiod, so the fixed window is not a paper window and the level
    comparison (ours ~8% vs paper 12.63%/10.72%/15.52%) is
    window-mismatched by construction, on top of the labeled
    universe/construction gap (ETFs, tercile, long-only vs CRSP stocks,
    decile, long-short). The ordering claim does NOT reproduce on ETFs
    in either window: 11_1_6m trails 12_2_1m by 0.52pp full-window and
    0.14pp in 2010-2024. Caveat: the paper's +1.91pp edge is 11-1 vs
    12-2 at the SAME 6-month hold, net of turnover; our library figures
    are gross (the runner ignores res.fee). Since 2026-11-20 the library
    HAS a 12-2-at-6m mode (calluzzo_12_2_6m), so the same-hold comparison
    is now directly testable — see WHERE TO FIND RESULTS.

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
  - Observed (library, Nov 20, 2026, full window 2008-08-29→2026-11-20):
    the 6-month holds draw down less than the monthly benchmark —
    12_2_6m −25.46% and 11_1_6m −26.24% vs 12_2_1m −30.37% — the
    slower rebalance smooths the crash months rather than amplifying
    them at ETF level, opposite to the paper's long-short intuition.
  - Inferred: 2008-09 — 6-month hold keeps 2008 winners (defensives) into
    the 2009 reversal, then holds 2009 losers-turned-winners out of the
    rebound. Recovery lags the monthly version by ~a quarter.
  - Lesson: turnover savings are real, but the holding period is a
    commitment device — size accordingly.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv rows for calluzzo_11_1_6m,
    calluzzo_11_1_3m, calluzzo_12_2_1m, calluzzo_12_2_6m.
  - Full library run: data/final_summary_report.csv (filter Mode in
    (calluzzo_11_1_6m, calluzzo_11_1_3m, calluzzo_12_2_1m,
    calluzzo_12_2_6m)).
  - Measured Nov 19, 2026 (runner, data through 2026-11-10, after the
    #217 math fix): calluzzo_11_1_6m 7.96% / 0.58 / -26.24%,
    calluzzo_11_1_3m 8.21% / 0.58 / -30.90%, calluzzo_12_2_1m 8.48% /
    0.58 / -30.37% (all from 2008-08-29). Pre-fix on the same path:
    6.90% / 4.93% / 4.12% with MaxDDs -43.50% / -45.40% / -52.41% —
    the old formation ranks were ~noise (see SOURCE).
  - Fixed window 2010-2024 (Nov 19, 2026 validation, same run, stats
    windowed to 2010-01-01..2024-12-31, formation warmup preserved):
    11_1_6m 7.95% / 0.60 / -26.24%, 11_1_3m 7.79% / 0.56 / -30.90%,
    12_2_1m 8.09% / 0.57 / -30.37%. See SOURCE for the known
    discrepancy (paper figures are full-sample 1927-2021; no 2010-2024
    paper window exists; 11-1 ordering edge does not reproduce on ETFs).
  - Measured Nov 20, 2026 (runner, data through 2026-11-20, same-hold
    comparator added): calluzzo_11_1_6m 7.58% / 0.55 / -26.24%,
    calluzzo_11_1_3m 7.88% / 0.55 / -30.90%, calluzzo_12_2_1m 8.16% /
    0.56 / -30.37%, calluzzo_12_2_6m 7.48% / 0.54 / -25.46% (all from
    2008-08-29; existing modes bit-identical to the pre-add run).
    Same-hold comparison (the paper's headline test): 11-1 at 6m beats
    12-2 at 6m by only +0.10pp gross on ETFs (7.58% vs 7.48%), vs
    +1.91pp net in the paper (12.63% vs 10.72%, filter 11-1 vs 12-2).
    The ordering now holds directionally but the magnitude does NOT
    reproduce: +0.10pp gross here vs +1.91pp net there, on top of the
    labeled universe/construction gap (ETFs, tercile, long-only, plain
    11-1 without the paper's t-1 reversal filter vs CRSP stocks,
    decile, long-short, filter 11-1) and gross-vs-net figures (the
    runner ignores res.fee — but at the 6-month hold both legs turn
    over at nearly the same rate in the paper, 323% vs 313%, so
    netting would barely move the +0.10pp gap). Recorded as a KNOWN
    DISCREPANCY, not a fix.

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
    """11-1 and 12-2 formation, long-hold momentum (Calluzzo, Moneta & Topaloglu 2026)."""

    def __init__(self, formation="11_1", hold_months=6, mode="calluzzo_11_1_6m"):
        self.formation = formation
        self.hold_months = int(hold_months)
        self.mode = mode
        tickers = dict(CALLUZZO_UNIVERSE)
        tickers["cash"] = "BIL"
        super().__init__(min_history_months=13, tickers=tickers)
        self.investable = list(CALLUZZO_UNIVERSE.values())

    @classmethod
    def from_registry(cls, mode="calluzzo_11_1_6m", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown Calluzzo mode: {mode}")
        cfg = MODE_REGISTRY[key]
        params = dict(cfg.get("params", {}))
        params.update(kwargs)
        return cls(mode=key, **params)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        """First month-end with enough history for the formation window.

        The 12-2 formation needs monthly returns t-12..t-2, i.e. 13 month-end
        prices; require 14 month-ends so the first decision date's signal is
        fully computable (no zero-filling through warmup).
        """
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        px = prices_daily[self.investable].dropna(how="all")
        month_ends = px.groupby(px.index.to_period("M")).tail(1).index
        need = 14
        if len(month_ends) < need:
            raise ValueError(f"Only {len(month_ends)} month-ends available; {need} required for the formation window.")
        return month_ends[need - 1]

    @staticmethod
    def _month_end_closes(px):
        # Last TRADING day of each month (AGENT_PROCEDURES 2.2), not calendar month-end.
        px = px[px.notna().any(axis=1)]
        return px.groupby(px.index.to_period("M")).tail(1)

    def _compute_monthly_weights(self, prices_daily):
        prices_m = self._month_end_closes(prices_daily[self.investable])
        rets = prices_m.pct_change()

        # Formation returns, evaluated at signal month-end t:
        #   11-1 = cumulative return over months t-11..t-1
        #   12-2 = cumulative return over months t-12..t-2
        # (product is over GROSS monthly returns; the original draft applied
        # np.prod to raw returns, which collapses to ~0 — fixed in #217.)
        gross = 1 + rets
        if self.formation == "11_1":
            form = gross.shift(1).rolling(11).apply(np.prod, raw=True) - 1
        elif self.formation == "12_2":
            form = gross.shift(2).rolling(11).apply(np.prod, raw=True) - 1
        else:
            raise ValueError(f"Unknown formation: {self.formation}")

        # Top tercile long-only (3 of 9 ETFs)
        ranks = form.rank(axis=1, ascending=False, pct=True)
        picks = ranks <= (1.0 / 3.0)

        # Overlapping portfolios: the sleeve formed at month-end i is held for
        # hold_months decision months (rows i..i+hold_months-1). No inner shift
        # — Convention A: B[i] takes effect the next trading day via the
        # runner's B.shift(1).
        n = len(prices_m)
        active = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        cols = active.columns
        for i in range(n):
            chosen = picks.columns[picks.iloc[i].to_numpy()].tolist()
            if not chosen:
                continue
            w = 1.0 / len(chosen)
            j = cols.get_indexer(chosen)
            i_end = min(i + self.hold_months, n)
            active.iloc[i:i_end, j] += w

        # Normalize each row to fully invested (equal across active sleeves)
        row_sums = active.sum(axis=1)
        B = active.div(row_sums.replace(0, np.nan), axis=0)

        # Sanity: every row with a signal must sum to 1 (no leverage, no cash)
        s = B.sum(axis=1)
        has_signal = s > 1e-12
        if has_signal.any() and not np.allclose(s.loc[has_signal].to_numpy(), 1.0, atol=1e-10):
            bad = s.loc[has_signal]
            bad = bad[~np.isclose(bad.to_numpy(), 1.0, atol=1e-10)]
            raise RuntimeError(f"Calluzzo monthly weights do not sum to 1.0. First bad date: {bad.index[0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: decision-date-aligned B, no inner shift)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Decision-date alignment: the weight decided at month-end t applies
        # to day t itself; the runner's B.shift(1) moves it to t+1.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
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
    "calluzzo_12_2_6m": {
        "algo": CalluzzoMomentumAlgo,
        "params": {"formation": "12_2", "hold_months": 6},
        "tickers": dict(CALLUZZO_UNIVERSE, cash="BIL"),
        "description": "Calluzzo et al. (2026) Table 1 horizon 6: classic 12-2 momentum formation, 6-month hold, top tercile long-only, overlapping sleeves — the paper's exact comparator for the 11-1 edge.",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CalluzzoMomentumAlgo": ["calluzzo_11_1_6m", "calluzzo_11_1_3m", "calluzzo_12_2_1m", "calluzzo_12_2_6m"]}
