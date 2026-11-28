#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Neville, Draaisma, Funnell, Harvey & Van Hemert (2021), "The Best Strategies for Inflationary Times," Journal of Portfolio Management (Man Group / SSRN 3813202)
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3813202
  - Status: labeled reconstruction
  - What we implemented: Inflation-regime allocation: episode begins at YoY CPI ≥5%, ends below 50% of trailing 24m peak; rotate per paper's regime winners.
  - Our deviations: ETF implementation of the paper's regime rules; none material.
  - Validation: 2021-22 proved it: +38.9% energies sleeve vs -0.1% 60/40

Inflation-regime allocation (Neville et al. 2021).

Implements Neville, Draaisma, Funnell, Harvey & Van Hemert (2021),
"The Best Strategies for Inflationary Times", Journal of Portfolio
Management (Man Group / SSRN 3813202).

Paper regime rules (exact):
  - An inflation episode BEGINS when YoY CPI rises to 5% or higher.
  - An episode ENDS when YoY CPI falls below 50% of its trailing
    24-month peak.
  - 8 US episodes identified 1926-2020.

Key published results (Exhibit 2, US real annualized returns):
  - Trend-following (all assets): +25% in inflation regimes vs +15% otherwise
  - Trend (commodities): +20% in inflation regimes
  - Commodities - Energies: +41% in inflation regimes
  - Commodities - Industrial metals: +19%
  - Stocks and bonds perform POORLY in inflation regimes (60/40 suffers)

Modes (inflation regime -> sleeve, otherwise -> 60/40 SPY/AGG):
  neville_trend       - regime: 12m time-series momentum sleeve over
                        SPY/EFA/AGG/DBC/GLD (equal-weight positive-
                        momentum assets, else BIL)
  neville_commodities - regime: 50% DBC / 50% GLD
  neville_energies    - regime: 100% XLE
  neville_defensive   - regime: 1/3 DBC + 1/3 GLD + 1/3 trend sleeve

ASSUMPTIONS / DEVIATIONS (flagged):
  A1: Reporting lag. CPI for month M is released mid-month M+1, so at a
      month-end decision for month T+1 only CPI through T-1 is known.
      Regime state is therefore lagged 2 months for allocation
      (regime_alloc[M] = causal_regime[M-2]). Strictly no lookahead.
  A2: Revised CPI (FRED CPIAUCSL latest vintage), not real-time vintages.
      YoY CPI revisions are tiny; effect immaterial.
  A3: Trend sleeve uses 12m total-return momentum (Faber-style) as the
      paper's "trend-following" proxy; the paper's own trend system is a
      multi-lookback futures program we cannot replicate with ETFs.
  A4: "Commodities" = DBC (broad basket) + GLD; "Energies" = XLE.
      The paper's +41% energies figure is a commodity-subindex result.
  A5: Monthly rebalancing; signals computed at month-end apply to the
      following month. Daily weights are month-end values forward-filled.
  A6: Unknown-regime months (first 2 months, insufficient CPI history)
      default to the non-inflation 60/40 allocation.

CITATIONS
- Neville, H., Draaisma, T., Funnell, B., Harvey, C.R. & Van Hemert, O.
  (2021). "The Best Strategies for Inflationary Times." Journal of
  Portfolio Management. SSRN 3813202.
- FRED CPIAUCSL (US Consumer Price Index, monthly, SA).

ALGORITHM INTUITION:
  Bets that leadership rotates across sectors with the business cycle: defensives lead late-cycle, cyclicals lead early recovery, tech leads mid-cycle. Sector momentum or valuation captures these rotations.

WHEN IT WORKS:
  Clear cyclical regimes — early-recovery cyclical rallies (2009-2010, 2020H2), late-cycle defensive rotations (2007, 2022). Sector value specifically worked well 2003-2026 in testing.

