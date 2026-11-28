#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOHANRAM G-SCORE — FUNDAMENTAL ANALYSIS FOR GROWTH (LOW B/M) STOCKS.
====================================================================
Partha Mohanram (2005) tailored Piotroski-style financial-statement
analysis to growth stocks: traditional signals (profitability, accruals)
plus growth-firm signals (stability of ROA and sales growth; investment
intensity in R&D, capex, advertising — the expenses that depress current
book values but build future growth).

Universe: PIT S&P 500 members in the BOTTOM quintile of book-to-market
(equity / mcap) — the growth/glamour segment.

Eight binary signals (1 if true, else 0), scored vs the cross-sectional
median of the growth universe at T (paper: industry average — deviation
documented below):
  1. ROA = TTM netIncome / totalAssets above median
  2. Cash-flow ROA = TTM operatingCashFlow / totalAssets above median
  3. Accrual: TTM operatingCashFlow > TTM netIncome
  4. ROA variability (20-quarter std of quarterly ROA) below median
  5. Sales-growth variability (20q std of YoY quarterly revenue growth)
     below median
  6. R&D intensity above median — UNAVAILABLE in our data (documented)
  7. Capex intensity = TTM capitalExpenditure / totalAssets above median
  8. Advertising intensity above median — UNAVAILABLE (documented)

Score is out of 6 (not 8). Modes:
  gscore_long  — long-only: score >= 5, top 30 by (score, ROA), EW.
  gscore_hedge — dollar-neutral: long score >= 5 (top 30) / short
                 score <= 1 (bottom 30), EW each leg.
Monthly rebalance, next-open execution, 2bps half-turnover cost.

SURVIVORSHIP BIAS WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the price
  panel (data/sp500_ohlcv.parquet) only covers 672 of 1177 ever-members.
  Treat CAGRs below as UPPER BOUNDS (see strategy_piotroski.py for the
  measured impact on the sibling stock-picker family).

SOURCE:
  - Paper: Mohanram, P.S. (2005), "Separating Winners from Losers among
    Low Book-to-Market Stocks using Financial Statement Analysis",
    Review of Accounting Studies 10: 133-170.
  - Status: labeled reconstruction (paper uses annual Compustat,
    NYSE breakpoints, industry medians, annual formation; our TTM/
    quarterly, cross-sectional, monthly adaptations are OUR SPEC).
  - What we implemented: 6 of 8 G-score signals on PIT TTM/quarterly
    data; growth = bottom B/M quintile of PIT S&P 500; long >= 5/6,
    short <= 1/6; top-30 legs; monthly rebalance; next-open; 2bps.
  - Deviations from Mohanram (2005):
      * R&D intensity and advertising intensity omitted — the FMP PIT
        file has no R&D or advertising fields. Score is out of 6.
        (Capex intensity, the third investment signal, IS included.)
      * Annual -> TTM-quarterly signals; 5-year variability computed on
        quarterly series (20 quarters) instead of annual (5 years).
      * "Above/below industry average" -> above/below cross-sectional
        median of the growth universe (no PIT industry mapping available).
      * Monthly rebalance vs the paper's annual formation / 1-year hold.
      * Universe is PIT S&P 500 growth quintile vs the paper's low-B/M
        NYSE/AMEX/NASDAQ sample.
  - Published numbers we validate against:
      * Long (G-score 6-8) / short (0-1) earns significant excess returns;
        MOST of the return comes from the SHORT side (paper abstract).
      * High-G-score glamour firms: +3.1% mean size-adjusted return in
        the year after formation; LOWEST G-score firms: -17.5%
        (Stockopedia summary of the paper).
      * GSCORE hedge returns 10.92% in growth stocks (vs FSCORE 8.01%
        in growth), per the Li/Mohanram-cited replication table.
      * Robust to size, B/M, accruals, momentum, liquidity partitions.
  - Validation (measured) 2026-10-11, PIT S&P 500 growth quintile,
    Jan 2020 -> Oct 2026 (20-quarter variability needs 5y history),
    monthly rebalance, next-open, 2bps:
      gscore_long   12.47% CAGR / 0.68 Sharpe / -30.98% MaxDD / 1.8x TO
      gscore_hedge  -1.55% / -0.12 / -24.08% / 2.3x
    The long leg is the best risk-adjusted of the single-stock family
    in this window. The hedge LOST money: shorting the worst G-score
    growth stocks (score <= 1, often a handful of names) backfired in
    the 2020-2021 speculative melt-up — the opposite of the paper's
    1979-2002 finding that the short side drove returns. Regime +
    missing R&D/advertising signals + tiny short book all contribute.
    CAGRs are UPPER BOUNDS (survivorship caveat).

ALGORITHM INTUITION:
  Growth stocks are priced for perfection; the G-score asks whether the
  growth is SUSTAINABLE. Stable ROA and stable sales growth (signals 4-5)
  reject "naive extrapolation" of one lucky year; investment intensity
  (signal 7) favors firms building future capacity over firms harvesting;
  profitability + cash conversion (1-3) reject accruals-driven mirages.
  The paper's key finding: the score works best as a SHORT signal —
  glamour stocks with collapsing fundamentals fall hard.

