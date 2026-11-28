#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SURFING THE EQUITY CURVE — independent sleeve trend gates
(Allocate Smartly, 11 May 2026). Negative-control protocol.

Split capital equally across a fixed pool of sleeves. At each month-end,
a sleeve stays on for the next month only if the short moving average of
its equity curve is above the long moving average. Otherwise that slot
earns T-bills. Sleeves are gated independently. This is not a
winner-takes-all selector.

SOURCE:
  - Article: "Surfing the Equity Curve: Using Trend-Following to Switch
    Strategies On and Off", Allocate Smartly, 11 May 2026.
    https://allocatesmartly.com/surfing-the-equity-curve-using-trend-following-to-switch-strategies-on-and-off/
    (text read 2026-11-08).
  - Replication status: LABELED PROTOCOL ADAPTATION. The article's
    100+ Allocate Smartly sleeve panel is not in this repo. The pool
    is the frozen eight-sleeve substitute in litscan_common.build_sleeves
    (SPY/TLT/GLD/QQQ 10-month SMA, GEM on SPY/EFA, 60/40, permanent
    portfolio, 12-month top-3 sectors). Those are real daily returns,
    not a geometric split of a monthly number. The sleeve tickers
    live in FROZEN_SLEEVE_CONFIG and are passed in. strategy_gem.py,
    the permanent-portfolio file, and the sector-rotation files are
    not imported: §4.1 step 6 treats `from strategy_x import Engine`
    as a sign the variant belongs in that file, and those classes
    return their own AlgoResult rather than a sleeve this gate can
    turn off.
  - What was implemented: month-end equity-curve SMA. Headline is 6/12,
    the single cell the article says beat the average sleeve on UPI and
    then calls likely noise. It was frozen before this backtest. The
    gate at month-end t uses the equity curve through t and applies to
    sessions after t, through the next month-end. Off slots earn lagged
    DTB3. An absolute-momentum variant (trailing X-month sleeve return
    > 0) is included because the article tests that too.
  - Deviations: (D1) Eight local sleeves, not 100+ Allocate Smartly
    strategies, and not their 1973 start. (D2) No extra on/off
    transaction cost. The article also omits that friction and says
    real results would be worse. (D3) The article's heatmaps are not
    transcribed as a single CAGR/Sharpe/MaxDD. There is no one
    headline number to match. (D4) Cash is lagged DTB3/252, not the
    article's T-bill series.
  - Published conclusion (qualitative): no MA pair beat the average
    strategy on Sharpe; max drawdown improved because cash has no
    drawdown; the lone 6/12 UPI win is described as likely luck.
    This build is a negative control.

ALGORITHM INTUITION:
  A strategy whose equity curve is below its own long average is
  treated as off, the way a trend follower treats a market below its
  average. Each sleeve makes that decision alone, and the investor
  still owns every slot — the off slots are just in T-bills. The
  article's point is that doing this across a whole library does not
  improve risk-adjusted results.

WHEN IT WORKS:
  If sleeves' equity curves trend cleanly and the off periods really
  are the drawdowns. The article does not find that in general. A
  longer moving-average pair stays invested more (they report 69% to
  96% invested) and hurts the return less.

WHEN IT DOESN'T:
  Whipsaw around the averages, and any sample where T-bills lag the
  sleeves. The article finds every simple MA pair and every absolute-
  momentum window failed to beat the average strategy on Sharpe, and
  that the one 6/12 UPI improvement is the sort of single cell you
  get from a heatmap. Switching costs, which are not charged here,
  would make it worse.

PAPER-UNIQUE ITEMS:
  - Independent binary gate. Not a top-N selector and not a
    trailing-Sharpe rank.
  - Headline windows: 6-month vs 12-month equity-curve SMA.
  - Absolute momentum: trailing return > 0, separate modes.
  - Off slot: T-bills, not "stay at the last weight".
  - Pool: frozen eight-sleeve substitute. Documented in the spec.
  - Decision at month-end, effect the next session. No synthetic daily
    returns.

