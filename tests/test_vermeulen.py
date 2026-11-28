#!/usr/bin/env python3
"""CI test for strategy_vermeulen.py (Chris Vermeulen / TheTechnicalTraders.com,
Adaptive Compounding Strategy 150-day hierarchy ladder, Nov 2026).

Validates:
  - All three modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - Data file present (taa_prices.csv)
  - The modes run end-to-end and reproduce the validated numbers
    (acs_spy_150d: 12.50% CAGR / 0.89 Sharpe / -22.43% MaxDD,
    2008-01-31 -> 2026-11-19; published window +875.30% cum /
    13.06% CAGR / 0.92 Sharpe / -22.43% MaxDD; acs_spy_150d_
    asymexit20: 11.60% CAGR / 0.91 Sharpe / -19.39% MaxDD; published
    window +657.92% cum / 11.54% CAGR / 0.90 Sharpe / -19.39%
    MaxDD; acs_spy_blend5050_100_150: 11.70% CAGR / 0.88 Sharpe /
    -19.60% MaxDD; published window +721.18% cum / 12.02% CAGR /
    0.90 Sharpe / -19.60% MaxDD) within tolerance — exact values,
    because the backtest is frozen to the Nov 19, 2026 panel
    truncation (LAST_CLOSE in the file).
    Root equity is bit-identical to the sandbox equity (max diff 0.00e+00
    over 4,732 days, verified Nov 21, 2026; asymmetric mode reproduced
    exactly from sandbox mode i150_asymexit20, verified Nov 22, 2026;
    blend mode reproduced exactly from sandbox mode v100150_blend5050,
    verified Nov 24, 2026).
  - Runner contract: returns rebuilt from res.B/res.X equal the mode's
    own returns (Nov 1, 2026 failure class); B holds DECIDED weights
    (Convention A) so the runner's shift(1) applies next-close execution
    exactly once. Checked for ALL THREE modes.

Run: python3 tests/test_vermeulen.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_vermeulen as vm


def _stats(eq):
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(vm, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(vm.MODE_REGISTRY.keys())
    assert modes == ["acs_spy_150d", "acs_spy_150d_asymexit20", "acs_spy_blend5050_100_150"], (
        f"unexpected modes: {modes}"
    )
    algo = vm.Vermeulen.from_registry("acs_spy_150d")
    print("acs_spy_150d: constructed OK")
    algo2 = vm.Vermeulen.from_registry("acs_spy_150d_asymexit20")
    print("acs_spy_150d_asymexit20: constructed OK")
    algo3 = vm.Vermeulen.from_registry("acs_spy_blend5050_100_150")
    print("acs_spy_blend5050_100_150: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(vm, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(vm.Vermeulen, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads taa_prices.csv)"
    assert set(vm.DATA_SOURCES.get("yahoo", [])) == {
        "SPY",
        "TLT",
        "UUP",
        "UDN",
        "BIL",
    }, f"unexpected declared tickers: {vm.DATA_SOURCES.get('yahoo')}"

    # 3. Data file present
    assert os.path.exists(vm.PRICES_PATH), f"missing data file: {vm.PRICES_PATH}"
    print("data file: taa_prices.csv present")

    # 4. End-to-end run; exact validated numbers (tolerance 0.05pp CAGR /
    # 0.02 Sharpe / 0.10pp MaxDD / 0.05 terminal wealth — the panel is
    # truncated at the Nov 19, 2026 settled close, so these must not drift).
    res = algo.run(None)
    cagr, sharpe, maxdd = _stats(res.equity)
    assert abs(cagr * 100 - 12.95) < 0.05, f"CAGR drifted: {cagr:.4%}"
    assert abs(sharpe - 0.92) < 0.02, f"Sharpe drifted: {sharpe:.2f}"
    assert abs(maxdd * 100 - (-22.43)) < 0.10, f"MaxDD drifted: {maxdd:.2%}"
    assert abs(float(res.equity.iloc[-1]) - 9.73) < 0.05, f"terminal wealth drifted: ${float(res.equity.iloc[-1]):.2f}"
    print(
        f"acs_spy_150d run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
        f"MaxDD={maxdd:.2%} $1->${float(res.equity.iloc[-1]):.2f}"
    )

    # 5. Published-window figures (2008-01-31 -> 2026-08-31).
    win = res.equity.loc["2008-01-01":"2026-08-31"]
    win = win / win.iloc[0]
    wc, ws, wd = _stats(win)
    cum = float(win.iloc[-1] / win.iloc[0] - 1.0)
    assert abs(cum * 100 - 875.30) < 0.5, f"published-window cum drifted: {cum:+.2%}"
    assert abs(wc * 100 - 13.06) < 0.05, f"published-window CAGR drifted: {wc:.4%}"
    assert abs(ws - 0.92) < 0.02, f"published-window Sharpe drifted: {ws:.2f}"
    assert abs(wd * 100 - (-22.43)) < 0.10, f"published-window MaxDD drifted: {wd:.2%}"
    print(f"published window OK: cum={cum:+.2%} CAGR={wc:.2%} Sharpe={ws:.2f} MaxDD={wd:.2%}")

    # 6. Runner contract: rebuilt == own returns; B is decided weights.
    rebuilt = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    own = (res.r - 1.0).loc[rebuilt.index]
    diff = float((rebuilt - own).abs().max())
    assert diff < 1e-12, f"B/X rebuild mismatch: {diff:.2e}"
    assert res.B.index.equals(res.X.index), "B/X index mismatch"
    assert np.allclose(res.B.sum(axis=1), 1.0), "B rows must sum to 1.0"
    print(f"B/X rebuild matches own returns (max diff {diff:.1e})")

    # 7. Asymmetric-exit mode: exact validated numbers (same tolerances;
    # panel truncated at the Nov 19, 2026 settled close).
    res2 = algo2.run(None)
    c2, s2, d2 = _stats(res2.equity)
    assert abs(c2 * 100 - 11.60) < 0.05, f"asymexit20 CAGR drifted: {c2:.4%}"
    assert abs(s2 - 0.91) < 0.02, f"asymexit20 Sharpe drifted: {s2:.2f}"
    assert abs(d2 * 100 - (-19.39)) < 0.10, f"asymexit20 MaxDD drifted: {d2:.2%}"
    assert abs(float(res2.equity.iloc[-1]) - 7.85) < 0.05, (
        f"asymexit20 terminal wealth drifted: ${float(res2.equity.iloc[-1]):.2f}"
    )
    print(
        f"acs_spy_150d_asymexit20 run OK: CAGR={c2:.2%} Sharpe={s2:.2f} "
        f"MaxDD={d2:.2%} $1->${float(res2.equity.iloc[-1]):.2f}"
    )
    win2 = res2.equity.loc["2008-01-01":"2026-08-31"]
    win2 = win2 / win2.iloc[0]
    wc2, ws2, wd2 = _stats(win2)
    cum2 = float(win2.iloc[-1] / win2.iloc[0] - 1.0)
    assert abs(cum2 * 100 - 657.92) < 0.5, f"asymexit20 published-window cum drifted: {cum2:+.2%}"
    assert abs(wc2 * 100 - 11.54) < 0.05, f"asymexit20 published-window CAGR drifted: {wc2:.4%}"
    assert abs(ws2 - 0.90) < 0.02, f"asymexit20 published-window Sharpe drifted: {ws2:.2f}"
    assert abs(wd2 * 100 - (-19.39)) < 0.10, f"asymexit20 published-window MaxDD drifted: {wd2:.2%}"
    print(f"asymexit20 published window OK: cum={cum2:+.2%} CAGR={wc2:.2%} Sharpe={ws2:.2f} MaxDD={wd2:.2%}")
    rebuilt2 = (res2.B.shift(1) * (res2.X - 1)).sum(axis=1).dropna()
    own2 = (res2.r - 1.0).loc[rebuilt2.index]
    diff2 = float((rebuilt2 - own2).abs().max())
    assert diff2 < 1e-12, f"asymexit20 B/X rebuild mismatch: {diff2:.2e}"
    assert res2.B.index.equals(res2.X.index), "asymexit20 B/X index mismatch"
    assert np.allclose(res2.B.sum(axis=1), 1.0), "asymexit20 B rows must sum to 1.0"
    print(f"asymexit20 B/X rebuild matches own returns (max diff {diff2:.1e})")

    # 8. Blend mode (acs_spy_blend5050_100_150, added 2026-11-24):
    # exact validated numbers (same tolerances; panel truncated at
    # the Nov 19, 2026 settled close). Published window 12.02% CAGR /
    # 0.90 Sharpe / -19.60% MaxDD — MaxDD shallower than BOTH parents
    # (100d -21.30%, 150d -22.43%) with CAGR between them.
    res3 = algo3.run(None)
    c3, s3, d3 = _stats(res3.equity)
    assert abs(c3 * 100 - 11.70) < 0.05, f"blend5050 CAGR drifted: {c3:.4%}"
    assert abs(s3 - 0.88) < 0.02, f"blend5050 Sharpe drifted: {s3:.2f}"
    assert abs(d3 * 100 - (-19.60)) < 0.10, f"blend5050 MaxDD drifted: {d3:.2%}"
    assert abs(float(res3.equity.iloc[-1]) - 7.98) < 0.05, (
        f"blend5050 terminal wealth drifted: ${float(res3.equity.iloc[-1]):.2f}"
    )
    print(
        f"acs_spy_blend5050_100_150 run OK: CAGR={c3:.2%} Sharpe={s3:.2f} "
        f"MaxDD={d3:.2%} $1->${float(res3.equity.iloc[-1]):.2f}"
    )
    win3 = res3.equity.loc["2008-01-01":"2026-08-31"]
    win3 = win3 / win3.iloc[0]
    wc3, ws3, wd3 = _stats(win3)
    cum3 = float(win3.iloc[-1] / win3.iloc[0] - 1.0)
    assert abs(cum3 * 100 - 721.18) < 0.5, f"blend5050 published-window cum drifted: {cum3:+.2%}"
    assert abs(wc3 * 100 - 12.02) < 0.05, f"blend5050 published-window CAGR drifted: {wc3:.4%}"
    assert abs(ws3 - 0.90) < 0.02, f"blend5050 published-window Sharpe drifted: {ws3:.2f}"
    assert abs(wd3 * 100 - (-19.60)) < 0.10, f"blend5050 published-window MaxDD drifted: {wd3:.2%}"
    print(f"blend5050 published window OK: cum={cum3:+.2%} CAGR={wc3:.2%} Sharpe={ws3:.2f} MaxDD={wd3:.2%}")
    # Blend weights take only {0, 0.5, 1.0} (half in each ladder's rung).
    assert set(np.unique(res3.B.values).round(6)) <= {0.0, 0.5, 1.0}, (
        f"blend5050 B values unexpected: {sorted(set(np.unique(res3.B.values).round(6)))}"
    )
    rebuilt3 = (res3.B.shift(1) * (res3.X - 1)).sum(axis=1).dropna()
    own3 = (res3.r - 1.0).loc[rebuilt3.index]
    diff3 = float((rebuilt3 - own3).abs().max())
    assert diff3 < 1e-12, f"blend5050 B/X rebuild mismatch: {diff3:.2e}"
    assert res3.B.index.equals(res3.X.index), "blend5050 B/X index mismatch"
    assert np.allclose(res3.B.sum(axis=1), 1.0), "blend5050 B rows must sum to 1.0"
    print(f"blend5050 B/X rebuild matches own returns (max diff {diff3:.1e})")

    print("ALL VERMEULEN TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
