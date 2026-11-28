#!/usr/bin/env python3
"""CI test for strategy_ibsmeanrev.py (Quantitativo, May 2024, IBS
mean-reversion on QQQ/SPY — labeled reconstruction, VALIDATED-STRUCTURAL).

Validates:
  - All 5 modes construct via from_registry(), with .copy() semantics
    (mutating an instance never leaks into the registry)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use
    compliance); the OHLC cache resolves via ensure_cache (already
    registered — no new registrations)
  - Headline mode runs end-to-end and results are sane (positive CAGR,
    finite Sharpe, bounded drawdown); loose bounds only — exact values
    drift as data updates, and the author's Sharpe is an invested-day
    Sharpe, not the library's all-days Sharpe
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the equity
    (B is decision-date aligned, no inner shift); the RF cash column
    carries no return series in this implementation, so uninvested
    weight earns 0% (labeled in the docstring/spec)

Run: python3 tests/test_ibsmeanrev.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_ibsmeanrev as ib  # noqa: E402
from strategy_ibsmeanrev import IbsMeanRev  # noqa: E402

MODES = {
    "ibs_original_spy",
    "ibs_original_qqq",
    "ibs_regime300_qqq",
    "ibs_dynstop_qqq",
    "ibs_longshort",
}


def _stats(eq: pd.Series):
    eq = eq.dropna()
    eq = eq / eq.iloc[0]
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction + copy semantics
    assert hasattr(ib, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(ib.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(ib.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = IbsMeanRev.from_registry(mode)
        assert algo.mode == mode
        algo.config["tickers"]["_probe"] = "X"
        algo.tickers["_probe"] = "X"
        assert "_probe" not in ib.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(ib, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert ib.DATA_SOURCES["parquet"] == ["substack_ohlc.parquet"], f"unexpected DATA_SOURCES: {ib.DATA_SOURCES}"
    assert getattr(IbsMeanRev, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads OHLC parquet)"

    # 3. Headline mode end-to-end (runner path: Algo.run delegates to
    # run_daily_direct); sanity-check results
    algo = IbsMeanRev.from_registry("ibs_original_qqq")
    res = algo.run(None)
    eq = res.equity if isinstance(res.equity, pd.Series) else res.equity.iloc[:, 0]
    eq = eq.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    cagr, sharpe, maxdd = _stats(eq)
    assert 0.02 < cagr < 0.30, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.2 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.60 < maxdd < -0.05, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"ibs_original_qqq run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    # 4. Runner accounting: B.shift(1) * (X - 1) reproduces equity.
    # The RF cash column has no X series, so it contributes 0 (skipna).
    B, X = res.B, res.X
    port = (B.shift(1) * (X.reindex(B.index) - 1)).sum(axis=1).dropna()
    eq2 = (1 + port).cumprod()
    eq2 = eq2 / eq2.iloc[0]
    eqa = eq / eq.iloc[0]
    common = eqa.index.intersection(eq2.index)
    diff = float((eqa.loc[common] - eq2.loc[common]).abs().max())
    assert diff < 1e-6, f"runner-accounting diff too large: {diff}"
    print(f"runner accounting OK (max diff {diff:.2e})")

    # 5. Weight invariants: rows sum to 1.0, weights in [0, 1]
    rowsum = B.sum(axis=1)
    assert float((rowsum - 1.0).abs().max()) < 1e-9, (
        f"weights do not sum to 1: max dev {float((rowsum - 1.0).abs().max())}"
    )
    assert float(B.min().min()) >= 0.0 and float(B.max().max()) <= 1.0, "weights outside [0, 1]"
    print("weight invariants OK")

    print("ALL IBSMEANREV TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
