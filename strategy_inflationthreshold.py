#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Valadkhani, A., O'Mahony, M. & Marashdeh, H.,
      "Inflation Threshold Sector Rotation", Journal of Investing
      (Alternative Investments), 2025, doi: 10.3905/jai.2025.1.244
    - Status: LABELED RECONSTRUCTION. The paper is paywalled; only the
      headline facts are public: nine US sectors each have a specific
      annual-inflation threshold in the 1.14%-3.44% band; below its
      threshold a sector benefits from inflation, above it the effect
      reverses. The exact per-sector thresholds, the sector definitions,
      and the portfolio construction are NOT publicly documented.
    - What we implemented: 9 Select Sector SPDRs, each assigned a
      threshold linearly interpolated across the published band
      (see THRESHOLDS below). Monthly CPI YoY (FRED CPIAUCSL, 1-month
      publication lag) is compared to each sector's threshold: sectors
      with inflation below their threshold get 2x weight (tailwind),
      sectors above get 0.5x (headwind), normalized to sum to 1.0.
      Monthly rebalance.
    - Our deviations:
      [D1] Per-sector thresholds are INTERPOLATED, not from the paper:
           np.linspace(1.14, 3.44, 9), assigned to sectors in a
           documented economic-sensitivity order (utilities lowest --
           hurt first by inflation; energy highest -- benefits most).
           The ordering itself is our judgment, flagged here.
      [D2] Tilt sizes (2x / 0.5x) are our construction choice; the paper
           does not publish its weighting scheme.
      [D3] "Annual inflation" = CPI YoY %; at a month-end signal date M
           only CPI through M-1 is knowable (released mid-M+1), so the
           signal uses CPI_{M-1} / CPI_{M-13} - 1.
      [D4] When inflation is above ALL thresholds (e.g. 2022, >3.44%),
           every sector is 0.5x and the portfolio is effectively
           equal-weight; when below all, effectively equal-weight too.
    - Validation: not validatable against published numbers (paywalled;
      no public figures). Measured (1999-01-04 -> 2026-10-14): 9.37%
      CAGR / 0.55 Sharpe / -52.98% MaxDD. Tilt direction matches the
      threshold rule every sampled month; 2022-06 (inflation above all
      thresholds) correctly collapses to ~equal-weight.

ALGORITHM INTUITION:
  Inflation is not uniformly good or bad for equities -- each sector
  has a tipping point. Below its threshold, a sector's pricing power
  and nominal earnings grow with inflation (tailwind); above it, input
  costs, discount rates, or regulation overwhelm the benefit
  (headwind). The bet is cross-sectional: own the sectors whose
  personal inflation speed limit has not been breached, underweight
  the ones that have, and let the threshold map -- not a single
  bull/bear inflation call -- do the rotating.

WHEN IT WORKS:
  Inflation regimes that sit inside the 1.14%-3.44% band, where the
  cross-section of thresholds actually discriminates (e.g. 2.5%
  inflation: energy/materials/industrials in tailwind, utilities/
  staples in headwind). Gradual inflation drifts that move sectors
  across their thresholds one at a time.

WHEN IT DOESN'T:
  Inflation far outside the band (2021-22 >3.44%: all headwind, no
  discrimination; 2009-2015 <1.5%: all tailwind). Deflationary crashes
  where every sector falls together. The interpolated thresholds and
  the 2x/0.5x tilts are our choices, not the paper's -- threshold
  misplacement directly mis-ranks sectors.

