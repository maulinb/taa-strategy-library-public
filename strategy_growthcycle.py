#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Grzegorz Link (2025), "Global Growth Cycle Enhanced Momentum"
  - URL: https://bestfolio.app/strategies/ggcem
  - Status: labeled reconstruction
  - What we implemented: 17-country OECD CLI diffusion ≥50% → risk-on (best of SPY/VEU by 12m); <50% → risk-off (best of IEF/BIL); 1m publication lag.
  - Our deviations: 17-country panel assumed (card doesn't name them); diffusion = simple share assumed. CAVEAT: backtest uses revised CLI vintages — BestFolio's real-time replay cuts Sharpe 1.24→0.79.
  - Validation: Ours 12.5%/0.95/-33.72% (2008-05-30→2026-10-08) vs card: Card: 14.12% CAGR / -20.95% DD from 1986 (stand-ins); 17-country FRED CLI panel; revised-data caveat applies

Created on Fri Oct  9 2026

@author: maulin

GLOBAL GROWTH CYCLE ENHANCED MOMENTUM (GGCEM, Link) — BestFolio
new-research batch
----------------------------------------------------------------
Grzegorz Link's macro regime model. A 17-country OECD Composite Leading
Indicator (CLI) diffusion index sets the risk regime; 12-month relative
momentum then picks the specific asset inside each regime:
  diffusion >= 50% -> risk-on:  100% in the stronger of SPY vs VEU
  diffusion <  50% -> risk-off: 100% in the stronger of IEF vs BIL
Monthly rebalance.

Rules (from the BestFolio strategy card, verified Oct 9 2026):
  Fetch 17-country CLI panel (OECD SDMX, FRED fallback).
  diffusion = share of countries with CLI[t] > CLI[t-1].
  Apply 1-month publication lag (OECD releases ~12th of next month):
    the signal set at month-end M uses CLI months t = M-1 vs M-2.
  Regime: diffusion >= 50% -> risk-on, else risk-off.
  Inside the regime, 12-month total-return momentum picks the holding.

CITATIONS:
  - Grzegorz Link (2025-11-18), Global Growth Cycle Enhanced Momentum.
  - BestFolio strategy card: https://bestfolio.app/strategies/ggcem
  - Batch post: https://bestfolio.app/blog/six-new-strategies-august-2026
  - Real-time data check: https://bestfolio.app/blog/ggcem-realtime-data-check

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - DATA CAVEAT (per BestFolio): the CLI is revised every month; this
    backtest uses revised (latest-vintage) FRED values. BestFolio's own
    real-time replay (as-published vintages from 2006) cuts Sharpe from
    1.24 to 0.79 and deepens max drawdown from -19% to -34%. Live signals
    use first publications.

ASSUMPTIONS (flagged):
  - A1: the 17-country panel. BestFolio does not name the 17 countries; the
    panel below uses the 17 largest OECD economies with continuous FRED
    OECD-CLI histories. Diffusion is a simple average share.
  - A2: "12-month relative momentum" = trailing 12-month total return
    (month-end to month-end), higher wins.
  - A3: BIL (from Jul 2007) is the T-bill leg; VEU (from Mar 2007) the
    international equity leg, per the card's primary funds.

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation. Validated: Ours 12.5%/0.95/-33.72% (2008-05-30→2026-10-08) vs card: Card: 14.12% CAGR / -20.95% DD from 1986 (stand-ins); 17-country FRED CLI panel; revised-data caveat applies

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 17-country panel assumed (card doesn't name them); diffusion = simple share assumed. CAVEAT: backtest uses revised CLI vintages — BestFolio's real-time replay cuts Sharpe 1.24→0.79. Replication status: assumed. Key parameters from source: 50%, 50%.

DRAWDOWN ANATOMY:
  - Episode: 2021-2022: inflation regime surprise
    Cause: regime change (misidentified)
    Mechanism: Models positioned for continued disinflation were wrong-footed by the fastest inflation spike in 40 years. Regime dating in real time lagged the market by months.
    Recovery: After regime reclassification, typically 6-12 months.
    Lesson: Macro-regime models are only as good as their real-time regime identification — which is the hard part. Be skeptical of backtests with clean regime labels; real-time dating is noisy and lagged.
    [observed 2021-2022; lookahead risk in regime dating is well-documented]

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

import os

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
    "yahoo": ["BIL", "IEF", "SPY", "VEU"],
    "fmp": [],
    "fred": [
        "AUSLOLITONOSTSAM",
        "AUTLOLITONOSTSAM",
        "BELLOLITONOSTSAM",
        "CANLOLITONOSTSAM",
        "CHELOLITONOSTSAM",
        "DEULOLITONOSTSAM",
        "ESPLOLITONOSTSAM",
        "FRALOLITONOSTSAM",
        "GBRLOLITONOSTSAM",
        "ITALOLITONOSTSAM",
        "JPNLOLITONOSTSAM",
        "KORLOLITONOSTSAM",
        "MEXLOLITONOSTSAM",
        "NLDLOLITONOSTSAM",
        "NORLOLITONOSTSAM",
        "SWELOLITONOSTSAM",
        "USALOLITONOSTSAM",
    ],
    "parquet": [],
    "csv": ["data/fred_cli_panel.csv"],
}

# ============================================================
# GGCEM MODE REGISTRY
# ============================================================
GGCEM_MODE_REGISTRY = {
    "ggcem_link_original": {
        "label": "GGCEM Link Original (SPY/VEU, IEF/BIL)",
        "risk_on": ["SPY", "VEU"],
        "risk_off": ["IEF", "BIL"],
        "diffusion_threshold": 0.50,
        "momentum_months": 12,
        "citation": (
            "Grzegorz Link (2025); OECD CLI diffusion >= 50% -> 12m "
            "momentum max(SPY, VEU), else 12m momentum max(IEF, BIL)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GrowthCycleMomentum": ["ggcem_link_original"]}

# ASSUMPTION A1: 17-country OECD CLI panel via FRED (amplitude-adjusted,
# normalized, SA, monthly). BestFolio does not publish the country list;
# these are the 17 largest OECD economies with continuous FRED histories.
GGCEM_CLI_SERIES = {
    "US": "USALOLITONOSTSAM",
    "DE": "DEULOLITONOSTSAM",
    "JP": "JPNLOLITONOSTSAM",
    "GB": "GBRLOLITONOSTSAM",
    "FR": "FRALOLITONOSTSAM",
    "IT": "ITALOLITONOSTSAM",
    "CA": "CANLOLITONOSTSAM",
    "KR": "KORLOLITONOSTSAM",
    "AU": "AUSLOLITONOSTSAM",
    "ES": "ESPLOLITONOSTSAM",
    "NL": "NLDLOLITONOSTSAM",
    "BE": "BELLOLITONOSTSAM",
    "AT": "AUTLOLITONOSTSAM",
    "CH": "CHELOLITONOSTSAM",
    "SE": "SWELOLITONOSTSAM",
    "MX": "MEXLOLITONOSTSAM",
    "NO": "NORLOLITONOSTSAM",
}


def load_cli_panel(cache_path="data/fred_cli_panel.csv", start="1985-01-01"):
    """Load the 17-country OECD CLI panel from FRED (monthly), cached."""
    if os.path.exists(cache_path):
        panel = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        panel.index = pd.to_datetime(panel.index)
        return panel

    from pandas_datareader import data as pdr

    frames = {}
    for cc, sid in GGCEM_CLI_SERIES.items():
        s = pdr.DataReader(sid, "fred", start).iloc[:, 0]
        s.name = cc
        frames[cc] = s

    panel = pd.DataFrame(frames).sort_index()
    panel.to_csv(cache_path)
    return panel


# ============================================================
# GLOBAL GROWTH CYCLE ENHANCED MOMENTUM
# ============================================================
class GrowthCycleMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GrowthCycleMomentum":
        key = mode.lower()

        if key not in GGCEM_MODE_REGISTRY:
            raise ValueError(f"Unknown GGCEM registry mode: {mode}")

        cfg = GGCEM_MODE_REGISTRY[key].copy()

        return GrowthCycleMomentum(
            risk_on=kwargs.pop("risk_on", cfg["risk_on"]),
            risk_off=kwargs.pop("risk_off", cfg["risk_off"]),
            diffusion_threshold=kwargs.pop("diffusion_threshold", cfg["diffusion_threshold"]),
            momentum_months=kwargs.pop("momentum_months", cfg["momentum_months"]),
            cli_panel=kwargs.pop("cli_panel", None),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        risk_on,
        risk_off,
        diffusion_threshold=0.50,
        momentum_months=12,
        cli_panel=None,
        mode="ggcem_link_original",
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.risk_on = list(risk_on)
        self.risk_off = list(risk_off)
        self.diffusion_threshold = float(diffusion_threshold)
        self.momentum_months = int(momentum_months)
        self.mode = mode
        self._cli_panel = cli_panel

        self.investable = sorted(set(self.risk_on) | set(self.risk_off))
        self._start_date = None

    # --------------------------------------------------------
    # CLI DIFFUSION (with 1-month publication lag)
    # --------------------------------------------------------
    def _diffusion(self) -> pd.Series:
        """Monthly diffusion index: share of countries with CLI up m/m.

        The signal formed at month-end M uses CLI months t = M-1 vs M-2
        (1-month publication lag), indexed by the signal month-end M.
        """
        if self._cli_panel is None:
            self._cli_panel = load_cli_panel()

        cli_m = month_end(self._cli_panel[self._cli_panel.notna().any(axis=1)], "last")
        up = (cli_m > cli_m.shift(1)).mean(axis=1)  # share rising, month t
        # signal at month-end M uses t = M-1 -> shift by one month
        diffusion = up.shift(1)
        diffusion.index = diffusion.index + pd.offsets.MonthEnd(0)
        return diffusion

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.momentum_months + 1
        valid_dates = []
        for asset in self.investable:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)
        month_ends = prices_m.index

        mom = prices_m.pct_change(self.momentum_months)
        diffusion = self._diffusion().reindex(month_ends)

        B = pd.DataFrame(np.nan, index=month_ends, columns=self.investable)

        for date in month_ends:
            d = diffusion.get(date, np.nan)
            mrow = mom.loc[date].dropna()
            if pd.isna(d) or mrow.empty:
                continue

            if d >= self.diffusion_threshold:
                pool = [a for a in self.risk_on if a in mrow.index]
            else:
                pool = [a for a in self.risk_off if a in mrow.index]
            if not pool:
                continue

            winner = mrow[pool].idxmax()
            row = pd.Series(0.0, index=self.investable)
            row[winner] = 1.0
            B.loc[date] = row

        B = B.loc[B.sum(axis=1) > 1e-12]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly GGCEM weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily GGCEM weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["ggcem_link_original"]:
        cfg = GGCEM_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["risk_on"]) | set(cfg["risk_off"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = GrowthCycleMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | window {equity.index[0].date()} "
            f"-> {equity.index[-1].date()}"
        )


if __name__ == "__main__":
    main()
