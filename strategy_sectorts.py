#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SECTOR TIME-SERIES PREDICTABILITY — Jin Suk Park & Mohammad Khaleq Newaz,
"Time-Series Predictability for Sector Investing", Financial Analysts
Journal 79(3), 136-154 (2023). DOI: 10.1080/0015198X.2023.2208028.

Rules (reconstructed in own words from the concept-level spec):
  1. Universe: the 9 Select Sector SPDRs with full history — XLB, XLE,
     XLF, XLI, XLK, XLP, XLU, XLV, XLY (XLC excluded: inception 2018) —
     plus BIL as cash.
  2. Predictability score (month-end): trailing 12-month realized
     volatility of each sector (annualized, from daily returns). The
     paper's headline finding: "investors can expect higher
     predictability in the more volatile sectors."
  3. Selection: rank sectors by trailing 12m realized vol, take the top 5
     (most predictable). Among them, hold the ones with positive
     trailing 12m time-series momentum (own total return), equal-weighted.
     Unallocated weight parks in BIL.
  4. Signals computed at month-end apply to the following month
     (no lookahead; Convention A).

Modes:
  sectorts — full rule (vol-predictability screen + own-TS-momentum gate).

Created Oct 13 2026.

CITATIONS:
- Park & Newaz (2023), FAJ 79(3), 136-154, DOI: 10.1080/0015198X.2023.2208028
- RePEc: https://ideas.repec.org/a/taf/ufajxx/v79y2023i3p136-154.html
- Open PDF: https://pure.coventry.ac.uk/ws/files/65345131/Time_Series_Predictability_for_Sector_Investing.pdf

DIFFERENCES VS EXISTING REPO SECTOR STRATEGIES (grep "sector", Oct 2026):
- strategy_fabersectorrs.py: top-3 by 3-month ROC behind a SPY 10-month
  SMA market gate. Closest cousin (9 SPDRs + BIL), but pure momentum with
  a market-wide gate — no predictability screen, no per-sector gate.
- strategy_sectordef.py: defensive/cyclical spread + 6m momentum + P/E
  rotation (11 SPDRs) — valuation-driven, not predictability-driven.
- strategy_conover.py: monetary-conditions rotation (Fed easing ->
  cyclicals, tightening -> defensives) — macro-regime, not TS momentum.
- strategy_bfsector.py: 8 sectors scored by avg(1/3/6/12m) return, top-3,
  per-winner 200d trend filter -> BIL — momentum-scored, no vol screen.
- strategy_sector_compass.py: inflation-regime single position — regime,
  not sector TS predictability.
- This file is the only one that screens sectors by a PREDICTABILITY
  proxy (trailing realized vol, the paper's indicator) and gates each
  sector on its OWN trailing momentum rather than a market-wide gate.

TIMING: run_daily_direct() returns signal-date weights: B_d.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.

SOURCE:
  - Paper: Jin Suk Park & Mohammad Khaleq Newaz, "Time-Series
    Predictability for Sector Investing", Financial Analysts Journal
    79(3), 136-154 (2023). DOI: 10.1080/0015198X.2023.2208028.
  - Status: LABELED RECONSTRUCTION — the paper identifies INDICATORS of
    sector-level time-series predictability (volatility, downtrends,
    trading volume, dividend yield, ...) and shows sector selection on
    the indicators "can generate economic benefits", but it does not
    publish a single turnkey rotation rule with headline backtest
    figures. The rotation rule below is our construction on their
    indicators.
  - What we implemented: monthly rotation over 9 sector SPDRs; rank by
    trailing 12m realized volatility (the paper's primary developed-
    market predictability indicator); hold the top-5 most predictable
    sectors that also have positive trailing 12m TS momentum,
    equal-weighted; rest in BIL.
  - Deviations: the paper's secondary indicators (trading volume,
    dividend yield, downtrend dummies, term spread) are NOT implemented
    — sector-ETF volume/yield histories are inconsistent and the paper
    gives no portfolio-construction weights for them (A1). Top-5 and the
    12m windows are our choices (A2). No market-wide gate (A3).
  - Validation: no published strategy-level figures exist to validate
    against [labeled reconstruction].

ALGORITHM INTUITION:
  Not all sectors are equally forecastable. The paper shows volatile
  sectors exhibit stronger time-series predictability — their trends
  are "stickier" and more exploitable. So first filter for WHERE
  momentum is most predictable (high trailing vol), then apply the
  momentum trade only there, and only in the direction of each sector's
  own trailing trend. Sectors with no positive own-momentum sit in cash.

WHEN IT WORKS:
  Sector-trend regimes where leadership is concentrated in volatile
  sectors (energy 2021-22, tech 2019-20): the vol screen concentrates
  the book exactly where trends are strongest and most persistent.

WHEN IT DOESN'T:
  Calm, low-dispersion markets where the vol ranking is noise and the
  top-5 churns monthly; sharp sector reversals where the 12m momentum
  gate holds losers too long (no market-wide crash brake — by design).

PAPER-UNIQUE ITEMS:
  - Trailing realized volatility as a PREDICTABILITY screen, not a risk
    control — the paper's core empirical finding, inverted from the
    usual "avoid high vol" instinct.
  - Per-sector own-TS-momentum gate instead of a market-wide gate
    (unlike Faber sector RS): a sector can be held while the broad
    market is weak, as long as its own trend is up.
  - Long-only with BIL residual: no sector shorting.

