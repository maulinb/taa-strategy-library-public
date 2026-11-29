#!/usr/bin/env python3
"""BestFolio-style HAA SmartLeverage 1.5x execution overlay.

The HAA signal is unchanged. This module translates each month-end base
allocation into 1x/2x/3x ETF capital weights using the SmartLeverage
priority rule: upgrade the largest exposures to 2x first, then use 3x
only if 2x capacity is insufficient. Cash remains in its 1x fund.

This is an ETF-era reconstruction. No synthetic leveraged history is
created. Each mapped fund is optional until its actual price is available;
otherwise the sleeve stays 1x and the achievable leverage dial is capped.


SOURCE:
  BestFolio SmartLeverage methodology (2026), implemented as a
  live-ETF-era execution overlay on the repository's HAA G9/T4
  signals. Leveraged ETF histories are not synthetically extended.

ALGORITHM INTUITION:
  Convert a base HAA portfolio to the requested 1.5x exposure.
  Upgrade the largest exposures to 2x first; use 3x products only
  when 2x capacity is insufficient. Cash-like holdings remain 1x.
  If the requested dial cannot be funded, cap achieved leverage.

WHEN IT WORKS / WHEN IT DOESN'T:
  Leverage can magnify a sustained HAA risk-on trend, but also
  magnifies losses, volatility drag, and path dependence in daily-
  reset funds. The common history is constrained by real fund
  inception dates. No local performance claim is made here.

PAPER-UNIQUE ITEMS:
  The two-pass priority is material: 2x upgrades precede 3x.
  This is not equivalent to replacing every holding with a 3x ETF.
  Unmapped holdings and cash stay unleveraged.

DRAWDOWN ANATOMY:
  Not yet measured on the repository's official daily panel.
  Leveraged ETF drawdowns must be calculated from actual adjusted
  closes; do not extrapolate pre-inception returns.

WHERE TO FIND RESULTS:
  Rules: docs/specs/strategy_haa_smartleverage.md.
  Implementation: strategy_haa_smartleverage.py.
  Unit tests: tests/test_haa_smartleverage.py. Performance results
  await a completed data-backed run.

MAINTENANCE NOTE:
  Keep capital weights fully funded and summing to one. Preserve
  the two-pass 2x-first rule, the leverage cap, and real-price-only
  history. Update this docstring and spec with every mapping change.
"""
from __future__ import annotations

import pandas as pd

from strategy_haa3 import HybridAssetAllocation

DATA_SOURCES = {
    "yahoo": [
        "BIL", "DBC", "EET", "EFO", "IEF", "IWM", "QQQ", "SPY", "SSO",
        "TIP", "TLT", "TNA", "TMF", "TQQQ", "UBT", "UWM", "URE", "UST",
        "UPRO", "VEA", "VNQ", "VWO", "QLD",
    ],
    "fmp": [], "fred": [], "parquet": [], "csv": [],
}

# Actual 2x and 3x daily-reset ETF substitutions. Assets without a listed
# mapping remain at 1x. 3x is an escalation tier, not the first choice.
TWO_X = {
    "SPY": "SSO", "QQQ": "QLD", "IWM": "UWM", "VEA": "EFO",
    "VWO": "EET", "VNQ": "URE", "IEF": "UST", "TLT": "UBT",
}
THREE_X = {
    "SPY": "UPRO", "QQQ": "TQQQ", "IWM": "TNA", "TLT": "TMF",
}

HAA_SMARTLEVERAGE_MODE_REGISTRY = {
    "haa_smartleverage_15x": {
        "label": "HAA SmartLeverage 1.5x (2x-first, 3x fallback)",
        "base_mode": "haa_g9_t4",
        "leverage": 1.5,
    }
}
MODE_REGISTRY = HAA_SMARTLEVERAGE_MODE_REGISTRY
MODES = {"HAASmartLeverage": list(HAA_SMARTLEVERAGE_MODE_REGISTRY)}


