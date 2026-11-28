#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

PAUL NOVELL'S TACTICAL BOND STRATEGY — AllocateSmartly bottom-up batch
-----------------------------------------------------------------------
Novell's dual-momentum-style tactical bond rotation over a broad basket
of bond asset classes.

Rules (AllocateSmartly's tracked version — FULLY SPECIFIED):
  At the close on the last trading day of month M, compute the 6-month
  total return of each bond asset:
    SHY, IEF, TLT (short/intermediate/long US Treasuries),
    TIP (TIPS), LQD (US corporate), HYG (US high yield),
    BNDX (international aggregate), EMB (emerging market bonds).
  Select the 3 assets with the highest 6-month return. For each selected
  asset, if its 6-month return is BOTH positive AND greater than the
  6-month return of BIL (3-month US Treasuries), allocate 1/3 of the
  portfolio at the close; otherwise allocate that 1/3 sleeve to cash.
  Hold positions until the final trading day of the following month;
  rebalance the entire portfolio monthly regardless of signal changes.
  Signals computed at month-end apply to the following month
  (no lookahead).

CITATIONS:
  - AllocateSmartly, "Paul Novell's Tactical Bond Strategy"
    (https://allocatesmartly.com/paul-novells-tactical-bond-strategy/):
    rules, gotchas, and end notes (AS version vs Paul's original).
  - Paul Novell, "TAA Bond Strategy on AllocateSmartly"
    (https://investingforaliving.us/2017/01/18/taa-bond-strategy-on-allocatesmartly/).

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 6-month returns are computable for
    every universe asset and the BIL hurdle (runner trims to first
    position).

ASSUMPTIONS (flagged):
  - A1: month-end close / same-day execution with the BIL hurdle, i.e.
    the AllocateSmartly-tracked version. Paul's original used 4-week
    trading + next-day execution with a pure zero hurdle (his
    backtesting-software limitation; he prefers the AS version).
  - A2: actual ETF inception dates only — no BWX-for-BNDX substitution
    (that substitution only matters for 1970s history; our window is
    real ETF data). BNDX (inception May 2013) is the binding constraint.
  - A3: per the AS gotcha, any weight signaled for SHY is executed as
    cash (BIL), the 3-month UST rate proxy. Cash itself is BIL.
  - A4: if fewer than 3 universe assets have a valid 6-month return in
    a given month (data gap), the missing sleeves go to cash so rows
    always sum to 1.0.

SOURCE:
  - Paper/site: AllocateSmartly, "Paul Novell's Tactical Bond Strategy" (tracked version); Paul Novell, "TAA Bond Strategy on AllocateSmartly" (investingforaliving.us, 2017)
  - URL: https://allocatesmartly.com/paul-novells-tactical-bond-strategy/
  - Status: verified replication (rules fully specified; includes AS's documented gotchas)
  - What we implemented: Monthly top-3 of 8 bond ETFs (SHY/IEF/TLT/TIP/LQD/HYG/BNDX/EMB) by 6-month total return; each 1/3 sleeve held only if its 6m return is BOTH > 0 AND > 6m BIL return, else that sleeve to cash (BIL). SHY signals executed as cash per the AS gotcha. Signals at month-end apply the following month.
  - Our deviations: AS-tracked version (Paul's original used 4-week trading + next-day execution with a pure zero hurdle); real ETF inceptions only (BNDX May 2013 binds the start).
  - Validation: AS tracks the strategy live; our window is real-ETF-constrained — compare directionally. (See also Bond UI1/Bond-COMP, the related Novell-framework strategies.)
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

ALGORITHM INTUITION:
  Bets that bond-sector momentum persists at a 6-month horizon and that an absolute-momentum gate (positive AND beating cash) keeps the strategy out of bond bear markets. Relative momentum picks the strongest sectors; the dual hurdle means it only owns bonds when bonds are actually working — otherwise it parks in T-bills. The SHY-as-cash gotcha reflects that short Treasuries are economically cash.

WHEN IT WORKS:
  Trending credit/rates regimes — long credit rallies (2009-2019) where HYG/LQD/EMB take turns leading, and the strategy rotates among them while the hurdle keeps it invested. Clean sector rotation with low whipsaw.

WHEN IT DOESN'T:
  Correlated bond selloffs (2022): when every sector fails the dual hurdle simultaneously, it goes 100% cash — correct defense, but it then needs each sector's 6m return to repair before re-entering, causing a slow, lagged re-entry. Also underperforms in flat, low-dispersion bond markets where the top-3 churn without edge.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: AS-tracked month-end/same-day execution (original: 4-week + next-day, zero hurdle); real ETF inceptions (BNDX 2013 start). Replication status: verified on rules including AS gotchas. Key parameters from source: top-3, 6-month lookback, dual hurdle (> 0 AND > BIL), SHY executed as cash.

DRAWDOWN ANATOMY:
  - Episode: 2022: went defensive but re-entered slowly
    Cause: correlated bond bear, then lagged re-entry
    Mechanism: The dual hurdle correctly pushed all three sleeves to cash as every sector's 6m return went negative — but the same 6-month window meant re-entry required half a year of repaired returns, missing the early part of the bond recovery.
    Recovery: As 6m windows rolled past the shock.
    Lesson: Absolute-momentum gates protect well and re-enter slowly; the 6m formation is the cost of the filter. Don't expect V-shaped re-entry from a 6m system.
    [inferred from filter construction; needs review]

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
    "yahoo": ["BIL", "BNDX", "EMB", "HYG", "IEF", "LQD", "SHY", "SPY", "TIP", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# NOVELL TACTICAL BOND MODE REGISTRY
# ============================================================
NOVELLTACTICALBOND_MODE_REGISTRY = {
    "novelltacticalbond_standard": {
        "label": "Novell Tactical Bond (top-3, 6m, BIL hurdle)",
        # Per-algorithm ticker roles — the single place to update tickers.
        # "universe"/"cash_proxies" stay role-less lists (never merged).
        "tickers": {"hurdle_asset": "BIL", "cash_asset": "BIL"},
        "universe": ["SHY", "IEF", "TLT", "TIP", "LQD", "HYG", "BNDX", "EMB"],
        "top_n": 3,
        "lookback_months": 6,
        "cash_proxies": ["SHY"],  # SHY signals executed as cash (AS gotcha)
        "citation": (
            "AllocateSmartly 'Paul Novell's Tactical Bond Strategy': "
            "monthly top-3 by 6m return, each sleeve 1/3 only if 6m "
            "return > 0 AND > 6m BIL return, else cash; SHY -> cash."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NovellTacticalBond": ["novelltacticalbond_standard"]}


# ============================================================
# NOVELL TACTICAL BOND
# ============================================================
class NovellTacticalBond(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str = "novelltacticalbond_standard", **kwargs) -> "NovellTacticalBond":
        key = mode.lower()

        if key not in NOVELLTACTICALBOND_MODE_REGISTRY:
            raise ValueError(f"Unknown NovellTacticalBond registry mode: {mode}")

        cfg = NOVELLTACTICALBOND_MODE_REGISTRY[key].copy()

        return NovellTacticalBond(
            universe=kwargs.pop("universe", cfg["universe"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            cash_proxies=kwargs.pop("cash_proxies", cfg["cash_proxies"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        universe,
        top_n=3,
        lookback_months=6,
        cash_proxies=None,
        mode="novelltacticalbond_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 2, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.hurdle_asset = tickers["hurdle_asset"]
        self.cash_asset = tickers["cash_asset"]
        self.universe = list(universe)
        self.top_n = int(top_n)
        self.lookback_months = int(lookback_months)
        self.cash_proxies = set(cash_proxies or [])
        self.mode = mode

        self.all_assets = sorted(set(self.universe) | {self.hurdle_asset, self.cash_asset})
        self.investable = sorted(set(self.universe) | {self.cash_asset})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        # 6-month returns need (lookback_months + 1) month-end prices.
        need = self.lookback_months + 1
        firsts = []
        for asset in self.all_assets:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(
                    f"{asset} has only {len(s)} valid monthly observations; "
                    f"at least {need} required for {self.lookback_months}m returns."
                )
            firsts.append(s.index[need - 1])

        # groupby(...).tail(1) preserves the datetime index, so max(firsts)
        # is already a Timestamp (the last trading day of the month).
        return max(firsts)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        ret_n = prices_m.pct_change(self.lookback_months)
        hurdle = ret_n[self.hurdle_asset]

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)
        sleeve = 1.0 / self.top_n

        for date in prices_m.index:
            hurdle_ret = hurdle.loc[date]
            r = ret_n.loc[date, self.universe].dropna()
            if pd.isna(hurdle_ret) or r.empty:
                # Insufficient history: no position (warmup).
                continue

            row = pd.Series(0.0, index=self.investable)
            ranked = r.nlargest(self.top_n).index.tolist()

            for asset in ranked:
                asset_ret = r.loc[asset]
                passes = (asset_ret > 0) and (asset_ret > hurdle_ret)
                if passes and asset not in self.cash_proxies:
                    row[asset] += sleeve
                else:
                    # Fails the absolute-momentum filter (or is SHY,
                    # executed as cash per the AS gotcha): sleeve to cash.
                    row[self.cash_asset] += sleeve

            # A4: missing sleeves (data gaps) also go to cash.
            row[self.cash_asset] += (self.top_n - len(ranked)) * sleeve

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly NovellTacticalBond weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(
                    f"Daily NovellTacticalBond weights do not sum to 1.0. First bad date: {bad_dates[0]}"
                )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation vs source anchors
# ============================================================
def main():
    from utils_plotting import compute_stats

    mode = "novelltacticalbond_standard"
    cfg = NOVELLTACTICALBOND_MODE_REGISTRY[mode]
    tickers = sorted(set(cfg["universe"]) | {cfg["tickers"]["hurdle_asset"], cfg["tickers"]["cash_asset"]})

    print(f"\n>>> Running: {mode}")
    prices = yf.download(tickers + ["SPY"], start="2012-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = NovellTacticalBond.from_registry(mode)
    res = algo.run(prices[tickers])

    # Registry sanity: first active daily weight row sums to 1.0
    active = res.B.sum(axis=1) > 1e-12
    first_active = res.B.loc[active]
    print(f"First active weight date: {first_active.index[0].date()}, sum = {first_active.iloc[0].sum():.10f}")

    # Runner convention: B is decision-aligned; shift(1)
    # for next-day execution (same-day = 1-day lookahead).
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    rets = rets.loc[active]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%}"
    )

    # (1) Monthly correlation with equities (SPY). AS anchor: 0.19.
    strat_m = month_end(equity[equity.notna().any(axis=1)], "last").pct_change().dropna()
    spy_m = month_end(prices["SPY"], "last").pct_change().dropna()
    corr = strat_m.corr(spy_m.reindex(strat_m.index))
    print(f"Monthly correlation with SPY: {corr:.3f} (AS: 0.19)")

    # (2) vs each constituent buy-and-hold over the same window.
    # AS claim: strategy beats all on raw return except EMB,
    # and all on Sharpe except BNDX.
    print("\nConstituent comparison (same window, buy-and-hold):")
    print(f"{'asset':>6} {'CAGR':>8} {'Sharpe':>7} | strat wins (ret / sharpe)")
    for t in cfg["universe"]:
        bh = prices[t].loc[equity.index]
        bh_eq = (1 + bh.pct_change(fill_method=None).fillna(0)).cumprod()
        s = compute_stats(bh_eq)
        w_ret = "YES" if stats["CAGR"] > s["CAGR"] else "no "
        w_sh = "YES" if stats["Sharpe"] > s["Sharpe"] else "no "
        print(f"{t:>6} {s['CAGR']:>7.2%} {s['Sharpe']:>7.2f} | {w_ret} / {w_sh}")


if __name__ == "__main__":
    main()
