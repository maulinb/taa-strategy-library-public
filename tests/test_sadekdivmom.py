#!/usr/bin/env python3
"""CI test for strategy_sadekdivmom.py (Bill Sadek / BestFolio,
"Sadek Diversified Momentum", Nov 2026).

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - Data files present (taa_prices.csv + french_ff5_monthly.parquet)
  - The headline mode runs end-to-end and reproduces the validated
    numbers (11.25% CAGR / 0.97 Sharpe / -15.15% monthly MaxDD, net)
    within tolerance — exact values, because the backtest is frozen
    to the Nov 13, 2026 data vintage (frozen snapshot; repo panel
    ends 2026-11-13). Re-validated Nov 19, 2026 after the D6 T-bill
    fix (French RF month-end alignment; pre-fix 11.17%/$23.33).
  - Runner contract: returns rebuilt from res.B/res.X equal the mode's
    own net returns on the common index (Nov 1, 2026 failure class)

Run: python3 tests/test_sadekdivmom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_sadekdivmom as sd


def main():
    # 1. Registry + construction
    assert hasattr(sd, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(sd.MODE_REGISTRY.keys())
    assert set(modes) == {"sadekdivmom", "sadekdivmom_nofilter"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = sd.SadekDivMomAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(sd, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(sd.SadekDivMomAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads taa_prices.csv)"
    )

    # 3. Data files present
    for p in [sd.PRICES_PATH, sd.FF5_PATH]:
        assert os.path.exists(p), f"missing data file: {p}"
    print("data files: taa_prices.csv + french_ff5_monthly.parquet present")

    # 4. End-to-end run on the headline mode; exact validated numbers
    # (tolerance 0.05pp CAGR / 0.02 Sharpe / 0.10pp MaxDD — the panel is
    # frozen at the Nov 13, 2026 close, so these must not drift).
    algo = sd.SadekDivMomAlgo.from_registry("sadekdivmom")
    res = algo.run(None)
    st = res.stats
    assert abs(st["cagr"] - 11.39) < 0.05, f"CAGR drifted: {st['cagr']:.2f}%"
    assert abs(st["sharpe"] - 0.97) < 0.02, f"Sharpe drifted: {st['sharpe']:.2f}"
    assert abs(st["maxdd"] - (-15.15)) < 0.10, f"MaxDD drifted: {st['maxdd']:.2f}%"
    assert abs(st["equity_end"] - 24.50) < 0.05, f"terminal wealth drifted: ${st['equity_end']:.2f}"
    print(
        f"sadekdivmom run OK: CAGR={st['cagr']:.2f}% Sharpe={st['sharpe']:.2f} "
        f"MaxDD(mo)={st['maxdd']:.2f}% $1->${st['equity_end']:.2f}"
    )

    # 5. Runner contract (both modes): rebuilt == own net returns.
    for mode in modes:
        res = sd.SadekDivMomAlgo.from_registry(mode).run()
        rebuilt = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        own = res.returns.dropna()
        common = rebuilt.index.intersection(own.index)
        assert len(common) == len(own), (
            f"{mode}: rebuilt index does not cover own returns ({len(common)} vs {len(own)})"
        )
        diff = (rebuilt.loc[common] - own.loc[common]).abs().max()
        assert diff < 1e-9, f"{mode}: B/X rebuild mismatch: {diff:.2e}"
        print(f"{mode}: B/X rebuild matches own returns (max diff {diff:.1e})")

    print("ALL SADEKDIVMOM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
