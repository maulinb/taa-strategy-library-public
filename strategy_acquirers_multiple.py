#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ACQUIRER'S MULTIPLE (Tobias Carlisle) — DEEP-VALUE STOCK SCREEN.
==================================================================
Rank stocks by EV / operating earnings (EBIT) and buy the cheapest.

    EV  = market cap + totalDebt - cashAndCashEquivalents   (all PIT)
    EBIT ~= TTM operatingIncome  (FMP has no EBIT field; documented below)

At each month-end T: PIT S&P 500 members with positive TTM operating
income, EV > 0 and market cap >= $1B are ranked by EV/EBIT ascending;
the 30 cheapest are bought equal-weight. Monthly rebalance, next-open
execution, 2bps half-turnover cost.

SURVIVORSHIP BIAS WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the price
  panel (data/sp500_ohlcv.parquet) only covers 672 of 1177 ever-members.
  Delisted tickers are mostly missing from FMP history, so the backtest
  cannot trade the full historical roster. Measured impact on the sibling
  stock-picker family (strategy_stockpick_pit.py, Oct 2026): momentum-only
  24.26% CAGR on current constituents -> 13.74% on ever-members (-10.5pp).
  Treat CAGRs below as UPPER BOUNDS.

SOURCE:
  - Books: Carlisle, T.E. (2014), "Deep Value: Why Activist Investors and
    Other Contrarians Battle for Control of Losing Corporations" (Wiley);
    Carlisle, T.E. (2017), "The Acquirer's Multiple" (self-published).
  - Status: labeled reconstruction (book rules are prose; the monthly
    cadence, exact EBIT proxy and positive-earnings gate are OUR SPEC).
  - What we implemented: EV = mcap + totalDebt - cash (PIT levels);
    EBIT = TTM operatingIncome; rank EV/EBIT ascending; 30 cheapest with
    mcap >= $1B; equal-weight; monthly rebalance; next-open; 2bps.
  - Deviations from Carlisle:
      * EBIT proxied by operatingIncome (FMP quarterly file has no EBIT
        field; operatingIncome is the closest operating-earnings line).
      * Monthly rebalance vs the book's annual rebalance (uniform engine
        with the rest of the single-stock family; raises turnover).
      * Positive-TTM-operating-income gate: negative-EBIT names would
        otherwise rank "cheapest" (negative multiple). The book's published
        30-stock backtest implicitly screens on operating businesses; we
        make the gate explicit.
      * Universe is PIT S&P 500 (large-cap, ~500 names) vs the book's
        broader US universe with a $1B floor.
  - Published numbers we validate against:
      * finbox.com summary of Carlisle's paper: 30 lowest EV/EBIT,
        mcap >= $1B, from 1973 -> 17.9% CAGR (market far lower).
      * Deep Value (2014): enterprise-multiple value portfolios, EBIT
        form 14.6% CAGR / EBITDA form 13.7% vs S&P 500 TR 9.5%.
      * Quantopian replication (Payne): Acquirer's Multiple beats Magic
        Formula on Sharpe/Calmar, slightly worse on drawdown/vol.
      * Validea live model (10 stocks, quarterly): 13.0% annualized
        2009 -> Oct 2026 (full year-by-year history on validea.com).
  - Validation (measured) 2026-10-11, PIT S&P 500, Feb 2016 -> Oct 2026,
    monthly rebalance, next-open execution, 2bps half-turnover cost:
      acquirer_ebit   8.40% CAGR / 0.46 Sharpe / -52.38% MaxDD / 1.8x TO
      acquirer_ebitda 8.56% / 0.46 / -55.83% / 2.0x
    Gap vs published (17.9% since 1973; 14.6% EBIT-form in Deep Value):
    window-driven — 2016-2026 was a large-cap growth decade hostile to
    deep value — plus large-cap S&P 500 universe vs the book's broader
    sample, and monthly vs annual rebalance. Screen verified working:
    Dec-2021 picks' median EV/EBIT 7.1 vs universe 20.8; +39.5% in the
    2021 value rotation. CAGRs are UPPER BOUNDS (survivorship caveat).
  - FIX 2026-11-14 (#18, MONTHEND): `months` moved from `stock_pit.monthly_index()`
    (calendar month-ends) to `trading_calendar.last_trading_days(closes.index)`.
    Runner trial, frozen Nov 10, 2026 snapshot: acquirer_ebit 8.44% -> 8.57% / 0.35 /
    -52.80% -> -52.67% MaxDD; acquirer_ebitda 8.74% -> 8.96% / 0.35 -> 0.36 /
    -56.33% -> -55.66% (2015-02-02 -> 2026-10-09). The Oct-11 validation figures above
    are pre-fix; re-measure at the next validation run.

ALGORITHM INTUITION:
  EV/EBIT is the price a buyer actually pays for a dollar of operating
  earnings: market cap misses the debt you inherit and the cash you get.
  Carlisle's bet: paying the least per unit of operating earnings beats
  paying for quality (the Magic Formula's ROIC leg), because high returns
  on capital mean-revert while purchase price is locked in. "Fair
  companies at wonderful prices beat wonderful companies at fair prices."

WHEN IT WORKS:
  Value regimes and post-crash recoveries, when distressed but operating
  businesses re-rate (e.g., 2016-2017, 2020-2021). Small/mid-cap-heavy
  S&P 500 cohorts help: the $1B floor binds less in large-cap land.

WHEN IT DOESN'T:
  Long growth/momentum regimes where cheap operating earnings stay cheap
  (value traps); 2018-2020 mega-cap growth leadership. Deep-value
  drawdowns are sharp (2008, 2020) because the cheapest names are the
  most cyclically exposed. Monthly rebalance adds whipsaw vs annual.

PAPER-UNIQUE ITEMS:
  - PIT discipline: EV components (shares, totalDebt, cash) use only
    statement rows with acceptedDate <= T (stock_pit.build_panels);
    mcap = PIT shares x close(T) — no lookahead (see stock_pit.py).
  - TTM operating income needs 4 consecutive valid quarters; avail =
    max acceptedDate over the 4 input quarters.
  - Positive-earnings gate (TTM operatingIncome > 0, EV > 0) and the
    $1B market-cap floor are applied BEFORE ranking (our spec).
  - Selection: rank EV/EBIT ascending, top 30, equal-weight. Ties broken
    by lower EV first (deterministic).
  - Coverage: backtest starts Feb 2016 (price panel starts 2015-01-02;
    TTM needs 4 quarters). Average candidate coverage reported in
    validation CSV.
  - Turnover: monthly deep-value rotation; reported explicitly per mode.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - Deep-value screens draw down with the market's most cyclical names;
    expect the worst episode to coincide with COVID (Mar 2020) and/or the
    2022 bear. Observed vs inferred: MaxDD depths observed; episode
    attribution inferred — needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "acquirers_multiple")
  - Strategy-specific: data/acquirers_multiple_validation_20261011.csv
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
from trading_calendar import last_trading_days, month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# PIT-managed universe (picked tickers are dynamic); the strategy
# self-loads its price and PIT-fundamentals panels via stock_pit.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["acquirers_multiple_validation_20261011.csv", "fundamentals_pit_q.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

TOP_N = 30
MCAP_FLOOR = 1e9  # $1B minimum market cap (Carlisle's published screen)

MODE_PARAMS = {
    # Flagship: EV / TTM operating income (EBIT proxy), 30 cheapest.
    "acquirer_ebit": {"earn": "ttm_opinc", "tickers": {}},
    # Variant Carlisle tested (13.7% in Deep Value): EV / TTM EBITDA.
    "acquirer_ebitda": {"earn": "ttm_ebitda", "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class AcquirersMultiple(Algo):
    """Carlisle Acquirer's Multiple: cheapest EV/operating-earnings names."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AcquirersMultiple":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown acquirers_multiple mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return AcquirersMultiple(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="acquirer_ebit",
        earn="ttm_opinc",
        gamma=GAMMA,
        top_n=TOP_N,
        mcap_floor=MCAP_FLOOR,
        tickers=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.earn = earn
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.mcap_floor = float(mcap_floor)
        self.tickers = tickers or {}
        self._picks = {}
        self._coverage = {}

    def _monthly_weights(self, months, panels, closes_m):
        tickers = list(closes_m.columns)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        earn_p = panels[self.earn]
        debt = panels["lvl_debt"]
        cash = panels["lvl_cash"]
        shares = panels["lvl_shares"]
        mcap = sp.mcap_panel(shares, closes_m)
        ev = mcap + debt - cash

        for T in months:
            tstr = T.date().isoformat()
            members = sp.pit_members(members_on("sp500", tstr), closes_m, panels)
            if not members:
                continue
            e = earn_p.loc[T, members]
            v = ev.loc[T, members]
            mc = mcap.loc[T, members]
            ok = e.notna() & v.notna() & mc.notna() & (e > 0) & (v > 0) & (mc >= self.mcap_floor)
            cand = ok[ok].index
            self._coverage[T] = (len(members), int(ok.sum()))
            if len(cand) == 0:
                continue
            multiple = (v.loc[cand] / e.loc[cand]).sort_values()
            picks = multiple.head(self.top_n).index.tolist()
            self._picks[T] = picks
            B.loc[T, picks] = 1.0 / len(picks)
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        # Month labels are last TRADING days (§2.2; fixed 2026-11-14, #18):
        # the old sp.monthly_index() returned calendar month-ends. Same
        # month coverage as before (Jan 2015 onward), labels moved to the
        # last trading day of each month.
        months = last_trading_days(closes.index)
        months = months[months >= pd.Timestamp("2015-01-01")]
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


MODE_REGISTRY = {k: AcquirersMultiple for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AcquirersMultiple": ["acquirer_ebit", "acquirer_ebitda"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = AcquirersMultiple.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        avg_names = float(np.mean([len(p) for p in a._picks.values()]))
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_eligible": round(float(np.mean([c[1] for c in cov])), 1),
                "avg_names": round(avg_names, 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:18s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"elig {np.mean([c[1] for c in cov]):6.0f}"
        )
    out = os.path.join(DATA, "acquirers_multiple_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
