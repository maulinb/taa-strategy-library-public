#!/usr/bin/env python3
"""Research-only HAA top-3-of-6 variants, 1x and real-fund 2x.

BestFolio tested this six-asset design but did not ship it. The 2x form
uses real leveraged ETFs where available; DBC stays 1x because no suitable
2x broad-commodity ETF is available. Defensive BIL/IEF remain unleveraged.
"""
import pandas as pd
from strategy_haa3 import HybridAssetAllocation

DATA_SOURCES = {
    "yahoo": [
        "BIL", "DBC", "EET", "EFO", "GLD", "IEF", "IWM", "QQQ", "QLD",
        "TIP", "UGL", "UWM", "VEA", "VWO",
    ],
    "fmp": [], "fred": [], "parquet": [], "csv": [],
}

TOP3_2X_MAP = {
    "QQQ": "QLD",
    "IWM": "UWM",
    "VEA": "EFO",
    "VWO": "EET",
    "GLD": "UGL",
}

HAA_TOP3_MODE_REGISTRY = {
    "haa_top3_of6": {
        "label": "HAA Top 3 of 6 (research-only, not shipped)",
        "leverage": 1.0,
        "status": "tested_not_shipped",
    },
    "haa_top3_of6_2x": {
        "label": "HAA Top 3 of 6, real ETF 2x where available (research-only)",
        "leverage": 2.0,
        "status": "tested_not_shipped_partial_2x",
    },
}
MODE_REGISTRY = HAA_TOP3_MODE_REGISTRY
MODES = {"HAATop3of6": list(HAA_TOP3_MODE_REGISTRY)}


class HAATop3of6(HybridAssetAllocation):
    """HAA TIP-canary model with six offensive assets and three slots."""

    @classmethod
    def from_registry(cls, mode="haa_top3_of6", **kwargs):
        key = mode.lower()
        if key not in HAA_TOP3_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA top-3 mode: {mode}")
        return cls(mode=key, **kwargs)

    def __init__(self, mode="haa_top3_of6", **kwargs):
        if mode not in HAA_TOP3_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA top-3 mode: {mode}")
        self.base_offensive = ["QQQ", "IWM", "VEA", "VWO", "GLD", "DBC"]
        self.base_defensive = ["BIL", "IEF"]
        self.execution_map = TOP3_2X_MAP if mode.endswith("_2x") else {}
        super().__init__(
            offensive_assets=self.base_offensive,
            defensive_assets=self.base_defensive,
            canary_assets=["TIP"],
            non_investable_assets=["TIP"],
            top_offensive=3,
            mode=mode,
            config={
                "tickers": {"cash_like_preferred": "BIL"},
                "citation": "BestFolio tested HAA top-3-of-6 design; research-only",
            },
            **kwargs,
        )
        self.investable = sorted(set(
            [self.execution_map.get(a, a) for a in self.base_offensive]
            + self.base_defensive
        ))
        self.PANEL_UNIVERSE = set(self.full_universe) | set(self.investable)

    def _compute_monthly_weights_haa(self, prices_daily):
        base = super()._compute_monthly_weights_haa(prices_daily)
        if not self.execution_map:
            return base
        out = pd.DataFrame(0.0, index=base.index, columns=self.investable)
        for asset in base.columns:
            target = self.execution_map.get(asset, asset)
            out[target] = out[target].add(base[asset], fill_value=0.0)
        return out


if __name__ == "__main__":
    for mode in HAA_TOP3_MODE_REGISTRY:
        print(mode, HAATop3of6.from_registry(mode))
