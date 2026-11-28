#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Month-End Institutional Rebalancing Flow (SPY/TLT, flow-aligned).

SOURCE:
  - Paper/site: Concretum Group (Substack), "Can We Exploit Predictable
    Institutional Flows?" (2026-09-18), building on their earlier piece
    "How to Generate Alpha From Rebalancing Flows" and on
    Harvey, Mazzoleni & Melone (2025), SSRN 5122748.
  - URL: https://concretumgroup.substack.com/p/can-we-exploit-predictable-institutional
  - Saved: docs/literature/web/rebalflow-concretum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: LABELED RECONSTRUCTION (NOT "verified replication"). The
    exact positioning rule (drift-measurement window, hold length, sizing)
    is not published in the fetched text; only the economics are:
    60/40 rebalancing flows cluster around month-end, and positioning
    AHEAD of the expected flows (flow-aligned) earned a net-of-fee
    Sharpe of 1.33 and 10.6% CAGR from Nov 2002 through Aug 2026.
  - What we implemented: each month, at the close of the 6th-to-last
    trading day, measure month-to-date 60/40 drift as
    (SPY MTD return - TLT MTD return). If stocks drifted up, 60/40 funds
    are overweight equities and must SELL stocks / BUY bonds at month-end,
    so we go flow-aligned: SHORT SPY / LONG TLT (-0.5/+0.5, dollar
    neutral). If bonds drifted up, the mirror (LONG SPY / SHORT TLT).
    Hold over the last 5 trading days of the month, exit at month-end.
    Daily signals, next-day execution.
  - Our deviations: the 5-day hold window, the 6th-to-last-day decision
    date, binary (not drift-scaled) sizing, and the SPY/TLT 60/40 proxy
    are OUR documented defaults; the article's refinement details are
    unpublished. Costs are reported separately (gross weights), not
    baked in -- the article's 1.33 Sharpe is NET of fees.
  - Validation: OURS (gross, 2002-08-23 -> 2026-10-14, daily) = 0.82% CAGR
    / 0.13 Sharpe / -15.02% MaxDD, 291 month-end bets, 59% hit rate,
    24% exposure. The flow DIRECTION validates (59% hit rate over 291
    bets, p ~ 0.001 vs coin flip), but the headline claim -- 1.33 net
    Sharpe / 10.6% CAGR -- does NOT replicate with the disclosed
    construction. Sensitivity scan (documented Oct 14 2026): 3-day hold,
    |drift|>2% gate, drift-scaled sizing, holding into M+2, 7/10-day
    windows -- best Sharpe 0.24 (drift-scaled), none above 0.25. The
    gap is almost certainly the article's undisclosed "smart
    refinement" (possibly leverage, a wider ETF set, or a different
    construction). Kept as a labeled reconstruction with a DOCUMENTED
    NEGATIVE validation; do not present as matching the article.

ALGORITHM INTUITION:
  This is a flow bet, not a price bet. Trillions sit in fixed-mix
  mandates (60/40 pensions, target-date funds, sovereign funds) that
  rebalance toward target weights on a calendar -- mostly month-end.
  When stocks beat bonds intra-month, those funds arrive at month-end
  overweight equities and must mechanically sell stocks and buy bonds,
  pressing stock prices down and bond prices up for a few days. The
  direction AND timing of that pressure are predictable from the
  month-to-date drift, so you can stand in front of the train instead
  of being run over by it: take the flow's side before month-end, let
  the rebalancing pressure carry prices your way, unwind after.

WHEN IT WORKS:
  Months with a clear intra-month drift (one leg up 3%+ vs the other) --
  the rebalance ticket is large and the pressure is real. Calm,
  well-functioning markets where institutional calendars actually bind
  (most of 2003-2019, 2023-2025). The edge is structural, not cyclical.

WHEN IT DOESN'T:
  Crisis months where flows invert or swamp the calendar (Mar 2020:
  everyone sold everything; Sep-Oct 2008). Months with no drift --
  the signal is noise and you churn for nothing. If rebalancing
  migrates to daily/continuous (some target-date funds already do),
  the month-end clustering -- and the edge -- decays.

PAPER-UNIQUE ITEMS:
  - The edge is the CALENDAR, not momentum: the trade is always
    contrarian to the month-to-date drift (betting the rebalancers push
    prices back), held only over the last 5 trading days.
  - Article's refined variant: Sharpe 1.33 net of fees, 10.6% CAGR,
    Nov 2002 - Aug 2026, "average exposure and risk in line with the
    original implementation" (details unpublished).
  - Harvey, Mazzoleni & Melone (2025), SSRN 5122748, is the academic
    anchor for the flow-clustering fact.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 COVID crash (expected, inferred).
    Cause: flow inversion in a liquidity crisis.
    Mechanism: stocks crashed MTD, so the rule went LONG stocks / SHORT
    bonds into month-end -- exactly when forced selling and the dash
    for cash crushed both legs (bonds sold off too). The calendar
    assumption (orderly rebalancing) broke.
    Recovery: weeks, once markets normalized and the calendar reasserted.
    Lesson: flow strategies assume plumbing works; in a plumbing
    crisis, stand aside -- a crisis filter would help.
  - Episode: months with ~zero drift (recurring, observed pattern).
    Cause: no signal.
    Mechanism: the rule still takes a small-noise position and pays
    spread/costs for ~zero expected edge.
    Lesson: a minimum-drift gate (we do NOT impose one; documented)
    would cut churn but adds a parameter.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row strategy_rebalflow.py)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run python3 strategy_rebalflow.py (prints
    CAGR/Sharpe/MaxDD, hit rate, avg drift captured)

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

