#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BestFolio Buy the Dip (Volatility Switch) production adapter.

SOURCE:
  BestFolio Research, "Seven Leveraged Tactical Strategies", section 5
  (2026-05-22; corrected 2026-10-22). Rule implementation is maintained
  in research/sandbox/sandbox_strategy_buythedip.py; this adapter exposes
  it through the repository's Algo / AlgoResult contract.

ALGORITHM INTUITION:
  A daily QQQ RSI/SMA state machine selects a leveraged oversold or
  overheated position, otherwise rotating between diversified momentum
  and defensive fallback sleeves.

WHEN IT WORKS:
  Persistent QQQ trends and sharp recoveries after oversold readings;
  diversified sleeves can soften some equity drawdowns.

WHEN IT DOESN'T:
  Deep leveraged selloffs while oversold, whipsaw near thresholds, and
  prolonged rate shocks that hurt duration assets.

PAPER-UNIQUE ITEMS:
  RSI(14) thresholds 29.7 / 80.8; QQQ > SMA200 +3%; momentum sleeve
  TQQQ/DBMF/UGL/USMV/ZROZ = 20/30/10/20/20; fallback swaps TQQQ for IEI.
  IEI, sticky hysteresis mechanics, Wilder RSI and state seeding are
  explicitly documented assumptions in the sandbox source.

DRAWDOWN ANATOMY:
  See sandbox_strategy_buythedip.py for the documented 1987 simulated
  leveraged failure mode and observed 2008 / 2020 / 2021-22 episodes.

WHERE TO FIND RESULTS:
  Run: python -m tools.run_buythedip_validation
  Sandbox historical results are not a fresh production validation.
  Published 1985-2026 figures use simulated LETF history.

MAINTENANCE NOTE:
  Keep rule changes and assumption labels synchronized with the sandbox
  source. Do not compare real-ETF windows directly with the published
  simulated 1985-2026 performance.
"""
from __future__ import annotations

from algo import Algo
from result import AlgoResult
from research.sandbox.sandbox_strategy_buythedip import (
    BTD_MODE_REGISTRY,
    BuyTheDip as _BuyTheDipEngine,
)


class BuyTheDip(Algo):
    """AlgoResult-compatible adapter for BestFolio Buy the Dip modes."""

    SELF_LOADING = True

    def __init__(self, mode: str = "btd_standard", **kwargs):
        super().__init__(min_history_days=214, **kwargs)
        if mode not in BTD_MODE_REGISTRY:
            raise ValueError(f"Unknown Buy the Dip mode: {mode}")
        self.mode = mode
        self.engine = _BuyTheDipEngine.from_registry(mode)

    def run(self, price_df=None):
        """Run the audited daily state machine and return framework result.

        The underlying implementation uses adjusted daily closes and
        returns the signal-date seed row. AlgoResult applies B.shift(1)
        exactly once for next-session returns (repository Convention A).
        The optional price_df is intentionally not consumed because the
        sandbox engine loads its registered data sources itself.
        """
        raw = self.engine.run()
        result = AlgoResult(X=raw.X, B=raw.B, initial_wealth=1.0)
        result.states = raw.states
        result.strategy_mode = self.mode
        result.equity_sandbox = raw.equity
        return result


def from_registry(mode: str = "btd_standard", **kwargs) -> BuyTheDip:
    return BuyTheDip(mode=mode, **kwargs)


__all__ = ["BuyTheDip", "from_registry", "BTD_MODE_REGISTRY"]
