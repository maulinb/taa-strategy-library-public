#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Tom Carlson (2025), "Adaptive 60/40 Portfolio"
  - URL: portfoliooptimizer.io write-up
  - Status: labeled reconstruction
  - What we implemented: 60% SPY static; 40% → best of TLT/GLD/DBC by avg(1/3/6/12m absolute returns).
  - Our deviations: None for the vanilla rule; the cash_filter variant is a bonus extension by the implementer.
  - Validation: Ours 12.87%/0.9559/-35.08% (2007-02-28→2026-10-08); Sep2026 ours 1.16% vs Scoreboard 1.20%; YTD2026 ours 18.42% vs Scoreboard 16.70% — excellent
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: standard 12.82%/0.95/-35.33%, cash_filter 12.67%/0.95/-35.33% (2007-02-28→2026-10-12).
  - EXTENDED MODES 2026-11-25 (low-drawdown audit §2, batch E2; NEW modes
    only, originals unchanged): adaptive6040_standard_ext,
    adaptive6040_cash_filter_ext — defensive commodity leg DBC→PCRIX.
    Seam: PCRIX first valid 2002-07-01; _ext window starts 2005-11-30
    (GLD 2004-11-18 + 13 month-ends). Measured overlap cost (total-return
    legs, 2006-02-06→2026-11-23): PCRIX trails DBC by −0.53pp/yr CAGR,
    monthly-return corr 0.907. KNOWN DISCREPANCY: PCRIX tracks the
    Bloomberg Commodity index with TIPS collateral vs DBC's DBIQ
    Optimum Yield index — a labeled PROXY, not a same-index splice.
    Stress throttle: the originals are locked in at 0.5
    (data/stress_throttle_map.csv, Oct-10 test IMPROVED); the _ext modes
    carry the same 0.5 factor (lowdd trial T3 rule; see
    throttle_additions_E2.csv). Runner-verified windows/figures
    (paper map): Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026,
    EXIT=0, 79 runs, 0 omitted), daily leg: adaptive6040_standard_ext
    2005-11-30→2026-11-23, 11.75%/1.00/MaxDD-d −25.46% (MaxDD-m −20.01%);
    adaptive6040_cash_filter_ext same window, 11.70%/1.00/MaxDD-d −25.46%
    (MaxDD-m −20.01%). Overlap vs originals (2007-02-28→2026-11-23):
    −1.02pp / −0.93pp CAGR — FAIL (bar 0.30pp). Decomposed by the T3
    method (standalone run_daily_direct + apply_stress_throttle,
    curves reproduced to 0.0 max|diff|): clean swap gap −1.00pp /
    −0.92pp, throttle interaction −0.02pp / −0.01pp (negligible — the
    throttle is NOT the cause). Cause: defensive-sleeve SELECTION flips
    — holdings differ in 96/237 and 86/237 overlap months (the mode picks
    one defensive asset by momentum; PCRIX's momentum profile flips the
    winner: orig holds DBC 27–39% where the ext holds TLT 40%, or orig
    TLT where the ext holds PCRIX 38%). The fund-level −0.53pp/yr
    understates the mode effect because the selection changes which
    asset is held at 40%. KNOWN DISCREPANCY: the _ext modes trail their
    originals by ~1pp/yr on the overlap — the PCRIX proxy is a worse
    defensive sleeve in this rule, not just a worse leg.

Created on Fri Oct  9 2026

@author: maulin

CARLSON'S ADAPTIVE 60/40 — BestFolio TAA Scoreboard September 2026 batch
--------------------------------------------------------------------------
Tom Carlson (2025). Replace the static 40% bond sleeve of the classic 60/40
with a dynamic 40% allocation into whichever defensive asset shows the
strongest multi-period momentum among three liquid macro hedges.

Rules (from portfoliooptimizer.io's write-up of Carlson's construction
rules, verified Oct 9 2026 — FULLY SPECIFIED for the vanilla version):
  At each month-end:
    - 60% into US stocks (SPY) — static, no adaptivity here.
    - 40% into the best-ranked defensive asset, ranked by the equally
      weighted average of ABSOLUTE returns over 1, 3, 6 and 12-month
      lookbacks, among: TLT (long Treasuries), GLD (gold), DBC (broad
      commodities).
  No absolute-momentum filter in the vanilla version (the author notes
  such a filter exists in his separate "Defense First" framework).

