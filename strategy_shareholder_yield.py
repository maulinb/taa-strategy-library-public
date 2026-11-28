#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MEB FABER SHAREHOLDER YIELD — CASH RETURNED TO SHAREHOLDERS.
=============================================================
Shareholder yield = the cash a company returns to its owners:
    dividend yield + net buyback yield + net debt-paydown yield.

Faber's finding: sorting on the COMBINATION beats each component alone
("the whole is greater than the sum of its parts"), and adding a trend
filter (price above 200-day MA) lifts it further.

Implemented here (2 of 3 components — dividend data unavailable, see
SOURCE):
    net buyback yield     = -(shares_T - shares_{T-4q}) / shares_{T-4q}
                            (positive when the share count shrinks —
                            rewards "cannibals", penalizes diluters)
    net debt-paydown yield = (debt_{T-4q} - debt_T) / mcap_T
    shareholder yield      = buyback yield + debt-paydown yield

At each month-end T: PIT S&P 500 members with valid yields are ranked
descending; the top 30 are bought equal-weight (sy_30). The sy_trend
mode additionally requires close(T) > 200-day MA (Faber's trend
variant). Monthly rebalance, next-open execution, 2bps half-turnover.

SURVIVORSHIP BIAS WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the price
  panel (data/sp500_ohlcv.parquet) only covers 672 of 1177 ever-members.
  Treat CAGRs below as UPPER BOUNDS (see strategy_piotroski.py for the
  measured impact on the sibling stock-picker family).

SOURCE:
  - Book: Faber, M.T. (2007/2013), "Shareholder Yield: A Better
    Approach to Dividend Investing" (Wiley).
  - Status: labeled reconstruction (book formula is public; the missing
    dividend leg, monthly cadence and PIT adaptations are OUR SPEC).
  - What we implemented: net buyback yield + net debt-paydown yield
    from PIT quarterly statements; top-30 EW; optional 200-day trend
    filter; monthly rebalance; next-open; 2bps.
  - Deviations from Faber:
      * DIVIDEND YIELD OMITTED — no stock-level dividend history exists
        in the repo's PIT data (carry_divyields.csv is ETF-level only).
        This is a 2-component shareholder yield. Faber's published
        numbers include dividends, so expect our yield to understate the
        full concept (buybacks + debt paydown are the higher-conviction
        legs in his decomposition, but the gap is real — documented).
      * YoY changes measured quarter-vs-quarter-4 on PIT levels (paper:
        annual changes).
      * Monthly rebalance vs the book's lower-frequency sorts.
      * Universe is PIT S&P 500 vs the book's broad US universe.
  - Published numbers we validate against:
      * ~15%/yr since 1982 vs ~11% S&P 500 (book; Motley Fool summary).
      * 16.8%/yr with the trend filter (price above long MA).
      * Validea live model (10 stocks, quarterly): 20.0% annualized
        2009 -> Sep 2026, +2,406.9% cumulative (+1,584.8pp over market).
      * SYLD (live fund): 10-yr 13.2% vs 10.3% peer average.
  - Validation (measured) 2026-10-11, PIT S&P 500, 2016 -> Oct 2026
    (YoY needs 4q history; trend needs 200d prices), monthly rebalance,
    next-open, 2bps:
      sy_30     9.42% CAGR / 0.50 Sharpe / -45.58% MaxDD / 2.2x TO
      sy_trend 10.47% / 0.61 / -38.41% / 4.1x
    Consistent with Faber's ordering (trend variant wins, clips the
    left tail: -38.4% vs -45.6% MaxDD), but below his published
    15%/16.8% — the missing dividend leg, the 2016-2026 growth regime,
    and the large-cap universe all contribute. CAGRs are UPPER BOUNDS
    (survivorship caveat).

ALGORITHM INTUITION:
  Dividends are only one way cash reaches owners; buybacks shrink the
  share count (each remaining share owns more) and debt paydown de-risks
  the enterprise. Firms that return cash rather than empire-build tend to
  be disciplined capital allocators. The short interest: serial diluters
  (stock comp, secondary offerings) and debt bingers rank at the bottom.
  The trend filter keeps the screen out of "cheap for a reason" yield
  traps in free fall.

