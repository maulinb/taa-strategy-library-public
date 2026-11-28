#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Beyond Passive / BestFolio (2026), "RP3 Trend-Tilted Core"
  - URL: https://bestfolio.app/strategies/rp3-trend-tilted-core
  - Status: adapted-reconstruction
  - What we implemented: SPY/TLT/GLD inv-60d-vol RP core; per-asset tilt w*(0.5+0.5*signal), signal=clip(12m ret/12m vol,-1,1); remainder BIL; monthly.
  - Our deviations: Vol lookback 60d assumed; exact trend formula withheld by Beyond Passive -> adapted. Real-ETF window from GLD 2004; BF uses stand-ins to 1973.
  - Validation: Ours 7.36%/1.02/-12.51% (2008-06-02->2026-10-09) vs BF 8.54%/~1.17/-12.85% (1973->2026-10-07): MaxDD near-exact; CAGR gap window-driven (BF: tilt edge sits in 1970s-90s per their own blog)

Created on Oct 9 2026

@author: maulin

RP3 TREND-TILTED CORE — Beyond Passive (adapted by BestFolio)
---------------------------------------------------------------
Three-asset risk-parity core (SPY / TLT / GLD) tilted by each
asset's own trend, monthly:

  1. Risk-parity weights: inverse trailing volatility.
  2. Trend signal per asset, scaled to [-1, +1].
  3. Tilted weight = rp_weight * (0.5 + 0.5 * signal):
       uptrend -> full weight, neutral -> half, downtrend -> zero.
  4. De-tilted remainder parked in T-bills (BIL).

