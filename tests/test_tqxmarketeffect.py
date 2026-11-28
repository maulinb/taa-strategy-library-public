#!/usr/bin/env python3
"""CI test for strategy_tqxmarketeffect.py (TradeQuantiX "Market Effect"
holiday seasonality — labeled reconstruction, VALIDATED-STRUCTURAL).

Validates:
  - All 5 modes construct via from_registry() (registry unmutated)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - Every mode runs end-to-end on its self-loaded panel; B row sums = 1
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the result equity
  - Headline results are sane (bounds, not exact values — data vintage
    drifts as new trading days arrive)
  - The author's published research facts replicate structurally
    (UGA day+1 negative; SPY calendar-10d lift above its base rate)

Run: python3 tests/test_tqxmarketeffect.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

import strategy_tqxmarketeffect as tqx
from utils_plotting import compute_stats

MODES = {"tqx_holgas_long8", "tqx_holgas_long10", "tqx_holenergy_short", "tqx_holspy_long10", "tqx_minifolio"}

# Sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi).
# Validated 2026-10-22: long8 16.24%/0.93/-28.35%, long10 14.39%/0.75/
# -34.49%, short 5.15%/0.53/-33.81%, spy 5.90%/0.75/-24.11%,
# minifolio 9.77%/1.24/-10.41%.
BOUNDS = {
    "tqx_holgas_long8": (0.10, 0.23, 0.60, 1.25, -0.40, -0.20),
    "tqx_holgas_long10": (0.09, 0.21, 0.50, 1.05, -0.45, -0.25),
    "tqx_holenergy_short": (0.02, 0.10, 0.30, 0.85, -0.45, -0.25),
    "tqx_holspy_long10": (0.03, 0.10, 0.50, 1.05, -0.35, -0.15),
    "tqx_minifolio": (0.06, 0.15, 0.90, 1.60, -0.20, -0.05),
}

EXPECTED_COLS = {
    "tqx_holgas_long8": {"UGA", "RF"},
    "tqx_holgas_long10": {"UGA", "RF"},
    "tqx_holenergy_short": {"USO", "UGA", "XOP", "RF"},
    "tqx_holspy_long10": {"SPY", "RF"},
    "tqx_minifolio": {"UGA", "USO", "XOP", "SPY", "RF"},
}


def main():
    # 1. Registry + construction (and .copy() hygiene)
    assert hasattr(tqx, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert tqx.MODE_REGISTRY is tqx.TQXME_MODE_REGISTRY
    modes = list(tqx.MODE_REGISTRY.keys())
    assert set(modes) == MODES, f"unexpected modes: {modes}"
    snapshot = copy.deepcopy(tqx.MODE_REGISTRY)
    for mode in modes:
        algo = tqx.TqxMarketEffect.from_registry(mode)
        assert algo.mode == mode
        assert algo.config["tickers"] == tqx.MODE_REGISTRY[mode]["tickers"]
        # Mutating the instance copy must not touch the registry.
        algo.config["tickers"]["gasoline"] = "MUTATED"
        assert tqx.MODE_REGISTRY == snapshot, "from_registry aliased registry"
        print(f"{mode}: constructed OK")
    try:
        tqx.TqxMarketEffect.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance
    assert hasattr(tqx, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(tqx.TqxMarketEffect, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads panel + Yahoo UGA)"
    )
    assert set(tqx.DATA_SOURCES["yahoo"]) == {"UGA", "USO", "XOP", "SPY"}
    assert tqx.DATA_SOURCES["parquet"] == ["french_rf_daily.parquet"]
    assert set(tqx.DATA_SOURCES["csv"]) == {"taa_prices.csv", "nyse_scheduled_holidays.csv"}
    print("DATA_SOURCES: declared; SELF_LOADING=True")

    # 3. Panel: datetime64[ns], required columns present
    px = tqx._load_panel()
    assert str(px.index.dtype) == "datetime64[ns]", px.index.dtype
    for c in ["USO", "XOP", "SPY", "UGA", "RF"]:
        assert c in px.columns, c
    print(f"panel: {px.index[0].date()} -> {px.index[-1].date()}, {px.shape}, datetime64[ns]")

    # 4. Published research facts replicate (structural)
    facts = tqx._window_edge_stats()
    assert facts["UGA"]["day+1"] < -0.003, facts["UGA"]
    assert facts["UGA"]["pre8/day"] > 3 * facts["UGA"]["base/day"], facts["UGA"]
    assert facts["SPY"]["pre_cal10/day"] > 1.5 * facts["SPY"]["base/day"], facts["SPY"]
    print("research facts: UGA day+1 negative, UGA pre8 lift, SPY calendar-10d lift all replicate")

    # 5. End-to-end run of every mode; sanity-check results
    for mode in sorted(MODES):
        algo = tqx.TqxMarketEffect.from_registry(mode)
        res = algo.run(None)
        assert set(res.B.columns) == EXPECTED_COLS[mode], (mode, res.B.columns)
        assert set(res.X.columns) == EXPECTED_COLS[mode], (mode, res.X.columns)
        sums = res.B.sum(axis=1)
        assert np.allclose(sums, 1.0, atol=1e-9), (mode, float((sums - 1.0).abs().max()))
        eq = pd.Series(res.equity.values, index=res.B.index).dropna()
        assert len(eq) > 1000, (mode, len(eq))
        assert np.isfinite(eq).all() and (eq > 0).all(), mode
        # Runner accounting reproduces the standalone equity.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        eq_check = (1.0 + rets.fillna(0.0)).cumprod()
        eq_aligned = eq.reindex(eq_check.index)
        rel = float((eq_check / eq_aligned - 1.0).abs().max())
        assert rel < 1e-6, (mode, rel)
        s = compute_stats(eq)
        lo_c, hi_c, lo_s, hi_s, lo_d, hi_d = BOUNDS[mode]
        assert lo_c < s["CAGR"] < hi_c, (mode, s["CAGR"])
        assert lo_s < s["Sharpe"] < hi_s, (mode, s["Sharpe"])
        assert lo_d < s["MaxDD"] < hi_d, (mode, s["MaxDD"])
        print(
            f"{mode}: run OK: {s['Start']} -> {s['End']}: "
            f"CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} "
            f"MaxDD={s['MaxDD']:.2%} (B sums=1, runner acct rel diff "
            f"{rel:.2e})"
        )

    # 6. Start dates bind on the binding leg (UGA 2008, SPY 1993)
    res8 = tqx.TqxMarketEffect.from_registry("tqx_holgas_long8").run(None)
    assert str(res8.B.index[0].date()) == "2008-02-28", res8.B.index[0]
    resspy = tqx.TqxMarketEffect.from_registry("tqx_holspy_long10").run(None)
    assert str(resspy.B.index[0].date()) == "1993-01-29", resspy.B.index[0]
    print("start dates: energy modes 2008-02-28 (UGA), SPY mode 1993-01-29")

    print("ALL TQXMARKEFFECT TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
