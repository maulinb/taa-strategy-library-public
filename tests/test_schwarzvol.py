#!/usr/bin/env python3
"""CI test for strategy_schwarzvol.py (Schwarz 2025, vol-managed factors).

Validates:
  - All 5 modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (self-loading French panels)
  - Required parquet caches are registered in the ensure_cache registry
  - The strategy runs end-to-end; headline results are sane
    (positive CAGR, finite Sharpe, bounded drawdown)

Run: python3 tests/test_schwarzvol.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_schwarzvol as sv


def main():
    # 1. Registry + construction
    assert hasattr(sv, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(sv.MODE_REGISTRY.keys())
    assert set(modes) == {
        "intvol2_managed",
        "intvol2_downside",
        "intvol2_managed_6m",
        "intvol2_downside_6m",
        "intvol2_unmanaged",
    }, f"unexpected modes: {modes}"
    for mode in modes:
        algo = sv.IntlVol2.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance (self-loading French panels)
    assert hasattr(sv, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(sv.IntlVol2, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads French daily factor panels)"
    )

    # 3. Cache registration (every regenerable cache must be in ensure_cache)
    from data.ensure_cache import ensure_cache

    for cache in ["french_ff5_daily.parquet", "french_mom_daily.parquet"]:
        p = ensure_cache(cache)
        assert os.path.exists(p), f"missing cache: {cache}"
    print("caches: french_ff5_daily + french_mom_daily present and registered")

    # 4. End-to-end run on the headline mode; sanity-check results.
    #    Uses the runner's own accounting: (B.shift(1) * (X - 1)).sum(axis=1)
    algo = sv.IntlVol2.from_registry("intvol2_managed")
    res = algo.run(None)
    assert hasattr(res, "B") and hasattr(res, "X"), "run() must return an AlgoResult with B and X"
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    eq = (1 + rets).cumprod()
    assert len(eq) > 200, f"equity too short: {len(eq)}"
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    assert 0.0 < cagr < 0.30, f"CAGR out of sane range: {cagr:.2%}"
    sharpe = float(rets.mean() / rets.std() * (12**0.5))
    assert 0.2 < sharpe < 3.0, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = float((eq / eq.cummax() - 1).min())
    assert -0.7 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(
        f"intvol2_managed run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
        f"MaxDD={maxdd:.2%} ({eq.index[0].date()} -> {eq.index[-1].date()})"
    )

    print("ALL SCHWARZVOL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
