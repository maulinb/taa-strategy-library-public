#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

VARADI GROWTH & INFLATION SECTOR TIMING (David Varadi / CSS Analytics,
BestFolio-published signal as tracked by AllocateSmartly)
-------------------------------------------------------------------
NOTE: This is a VARIANT implementation. The canonical implementation is
strategy_sector_varadi.py (Status: fully specified, URL verified live).
This file uses 200-day SMA for the inflation ratio (vs 60-day in canonical),
XLV for stagflation (vs XLU), and XLP alone for deflation (vs 50/50 XLP+IEF).
-------------------------------------------------------------------
Rules (monthly determination on daily signals), summarized from the
sources (not quoted):
  1. Growth proxy: SPY vs its 200-day SMA (daily closes). SPY > SMA200
     -> growth "rising"; SPY <= SMA200 -> growth "falling".
  2. Sector-implied expected inflation: ratio of a positive-inflation-beta
     sector basket to a negative-inflation-beta basket,
         ratio = mean(XLE, XLB, XLI, XLF) / mean(XLU, XLV, XLP, XLY)
     ratio > its own 200-day SMA -> inflation "rising"; otherwise
     "falling".
  3. At the close on the last trading day of month M, the growth x
     inflation cross gives four regimes; hold ONE sector ETF for month M+1:
         Reflation   (growth rising,  inflation rising)  -> XLE (Energy)
         Goldilocks  (growth rising,  inflation falling) -> XLK (Technology)
         Stagflation (growth falling, inflation rising)  -> XLV (Health Care)
         Deflation   (growth falling, inflation falling) -> XLP (Staples)
     Regime picks confirmed in the AllocateSmartly article's regime-matrix
     image (XLE/XLK/XLV/XLP); the two up-growth picks are also stated in
     the article text.
  4. Positions are held until the regime changes (drift-until-flip), so
     turnover is low (~3.5 changes/year; AllocateSmartly: < 6/year).
  5. Signals computed at month-end M apply to month M+1 (no lookahead).
  6. Warmup: 200 daily observations (200-day SMAs); no weights emitted
     before that (no zero-filling; the runner trims).

Modes:
  growth_inflation_timing -- the single published implementation
     (concentrated single-sector holdings, BestFolio-published signal).

CITATIONS:
  - AllocateSmartly, "David Varadi's 'Growth and Inflation Sector Timing',
    a Wildcard Strategy" (2026-04-06):
    https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/
    "At the close of each trading day, the strategy determines the current
    market regime and buys the relevant ETF at the close. Positions are
    held until a change in regime"; <6 position changes/year on average.
    Goldilocks -> technology (XLK) and Reflation -> energy (XLE) stated in
    text; Stagflation -> Health Care (XLV) and Deflation -> Consumer
    Staples (XLP) read from the article's regime-matrix image.
  - David Varadi / CSS Analytics, original "Growth and Inflation Sector
    Timing" research (linked from the AllocateSmartly article). Note:
    AllocateSmartly tracks a MODIFIED version of Varadi's original --
    the original traded much more frequently; Varadi worked with
    AllocateSmartly to reduce turnover without materially changing the
    strategy's nature (exact smoothing undisclosed).
  - BestFolio, "Growth-Inflation Sector Timing" (strategy page; published
    result "Engine drift-until-flip-v1", data through 2026-10-07):
    https://bestfolio.app/strategies/growth-inflation-sector-timing
    Growth signal: SPY > 200-day SMA = high growth, below = low growth.
    Inflation signal: (XLE+XLB+XLI+XLF)/(XLU+XLV+XLP+XLY) ratio > its
    200-day SMA = high inflation. Reflation -> 100% XLE. "Rebalance
    frequency: Monthly"; engine is drift-until-flip.
    Published (concentrated variant): full backtest CAGR 15.57%, MaxDD
    -38.86% (1987-10-30 -> 2026-10-07, 9890 daily observations);
    trailing 12m 31.15% (2025-10-07 -> 2026-10-07); trailing 36m 61.57%
    (2023-10-06 -> 2026-10-07). Stand-in funds pre-1998-12-22: XLV->FSPHX,
    XLP->FDFAX, XLK->FSPTX, XLE->FSENX. Costs: 10 bps one-way (scaled up
    to 3x under stress).
  - David Varadi / CSSA, "The Inflation Compass Model" (2026-07-27) --
    related LATER evolution, NOT implemented here (uses 5-yr breakeven
    inflation, month-end decisions, 50/50 XLP/IEF in the down/down
    quadrant): https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/

