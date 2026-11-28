#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Daniel & Moskowitz (2016), "Momentum Crashes," Journal of Financial Economics
  - URL: https://doi.org/10.1016/j.jfineco.2016.06.002
  - Status: labeled reconstruction
  - What we implemented: Long-only derivation of the crash-rebound logic: re-enter after momentum crashes per Daniel-Moskowitz dynamics.
  - Our deviations: Paper studies long-short momentum crashes; ours is a long-only timing derivation.
  - Validation: not yet validated vs paper figures

DANIEL-MOSKOWITZ CRASH REBOUND — long-only derivation (Daniel & Moskowitz 2016, JFE)
-------------------------------------------------------------------------------------
A market-BOTTOM / re-entry strategy derived from the momentum-crash
mechanism. Daniel & Moskowitz show that 14 of the 15 worst momentum months
occurred when the past-2-year market return was negative and the
contemporaneous return positive — crashes happen during sharp rebounds off
bottoms, and past LOSERS have enormous up-market betas after long declines.

Our long-only derivation (labelled as such — the paper is long-short):
  Monthly. When SPY is >15% below its trailing 252-day high AND trailing
  63-day volatility is above its 252-day median (crash regime), hold the
  past LOSERS (worst 12-1 performers among SPY/QQQ/EFA/EEM) equal-weight
  for 6 months. Otherwise BIL.

CITATIONS:
  - Daniel, K. & Moskowitz, T. (2016), "Momentum Crashes," Journal of
    Financial Economics 122(2): dynamic momentum ~doubles alpha/Sharpe vs
    static; the loser-rebound mechanism is the tradable bottom signal.

ASSUMPTIONS (flagged):
  - A1: the long-only loser rotation is OUR derivation of their mechanism,
    not their packaged strategy (theirs is long-short with dynamic scaling).
  - A2: crash regime = SPY drawdown >15% from 252d high AND 63d vol above
    its 252d median — our thresholds.
  - A3: loser universe = SPY/QQQ/EFA/EEM (liquid ETF proxies for the
    cross-section); 12-1 momentum skips the most recent month.
  - A4: 6-month hold, then re-evaluate; month-end signals apply next month.

ALGORITHM INTUITION:
  A long-only derivation of Daniel & Moskowitz's momentum-crash finding: momentum crashes happen on sharp market rebounds, when past losers — the names momentum is short — have huge up-market betas off the bottom. When SPY is >15% below its 252-day high with elevated vol (crash regime), hold the 12-1 losers for 6 months to ride the rebound; otherwise sit in cash.

WHEN IT WORKS:
  Sharp crash-and-rebound episodes (2009, late 2020): the gate triggers in the drawdown and the loser basket captures the violent snapback that crushes conventional momentum.

WHEN IT DOESN'T:
  Slow grinding bears with no V-recovery (2022): the gate triggers, losers keep losing, and the 6-month hold bleeds. False triggers where a 15% dip with vol is just a correction, not a crash — the loser basket then underperforms badly.

PAPER-UNIQUE ITEMS:
  Labeled reconstruction (A1–A4): long-only loser rotation is our
  derivation of Daniel & Moskowitz's long-short crash mechanism; crash
  regime = SPY drawdown >15% from trailing 252-day (≈12m) high AND 63d
  vol above its 252d median — our thresholds; loser universe =
  SPY/QQQ/EFA/EEM 12-1; 6-month hold then re-evaluate. 2026-10-12 fixes:
  rolling high was 24 months (now 12, per spec); hold was 7 monthly
  weights (now exactly 6). Before -> after on 2008-07-29->2026-10-12,
  yfinance: 4.50%/0.31/-47.85% (5 crash entries, 18.9% market exposure)
  -> 2.82%/0.20/-45.20% (4 entries, 13.3% exposure). The 24m high
  triggered more often (higher peak = deeper measured drawdowns); the
  corrected 12m spec is quieter. Labeled reconstruction, not yet
  validated vs paper figures.

DRAWDOWN ANATOMY:
  - needs review: no strategy-specific drawdown episodes measured yet.
    (A prior draft pasted an unrelated breadth-strategy episode here —
    removed 2026-10-12.)

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none yet — see paper map and full library run
    (validation vs paper figures not yet done; status: labeled
    reconstruction)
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "EEM", "EFA", "QQQ", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

DD_TRIGGER = 0.15
HOLD_MONTHS = 6


