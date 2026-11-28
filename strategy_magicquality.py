#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAGIC QUALITY (QuanterLab 2026) — GREENBLATT'S TWO RANKS TESTED APART.
======================================================================
Joel Greenblatt's Magic Formula ranks stocks twice — once on cheapness
(earnings yield) and once on quality (return on capital) — and buys the
best combined scores. QuanterLab (Serhat Girgin, 2026) ran the two ranks
separately, walk-forward, on the S&P 500 over twenty one-year windows
(2006-2025): 30 names, equal weight, long only, reselected once a year,
10bps one-way trading cost, total returns, benchmarked against an
equal-weight S&P 500 total-return index rebuilt on the same basis.

Headline finding: the cheapness rank was SUBTRACTING. Quality alone
(return on invested capital) returned +818.9% over the twenty years
(11.73%/yr, Sharpe 0.65, worst drawdown -52.9%); the full Magic Formula
+520.1% (9.55%/yr, Sharpe 0.52, -64.0%); the equal-weight benchmark
+515.1% (9.51%/yr, Sharpe 0.54, -60.7%); cheapness alone +389.8%
(8.27%/yr, Sharpe 0.43, -66.1%). As the cheapness weight rose from none
to half to all, return fell, volatility rose, Sharpe fell and drawdown
deepened — without a single exception. P(Magic Formula beats Quality
alone) = 13.9% across 5,011 paired trading days.