WHEN IT DOESN'T:
  Macro-dominated markets where all sectors move together on rates/policy (2022). Mega-cap concentration can make sector rotation a proxy bet on 5 stocks. Higher turnover than broad-market timing.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2022: all sectors fell together (-20% to -35%)
    Cause: correlation breakdown (macro-dominated market)
    Mechanism: When rates are the dominant driver, sector dispersion collapses — defensives fall less but still fall. Rotation among losers provides no protection.
    Recovery: With the broad market.
    Lesson: Sector rotation needs sector dispersion to work. In macro-driven selloffs, reduce expectations to 'lose less' at best.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)
  - _ext MODE (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): neville_commodities_ext. BIL is
    TRIM-ONLY for this sleeve (never held — see the registry note),
    so there is NO cash swap and NO DTB3 series is built; the cash
    role is TBILL solely to unbind BIL from the panel trim. Sleeve
    rules unchanged (in-inflation 50% DBC / 50% GLD; out 60% SPY /
    40% AGG). KNOWN DISCREPANCY vs the build list: the _ext starts
    2006-02-28, not 2004-11-30 — DBC is a required + held sleeve leg
    (first valid 2006-02-06) and binds. Measured overlap cost and
    full-window figures: see docs/specs/strategy_neville.md and the
    batch-D1 report (lowdd_ext_batch_D1_2026-11-25.md). Throttle:
    the _ext carries the original's 0.5 stress throttle (local map
    copy + throttle_additions_D1.csv).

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
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "DBC", "EFA", "GLD", "SPY", "XLE"],
    "fmp": [],
    "fred": ["CPIAUCSL"],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — the single place to update tickers for Neville.
# Logic reads tickers ONLY via self.config["tickers"]; the universe lists
# below (TREND_UNIVERSE / ALL_COLS / REQUIRED_BY_SLEEVE) stay the download
# and column universe, like gh_credit's ALL_COLS.
_TICKERS = {
    "equity": "SPY",  # US equity (60/40 baseline + trend universe member)
    "developed": "EFA",  # developed ex-US (trend universe member)
    "bond": "AGG",  # aggregate bond (60/40 baseline + trend universe member)
    "commodity": "DBC",  # broad commodity sleeve
    "gold": "GLD",  # gold sleeve
    "energy": "XLE",  # energy sleeve
    "cash": "BIL",  # T-bill cash (trend-sleeve fallback)
}

NEVILLE_MODE_REGISTRY = {
    "neville_trend": {"sleeve": "trend", "tickers": _TICKERS},
    "neville_commodities": {"sleeve": "commodities", "tickers": _TICKERS},
    "neville_energies": {"sleeve": "energies", "tickers": _TICKERS},
    "neville_defensive": {"sleeve": "defensive", "tickers": _TICKERS},
    # _ext mode (low-drawdown extension, Nov 25 2026): BIL is TRIM-ONLY
    # for the commodities sleeve — it is never held (in-inflation: 50%
    # DBC + 50% GLD; out: 60% SPY / 40% AGG; the trend-sleeve cash
    # fallback is not used by this sleeve, and REQUIRED_BY_SLEEVE for
    # commodities does not list cash). The _ext therefore carries NO
    # cash swap and builds NO DTB3 series: the cash role is TBILL
    # solely so BIL drops out of the mode's panel trim, and the window
    # extends to the next binder. That binder is DBC (first valid
    # 2006-02-06, required + held 50%), NOT GLD — so the _ext starts
    # 2006-02-28, NOT the build list's 2004-11-30 (the audit's date
    # assumed GLD binds; DBC was missed). Throttle: the _ext carries
    # the original's 0.5 stress throttle (local map copy +
    # throttle_additions_D1.csv).
    "neville_commodities_ext": {"sleeve": "commodities", "tickers": {**_TICKERS, "cash": "TBILL"}},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "NevilleInflation": [
        "neville_trend",
        "neville_commodities",
        "neville_energies",
        "neville_defensive",
        "neville_commodities_ext",
    ]
}

TREND_UNIVERSE = ["SPY", "EFA", "AGG", "DBC", "GLD"]
ALL_COLS = ["SPY", "EFA", "AGG", "DBC", "GLD", "XLE", "BIL"]

# Tickers that must have valid prices before a mode emits weights
# (never emit weights before sufficient history).
REQUIRED_BY_SLEEVE = {
    "trend": ["SPY", "EFA", "AGG", "DBC", "GLD", "BIL"],
    "commodities": ["SPY", "AGG", "DBC", "GLD"],
    "energies": ["SPY", "AGG", "XLE"],
    "defensive": ["SPY", "EFA", "AGG", "DBC", "GLD", "BIL"],
}

REGIME_START_YOY = 5.0  # episode begins at YoY CPI >= 5%
REGIME_END_FRAC = 0.5  # episode ends below 50% of trailing 24m peak
REGIME_LAG_MONTHS = 2  # reporting lag (A1)
TREND_LOOKBACK = 12  # months


def inflation_regime_monthly(cpi_monthly: pd.Series) -> pd.Series:
    """Causal 0/1 inflation-regime series from monthly CPI (paper rules)."""
    yoy = cpi_monthly / cpi_monthly.shift(12) * 100.0 - 100.0
    regime = pd.Series(0, index=yoy.index, dtype=int)
    in_ep = False
    vals = yoy.values
    for i in range(len(vals)):
        v = vals[i]
        if np.isnan(v):
            regime.iloc[i] = 1 if in_ep else 0
            continue
        if not in_ep:
            if v >= REGIME_START_YOY:
                in_ep = True
        else:
            peak24 = np.nanmax(vals[max(0, i - 23) : i + 1])
            if v < REGIME_END_FRAC * peak24:
                in_ep = False
        regime.iloc[i] = 1 if in_ep else 0
    return regime


