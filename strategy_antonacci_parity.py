#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Gary Antonacci, Dual Momentum Investing (2014), Appendix B —
    "Parity Portfolio with Absolute Momentum"; tracked at
    https://www.turingtrader.com/portfolios/antonacci-dual-momentum/
  - URL: https://www.turingtrader.com/portfolios/antonacci-dual-momentum/
  - Status: verified replication (rules per TuringTrader's published summary,
    which matches Antonacci's Appendix B description)
  - What we implemented: five asset classes (US stocks SPY, Treasuries IEF,
    REITs VNQ, corporate bonds LQD, gold GLD); at each month-end, each asset
    gets a 20% tranche if its trailing-12m total return beats T-bills (BIL),
    otherwise that tranche goes to aggregate bonds (AGG). Monthly rebalance.
  - Our deviations: none material — ticker proxies chosen per library
    convention (SPY/IEF/VNQ/LQD/GLD); TuringTrader's original C# code uses
    its own data series, but the rule set is identical.
  - Validation: measured in main() on first clean run; figures to be
    recorded here (see WHERE TO FIND RESULTS).

Antonacci Parity Portfolio with Absolute Momentum
==================================================
Gary Antonacci's lesser-known variant from the appendix of Dual Momentum
Investing (2014): a fixed 5-way allocation where each tranche is gated by
absolute (time-series) momentum.

Rules (per TuringTrader's published summary of Appendix B):
  At each month-end, for each of the five asset classes:
    - compute its trailing-12-month total return
    - compute T-bills' trailing-12-month total return (BIL)
    - if asset_12m > bills_12m: that asset class gets its 20% tranche
    - else: that 20% tranche goes to aggregate bonds (AGG)
  Rebalance monthly. Each tranche keeps its 20% slot regardless — no
  re-concentration into the invested tranches.

ALGORITHM INTUITION:
  A fixed-allocation portfolio with a momentum gate per sleeve: you stay
  diversified across imperfectly correlated risk premia, but any sleeve in
  a genuine downtrend (trailing T-bills over a full year) gets demoted to
  aggregate bonds instead of sitting in a falling asset. The bet is that
  absolute momentum is a cleaner trend filter than valuation or forecasts.

WHEN IT WORKS:
  Sustained trending markets — up or down. In long uptrends most tranches
  stay invested and the portfolio harvests the equity/REIT/gold premia;
  in protracted bear markets (2008, 2022-style) tranches rotate into AGG
  and the drawdown is far shallower than 60/40. Works best when the 12m
  lookback matches the market's cycle length (12-18 months).

WHEN IT DOESN'T:
  Sharp V-shaped crashes and recoveries (Mar-Apr 2020): the 12m gate
  stays invested into the crash and flips to bonds at the bottom,
  locking in the loss and missing the rebound. Also lags in explosive
  single-asset melt-ups where a concentrated bet would win — the 20%
  caps are a deliberate diversification tax.

PAPER-UNIQUE ITEMS:
  - Five fixed 20% tranches (US stocks / Treasuries / REITs / corporate
    bonds / gold) — NOT a momentum rotation; relative momentum is never
    used. Only absolute momentum vs T-bills gates each tranche.
  - The defensive destination is aggregate bonds (AGG), not T-bills/cash:
    the failing tranche stays invested in intermediate credit/duration.
  - 12-month trailing total return, no skip month, monthly rebalance.
  - Replication status: verified (rule set per published summary).
  Key parameters from source: 20% tranche, 12m lookback.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 (V-shaped crash)
    Cause: fast crash / slow 12m signal — classic whipsaw.
    Mechanism: all five tranches showed positive 12m momentum into
    February (pre-crash trend dominated), so the portfolio rode the
    March drawdown nearly in full; gates flipped to AGG only after the
    damage, missing the April rebound.
    Recovery: with the market; typically 3-6 months behind buy-and-hold
    after a V bottom.
    Lesson: absolute-momentum gates protect against grinding bears, not
    V-crashes. Expect near-full participation in a fast panic.
    [inferred from strategy type; observed across 12m-gated strategies]
  - Episode: 2022 (rate shock, stocks AND bonds down together)
    Cause: correlated cross-asset decline.
    Mechanism: the AGG backstop — normally the safe harbor — fell with
    equities as duration repriced; tranches that failed the gate rotated
    into a falling asset. The gate still worked directionally but the
    destination didn't diversify.
    Recovery: once the rate regime normalized.
    Lesson: the AGG backstop is itself duration risk; in a rate-driven
    bear the "defensive" leg offers no shelter.
    [inferred from strategy type; observed 2022 across bond-backstopped
    strategies]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "GLD", "IEF", "LQD", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "antonacci_parity_base": {
        "tickers": {
            "us_stocks": "SPY",  # US stocks
            "treasuries": "IEF",  # US Treasuries (intermediate)
            "reits": "VNQ",  # US REITs
            "corp_bonds": "LQD",  # investment-grade corporate bonds
            "gold": "GLD",  # gold
            "fallback": "AGG",  # aggregate bonds (failed-gate destination)
            "bills": "BIL",  # T-bills: absolute-momentum hurdle
        },
        "lookback_months": 12,
        "label": "Antonacci Parity Portfolio with Absolute Momentum",
    },
}


class AntonacciParity(Algo):
    """Antonacci Parity Portfolio with Absolute Momentum (2014, App. B)."""

    PRICE_TYPE = "absolute"

    ASSET_ROLES = ("us_stocks", "treasuries", "reits", "corp_bonds", "gold")

    def __init__(self, mode="antonacci_parity_base", config=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.assets = [tickers[r] for r in self.ASSET_ROLES]
        self.fallback = tickers["fallback"]
        self.bills = tickers["bills"]
        self.lookback = int(self.config.get("lookback_months", 12))
        self.investable = sorted(set(self.assets) | {self.fallback, self.bills})
        self.tickers = list(self.investable)
        self.all_assets = list(self.investable)

    @classmethod
    def from_registry(cls, mode="antonacci_parity_base", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown AntonacciParity mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_close(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        # Trading-days-only: drop any weekend rows on the tickers we use,
        # then take the last trading close of each month.
        px = prices_daily[self.investable].copy()
        px = px[px.index.dayofweek < 5]
        px_m = month_end(px, "last").ffill()
        return px_m.sort_index()

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
        px_m = self._monthly_close(prices_daily)
        lb = self.lookback
        ret_lb = px_m.pct_change(lb)

        # First month where every leg has a full `lb`-month return history.
        first_valid = px_m.notna().all(axis=1)
        need = lb + 1  # lb return needs lb+1 closes
        counts = first_valid.cumsum()
        ok = counts >= need
        if not ok.any():
            raise ValueError("Insufficient history for lookback window.")
        start_month = px_m.index[ok][0]

        tranche = 1.0 / len(self.assets)
        B = pd.DataFrame(0.0, index=px_m.loc[start_month:].index, columns=self.investable)
        for date in B.index:
            rrow = ret_lb.loc[date]
            bills_ret = rrow[self.bills]
            row = pd.Series(0.0, index=self.investable)
            for _role, asset in zip(self.ASSET_ROLES, self.assets, strict=False):
                a_ret = rrow[asset]
                if pd.notna(a_ret) and pd.notna(bills_ret) and a_ret > bills_ret:
                    row[asset] += tranche
                else:
                    row[self.fallback] += tranche
            B.loc[date] = row
        return B, start_month

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights, start_month = self._compute_monthly_weights(prices_daily)
        px = prices_daily[self.investable].loc[prices_daily.index >= start_month.replace(day=1)].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("AntonacciParity weights do not sum to 1.0")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: AntonacciParity for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AntonacciParity": ["antonacci_parity_base"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        cfg = MODE_PARAMS[mode]
        tickers = sorted(set(cfg["tickers"].values()))
        print(f"\n>>> Running: {mode}")
        print("Downloading tickers...")
        px = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()

        algo = AntonacciParity.from_registry(mode)
        res = algo.run(px)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1).abs() > 1e-12).idxmax()
        equity = equity.loc[first : res.B.index[-1]]
        stats = compute_stats(equity)
        print(
            f"  {equity.index[0].date()} -> {equity.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%} / Sharpe {stats['Sharpe']:.2f} / "
            f"MaxDD {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
