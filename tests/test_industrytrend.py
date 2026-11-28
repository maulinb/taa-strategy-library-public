#!/usr/bin/env python3
"""CI test for strategy_industrytrend.py (Zarattini & Antonacci 2025,
"A Century of Profitable Industry Trends", 2025 Dow Award winner).

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end on French 48-industry daily data
  - Headline results are sane (positive CAGR, finite Sharpe, bounded drawdown)

Run: python3 tests/test_industrytrend.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_industrytrend as it


def main():
    # 1. Registry + construction
    assert hasattr(it, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(it.MODE_REGISTRY.keys())
    assert set(modes) == {"industrytrend_timing", "industrytrend_equalweight"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = it.IndustryTrend.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(it, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(it.IndustryTrend, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads French industry data)"
    )

    # 3. Data files present (auto-built via ensure_cache if missing)
    from data.ensure_cache import ensure_cache

    for name in ["french_48_industry_vw_daily.parquet", "french_rf_daily.parquet"]:
        p = ensure_cache(name)
        assert os.path.exists(p), f"missing data file: {p}"
    print("data files: both present")

    # 4. End-to-end run on the headline mode; sanity-check results
    algo = it.IndustryTrend.from_registry("industrytrend_timing")
    res = algo.run()
    eq = res._equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.05 < cagr < 0.35, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.5 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"industrytrend_timing run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL INDUSTRYTREND TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
