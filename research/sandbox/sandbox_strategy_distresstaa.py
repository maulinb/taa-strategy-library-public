#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DISTRESSED TAA SELECTION — distance to historical max drawdown
(Allocate Smartly redux, 13 July 2026). Negative-control protocol.

At each month-end, rank sleeves by how close their current drawdown is
to the worst drawdown they have experienced so far
(current / worst, both negative, so the ratio is in [0, 1]). Fill Y
equal slots with the sleeves whose ratio is at least X. Slots that
are not filled earn the average sleeve return, not cash. The worst
drawdown is the worst observed up to that month-end.

SOURCE:
  - Article: 'Investing in "Distressed" TAA Strategies (Redux)',
    Allocate Smartly, 13 July 2026.
    https://allocatesmartly.com/investing-in-distressed-taa-strategies-redux/
    (text read 2026-11-08).
  - Replication status: LABELED PROTOCOL ADAPTATION on the same frozen
    eight-sleeve substitute as sandbox_strategy_eqcurve.py. Not the
    Allocate Smartly 100+ panel. Sleeve tickers come from
    FROZEN_SLEEVE_CONFIG, passed into build_sleeves. The root GEM,
    60/40, permanent, and sector engines are not imported (§4.1
    step 6). They are full strategies, not a sleeve return this
    selector can rank.
  - What was implemented: ratio = current_drawdown / worst_drawdown_so_far,
    using the equity curve through the decision month-end only. Headline
    X=0.50 and Y=3, the corner the article says shows a small benefit
    (3 or more slots, and a low distance threshold). Frozen before this
    run. A sleeve must have calib_months of history before it can be
    ranked. The published protocol uses 20 years, so the headline
    calib is 240 months. On this sleeve panel that leaves a short
    window, because the sleeves themselves only start once GLD exists
    (2004) and the slowest sleeve lookback is satisfied. A 60-month
    calibration mode is printed and labeled as NOT the published
    protocol. Unfilled slots earn the equal-weight return of the
    sleeves that have finished calibration.
  - Deviations: (D1) Eight local sleeves, not 100+. (D2) No extra
    switching cost. The article omits it too and says real results
    would be worse. (D3) Lagged DTB3 inside the sleeves, not their
    T-bill series. (D4) No single published CAGR/Sharpe/MaxDD; the
    article's conclusion is qualitative (small benefit, and when any
    sleeve is distressed the others tend to rebound too).
  - Published conclusion: limited evidence. Distressed sleeves
    cluster, and the rebound is market-wide rather than specific to
    the sleeve that is near its own worst drawdown.

ALGORITHM INTUITION:
  The bet being tested — and, in the article, mostly rejected — is
  that a strategy sitting near the worst loss it has ever had is
  about to recover, so you should own that one. Empty slots do not
  go to cash. They earn the average strategy, because the question
  is whether the distressed names beat their peers, not whether
  timing the market with cash helps.

WHEN IT WORKS:
  If the most-drawn-down sleeves rebound more than the others next
  month, and they do it one at a time so a 3-slot book is not just
  a pile of the same trade. The article finds a small benefit only
  when Y is at least 3 and X is low, and then says the rebound shows
  up in the non-distressed sleeves as well.

WHEN IT DOESN'T:
  In a vol spike, many sleeves hit the screen together and the book
  is several copies of the same stress. Most months nothing qualifies,
  so the book is just the average sleeve and the rule did nothing.
  A 20-year warmup on a short ETF history also means the headline
  window here is too short to support the article's 1990-2026 claim.

PAPER-UNIQUE ITEMS:
  - Score: current drawdown divided by the worst drawdown known so
    far. Not an absolute drawdown cutoff.
  - Headline: X=0.50, Y=3, 240-month calibration.
  - Unfilled slots: average eligible sleeve, not cash.
  - Pool: frozen eight-sleeve substitute.
  - The 60-month mode is a labeled sensitivity.

DRAWDOWN ANATOMY:
  (observed):
  Headline X=0.50, Y=3, 240-month calibration only has data from
  2025-12-01 to 2026-11-06 (n=236), because the sleeves themselves
  start once GLD exists. The runner print on that window is CAGR
  4.45%, Sharpe 0.63, MaxDD -6.67%. The earlier sleeve-return book
  on the same dates was CAGR 3.65%, Sharpe 0.54, MaxDD -6.64%.
  See the spec for which number is which.
  Equal-weight sleeves on those dates: CAGR 4.12%, Sharpe 0.433,
  MaxDD -7.28%. A higher Sharpe and a lower return, on eleven months.
  The labeled 60-month sensitivity (2010-12-01 to 2026-11-06) loses
  to the equal-weight pool: CAGR 6.48% vs 9.00%, Sharpe 0.871 vs
  1.018, MaxDD -14.37% vs -15.75%.
  Verdict: the published 20-year protocol is too short here to
  compare with the article's 1990-2026 heatmaps. The longer
  sensitivity agrees with "little incremental benefit." No single
  published CAGR.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_distresstaa.py
  - Spec: docs/specs/strategy_distresstaa.md
  - Source capture: docs/literature/allocatesmartly_2026_distresstaa/source.md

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

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.dirname(__file__))