def _capital_weights(base_weights, leverage=1.5, two_x=None, three_x=None):
    """Convert base exposure weights to fully funded leveraged ETF capital weights.

    Returns (capital_weights, achieved_leverage). If the requested dial is
    infeasible because too much of the base is cash/unleverable, the dial is
    capped at the highest fundable level. Capital weights sum to 1.
    """
    two_x = TWO_X if two_x is None else two_x
    three_x = THREE_X if three_x is None else three_x
    base = {str(k): float(v) for k, v in base_weights.items()
            if pd.notna(v) and float(v) > 1e-14}
    total = sum(base.values())
    if total <= 0:
        return {}, 1.0
    base = {k: v / total for k, v in base.items()}
    requested = max(1.0, float(leverage))

    def capacity(dial):
        return sum(
            dial * w * (2.0 / 3.0 if a in three_x else
                        0.5 if a in two_x else 0.0)
            for a, w in base.items()
        )

    # A dial is fundable when available leverage savings cover dial - 1.
    lo, hi = 1.0, requested
    if capacity(hi) + 1e-12 < hi - 1.0:
        for _ in range(60):
            mid = (lo + hi) / 2.0
            if capacity(mid) + 1e-12 >= mid - 1.0:
                lo = mid
            else:
                hi = mid
        achieved = lo
    else:
        achieved = requested

    exposure = {a: w * achieved for a, w in base.items()}
    need = achieved - 1.0
    shifted_2x = {a: 0.0 for a in base}
    shifted_3x_direct = {a: 0.0 for a in base}
    shifted_3x_from_2x = {a: 0.0 for a in base}

    # Pass 1: prefer 2x, largest target exposure first.
    for a in sorted(base, key=lambda x: exposure[x], reverse=True):
        if a not in two_x or need <= 1e-12:
            continue
        amount = min(exposure[a], 2.0 * need)
        shifted_2x[a] = amount
        need -= amount / 2.0

    # Pass 2: escalate to 3x only after exhausting the available 2x upgrades.
    for a in sorted(base, key=lambda x: exposure[x], reverse=True):
        if a not in three_x or need <= 1e-12:
            continue
        # First replace any 2x slice with 3x (saves 1/6 per exposure unit).
        from_2x = min(shifted_2x[a], 6.0 * need)
        shifted_3x_from_2x[a] = from_2x
        need -= from_2x / 6.0
        # If this asset has no 2x product, move 1x directly to 3x.
        if a not in two_x and need > 1e-12:
            direct = min(exposure[a], 1.5 * need)
            shifted_3x_direct[a] = direct
            need -= direct * (2.0 / 3.0)

    out = {}
    for a, exp in exposure.items():
        q2 = shifted_2x[a]
        q3 = shifted_3x_from_2x[a]
        q3d = shifted_3x_direct[a]
        one_x = max(0.0, exp - q2 - q3d)
        two_x_exp = max(0.0, q2 - q3)
        three_x_exp = q3 + q3d
        if one_x > 1e-12:
            out[a] = out.get(a, 0.0) + one_x
        if two_x_exp > 1e-12:
            ticker = two_x[a]
            out[ticker] = out.get(ticker, 0.0) + two_x_exp / 2.0
        if three_x_exp > 1e-12:
            ticker = three_x[a]
            out[ticker] = out.get(ticker, 0.0) + three_x_exp / 3.0

    capital = sum(out.values())
    if capital <= 0:
        raise RuntimeError("SmartLeverage produced an empty portfolio")
    # Numerical correction only; never changes relative allocations materially.
    out = {k: v / capital for k, v in out.items()}
    if abs(sum(out.values()) - 1.0) > 1e-9:
        raise RuntimeError("SmartLeverage capital weights do not sum to 1")
    return out, achieved


class HAASmartLeverage(HybridAssetAllocation):
    """HAA G9/T4 signals with a fully funded 1.5x SmartLeverage overlay."""

    @classmethod
    def from_registry(cls, mode="haa_smartleverage_15x", **kwargs):
        key = mode.lower()
        if key not in HAA_SMARTLEVERAGE_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA SmartLeverage mode: {mode}")
        return cls(mode=key, **kwargs)

    def __init__(self, mode="haa_smartleverage_15x", **kwargs):
        if mode not in HAA_SMARTLEVERAGE_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA SmartLeverage mode: {mode}")
        cfg = HAA_SMARTLEVERAGE_MODE_REGISTRY[mode]
        self.leverage = float(cfg["leverage"])
        # BestFolio's standard HAA universe includes QQQ (G9/T4).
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
                "citation": "BestFolio HAA standard G9/T4; SmartLeverage 1.5x execution overlay",
            },
            **kwargs,
        )
        self.base_investable = sorted(set(self.base_offensive + self.base_defensive))
        # Include base 1x tickers and every execution ticker used by the overlay.
        self.investable = sorted(set(
            self.base_investable + list(TWO_X.values()) + list(THREE_X.values())
        ))
        self.PANEL_UNIVERSE = set(self.full_universe) | set(self.investable)

    def _compute_monthly_weights_haa(self, prices_daily):
        base = super()._compute_monthly_weights_haa(prices_daily)
        out = pd.DataFrame(0.0, index=base.index, columns=self.investable)
        for date, row in base.iterrows():
            if date in prices_daily.index:
                pxrow = prices_daily.loc[date]
                available_2x = {
                    asset: ticker for asset, ticker in TWO_X.items()
                    if ticker in prices_daily.columns and pd.notna(pxrow[ticker])
                }
                available_3x = {
                    asset: ticker for asset, ticker in THREE_X.items()
                    if ticker in prices_daily.columns and pd.notna(pxrow[ticker])
                }
            else:
                available_2x, available_3x = {}, {}
            weights, _ = _capital_weights(
                row, self.leverage, two_x=available_2x, three_x=available_3x
            )
            for ticker, weight in weights.items():
                out.loc[date, ticker] = weight
        return out

    def run(self, S, n_jobs=1, log_progress=True):
        # Warm up on underlying HAA signals only. Mapped ETFs are optional
        # execution instruments and are used only after their real inception.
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
    print("HAASmartLeverage:", HAASmartLeverage.from_registry())