DRAWDOWN ANATOMY:
  (observed, 6/12 gate, substitute panel):
  1. 2020-02-19 to 2020-03-20, -15.75%, recovered 2020-07-20.
     A monthly gate cannot exit a three-week crash. Same depth as
     the ungated equal-weight sleeves.
  2. 2018-10-01 to 2018-12-24, -9.91%, recovered 2019-08-08.
  3. 2011-07-22 to 2011-08-08, -8.84%, recovered 2012-08-10.
  Headline 2006-12-01 to 2026-11-06: CAGR 7.20%, vol 8.11%,
  Sharpe 0.898, MaxDD -15.75%. Equal-weight sleeves on the same
  dates: CAGR 8.46%, Sharpe 0.942, MaxDD -15.75%. Every other
  gate in the file also has a lower Sharpe than the ungated pool.
  Verdict: agrees with the article's negative conclusion on this
  substitute panel. No published CAGR to match. The article's
  100+ panel is not in the repo.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_eqcurve.py
  - Spec: docs/specs/strategy_eqcurve.md
  - Source capture: docs/literature/allocatesmartly_2026_eqcurve/source.md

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

EQCURVE_MODE_REGISTRY = {
    "ma_6_12": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"rule": "ma", "fast": 6, "slow": 12, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Headline negative control: 6-month vs 12-month equity-curve SMA.",
    },
    "ma_3_12": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"rule": "ma", "fast": 3, "slow": 12, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Shorter gate, 3 vs 12. Not selected after the fact.",
    },
    "ma_12_24": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"rule": "ma", "fast": 12, "slow": 24, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Slower gate, 12 vs 24.",
    },
    "abs_12": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"rule": "abs", "fast": 12, "slow": 12, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Absolute momentum: trailing 12-month sleeve return > 0.",
    },
    "abs_6": {
        "tickers": {"panel": "SLEEVE_PANEL"},
        "params": {"rule": "abs", "fast": 6, "slow": 6, "sleeves": FROZEN_SLEEVE_CONFIG},
        "description": "Absolute momentum: trailing 6-month sleeve return > 0.",
    },
}

DATA_SOURCES = {
    "yahoo": ["SPY", "TLT", "GLD", "QQQ", "EFA", "IEF", "SHY", *SECTORS9],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv", "data/litscan_20261108_fred.csv"],
}


def _month_end_state(sleeve: pd.Series, rule: str, fast: int, slow: int) -> pd.Series:
    r = sleeve.dropna()
    eq = (1.0 + r).cumprod()
    me = month_ends(r.index)
    level = eq.reindex(me).ffill()
    if rule == "ma":
        fast_m = level.rolling(fast).mean()
        slow_m = level.rolling(slow).mean()
        valid = fast_m.notna() & slow_m.notna()
        state = pd.Series(np.where(valid, (fast_m > slow_m).astype(float), np.nan), index=level.index)
    elif rule == "abs":
        trail = level / level.shift(fast) - 1.0
        state = pd.Series(np.where(trail.notna(), (trail > 0).astype(float), np.nan), index=level.index)
    else:
        raise ValueError(rule)
    return state


def _apply_state(sleeve: pd.Series, state: pd.Series, cash: pd.Series) -> pd.Series:
    """State at month-end t governs sessions strictly after t."""
    idx = sleeve.index
    me = pd.DatetimeIndex(state.index)
    flags = state.to_numpy(dtype=float)
    out = np.full(len(idx), np.nan)
    pos = me.searchsorted(idx, side="left") - 1
    sval = sleeve.to_numpy(dtype=float)
    cval = cash.reindex(idx).to_numpy(dtype=float)
    for i, j in enumerate(pos):
        if j < 0 or not np.isfinite(flags[j]):
            continue
        out[i] = sval[i] if flags[j] == 1.0 else cval[i]
    return pd.Series(out, index=idx)