WHEN IT WORKS:
  Dispersed growth-stock regimes where fundamentals separate durable
  compounders from story stocks (e.g., post-bubble cleanouts, 2022
  growth derating — the short leg's natural habitat).

WHEN IT DOESN'T:
  Liquidity-driven growth melt-ups where weak fundamentals are ignored
  (2020-2021 speculative peak: shorts get squeezed); the long leg is a
  mild quality tilt that lags in "junk rallies".

PAPER-UNIQUE ITEMS:
  - PIT discipline: all signals use only statement rows with
    acceptedDate <= T (stock_pit.build_panels: 'ttm', 'lvl', 'qstd'
    kinds); mcap = PIT shares x close(T) — no lookahead.
  - B/M = lvl_equity / mcap; growth = bottom quintile by B/M each
    month (paper: low-B/M sample via NYSE breakpoints — OUR SPEC).
  - Medians are cross-sectional over the growth universe at T (paper:
    industry average — deviation documented in SOURCE).
  - Score out of 6 (R&D, advertising unavailable). Long threshold >= 5
    (~ paper's 6-8 of 8); short threshold <= 1 (~ paper's 0-1 of 8).
  - Leg construction: rank long candidates by (score desc, ROA desc),
    short candidates by (score asc, ROA asc); top 30 each; EW within
    leg; hedge mode is dollar-neutral (engine handles signed weights:
    wealth evolves as 1 + sum w_i*(rel_i - 1)).
  - Coverage: starts when 20-quarter variability is available (~2021).
    Average eligible counts reported in validation CSV.
  - Turnover: monthly rotation of a slow-moving annual-style signal;
    reported explicitly per mode.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - The long leg should draw down with growth selloffs (2022); the hedge
    mode's short leg profits in exactly those episodes but can suffer
    violent squeezes in melt-ups. Observed vs inferred: MaxDD depths
    observed; episode attribution inferred — needs review.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "gscore")
  - Strategy-specific: data/gscore_validation_20261011.csv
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

from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

LEG_N = 30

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
    # Long-only glamour-quality: G-score >= 5 of 6, top 30.
    "gscore_long": {"hedge": False, "tickers": {}},
    # Paper's long-short: long >= 5 / short <= 1, dollar-neutral.
    "gscore_hedge": {"hedge": True, "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class GScore(Algo):
    """Mohanram G-score for low book-to-market (growth) stocks."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GScore":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown gscore mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return GScore(mode=key, **cfg, **kwargs)

    def __init__(self, mode="gscore_long", hedge=False, gamma=GAMMA, leg_n=LEG_N, tickers=None, **kwargs):
        super().__init__(min_history_months=62, **kwargs)
        self.mode = mode
        self.hedge = bool(hedge)
        self.gamma = float(gamma)
        self.leg_n = int(leg_n)
        self.tickers = tickers or {}
        self._coverage = {}

    def _monthly_weights(self, months, panels, closes_m):
        tickers = list(closes_m.columns)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        mcap = sp.mcap_panel(panels["lvl_shares"], closes_m)
        bm = panels["lvl_equity"] / mcap
        ttm_ni = panels["ttm_ni"]
        ttm_ocf = panels["ttm_ocf"]
        ttm_capex = panels["ttm_capex"]
        assets = panels["lvl_assets"]
        roa = ttm_ni / assets
        cfroa = ttm_ocf / assets
        capex_int = ttm_capex / assets
        qstd_roa = panels["qstd_roa"]
        qstd_sg = panels["qstd_sg"]

        for T in months[60:]:  # 20-quarter variability needs ~5y history
            tstr = T.date().isoformat()
            members = sp.pit_members(members_on("sp500", tstr), closes_m, panels)
            if not members:
                continue
            b = bm.loc[T, members]
            ok = b.notna() & (b > 0) & mcap.loc[T, members].notna()
            b = b[ok]
            if len(b) < 20:
                continue
            growth = b[b <= b.quantile(0.20)].index  # bottom B/M quintile
            g = pd.DataFrame(
                {
                    "roa": roa.loc[T, growth],
                    "cfroa": cfroa.loc[T, growth],
                    "accrual": (ttm_ocf.loc[T, growth] > ttm_ni.loc[T, growth]),
                    "roa_var": qstd_roa.loc[T, growth],
                    "sg_var": qstd_sg.loc[T, growth],
                    "capex": capex_int.loc[T, growth],
                }
            ).dropna()
            self._coverage[T] = (len(members), len(b), len(g))
            if len(g) == 0:
                continue
            med = g.median()
            score = (
                (g["roa"] > med["roa"]).astype(int)
                + (g["cfroa"] > med["cfroa"]).astype(int)
                + g["accrual"].astype(int)
                + (g["roa_var"] < med["roa_var"]).astype(int)
                + (g["sg_var"] < med["sg_var"]).astype(int)
                + (g["capex"] > med["capex"]).astype(int)
            )
            score.name = "gscore"
            sig = g.join(score)

            longs = (
                sig[sig["gscore"] >= 5]
                .sort_values(["gscore", "roa"], ascending=[False, False])
                .head(self.leg_n)
                .index.tolist()
            )
            if self.hedge:
                shorts = (
                    sig[sig["gscore"] <= 1]
                    .sort_values(["gscore", "roa"], ascending=[True, True])
                    .head(self.leg_n)
                    .index.tolist()
                )
                if longs:
                    B.loc[T, longs] = 0.5 / len(longs)
                if shorts:
                    B.loc[T, shorts] = -0.5 / len(shorts)
            else:
                if longs:
                    B.loc[T, longs] = 1.0 / len(longs)
        return B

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


MODE_REGISTRY = {k: GScore for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GScore": ["gscore_long", "gscore_hedge"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = GScore.from_registry(mode)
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
                "avg_growth_universe": round(float(np.mean([c[1] for c in cov])), 1),
                "avg_scored": round(float(np.mean([c[2] for c in cov])), 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(f"{mode:14s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x")
    out = os.path.join(DATA, "gscore_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
