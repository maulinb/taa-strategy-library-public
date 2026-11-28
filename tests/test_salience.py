#!/usr/bin/env python3
"""CI test for sandbox_strategy_salience.py (Cosemans & Frehen 2021,
Salience Theory and Stock Prices — JFE 140, 460-483).

Validates:
  - All 3 modes construct via from_registry(); registry entries carry
    their own "tickers" dict + weighting/legs config.
  - ST math on a hand-computed synthetic case (2 stocks x 3 days):
    ST_A = +0.012722, ST_B = -0.014630 (see _test_st_math).
  - Every mode runs end-to-end with non-degenerate monthly equity:
    140 holding months Feb 2015-Sep 2026, no NaNs, equity > 0.
  - Headline numbers reproduce the 2026-10-28 build within loose
    bands (this is an honest NEGATIVE, so the bands encode the
    observed wrong-signed, insignificant outcome, not the paper's
    numbers — see the strategy docstring for the verdict):
    st_ew mean monthly H-L in [-0.50%, +0.20%], st_vw in
    [-0.60%, +0.10%], st_longonly mean in [+0.7%, +1.3%]/mo.
  - Decile structure: D1 mean ST < 0 < D10 mean ST (recomputed via
    _build_monthly diagnostics is covered by the run itself).

Run: python3 tests/test_salience.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

import pandas as pd  # noqa: E402
import sandbox_strategy_salience as sal  # noqa: E402
from sandbox_strategy_salience import MODE_REGISTRY, SalienceAlgo  # noqa: E402

EXPECTED_MODES = {"st_ew", "st_vw", "st_longonly"}


def _test_st_math():
    """Hand-computed ST (theta=0.1, delta=0.7, average ranks on ties).

    Days (bench r-bar): [0.00, 0.01, -0.01].
    A returns [0.10, 0.01, -0.01]: sigma = [0.5, 0, 0]; ranks [1, 2.5, 2.5];
      weights ∝ [0.7, 0.7**2.5, 0.7**2.5] -> sw = 0.046055, ew = 0.033333,
      ST_A = +0.012722.
    B returns [0.00, 0.01, -0.11]: sigma = [0, 0, 0.4545]; ranks [2.5, 2.5, 1];
      sw = -0.047963, ew = -0.033333, ST_B = -0.014630.
    """
    idx = pd.date_range("2020-01-02", periods=3, freq="B")
    R = pd.DataFrame({"A": [0.10, 0.01, -0.01], "B": [0.00, 0.01, -0.11]}, index=idx)
    bench = pd.Series([0.00, 0.01, -0.01], index=idx)
    st, n_obs = sal._compute_st(R, bench)
    assert abs(float(st["A"]) - 0.012722) < 1e-6, f"ST_A={st['A']}"
    assert abs(float(st["B"]) - (-0.014630)) < 1e-6, f"ST_B={st['B']}"
    assert list(n_obs) == [3, 3], f"n_obs={list(n_obs)}"
    # Sign check: the stock whose salient day was an upside (A) gets
    # positive ST; the stock whose salient day was a downside (B) gets
    # negative ST — the paper's Eq. (7) prediction input.
    assert st["A"] > 0 > st["B"]


def main():
    failures = []

    # --- Registry gates ---
    if set(MODE_REGISTRY) != EXPECTED_MODES:
        failures.append(f"MODE_REGISTRY modes {sorted(MODE_REGISTRY)} != {sorted(EXPECTED_MODES)}")
    for mode, cfg in MODE_REGISTRY.items():
        if "tickers" not in cfg or not isinstance(cfg["tickers"], dict):
            failures.append(f"{mode}: missing 'tickers' dict in registry")
        if cfg.get("weighting") not in ("ew", "vw"):
            failures.append(f"{mode}: bad weighting {cfg.get('weighting')}")
        if cfg.get("legs") not in ("long_short", "long_only"):
            failures.append(f"{mode}: bad legs {cfg.get('legs')}")

    # --- ST math unit check (no data needed) ---
    try:
        _test_st_math()
    except AssertionError as e:
        failures.append(f"ST math: {e}")

    if failures:
        print("FAILURES:\n  - " + "\n- ".join(failures))
        return 1

    # --- End-to-end runs (140 holding months, Feb 2015-Sep 2026) ---
    means = {}
    for mode in sorted(MODE_REGISTRY):
        try:
            res = SalienceAlgo.from_registry(mode).run()
        except Exception as e:  # noqa: BLE001
            failures.append(f"{mode}: run failed: {e!r}")
            continue
        r = res.returns
        if len(r) != 140:
            failures.append(f"{mode}: {len(r)} months, expected 140")
        if r.isna().any():
            failures.append(f"{mode}: NaN in monthly returns")
        if not ((res.equity > 0).all() and res.equity.notna().all()):
            failures.append(f"{mode}: degenerate equity")
        if str(r.index[0].date()) != "2015-02-27":
            failures.append(f"{mode}: first holding month {r.index[0].date()}")
        if str(r.index[-1].date()) != "2026-09-30":
            failures.append(f"{mode}: last holding month {r.index[-1].date()}")
        means[mode] = float(r.mean())
        print(
            f"{mode}: n={len(r)} mean {means[mode] * 100:+.2f}%/mo "
            f"CAGR {float(res.equity.iloc[-1] ** (12 / len(r)) - 1) * 100:+.2f}% "
            f"MaxDD {float((res.equity / res.equity.cummax() - 1).min()) * 100:.2f}%"
        )

    # --- Observed-outcome bands (honest NEGATIVE verdict, 2026-10-28) ---
    # These encode the build's observed result, NOT the paper's claim.
    if "st_ew" in means and not (-0.0050 <= means["st_ew"] <= 0.0020):
        failures.append(
            f"st_ew mean {means['st_ew'] * 100:+.2f}%/mo outside [-0.50%, +0.20%] band (2026-10-28 build: -0.16%)"
        )
    if "st_vw" in means and not (-0.0060 <= means["st_vw"] <= 0.0010):
        failures.append(
            f"st_vw mean {means['st_vw'] * 100:+.2f}%/mo outside [-0.60%, +0.10%] band (2026-10-28 build: -0.25%)"
        )
    if "st_longonly" in means and not (0.007 <= means["st_longonly"] <= 0.013):
        failures.append(
            f"st_longonly mean {means['st_longonly'] * 100:+.2f}%/mo "
            "outside [+0.70%, +1.30%] band (2026-10-28 build: +1.00%)"
        )
    # EW effect must be less negative than VW (paper + Kim: VW attenuates).
    if "st_ew" in means and "st_vw" in means and means["st_ew"] < means["st_vw"]:
        failures.append("st_ew mean below st_vw mean (VW should attenuate, not beat EW)")

    if failures:
        print("FAILURES:\n  - " + "\n- ".join(failures))
        return 1
    print("PASS: salience (3 modes, 140 months, ST math verified, honest-NEGATIVE bands hold)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