# ============================================================
# MODE REGISTRY
# ============================================================
DMREBOUND_MODE_REGISTRY = {
    "dm_rebound": {
        "label": "Daniel-Moskowitz crash rebound (losers after crashes)",
        "tickers": {
            "canary": "SPY",  # crash trigger: drawdown + vol measured here
            "cash": "BIL",  # parked when no crash regime
        },
        "universe": ["SPY", "QQQ", "EFA", "EEM"],
        "citation": (
            "Daniel & Moskowitz (2016, JFE): momentum crashes occur on "
            "sharp rebounds; past losers have huge up-market betas off "
            "bottoms. Long-only derivation: hold 12-1 losers for 6m when "
            "SPY >15% below 252d high with elevated vol."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMRebound": ["dm_rebound"]}


# ============================================================
# DM CRASH REBOUND
# ============================================================
class DMRebound(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMRebound":
        key = mode.lower()
        if key not in DMREBOUND_MODE_REGISTRY:
            raise ValueError(f"Unknown DMRebound registry mode: {mode}")
        cfg = DMREBOUND_MODE_REGISTRY[key].copy()
        return DMRebound(
            universe=kwargs.pop("universe", cfg["universe"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, universe, mode="dm_rebound", config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.config = config if config is not None else {}
        self.universe = list(universe)
        self.cash = self.config["tickers"]["cash"]
        self.canary = self.config["tickers"]["canary"]
        self.mode = mode
        self.funds = self.universe + [self.cash]
        self.investable = sorted(set(self.funds))

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        spy = prices_m[self.canary]
        # Trailing 252-trading-day (≈12 calendar month) rolling high.
        # (Was rolling(252 // 21 + 12) = 24 months — double the documented
        # 252-day window; fixed 2026-10-12 to match the spec.)
        roll_high = spy.rolling(12, min_periods=12).max()
        dd = spy / roll_high - 1.0

        # trailing vol: 63d vol vs 252d median (on daily, resampled to month)
        dret = px[self.canary].pct_change()
        vol63 = dret.rolling(63).std() * np.sqrt(252)
        vol_med = vol63.rolling(252).median()
        vol63_m = vol63.dropna(how="all").groupby(vol63.dropna(how="all").index.to_period("M")).tail(1)
        vol_med_m = vol_med.dropna(how="all").groupby(vol_med.dropna(how="all").index.to_period("M")).tail(1)
        crash = (dd < -DD_TRIGGER) & (
            vol63_m.reindex(prices_m.index).ffill() > vol_med_m.reindex(prices_m.index).ffill()
        )

        # 12-1 momentum ranks (12m return ending one month ago)
        px_lag = prices_m[self.universe].shift(1)
        mom12_1 = px_lag.pct_change(11)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        hold_until = None
        current_losers = []
        for date in prices_m.index:
            if hold_until is not None and date <= hold_until:
                for t in current_losers:
                    B.loc[date, t] = 1.0 / len(current_losers)
                continue
            hold_until = None
            if bool(crash.loc[date]) and not mom12_1.loc[date].isna().all():
                ranked = mom12_1.loc[date].dropna().sort_values()
                current_losers = list(ranked.index[:2])  # two worst
                for t in current_losers:
                    B.loc[date, t] = 1.0 / len(current_losers)
                hold_until = date + pd.DateOffset(months=HOLD_MONTHS - 1)
                # -1: `date <= hold_until` is inclusive, so the trigger
                # month plus HOLD_MONTHS-1 more months = exactly 6 monthly
                # weights. (Was months=HOLD_MONTHS, which held 7 monthly
                # weights — off by one; fixed 2026-10-12.)
            else:
                B.loc[date, self.cash] = 1.0
                current_losers = []

        # validate sums
        sums = B.sum(axis=1)
        bad = (sums > 1e-12) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"DM rebound weights bad at {B.index[bad][0]}")
        return B

    def compute_valid_start_date(self, prices_daily):
        px = prices_daily[self.funds].dropna()
        return px.index[14 * 21]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        Bm = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        B_d = B_d.reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in DMREBOUND_MODE_REGISTRY:
        algo = DMRebound.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        in_mkt = res.B[algo.universe].sum(axis=1) > 0.5
        entries = in_mkt & ~in_mkt.shift(1).fillna(False)
        print(f"Crash-regime entries: {entries.sum()}")

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Mkt exposure: {in_mkt.mean():.1%}"
        )


if __name__ == "__main__":
    main()
