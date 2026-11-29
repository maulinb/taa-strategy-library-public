#!/usr/bin/env python3
"""BestFolio HAA-Simple Leveraged 3x (UPRO).

Signal on unlevered SPY and TIP; hold UPRO only when both 13612U scores
are positive. Defensive holdings remain unleveraged IEF/BIL. No synthetic
UPRO history is added.


SOURCE:
  BestFolio HAA-Simple 3x implementation (2026): TIP and SPY
  13612U momentum gates, UPRO risk-on execution, and unleveraged
  IEF/BIL defense. Uses actual UPRO history only.

ALGORITHM INTUITION:
  When both TIP and SPY 13612U momentum are positive, hold UPRO.
  Otherwise hold the stronger positive-momentum defensive asset,
  falling back to BIL when neither defensive asset is positive.

WHEN IT WORKS / WHEN IT DOESN'T:
  The rule can magnify sustained S&P 500 advances, but UPRO also
  magnifies rapid equity losses and daily-reset volatility drag.
  Its inception date limits the honest live-ETF backtest window.
  No local performance claim is made here.

PAPER-UNIQUE ITEMS:
  SPY remains the signal asset while UPRO is the execution asset.
  Defensive IEF/BIL holdings are not leveraged. Do not use UPRO
  itself to calculate the momentum gate.

DRAWDOWN ANATOMY:
  Not yet measured on the repository's official daily panel.
  Use actual UPRO adjusted closes; do not create synthetic history.

WHERE TO FIND RESULTS:
  Rules: docs/specs/strategy_haa_simple3x.md.
  Implementation: strategy_haa_simple3x.py.
  Unit tests: tests/test_haa_simple3x.py.

MAINTENANCE NOTE:
  Keep signal and holding tickers separate, preserve the month-end
  gate and next-period execution, and update docs with any changes.
"""
from strategy_haa3 import HybridAssetAllocation

DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY", "TIP", "UPRO"],
    "fmp": [], "fred": [], "parquet": [], "csv": [],
}

HAA_SIMPLE3X_MODE_REGISTRY = {
    "haa_simple_3x_upro": {
        "label": "HAA-Simple Leveraged 3x (UPRO)",
        "tickers": {"signal": "SPY", "hold": "UPRO", "cash": "BIL"},
        "defensive_assets": ["IEF", "BIL"],
        "canary_assets": ["TIP"],
        "citation": (
            "BestFolio HAA-Simple Leveraged 3x: TIP canary and SPY 13612U "
            "must both be positive; UPRO risk-on, unleveraged IEF/BIL defensive."
        ),
    }
}
MODE_REGISTRY = HAA_SIMPLE3X_MODE_REGISTRY
MODES = {"HAASimple3x": list(HAA_SIMPLE3X_MODE_REGISTRY)}


class HAASimple3x(HybridAssetAllocation):
    """HAA-Simple signal on SPY, executed via UPRO (3x S&P 500)."""

    @classmethod
    def from_registry(cls, mode="haa_simple_3x_upro", **kwargs):
        key = mode.lower()
        if key not in HAA_SIMPLE3X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA-Simple 3x mode: {mode}")
        return cls(mode=key, config=HAA_SIMPLE3X_MODE_REGISTRY[key].copy(), **kwargs)

    def __init__(self, mode="haa_simple_3x_upro", config=None, **kwargs):
        if config is None:
            config = HAA_SIMPLE3X_MODE_REGISTRY[mode].copy()
        tickers = config["tickers"]
        self.signal_asset = tickers["signal"]
        self.hold_asset = tickers["hold"]
        super().__init__(
            offensive_assets=[self.signal_asset],
            defensive_assets=list(config["defensive_assets"]),
            canary_assets=list(config["canary_assets"]),
            non_investable_assets=list(config["canary_assets"]),
            top_offensive=1,
            cash_like_asset=tickers["cash"],
            mode=mode,
            config=config,
            **kwargs,
        )
        self.investable = sorted(
            (set(self.investable) - {self.signal_asset}) | {self.hold_asset}
        )
        self.PANEL_UNIVERSE = set(self.PANEL_UNIVERSE) | {self.hold_asset}

    def _compute_monthly_weights_haa(self, prices_daily):
        base = super()._compute_monthly_weights_haa(prices_daily)
        return base.rename(columns={self.signal_asset: self.hold_asset})


if __name__ == "__main__":
    print("HAASimple3x:", HAASimple3x.from_registry())
