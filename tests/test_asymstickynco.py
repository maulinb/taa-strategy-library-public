#!/usr/bin/env python3
"""CI test for research/sandbox/sandbox_strategy_asymstickynco.py.

The strategy is not promoted. There is no root strategy_asymstickynco.py.

Validates:
  - Both modes construct via from_registry() without aliasing the
    shared registry config (#193/#194)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The pinned monthly panel data/asymstickynco_monthly.csv is present
  - The headline mode runs end-to-end on the pinned panel
  - Headline results are sane (positive CAGR, finite Sharpe, bounded
    drawdown, exactly 4 regime switches) — bounds, not exact values

Run: python3 tests/test_asymstickynco.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

import sandbox_strategy_asymstickynco as m


def main():
    # 1. Registry + construction
    assert hasattr(m, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(m.MODE_REGISTRY.keys())
    assert set(modes) == {"asym_sticky_nco", "plain_nco"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = m.AsymStickyNCO.from_registry(mode)
        print(f"{mode}: constructed OK")
        # No aliasing: mutating the instance config must not touch the registry.
        assert algo.config is not m.MODE_REGISTRY[mode], f"{mode}: config aliases registry"
        assert algo.config["tickers"] is not m.MODE_REGISTRY[mode]["tickers"], f"{mode}: tickers dict aliases registry"

    # 2. Declare-then-use compliance
    assert hasattr(m, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert m.DATA_SOURCES.get("csv") == ["taa_prices.csv", "asymstickynco_monthly.csv"], (
        f"unexpected DATA_SOURCES csv: {m.DATA_SOURCES.get('csv')}"
    )
    assert getattr(m.AsymStickyNCO, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads the pinned monthly panel)"
    )

    # 3. Pinned data file present
    assert os.path.exists(m.MONTHLY_CACHE), f"missing pinned panel: {m.MONTHLY_CACHE}"
    assert os.path.getsize(m.MONTHLY_CACHE) > 0, f"empty pinned panel: {m.MONTHLY_CACHE}"
    print(f"pinned panel present: {m.MONTHLY_CACHE}")

    # 4. End-to-end run on the headline mode; sanity-check results
    algo = m.AsymStickyNCO.from_registry("asym_sticky_nco")
    res = algo.run(None)
    port_ret = res.port_ret
    assert len(port_ret) == 65, f"expected 65 OOS months, got {len(port_ret)}"
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / len(port_ret)) - 1.0)
    assert 0.05 < cagr < 0.25, f"CAGR out of sane range: {cagr:.2%}"
    # Sharpe on monthly excess over ^IRX, matching the strategy's own
    # _stats() definition (paper Sec. III-B).
    _, _, rf_m = m._load_monthly()
    exc = port_ret - rf_m.reindex(port_ret.index)
    sharpe = float(exc.mean() / exc.std() * (12.0**0.5))
    assert 0.3 < sharpe < 1.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = float((eq / eq.cummax() - 1.0).min())
    assert -0.4 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    assert res.n_switches == 4, f"expected 4 regime switches, got {res.n_switches}"
    # AlgoResult equity must match the standalone equity exactly.
    assert abs(float(res.equity.iloc[-1]) - float(eq.iloc[-1])) < 1e-9, (
        f"AlgoResult equity {res.equity.iloc[-1]:.4f} != standalone {eq.iloc[-1]:.4f}"
    )
    # Decision weights: 65 monthly rows, 11 sectors, simplex rows.
    w = res.decision_weights
    assert w.shape == (65, 11), f"decision weights shape {w.shape}, expected (65, 11)"
    assert (w.values >= 0).all(), "negative decision weights"
    assert ((w.sum(axis=1) - 1.0).abs() < 1e-9).all(), "decision weights do not sum to 1"
    print(f"asym_sticky_nco run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} switches={res.n_switches}")

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