Variants:
  - adaptive6040_standard: the vanilla rule above.
  - adaptive6040_cash_filter: bonus variant — the 40% sleeve goes to SHY
    when the winning defensive asset's aggregated momentum is negative.

CITATIONS:
  - Tom Carlson (2025): Adaptive 60/40 Portfolio (LinkedIn/original post).
  - portfoliooptimizer.io (2026): "Tom Carlson's Adaptive 60/40 Portfolio:
    Momentum-based Selection of Stock Diversifiers" — construction rules.
  - BestFolio strategy card: https://bestfolio.app/strategies
    (Adaptive 60/40; scoreboard Sep 2026: +1.2% month, +16.7% YTD)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that the allocation itself should adapt to conditions — shifting between aggressive and defensive sleeves based on volatility, momentum, or other regime signals. A meta-strategy: the allocation rule changes with the environment.

WHEN IT WORKS:
  Volatile regime-switching markets where static allocation would suffer — the adaptation moves to defense before deep drawdowns and re-risks for recoveries. Validated: Ours 12.87%/0.9559/-35.08% (2007-02-28→2026-10-08); Sep2026 ours 1.16% vs Scoreboard 1.20%; YTD2026 ours 18.42% vs Scoreboard 16.70% — excellent

WHEN IT DOESN'T:
  Whipsaw regimes where the adaptation triggers too often, generating turnover without benefit. Adaptation rules add parameters that can overfit to historical regime patterns that don't repeat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None for the vanilla rule; the cash_filter variant is a bonus extension by the implementer. Replication status: likely. Key parameters from source: 60%, 40%.

DRAWDOWN ANATOMY:
  - Episode: Whipsaw regimes: repeated -3% to -8% adaptation losses
    Cause: whipsaw
    Mechanism: The adaptation rule triggers defensive shifts on noise, then re-risks into continued chop. Each adaptation cycle costs turnover and timing slippage without capturing a real regime change.
    Recovery: Quick per-episode, but cumulative drag compounds in trendless markets.
    Lesson: Adaptive allocation needs a real regime to adapt to. In trendless chop, the adaptation IS the cost — consider whether the adaptation rule has a deadband or confirmation requirement.
    [inferred from strategy type]
  - Episode: 2020: adaptation lag in V-recovery
    Cause: V-shaped recovery
    Mechanism: Defensive adaptation triggered correctly into the crash, but the re-risking rule (requiring sustained calm or momentum recovery) lagged the violent rebound by weeks to months.
    Recovery: Re-risked late; missed the fastest gains.
    Lesson: Adaptive strategies are asymmetric: fast to defend, slow to re-risk. This is by design, but in V-recoveries it's expensive. Don't override mid-episode, but size knowing this failure mode.
    [observed 2020 across adaptive strategies]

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
    "yahoo": ["DBC", "GLD", "PCRIX", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ADAPTIVE 60/40 MODE REGISTRY
# ============================================================
ADAPTIVE6040_MODE_REGISTRY = {
    "adaptive6040_standard": {
        "tickers": {"equity": "SPY", "cash": "SHY"},
        "label": "Carlson's Adaptive 60/40 (standard)",
        "equity_weight": 0.60,
        "defensive_assets": ["TLT", "GLD", "DBC"],
        "momentum_months": [1, 3, 6, 12],
        "cash_filter": False,
        "citation": (
            "Tom Carlson (2025); 60% SPY + 40% best of TLT/GLD/DBC by mean 1/3/6/12m absolute return, monthly"
        ),
    },
    "adaptive6040_cash_filter": {
        "tickers": {"equity": "SPY", "cash": "SHY"},
        "label": "Carlson's Adaptive 60/40 (with cash filter)",
        "equity_weight": 0.60,
        "defensive_assets": ["TLT", "GLD", "DBC"],
        "momentum_months": [1, 3, 6, 12],
        "cash_filter": True,
        "citation": (
            "Bonus variant: 40% sleeve to SHY when the winning defensive asset's aggregated momentum is negative"
        ),
    },
}

# --- Low-drawdown _ext modes (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Labeled proxy extensions: defensive commodity leg
# DBC→PCRIX (different commodity index + TIPS collateral; monthly-return
# corr 0.907, fund-level overlap cost −0.53pp/yr CAGR on 2006-02-06→
# 2026-11-23 — a labeled PROXY, not a same-index splice). Seam: PCRIX
# first valid 2002-07-01; the _ext window starts 2005-11-30 (next binder
# GLD 2004-11-18 + 13 month-ends). Original modes are untouched.
# Throttle: the originals are locked in at 0.5 in
# data/stress_throttle_map.csv (Oct-10 test IMPROVED); the _ext modes
# carry the same 0.5 factor (lowdd trial T3 rule) — see
# throttle_additions_E2.csv and the mode docstring note in SOURCE.
_ADAPTIVE6040_EXT_BASES = {
    "adaptive6040_standard_ext": "adaptive6040_standard",
    "adaptive6040_cash_filter_ext": "adaptive6040_cash_filter",
}
for _ext, _base in _ADAPTIVE6040_EXT_BASES.items():
    _cfg = dict(ADAPTIVE6040_MODE_REGISTRY[_base])
    _cfg["defensive_assets"] = ["TLT", "GLD", "PCRIX"]
    _cfg["label"] = _cfg.get("label", _base) + " [extended: DBC→PCRIX proxy]"
    ADAPTIVE6040_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _cfg, _ADAPTIVE6040_EXT_BASES

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "Adaptive6040": [
        "adaptive6040_standard",
        "adaptive6040_cash_filter",
        "adaptive6040_standard_ext",
        "adaptive6040_cash_filter_ext",
    ]
}


