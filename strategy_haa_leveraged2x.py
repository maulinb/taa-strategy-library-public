#!/usr/bin/env python3
"""BestFolio-style HAA Leveraged 2x ETF-substitution variant.

The HAA G9/T4 signal is unchanged. Each selected holding is executed in its
real 2x daily-reset ETF where one exists, at the same capital weight; assets
without a suitable 2x product (notably DBC and cash BIL) remain 1x.
No synthetic pre-inception leveraged returns are manufactured. A missing or
not-yet-incepted 2x ETF leaves that sleeve in its underlying 1x asset.


SOURCE:
  BestFolio HAA 2x leveraged execution variant (2026), reconstructed
  with real ETF substitutions. HAA signal rules are inherited from
  strategy_haa3.py; no synthetic pre-inception returns are used.

ALGORITHM INTUITION:
  Run HAA G9/T4 on the unlevered signal universe, then substitute
  mapped 2x ETFs for selected sleeves while retaining the same
  fully-funded capital weights.

WHEN IT WORKS / WHEN IT DOESN'T:
  The mapped holdings amplify favorable trends and losses alike.
  Daily-reset leverage introduces volatility drag and path
  dependence. Actual fund inception dates limit the common window.
  No local performance claim is made pending a full backtest.

PAPER-UNIQUE ITEMS:
  Signals are scored on the underlying assets; execution uses the
  corresponding 2x products only where mappings exist. Defensive
  assets without a mapping remain unleveraged.

DRAWDOWN ANATOMY:
  Not yet measured on the repository's official daily panel.
  Do not substitute source-published or synthetic results.

WHERE TO FIND RESULTS:
  Rules: docs/specs/strategy_haa_leveraged2x.md.
  Implementation: strategy_haa_leveraged2x.py.
  Unit tests: tests/test_haa_leveraged2x.py.

MAINTENANCE NOTE:
  Preserve unlevered signal inputs, next-period execution, and
  unit-sum capital weights. Update the spec and this docstring
  whenever the substitution map changes.
"""
import pandas as pd
from strategy_haa3 import HybridAssetAllocation

DATA_SOURCES = {
    "yahoo": [
        "BIL", "DBC", "EET", "EFO", "IEF", "IWM", "QQQ", "SPY", "SSO",
        "TIP", "TLT", "UBT", "UWM", "URE", "UST", "VEA", "VNQ", "VWO",
        "QLD",
    ],
    "fmp": [], "fred": [], "parquet": [], "csv": [],
}

HAA_2X_MAP = {
    "SPY": "SSO",
    "QQQ": "QLD",
    "IWM": "UWM",
    "VEA": "EFO",
    "VWO": "EET",
    "VNQ": "URE",
    "IEF": "UST",
    "TLT": "UBT",
}

HAA_LEVERAGED2X_MODE_REGISTRY = {
    "haa_leveraged_2x": {
        "label": "HAA Leveraged 2x (real ETF substitutions)",
        "base_mode": "BestFolio HAA G9/T4",
        "leverage": 2.0,
    }
}
MODE_REGISTRY = HAA_LEVERAGED2X_MODE_REGISTRY
MODES = {"HAALeveraged2x": list(HAA_LEVERAGED2X_MODE_REGISTRY)}


def _execute_2x(base_weights, mapping=None):
    """Replace each eligible 1x holding with its 2x ETF at the same weight."""
    mapping = HAA_2X_MAP if mapping is None else mapping
    out = {}
    for asset, weight in base_weights.items():
        if pd.isna(weight) or float(weight) <= 0:
            continue
        ticker = mapping.get(asset, asset)
        out[ticker] = out.get(ticker, 0.0) + float(weight)
    total = sum(out.values())
    if total > 0 and abs(total - 1.0) > 1e-10:
        raise RuntimeError(f"2x execution weights sum to {total}, not 1")
    return out


class HAALeveraged2x(HybridAssetAllocation):
    """HAA G9/T4 with 2x ETF execution substitutions."""

    @classmethod
    def from_registry(cls, mode="haa_leveraged_2x", **kwargs):
        key = mode.lower()
        if key not in HAA_LEVERAGED2X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA 2x mode: {mode}")
        return cls(mode=key, **kwargs)

    def __init__(self, mode="haa_leveraged_2x", **kwargs):
        if mode not in HAA_LEVERAGED2X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA 2x mode: {mode}")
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
                "citation": "BestFolio HAA standard G9/T4 with Leveraged 2x execution",
            },
            **kwargs,
        )
        self.investable = sorted(set(
            self.base_offensive + self.base_defensive
            + [HAA_2X_MAP.get(a, a) for a in self.base_offensive + self.base_defensive]
        ))
        self.PANEL_UNIVERSE = set(self.full_universe) | set(self.investable)

    def _compute_monthly_weights_haa(self, prices_daily):
        base = super()._compute_monthly_weights_haa(prices_daily)
        out = pd.DataFrame(0.0, index=base.index, columns=self.investable)
        for date, row in base.iterrows():
            available_map = {
                asset: ticker for asset, ticker in HAA_2X_MAP.items()
                if ticker in prices_daily.columns
                and date in prices_daily.index
                and pd.notna(prices_daily.at[date, ticker])
            }
            for ticker, weight in _execute_2x(row, available_map).items():
                out.loc[date, ticker] = weight
        return out

    def run(self, S, n_jobs=1, log_progress=True):
        # Only underlying signal assets determine the warm-up. Leveraged ETFs
        # enter when their real prices exist; before then the sleeve stays 1x.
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
    print("HAALeveraged2x:", HAALeveraged2x.from_registry())
