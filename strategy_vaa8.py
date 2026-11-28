#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller & Jan Willem Keuning (2017), "Breadth Momentum and Vigilant Asset Allocation"
  - URL: SSRN abstract=3002624
  - Local PDF: docs/literature/priority/allocatesmartly-vaa-balanced.pdf
  - Status: labeled reconstruction
  - What we implemented: 13612W breadth momentum; BINARY regime switch —
    if num_bad (offensive assets with 13612W mom <= 0) >= B, allocate
    100% to the best-momentum defensive bond; otherwise hold the top-T
    offensive assets equal-weight. Best-of-3-bonds defense.
  - Our deviations: (D1) Binary 100% switch vs the paper's GRADUAL cash
    fraction CF=(1/T)*floor(b*T/B) blended against the top-T offensive
    sleeve — default modes keep the binary switch; the vaa_g12_et mode
    (added 2026-10-15) implements the paper's VAA-ET gradual blend.
    (D2) G4 uses B=4 vs the paper's own optimum B=1
    (we apply B=4 uniformly across modes). (D3) Defensive bond universe
    VFISX/VFITX/VUSTX vs the paper's SHY/IEF/LQD.
  - Validation: Ours 9.83%/0.6041/-32.87% (VAA g12, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file (code B=4 vs paper B=1)

Vigilant Asset Allocation (VAA) - Full Suite (G12, G4, U15, U6)
Using Deep History Mutual Fund Proxies
Based on: Keller & Keuning (2017)

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 11.77%/0.90/-31.31% vol 13.14% (2003-08-01->2026-10-09) vs aggressive vaa_g12 12.32%/0.75/-30.66% vol 16.42% same window: vol lower, Sharpe higher - matches AS 'reduced volatility' claim

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: (D1) binary 100% defensive switch
  vs the paper's gradual cash fraction CF=(1/T)*floor(b*T/B); (D2) G4
  uses B=4 vs the paper's optimum B=1; (D3) defensive universe
  VFISX/VFITX/VUSTX vs SHY/IEF/LQD. No public hard numbers (AS member
  charts); paper backtests 1970+. vaa_balanced (G12/T5/B4) is an
  AllocateSmartly variant mode. Replication status: labeled
  reconstruction.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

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

import math

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from strategy_haa3 import load_prices_with_fallback, plot_haa_comparison_dashboard
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "EWJ",
        "NAESX",
        "PCRIX",
        "QQQ",
        "USERX",
        "VAW",
        "VBMFX",
        "VCR",
        "VDC",
        "VDE",
        "VEIEX",
        "VFH",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGSIX",
        "VGT",
        "VGTSX",
        "VHT",
        "VIGRX",
        "VIS",
        "VIVAX",
        "VOX",
        "VUSTX",
        "VWEHX",
        "VWESX",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# =============================================================================
# VAA MODE REGISTRY
# =============================================================================

VAA_MODE_REGISTRY = {
    "vaa_g12": {
        "label": "VAA Global 12 (G12/T2)",
        "offensive_assets": [
            "VFINX",
            "NAESX",
            "QQQ",
            "VGTSX",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "USERX",
            "VUSTX",
            "VBMFX",
            "VIGRX",
        ],
        "defensive_assets": ["VFISX", "VFITX", "VUSTX"],
        "top_offensive": 2,
        "breadth_B": 4,
    },
    "vaa_g4": {
        "label": "VAA Global 4 (G4/T1)",
        "offensive_assets": ["VFINX", "VGTSX", "VEIEX", "VBMFX"],
        "defensive_assets": ["VFISX", "VFITX", "VUSTX"],
        "top_offensive": 1,
        "breadth_B": 4,
    },
    "vaa_u15": {
        "label": "VAA US 15 (U15/T4)",
        "offensive_assets": [
            "VFINX",
            "VOX",
            "VCR",
            "VDC",
            "VDE",
            "VFH",
            "VHT",
            "VIS",
            "VGT",
            "VAW",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VWEHX",
        ],
        "defensive_assets": ["VFISX", "VFITX", "VWESX"],
        "top_offensive": 4,
        "breadth_B": 3,
    },
    "vaa_u6": {
        "label": "VAA US 6 (U6/T6)",
        "offensive_assets": ["VFINX", "NAESX", "VIGRX", "VIVAX", "VFISX", "VWESX"],
        "defensive_assets": ["VFISX", "VFITX", "VWESX"],
        "top_offensive": 6,
        "breadth_B": 1,
    },
    "vaa_balanced": {
        "label": "VAA Balanced (G12/T5/B4, AllocateSmartly)",
        "offensive_assets": [
            "VFINX",
            "NAESX",
            "QQQ",
            "VGTSX",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "USERX",
            "VUSTX",
            "VBMFX",
            "VIGRX",
        ],
        "defensive_assets": ["VFISX", "VFITX", "VUSTX"],
        "top_offensive": 5,
        "breadth_B": 4,
    },
    # Paper mode (Keller & Keuning 2017, VAA-ET): gradual cash fraction
    # CF=(1/T)*floor(b*T/B) replacing the worst top-T assets with cash,
    # instead of the binary all-or-nothing defensive switch. Added
    # 2026-10-15 per paper-vs-code review.
    "vaa_g12_et": {
        "label": "VAA Global 12 Easy-Trading (G12/T2/B4, paper CF)",
        "offensive_assets": [
            "VFINX",
            "NAESX",
            "QQQ",
            "VGTSX",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "USERX",
            "VUSTX",
            "VBMFX",
            "VIGRX",
        ],
        "defensive_assets": ["VFISX", "VFITX", "VUSTX"],
        "top_offensive": 2,
        "breadth_B": 4,
        "gradual_cf": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "VigilantAssetAllocation": [
        "vaa_g12",
        "vaa_g4",
        "vaa_u15",
        "vaa_u6",
        "vaa_balanced",
        "vaa_g12_et",
        "vaa_g12_sahm",
        "vaa_g4_sahm",
        "vaa_u15_sahm",
        "vaa_u6_sahm",
        "vaa_balanced_sahm",
        "vaa_g12_et_sahm",
    ],
}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# defensive regime is gated by the Sahm Rule recession indicator: the
# strategy goes defensive only when its breadth trigger fires AND the Sahm
# Rule signals a recession (research/beargate_reentry/, Oct 2026: +0.7pp to
# +3.7pp CAGR across the 10 defensive algos, ~80% fewer false defensive
# months). Existing modes are untouched.
for _k in list(VAA_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(VAA_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    VAA_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


# =============================================================================
# VAA STRATEGY
# =============================================================================


class VigilantAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs):
        key = mode.lower()

        if key not in VAA_MODE_REGISTRY:
            raise ValueError(f"Unknown VAA mode '{mode}'. Available modes: {list(VAA_MODE_REGISTRY.keys())}")

        cfg = VAA_MODE_REGISTRY[key]

        return VigilantAssetAllocation(
            offensive_assets=cfg["offensive_assets"],
            defensive_assets=cfg["defensive_assets"],
            top_offensive=cfg["top_offensive"],
            breadth_B=cfg["breadth_B"],
            mode=key,
            sahm_gate=cfg.get("sahm_gate", False),
            gradual_cf=cfg.get("gradual_cf", False),
            **kwargs,
        )

    def __init__(
        self,
        offensive_assets,
        defensive_assets,
        top_offensive,
        breadth_B,
        mode="vaa",
        sahm_gate=False,
        gradual_cf=False,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)

        self.offensive_assets = list(offensive_assets)
        self.defensive_assets = list(defensive_assets)

        self.full_universe = sorted(set(self.offensive_assets) | set(self.defensive_assets))

        self.T = int(top_offensive)
        self.B = int(breadth_B)
        self.mode = mode
        self.sahm_gate = bool(sahm_gate)
        # AUDIT FIX 2026-10-15: paper mode (Keller & Keuning 2017, VAA-ET).
        # Gradual cash fraction CF=(1/T)*floor(b*T/B), max 1: the worst
        # floor(b*T/B) of the top T are replaced by cash instead of the
        # binary all-or-nothing defensive switch. Default False preserves
        # the existing binary behavior.
        self.gradual_cf = bool(gradual_cf)
        self._start_date = None

    # =========================================================================
    # ACTUAL LAST TRADING DAY OF EACH CALENDAR MONTH
    # =========================================================================

    @staticmethod
    def _monthly_last_trading_day(prices_daily: pd.DataFrame) -> pd.DataFrame:
        """
        Construct monthly prices using the actual last trading day present
        in the supplied daily dataset for each calendar month.

        This replaces resample("BM").last().
        """

        prices_daily = prices_daily.sort_index()

        return prices_daily.groupby(prices_daily.index.to_period("M")).tail(1).copy()

    # =========================================================================
    # SYNCHRONIZE ALL VAA TICKERS
    # =========================================================================

    def _align_valid_dates(self, prices_daily):
        """
        Create a synchronized VAA price dataset.

        A date is retained only when EVERY required VAA ticker has a valid,
        finite, positive price.

        This means:
            - Different ticker start dates are automatically aligned.
            - Dates with a missing value in any ticker are removed for ALL.
            - No ticker is silently removed from the VAA universe.
            - The resulting dataset always has a common valid observation
              set across the entire VAA universe.

        The benchmark is intentionally not included here.
        """

        required = self.full_universe

        # ---------------------------------------------------------------------
        # Required columns
        # ---------------------------------------------------------------------

        missing_columns = [ticker for ticker in required if ticker not in prices_daily.columns]

        if missing_columns:
            raise ValueError(f"VAA price data is missing required tickers: {missing_columns}")

        # ---------------------------------------------------------------------
        # Select only VAA assets and ensure chronological order.
        # ---------------------------------------------------------------------

        px = prices_daily[required].copy().sort_index()

        # ---------------------------------------------------------------------
        # Convert all prices to numeric.
        # Non-numeric values become NaN and will therefore be removed.
        # ---------------------------------------------------------------------

        for ticker in required:
            px[ticker] = pd.to_numeric(px[ticker], errors="coerce")

        # ---------------------------------------------------------------------
        # Convert non-finite values to NaN.
        # ---------------------------------------------------------------------

        px = px.replace([np.inf, -np.inf], np.nan)

        # ---------------------------------------------------------------------
        # Remove dates where ANY VAA ticker is missing.
        # ---------------------------------------------------------------------

        px = px.dropna(axis=0, how="any")

        # ---------------------------------------------------------------------
        # Remove dates where ANY VAA ticker has a non-positive price.
        # ---------------------------------------------------------------------

        positive_mask = (px > 0).all(axis=1)

        px = px.loc[positive_mask]

        # ---------------------------------------------------------------------
        # Make sure something remains.
        # ---------------------------------------------------------------------

        if px.empty:
            raise ValueError("No common valid dates remain after aligning all required VAA tickers.")

        # ---------------------------------------------------------------------
        # Require sufficient common monthly history.
        # ---------------------------------------------------------------------

        prices_m = self._monthly_last_trading_day(px)

        if len(prices_m) < 13:
            raise ValueError(
                "Insufficient common monthly history after aligning "
                "all VAA tickers: "
                f"{len(prices_m)} months available, need at least 13."
            )

        return px

    # =========================================================================
    # 13612W MOMENTUM
    # =========================================================================

    @staticmethod
    def _mom_13612W(prices_m: pd.Series):

        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)

        return 12 * r1 + 4 * r3 + 2 * r6 + r12

    # =========================================================================
    # VALID START DATE
    # =========================================================================

    def compute_valid_start_date(self, prices_daily):

        # ---------------------------------------------------------------------
        # First synchronize all VAA assets.
        # ---------------------------------------------------------------------

        aligned_prices = self._align_valid_dates(prices_daily)

        # ---------------------------------------------------------------------
        # Actual last trading day of each calendar month.
        # ---------------------------------------------------------------------

        prices_m = self._monthly_last_trading_day(aligned_prices)

        # ---------------------------------------------------------------------
        # Since the data is synchronized, every ticker has the same
        # monthly observation dates.
        #
        # The first usable 13612W signal requires 12 months of lookback,
        # therefore the first valid signal is monthly observation #13.
        # ---------------------------------------------------------------------

        if len(prices_m) < 13:
            raise ValueError(
                f"Insufficient monthly history for VAA: {len(prices_m)} months available, need at least 13."
            )

        return prices_m.index[12]

    # =========================================================================
    # MONTHLY WEIGHTS
    # =========================================================================

    def _compute_monthly_weights(self, prices_daily):

        # ---------------------------------------------------------------------
        # Synchronize all required VAA tickers.
        # ---------------------------------------------------------------------

        prices_daily = self._align_valid_dates(prices_daily)

        # ---------------------------------------------------------------------
        # Actual last trading day of each calendar month.
        # ---------------------------------------------------------------------

        prices_m = self._monthly_last_trading_day(prices_daily)

        # ---------------------------------------------------------------------
        # Calculate 13612W momentum for EVERY asset.
        # ---------------------------------------------------------------------

        mom = pd.DataFrame({a: self._mom_13612W(prices_m[a]) for a in self.full_universe})

        # ---------------------------------------------------------------------
        # Monthly weights.
        # ---------------------------------------------------------------------

        weights = pd.DataFrame(0.0, index=prices_m.index, columns=self.full_universe)

        # Sahm gate (#78): defensive only when the breadth trigger fires
        # AND the Sahm Rule signals a recession.
        sahm_trig = None
        if self.sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(prices_m.index)

        for date in prices_m.index:
            # -----------------------------------------------------------------
            # Offensive universe.
            #
            # Do NOT drop NaNs here. The synchronized dataset guarantees
            # that all assets have valid prices on the relevant dates.
            # -----------------------------------------------------------------

            off_mom = mom.loc[date, self.offensive_assets]

            # -----------------------------------------------------------------
            # Before the first 12-month momentum observation, no signal exists.
            # -----------------------------------------------------------------

            if off_mom.isna().any():
                # This is expected for the first 12 monthly observations.
                # Leave weights at zero.
                continue

            # -----------------------------------------------------------------
            # Count offensive assets with non-positive momentum.
            # -----------------------------------------------------------------

            num_bad = (off_mom <= 0).sum()

            # -----------------------------------------------------------------
            # Paper mode (VAA-ET): gradual cash fraction.
            #
            # Paper (Keller & Keuning 2017): CF=(1/T)*floor(b*T/B), max 1.
            # The worst floor(b*T/B) of the top T are REPLACED by cash
            # (best defensive bond) instead of sizing down — each kept
            # risky asset holds 1/T and cash holds n_cash/T.
            # -----------------------------------------------------------------

            if self.gradual_cf:
                n_cash = min(self.T, math.floor(num_bad * self.T / self.B))

                if self.sahm_gate and n_cash > 0:
                    # #78 analog: take crash protection only when the Sahm
                    # Rule confirms a recession; otherwise stay offensive.
                    if not bool(sahm_trig.get(date, False)):
                        n_cash = 0

                def_mom = mom.loc[date, self.defensive_assets]

                if def_mom.isna().any():
                    # This is expected only before the first valid
                    # 12-month momentum observation.
                    continue

                best_def = def_mom.idxmax()

                top_assets = off_mom.nlargest(self.T).index

                if len(top_assets) != self.T:
                    raise ValueError(
                        f"Unable to select {self.T} offensive assets on {date}. Selected: {list(top_assets)}"
                    )

                kept = top_assets[: self.T - n_cash]

                weights.loc[date, kept] = 1.0 / self.T

                if n_cash:
                    weights.loc[date, best_def] = n_cash / self.T

            # -----------------------------------------------------------------
            # Binary regime (default): all-or-nothing defensive switch.
            # -----------------------------------------------------------------

            else:
                is_defensive = num_bad >= self.B
                if self.sahm_gate and is_defensive:
                    # #78: gate the defensive regime on the Sahm Rule.
                    is_defensive = bool(sahm_trig.get(date, False))

                if is_defensive:
                    def_mom = mom.loc[date, self.defensive_assets]

                    if def_mom.isna().any():
                        # This is expected only before the first valid
                        # 12-month momentum observation.
                        continue

                    best_def = def_mom.idxmax()

                    weights.loc[date, best_def] = 1.0

                # -----------------------------------------------------------------
                # Offensive regime.
                # -----------------------------------------------------------------

                else:
                    top_assets = off_mom.nlargest(self.T).index

                    if len(top_assets) != self.T:
                        raise ValueError(
                            f"Unable to select {self.T} offensive assets on {date}. Selected: {list(top_assets)}"
                        )

                    weights.loc[date, top_assets] = 1.0 / len(top_assets)

        # =========================================================================
        # WEIGHT CHECKS
        # =========================================================================

        row_sums = weights.sum(axis=1)

        invalid = ~np.isclose(row_sums.values, 0.0) & ~np.isclose(row_sums.values, 1.0)

        if invalid.any():
            bad_dates = weights.index[invalid]

            raise ValueError(f"VAA monthly weights do not sum to 0 or 1 on dates: {list(bad_dates)}")

        return weights

    # =========================================================================
    # DAILY EXECUTION
    # =========================================================================

    def run_daily_direct(self, prices_daily, initial_wealth=1.0, **kwargs):

        # ---------------------------------------------------------------------
        # Synchronize ALL VAA tickers.
        # ---------------------------------------------------------------------

        prices_daily = self._align_valid_dates(prices_daily)

        # ---------------------------------------------------------------------
        # Compute monthly signals from synchronized data.
        # ---------------------------------------------------------------------

        monthly_weights = self._compute_monthly_weights(prices_daily)

        # ---------------------------------------------------------------------
        # First truly valid VAA trading date.
        # ---------------------------------------------------------------------

        start_date = self.compute_valid_start_date(prices_daily)

        self._start_date = start_date

        # ---------------------------------------------------------------------
        # Daily prices from the common valid start date.
        # ---------------------------------------------------------------------

        px = prices_daily[self.full_universe].loc[start_date:].sort_index()

        # ---------------------------------------------------------------------
        # This should already be guaranteed by _align_valid_dates().
        # Keep the explicit check as a safety guard.
        # ---------------------------------------------------------------------

        if px.empty:
            raise ValueError(f"No synchronized VAA price data exists from {start_date} onward.")

        if px.isna().any().any():
            raise ValueError(f"Unexpected missing VAA execution data after {start_date}.")

        if not np.isfinite(px.to_numpy()).all():
            raise ValueError(f"Unexpected non-finite VAA execution prices after {start_date}.")

        if (px <= 0).any().any():
            raise ValueError(f"Unexpected non-positive VAA execution prices after {start_date}.")

        # ---------------------------------------------------------------------
        # Daily return multipliers.
        # ---------------------------------------------------------------------

        X_d = px.pct_change().add(1.0).fillna(1.0)

        # ---------------------------------------------------------------------
        # Convention A: weights_d[t] = signal decided at month-end t
        # (no lookahead); the runner's B.shift(1) applies the t+1
        # execution lag.
        # ---------------------------------------------------------------------

        combined_index = monthly_weights.index.union(px.index).sort_values()

        weights_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index).fillna(0.0)

        # ---------------------------------------------------------------------
        # Final daily weight validation.
        # ---------------------------------------------------------------------

        row_sums = weights_d.sum(axis=1)

        invalid_weights = ~(np.isclose(row_sums.values, 0.0) | np.isclose(row_sums.values, 1.0))

        if invalid_weights.any():
            bad_dates = weights_d.index[invalid_weights]

            raise ValueError(f"VAA daily weights do not sum to 0 or 1 on dates: {list(bad_dates)}")

        # ---------------------------------------------------------------------
        # Run through the common AlgoResult framework.
        # ---------------------------------------------------------------------

        res = AlgoResult(X_d, weights_d, initial_wealth=initial_wealth)

        res.mode = self.mode

        return res

    # =========================================================================
    # RUN
    # =========================================================================

    def run(self, prices, initial_wealth=1.0, **kwargs):

        required = list(dict.fromkeys(self.offensive_assets + self.defensive_assets))

        missing = [a for a in required if a not in prices.columns]

        if missing:
            raise ValueError(f"Missing required VAA assets: {missing}")

        prices = prices.copy()

        return self.run_daily_direct(prices, initial_wealth=initial_wealth, **kwargs)


# =============================================================================
# METRICS
# =============================================================================


def calculate_metrics(res):

    # Runner convention (Convention A): B[t] = decision at t, executed t+1.
    clean_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()

    cumulative = (1 + clean_rets).prod()

    wealth = (1 + clean_rets).cumprod()

    # Canonical definitions, proposal #34
    s = perf_stats(wealth)

    return {
        "Cumulative": cumulative,
        "CAGR": s["CAGR"],
        "Volatility": s["Vol"],
        "Sharpe": s["Sharpe"],
        "Max Drawdown": s["MaxDD"],
    }


# =============================================================================
# MAIN
# =============================================================================


def main():

    # =========================================================================
    # LOAD ALL VAA TICKERS
    # =========================================================================

    all_tickers = sorted(
        {ticker for cfg in VAA_MODE_REGISTRY.values() for ticker in (cfg["offensive_assets"] + cfg["defensive_assets"])}
    )

    prices = load_prices_with_fallback(all_tickers)

    if prices is None or prices.empty:
        raise ValueError("No price data available.")

    prices = prices.sort_index()

    # =========================================================================
    # RUN ALL VAA MODES
    # =========================================================================

    results = {}

    for mode in VAA_MODE_REGISTRY:
        print(f"\nRunning {mode}...")

        strategy = VigilantAssetAllocation.from_registry(mode)

        res = strategy.run(prices, initial_wealth=1.0)

        results[mode] = res

        metrics = calculate_metrics(res)

        print(
            f"{mode}: "
            f"CAGR={metrics['CAGR']:.2%}, "
            f"Vol={metrics['Volatility']:.2%}, "
            f"Sharpe={metrics['Sharpe']:.2f}, "
            f"MDD={metrics['Max Drawdown']:.2%}"
        )

    # =========================================================================
    # BENCHMARK
    # =========================================================================

    benchmark = "^GSPC"

    if benchmark in prices.columns:
        benchmark_prices = prices[benchmark].dropna().sort_index()

        if not benchmark_prices.empty:
            first_strategy_date = min(res.X.index.min() for res in results.values())

            benchmark_prices = benchmark_prices.loc[first_strategy_date:]

            if not benchmark_prices.empty:
                benchmark_wealth = benchmark_prices / benchmark_prices.iloc[0]

            else:
                benchmark_wealth = None

        else:
            benchmark_wealth = None

    else:
        benchmark_wealth = None

    # =========================================================================
    # DASHBOARD
    # =========================================================================

    try:
        plot_haa_comparison_dashboard(
            results=results,
            benchmark_wealth=benchmark_wealth,
            title="Vigilant Asset Allocation (VAA)",
        )

    except TypeError:
        try:
            plot_haa_comparison_dashboard(
                results,
                benchmark_wealth,
                "Vigilant Asset Allocation (VAA)",
            )

        except Exception as exc:
            print(f"Dashboard generation failed: {exc}")

    except Exception as exc:
        print(f"Dashboard generation failed: {exc}")


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    main()
