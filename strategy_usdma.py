#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
USD-Strength Moving-Average Cross-Asset Timing.

SOURCE:
  - Saved: docs/literature/web/usdma-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Paper/site: Quantpedia — "Evaluating Long-Term Performance of Equities,
    Bonds, and Commodities Relative to Strength of the US Dollar"
    (~2025; URL:
    https://quantpedia.com/evaluating-long-term-performance-of-equities-bonds-and-commodities-relative-to-strength-of-the-us-dollar/)
  - Replication status: LABELED RECONSTRUCTION. The post's page could not be
    fetched in full (fetch timeout, Oct 2026), so the reconstruction is built
    from the task specification plus the post's summary as indexed: USD
    strength is measured against moving averages (the post tests a long and a
    short MA variant), and weak-dollar regimes favor risk assets (long
    equities / short commodities spread positive under weak USD, significantly
    negative under strong USD).
  - What we implemented: binary regime at month-end. Dollar proxy = UUP
    (Invesco DB US Dollar Index Bullish, tradable DXY proxy). Strong dollar
    (UUP close >= 252-trading-day SMA, the long-MA variant emphasized by the
    post's 12-month results) -> defensive 50% IEF / 50% GLD (bonds/gold).
    Weak dollar (UUP < SMA) -> risk-on 100% SPY.
  - Validation: no single published CAGR/Sharpe/MaxDD figure to validate
    against (the post reports spread-portfolio directionality, not a
    tradable strategy return). See data/usdma_validation.csv for our
    measured stats.
  - Our deviations:
    D1. MA length: 12-month (252d) SMA chosen as the long-MA variant; the
        post also tests a short-MA variant whose exact length could not be
        verified (page fetch failed). If the post's short variant is
        intended, this mode is the long-variant specification.
    D2. The post studies directional spreads (long equities/short
        commodities); we implement a binary long-only regime switch, which
        is the task's specified interpretation, not the post's exact
        spread construction.
    D3. Defensive leg 50/50 IEF/GLD is the task's "bonds/gold" reading; the
        post's spread #2 implies long Treasuries under strong USD but does
        not prescribe a bond/gold mix.
    D4. UUP starts 2007-02 (inception); the post uses a longer DXY history.
        Backtest therefore starts ~2008-02.

ALGORITHM INTUITION:
  A strong dollar is a global risk-off signature: it tightens financial
  conditions abroad, pressures dollar-denominated commodity prices, and
  usually coincides with flight-to-quality flows into Treasuries. The rule
  is a single regime filter — don't fight the dollar. When UUP rides above
  its 12-month average the dollar trend is intact and we sit in the two
  assets that historically absorb dollar-strength stress (intermediate
  Treasuries for the rates bid, gold for the safe-haven bid). When the
  dollar rolls below its average, headwinds lift and we go full equity
  beta. The bet: USD trend is a slow, persistent regime variable, so a
  long MA gives few, deliberate switches.

WHEN IT WORKS:
  Prolonged dollar trends with aligned cross-asset behavior: 2014-2016
  dollar bull market (strong-dollar defense avoided equity chop while
  bonds/gold held up); 2022 (dollar surged with the rate shock — defensive
  leg sidestepped the equity drawdown, though duration also suffered).
  [inferred from strategy type — update with observed]

WHEN IT DOESN'T:
  Dollar/asset correlations break down: 2020 (dollar spiked then collapsed
  while both bonds and gold whipsawed); periods where a strong dollar
  coexists with strong US equities (late-cycle US exceptionalism — the
  filter sits defensive while SPY grinds higher, pure opportunity cost).
  Gold's 50% weight hurts when real rates spike (2022: gold fell with
  everything despite dollar strength). [inferred from strategy type]

PAPER-UNIQUE ITEMS:
  - Single-indicator regime switch (UUP vs 252d SMA) — no equity momentum,
    no volatility filter; the dollar alone drives the switch.
  - Defensive leg is a fixed 50/50 IEF/GLD blend rather than cash: the
    strategy is never in T-bills, so it earns carry in both regimes.
  - Differentiated from strategy_fx_safehaven.py (safe-haven currency
    momentum basket) and strategy_fxequity.py (FX carry/equity mix): those
    trade currencies themselves; this uses the dollar only as a
    cross-asset regime signal.

DRAWDOWN ANATOMY (observed 2008-02-29 -> 2026-10-13):
  - Episode: 2011 debt-ceiling / euro crisis: peak 2011-08-01 ->
    trough 2011-11-25 (-20.6%) -> recovered 2013-02-19. Worst episode.
    Cause: whipsaw / correlation breakdown.
    Mechanism: the dollar filter kept the book risk-on (SPY) into the
    August 2011 shock — UUP only cleared its 252d average after the
    damage — then sat in the 50/50 IEF/GLD defense while gold slid
    through late 2011 and equities rebounded without it. Slow regime
    filter + a defensive leg that itself drew down.
    Recovery: ~15 months. Lesson: a 12-month dollar average is late to
    fast shocks; the defense needs its own trend filter if gold/IEF
    roll over.
    [observed]
  - Episode: 2008 GFC (two legs): 2008-06-17 -> trough 2008-07-15
    (-15.0%), recovered 2008-09-29; then 2008-10-10 -> trough
    2008-11-03 (-15.5%), recovered 2008-12-12.
    Cause: grinding bear with countertrend rallies.
    Mechanism: early-2008 dollar weakness held the strategy in SPY
    through the first leg; the defense engaged mid-crisis and cushioned
    the second leg (bonds/gold both bid in late 2008).
    Recovery: quick per leg. Lesson: the filter's value is regime
    persistence — it paid in the sustained strong-dollar phase of
    late 2008, not at the turning points.
    [observed]
  - Non-episode worth noting: 2020 COVID crash and 2022 bear produced no
    top-4 drawdown — the dollar spiked with the 2020 panic (defense
    engaged) and stayed strong through 2022's equity drawdown.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this file — row
    to be added by the map maintainer; search "usdma")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/usdma_validation.csv (written by __main__)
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GLD", "IEF", "SPY", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "usdma_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # risk-on asset (weak dollar)
    "bond": "IEF",  # defensive: intermediate Treasuries
    "gold": "GLD",  # defensive: gold
    "dollar": "UUP",  # regime signal only (never held)
}

