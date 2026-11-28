#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (variant of HAA-Simple) (2026), "HAA-Simple Leveraged 2x (BestFolio card)"
  - URL: https://bestfolio.app/strategies/haa
  - Local PDF: docs/literature/priority/bestfolio-haa.pdf
  - Status: verified replication
  - What we implemented: HAA-Simple on SPY gate (TIP canary + SPY 13612); holds QLD when on, else best of IEF/BIL.
  - Our deviations: None material — subclasses codebase HAA; real QLD from Jun 2006 (card's -79% 2000-02 episode is simulated).
  - Validation: Ours 25.87%/0.905/-37.68% (2008-05-30→2026-10-09) vs card: Signal on SPY 1x, holds QLD; QLD from Jun 2006 so the card's -79% (2000-02) episode is pre-inception (simulated by BestFolio)

HAA-Simple Leveraged 2x (QLD) — HAA-Simple signal on SPY, executed via QLD.

BestFolio variant: "HAA-Simple computed on SPY (the 1x underlying), holding
QLD (2x Nasdaq-100) when both the TIP canary and SPY's own 13612 momentum
are positive, de-risking to unleveraged IEF/BIL otherwise."

The gate reads the broad market (SPY 1x), not the Nasdaq: the equity sleeve
is held via QLD (2x Nasdaq-100) only while the signal is on. Defense is the
unleveraged best of IEF/BIL by 13612U momentum.

WARNING (per the card): extreme historical drawdown — in 2000-2002 the rule
held the Nasdaq sleeve through eleven consecutive months of the dot-com
unwind, a -79% drawdown (~-82% on daily prices, 9.6 years to recover), and
1983-1987 adds a second -53% episode. Those episodes predate QLD's June 2006
inception and are simulated by BestFolio; this replication uses real QLD
history only, so the reported window starts in 2007.

Implementation: subclasses HybridAssetAllocation (strategy_haa3.py) with a
single-asset HAA-Simple configuration on SPY; the selected SPY sleeve is
renamed to QLD for execution.

Created on Oct 9 2026

CITATIONS:
- BestFolio, "HAA-Simple Leveraged 2x (QLD)" variant of HAA (Hybrid Asset
  Allocation), published Aug 25, 2026 (bestfolio.app/strategies/haa).
  "Added by subscriber request."
- Wouter Keller & Jan Willem Keuning (2023), Hybrid Asset Allocation.

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 8.69%/1.18/-9.43% vs 60/40 BH 8.73%/0.77/-29.78% (2008->2026) - benchmark-like return at ~1/3 the drawdown, as AS claims

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: IEF risk-off leg requires positive momentum (shared HAA-Simple convention); real-ETF window from 2008 vs AS 1971 proxies. Replication status: likely. Key parameters from source: 60%, 40%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_replication.csv
      data/bestfolio_october_replication_long.csv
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

import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401
from strategy_haa3 import HybridAssetAllocation

# Per-algorithm ticker roles — the single place to update tickers for HAA-Simple 2x.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals.
_TICKERS = {
    "signal": "SPY",  # momentum signal asset (1x underlying)
    "hold": "QLD",  # leveraged hold asset (2x Nasdaq-100)
    "cash": "BIL",  # cash-like asset (defensive)
}

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "IEF",
        "QLD",
        "SPY",
        "TIP",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


# ============================================================
# HAA-SIMPLE 2X MODE REGISTRY
# ============================================================
HAA_SIMPLE2X_MODE_REGISTRY = {
    "haa_simple_2x_qld": {
        "label": "HAA-Simple 2x — signal on SPY, holds QLD",
        "tickers": _TICKERS,
        "defensive_assets": ["IEF", "BIL"],
        "canary_assets": ["TIP"],
        "citation": (
            "BestFolio 'HAA-Simple Leveraged 2x (QLD)' variant, Aug 25 2026: "
            "'HAA-Simple computed on SPY (the 1x underlying), holding QLD "
            "(2x Nasdaq-100) when both the TIP canary and SPY's own 13612 "
            "momentum are positive, de-risking to unleveraged IEF/BIL "
            "otherwise.'"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HAASimple2x": ["haa_simple_2x_qld"]}


# ============================================================
# HAA-SIMPLE 2X
# ============================================================
class HAASimple2x(HybridAssetAllocation):
    """HAA-Simple on SPY, executed via QLD (2x Nasdaq-100)."""

    @staticmethod
    def from_registry(mode: str = "haa_simple_2x_qld", **kwargs) -> "HAASimple2x":
        key = mode.lower()

        if key not in HAA_SIMPLE2X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA-Simple 2x registry mode: {mode}")

        cfg = HAA_SIMPLE2X_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return HAASimple2x(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="haa_simple_2x_qld", config=None, **kwargs):
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        signal_asset = tickers["signal"]
        hold_asset = tickers["hold"]
        # Defensive/canary assets from registry entry (lists, not in tickers).
        defensive_assets = self.config.get("defensive_assets", ["IEF", "BIL"])
        canary_assets = self.config.get("canary_assets", ["TIP"])
        super().__init__(
            offensive_assets=[signal_asset],
            defensive_assets=list(defensive_assets),
            canary_assets=list(canary_assets),
            non_investable_assets=list(canary_assets),
            top_offensive=1,
            cash_like_asset=tickers["cash"],
            mode=mode,
            config=self.config,
            **kwargs,
        )
        self.signal_asset = signal_asset
        self.hold_asset = hold_asset

        # Execution substitution: signal on SPY, hold QLD.
        self.investable = sorted((set(self.investable) - {self.signal_asset}) | {self.hold_asset})
        # FX-HAA2X-01: haa3's per-mode PANEL_UNIVERSE (08afb62) is built before
        # the substitution; add the execution ticker so the runner keeps it.
        self.PANEL_UNIVERSE = set(self.PANEL_UNIVERSE) | {self.hold_asset}

    def _compute_monthly_weights_haa(self, prices_daily: pd.DataFrame):
        B = super()._compute_monthly_weights_haa(prices_daily)
        return B.rename(columns={self.signal_asset: self.hold_asset})


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in HAA_SIMPLE2X_MODE_REGISTRY:
        _smoke_algo = HAASimple2x.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
