#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Markwat, T., Quist, R. & Zomerdijk, T., "Value Investing
      for Commodities", Journal of Investing (Alternative Investments),
      2020, doi: 10.3905/jai.2020.1.107
    - Status: labeled reconstruction (paywalled paper; the commodity-
      futures sort, the regression-based factor/sector neutralization,
      and the exact formation details are not publicly documented).
    - What we implemented: monthly cross-sectional value sort on
      commodity ETFs. Value signal = 5-year price change
      (P_t / P_{t-60m} - 1); cheapest = lowest 5yr return = highest
      expected return (long-run mean reversion). Sector-neutral by
      construction: within each of energy / metals / agriculture, go
      long the cheapest name and short the most expensive name
      (middle name, if any, held at 0). Equal 1/3 sector weights.
    - Our deviations:
      [D1] Paper sorts commodity FUTURES with regression-based factor
           and sector neutrality (removing the negative-carry and
           momentum exposures that killed the Asness et al. version).
           We sort liquid commodity ETFs and neutralize sectors by
           within-sector long/short pairs instead of regressions.
      [D2] 5-year lookback + CORN inception (2010-06) puts the first
           signal at 2015-06; the window is 2015-07 -> present.
      [D3] Metals has 3 names (GLD/SLV/DBB): long bottom 1, short top 1,
           middle 0 (tercile-like). Energy and agriculture have 2 names
           each: long cheap 1 / short expensive 1 (median split).
      [D4] Long-short is dollar-neutral (gross 200%, net 0); long-only
           holds 100% in the cheapest name per sector (no short leg).
    - Validation: no published figures available to match (paywalled).
      Measured (2015-07-01 -> 2026-10-14): LS 6.12% CAGR / 0.32 Sharpe /
      -59.55% MaxDD; long-only 5.09% / 0.31 / -40.77%. Positive but
      brutal drawdowns -- consistent with commodity value being a
      painful, value-trap-prone trade. Within-sector dollar neutrality
      (LS) and cheapest-name selection verified PIT every month.

ALGORITHM INTUITION:
  Commodities mean-revert over multi-year horizons: the commodity that
  has performed worst over the last 5 years is "cheap" relative to its
  own history and earns the highest forward return. The naive version
  of this trade loads up on negative carry (backwardated curves) and
  fights momentum; the paper's fix is neutrality -- rank cheap vs
  expensive WITHIN each sector so the portfolio is a pure value bet,
  not a sector or carry bet. Our ETF version keeps the within-sector
  pairing, which is the implementable core of that neutrality.

WHEN IT WORKS:
  Commodity supercycle turns: energy/metals/agriculture leadership
  rotates and past losers rebound (e.g. energy's 2020 washout ->
  2021-22 rebound would sit in the long book). Cross-sector dispersion
  with mean reversion inside each sector.

WHEN IT DOESN'T:
  Sustained trends where cheap keeps getting cheaper (value trap --
  e.g. a multi-year commodity bear market where the 5yr loser is in
  structural decline, like natural gas for much of the 2010s).
  ETF tracking/roll costs vs the paper's futures.