WHEN IT WORKS:
  Sideways/down markets where cash generation and capital discipline are
  rewarded (Faber's own framing); value rotations; periods when
  buyback-heavy large caps lead.

WHEN IT DOESN'T:
  Euphoric straight-up bull runs led by non-yielding growth (Faber notes
  2024-2025 as weak relative years for SYLD); the trend filter whipsaws
  in choppy markets.

PAPER-UNIQUE ITEMS:
  - PIT discipline: share counts and debt use only statement rows with
    acceptedDate <= T (stock_pit 'lvl'/'lag4' panels); mcap = PIT shares
    x close(T) — no lookahead (see stock_pit.py).
  - Yield components are YoY: shares_{T-4q} and debt_{T-4q} are the
    values 4 fiscal quarters before the latest known quarter (both
    known at T).
  - A name needs both components valid to be ranked (documented
    strictness).
  - Trend filter (sy_trend): close(T) > 200-day moving average of daily
    closes; names failing it are simply ineligible that month.
  - Top 30 equal-weight; ties broken by higher buyback yield.
  - Coverage: starts 2016 (YoY needs 4 quarters of PIT history).
  - Turnover: monthly rotation; reported explicitly per mode.
  - Execution accounting (fixed 2026-11-14, dual-paths #177 pattern):
    the runner-facing X_d encodes the EXACT honest daily return
    uniformly on every day (not close-to-close), so the library
    runner's (B.shift(1)*(X-1)) reproduces the simulated equity to
    machine precision. Before the fix the runner read sy_30 9.61% /
    -46.09% and sy_trend 10.88% / -38.77% vs the honest 9.42% /
    -45.58% and 10.47% / -38.41%; after the fix the two agree.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - Yield screens concentrate in cyclicals/financials/energy; expect the
    worst episode around COVID (Mar 2020, dividend/buyback cuts) and/or
    2022. The trend variant should clip the left tail vs sy_30.
    Observed vs inferred: MaxDD depths observed; episode attribution
    inferred — needs review.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "shareholder_yield")
  - Strategy-specific: data/shareholder_yield_validation_20261011.csv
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["shareholder_yield_validation_20261011.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

TOP_N = 30

MODE_PARAMS = {
    # Pure shareholder-yield sort: top 30 by buyback + debt-paydown yield.
    # Ticker roles: 'universe' = the PIT membership set the logic queries
    # via members_on(); 'reference' = the runner panel ticker. The stock
    # universe itself is point-in-time S&P 500 membership, not a fixed
    # ticker list.
    "sy_30": {"trend": False, "tickers": {"universe": "sp500", "reference": "SPY"}},
    # Faber's trend variant: also require close > 200-day MA.
    "sy_trend": {"trend": True, "tickers": {"universe": "sp500", "reference": "SPY"}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class ShareholderYield(Algo):
    """Faber shareholder yield (buyback + debt-paydown components)."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    def required_tickers(self):
        # Self-loads its own panel; give the runner a non-empty frame for
        # the configured reference ticker (source scan otherwise picks up
        # strings like "CAGR" as tickers and skips the PIT SPY injection
        # -> "insufficient data (0 tickers)").
        return [self.tickers["reference"]]

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ShareholderYield":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown shareholder_yield mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return ShareholderYield(mode=key, **cfg, **kwargs)

    def __init__(self, mode="sy_30", trend=False, gamma=GAMMA, top_n=TOP_N, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.trend = bool(trend)
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.tickers = dict(tickers) if tickers is not None else dict(MODE_PARAMS[mode]["tickers"])
        self._coverage = {}

    def _monthly_weights(self, months, panels, closes, closes_m):
        tickers = list(closes_m.columns)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        mcap = sp.mcap_panel(panels["lvl_shares"], closes_m)
        sh, sh4 = panels["lvl_shares"], panels["lag4_shares"]
        debt, debt4 = panels["lvl_debt"], panels["lag4_debt"]
        buyback_y = 1.0 - sh / sh4  # + when share count shrinks
        paydown_y = (debt4 - debt) / mcap  # + when debt falls
        sy = buyback_y + paydown_y
        ma200 = closes.rolling(200, min_periods=200).mean().resample("ME").last()

        for T in months[4:]:
            tstr = T.date().isoformat()
            members = sp.pit_members(members_on(self.tickers["universe"], tstr), closes_m, panels)
            if not members:
                continue
            y = sy.loc[T, members].dropna()
            by = buyback_y.loc[T, y.index]
            ok = (sh4.loc[T, y.index] > 0) & mcap.loc[T, y.index].notna() & (mcap.loc[T, y.index] > 0)
            y = y[ok[ok].index]
            if self.trend:
                px = closes_m.loc[T, y.index]
                ma = ma200.loc[T, y.index]
                y = y[(px > ma) & ma.notna()]
            self._coverage[T] = (len(members), len(y))
            if len(y) == 0:
                continue
            order = pd.DataFrame({"sy": y, "by": by.loc[y.index]}).sort_values(["sy", "by"], ascending=[False, False])
            picks = order.head(self.top_n).index.tolist()
            B.loc[T, picks] = 1.0 / len(picks)
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        panels = sp.build_panels(sp.full_panel_specs(), months=months)
        closes_m = closes[closes.notna().any(axis=1)].resample("ME").last()
        B_m = self._monthly_weights(months, panels, closes, closes_m)
        eq, to = sp.execute_next_open(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Fill-aware X (#177 pattern; dual-paths fix 2026-11-14): the honest
        # engine above compounds next-open fills, but the runner ALWAYS
        # recomputes returns as (B.shift(1) * (X - 1)).sum(axis=1) and
        # ignores equity_net, so plain close-to-close X misstated the
        # runner numbers. Encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so B.shift(1)[d] @ (X_d[d] - 1) == R[d] to
        # machine precision. Generalized from darvas/accruals: abs(w_sum)
        # so net-short days encode, plus a minimum-norm fallback
        # X_i = 1 + R*w_i/||w||^2 on zero-net (dollar-neutral) days, where
        # a uniform X cannot encode a nonzero R (sum w_i = 0 ==> the
        # runner sum is 0 for any uniform X).
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in eq.index:
            R = float(honest_rets.loc[day])
            w = B_shifted.loc[day].values.astype(float)
            w_sum = float(w.sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            else:
                w_sq = float((w * w).sum())
                if w_sq > 1e-12:
                    X_d.loc[day] = pd.Series(1.0 + R * w / w_sq, index=B_d.columns)
                elif abs(R) > 1e-12:
                    # B = 0 (all cash) but the honest return is non-zero;
                    # cannot be encoded with zero weights. (Rare.)
                    n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: ShareholderYield for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ShareholderYield": ["sy_30", "sy_trend"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = ShareholderYield.from_registry(mode)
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
                "avg_eligible": round(float(np.mean([c[1] for c in cov])), 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(f"{mode:10s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x")
    out = os.path.join(DATA, "shareholder_yield_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
