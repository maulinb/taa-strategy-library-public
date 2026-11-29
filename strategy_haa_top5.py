#!/usr/bin/env python3
"""Research-only HAA top-5-of-10 variant (BestFolio tested, not shipped).

Uses the HAA Gold ten-asset universe, including QQQ and GLDM, but holds
the five highest 13612U assets instead of four. This is intentionally
marked experimental because BestFolio's rejection log found the live
top-4 variants preferable on return/risk trade-offs.


SOURCE:
  BestFolio HAA Gold top-five-of-ten research variant. The source
  rejection log identifies this as tested but not selected for
  production. This module is retained for comparative research.

ALGORITHM INTUITION:
  Reuse the HAA Gold ten-asset universe and 13612U ranking, but
  hold five top-ranked offensive assets rather than four.

WHEN IT WORKS / WHEN IT DOESN'T:
  Five positions may broaden participation, but can dilute
  momentum concentration and increase exposure to weaker-ranked
  assets. It remains a research variant; no local performance
  claim is made here.

PAPER-UNIQUE ITEMS:
  The only intended allocation change versus HAA Gold is the
  selection count (five rather than four). Do not silently change
  the inherited universe or canary behavior.

DRAWDOWN ANATOMY:
  Not yet measured on the repository's official daily panel.
  Published rejection status is not a substitute for local results.

WHERE TO FIND RESULTS:
  Rules: docs/specs/strategy_haa_top5.md.
  Implementation: strategy_haa_top5.py.
  Unit tests: tests/test_haa_top5.py.

MAINTENANCE NOTE:
  Keep the parent HAA Gold universe and inherited signal logic
  intact. If either changes, update this spec and docstring.
"""
from strategy_haa_gold import (
    DATA_SOURCES as GOLD_DATA_SOURCES,
    HAA_GOLD_MODE_REGISTRY,
    HAAGold,
)

DATA_SOURCES = GOLD_DATA_SOURCES
HAA_TOP5_MODE_REGISTRY = {
    "haa_top5_of10": {
        "label": "HAA Top 5 of 10 (research-only, rejected variant)",
        "source_mode": "haa_gold_standard",
        "top_offensive": 5,
        "status": "tested_not_shipped",
    }
}
MODE_REGISTRY = HAA_TOP5_MODE_REGISTRY
MODES = {"HAATop5of10": list(HAA_TOP5_MODE_REGISTRY)}


class HAATop5of10(HAAGold):
    """Same HAA Gold ten-asset universe; five positions rather than four."""

    @classmethod
    def from_registry(cls, mode="haa_top5_of10", **kwargs):
        key = mode.lower()
        # The discovery smoke runner can supply the inherited HAA Gold source
        # mode. This class has exactly one top-5 configuration, so accept that
        # source key as an alias while retaining its own public registry key.
        if key == "haa_gold_standard":
            key = "haa_top5_of10"
        if key not in HAA_TOP5_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA top-5 mode: {mode}")
        cfg = HAA_GOLD_MODE_REGISTRY["haa_gold_standard"].copy()
        return cls(
            offensive_assets=cfg["offensive_assets"],
            defensive_assets=cfg["defensive_assets"],
            canary_assets=cfg["canary_assets"],
            non_investable_assets=cfg["non_investable_assets"],
            top_offensive=5,
            mode=key,
            config=cfg,
            **kwargs,
        )


if __name__ == "__main__":
    algo = HAATop5of10.from_registry()
    print("HAATop5of10:", algo.top_offensive, "of", len(algo.offensive_assets))