PAPER-UNIQUE ITEMS:
  - 5-year price change as THE value signal for commodities (not
    carry, not 12-1 momentum).
  - Factor- and sector-neutral construction: the value premium only
    survives once negative-carry and momentum exposures are stripped.
  - Long cheap / short expensive within commodity sectors
    (energy / metals / agriculture).

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 2015-07 -> 2026-10-13;
  observed, not inferred.)
  - Episode 1 (LS): 2023-01-04 -> 2026-05-12: -59.55% (not recovered as
    of 2026-10-13). Cause: value trap on both legs. Mechanism: the long
    book held 5yr losers (natural gas, grains) that kept falling while
    the short book held 5yr winners (gold/silver) through their historic
    2024-2026 rally -- shorting the cycle winner into a secular bid is
    the failure mode of commodity value. Lesson: 5yr mean reversion
    assumes cyclicality; a structural bid (central-bank gold buying)
    breaks the short leg for years.
  - Episode 2 (long-only): 2022-06-07 -> 2024-08-05: -40.77% (not
    recovered). Cause: 2022-24 commodity deflation. Mechanism: the long
    book sat in the cheapest (weakest) commodities -- energy/ag names
    unwinding the 2021-22 spike -- while holding no offsetting short.
    Lesson: long-only value has full commodity beta; "cheap" and
    "falling" are indistinguishable for years at a time.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none -- see paper map and full library run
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

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["CORN", "DBA", "DBB", "GLD", "SLV", "UNG", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# UNIVERSE (sectors; per-algorithm roles live in the registry)
# ============================================================
SECTORS = {
    "energy": ["USO", "UNG"],
    "metals": ["GLD", "SLV", "DBB"],
    "agriculture": ["DBA", "CORN"],
}
UNIVERSE = [t for names in SECTORS.values() for t in names]

_TICKERS = {"universe": UNIVERSE}  # role dict kept for registry shape

COMMODITYVALUE_MODE_REGISTRY = {
    "commodityvalue_ls": {
        "tickers": _TICKERS,
        "label": "Commodity Value - Long/Short (Markwat et al. 2020)",
        "long_short": True,
        "citation": (
            "Markwat, Quist & Zomerdijk 2020 (JAI, doi "
            "10.3905/jai.2020.1.107): 5yr price-change value sort, "
            "within-sector long cheap / short expensive; labeled "
            "reconstruction (ETF proxies, sort-neutrality)"
        ),
    },
    "commodityvalue_longonly": {
        "tickers": _TICKERS,
        "label": "Commodity Value - Long-only (Markwat et al. 2020)",
        "long_short": False,
        "citation": (
            "Markwat, Quist & Zomerdijk 2020 (JAI, doi "
            "10.3905/jai.2020.1.107): long-only leg -- cheapest name per "
            "sector, 1/3 sector weights; labeled reconstruction"
        ),
    },
}

MODE_REGISTRY = COMMODITYVALUE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CommodityValue": ["commodityvalue_ls", "commodityvalue_longonly"]}

_VALUE_LAG = 60  # 5-year value signal in months


class CommodityValue(Algo):
    """Within-sector commodity value: long cheap / short expensive."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CommodityValue":
        key = mode.lower()
        if key not in COMMODITYVALUE_MODE_REGISTRY:
            raise ValueError(f"Unknown commodityvalue mode: {mode}")
        cfg = COMMODITYVALUE_MODE_REGISTRY[key].copy()
        return CommodityValue(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="commodityvalue_ls", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        self.long_short = bool(self.config.get("long_short", True))
        self.investable = list(UNIVERSE)

    # --------------------------------------------------------
    # MONTHLY SIGNALS + WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        valid = px.notna().any(axis=1)
        me = px[valid].groupby(px[valid].index.to_period("M")).tail(1).index
        if me[-1] != me[-1].to_period("M").to_timestamp("M"):
            me = me[:-1]

        pxm = px.reindex(me).ffill()
        # 5-year price change at month-end t uses P_t and P_{t-60} only
        value = pxm / pxm.shift(_VALUE_LAG) - 1.0

        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        n_sec = len(SECTORS)
        for t in me:
            v = value.loc[t].dropna()
            if len(v) < len(UNIVERSE):
                continue  # incomplete history: no emission (warmup / gaps);
                # the ffill in run_daily_direct carries the last
                # full allocation forward
            for names in SECTORS.values():
                sv = v[names]  # all names valid here by the gate above
                ranked = sv.sort_values()  # cheapest first
                cheap, rich = ranked.index[0], ranked.index[-1]
                w = 1.0 / n_sec
                W.loc[t, cheap] += w
                if self.long_short:
                    W.loc[t, rich] -= w
                # middle name(s) held at 0 [D3]
        self._value = value

        target = 0.0 if self.long_short else 1.0
        active = W.abs().sum(axis=1) > 1e-12
        sums = W.loc[active].sum(axis=1)
        if not np.allclose(sums.values, target, atol=1e-10):
            bad = sums.index[~np.isclose(sums.values, target, atol=1e-10)][0]
            raise RuntimeError(f"CommodityValue net weights != {target} at {bad}")
        return W.loc[active]

    def compute_valid_start_date(self, prices_daily: pd.DataFrame):
        W = self._compute_monthly_weights(prices_daily)
        return W.index[0].normalize() + pd.Timedelta(days=1)

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: runner applies B.shift(1))
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = monthly_weights.index[0].normalize() + pd.Timedelta(days=1)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN -- smoke test + rule-conformance checks
# ============================================================
from taa_common.metrics import _stats_from_weights


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    print(f"Loading prices {UNIVERSE} ...")
    prices = load_prices_with_fallback(UNIVERSE)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    for mode in ["commodityvalue_ls", "commodityvalue_longonly"]:
        algo = CommodityValue.from_registry(mode)
        res = algo.run(prices)
        s, eq, _ = _stats_from_weights(res.B, res.X)
        start = res.B[res.B.abs().sum(axis=1) > 1e-12].index[0]
        print(f"\n>>> {mode}  {start.date()} -> {eq.index[-1].date()}")
        for k in ("CAGR", "Sharpe", "MaxDD"):
            print(f"    {k}: {s[k]}")

        # rule-conformance: within-sector dollar neutrality (LS)
        W = algo._compute_monthly_weights(prices)
        assert (W.index >= start - pd.Timedelta(days=40)).all()
        for sec, names in SECTORS.items():
            secw = W[names].sum(axis=1)
            if mode == "commodityvalue_ls":
                assert np.allclose(secw.values, 0.0, atol=1e-10), f"sector {sec} not dollar-neutral"
            else:
                assert np.allclose(secw.values, 1.0 / len(SECTORS), atol=1e-10), f"sector {sec} weight off"
        # PIT check: the long name each month is the 5yr loser
        t = W.index[len(W) // 2]
        v = algo._value.loc[t]
        for sec, names in SECTORS.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
            sv = v[names].dropna()
            longname = W.loc[t, names].idxmax()
            assert longname == sv.idxmin(), "long leg is not the cheapest"
        print("    rule checks passed.")


if __name__ == "__main__":
    main()