SOURCE:
  - QuanterLab Research, Serhat Girgin (2026), "One Half of the Magic
    Formula Beat the Whole Thing: Greenblatt's Two Ranks, Tested Apart".
    https://quanterlab.com/research/one-half-of-the-magic-formula-beat-the-whole-thing-greenblatt-s-two-ranks-tested
  - Status: labeled reconstruction. The paper states its two legs as the
    "standard institutional readings": cheapness = EV/EBITDA inverted
    (i.e. EBITDA/EV), quality = return on invested capital, computed from
    filings already public at each annual anchor on the S&P 500 as it
    stood on that date (point-in-time membership). The combination arm
    averages STANDARDISED scores (not Greenblatt's rank-sum).
  - What we implemented (all three paper arms):
      * magic_quality: rank ROIC descending, top 30, equal weight.
      * magic_cheap:   rank EBITDA/EV descending, top 30, equal weight.
      * magic_combo:   cross-sectional z-score of each leg, average,
        rank descending, top 30, equal weight.
    ROIC = TTM operating income (our EBIT proxy, as in the sibling
    acquirers_multiple strategy) / (book equity + total debt), PIT.
    EV = PIT market cap + total debt - cash (as in acquirers_multiple).
  - Deviations from the paper:
      * Greenblatt's ROC = EBIT/(net working capital + net PPE); our PIT
        fundamentals cache has no net-PPE field, so invested capital is
        proxied by book equity + total debt (the standard alternate
        ROIC denominator). Direction of bias: unknown, likely small.
      * Annual reselection at December month-end, next-open execution
        (the paper's anchors are year-end windows; exact anchor dates
        undisclosed).
      * Paper measures TOTAL return (dividends credited on ex-date, held
        as cash). Our price panel (FMP historical-price-eod) is
        UNADJUSTED: our CAGRs miss ~1.5-2pp/yr of dividend yield and are
        not directly comparable to the paper's 11.73%/9.55%/8.27%.
      * Paper window 2006-2025; our PIT price panel starts 2015, so our
        window is 2016-2026 (a large-cap growth decade — hostile to the
        cheapness leg, friendly to quality).
      * Costs: paper charges 10bps per dollar traded one-way at entry
        and each reselection. Our engine charges gamma x half-turnover;
        we set gamma = 0.002 (20bps x half-turnover ~= 1.0 at full
        reselection = 10bps x ~$2 traded per $1 of portfolio). Matches.
      * Minimal sanity gates only: EV > 0 (cheapness leg), invested
        capital > 0 (quality leg). No $1B floor, no financials exclusion,
        no positive-earnings gate — the paper describes none, and
        negative EBIT/EBITDA rank at the bottom naturally.
      * Between Decembers the paper buy-and-holds; our engine only
        trades on B_m rows, so we emit December rows only and holdings
        drift daily exactly like the paper's.
  - Published numbers we validate against (2006-2025, total return):
      * magic_quality: +818.9% total / 11.73% per yr / vol 20.1% /
        Sharpe 0.65 (no cash hurdle) / worst DD -52.9% / mean window
        +13.25%
      * magic_combo:   +520.1% / 9.55% / 22.4% / 0.52 / -64.0% / +11.26%
      * benchmark:     +515.1% / 9.51% / 20.7% / 0.54 / -60.7% / +11.11%
      * magic_cheap:   +389.8% / 8.27% / 26.6% / 0.43 / -66.1% / +10.34%
  - Validation (measured) 2026-10-11, PIT S&P 500, Jan 2016 -> Oct 2026,
    annual December rebalance, next-open execution, 10bps-equivalent
    cost, PRICE-ONLY returns (dividends missing, ~1.5-2pp/yr):
      magic_quality 13.64% CAGR / 0.80 Sharpe / -35.77% MaxDD / 0.4x TO
      magic_cheap    6.68% CAGR / 0.39 Sharpe / -56.78% MaxDD / 0.6x TO
      magic_combo   10.67% CAGR / 0.62 Sharpe / -36.89% MaxDD / 0.6x TO
    The paper's core claim REPLICATES directionally on a disjoint window:
    quality > combo > cheap on CAGR, Sharpe and MaxDD alike (paper:
    11.73/9.55/8.27% CAGR, 0.65/0.52/0.43 Sharpe, -52.9/-64.0/-66.1%
    MaxDD, 2006-2025 total-return). Our MaxDDs are shallower (no GFC in
    our window) and our CAGRs price-only; the ordering is the finding.
    See data/magicquality_validation_20261011.csv.
  - FIX 2026-11-14 (#16, MONTHEND): `months` moved from `stock_pit.monthly_index()`
    (calendar month-ends) to `trading_calendar.last_trading_days(closes.index)`; December
    anchors are now last trading days. Runner trial, frozen Nov 10, 2026 snapshot:
    magic_quality 13.82% -> 13.62% / 0.76 -> 0.75 / -35.50% MaxDD; magic_cheap 8.06% ->
    8.13% / 0.32 -> 0.33 / -57.44%; magic_combo 11.35% -> 11.29% / 0.57 -> 0.56 /
    -37.33% (2016-01-04 -> 2026-10-09). The Oct-11 validation figures above are pre-fix;
    re-measure at the next validation run.

SURVIVORSHIP/DATA-COVERAGE WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the
  price panel covers 786 tickers and the PIT fundamentals file misses
  many delisted ever-members. The backtest can only trade names with
  price + fundamental coverage, so measured CAGRs are UPPER BOUNDS
  (same caveat as the sibling stock-picker family; see
  strategy_acquirers_multiple.py).

ALGORITHM INTUITION:
  Bets that 'is it any good' (return on invested capital) predicts stock returns better than 'is it cheap' (EBITDA/EV) — the paper's walk-forward found the cheapness rank was subtracting from the quality rank.

WHEN IT WORKS:
  Profitability-led markets where high-ROIC compounders re-rate (paper: quality Sharpe >=2.0 in 2013/2017/2021); drawdowns — quality fell less than combo/index in 2008 (-31.5% vs -39.6%).

WHEN IT DOESN'T:
  Deep-value rotations where cheap junk rallies hardest (paper: 2009, 2025 YTD quality lagged cheapness); mega-cap growth leadership can leave the 30-stock book under-diversified.

PAPER-UNIQUE ITEMS:
  - PIT discipline: ROIC/EV components use only statement rows with
    acceptedDate <= T (stock_pit.build_panels); mcap = PIT shares x
    close(T) — no lookahead.
  - TTM operating income and TTM EBITDA need 4 consecutive valid
    quarters; avail = max acceptedDate over the 4 input quarters.
  - Quality leg: ROIC = ttm_opinc / (lvl_equity + lvl_debt); gate
    invested capital > 0. Cheapness leg: EBITDA/EV with
    EV = mcap + lvl_debt - lvl_cash; gate EV > 0.
  - Combo leg: cross-sectional z-score of each leg at the December
    anchor, averaged, ranked descending (the paper's deviation from
    Greenblatt's rank-sum, applied here as specified).
  - Selection: top 30, equal weight, December month-end signal,
    next-open execution, held (drifted) until next December. December
    rows only in B_m — the engine drifts holdings daily between them.
  - Ties broken deterministically (stable sort over ticker-sorted
    members).
  - Turnover: one full reselection per year; reported explicitly per
    mode. gamma=0.002 replicates the paper's 10bps one-way cost.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - Quality's worst episode is expected to coincide with COVID (Mar 2020)
    and/or the 2022 bear; the paper's full-window worst drawdown is
    -52.9% vs -64.0% (combo) and -66.1% (cheapness). Observed vs
    inferred: MaxDD depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "magicquality")
  - Strategy-specific: data/magicquality_validation_20261011.csv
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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

TOP_N = 30
GAMMA_PAPER = 0.002  # replicates paper's 10bps one-way per $ traded

# Explicit data sources: only yahoo/fmp names reach the price loader.
# PIT_MANAGED_UNIVERSE: loads its own price panel; no yahoo price-panel columns consumed.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        "sp500_ohlcv.parquet",
    ],
    "csv": [
        "fundamentals_pit_q.csv",
    ],
}


