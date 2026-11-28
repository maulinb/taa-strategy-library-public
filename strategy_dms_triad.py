#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

DMS TRIAD (Dual Momentum Systems) — BestFolio gap
---------------------------------------------------
Randy Harris / Dual Momentum Systems. Four-sleeve monthly rotation
driven by 7-month SMA distance. Conservative trend-following with a
bond fallback in every sleeve.

Rules (BestFolio's public specification):
  Compute 7-month SMA distance for all assets, monthly.
    S1 (1/3): IWB if distance >= 0, else best bond.
    S2 (1/3): best of IWS/VXUS if distance >= 0, else best bond.
    S3 (1/6): best of SGOL/DBC if distance >= 0, else best bond.
    S4 (1/6): always best bond.
  Rebalance monthly.

CITATIONS:
  - BestFolio, "Triad (DMS) Strategy by Randy Harris":
    https://bestfolio.app/strategies/dms-triad
    (full backtest 1985-08-30→2026-10-07: 10.63% CAGR, -14.90%
    MaxDD; trailing 12m +10.17%)
  - Dual Momentum Systems: https://dualmomentumsystems.com/

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - 7-month SMA computed on month-end closes (7 observations).
  - No weights are emitted before 7 monthly observations exist.
  - Triad+/Triad++, Bamboo variants and LT Gain variants are NOT
    implemented: their rules are not public (subscription-only
    service; BestFolio documents only base Triad publicly).

ASSUMPTIONS (flagged):
  - A1: 7-month SMA distance = (close - SMA7) / SMA7 on month-end
    total-return closes; "distance >= 0" <=> close >= SMA7.
  - A2: "best bond" = bond sleeve fund with the highest 7-month
    SMA distance among VGIT / VCSH / VGSH.
  - A3: S4's truncated rule ("always best...") = always best bond
    (completes the sentence; consistent with the sleeve design).
  - A4: "best of" candidates ranked by 7-month SMA distance.
  - A5: real-ticker start ~2011 (VXUS inception) vs BestFolio's
    1985 backtest (uses stand-in funds pre-2011).

SOURCE:
  - Paper/site: Randy Harris / Dual Momentum Systems, "Triad" (via
    BestFolio public specification)
  - URL: https://bestfolio.app/strategies/dms-triad
  - Status: verified replication of the public spec
  - What we implemented: monthly 7m SMA distance; S1 (1/3): IWB if
    ≥0 else best bond; S2 (1/3): best of IWS/VXUS if ≥0 else best
    bond; S3 (1/6): best of SGOL/DBC if ≥0 else best bond; S4 (1/6):
    always best bond ("best bond" = highest 7m SMA distance of
    VGIT/VCSH/VGSH).
  - Our deviations: A1–A5 flagged in header (SMA-distance definition,
    best-bond rule, S4 completion, ranking key, real-ticker start
    ~2011 vs BestFolio's 1985 stand-in backtest).
  - Validation: BestFolio full backtest 1985→2026: 10.63% CAGR /
    −14.90% MaxDD; ours starts ~2011 (VXUS inception) — window
    stated, not directly comparable.
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

ALGORITHM INTUITION:
  Bets that price-vs-trend (7m SMA distance) is a robust slow signal
  and that splitting equity exposure across four sleeves with a bond
  fallback in every sleeve gives conservative trend-following:
  participate in uptrends, retreat sleeve-by-sleeve as trends break.

WHEN IT WORKS:
  Sustained multi-month trends in large-cap, small-cap/intl, or
  commodities — sleeves stay invested and compound; bond fallback
  cushions transitions.

WHEN IT DOESN'T:
  Choppy range-bound markets where 7m SMA distance flickers around
  zero — sleeves flip between equity and bonds monthly (whipsaw).
  The SMA-distance rule is slow by design, so fast crashes are
  ridden down before the fallback triggers.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1–A5 in header. Triad+/Triad++,
  Bamboo variants and LT Gain variants NOT implemented (rules not
  public). Replication status: verified vs public spec.

DRAWDOWN ANATOMY:
  - needs review: no strategy-specific drawdown episodes measured on
    the real-ticker window yet; BestFolio reports −14.90% MaxDD on
    the 1985→2026 stand-in backtest.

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "IWB", "IWS", "SGOL", "VCSH", "VGIT", "VGSH", "VXUS"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DMS TRIAD MODE REGISTRY
# ============================================================
DMS_TRIAD_MODE_REGISTRY = {
    "triad_standard": {
        "label": "DMS Triad (standard)",
        "tickers": {"s1": "IWB"},  # S1 anchor leg
        "s2": ["IWS", "VXUS"],
        "s3": ["SGOL", "DBC"],
        "bonds": ["VGIT", "VCSH", "VGSH"],
        "sma_months": 7,
        "citation": (
            "Dual Momentum Systems via BestFolio: monthly 7m SMA "
            "distance; S1 1/3 IWB, S2 1/3 best IWS/VXUS, S3 1/6 best "
            "SGOL/DBC, S4 1/6 best bond; losers -> best bond"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMSTriad": ["triad_standard"]}


# ============================================================
# DMS TRIAD
# ============================================================
class DMSTriad(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSTriad":
        key = mode.lower()

        if key not in DMS_TRIAD_MODE_REGISTRY:
            raise ValueError(f"Unknown DMS Triad registry mode: {mode}")

        cfg = DMS_TRIAD_MODE_REGISTRY[key].copy()

        return DMSTriad(
            s2=kwargs.pop("s2", cfg["s2"]),
            s3=kwargs.pop("s3", cfg["s3"]),
            bonds=kwargs.pop("bonds", cfg["bonds"]),
            sma_months=kwargs.pop("sma_months", cfg["sma_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, s2, s3, bonds, sma_months=7, mode="triad_standard", config=None, **kwargs):
        super().__init__(min_history_months=8, **kwargs)

        self.config = config if config is not None else {}
        self.s1 = self.config["tickers"]["s1"]
        self.s2 = list(s2)
        self.s3 = list(s3)
        self.bonds = list(bonds)
        self.sma_months = int(sma_months)
        self.mode = mode

        self.all_assets = sorted(set([self.s1] + self.s2 + self.s3 + self.bonds))
        self.investable = self.all_assets
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need_months = self.sma_months + 1
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            monthly = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(monthly) < need_months:
                raise ValueError(f"{asset} has only {len(monthly)} monthly observations; {need_months} required.")
            valid_dates.append(monthly.index[need_months - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        # 7-month SMA distance for every asset.
        sma = prices_m.rolling(self.sma_months).mean()
        dist = (prices_m - sma) / sma

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            d = dist.loc[date]
            if d.isna().any():
                # Insufficient history: no position (warmup).
                continue

            # Best bond by 7m SMA distance.
            best_bond = d[self.bonds].idxmax()

            # S1 (1/3): IWB if dist>=0 else best bond.
            B.loc[date, self.s1 if d[self.s1] >= 0 else best_bond] += 1.0 / 3.0

            # S2 (1/3): best of IWS/VXUS if dist>=0 else best bond.
            s2_pick = d[self.s2].idxmax()
            B.loc[date, s2_pick if d[s2_pick] >= 0 else best_bond] += 1.0 / 3.0

            # S3 (1/6): best of SGOL/DBC if dist>=0 else best bond.
            s3_pick = d[self.s3].idxmax()
            B.loc[date, s3_pick if d[s3_pick] >= 0 else best_bond] += 1.0 / 6.0

            # S4 (1/6): always best bond.
            B.loc[date, best_bond] += 1.0 / 6.0

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly DMS Triad weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily DMS Triad weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    cfg = DMS_TRIAD_MODE_REGISTRY["triad_standard"]
    universe = sorted(set([cfg["tickers"]["s1"]] + cfg["s2"] + cfg["s3"] + cfg["bonds"]))

    print("\n>>> Running: triad_standard")
    prices = yf.download(universe, start="2009-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = DMSTriad.from_registry("triad_standard")
    res = algo.run(prices)

    active = res.B.sum(axis=1) > 1e-12
    first_active = active[active].index[0]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%}"
    )


if __name__ == "__main__":
    main()