PAPER-UNIQUE ITEMS:
  - Sector-SPECIFIC inflation thresholds (not one market-wide
    inflation regime): nine distinct tipping points from 1.14% to 3.44%.
  - The asymmetry: below-threshold inflation HELPS the sector, above
    it HURTS -- the same inflation print is a tailwind for one sector
    and a headwind for another.
  - Everything else here (interpolation, ordering, 2x/0.5x tilts) is
    reconstruction, flagged [D1]/[D2].

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 1999-01 -> 2026-10-13;
  observed, not inferred.)
  - Episode 1: 2007-10-09 -> 2009-03-09: -52.98% (recovered 2011-02-14).
    Cause: GFC. Mechanism: the strategy is always ~100% long equity
    sectors; sector tilts (2x/0.5x) only reshape which sectors lead the
    fall. No threshold configuration survives a -50% market when every
    sector's earnings collapse together. Lesson: this is a relative-
    return strategy; its drawdowns ARE the market's drawdowns.
  - Episode 2: 2020-01-17 -> 2020-03-23: -41.47% (recovered 2020-11-24).
    Cause: COVID crash. Mechanism: same -- full equity beta into a
    liquidity selloff; the inflation-threshold tilts are a slow-moving
    cross-sectional signal and cannot react to a 5-week crash.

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

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": ["CPIAUCSL"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# 9 Select Sector SPDRs in threshold order (lowest threshold first).
# [D1]: thresholds = linspace(1.14, 3.44, 9); the sector ORDER is our
# economic-sensitivity judgment (labeled reconstruction): regulated /
# defensive sectors trip first, energy last.
SECTORS = ["XLU", "XLP", "XLV", "XLY", "XLK", "XLF", "XLI", "XLB", "XLE"]
THRESHOLDS = dict(zip(SECTORS, np.linspace(1.14, 3.44, len(SECTORS)) / 100.0, strict=False))

_TICKERS = {"sectors": SECTORS}

INFLATIONTHRESHOLD_MODE_REGISTRY = {
    "inflationthreshold": {
        "tickers": _TICKERS,
        "label": "Inflation Threshold Sector Rotation (Valadkhani et al. 2025; labeled reconstruction)",
        "w_tailwind": 2.0,
        "w_headwind": 0.5,
        "citation": (
            "Valadkhani, O'Mahony & Marashdeh 2025 (JAI, doi "
            "10.3905/jai.2025.1.244): sector-specific inflation thresholds "
            "1.14%-3.44%; overweight inflation < threshold, underweight "
            "inflation > threshold. Labeled reconstruction: per-sector "
            "thresholds interpolated, ordering and 2x/0.5x tilts are ours."
        ),
    },
}

MODE_REGISTRY = INFLATIONTHRESHOLD_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"InflationThreshold": ["inflationthreshold"]}


def _load_cpi_yoy() -> pd.Series:
    """Monthly CPI YoY (decimal), month-end stamped, via shared cache."""
    from data_loader import load_fred_series

    cpi = load_fred_series(
        "CPIAUCSL",
        cache_path=os.path.join(HERE, "data", "fred_cache.csv"),
    )
    if cpi is None:
        raise RuntimeError("CPIAUCSL unavailable from data/fred_cache.csv")
    cpi = cpi.astype(float).dropna()
    cpi.index = pd.to_datetime(cpi.index)
    cpi.index = cpi.index.to_period("M").to_timestamp("M")
    # fred_cache.csv is a DAILY panel: load_fred_series ffill()s the monthly
    # observation across every day of the month, so the month-end conversion
    # above collapses ~30 daily rows onto one label. Values within a month
    # are identical (one ffilled observation), so keep the last row per
    # month — and do it BEFORE the 12m shift below, so shift(12) means
    # 12 months, not 12 daily rows. Without this, .loc[month] returns a
    # Series and float() raises "cannot convert the series" (Nov 10 run).
    cpi = cpi[~cpi.index.duplicated(keep="last")]
    cpi = cpi.sort_index()
    return cpi / cpi.shift(12) - 1.0