MODE_PARAMS = {
    # Flagship: ROIC rank only — the paper's winning arm.
    "magic_quality": {"leg": "quality", "tickers": {}},
    # Cheapness leg only (EBITDA/EV) — the paper's losing arm.
    "magic_cheap": {"leg": "cheapness", "tickers": {}},
    # Paper's combination: average of cross-sectional z-scores.
    "magic_combo": {"leg": "combo", "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class MagicQuality(Algo):
    """QuanterLab 2026: Greenblatt's two ranks, tested apart."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MagicQuality":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown magicquality mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return MagicQuality(mode=key, **cfg, **kwargs)

    def __init__(self, mode="magic_quality", leg="quality", gamma=GAMMA_PAPER, top_n=TOP_N, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.leg = leg
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.tickers = tickers or {}
        self._picks = {}
        self._coverage = {}

    def _score(self, T, members, panels, mcap, ev):
        """Cross-sectional scores at anchor T; returns (quality, cheap)."""
        opinc = panels["ttm_opinc"].loc[T, members]
        ebitda = panels["ttm_ebitda"].loc[T, members]
        icap = panels["lvl_equity"].loc[T, members] + panels["lvl_debt"].loc[T, members]
        ev_t = ev.loc[T, members]
        q = opinc / icap
        q = q.where(q.notna() & (icap > 0))
        c = ebitda / ev_t
        c = c.where(c.notna() & (ev_t > 0))
        return q, c

    def _monthly_weights(self, months, panels, closes_m):
        shares = panels["lvl_shares"]
        mcap = sp.mcap_panel(shares, closes_m)
        ev = mcap + panels["lvl_debt"] - panels["lvl_cash"]

        # December rows only: the engine drifts holdings daily between
        # trades, replicating the paper's buy-and-hold vintages.
        B = pd.DataFrame(0.0, index=months, columns=list(closes_m.columns))
        anchors = [T for T in months if T.month == 12]
        for T in anchors:
            tstr = T.date().isoformat()
            members = sorted(sp.pit_members(members_on("sp500", tstr), closes_m, panels))
            if not members:
                continue
            q, c = self._score(T, members, panels, mcap, ev)
            if self.leg == "quality":
                s = q.dropna().sort_values(ascending=False, kind="mergesort")
            elif self.leg == "cheapness":
                s = c.dropna().sort_values(ascending=False, kind="mergesort")
            else:  # combo: average of cross-sectional z-scores
                both = pd.DataFrame({"q": q, "c": c}).dropna()
                if len(both) == 0:
                    continue
                zq = (both["q"] - both["q"].mean()) / both["q"].std()
                zc = (both["c"] - both["c"].mean()) / both["c"].std()
                s = ((zq + zc) / 2.0).sort_values(ascending=False, kind="mergesort")
            self._coverage[T] = (len(members), len(s))
            picks = s.head(self.top_n).index.tolist()
            if not picks:
                continue
            self._picks[T] = picks
            B.loc[T, picks] = 1.0 / len(picks)
        # Drop all-zero rows: only December anchors trade.
        B = B.loc[(B != 0).any(axis=1)]
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        # Month labels are last TRADING days (§2.2; fixed 2026-11-14, #16):
        # the old sp.monthly_index() returned calendar month-ends, so the
        # December anchors were calendar-labelled and the panels/closes_m
        # joins below were calendar-labelled too. Same month coverage as
        # before (Jan 2015 onward), labels moved to the last trading day.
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


MODE_REGISTRY = {k: MagicQuality for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MagicQuality": ["magic_quality", "magic_cheap", "magic_combo"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = MagicQuality.from_registry(mode)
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
            f"{mode:14s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"elig {np.mean([c[1] for c in cov]):6.0f}"
        )
    out = os.path.join(DATA, "magicquality_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