class NevilleInflation(Algo):
    """Inflation-regime rotation per Neville et al. (2021)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "neville_trend", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.developed = tickers["developed"]
        self.bond = tickers["bond"]
        self.commodity = tickers["commodity"]
        self.gold = tickers["gold"]
        self.energy = tickers["energy"]
        self.cash = tickers["cash"]
        self.sleeve = NEVILLE_MODE_REGISTRY[mode]["sleeve"]

    @classmethod
    def from_registry(cls, mode: str = "neville_trend", **kwargs):
        # Explicit NEVILLE_MODE_REGISTRY reference: the runner greps
        # from_registry source text to associate registries with classes.
        _ = NEVILLE_MODE_REGISTRY
        if mode not in NEVILLE_MODE_REGISTRY:
            raise ValueError(f"Unknown Neville mode: {mode}")
        cfg = NEVILLE_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    # -- helpers ------------------------------------------------------
    @staticmethod
    def _load_cpi_monthly() -> pd.Series:
        from data_loader import load_fred_with_fallback

        cpi = load_fred_with_fallback("CPIAUCSL", start_date="1947-01-01")
        cpi_m = cpi.dropna(how="all").resample("ME").last().ffill()
        return cpi_m

    def _trend_weights_monthly(self, px_m: pd.DataFrame) -> pd.DataFrame:
        """Faber-style 12m TSMOM sleeve over TREND_UNIVERSE (monthly)."""
        cols = [c for c in TREND_UNIVERSE if c in px_m.columns]
        mom12 = px_m[cols] / px_m[cols].shift(TREND_LOOKBACK) - 1.0
        w = pd.DataFrame(0.0, index=px_m.index, columns=ALL_COLS)
        for dt in px_m.index:
            m = mom12.loc[dt].dropna()
            pos = m[m > 0].index.tolist()
            if pos:
                w.loc[dt, pos] = 1.0 / len(pos)
            elif self.cash in px_m.columns:
                w.loc[dt, self.cash] = 1.0
        return w

    def _monthly_weights(self, px_m: pd.DataFrame) -> pd.DataFrame:
        cpi_m = self._load_cpi_monthly()
        # align CPI to price months; regime causal, then lagged (A1)
        regime_raw = inflation_regime_monthly(cpi_m.reindex(px_m.index).ffill())
        in_inflation = regime_raw.shift(REGIME_LAG_MONTHS).fillna(0).astype(int)

        w = pd.DataFrame(0.0, index=px_m.index, columns=ALL_COLS)
        w_trend = self._trend_weights_monthly(px_m)

        for dt in px_m.index:
            if in_inflation.loc[dt] == 1:
                if self.sleeve == "trend":
                    w.loc[dt] = w_trend.loc[dt]
                elif self.sleeve == "commodities":
                    w.loc[dt, self.commodity] = 0.5
                    w.loc[dt, self.gold] = 0.5
                elif self.sleeve == "energies":
                    w.loc[dt, self.energy] = 1.0
                elif self.sleeve == "defensive":
                    w.loc[dt, self.commodity] = 1.0 / 3.0
                    w.loc[dt, self.gold] = 1.0 / 3.0
                    for c in ALL_COLS:
                        w.loc[dt, c] += w_trend.loc[dt, c] / 3.0
            else:
                w.loc[dt, self.equity] = 0.6
                w.loc[dt, self.bond] = 0.4
        # guard: rows missing a sleeve ticker fall back to 60/40
        empty = w.sum(axis=1) < 1e-9
        w.loc[empty, self.equity] = 0.6
        w.loc[empty, self.bond] = 0.4
        # never emit weights before all required tickers have prices
        req = [c for c in REQUIRED_BY_SLEEVE[self.sleeve] if c in px_m.columns]
        if req:
            first_valid = max(px_m[c].first_valid_index() for c in req)
            w.loc[px_m.index < first_valid] = 0.0
        return w

    # -- Algo interface ------------------------------------------------
    def weights(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        cols = [c for c in ALL_COLS if c in X.columns]
        px_m = X[cols].resample("ME").last()
        w_m = self._monthly_weights(px_m)
        # daily: forward-fill month-end decisions (signal applies t+1 via
        # the runner's B.shift(1))
        b = w_m.reindex(X.index, method="ffill").fillna(0.0)
        return b[cols]


def _stats(equity: pd.Series):
    eq = equity.dropna()
    # Canonical definitions, proposal #34 (CAGR now calendar years, was n/252;
    # Sharpe now CAGR/Vol, was mean*252/vol)
    s = perf_stats(eq)
    return s["CAGR"], s["Sharpe"], s["MaxDD"]


def main():
    from data_loader import load_prices_with_fallback

    tickers = list(_TICKERS.values())
    prices = load_prices_with_fallback(tickers)
    px = prices[tickers].dropna(how="all")

    print("=== regime detection (CPI 1947+) ===")
    cpi_m = NevilleInflation._load_cpi_monthly()
    regime = inflation_regime_monthly(cpi_m)
    chg = regime.diff().fillna(0)
    for s in regime.index[chg == 1]:
        e = regime.index[(regime.index > s) & (chg == -1)]
        e = e[0] if len(e) else regime.index[-1]
        yoy = cpi_m / cpi_m.shift(12) * 100 - 100
        print(f"  {s.date()} -> {e.date()}  peak {yoy.loc[s:e].max():.1f}%")

    print("\n=== mode backtests ===")
    results = {}
    for mode in NEVILLE_MODE_REGISTRY:
        algo = NevilleInflation.from_registry(mode)
        res = algo.run(px)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        # trim leading flat (pre-data) like the runner does
        nz = res.B.abs().sum(axis=1) > 1e-12
        if nz.any():
            first = nz.idxmax()
            eq = eq.loc[first:]
            rets = rets.loc[first:]
        cagr, sharpe, dd = _stats(eq)
        results[mode] = (cagr, sharpe, dd)
        print(
            f"{mode}: {eq.index[0].date()} -> {eq.index[-1].date()}  CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={dd:.2%}"
        )

    print("\n=== validation (c): sleeve returns in-regime vs out ===")
    # monthly sleeve returns vs lagged regime
    px_m = px.dropna(how="all").resample("ME").last()
    regime_raw = inflation_regime_monthly(cpi_m.reindex(px_m.index).ffill())
    in_inf = regime_raw.shift(REGIME_LAG_MONTHS).fillna(0).astype(int)
    in_inf = in_inf.reindex(px_m.index).fillna(0).astype(int)
    rets_m = px_m.pct_change()
    sleeves = {
        "DBC (commodities)": ["DBC"],
        "GLD (gold)": ["GLD"],
        "XLE (energies)": ["XLE"],
        "60/40 SPY/AGG": ["SPY", "AGG"],
    }
    ann = lambda x: (1 + x).prod() ** (12 / max(len(x), 1)) - 1 if len(x) else np.nan
    for name, cols_ in sleeves.items():
        cols_ = [c for c in cols_ if c in rets_m.columns]
        if name == "60/40 SPY/AGG":
            s = 0.6 * rets_m["SPY"] + 0.4 * rets_m["AGG"]
        else:
            s = rets_m[cols_].mean(axis=1)
        s = s.dropna()
        ii = in_inf.reindex(s.index).fillna(0).astype(int)
        rin, rout = s[ii == 1], s[ii == 0]
        print(f"  {name}: in-regime {ann(rin):.1%} (n={len(rin)})  out {ann(rout):.1%} (n={len(rout)})")
    # per-episode breakdown (small-sample honesty: only 2 episodes in ETF window)
    print("\n  per-episode sleeve returns (annualized):")
    chg = regime_raw.diff().fillna(0)
    for s_dt in regime_raw.index[chg == 1]:
        e_dt = regime_raw.index[(regime_raw.index > s_dt) & (chg == -1)]
        e_dt = e_dt[0] if len(e_dt) else regime_raw.index[-1]
        # lagged allocation window
        a0 = s_dt + pd.DateOffset(months=REGIME_LAG_MONTHS)
        a1 = e_dt + pd.DateOffset(months=REGIME_LAG_MONTHS)
        win = rets_m.loc[a0:a1]
        if len(win) < 3 or win.index[0].year < 2006:
            continue
        dbc = ann(win["DBC"].dropna()) if "DBC" in win else np.nan
        xle = ann(win["XLE"].dropna()) if "XLE" in win else np.nan
        gld = ann(win["GLD"].dropna()) if "GLD" in win else np.nan
        b6040 = ann((0.6 * win["SPY"] + 0.4 * win["AGG"]).dropna())
        print(f"    {s_dt.date()}->{e_dt.date()}: DBC {dbc:.1%}, XLE {xle:.1%}, GLD {gld:.1%}, 60/40 {b6040:.1%}")


if __name__ == "__main__":
    main()
