#!/usr/bin/env python3
"""CI test for strategy_hqm.py (luram94/momentum_trader, High Quality
Momentum — labeled reconstruction, PARTIAL-STRUCTURAL; no published
headline numbers exist, so validation is internal vs SPY).

Validates:
  - Both modes construct via from_registry(), with .copy() semantics
    (mutating an instance never leaks into the registry)
  - DATA_SOURCES declared and PIT_MANAGED_UNIVERSE set
    (declare-then-use compliance); the PIT panel resolves via
    ensure_cache (already registered — no new registrations)
  - Headline mode runs end-to-end and results are sane (positive CAGR,
    finite Sharpe, bounded drawdown); loose bounds only — exact values
    drift as data updates
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the equity
    up to the modeled slippage, which the runner does NOT re-apply
    (standalone equity deducts 0.1% slippage on traded notional; the
    runner recomputes from B/X only, so runner equity is higher by
    exactly the cumulative cost drag — direction checked, not equality);
    the runner's synthetic CASH=1.0 series is applied for the missing
    CASH column
  - Weight invariants: rows sum to 1.0, weights in [0, 1]

Run: python3 tests/test_hqm.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_hqm as hq  # noqa: E402
from strategy_hqm import HQMMomentum  # noqa: E402

MODES = {"hqm_base", "hqm_regime"}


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
    assert hasattr(hq, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(hq.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(hq.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = HQMMomentum.from_registry(mode)
        assert algo.mode == mode
        algo.config["tickers"]["_probe"] = "X"
        assert "_probe" not in hq.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(hq, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "taa_prices.csv" in hq.DATA_SOURCES["csv"], f"unexpected DATA_SOURCES: {hq.DATA_SOURCES}"
    assert "membership/sp500.csv" in hq.DATA_SOURCES["csv"], (
        f"membership file missing from DATA_SOURCES: {hq.DATA_SOURCES}"
    )
    assert getattr(HQMMomentum, "PIT_MANAGED_UNIVERSE", False) is True, (
        "PIT_MANAGED_UNIVERSE must be True (self-loads PIT panel)"
    )

    # 3. Headline mode end-to-end; sanity-check results
    algo = HQMMomentum.from_registry("hqm_base")
    res = algo.run()
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    cagr, sharpe, maxdd = _stats(eq)
    assert 0.02 < cagr < 0.30, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.2 < sharpe < 1.5, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.80 < maxdd < -0.20, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"hqm_base run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} picks={len(res.picks)}")
    assert len(res.picks) > 100, f"too few rebalances: {len(res.picks)}"

    # 4. Runner accounting (with synthetic CASH=1.0, as the runner adds):
    # runner-style equity must be >= standalone equity at every date
    # (standalone deducts slippage; the runner does not), and the final
    # gap must be a plausible cost drag, not an accounting break.
    B, X = res.B, res.X
    Xf = X.reindex(B.index)
    if "CASH" in B.columns and "CASH" not in Xf.columns:
        Xf = Xf.copy()
        Xf["CASH"] = 1.0
    port = (B.shift(1) * (Xf - 1)).sum(axis=1).dropna()
    eq2 = (1 + port).cumprod()
    eq2 = eq2 / eq2.iloc[0]
    eqa = eq / eq.iloc[0]
    common = eqa.index.intersection(eq2.index)
    assert float((eq2.loc[common] - eqa.loc[common]).min()) >= -1e-9, (
        "runner-style equity below standalone equity: cost-drag direction broken"
    )
    gap = float(eq2.loc[common].iloc[-1] / eqa.loc[common].iloc[-1] - 1.0)
    assert 0.0 <= gap < 2.0, f"implausible cost-drag gap: {gap:.2%}"
    print(f"runner accounting OK (runner equity >= standalone, final gap {gap:.2%})")

    # 5. Weight invariants: rows sum to 1.0 once invested, but rows
    # before the first non-empty pick are all-zero (the strategy
    # records no cash weight until it first holds something; runner
    # accounting gives those days 0% return, identical to cash).
    rowsum = B.sum(axis=1)
    nonzero = rowsum[rowsum > 1e-9]
    assert len(nonzero) > 0, "no invested rows at all"
    assert float((rowsum - 1.0).abs().max()) <= 1.0 + 1e-9, "unexpected row sums"
    assert set(rowsum.round(9).unique()) <= {0.0, 1.0}, (
        f"row sums outside {{0, 1}}: {sorted(rowsum.round(9).unique())[:5]}"
    )
    after_first = rowsum.loc[nonzero.index[0] :]
    assert float((after_first - 1.0).abs().max()) < 1e-9, (
        f"rows after first pick do not sum to 1: max dev {float((after_first - 1.0).abs().max())}"
    )
    assert float(B.min().min()) >= -1e-9 and float(B.max().max()) <= 1.0 + 1e-9, (
        f"weights outside [0, 1]: min {float(B.min().min())} max {float(B.max().max())}"
    )
    print("weight invariants OK (rows sum to 0 before first pick, 1 after)")

    print("ALL HQM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