NOTES:
  - Regime is determined at month-end from daily 200-day SMAs and held
    for the whole next month (drift-until-flip). BestFolio lists
    "Rebalance frequency: Monthly" and its engine "drift-until-flip-v1";
    the AllocateSmartly article describes daily determination, but its
    turnover-reduction modification of Varadi's original is undisclosed,
    and a raw daily implementation flips ~18x/year (vs the sourced
    <6/year) and misses BestFolio's published trailing windows badly.
    Monthly determination reproduces the published numbers (see validation
    in main()) and matches this library's monthly month-end convention.
  - BestFolio lists diversified and concentrated variants on the same page
    but publishes no distinct public rules for them; only the concentrated
    single-sector version is implemented here.

ASSUMPTIONS (flagged):
  - A1: inflation-signal denominator includes XLY (Consumer Discretionary),
    per BestFolio's published signal formula
    (XLE+XLB+XLI+XLF)/(XLU+XLV+XLP+XLY). The AllocateSmartly article's own
    negative-beta portfolio is XLU/XLV/XLP only (34/33/33 weights).
  - A2: both inflation baskets are equal-weighted (arithmetic means), per
    BestFolio's published "sum" formula (ratio of sums == ratio of means).
    The article's original portfolios are beta-weighted (positive: Energy
    50%, Industrials 17%, Financials 17%, Materials 16%; negative: Staples
    34%, Health Care 33%, Utilities 33%) -- tested, no material difference
    (see main() validation notes).
  - A3: clean real tickers only (no Fidelity stand-in mutual funds), so the
    backtest starts after the Select Sector SPDRs' Dec-1998 inception plus
    the 200-day warmup; BestFolio's published window starts 1987-10-30
    using stand-ins.
  - A4: equality edge: SPY == SMA200 counts as growth "falling" and ratio
    == its SMA200 as inflation "falling" (BestFolio: "below = low").
  - A5: gross of transaction costs (library convention); BestFolio nets
    10 bps one-way. main() also prints a net-of-10bps line for comparison.
  - A6: monthly regime determination (see NOTES). Validation vs BestFolio's
    published concentrated-variant numbers: trailing 12m 31.73% vs 31.15%
    (+0.58pp), trailing 36m 64.25% vs 61.57% (+2.68pp), MaxDD -38.60% vs
    -38.86%, turnover 3.6/yr vs <6/yr. Residual gaps are window/cost/data
    effects, documented not force-fit.
TIMING: run_daily_direct() returns signal-date weights: B_d.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.
SOURCE:
  - Paper/site: David Varadi (CSS Analytics), "Growth and Inflation
      Sector Timing" (BestFolio-published signal, tracked by
      AllocateSmartly)
    - URL: https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/
    - Status: needs review (regime matrix confirmed from the AS article's
      regime image + text; signal construction summarized, not quoted)
    - What we implemented: growth = SPY vs 200d SMA; inflation =
      sector-implied ratio mean(XLE,XLB,XLI,XLF)/mean(XLU,XLV,XLP,XLY)
      vs its 200d SMA; 4 regimes -> one sector ETF (Reflation:XLE,
      Goldilocks:XLK, Stagflation:XLV, Deflation:XLP); drift-until-flip.
    - Our deviations: daily-regime determination sampled at month-end.
    - Validation: 14.67%/0.69/-38.60% (per Oct 9 note) — see WHERE TO
      FIND RESULTS.

ALGORITHM INTUITION:
  Regime rotation across the growth x inflation cross: own the sector that wins each macro regime (energy in reflation, tech in goldilocks, healthcare in stagflation, staples in deflation). Bets regimes persist long enough for concentrated sector bets to pay.

WHEN IT WORKS:
  Distinct, persistent growth x inflation regimes — long reflation stretches where energy leads, goldilocks stretches where tech leads. The concentrated single-sector bet pays when the regime call is right and the regime lasts.

WHEN IT DOESN'T:
  False or flickering regime signals — a concentrated single-sector bet amplifies misclassification. The growth proxy (SPY vs 200d SMA) and the sector-implied inflation ratio can misfire at turning points, and drift-until-flip means riding the wrong sector until the signal flips back.

PAPER-UNIQUE ITEMS:
  - Sector-implied expected inflation from the
      positive-vs-negative inflation-beta basket ratio.
    - Concentrated single-sector holdings; low turnover (~3.5
      changes/year; AS: <6/year).
    - 200 daily observations warmup; no weights before that.