from litscan_common import (  # noqa: E402
    FROZEN_SLEEVE_CONFIG,
    SECTORS9,
    SLEEVE_NAMES,
    algo_result_from_weights,
    build_sleeves,
    cash_simple_from_panel,
    drawdown_episodes,
    fmp_report,
    fmt_perf,
    load_etf,
    month_ends,
    perf,
    runner_simple_returns,
    sleeve_price_names,
    tbill_daily,
)

from algo import Algo  # noqa: E402

DISTRESSTAA_MODE_REGISTRY = {
    "x50_y3_y20": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"x": 0.50, "slots": 3, "calib_months": 240, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Headline: ratio >= 50%, 3 slots, 20-year calibration. Published corner, not a search.",
    },
    "x70_y3_y20": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"x": 0.70, "slots": 3, "calib_months": 240, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Stricter distance, still Y=3 and 20 years. Not the headline.",
    },
    "x50_y3_m60": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"x": 0.50, "slots": 3, "calib_months": 60, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "LABELED SENSITIVITY: 60-month calibration. Not the published 20-year protocol.",
    },
}

DATA_SOURCES = {
    "yahoo": ["SPY", "TLT", "GLD", "QQQ", "EFA", "IEF", "SHY", *SECTORS9],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv", "data/litscan_20261108_fred.csv"],
}


def _ratios(sleeves: pd.DataFrame) -> pd.DataFrame:
    """Month-end distance-to-worst-drawdown. History through that date only."""
    me = month_ends(sleeves.index)
    out = {}
    counts = {}
    for name in sleeves.columns:
        r = sleeves[name].dropna()
        eq = (1.0 + r).cumprod()
        # Drawdown path uses only data up to each date by construction of cummax/cummin.
        dd = eq / eq.cummax() - 1.0
        worst = dd.cummin()
        ratio = (dd / worst).where(worst < 0)
        level = ratio.reindex(me)
        # Month-ends with at least one return, cumulative, known at that date.
        hist = pd.Series(1, index=month_ends(r.index)).cumsum()
        out[name] = level
        counts[name] = hist.reindex(me)
    return pd.DataFrame(out), pd.DataFrame(counts)


def compute_returns(prices: pd.DataFrame, x: float = 0.50, slots: int = 3, calib_months: int = 240) -> pd.Series:
    sleeves = build_sleeves(prices)[list(SLEEVE_NAMES)]
    ratio, hist = _ratios(sleeves)
    me = ratio.index
    # Daily portfolio. Decision at month-end t applies strictly after t.
    idx = sleeves.index
    out = np.full(len(idx), np.nan)
    pos = pd.DatetimeIndex(me).searchsorted(idx, side="left") - 1
    sval = sleeves.to_numpy(dtype=float)
    names = list(sleeves.columns)
    for i, j in enumerate(pos):
        if j < 0:
            continue
        dt = me[j]
        eligible = []
        for name in names:
            h = hist.at[dt, name]
            if np.isfinite(h) and h >= calib_months and np.isfinite(sval[i, names.index(name)]):
                eligible.append(name)
        if len(eligible) < len(names):
            # Headline pool is the full frozen set. Do not start on a subset.
            continue
        ratios = ratio.loc[dt, eligible].astype(float)
        ranked = ratios[ratios >= x].sort_values(ascending=False)
        picked = list(ranked.index[:slots])
        k = len(picked)
        all_ret = float(np.nanmean([sval[i, names.index(n)] for n in eligible]))
        if k == 0:
            out[i] = all_ret
        else:
            sel = float(np.mean([sval[i, names.index(n)] for n in picked]))
            out[i] = (k / slots) * sel + ((slots - k) / slots) * all_ret
    r = pd.Series(out, index=idx, name=f"x{x:.2f}_y{slots}_c{calib_months}")
    r.attrs["sleeves"] = sleeves
    return r