# ============================================================
# USDMA MODE REGISTRY
# ============================================================
USDMA_MODE_REGISTRY = {
    "usdma": {
        "tickers": _TICKERS,
        "label": "USD-strength MA timing: weak USD -> SPY; strong USD -> 50/50 IEF/GLD",
        "ma_window": 252,  # 12-month SMA of UUP (long-MA variant)
        "def_bond_w": 0.5,
        "def_gold_w": 0.5,
        "citation": (
            "Quantpedia (US-dollar strength vs MAs): UUP >= 252d SMA -> "
            "defensive 50% IEF / 50% GLD; UUP < 252d SMA -> 100% SPY. "
            "Labeled reconstruction — MA variant and bond/gold mix per "
            "documented assumptions."
        ),
    },
}

MODE_REGISTRY = USDMA_MODE_REGISTRY


class USDMATiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "USDMATiming":
        key = mode.lower()
        if key not in USDMA_MODE_REGISTRY:
            raise ValueError(f"Unknown USDMATiming mode: {mode}")
        cfg = USDMA_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return USDMATiming(
            tickers=tickers,
            mode=key,
            ma_window=kwargs.pop("ma_window", cfg.get("ma_window", 252)),
            def_bond_w=kwargs.pop("def_bond_w", cfg.get("def_bond_w", 0.5)),
            def_gold_w=kwargs.pop("def_gold_w", cfg.get("def_gold_w", 0.5)),
            **kwargs,
        )

    def __init__(self, tickers, mode="usdma", ma_window=252, def_bond_w=0.5, def_gold_w=0.5, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.ma_window = int(ma_window)
        self.def_bond_w = float(def_bond_w)
        self.def_gold_w = float(def_gold_w)
        self.equity = self.tickers["equity"]
        self.bond = self.tickers["bond"]
        self.gold = self.tickers["gold"]
        self.dollar = self.tickers["dollar"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = {self.equity, self.bond, self.gold, self.dollar}
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _compute_monthly_weights(self, px_daily):
        dol_clean = px_daily[self.dollar].dropna()
        ma_clean = dol_clean.rolling(self.ma_window).mean()
        ma = ma_clean.reindex(px_daily.index)
        dol = px_daily[self.dollar]

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        cols = sorted(set(px_daily.columns))
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = ma.dropna().index.min()
        if pd.isna(first_valid):
            return B

        for rdate in months:
            if rdate < first_valid:
                continue
            # Last daily observation on or before month-end (no lookahead)
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            s = dol.loc[d]
            m = ma.loc[d]
            if not (np.isfinite(s) and np.isfinite(m)):
                continue
            if s < m:
                B.loc[rdate, self.equity] = 1.0  # weak dollar -> risk-on
            else:
                B.loc[rdate, self.bond] = self.def_bond_w  # strong dollar -> defensive
                B.loc[rdate, self.gold] = self.def_gold_w

        # Trim pre-history: no weights before first valid signal
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"USDMATiming weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in USDMA_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = USDMATiming.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "usdma_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