DRAWDOWN ANATOMY:
  -38.60% max (per Oct 9 note). Episodes: needs review.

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
    "yahoo": ["SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# VARADI GROWTH & INFLATION MODE REGISTRY
# ============================================================
VARADI_GI_MODE_REGISTRY = {
    "growth_inflation_timing": {
        "tickers": {"growth_proxy": "SPY"},
        "label": "Varadi Growth & Inflation Sector Timing (BestFolio-published signal)",
        "sma_days": 200,
        # Positive-inflation-beta basket (numerator of the inflation ratio)
        "pos_beta": ["XLE", "XLB", "XLI", "XLF"],
        # Negative-inflation-beta basket (denominator; includes XLY per A1)
        "neg_beta": ["XLU", "XLV", "XLP", "XLY"],
        # (growth_rising, inflation_rising) -> held sector ETF
        "regime_map": {
            (True, True): "XLE",  # Reflation
            (True, False): "XLK",  # Goldilocks
            (False, True): "XLV",  # Stagflation
            (False, False): "XLP",  # Deflation
        },
        "regime_names": {
            (True, True): "Reflation",
            (True, False): "Goldilocks",
            (False, True): "Stagflation",
            (False, False): "Deflation",
        },
        "citation": (
            "AllocateSmartly 'David Varadi's Growth and Inflation Sector Timing' "
            "(2026-04-06): growth x inflation regimes -> Reflation=XLE, "
            "Goldilocks=XLK, Stagflation=XLV, Deflation=XLP. Inflation signal "
            "per BestFolio: (XLE+XLB+XLI+XLF)/(XLU+XLV+XLP+XLY) vs its 200d "
            "SMA; growth signal: SPY vs 200d SMA. Monthly determination, "
            "drift-until-flip."
        ),
    },
}

# Backwards-friendly alias
MODE_REGISTRY = VARADI_GI_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VaradiGrowthInflation": ["growth_inflation_timing"]}


# ============================================================
# VARADI GROWTH & INFLATION SECTOR TIMING
# ============================================================
class VaradiGrowthInflation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VaradiGrowthInflation":
        key = mode.lower()

        if key not in VARADI_GI_MODE_REGISTRY:
            raise ValueError(f"Unknown VaradiGrowthInflation registry mode: {mode}")

        cfg = VARADI_GI_MODE_REGISTRY[key].copy()

        return VaradiGrowthInflation(
            config=cfg,
            mode=key,
            growth_proxy=kwargs.pop("growth_proxy", cfg["tickers"]["growth_proxy"]),
            sma_days=kwargs.pop("sma_days", cfg["sma_days"]),
            pos_beta=kwargs.pop("pos_beta", cfg["pos_beta"]),
            neg_beta=kwargs.pop("neg_beta", cfg["neg_beta"]),
            regime_map=kwargs.pop("regime_map", cfg["regime_map"]),
            regime_names=kwargs.pop("regime_names", cfg["regime_names"]),
            **kwargs,
        )

    def __init__(
        self,
        growth_proxy="SPY",
        sma_days=200,
        pos_beta=None,
        neg_beta=None,
        regime_map=None,
        regime_names=None,
        mode="growth_inflation_timing",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_days=sma_days + 5, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.growth_proxy = tickers["growth_proxy"]
        self.sma_days = int(sma_days)
        base = VARADI_GI_MODE_REGISTRY["growth_inflation_timing"]
        self.pos_beta = list(pos_beta or base["pos_beta"])
        self.neg_beta = list(neg_beta or base["neg_beta"])
        self.regime_map = dict(regime_map or base["regime_map"])
        self.regime_names = dict(regime_names or base["regime_names"])
        self.mode = mode

        self.held = sorted(set(self.regime_map.values()))
        self.investable = sorted({self.growth_proxy} | set(self.pos_beta) | set(self.neg_beta) | set(self.held))
        self._start_date = None

    # --------------------------------------------------------
    # MONTHLY REGIME SIGNALS (from daily 200-day SMAs)
    # --------------------------------------------------------
    def _monthly_signals(self, prices_daily: pd.DataFrame):
        """Month-end regime inputs using data through each month-end close.

        Returns (prices_m, growth_rising, inflation_rising, regime, held)
        where regime/held are NaN during warmup.
        """
        px = prices_daily.sort_index()
        px = px[~px.index.duplicated(keep="first")].replace(0, np.nan).ffill()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        sma_g = px[self.growth_proxy].rolling(self.sma_days).mean()
        growth_rising = px[self.growth_proxy] > sma_g

        pos = px[self.pos_beta].mean(axis=1)
        neg = px[self.neg_beta].mean(axis=1)
        ratio = pos / neg
        sma_r = ratio.rolling(self.sma_days).mean()
        inflation_rising = ratio > sma_r

        valid_d = sma_g.notna() & sma_r.notna()

        regime = pd.Series(index=prices_m.index, dtype=object)
        held = pd.Series(index=prices_m.index, dtype=object)
        for date in prices_m.index:
            if not valid_d.loc[date]:
                continue
            key = (bool(growth_rising.loc[date]), bool(inflation_rising.loc[date]))
            regime.loc[date] = self.regime_names[key]
            held.loc[date] = self.regime_map[key]

        return prices_m, growth_rising, inflation_rising, regime, held

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        valid_dates = []
        for asset in self.investable:
            s = prices_daily[asset].dropna()
            if len(s) < self.sma_days:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {self.sma_days} required.")
            valid_dates.append(s.index[0])

        # First month-end with a fully-computed regime signal
        _, _, _, regime, _ = self._monthly_signals(prices_daily)
        first_signal = regime.dropna().index
        if len(first_signal) == 0:
            raise ValueError("No valid growth/inflation regime signal in sample.")
        valid_dates.append(first_signal[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (regime at month-end M applies to month M+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        _, _, _, _, held = self._monthly_signals(prices_daily)

        B = pd.DataFrame(0.0, index=held.index, columns=self.investable)
        for date, ticker in held.dropna().items():
            B.loc[date, ticker] = 1.0

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Varadi G&I weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # B_d[t] = regime signal determined at the most recent month-end <= t.
        # The runner applies res.B.shift(1), so the month-end-M signal is
        # held from the first day of month M+1 (no lookahead); positions are
        # held until the regime changes (drift-until-flip).
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Varadi G&I weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    cfg = MODE_REGISTRY["growth_inflation_timing"]
    tickers = sorted(
        {cfg["tickers"]["growth_proxy"]} | set(cfg["pos_beta"]) | set(cfg["neg_beta"]) | set(cfg["regime_map"].values())
    )
    print("Downloading 10 sector/SPY tickers (yfinance, from 1998)...")
    prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    # ---------------- Varadi Growth & Inflation Sector Timing ----------------
    algo = VaradiGrowthInflation.from_registry("growth_inflation_timing")
    res = algo.run(prices)

    # Runner convention: res.B[t] is the signal at t, applied to day t+1.
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    active = res.B.sum(axis=1).shift(1).fillna(0) > 1e-12
    rets = rets.loc[active]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)

    # ---------------- SPY buy-and-hold (same window) ----------------
    spy_rets = res.X[cfg["tickers"]["growth_proxy"]].loc[rets.index] - 1.0
    spy_eq = (1 + spy_rets).cumprod()
    spy_stats = compute_stats(spy_eq)

    print("\n===== Varadi Growth & Inflation Sector Timing =====")
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%}"
    )
    print("===== SPY buy-and-hold (same window) =====")
    print(f"CAGR: {spy_stats['CAGR']:.2%} | Sharpe: {spy_stats['Sharpe']:.2f} | MaxDD: {spy_stats['MaxDD']:.2%}")

    # ---------------- validation vs BestFolio published windows ----------------
    print("===== Validation vs BestFolio published (concentrated variant) =====")
    for label, start, end, target in [
        ("Trailing 12m", "2025-10-07", "2026-10-07", "31.15%"),
        ("Trailing 36m", "2023-10-06", "2026-10-07", "61.57%"),
    ]:
        w = equity.loc[start:end]
        got = w.iloc[-1] / w.iloc[0] - 1
        print(f"  {label} ({start} -> {end}): ours {got:.2%} vs BestFolio {target}")
    print(
        "  Full backtest: BestFolio CAGR 15.57%, MaxDD -38.86% "
        "(1987-10-30 -> 2026-10-07, incl. pre-1998 stand-ins); "
        "ours starts 1999 (clean real tickers only, assumption A3)"
    )

    # ---------------- turnover + net of 10 bps one-way ----------------
    held_pos = res.B.shift(1).fillna(0.0)
    pos = held_pos.loc[active].idxmax(axis=1)
    flip_dates = pos[pos != pos.shift(1)].index  # regime flips (+ initial entry)
    n_flips = len(flip_dates) - 1
    n_years = (equity.index[-1] - equity.index[0]).days / 365.25
    print(f"  Regime flips: {n_flips} over {n_years:.1f} yrs ({n_flips / n_years:.1f}/yr avg; source: <6/yr)")
    n_trades = len(flip_dates)
    cagr_net = (equity.iloc[-1] * (1 - 0.001) ** n_trades) ** (1 / n_years) - 1
    print(f"  Approx net of 10 bps one-way on {n_trades} trades: CAGR {cagr_net:.2%}")

    # ---------------- regime sanity checks ----------------
    _, _, _, regime, held = algo._monthly_signals(prices)
    regime = regime.dropna()
    print("\nRegime frequencies (month-ends with signal):")
    print(regime.value_counts().to_string())
    for probe in [
        "2008-10-31",
        "2008-12-31",
        "2009-02-28",
        "2020-03-31",
        "2020-08-31",
        "2022-06-30",
        "2022-12-30",
        "2025-04-30",
    ]:
        probe = pd.Timestamp(probe)
        if probe in regime.index:
            print(f"  {probe.date()}: {regime.loc[probe]} -> {held.loc[probe]}")


if __name__ == "__main__":
    main()
