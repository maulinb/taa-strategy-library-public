#!/usr/bin/env python3
"""CI test for strategy_tqxminimom.py (TradeQuantiX 2026, Part-2 pullback momentum).

Validates:
  - Exactly the 2 promoted modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (self-loading PIT panels)
  - Declared parquet/membership caches exist in the ensure_cache registry
  - Both modes run end-to-end returning AlgoResult (Convention A, B/X
    aligned); gross headline stats reproduce the promotion validation
    (~16.9%/0.77/-31% pullback, ~20.9%/0.82/-38% no-pullback); the fee
    path works (res.fee charged on traded notional)

Run: python3 tests/test_tqxminimom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_tqxminimom as tqx
from result import AlgoResult

EXPECTED_MODES = {"tqxminimom_us_pullback", "tqxminimom_us_nopullback"}


def main():
    # 1. Registry + construction (exactly the 2 promoted modes)
    assert hasattr(tqx, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = set(tqx.MODE_REGISTRY.keys())
    assert modes == EXPECTED_MODES, f"unexpected modes: {modes}"
    for mode in sorted(modes):
        algo = tqx.TQXMiniMom.from_registry(mode)
        assert algo.SELF_LOADING is True, f"{mode}: SELF_LOADING must be True"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance (self-loading PIT panels)
    assert hasattr(tqx, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert isinstance(tqx.DATA_SOURCES, dict)
    from data.ensure_cache import ensure_cache

    for cache in tqx.DATA_SOURCES.get("parquet", []):
        p = ensure_cache(cache)
        assert os.path.exists(p), f"missing cache: {cache}"
    print("caches: parquet panels present and registered")

    # 3. End-to-end run per mode; gross stats reproduce validation.
    for mode, lo, hi in [
        ("tqxminimom_us_pullback", 0.10, 0.25),
        ("tqxminimom_us_nopullback", 0.12, 0.30),
    ]:
        algo = tqx.TQXMiniMom.from_registry(mode)
        res = algo.run()
        assert isinstance(res, AlgoResult), "run() must return AlgoResult"
        assert res.B.shape[0] == res.X.shape[0], "B/X index mismatch"
        eq = res.equity.dropna()
        assert len(eq) > 1500, f"equity too short: {len(eq)}"
        st = tqx.describe_results(res)
        assert lo < st["cagr"] < hi, f"{mode}: CAGR out of range: {st['cagr']:.2%}"
        assert 0.4 < st["sharpe"] < 1.5, f"{mode}: Sharpe out of range"
        assert st["maxdd"] < -0.15, f"{mode}: MaxDD suspiciously shallow"
        print(
            f"{mode}: gross CAGR={st['cagr']:.2%} Sharpe={st['sharpe']:.2f} "
            f"MaxDD={st['maxdd']:.2%} ({st['start']} -> {st['end']})"
        )

    # 4. Fee path: 10 bps fee must reduce equity vs gross.
    algo = tqx.TQXMiniMom.from_registry("tqxminimom_us_nopullback", fee_bps=10.0)
    res = algo.run()
    assert isinstance(res, AlgoResult)
    gross = tqx.TQXMiniMom.from_registry("tqxminimom_us_nopullback").run()
    assert float(res.equity.iloc[-1]) < float(gross.equity.iloc[-1]), "fee path: net equity must be below gross equity"
    print("fee path OK: 10bps net < gross")

    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
