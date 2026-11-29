#!/usr/bin/env python3
"""BestFolio HAA Leveraged 3x execution variant.

HAA signals are unchanged. Where BestFolio documents a 3x product mapping,
the selected holding is executed in that fund: SPY->UPRO, QQQ->TQQQ,
TLT->TMF. Other offensive assets and the defensive sleeve remain unleveraged.
Only real ETF price history is used; no synthetic pre-inception returns.
"""
import pandas as pd
from strategy_haa3 import HybridAssetAllocation

DATA_SOURCES = {
    "yahoo": [
        "BIL", "DBC", "IEF", "IWM", "QQQ", "SPY", "TIP", "TLT",
        "TMF", "TQQQ", "UPRO", "VEA", "VNQ", "VWO",
    ],
    "fmp": [], "fred": [], "parquet": [], "csv": [],
}

HAA_3X_MAP = {"SPY": "UPRO", "QQQ": "TQQQ", "TLT": "TMF"}

HAA_LEVERAGED3X_MODE_REGISTRY = {
    "haa_leveraged_3x": {
        "label": "HAA Leveraged 3x (real ETF substitutions)",
        "base_mode": "BestFolio HAA G9/T4",
        "leverage": 3.0,
    }
}
MODE_REGISTRY = HAA_LEVERAGED3X_MODE_REGISTRY
MODES = {"HAALeveraged3x": list(HAA_LEVERAGED3X_MODE_REGISTRY)}


def _execute_3x(base_weights, mapping=None):
    mapping = HAA_3X_MAP if mapping is None else mapping
    out = {}
    for asset, weight in base_weights.items():
        if pd.isna(weight) or float(weight) <= 0:
            continue
        ticker = mapping.get(asset, asset)
        out[ticker] = out.get(ticker, 0.0) + float(weight)
    total = sum(out.values())
    if total > 0 and abs(total - 1.0) > 1e-10:
        raise RuntimeError(f"3x execution weights sum to {total}, not 1")
    return out


class HAALeveraged3x(HybridAssetAllocation):
    """HAA G9/T4 with 3x substitution on the mapped sleeves only."""

    @classmethod
    def from_registry(cls, mode="haa_leveraged_3x", **kwargs):
        key = mode.lower()
        if key not in HAA_LEVERAGED3X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA 3x mode: {mode}")
        return cls(mode=key, **kwargs)

    def __init__(self, mode="haa_leveraged_3x", **kwargs):
        if mode not in HAA_LEVERAGED3X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA 3x mode: {mode}")
        self.base_offensive = [
            "SPY", "QQQ", "IWM", "VEA", "VWO", "VNQ", "DBC", "IEF", "TLT"
        ]
        self.base_defensive = ["BIL", "IEF"]
        super().__init__(
            offensive_assets=self.base_offensive,
            defensive_assets=self.base_defensive,
            canary_assets=["TIP"],
            non_investable_assets=["TIP"],
            top_offensive=4,
            mode=mode,
            config={
                "tickers": {"cash_like_preferred": "BIL"},
                "citation": "BestFolio HAA standard G9/T4 with Leveraged 3x execution",
            },
            **kwargs,
        )
        self.investable = sorted(set(
            [HAA_3X_MAP.get(a, a) for a in self.base_offensive + self.base_defensive]
        ))
        self.PANEL_UNIVERSE = set(self.full_universe) | set(self.investable)

    def _compute_monthly_weights_haa(self, prices_daily):
        base = super()._compute_monthly_weights_haa(prices_daily)
        out = pd.DataFrame(0.0, index=base.index, columns=self.investable)
        for date, row in base.iterrows():
            for ticker, weight in _execute_3x(row).items():
                out.loc[date, ticker] = weight
        return out


if __name__ == "__main__":
    print("HAALeveraged3x:", HAALeveraged3x.from_registry())
