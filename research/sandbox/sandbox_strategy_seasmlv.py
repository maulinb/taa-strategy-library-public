#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SEASONAL MOMENTUM / LOW-VOLATILITY TILT
(Nasdaq Dorsey Wright, 5 November 2026).

Hold 70% PDP and 30% DVOL from November through April, and 30% PDP /
70% DVOL from May through October. The book stays in equities. It does
not go to cash.

SOURCE:
  - Article: "NDW Prospecting: Seasonal Switching with Momentum & Low
    Volatility", Nasdaq Dorsey Wright, published 5 November 2026.
    https://dorseywright.nasdaq.com/research/bigwire/2026/11/05/11-05-2026/ndw-prospecting-seasonal-switching-with-momentum-and-low-volatility
    (text read 2026-11-08).
  - Replication status: RULE REPLICATION of the 70/30 schedule on the
    live ETFs. The article's pre-inception index backfill is not used.
  - What was implemented: PDP and DVOL, total-return Yahoo adjusted
    closes. Strong season is November-April (70% momentum / 30% low
    vol). Weak season is May-October (30/70). Headline rebalance is
    only at the seasonal switch: the new mix is set at the close of
    the last trading day of April and of October and then drifts.
    A monthly-reset mode is reported separately because the article
    does not say whether weights are reset between switches.
  - Deviations: (D1) Adjusted ETF total returns. The article states
    pure price returns, excluding dividends and costs, on backfilled
    indices. (D2) Common live history. DVOL's first Yahoo print in
    this cache is 2018-10-18 (inception 2018-09-05). No pre-2018
    index is invented. (D3) No costs, matching the article's
    exclusion of transaction costs. (D4) The article gives no numeric
    CAGR, Sharpe, or max drawdown in the fetched text (charts and
    qualitative comparisons only).
  - Published headline numbers: NONE numeric in the article text.
    Comparisons requested by the scan: fixed 50/50, static 70/30,
    reversed season, and buy-and-hold PDP. Those are modes here.

ALGORITHM INTUITION:
  The old "sell in May" result says the winter half of the year has
  been kinder to equities than the summer half. Instead of leaving
  the market, this book keeps a constant equity stake and only shifts
  the mix: more momentum in the strong half, more low-volatility in
  the weak half.

WHEN IT WORKS:
  Winters in which momentum leads, and summers in which the defensive
  sleeve falls less than momentum. The article points at 2000-2002,
  2008, and 2021-2022 as periods where mixing the two sleeves was
  easier to hold than PDP alone. Those episodes pre-date DVOL's live
  history except 2022, so only 2022 is observable on the ETFs.

WHEN IT DOESN'T:
  Summers in which momentum keeps leading. The article says that
  happened for several weak seasons until the year of the piece.
  Because the book never goes to cash, a joint bear market in both
  ETFs (2022) is still a bear market. Pre-2018 index charts in the
  article are not evidence about these ETFs.

PAPER-UNIQUE ITEMS:
  - Sleeves: PDP (momentum) and DVOL (momentum and low volatility).
    Not a country rotation and not a cash switch.
  - Schedule: 70/30 from Nov 1 through Apr 30, 30/70 from May 1
    through Oct 31. The article's opening prose has a weak/strong
    wording slip; the explicit 70/30 schedule is the rule used here.
  - Headline drift: trade only at the two seasonal closes.
  - Monthly reset: separate mode, labeled, not the headline.
  - Sample: common adjusted-ETF history only.

DRAWDOWN ANATOMY:
  (observed, switch_drift, live ETFs 2018-11-01 to 2026-11-06):
  1. 2020-02-19 to 2020-03-23, -35.61%, recovered 2020-08-05.
     Both sleeves fell together. The tilt does not go to cash.
  2. 2021-11-16 to 2022-06-17, -30.41%, recovered 2024-07-16.
  3. 2024-12-04 to 2025-04-08, -19.96%, recovered 2026-02-20.
  Headline: CAGR 9.82%, vol 19.99%, Sharpe 0.569, MaxDD -35.61%.
  Buy-and-hold PDP on the same dates: CAGR 11.57%, Sharpe 0.576,
  MaxDD -34.70%. Fixed 50/50: CAGR 10.70%, Sharpe 0.618.
  The reversed season beat the published schedule (CAGR 11.45%).
  The article states no numeric headline. Verdict: no published
  number. On live total-return ETFs the published tilt did not
  beat PDP or 50/50.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_seasmlv.py
  - Spec: docs/specs/strategy_seasmlv.md
  - Source capture: docs/literature/ndw_2026_seasmlv/source.md

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.dirname(__file__))

from litscan_common import (  # noqa: E402
    algo_result_from_weights,
    drawdown_episodes,
    drifted_decision_weights,
    fmp_report,
    fmt_perf,
    load_etf,
    month_ends,
    names_from_tickers,
    perf,
    runner_simple_returns,
)

from algo import Algo  # noqa: E402

