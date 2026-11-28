#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
O'SHAUGHNESSY TRENDING VALUE — VALUE COMPOSITE + 6-MONTH MOMENTUM.
==================================================================
Two-factor stock screen from James O'Shaughnessy's "What Works on Wall
Street" (4th ed.): buy the cheapest decile by Value Composite Two, then
own the 25 (or 50) with the strongest six-month price momentum.

    Value Composite Two (4th ed.) = average rank of:
        P/E  = mcap / TTM netIncome          (require > 0)
        P/B  = mcap / totalStockholdersEquity (require > 0)
        P/S  = mcap / TTM revenue            (require > 0)
        EV/EBITDA (require TTM ebitda > 0, EV > 0)
        P/CF = mcap / TTM operatingCashFlow  (require > 0)
    All inputs point-in-time (acceptedDate <= T); mcap = PIT shares x
    close(T). Lower multiple = cheaper = better rank.
    Momentum = close(T-1m) / close(T-7m) - 1 (six-month price appreciation
    with a one-month skip, the standard momentum convention).

At each month-end T: PIT S&P 500 members (mcap >= $200M floor, nominal —
non-binding in this universe) with all five ratios valid are ranked by
composite; the cheapest 10% form the value pool; the top 25 (tv_25) or 50
(tv_50) by 6-month momentum are bought equal-weight. Monthly rebalance,
next-open execution, 2bps half-turnover cost.

SURVIVORSHIP BIAS WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the price
  panel (data/sp500_ohlcv.parquet) only covers 672 of 1177 ever-members.
  Delisted tickers are mostly missing from FMP history. Measured impact on
  the sibling stock-picker family: momentum-only 24.26% CAGR on current
  constituents -> 13.74% on ever-members (-10.5pp). Treat CAGRs below as
  UPPER BOUNDS.