def decision_weights(
    prices: pd.DataFrame,
    rule: str = "ma",
    fast: int = 6,
    slow: int = 12,
    sleeves: dict | None = None,
) -> pd.DataFrame:
    """Equal-weight of the eight sleeve targets. A sleeve whose gate is off is cash.

    The gate at month-end t is the decision. B is that mix, forward-filled.
    There is no inner shift.
    """
    book = sleeves if sleeves is not None else FROZEN_SLEEVE_CONFIG
    sleeves = build_sleeves(prices, book)
    targets = sleeves.attrs["targets"]
    cols = sorted({c for frame in targets.values() for c in frame.columns})
    pieces = []
    for name in book:
        state = _month_end_state(sleeves[name], rule, fast, slow)
        tw = targets[name]
        rows = []
        idx = []
        for dt in tw.index:
            if dt not in state.index or not np.isfinite(state.loc[dt]):
                continue
            if float(state.loc[dt]) == 1.0:
                row = tw.loc[dt].reindex(cols).fillna(0.0)
            else:
                row = pd.Series(0.0, index=cols)
                row["CASH"] = 1.0
            rows.append(row)
            idx.append(dt)
        if rows:
            pieces.append(pd.DataFrame(rows, index=pd.DatetimeIndex(idx)))
    if len(pieces) < len(book):
        empty = pd.DataFrame(columns=cols)
        empty.attrs["sleeves"] = sleeves
        return empty
    common = pieces[0].index
    for piece in pieces[1:]:
        common = common.intersection(piece.index)
    if len(common) == 0:
        empty = pd.DataFrame(columns=cols)
        empty.attrs["sleeves"] = sleeves
        return empty
    mix = sum(piece.reindex(common) for piece in pieces) / float(len(pieces))
    daily = pd.DataFrame(np.nan, index=sleeves.index.union(mix.index), columns=cols)
    daily.loc[mix.index] = mix
    daily = daily.sort_index().ffill()
    daily.attrs["sleeves"] = sleeves
    return daily


def compute_returns(prices: pd.DataFrame, rule: str = "ma", fast: int = 6, slow: int = 12) -> pd.Series:
    sleeves = build_sleeves(prices)
    cash = tbill_daily(sleeves.index)
    gated = []
    for name in SLEEVE_NAMES:
        state = _month_end_state(sleeves[name], rule, fast, slow)
        gated.append(_apply_state(sleeves[name], state, cash))
    panel = pd.concat(gated, axis=1)
    # Common sample: no sleeve is zero-filled through another sleeve's warmup.
    r = panel.mean(axis=1, skipna=False)
    r.name = f"{rule}_{fast}_{slow}"
    r.attrs["sleeves"] = sleeves
    r.attrs["gated"] = panel
    return r


class EqCurve(Algo):
    """Independent equity-curve gates on a frozen sleeve panel."""

    SELF_LOADING = True

    def __init__(self, mode: str = "ma_6_12"):
        super().__init__()
        if mode not in EQCURVE_MODE_REGISTRY:
            raise ValueError(f"Unknown eqcurve mode: {mode}")
        self.mode = mode
        cfg = EQCURVE_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = EQCURVE_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = EqCurve(mode=mode)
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

        (2026-11-09) run() used to wrap the result in a bare EqCurveResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print("EQUITY-CURVE GATES — Allocate Smartly, 2026-05-11 (negative control)")
    print("No single published CAGR. Conclusion: gates do not beat the average sleeve.")
    print("Pool is a frozen 8-sleeve substitute, not the Allocate Smartly library.")
    print("=" * 78)
    need = sleeve_price_names(FROZEN_SLEEVE_CONFIG)
    px = load_etf(need)
    headline = EqCurve.from_registry("ma_6_12").run(px)
    headline_rets = runner_simple_returns(headline).dropna()
    # (2026-11-09) run() never exposed .sleeves — the old wrapper had no
    # such attribute, so this line raised AttributeError and main() could
    # never finish. Rebuild the sleeves from the same panel with the same
    # builder the weights use.
    sleeves = build_sleeves(px).dropna(how="any")
    avg = sleeves.mean(axis=1)
    # Compare on the headline's dates only.
    avg_w = avg.reindex(headline_rets.index).dropna()
    print("equal-weight sleeves on headline dates: " + fmt_perf(perf(avg_w)))
    for mode in EQCURVE_MODE_REGISTRY:
        res = EqCurve.from_registry(mode).run(px) if mode != "ma_6_12" else headline
        r = runner_simple_returns(res).dropna()
        print(f"{mode}: {fmt_perf(perf(r))}")
        if mode == "ma_6_12":
            for ep in drawdown_episodes(r, 3):
                print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()
