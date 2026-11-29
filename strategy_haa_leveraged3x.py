#!/usr/bin/env python3
"""BestFolio HAA Leveraged 3x execution variant.

HAA signals are unchanged. Where BestFolio documents a 3x product mapping,
the selected holding is executed in that fund: SPY->UPRO, QQQ->TQQQ,
TLT->TMF. Other offensive assets and the defensive sleeve remain unleveraged.
Only real ETF price history is used; no synthetic pre-inception returns.
Before a mapped 3x ETF has a real price, that sleeve remains in its 1x asset.


SOURCE:
  BestFolio HAA 3x leveraged execution variant (2026), reconstructed
  using real UPRO/TQQQ/TMF price histories. HAA signals inherit
  strategy_haa3.py. No synthetic history is added.

ALGORITHM INTUITION:
  Run HAA G9/T4 on unlevered signals and route selected SPY, QQQ,
  and TLT exposures into their corresponding 3x ETFs. Other
  offensive holdings and the defensive sleeve stay at 1x.

WHEN IT WORKS / WHEN IT DOESN'T:
  3x daily-reset products magnify both gains and losses and can
  suffer substantial volatility drag. Their shorter real histories
  constrain the backtest window. No local performance claim is
  made before a data-backed run.

PAPER-UNIQUE ITEMS:
  This is selective substitution, not 3x leverage of the whole
  portfolio. Unmapped holdings remain unleveraged; signal scoring
  remains on the underlying unlevered assets.

DRAWDOWN ANATOMY:
  Not yet measured on the repository's official daily panel.
  Measure from actual adjusted closes only.

WHERE TO FIND RESULTS:
  Rules: docs/specs/strategy_haa_leveraged3x.md.
  Implementation: strategy_haa_leveraged3x.py.
  Unit tests: tests/test_haa_leveraged3x.py.

MAINTENANCE NOTE:
  Preserve underlying signal assets, the documented mapping, and
  unit-sum capital weights. Update docs if any mapping or execution
  timing changes.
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
            self.base_offensive + self.base_defensive
            + [HAA_3X_MAP.get(a, a) for a in self.base_offensive + self.base_defensive]
        ))
        self.PANEL_UNIVERSE = set(self.full_universe) | set(self.investable)

    def _compute_monthly_weights_haa(self, prices_daily):
        base = super()._compute_monthly_weights_haa(prices_daily)
        out = pd.DataFrame(0.0, index=base.index, columns=self.investable)
        for date, row in base.iterrows():
            available_map = {
                asset: ticker for asset, ticker in HAA_3X_MAP.items()
                if ticker in prices_daily.columns
                and date in prices_daily.index
                and pd.notna(prices_daily.at[date, ticker])
            }
            for ticker, weight in _execute_3x(row, available_map).items():
                out.loc[date, ticker] = weight
        return out

    def run(self, S, n_jobs=1, log_progress=True):
        # Keep the full underlying HAA signal history. Use 1x assets until a
        # mapped 3x ETF has an actual price at the month-end decision.
        required = sorted(set(self.base_offensive + self.base_defensive + ["TIP"]))
        S = S.copy()
        optional_execution = sorted(set(self.investable) - set(required))
        for ticker in optional_execution:
            if ticker not in S.columns:
                S[ticker] = float("nan")
        missing = [ticker for ticker in required if ticker not in S.columns]
        if missing:
            raise ValueError(f"Missing HAA signal prices: {missing}")
        mask = S[required].notna().all(axis=1)
        if not mask.any():
            raise ValueError("No date has a complete HAA signal panel.")
        return self.run_daily_direct(S.loc[mask.idxmax():].copy())


if __name__ == "__main__":
    print("HAALeveraged3x:", HAALeveraged3x.from_registry())