SOURCE:
  - Book: O'Shaughnessy, J.P. (2012), "What Works on Wall Street: The
    Classic Guide to the Best-Performing Investment Strategies of All
    Time", 4th ed. (McGraw-Hill), Ch. 27 (Trending Value).
  - Also: AAII Journal, Oct 2013 (revised composite: dropped P/B,
    substituted FCF/EV for P/CF — we implement the BOOK's 4th-ed
    composite, not the AAII revision; documented below).
  - Status: labeled reconstruction (book rules are prose with Compustat/
    CRSP backtests; monthly cadence and PIT adaptations are OUR SPEC).
  - What we implemented: 5-ratio Value Composite Two (equal-weight rank
    average), cheapest decile, top 25/50 by 6-month momentum, EW, monthly
    rebalance, next-open, 2bps.
  - Deviations from the book:
      * Monthly rebalance vs the book's 12 overlapping monthly-formed
        annual portfolios (their average ≈ our monthly rebalance in
        spirit; ours turns over more).
      * 6-month momentum = close(T-1m)/close(T-7m) - 1, i.e. six-month
        return with a one-month skip (standard Jegadeesh-Titman
        convention; the book says "price appreciation over the past six
        months" without specifying the skip).
      * Universe is PIT S&P 500 (large-cap) vs the book's "All Stocks"
        (mcap >= $200M inflation-adjusted, incl. ADRs). The value premium
        is historically stronger in smaller caps; expect attenuation.
      * Composite uses the 4th-ed five ratios (P/E, P/B, P/S,
        EBITDA/EV, P/CF), NOT the Oct-2013 AAII revision (which dropped
        P/B and used FCF/EV).
  - Published numbers we validate against (1964-2009, Compustat/CRSP):
      * Trending Value 25-stock: 21.19%/yr vs All Stocks 11.22%/yr;
        $1,000 -> $6.9M (25-stock) / $4.1M (50-stock); MaxDD 50.5%;
        value-composite-only 17.3%/yr; momentum-only 14.5%/yr.
      * Beat the All Stocks universe in 100% of rolling 5-year periods
        and 99% of rolling 3-year periods; never a 5-year losing period.
  - Validation (measured) 2026-10-11, PIT S&P 500, Aug 2016 -> Oct 2026
    (6m momentum needs 7 month-ends), monthly rebalance, next-open, 2bps:
      tv_25  9.18% CAGR / 0.49 Sharpe / -55.85% MaxDD / 3.3x TO
      tv_50  8.86% / 0.47 / -57.87% / 1.8x
    Gap vs published (21.19%/yr, 1964-2009): window-driven — the
    2016-2026 large-cap growth regime punished cheap-decile value —
    plus S&P 500 large-cap universe vs the book's All Stocks and monthly
    vs 12-cohort-annual rebalance. Directionally consistent with the
    book: 25-stock beats 50-stock; +30.1% in the 2021 value rotation.
    CAGRs are UPPER BOUNDS (survivorship caveat).

ALGORITHM INTUITION:
  Value finds mispriced businesses; momentum avoids value traps. The
  composite diversifies across five ways of being "cheap" so no single
  accounting quirk dominates; the 6-month momentum leg buys only cheap
  stocks the market has already started to re-rate. The bet: cheap +
  improving beats cheap alone (17.3% -> 21.19% in the book) and trend
  alone (14.5%).

WHEN IT WORKS:
  Broad value rotations and earnings-driven re-ratings (e.g., 2016,
  2021-2022 energy/value leadership). Works when cheap stocks have
  identifiable catalysts — the momentum leg is the catalyst filter.

WHEN IT DOESN'T:
  Mega-cap growth regimes where the cheapest decile is structurally
  impaired (value traps the momentum filter can't fully exclude);
  momentum crashes (2009-style reversals whipsaw the 6m leg); narrow
  markets where only a handful of expensive names advance.

PAPER-UNIQUE ITEMS:
  - PIT discipline: all ratios use only statement rows with
    acceptedDate <= T (stock_pit.build_panels); mcap = PIT shares x
    close(T) — no lookahead (see stock_pit.py).
  - Composite = mean of the five ascending ranks (lower multiple =
    better). A name must have all five ratios valid to enter the value
    pool (documented strictness; the book is silent on missing data).
  - Cheapest decile = top 10% by composite (floor of 1 name). Momentum
    rank within the pool only.
  - $200M market-cap floor applied nominal (non-binding for S&P 500;
    the book inflation-adjusts — moot here, documented).
  - Coverage: starts Aug 2016 (6m momentum needs 7 month-ends of prices
    from 2015-01-02). Average value-pool size reported in validation.
  - Turnover: monthly two-factor rotation; reported explicitly per mode.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - The book's MaxDD was 50.5% (1964-2009). In our window the drawdown
    is market-driven (COVID/2022) plus value-factor pain. Observed vs
    inferred: MaxDD depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "trending_value")
  - Strategy-specific: data/trending_value_validation_20261011.csv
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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Picks are dynamic PIT S&P 500 members, so no fixed tickers are declared;
# prices/fundamentals come from the parquet/csv files below. Note:
# data/stock_pit_panels.pkl (a derived pickle cache of
# fundamentals_pit_q.csv) is also read by build_panels() but has no key
# in this declaration pattern.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["fundamentals_pit_q.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

MCAP_FLOOR = 200e6  # $200M nominal (book inflation-adjusts; moot for S&P 500)

MODE_PARAMS = {
    # Book's headline portfolio: 25 cheapest-decile names by 6m momentum.
    "tv_25": {"top_n": 25, "tickers": {}},
    # Book's 50-stock variant ($1k -> $4.1M vs $6.9M for 25).
    "tv_50": {"top_n": 50, "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class TrendingValue(Algo):
    """O'Shaughnessy Trending Value: cheap decile x 6m momentum."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrendingValue":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown trending_value mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return TrendingValue(mode=key, **cfg, **kwargs)

    def __init__(self, mode="tv_25", top_n=25, gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.top_n = int(top_n)
        self.gamma = float(gamma)
        self.tickers = tickers or {}
        self._picks = {}
        self._coverage = {}

    def _monthly_weights(self, months, panels, closes_m):
        tickers = list(closes_m.columns)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        mcap = sp.mcap_panel(panels["lvl_shares"], closes_m)
        ttm_ni = panels["ttm_ni"]
        ttm_rev = panels["ttm_revenue"]
        ttm_ebitda = panels["ttm_ebitda"]
        ttm_ocf = panels["ttm_ocf"]
        equity = panels["lvl_equity"]
        debt = panels["lvl_debt"]
        cash = panels["lvl_cash"]
        ev = mcap + debt - cash
        mom6 = closes_m.shift(1) / closes_m.shift(7) - 1.0  # 6m to T-1m

        for T in months[6:]:
            tstr = T.date().isoformat()
            members = sp.pit_members(members_on("sp500", tstr), closes_m, panels)
            if not members:
                continue
            mc = mcap.loc[T, members]
            base = mc.notna() & (mc >= MCAP_FLOOR)
            req = {
                "pe": (mc / ttm_ni.loc[T, members], (ttm_ni.loc[T, members] > 0)),
                "pb": (mc / equity.loc[T, members], (equity.loc[T, members] > 0)),
                "ps": (mc / ttm_rev.loc[T, members], (ttm_rev.loc[T, members] > 0)),
                "ev_ebitda": (
                    ev.loc[T, members] / ttm_ebitda.loc[T, members],
                    (ttm_ebitda.loc[T, members] > 0) & (ev.loc[T, members] > 0),
                ),
                "pcf": (mc / ttm_ocf.loc[T, members], (ttm_ocf.loc[T, members] > 0)),
            }
            ok = base.copy()
            ranks = []
            for _name, (ratio, valid) in req.items():
                ok &= ratio.notna() & valid
                ranks.append(ratio.rank(ascending=True))
            pool = ok[ok].index
            self._coverage[T] = (len(members), int(ok.sum()))
            if len(pool) == 0:
                continue
            composite = pd.concat(ranks, axis=1).loc[pool].mean(axis=1).sort_values()
            decile_n = max(1, int(len(composite) * 0.10))
            value_pool = composite.head(decile_n).index
            m = mom6.loc[T, value_pool].dropna()
            if len(m) == 0:
                continue
            picks = m.sort_values(ascending=False).head(self.top_n).index
            picks = picks.tolist()
            self._picks[T] = picks
            B.loc[T, picks] = 1.0 / len(picks)
        return B

    def required_tickers(self):
        # run() self-loads its data; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        panels = sp.build_panels(sp.full_panel_specs(), months=months)
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        B_m = self._monthly_weights(months, panels, closes_m)
        eq, to = sp.execute_next_open(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        return res


MODE_REGISTRY = {k: TrendingValue for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendingValue": ["tv_25", "tv_50"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = TrendingValue.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_value_pool_elig": round(float(np.mean([c[1] for c in cov])), 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(f"{mode:8s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x")
    out = os.path.join(DATA, "trending_value_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
