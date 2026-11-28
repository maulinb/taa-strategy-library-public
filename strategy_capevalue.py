#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Faber (2012), "Global Value: Building Trading Models with the 10-Year CAPE" (Cambria; basis for GVAL ETF)
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2129474
  - Status: labeled reconstruction
  - What we implemented: Annual: rank 10 country ETFs by 10y price reversal (CAPE proxy), hold cheapest quartile equal-weight.
  - Our deviations: No historical country-level CAPE feed — "cheap" = worst trailing 10y price performer, NOT true CAPE (price/10y avg real earnings). Labeled approximation A1.
  - 2026-10-12 audit fix: the December signal's own month-end row now carries the new weight (full-row replace) so the rotation takes effect the next trading day and is held Jan-Dec. Previously only the next year's month-end rows were written, which combined with the daily shift(1) delayed every rotation to Feb 1 (stale January). Performance: 7.85%/0.40/-44.54% -> 7.61%/0.39/-44.54% (2014->2026-10-09); start moved 2014-02-03 -> 2014-01-02.
  - 2026-10-13 audit fix: removed the extra in-code .shift(1), which had
    stacked with the runner's B.shift(1) into a two-day stale signal
    (rotation took effect 2 trading days after the December close instead
    of 1). Post-fix: 7.59%/-44.54% (2014-01-02->2026-10-13, runner-style).
  - Validation: Paper: CAPE<10x countries averaged 12.3% real CAGR over next 10y; ours is 10y-reversal value, not CAPE

Created on Sat Oct 10 2026

FABER CAPE COUNTRY VALUE
-------------------------
Faber (2012), "Global Value: Building Trading Models with the 10-Year
CAPE" (Cambria; basis for the GVAL ETF launched 2014).

PAPER RULES:
  - Each year, rank ~30-40 country markets by 10-year CAPE.
  - Buy the cheapest quartile/third.
  - Paper: countries with CAPE < 10x averaged 12.3% REAL CAGR over the
    next 10 years; CAPE < 15x averaged ~24% 1-year return.

IMPLEMENTATION HERE:
  - Annual rebalance at December month-end; hold for the next year.
  - Universe: 10 liquid iShares country ETFs.
  - CAPE PROXY (LABELED APPROXIMATION, see A1): we have no historical
    country-level CAPE feed, so "cheap" = worst trailing 10-year price
    performer (10y reversal). This is NOT true CAPE (price / 10y avg real
    earnings). Results must be read as "10y-reversal value," not CAPE.
  - Hold cheapest quartile equal-weight.