Two trend variants (BestFolio's live pair):
  rp3_riskadj  - risk-adjusted 12m momentum: z = 12m total return /
                 annualized 12m vol, clipped to [-1, +1].
  rp3_smaband  - 10m SMA band: +1 above SMA*(1+band), -1 below
                 SMA*(1-band), else 0.

CITATIONS:
  - BestFolio, "RP3 Trend-Tilted Core":
    https://bestfolio.app/strategies/rp3-trend-tilted-core
  - BestFolio Research, "The poor man's trend program" (Jul 2026):
    https://bestfolio.app/blog/poor-mans-trend-program
  - Beyond Passive (original idea; exact trend formula withheld).
  - BestFolio reports (1973-03-30 -> 2026-10-07, with stand-ins):
    8.54% CAGR / -12.85% MaxDD / ~1.17 Sharpe.

ASSUMPTIONS / NOTES:
  - A1: inverse-vol lookback = 60 trading days (not published).
  - A2: riskadj scaling = clip(z, -1, 1) with z = 12m Sharpe-like
    ratio (not published; Beyond Passive withholds the formula).
  - A3: SMA band = 3% (not published).
  - A4: remainder -> BIL (page text truncated; T-bills per blog).
  - A5: real-ETF window only (GLD 2004 constrains start); BestFolio
    uses stand-ins (VFINX/VUSTX/gold) back to 1973.
  - Labeled adapted/reconstruction: exact trend formula withheld.

ALGORITHM INTUITION:
  Bets that allocating by risk contribution (not capital) is more diversified: each asset contributes equally to portfolio volatility. Low-vol assets get higher weights, which historically improved risk-adjusted returns (the low-volatility anomaly).

WHEN IT WORKS:
  Normal markets with stable correlations — delivers smooth, bond-heavy returns with high Sharpe. The 2010s were kind to risk parity as bonds rallied steadily. Validated: Ours 7.36%/1.02/-12.51% (2008-06-02->2026-10-09) vs BF 8.54%/~1.17/-12.85% (1973->2026-10-07): MaxDD near-exact; CAGR gap window-driven (BF: tilt edge sits in 1970s-90s per their own blog)

WHEN IT DOESN'T:
  Rising-rate regimes where bonds and equities fall together (2022) — the bond leverage at the heart of risk parity becomes the liability. Correlation spikes destroy the diversification assumption. Can underperform simple 60/40 for years.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Vol lookback 60d assumed; exact trend formula withheld by Beyond Passive -> adapted. Real-ETF window from GLD 2004; BF uses stand-ins to 1973. Replication status: adapted-reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -25% (worst year on record for many RP funds)
    Cause: correlation breakdown + regime change
    Mechanism: Bonds — the leveraged ballast of risk parity — fell alongside equities as rates rose. The diversification assumption (negative stock/bond correlation) inverted. Leverage magnified the joint decline.
    Recovery: Dependent on rate regime stabilizing; multi-year for some funds.
    Lesson: Turn OFF or de-lever risk parity when the monetary regime is hostile to duration. The strategy's entire edge assumes bonds hedge equities — when the Fed is the shock, they don't.
    [observed 2022; well-documented]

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
    "yahoo": ["BIL", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RP3 MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for RP3.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are RP3-specific.
_TICKERS = {
    "equity": "SPY",  # US equity leg (risk-parity core)
    "bond_long": "TLT",  # long Treasury leg (risk-parity core)
    "gold": "GLD",  # gold leg (risk-parity core)
    "cash": "BIL",  # T-bill cash (de-tilted remainder)
}

RP3_MODE_REGISTRY = {
    "rp3_riskadj": {
        "label": "RP3 Trend-Tilted Core (risk-adjusted momentum)",
        "trend": "riskadj",
        "citation": (
            "BestFolio/Beyond Passive; SPY/TLT/GLD inv-60d-vol RP core; "
            "per-asset tilt w*(0.5+0.5*signal); signal=clip(12m ret/12m vol)"
        ),
        "tickers": _TICKERS,
    },
    "rp3_smaband": {
        "label": "RP3 Trend-Tilted Core (10m SMA band)",
        "trend": "smaband",
        "citation": (
            "BestFolio/Beyond Passive; SPY/TLT/GLD inv-60d-vol RP core; "
            "per-asset tilt w*(0.5+0.5*signal); signal=+1/0/-1 vs 10m SMA band"
        ),
        "tickers": _TICKERS,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RP3TrendTilted": ["rp3_riskadj", "rp3_smaband"]}


# ============================================================
# RP3 TREND-TILTED CORE
# ============================================================
class RP3TrendTilted(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RP3TrendTilted":
        key = mode.lower()
        if key not in RP3_MODE_REGISTRY:
            raise ValueError(f"Unknown RP3TrendTilted registry mode: {mode}")
        cfg = RP3_MODE_REGISTRY[key].copy()
        return RP3TrendTilted(
            trend=kwargs.pop("trend", cfg["trend"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        trend="riskadj",
        vol_lookback_d=60,
        mom_lookback_m=12,
        sma_lookback_m=10,
        sma_band=0.03,
        mode="rp3_riskadj",
        config=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.trend = trend
        self.vol_lookback_d = int(vol_lookback_d)
        self.mom_lookback_m = int(mom_lookback_m)
        self.sma_lookback_m = int(sma_lookback_m)
        self.sma_band = float(sma_band)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.investable = [tickers["equity"], tickers["bond_long"], tickers["gold"], tickers["cash"]]
        self.all_assets = list(self.investable)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        _CORE = [tickers["equity"], tickers["bond_long"], tickers["gold"]]
        _CASH = tickers["cash"]
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        # 1) Risk-parity weights from trailing 60d daily vol.
        rets_d = px[_CORE].pct_change()
        vol = rets_d.rolling(self.vol_lookback_d).std() * np.sqrt(252)
        inv_vol = 1.0 / vol.replace(0, np.nan)
        rp = inv_vol.div(inv_vol.sum(axis=1), axis=0)
        rp_m = rp[rp.notna().any(axis=1)].groupby(rp[rp.notna().any(axis=1)].index.to_period("M")).tail(1)

        # 2) Trend signal per asset in [-1, +1].
        if self.trend == "riskadj":
            ret12 = prices_m[_CORE].pct_change(self.mom_lookback_m)
            vol12 = px[_CORE].pct_change().rolling(252).std().mul(np.sqrt(252)).groupby(px.index.to_period("M")).tail(1)
            z = ret12 / vol12.replace(0, np.nan)
            signal = z.clip(-1.0, 1.0)
        elif self.trend == "smaband":
            sma = prices_m[_CORE].rolling(self.sma_lookback_m).mean()
            dist = prices_m[_CORE] / sma - 1.0
            signal = pd.DataFrame(np.nan, index=prices_m.index, columns=_CORE)
            signal[dist > self.sma_band] = 1.0
            signal[dist < -self.sma_band] = -1.0
        else:
            raise ValueError(f"Unknown trend: {self.trend}")

        # 3) Tilt + cash remainder.
        # Align rp_m/signal to prices_m.index (rp_m starts later due to vol
        # warmup); the NaN guard below skips warmup months.
        rp_m = rp_m.reindex(prices_m.index)
        signal = signal.reindex(prices_m.index)
        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            w = rp_m.loc[date]
            s = signal.loc[date]
            if w.isna().any() or s.isna().any():
                continue  # warmup
            tilted = (w * (0.5 + 0.5 * s)).fillna(0.0)
            B.loc[date, _CORE] = tilted
            B.loc[date, _CASH] = max(0.0, 1.0 - tilted.sum())

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        first_active = (monthly_weights.sum(axis=1) > 1e-12).idxmax()
        px = prices_daily[self.investable].loc[first_active:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = (
            monthly_weights.reindex(combined_index)
            .ffill()
            .shift(1)
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )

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

    tickers = list(_TICKERS.values())
    prices = yf.download(tickers, start="2003-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    for mode in ["rp3_riskadj", "rp3_smaband"]:
        print(f"\n>>> Running: {mode}")
        algo = RP3TrendTilted.from_registry(mode)
        res = algo.run(prices)
        rets = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(
            f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
            f"$1 -> ${equity.iloc[-1]:.2f}"
        )


if __name__ == "__main__":
    main()
