#!/usr/bin/env python3
"""CI test for strategy_eqercarry.py
(Rubaszek, Beckmann, Ca' Zorzi & Kwas 2025 / ECB WP 2731 — PPP
variant only, BEER NOT BUILT).

Validates:
  - All 14 modes construct via from_registry()
  - Every mode runs end-to-end with non-degenerate equity
    (positive, finite, no NaN)
  - Headline replication on the COMMON window (formations
    Jul 1999-Dec 2020, N=258): HL10 PPP Sharpe beats carry, HL3
    beats EqER, and the ranking HL10 > HL3 > carry > EqER holds
    exactly as in the paper (Table 2). Bounds are loose sanity
    bands, not exact — this is a labeled reconstruction (monthly
    cadence, 3M-rate forward proxy), so exact replication is not
    expected.
  - Reproducibility: hl10_ppp_rank returns are identical on a
    second run in the same process.
  - No fabricated months: EqER/HL modes have exactly N=397
    formation months (Dec 1990-Dec 2023) and carry N=529.

Run: python3 tests/test_eqercarry.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

_STRAT = os.path.join(os.path.dirname(__file__), "..", "strategy_eqercarry.py")
_spec = importlib.util.spec_from_file_location("strategy_eqercarry", os.path.abspath(_STRAT))
eq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eq)

MODES = set(eq.MODE_REGISTRY)
EXPECTED_MODES = {
    "eqer_ppp_rank",
    "eqer_ppp_lin",
    "eqer_ppp_minmax",
    "hl3_ppp_rank",
    "hl3_ppp_lin",
    "hl3_ppp_minmax",
    "hl10_ppp_rank",
    "hl10_ppp_lin",
    "hl10_ppp_minmax",
    "carry_rank",
    "carry_lin",
    "carry_minmax",
    "value_rank",
    "momentum_rank",
}


def _sharpe(rets):
    r = pd.Series(rets).dropna()
    vol = r.std(ddof=1) * np.sqrt(12)
    return float(r.mean() * 12 / vol) if vol > 0 else float("nan")


def _common(rets):
    return pd.Series(rets).loc["1999-07-01":"2020-12-31"]


def main():
    assert MODES == EXPECTED_MODES, f"mode set changed: {sorted(MODES)}"
    assert "beer" not in " ".join(MODES), "no BEER mode may ship (not built)"
    for mode in sorted(MODES):
        assert "tickers" in eq.MODE_REGISTRY[mode], f"{mode} lacks tickers"
    results = {}
    for mode in sorted(MODES):
        algo = eq.EqercarryAlgo.from_registry(mode)
        res = algo.run()
        r = pd.Series(res.returns)
        assert len(r) > 100, f"{mode}: too few months ({len(r)})"
        assert r.notna().all(), f"{mode}: NaN returns booked"
        assert np.isfinite(r).all(), f"{mode}: non-finite returns"
        assert res.equity.notna().all() and (res.equity > 0).all(), f"{mode}: degenerate equity"
        results[mode] = r
        print(f"  {mode:18s} N={len(r):4d} {r.index.min().date()} -> {r.index.max().date()} Sharpe={_sharpe(r):.3f}")
    assert len(results["hl10_ppp_rank"]) == 397, f"hl10 N={len(results['hl10_ppp_rank'])} != 397"
    assert len(results["eqer_ppp_rank"]) == 397
    assert len(results["carry_rank"]) == 529, f"carry N={len(results['carry_rank'])} != 529"

    # Headline replication on the common window (paper Table 2 order).
    sh = {
        m: _sharpe(_common(results[m]))
        for m in ("hl10_ppp_rank", "hl3_ppp_rank", "carry_rank", "eqer_ppp_rank", "value_rank", "momentum_rank")
    }
    print("  COMMON-window Sharpes:", {k: round(v, 3) for k, v in sh.items()})
    assert sh["hl10_ppp_rank"] > sh["carry_rank"], "HL10 must beat carry (paper: 0.47 vs 0.41)"
    assert sh["hl3_ppp_rank"] > sh["eqer_ppp_rank"], "HL3 must beat EqER (paper: 0.39 vs 0.24)"
    assert sh["hl10_ppp_rank"] > sh["hl3_ppp_rank"] > sh["carry_rank"] > sh["eqer_ppp_rank"], (
        "paper ranking HL10 > HL3 > C > EqER broken"
    )
    assert 0.35 < sh["hl10_ppp_rank"] < 0.70, f"HL10 Sharpe {sh['hl10_ppp_rank']:.3f} outside sane band"
    assert 0.20 < sh["carry_rank"] < 0.60, f"carry Sharpe {sh['carry_rank']:.3f} outside sane band"
    assert sh["momentum_rank"] < 0.15, "momentum must be ~zero/negative"

    # Reproducibility: identical series on a second run.
    again = eq.compute_mode_returns("hl10_ppp_rank")
    pd.testing.assert_series_equal(results["hl10_ppp_rank"], again)
    print("PASS: all 14 eqercarry modes run; paper ranking replicates on the common window; returns reproduce exactly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
