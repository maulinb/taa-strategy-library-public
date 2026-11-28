#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DOWNSIDE RISK PARITY (Luo-style)
================================

SOURCE:
  - Paper: Luo et al., "Downside Risk Parity", Journal of Portfolio
    Management (2022).
    - Status: LABELED RECONSTRUCTION (paper paywalled; concept-level
      replication). The published concept: risk parity on DOWNSIDE
      SEMIVARIANCE -- equal downside-risk contribution from each asset
      rather than equal total-volatility contribution.
    - What was implemented (concrete construction rule): weights inversely
      proportional to downside semideviation (computed on NEGATIVE daily
      returns only, 52-week lookback), rebalanced monthly:
        sd_i(t) = sqrt( mean( r_d^2 ) over days d in [t-252d, t] with r_d < 0 )
        w_i(t)  = (1 / sd_i(t)) / sum_j (1 / sd_j(t))
      Long-only, fully invested (weights sum to 1, no leverage).
    - Our deviations/choices (documented):
      D1. Universe = SPY / TLT / GLD / DBC (multi-asset ETF set); the
      paper's exact universe is behind the paywall.
      D2. No leverage / vol target: the concept as published is a
      downside-risk-parity weighting rule; we keep it unlevered at 100%
      invested rather than inventing a vol target.
      D3. Semideviation uses a zero threshold on daily total returns
      (Markowitz downside semivariance); the paper may use a different
      threshold/frequency -- not verifiable from the abstract-level
      concept.
    - Validation: no published figures replicated (paywalled). This is a
      concept build; treat all numbers as our implementation's, not the
      paper's. See WHERE TO FIND RESULTS.
    - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
      only, original untouched): downside_rp_ext — DBC→PCRIX labeled
      proxy (different commodity index + TIPS collateral). Seam: PCRIX
      first valid 2002-07-01; _ext window starts 2005-11-30 (GLD
      2004-11-18 + 252-trading-day lookback). Measured overlap cost
      (total-return legs, 2006-02-06→2026-11-23): PCRIX trails DBC by
      −0.53pp/yr CAGR, monthly-return corr 0.907. Runner-verified
      window/figures (paper map): Runner-verified (FILE_FILTER trial run 2,
      Nov 25, 2026, EXIT=0, 79 runs, 0 omitted): downside_rp_ext
      2005-11-30→2026-11-23, 7.47%/0.81/MaxDD-d −23.48% (MaxDD-m −21.26%),
      daily leg. Overlap vs downside_rp (2007-01-31→2026-11-23) −0.11pp
      CAGR — PASS (bar 0.30pp). MaxDD caveat (disclose per mode, T1
      precedent): the _ext MaxDD is 2.53pp deeper daily / 3.16pp deeper
      monthly — same GFC episode, ext trough 2008-10-27 vs orig
      2008-11-12 (PCRIX fell harder/longer than DBC in 2008).

ALGORITHM INTUITION:
  Standard risk parity treats upside and downside volatility as equally
  bad -- but investors only fear the downside. Weighting by inverse
  downside semideviation tilts toward assets whose losses are small and
  rare, so each asset contributes the same amount of *pain* rather than
  the same amount of *wiggle*. In practice this overweights bonds and
  gold (small, infrequent down days) relative to equities and
  commodities.

WHEN IT WORKS:
  Equity-led drawdowns where bonds/gold hold up: the downside-RP
  portfolio is structurally overweight the low-downside-vol assets that
  cushion the fall.

WHEN IT DOESN'T:
  Joint selloffs (2022-style) where the "safe" sleeves also post negative
  days -- downside semideviations spike together and the parity breaks
  down; strong equity bull markets where the structural underweight to
  stocks drags on returns.

PAPER-UNIQUE ITEMS:
  - Downside semideviation on negative daily returns only (zero
    threshold), 52-week trailing window -- not total volatility.
  - w_i proportional to 1/sd_i, renormalized to sum to 1; monthly
    rebalance; no leverage, no vol target.