DRAWDOWN ANATOMY:
  - No measured drawdown episodes recorded for this implementation yet
    [needs review]. By construction the weak point is a volatility
    spike that simultaneously (a) promotes the crashing sector to the
    top-5 on realized vol and (b) arrives too late for the 12m momentum
    gate to exit — e.g. XLE in 2020 or XLK in 2022.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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
    "yahoo": ["BIL", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# SECTOR-TS-PREDICTABILITY MODE REGISTRY
# ============================================================
SECTORTS_MODE_REGISTRY = {
    "sectorts": {
        "label": "Sector TS Predictability (vol screen + own-momentum gate)",
        "tickers": {
            "sectors": ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
            "cash": "BIL",
        },
        "top_n": 5,  # A2: number of most-predictable sectors
        "vol_months": 12,  # A2: realized-vol trailing window
        "mom_months": 12,  # A2: own-TS-momentum trailing window
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SectorTSPredictability": ["sectorts"]}

# ASSUMPTIONS (ours — the paper gives indicators, not a rule):
#  A1: Only trailing realized volatility is implemented as the
#      predictability indicator. The paper's volume / dividend-yield /
#      downtrend / term-spread indicators are documented but not used:
#      no portfolio-construction weights are published for them and
#      sector-ETF volume/yield histories are inconsistent.
#  A2: top-5, 12m vol window, 12m momentum window — our choices; the
#      paper does not specify a rotation parameterization.
#  A3: No market-wide gate (unlike Faber sector RS): selection is purely
#      sector-level, per the paper's sector-level predictability framing.
#  A4: XLC excluded (inception 2018) for a clean full-history universe —
#      same rationale as strategy_fabersectorrs.py.


# ============================================================
# SECTOR TIME-SERIES PREDICTABILITY
# ============================================================
class SectorTSPredictability(Algo):
    """Park & Newaz (2023): rotate among sectors screened by trailing
    realized-volatility predictability, gated on each sector's own
    trailing time-series momentum."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorTSPredictability":
        key = mode.lower()
        if key not in SECTORTS_MODE_REGISTRY:
            raise ValueError(f"Unknown SectorTSPredictability mode: {mode}")
        cfg = SECTORTS_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = cfg.pop("tickers")
        return SectorTSPredictability(
            sectors=kwargs.pop("sectors", tickers["sectors"]),
            cash=kwargs.pop("cash", tickers["cash"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            vol_months=kwargs.pop("vol_months", cfg["vol_months"]),
            mom_months=kwargs.pop("mom_months", cfg["mom_months"]),
            mode=key,
            name=label,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sectors,
        cash="BIL",
        top_n=5,
        vol_months=12,
        mom_months=12,
        mode="sectorts",
        name="SectorTSPredictability",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=max(vol_months, mom_months) + 1, **kwargs)
        self.config = config if config is not None else {}
        self.sectors = list(sectors)
        self.cash = cash
        self.top_n = int(top_n)
        self.vol_months = int(vol_months)
        self.mom_months = int(mom_months)
        self.mode = mode
        self.name = name
        self.investable = sorted(set(self.sectors) | {self.cash})
        self._start_date = None
        self._n_held = None  # diagnostic: sectors held per month

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signal at month-end t -> position for month t+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        prices_m = (
            px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).sort_index()
        )

        # predictability score: trailing 12m realized vol (annualized)
        rets_d = px[self.sectors].pct_change(fill_method=None)
        vol_d = rets_d.rolling(21 * self.vol_months).std() * np.sqrt(252)
        vol_m = (
            vol_d[vol_d.notna().any(axis=1)]
            .groupby(vol_d[vol_d.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .sort_index()
        )
        vol_m = vol_m.reindex(prices_m.index)

        # own time-series momentum: trailing 12m total return
        mom = prices_m[self.sectors].pct_change(self.mom_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        n_held = pd.Series(0, index=prices_m.index)
        for date in prices_m.index:
            vrow = vol_m.loc[date].dropna()
            mrow = mom.loc[date].dropna()
            common = vrow.index.intersection(mrow.index)
            row = pd.Series(0.0, index=self.investable)
            if len(common) >= 1:
                top = vrow.loc[common].sort_values(ascending=False).head(self.top_n).index
                pos = [s for s in top if mrow[s] > 0.0]
                if pos:
                    row[pos] = 1.0 / len(pos)
                    n_held.loc[date] = len(pos)
            row[self.cash] = 1.0 - row[self.sectors].sum()
            B.loc[date] = row

        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly SectorTS weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        self._n_held = n_held
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.investable]
        prices_m = (
            px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).sort_index()
        )
        rets_d = px[self.sectors].pct_change(fill_method=None)
        vol_m = (
            (rets_d.rolling(21 * self.vol_months).std() * np.sqrt(252))
            .groupby(rets_d.index.to_period("M"))
            .tail(1)
            .sort_index()
            .reindex(prices_m.index)
        )
        mom = prices_m[self.sectors].pct_change(self.mom_months)
        valid = vol_m.notna().all(axis=1) & mom.notna().all(axis=1)
        if not valid.any():
            raise ValueError("Insufficient history for SectorTS signals.")
        return valid.idxmax()

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        # Runner convention: rets = B.shift(1) * (X - 1); B[d] = weights
        # DECIDED at close d; ffill carries each month-end signal forward.
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily SectorTS weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


__all__ = ["SectorTSPredictability", "SECTORTS_MODE_REGISTRY"]


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["sectorts"]:
        cfg = SECTORTS_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"]["sectors"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        prices = prices[prices.index.dayofweek < 5]  # weekday filter

        algo = SectorTSPredictability.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(f"First allocation: {algo._start_date.date()}")
        nh = algo._n_held.loc[algo._start_date :]
        print(f"Avg sectors held: {nh.mean():.2f} (of top-{cfg['top_n']})")


if __name__ == "__main__":
    main()