MODES:
  cape_quartile — cheapest quartile (n//4) by 10y reversal, annual EW

SIGNALS: year-end closes; positions applied to the NEXT year
(no lookahead).

ASSUMPTIONS (flagged):
  - A1: 10y price reversal STANDS IN for 10y CAPE. True CAPE needs
    10y average real earnings per country — unavailable. The proxy
    captures "beaten-down markets" but misses earnings-driven
    cheapness (e.g., a market flat for 10y on strong earnings looks
    fairly valued by CAPE but neutral by our proxy).
  - A2: window starts ~2013 (EEM inception 2003 + 10y lookback), so the
    backtest covers barely one independent 10y holding period. The
    paper's 12.3% figure is a 10y-forward average across many
    country-years; ours cannot replicate that statistic — reported
    CAGR is buy-and-hold of the rotating quartile, not forward-10y.
  - A3: 10 ETFs, not the paper's 30-40 countries.

ALGORITHM INTUITION:
  Bets that valuation is destiny over multi-year horizons: buy when cheap (high earnings yield / low CAPE), reduce when expensive. Mean reversion of valuations is one of the most documented effects in finance, but it operates on 5-10 year cycles.

WHEN IT WORKS:
  Major valuation extremes — buying after crashes (2009, 2020) when CAPE is low, reducing into bubbles (1999-2000). Adds value as a contrarian anchor over full cycles. Best as a slow strategic tilt, not a tactical timer.

WHEN IT DOESN'T:
  Extended momentum-driven markets where 'expensive gets more expensive' — valuation timing underperformed through most of 2013-2021 as CAPE stayed elevated. Can sit underweight equities for years waiting for mean reversion that keeps not coming. Does not protect against fast crashes (valuation changes slowly).

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 1998-2000: multi-year underperformance, -20% to -40% relative
    Cause: regime change (bubble: expensive kept getting more expensive)
    Mechanism: Valuation signals reduce equity exposure as CAPE rises, but momentum-driven bubbles can persist for years. The strategy sits underweight through the strongest rally phase.
    Recovery: Vindicated eventually (2000-2002), but the tracking-error pain lasts years.
    Lesson: Valuation timing requires multi-year patience. Turn OFF if you cannot tolerate 3+ years of underperformance — the signal is right on 10-year horizons, wrong on 2-year ones.
    [well-documented; CAPE timing 1998-2000]
  - Episode: Fast crashes (1987, 2020 Mar): no protection
    Cause: flash crash
    Mechanism: Valuation changes slowly — CAPE barely moves in a 30% monthly crash. The strategy stays fully invested through the event.
    Recovery: N/A — no defensive action taken.
    Lesson: Valuation is not a crash hedge. Pair with a faster signal if drawdown protection is needed.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/cape_monthly.csv (CAPE source data)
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
    "yahoo": ["EEM", "EWA", "EWC", "EWG", "EWI", "EWJ", "EWL", "EWP", "EWS", "EWU"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# CAPE VALUE MODE REGISTRY
# ============================================================
CAPE_MODE_REGISTRY = {
    "cape_quartile": {
        "label": "Faber CAPE country value (cheapest quartile, annual; 10y-reversal proxy for CAPE)",
        "citation": (
            "Faber (2012), Cambria: rank countries by 10y CAPE yearly, "
            "buy cheapest quartile. CAPE<10 averaged 12.3% real CAGR "
            "over next 10y. HERE: 10y price reversal proxies CAPE "
            "(labeled approximation)."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CapeCountryValue": ["cape_quartile"]}

CAPE_UNIVERSE = ["EWA", "EWG", "EWJ", "EEM", "EWC", "EWS", "EWU", "EWP", "EWI", "EWL"]


# ============================================================
# FABER CAPE COUNTRY VALUE
# ============================================================
class CapeCountryValue(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CapeCountryValue":
        key = mode.lower()
        if key not in CAPE_MODE_REGISTRY:
            raise ValueError(f"Unknown CAPE registry mode: {mode}")
        return CapeCountryValue(
            funds=kwargs.pop("funds", list(CAPE_UNIVERSE)),
            mode=key,
            **kwargs,
        )

    def __init__(self, funds, mode="cape_quartile", **kwargs):
        super().__init__(min_history_months=121, **kwargs)  # 10y + 1m
        self.funds = list(funds)
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self.top_n = max(2, len(self.funds) // 4)  # cheapest quartile

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = 121
        valid = []
        for a in self.funds:
            s = prices_m[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a}: only {len(s)} months, need {need}")
            valid.append(s.index[need - 1])
        return max(valid)

    # --------------------------------------------------------
    # ANNUAL WEIGHTS (December month-end -> next year)
    # --------------------------------------------------------
    def _compute_annual_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        # CAPE proxy: 10y trailing return; cheapest = lowest return
        ret10y = prices_m.pct_change(120)

        # December month-ends only
        dec_dates = [d for d in prices_m.index if d.month == 12]

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in dec_dates:
            row10 = ret10y.loc[date].dropna()
            if len(row10) < len(self.funds):
                continue  # warmup: need full cross-section
            ranked = row10.sort_values(ascending=True)  # cheapest first
            picks = ranked.index[: self.top_n]
            w = 1.0 / len(picks)
            # The December month-end signal takes effect the next trading
            # day (via the runner's B.shift(1)) and is held through the next
            # calendar year. (Oct 12 2026 audit fix: the signal date's own
            # row must carry the new weight — previously only the next
            # year's month-end rows were written, which combined with the
            # shift delayed the rotation to Feb 1, leaving a stale
            # January every year. Oct 13 2026: removed the extra in-code
            # .shift(1), which had stacked with the runner's shift into a
            # two-day stale signal.)
            row = pd.Series(0.0, index=self.investable)
            row[picks] = w
            B.loc[date] = row.values  # signal date: full-row replace
            yr = date.year + 1
            # next year's Jan-Nov (its December is a signal date handled
            # by its own iteration); these months are written exactly once
            mask = (B.index.year == yr) & (B.index.month != 12)
            for p in picks:
                B.loc[mask, p] = w

        sums = B.sum(axis=1)
        active = sums > 1e-12
        if active.any() and not np.isclose(sums.loc[active].values, 1.0, atol=1e-10).all():
            raise RuntimeError("CAPE annual weights do not sum to 1.0")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        annual_weights = self._compute_annual_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = annual_weights.index.union(px.index).sort_values()
        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t
        # (the December signal's own month-end row carries the new weight, so
        # the rotation takes effect the next trading day via the runner's
        # B.shift(1)). The old extra .shift(1) here stacked with the runner's
        # shift and delayed every rotation by one more trading day.
        B_d = annual_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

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

    print(
        "Paper: CAPE<10 countries averaged 12.3% REAL CAGR over next "
        "10y. Ours: 10y-reversal proxy, rotating quartile buy-and-hold."
    )
    for mode in CAPE_MODE_REGISTRY:
        algo = CapeCountryValue.from_registry(mode)
        prices = yf.download(CAPE_UNIVERSE, start="1995-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first:]
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"{mode}: {eq.index[0].date()}->{eq.index[-1].date()} | "
            f"CAGR {s['CAGR']:.2%} | Sharpe {s['Sharpe']:.2f} | "
            f"MaxDD {s['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