DRAWDOWN ANATOMY:
  (Observed from our backtest, downside_rp, 2007-02-28 -> 2026-10-13:
  7.50% CAGR / 0.91 Sharpe / -20.97% MaxDD / 8.3% vol. All episodes
  observed, none inferred.)
  1. Jul -> Nov 2008, -21.0% (recovered May 2010). GFC: all four sleeves
     printed negative down-days together, so downside semideviations
     spiked in unison and the parity could not diversify -- the exact
     regime where "equal downside contribution" breaks. DBC collapsed
     with equities; TLT's flight-to-quality bid only partly offset.
  2. Mar -> Oct 2022, -19.0% (recovered Mar 2024). Joint stock/bond
     selloff: TLT's downside semideviation spiked as bonds crashed, so
     the rule mechanically cut bond weight into further weakness --
     procyclical de-risking that locked in the underweight through the
     2023 rebound.
  3. Jun 2014 -> Jan 2016, -17.5% (recovered Aug 2017). Oil/commodity
     grind lower: DBC's persistent negative down-days produced a slow
     bleed rather than a crash; the rule kept commodities at a reduced
     but nonzero weight throughout.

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
    "yahoo": ["DBC", "GLD", "PCRIX", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DOWNSIDE RISK PARITY — MODE REGISTRY
# ============================================================
DOWNSIDERISKPARITY_MODE_REGISTRY = {
    "downside_rp": {
        "label": "Downside Risk Parity (Luo-style, inverse downside-semidev)",
        "universe": ["SPY", "TLT", "GLD", "DBC"],
        "citation": (
            "Luo et al., J. Portfolio Management 2022 (labeled "
            "reconstruction): risk parity on downside semivariance -- "
            "weights inversely proportional to downside semideviation "
            "(negative daily returns only, 52w lookback), monthly "
            "rebalance; SPY/TLT/GLD/DBC"
        ),
    },
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Labeled proxy extension: DBC→PCRIX (different commodity
# index + TIPS collateral; monthly-return corr 0.907, fund-level overlap
# cost −0.53pp/yr CAGR on 2006-02-06→2026-11-23 — a labeled PROXY, not a
# same-index splice). Seam: PCRIX first valid 2002-07-01; the _ext window
# starts 2005-11-30 (next binder GLD 2004-11-18 + 252-trading-day
# lookback). Original mode untouched. No PANEL_UNIVERSE needed:
# self.universe already declares the mode's tickers (column scope via
# _mode_panel_universe).
DOWNSIDERISKPARITY_MODE_REGISTRY["downside_rp_ext"] = {
    "label": "Downside Risk Parity (Luo-style, inverse downside-semidev) [extended: DBC→PCRIX proxy]",
    "universe": ["SPY", "TLT", "GLD", "PCRIX"],
    "citation": (
        "Luo et al., J. Portfolio Management 2022 (labeled "
        "reconstruction): risk parity on downside semivariance -- "
        "weights inversely proportional to downside semideviation "
        "(negative daily returns only, 52w lookback), monthly "
        "rebalance; SPY/TLT/GLD/PCRIX"
    ),
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DownsideRiskParity": ["downside_rp", "downside_rp_ext"]}

LOOKBACK_DAYS = 252  # paper-concept: 52-week lookback


# ============================================================
# DOWNSIDE RISK PARITY
# ============================================================
class DownsideRiskParity(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DownsideRiskParity":
        key = mode.lower()
        if key not in DOWNSIDERISKPARITY_MODE_REGISTRY:
            raise ValueError(f"Unknown DownsideRiskParity registry mode: {mode}")
        cfg = DOWNSIDERISKPARITY_MODE_REGISTRY[key].copy()
        return DownsideRiskParity(
            universe=kwargs.pop("universe", cfg["universe"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, universe, mode="downside_rp", **kwargs):
        # 252 trading days of daily history; 13 months is a safe buffer.
        super().__init__(min_history_months=13, **kwargs)
        self.universe = list(universe)
        self.mode = mode
        self.all_assets = list(self.universe)
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        need_days = LOOKBACK_DAYS + 5
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need_days:
                raise ValueError(f"{asset} has only {len(s)} daily observations; {need_days} required.")
            valid_dates.append(s.index[need_days - 1])
        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        rets_d = px.pct_change(fill_method=None)

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)

        for t in month_ends:
            hist = rets_d.loc[:t].tail(LOOKBACK_DAYS)
            if len(hist) < LOOKBACK_DAYS:
                continue  # warmup: no position
            neg = hist.where(hist < 0, 0.0)
            # Downside semideviation: sqrt(mean of squared negative returns).
            semidev = np.sqrt((neg**2).mean())
            semidev = semidev.replace(0, np.nan)
            if semidev.isna().all():
                continue
            score = 1.0 / semidev
            w = score / score.sum()
            B.loc[t] = w.reindex(self.investable).fillna(0.0)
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

        # Convention A (repo standard): B_d[t] carries the weights decided
        # at close t; the runner's B.shift(1) applies the one-day execution
        # lag. Do NOT pre-shift here.
        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        # Guard: weights must sum to 1 (fully invested, no leverage).
        daily_sums = B_d.sum(axis=1)
        live = daily_sums > 1e-12
        if (np.abs(daily_sums[live] - 1.0) > 1e-6).any():
            bad = daily_sums[live][np.abs(daily_sums[live] - 1.0) > 1e-6].index[0]
            raise RuntimeError(f"DownsideRiskParity daily weights do not sum to 1. First bad date: {bad}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN (smoke validation)
# ============================================================
from taa_common.metrics import drawdown_episodes_top_n as _drawdown_episodes


def main():
    import sys

    sys.path.insert(0, ".")
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    cfg = DOWNSIDERISKPARITY_MODE_REGISTRY["downside_rp"]
    print("Loading prices (local cache first)...", flush=True)
    prices = load_prices_with_fallback(cfg["universe"], force_local=True)

    print("\n>>> Running: downside_rp")
    algo = DownsideRiskParity.from_registry("downside_rp")
    res = algo.run(prices)

    invested = res.B.sum(axis=1)
    first_active = invested[invested > 1e-12].index[0]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
    )
    # Average weights (allocation character of downside-RP).
    avg_w = res.B.loc[first_active:].mean()
    print("Avg weights: " + ", ".join(f"{c} {w:.1%}" for c, w in avg_w.items()))
    for peak, trough, depth in _drawdown_episodes(equity):
        print(f"  DD episode: peak {peak.date()} -> trough {trough.date()} ({depth:.2%})")


if __name__ == "__main__":
    main()