def decision_weights(
    prices: pd.DataFrame,
    x: float = 0.50,
    slots: int = 3,
    calib_months: int = 240,
    sleeves: dict | None = None,
) -> pd.DataFrame:
    """ETF weights decided at the month-end. Forward-filled. No inner shift.

    The distress rank uses each sleeve's history through that month-end.
    The book is the blend of those sleeves' month-end targets.
    """
    book = sleeves if sleeves is not None else FROZEN_SLEEVE_CONFIG
    sleeves = build_sleeves(prices, book)
    targets = sleeves.attrs["targets"]
    ratio, hist = _ratios(sleeves)
    cols = sorted({c for frame in targets.values() for c in frame.columns})
    rows = []
    idx = []
    names = list(book)
    for dt in ratio.index:
        eligible = []
        for name in names:
            history = hist.at[dt, name]
            frame = targets[name]
            if np.isfinite(history) and history >= calib_months and dt in frame.index:
                eligible.append(name)
        if len(eligible) < len(names):
            continue
        ratios = ratio.loc[dt, eligible].astype(float)
        ranked = ratios[ratios >= x].sort_values(ascending=False)
        picked = list(ranked.index[:slots])

        def row_of(name, when=dt):
            return targets[name].loc[when].reindex(cols).fillna(0.0)

        equal = sum(row_of(name) for name in eligible) / float(len(eligible))
        if not picked:
            mix = equal
        else:
            selected = sum(row_of(name) for name in picked) / float(len(picked))
            k = len(picked)
            mix = (k / slots) * selected + ((slots - k) / slots) * equal
        rows.append(mix)
        idx.append(dt)
    if not rows:
        empty = pd.DataFrame(columns=cols)
        empty.attrs["sleeves"] = sleeves
        return empty
    monthly = pd.DataFrame(rows, index=pd.DatetimeIndex(idx), columns=cols)
    daily = pd.DataFrame(np.nan, index=sleeves.index.union(monthly.index), columns=cols)
    daily.loc[monthly.index] = monthly
    daily = daily.sort_index().ffill()
    daily.attrs["sleeves"] = sleeves
    return daily


class DistressTAA(Algo):
    """Distressed-sleeve selector on the frozen substitute panel."""

    SELF_LOADING = True

    def __init__(self, mode: str = "x50_y3_y20"):
        super().__init__()
        if mode not in DISTRESSTAA_MODE_REGISTRY:
            raise ValueError(f"Unknown distresstaa mode: {mode}")
        self.mode = mode
        cfg = DISTRESSTAA_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = DISTRESSTAA_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = DistressTAA(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        need = sleeve_price_names(self.params["sleeves"])
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            ensure_cache("litscan_20261108_fred.csv")
            prices_daily = load_etf(need)
            rate = tbill_daily(prices_daily.index)
        elif "DTB3" in prices_daily.columns:
            rate = cash_simple_from_panel(prices_daily, prices_daily.index)
        else:
            rate = tbill_daily(prices_daily.index)
        weights = decision_weights(prices_daily, **self.params)
        sleeves = weights.attrs.get("sleeves")
        if weights.empty or len(weights.index) == 0 or weights.shape[1] == 0:
            anchor = "SPY" if "SPY" in prices_daily.columns else prices_daily.columns[0]
            weights = pd.DataFrame({anchor: np.nan}, index=prices_daily.index)
        result = algo_result_from_weights(
            prices_daily, weights, initial_wealth, cash_simple=rate.reindex(weights.index)
        )
        result.mode = self.mode
        result.sleeves = sleeves
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-09) run() used to wrap the result in a bare DistressResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print('DISTRESSED TAA — Allocate Smartly redux, 2026-07-13 (negative control)')
    print("No single published CAGR. Headline X=0.50, Y=3, 20-year calibration.")
    print("Pool is the frozen 8-sleeve substitute. The 20-year window will be short.")
    print("=" * 78)
    need = sleeve_price_names(FROZEN_SLEEVE_CONFIG)
    px = load_etf(need)
    for mode in DISTRESSTAA_MODE_REGISTRY:
        res = DistressTAA.from_registry(mode).run(px)
        r = runner_simple_returns(res).dropna()
        print(f"{mode}: {fmt_perf(perf(r))}")
        if len(r) >= 5:
            # (2026-11-09) run() never exposed .sleeves — the old wrapper
            # had no such attribute, so this block raised AttributeError
            # and main() could never finish it. Rebuild the sleeves from
            # the same panel with the same builder the weights use.
            sleeves = build_sleeves(px)[list(SLEEVE_NAMES)]
            avg = sleeves.reindex(r.index).mean(axis=1)
            print(f"  equal-weight sleeves on same dates: {fmt_perf(perf(avg.dropna()))}")
            if mode == "x50_y3_y20":
                for ep in drawdown_episodes(r, 3):
                    print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()