# ============================================================
# CARLSON'S ADAPTIVE 60/40
# ============================================================
class Adaptive6040(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Adaptive6040":
        key = mode.lower()

        if key not in ADAPTIVE6040_MODE_REGISTRY:
            raise ValueError(f"Unknown Adaptive 60/40 registry mode: {mode}")

        cfg = ADAPTIVE6040_MODE_REGISTRY[key].copy()

        return Adaptive6040(
            equity_weight=kwargs.pop("equity_weight", cfg["equity_weight"]),
            defensive_assets=kwargs.pop("defensive_assets", cfg["defensive_assets"]),
            momentum_months=kwargs.pop("momentum_months", cfg["momentum_months"]),
            cash_filter=kwargs.pop("cash_filter", cfg["cash_filter"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        equity_weight=0.60,
        defensive_assets=None,
        momentum_months=None,
        cash_filter=False,
        mode="adaptive6040_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.equity_weight = float(equity_weight)
        self.defensive_weight = 1.0 - self.equity_weight
        self.defensive_assets = list(defensive_assets or ["TLT", "GLD", "DBC"])
        self.momentum_months = list(momentum_months or [1, 3, 6, 12])
        self.cash_filter = bool(cash_filter)
        self.cash_asset = tickers["cash"]
        self.mode = mode

        self.investable = sorted({self.equity} | set(self.defensive_assets) | {self.cash_asset})
        # PANEL_UNIVERSE (Nov 25, 2026; gem4/haa3 pattern): run() blanket-
        # strips the handed panel, so without this the runner's file-level
        # ticker discovery (which scans the whole file, including the
        # originals' DBC) would re-bind the _ext modes to DBC's 2006
        # inception. For the originals this is behavior-neutral: the
        # declared universe equals their own investable set.
        self.PANEL_UNIVERSE = set(self.investable)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = [self.equity] + self.defensive_assets
        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(self.momentum_months) + 1
        valid_dates = []
        for asset in required:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        required = [self.equity] + self.defensive_assets
        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        # Aggregated momentum: equally weighted average of absolute
        # returns over 1, 3, 6, 12-month lookbacks (index-preserving)
        agg = pd.DataFrame(
            {
                a: sum(prices_m[a].pct_change(m) for m in self.momentum_months) / len(self.momentum_months)
                for a in self.defensive_assets
            }
        )

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            arow = agg.loc[date].dropna()

            row = pd.Series(0.0, index=self.investable)
            row[self.equity] = self.equity_weight

            if arow.empty:
                # pre-start fallback: split defensive sleeve equally
                for a in self.defensive_assets:
                    row[a] = self.defensive_weight / len(self.defensive_assets)
            else:
                winner = arow.idxmax()
                if self.cash_filter and arow[winner] <= 0:
                    row[self.cash_asset] = self.defensive_weight
                else:
                    row[winner] = self.defensive_weight

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Adaptive 60/40 weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (This file was missed by the Oct-12 timing-standardization batches
        # and still carried the old .ffill().shift(1) double-shift.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Adaptive 60/40 weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["adaptive6040_standard", "adaptive6040_cash_filter"]:
        cfg = ADAPTIVE6040_MODE_REGISTRY[mode]
        tickers = sorted({cfg["tickers"]["equity"]} | set(cfg["defensive_assets"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = Adaptive6040.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
