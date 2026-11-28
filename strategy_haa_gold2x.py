#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (variant of HAA) (2026), "HAA Leveraged 2x Gold (BestFolio card)"
  - URL: https://bestfolio.app/strategies/haa
  - Status: verified replication
  - What we implemented: HAA Gold scoring on GLDM; any selected gold sleeve executed via UGL (2x).
  - Our deviations: None material — subclasses HAAGold; GLDM sleeve renamed to UGL for execution.
  - Validation: Ours 18.44%/1.312/-14.85% (2019-06-28→2026-10-09) vs card: Scores GLDM, holds UGL on selection

HAA Leveraged 2x Gold — scores GLDM, holds UGL.

BestFolio variant of HAA Gold: "Scores GLDM and holds UGL through leveraged
ETF substitution." The monthly ranking (top 4 of 10 by 13612U momentum, TIP
canary, best-of-IEF/BIL defense) is computed on the 1x gold fund GLDM so the
leveraged fund's volatility decay does not distort the momentum score; any
month gold is selected, the position is held via UGL (2x) instead.

Implementation: subclasses HAAGold (strategy_haa_gold.py); the monthly
weights are computed exactly as in HAA Gold and the GLDM sleeve is renamed
to UGL for execution.

Created on Oct 9 2026

CITATIONS:
- BestFolio, "HAA Leveraged 2x Gold (UGL)" variant of HAA (Hybrid Asset
  Allocation), published Sep 11, 2026 (bestfolio.app/strategies/haa).
- Wouter Keller & Jan Willem Keuning (2023), Hybrid Asset Allocation.

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 18.44%/1.312/-14.85% (2019-06-28→2026-10-09) vs card: Scores GLDM, holds UGL on selection

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material — subclasses HAAGold; GLDM sleeve renamed to UGL for execution. Replication status: verified.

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
from strategy_haa_gold import HAA_GOLD_MODE_REGISTRY, HAAGold

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "GLDM",
        "IEF",
        "IWM",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "UGL",
        "VEA",
        "VNQ",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


# ============================================================
# HAA GOLD 2X MODE REGISTRY
# ============================================================
HAA_GOLD2X_MODE_REGISTRY = {
    "haa_gold_2x_ugl": {
        # Per-algorithm ticker roles — the single place to update tickers for
        # HAA Gold 2x. Logic reads tickers from self.config["tickers"] via
        # self.score_ticker / self.hold_ticker, never from literals.
        "tickers": {"score": "GLDM", "hold": "UGL"},
        "label": "HAA Gold 2x — scores GLDM, holds UGL",
        "citation": (
            "BestFolio 'HAA Leveraged 2x Gold (UGL)' variant, Sep 11 2026: "
            "'Scores GLDM and holds UGL through leveraged ETF substitution.'"
        ),
    },
}


# ============================================================
# HAA GOLD 2X
# ============================================================
class HAAGold2x(HAAGold):
    """HAAGold where a selected GLDM sleeve is executed via UGL (2x)."""

    @staticmethod
    def from_registry(mode: str = "haa_gold_2x_ugl", **kwargs) -> "HAAGold2x":
        key = mode.lower()

        if key not in HAA_GOLD2X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA Gold 2x registry mode: {mode}")

        cfg = HAA_GOLD2X_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return HAAGold2x(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="haa_gold_2x_ugl", config=None, **kwargs):
        own = config if config is not None else HAA_GOLD2X_MODE_REGISTRY["haa_gold_2x_ugl"]
        # Parent chain needs HAA Gold's tickers too; merge both role dicts.
        parent_cfg = HAA_GOLD_MODE_REGISTRY["haa_gold_standard"].copy()
        parent_cfg["tickers"] = {**parent_cfg["tickers"], **own["tickers"]}
        super().__init__(mode="haa_gold_standard", config=parent_cfg, **kwargs)

        # Execution substitution: score on GLDM, hold UGL.
        tickers = own["tickers"]
        self.score_ticker = tickers["score"]
        self.hold_ticker = tickers["hold"]
        self.investable = sorted((set(self.investable) - {self.score_ticker}) | {self.hold_ticker})
        # FX-HAA2X-01: haa3's per-mode PANEL_UNIVERSE (08afb62) is built before
        # the substitution; add the execution ticker so the runner keeps it.
        self.PANEL_UNIVERSE = set(self.PANEL_UNIVERSE) | {self.hold_ticker}
        self.mode = mode

    def _compute_monthly_weights_haa(self, prices_daily: pd.DataFrame):
        B = super()._compute_monthly_weights_haa(prices_daily)
        return B.rename(columns={self.score_ticker: self.hold_ticker})


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in HAA_GOLD2X_MODE_REGISTRY:
        _smoke_algo = HAAGold2x.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