class InflationThreshold(Algo):
    """Rotate across 9 sectors by sector-specific inflation thresholds."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "InflationThreshold":
        key = mode.lower()
        if key not in INFLATIONTHRESHOLD_MODE_REGISTRY:
            raise ValueError(f"Unknown inflationthreshold mode: {mode}")
        cfg = INFLATIONTHRESHOLD_MODE_REGISTRY[key].copy()
        return InflationThreshold(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="inflationthreshold", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        self.investable = list(SECTORS)
        self.w_tailwind = float(self.config.get("w_tailwind", 2.0))
        self.w_headwind = float(self.config.get("w_headwind", 0.5))

    # --------------------------------------------------------
    # MONTHLY SIGNALS + WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        valid = px.notna().any(axis=1)
        me = px[valid].groupby(px[valid].index.to_period("M")).tail(1).index
        # Gap-aware trailing-month hygiene (ported from strategy_jpmduration
        # [R7], fixed 2026-10-13): drop the last calendar month ONLY when its
        # last trading day is more than 3 days before the calendar month-end
        # (a genuinely partial month). A complete month ending on a Friday
        # (e.g. Oct 2026: last trade Fri 10/30, calendar end Sat 10/31)
        # must be KEPT -- the old exact-equality check dropped every such
        # month, leaving stale prior-month weights via ffill.
        last = me[-1]
        cal_end = last.to_period("M").to_timestamp("M")
        if (cal_end - last).days > 3:
            me = me[:-1]

        yoy = _load_cpi_yoy()
        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        tilt = pd.DataFrame(1.0, index=me, columns=self.investable)
        for t in me:
            # [D3]: at signal month-end M, latest knowable CPI is M-1
            known = (t.to_period("M") - 1).to_timestamp("M")
            try:
                pi = float(yoy.loc[known])
            except KeyError:
                continue  # no CPI yet: no emission (warmup)
            if not np.isfinite(pi):
                continue
            for s in SECTORS:
                tau = THRESHOLDS[s]
                if pi < tau:
                    tilt.loc[t, s] = self.w_tailwind
                elif pi > tau:
                    tilt.loc[t, s] = self.w_headwind
            W.loc[t] = tilt.loc[t] / tilt.loc[t].sum()
        self._tilt = tilt
        self._yoy_signal = yoy

        active = W.sum(axis=1) > 1e-12
        W = W.loc[active]
        sums = W.sum(axis=1)
        if not np.allclose(sums.values, 1.0, atol=1e-10):
            bad = W.index[~np.isclose(sums.values, 1.0, atol=1e-10)][0]
            raise RuntimeError(f"InflationThreshold weights do not sum to 1.0 at {bad}")
        return W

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
def _stats_from_weights(B, X):
    from utils_plotting import compute_stats

    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    first = B[B.sum(axis=1) > 1e-12].index[0]
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return compute_stats(eq), eq, rets


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    print(f"Loading prices {SECTORS} ...")
    prices = load_prices_with_fallback(SECTORS)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    algo = InflationThreshold.from_registry("inflationthreshold")
    res = algo.run(prices)
    s, eq, _ = _stats_from_weights(res.B, res.X)
    start = res.B[res.B.sum(axis=1) > 1e-12].index[0]
    print(f"\n>>> inflationthreshold  {start.date()} -> {eq.index[-1].date()}")
    for k in ("CAGR", "Sharpe", "MaxDD"):
        print(f"    {k}: {s[k]}")

    # rule-conformance: tilt direction matches the threshold rule
    W = algo._compute_monthly_weights(prices)
    tilt = algo._tilt.loc[W.index]
    yoy = algo._yoy_signal
    for t in [W.index[0], W.index[len(W) // 2], W.index[-1]]:
        known = (t.to_period("M") - 1).to_timestamp("M")
        pi = float(yoy.loc[known])
        for sec in SECTORS:
            tau = THRESHOLDS[sec]
            got = tilt.loc[t, sec]
            want = 2.0 if pi < tau else 0.5 if pi > tau else 1.0
            assert got == want, f"tilt wrong at {t} for {sec}"
    print("    tilt direction matches thresholds on sampled months.")
    # spot check: 2022 (inflation > all thresholds) is ~equal-weight
    w2022 = W.loc["2022-06"]
    assert np.allclose(w2022.values, 1.0 / 9, atol=1e-6), "2022-06 should be ~equal-weight (all headwind)"
    print("    2022-06 all-headwind -> equal-weight: OK")
    print("    rule checks passed.")


if __name__ == "__main__":
    main()