SEASMLV_MODE_REGISTRY = {
    "switch_drift": {
        "tickers": {"momentum": "PDP", "lowvol": "DVOL"},
        "params": {"schedule": "published", "reset": "seasonal"},
        "description": "70/30 Nov-Apr, 30/70 May-Oct, drift between the two switches.",
    },
    "switch_monthly": {
        "tickers": {"momentum": "PDP", "lowvol": "DVOL"},
        "params": {"schedule": "published", "reset": "monthly"},
        "description": "Same 70/30 schedule, weights reset every month-end. Not stated in the article.",
    },
    "reversed_drift": {
        "tickers": {"momentum": "PDP", "lowvol": "DVOL"},
        "params": {"schedule": "reversed", "reset": "seasonal"},
        "description": "Control: 30/70 in Nov-Apr and 70/30 in May-Oct.",
    },
    "static_7030": {
        "tickers": {"momentum": "PDP", "lowvol": "DVOL"},
        "params": {"schedule": "static70", "reset": "monthly"},
        "description": "Control: 70% PDP / 30% DVOL every month.",
    },
    "static_5050": {
        "tickers": {"momentum": "PDP", "lowvol": "DVOL"},
        "params": {"schedule": "static50", "reset": "monthly"},
        "description": "Control: 50/50, reset monthly.",
    },
    "pdp_hold": {
        "tickers": {"momentum": "PDP", "lowvol": "DVOL"},
        "params": {"schedule": "pdp", "reset": "monthly"},
        "description": "Buy-and-hold PDP on the common sample.",
    },
}

DATA_SOURCES = {
    "yahoo": ["PDP", "DVOL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv"],
}


def _mix(schedule: str, month: int) -> tuple[float, float]:
    strong = month in (11, 12, 1, 2, 3, 4)
    if schedule == "published":
        return (0.70, 0.30) if strong else (0.30, 0.70)
    if schedule == "reversed":
        return (0.30, 0.70) if strong else (0.70, 0.30)
    if schedule == "static70":
        return (0.70, 0.30)
    if schedule == "static50":
        return (0.50, 0.50)
    if schedule == "pdp":
        return (1.0, 0.0)
    raise ValueError(schedule)


def target_weights(index: pd.DatetimeIndex, schedule: str, reset: str) -> pd.DataFrame:
    """Decision-date target weights. Seasonal reset trades only at the
    April and October month-ends (the close before May and November).
    The mix for the coming month is the mix of the next session's month,
    so the October close sets the November mix.
    """
    me = list(month_ends(index))
    rows = []
    dates = []
    for i, dt in enumerate(me):
        nxt = me[i + 1] if i + 1 < len(me) else dt + pd.offsets.BDay(1)
        # The weight set at this close governs the following sessions,
        # whose calendar month is the next month once we are at a month-end.
        month = int(nxt.month) if nxt.month != dt.month else int((dt + pd.offsets.MonthBegin(1)).month)
        if reset == "seasonal" and dt.month not in (4, 10):
            continue
        w_pdp, w_dvol = _mix(schedule, month)
        rows.append({"PDP": w_pdp, "DVOL": w_dvol})
        dates.append(dt)
    if not rows:
        return pd.DataFrame(columns=["PDP", "DVOL"])
    return pd.DataFrame(rows, index=pd.DatetimeIndex(dates))


def decision_weights(prices: pd.DataFrame, schedule: str = "published", reset: str = "seasonal") -> pd.DataFrame:
    """Close-of-day drifted weights. A target dated t earns on t+1 via the runner."""
    px = prices[["PDP", "DVOL"]].dropna(how="any").sort_index()
    rets = px.pct_change()
    targets = target_weights(px.index, schedule, reset)
    return drifted_decision_weights(targets, rets)


def compute_returns(prices: pd.DataFrame, schedule: str = "published", reset: str = "seasonal") -> pd.Series:
    weights = decision_weights(prices, schedule, reset)
    result = algo_result_from_weights(prices, weights)
    return runner_simple_returns(result)


class SeasMLV(Algo):
    """Seasonal 70/30 PDP-DVOL tilt."""

    SELF_LOADING = True

    def __init__(self, mode: str = "switch_drift"):
        super().__init__()
        if mode not in SEASMLV_MODE_REGISTRY:
            raise ValueError(f"Unknown seasmlv mode: {mode}")
        self.mode = mode
        cfg = SEASMLV_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = SEASMLV_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = SeasMLV(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            prices_daily = load_etf(names_from_tickers(self.tickers))
        weights = decision_weights(prices_daily, **self.params)
        result = algo_result_from_weights(prices_daily, weights, initial_wealth)
        result.mode = self.mode
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-09) run() used to wrap the result in a bare SeasMLVResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print("SEASONAL MOMENTUM / LOW-VOL TILT — Nasdaq Dorsey Wright, 2026-11-05")
    print("No numeric CAGR/Sharpe/MaxDD in the article text. Live ETFs only.")
    print("=" * 78)
    px = load_etf(names_from_tickers(SEASMLV_MODE_REGISTRY["switch_drift"]["tickers"]))
    both = px[["PDP", "DVOL"]].dropna(how="any")
    print(f"Common PDP/DVOL sample: {both.index[0].date()} -> {both.index[-1].date()} n={len(both)}")
    for mode in SEASMLV_MODE_REGISTRY:
        res = SeasMLV.from_registry(mode).run(px)
        r = runner_simple_returns(res).dropna()
        print(f"{mode}: {fmt_perf(perf(r))}")
        if mode == "switch_drift":
            for ep in drawdown_episodes(r, 3):
                print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()