import os
import sys

import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


_px_cache = {}

# Per-algorithm ticker roles: the 60/40 legs, set once here.
REBALFLOW_MODE_REGISTRY = {
    "rebalflow_base": {"label": "Month-End Rebalancing Flow (base)", "tickers": {"equity": "SPY", "bond": "TLT"}},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RebalFlow": ["rebalflow_base"]}

HOLD_DAYS = 5  # trading days held: the last 5 of each month
DECISION_LAG = 6  # decide at the close of the 6th-to-last trading day


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", "SPY", "TLT"])
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index()
    _px_cache["px"] = px
    return px


class RebalFlow(Algo):
    """Flow-aligned month-end 60/40 rebalancing trade on SPY/TLT."""

    def __init__(
        self,
        tickers=None,
        hold_days=HOLD_DAYS,
        decision_lag=DECISION_LAG,
        name="RebalFlow",
        mode="rebalflow_base",
        **kwargs,
    ):
        super().__init__(min_history_days=40, **kwargs)
        self.config = {"tickers": dict(tickers or REBALFLOW_MODE_REGISTRY["rebalflow_base"]["tickers"])}
        self.equity = self.config["tickers"]["equity"]
        self.bond = self.config["tickers"]["bond"]
        self.hold_days = int(hold_days)
        self.decision_lag = int(decision_lag)
        self.mode = mode
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "RebalFlow":
        key = mode.lower()
        if key not in REBALFLOW_MODE_REGISTRY:
            raise ValueError(f"Unknown RebalFlow registry mode: {mode}")
        cfg = REBALFLOW_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, mode=key, **cfg, **kwargs)

    def required_tickers(self):
        return [self.equity, self.bond]

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        px = _load_prices() if S is None else S
        px = px.sort_index()
        # trading-days-only: keep days with real quotes on both legs
        px = px[px[self.equity].notna() & px[self.bond].notna()]
        eq, bd = self.equity, self.bond

        cols = [eq, bd]
        W = pd.DataFrame(0.0, index=px.index, columns=cols)

        months = px.index.to_period("M").unique()
        first_sig = None
        n_bets, hits = 0, 0
        for m in months:
            mdays = px.index[px.index.to_period("M") == m]
            if len(mdays) < self.decision_lag:
                continue
            # decision at the close of the 6th-to-last trading day
            d = mdays[-self.decision_lag]
            _prior = px.index[px.index < mdays[0]]
            if len(_prior) == 0:
                continue  # #29: first month has no prior month-end; skip it
            prev_me = _prior[-1]
            # month-to-date drift through the decision close (PIT: closes
            # through d only)
            r_eq = px[eq].loc[d] / px[eq].loc[prev_me] - 1.0
            r_bd = px[bd].loc[d] / px[bd].loc[prev_me] - 1.0
            drift = r_eq - r_bd
            if first_sig is None:
                first_sig = d
            # flow-aligned: rebalancers must fade the drift at month-end,
            # so we take the flow's side BEFORE they trade.
            if drift > 0:
                pos = {eq: -0.5, bd: +0.5}  # sell stocks / buy bonds coming
            elif drift < 0:
                pos = {eq: +0.5, bd: -0.5}  # buy stocks / sell bonds coming
            else:
                continue
            n_bets += 1
            # hold over the last `hold_days` trading days of the month.
            # Convention A: B holds DECISION-date weights; the runner's
            # B.shift(1) earns them on the next day. Record on
            # mdays[-6..-2] so the realized window is mdays[-5..-1].
            for hd in mdays[-self.decision_lag : -1]:
                W.loc[hd, eq] = pos[eq]
                W.loc[hd, bd] = pos[bd]
            # hit: did the month-end window move with the flow?
            r5_eq = px[eq].loc[mdays[-1]] / px[eq].loc[d] - 1.0
            r5_bd = px[bd].loc[mdays[-1]] / px[bd].loc[d] - 1.0
            pnl5 = pos[eq] * 2 * r5_eq + pos[bd] * 2 * r5_bd  # 2x = per-unit
            if pnl5 > 0:
                hits += 1

        W = W.loc[first_sig:]
        # B holds DECISION-date weights; runner's shift(1) executes next day.
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0).loc[first_sig:]
        B = W

        res = AlgoResult(X_d, B, initial_wealth=1.0)
        res.mode = self.mode
        res.n_bets = n_bets
        res.hit_rate = hits / n_bets if n_bets else float("nan")
        res.exposure = float((W.abs().sum(axis=1) > 1e-12).mean())
        return res


__all__ = ["RebalFlow", "REBALFLOW_MODE_REGISTRY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("MONTH-END REBALANCING FLOW (labeled reconstruction of Concretum")
    print("Sep 2026 / Harvey, Mazzoleni & Melone 2025: flow-aligned SPY/TLT,")
    print("last 5 trading days of month, dollar-neutral)")
    print("Article claim: Sharpe 1.33 net of fees, 10.6% CAGR (Nov 2002-Aug 2026)")
    print("=" * 72)
    for mode in REBALFLOW_MODE_REGISTRY:
        algo = RebalFlow.from_registry(mode)
        res = algo.run()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode}: [{eq.index[0].date()} -> {eq.index[-1].date()}] "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  bets {res.n_bets}  "
            f"hit {res.hit_rate:.0%}  exposure {res.exposure:.1%}"
        )


if __name__ == "__main__":
    for _smoke_mode in REBALFLOW_MODE_REGISTRY:
        _smoke_algo = RebalFlow.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    main()
