#!/usr/bin/env python3
"""CI test for strategy_quanterlab_rocmom.py (Serhat Girgin, Quanter Lab,
ROC-timed momentum — labeled reconstruction, VALIDATED-WITH-DISCLOSED-GAPS).

Validates:
  - All four modes construct via from_registry(), with .copy() semantics
    (mutating an instance never leaks into the registry)
  - DATA_SOURCES declared and PIT_MANAGED_UNIVERSE set
    (declare-then-use compliance); the PIT panel resolves via
    ensure_cache (already registered — no new registrations)
  - Headline (timed) mode runs end-to-end over the article window
    (2006->2025-12-31, locked in code) and results are sane; loose
    bounds only — exact values drift as data updates, and the article's
    prices exclude dividends while this build uses adjusted closes
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the equity
    up to the modeled 0.1% trade costs, which the runner does NOT
    re-apply (standalone equity deducts them; the runner recomputes
    from B/X only, so runner equity is higher by exactly the
    cumulative cost drag — direction checked, not equality); the
    runner's synthetic CASH=1.0 series is applied for the missing
    CASH column (paper modes); the `_tbill` twins carry CASH in X
    with the synthetic TBILL relatives
  - Weight invariants: rows sum to 1.0, weights in [0, 1]; timed mode
    ran the walk-forward optimizer (40 semiannual periods)
  - `_tbill` twin (Nov 20, 2026): qlab_timed_tbill runs end-to-end
    with the same 40 periods and a HIGHER CAGR than the paper mode
    (cash earns the T-bill rate); its runner accounting uses X's CASH

Run: python3 tests/test_quanterlab_rocmom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_quanterlab_rocmom as ql  # noqa: E402
from strategy_quanterlab_rocmom import QuanterLabROC  # noqa: E402

MODES = {"qlab_unhinged", "qlab_timed", "qlab_unhinged_tbill", "qlab_timed_tbill"}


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
    assert hasattr(ql, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(ql.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(ql.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = QuanterLabROC.from_registry(mode)
        assert algo.mode == mode
        algo.config["tickers"]["_probe"] = "X"
        assert "_probe" not in ql.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(ql, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "taa_prices.csv" in ql.DATA_SOURCES["csv"], f"unexpected DATA_SOURCES: {ql.DATA_SOURCES}"
    assert "membership/sp500.csv" in ql.DATA_SOURCES["csv"], (
        f"membership file missing from DATA_SOURCES: {ql.DATA_SOURCES}"
    )
    assert getattr(QuanterLabROC, "PIT_MANAGED_UNIVERSE", False) is True, (
        "PIT_MANAGED_UNIVERSE must be True (self-loads PIT panel)"
    )

    # 3. Headline (timed) mode end-to-end; sanity-check results
    algo = QuanterLabROC.from_registry("qlab_timed")
    res = algo.run()
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    cagr, sharpe, maxdd = _stats(eq)
    assert 0.02 < cagr < 0.20, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.2 < sharpe < 1.2, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.60 < maxdd < -0.10, f"MaxDD out of sane range: {maxdd:.2%}"
    print(
        f"qlab_timed run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
        f"MaxDD={maxdd:.2%} periods={len(res.picks)} "
        f"trades={getattr(res, 'n_trades', None)} "
        f"avg_exposure={getattr(res, 'avg_exposure', None)}"
    )
    assert len(res.picks) == 40, f"expected 40 semiannual periods, got {len(res.picks)}"

    # 4. Runner accounting (with synthetic CASH=1.0, as the runner adds):
    # runner-style equity must be >= standalone equity at every date
    # (standalone deducts 0.1% trade costs; the runner does not), and
    # the final gap must be a plausible cost drag, not a break.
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

    # 5. Weight invariants (1e-9 tolerance: drift arithmetic leaves
    # all-cash rows at 1.0000000000000016 on some days — pure float
    # rounding, diagnosed 2026-10-24, not a weight bug)
    rowsum = B.sum(axis=1)
    assert float((rowsum - 1.0).abs().max()) < 1e-9, (
        f"weights do not sum to 1: max dev {float((rowsum - 1.0).abs().max())}"
    )
    assert float(B.min().min()) >= -1e-9 and float(B.max().max()) <= 1.0 + 1e-9, (
        f"weights outside [0, 1]: min {float(B.min().min())} max {float(B.max().max())}"
    )
    print("weight invariants OK (1e-9 tolerance for drift rounding)")

    # 6. `_tbill` twin (Nov 20, 2026): same 40 periods, cash earns the
    # T-bill rate, so its CAGR must EXCEED the paper mode's on the same
    # window; runner accounting uses X's CASH (TBILL relatives) with
    # the same cost-drag direction check.
    algo2 = QuanterLabROC.from_registry("qlab_timed_tbill")
    res2 = algo2.run()
    eq_t = res2.equity.dropna()
    assert len(res2.picks) == 40, f"tbill twin: expected 40 periods, got {len(res2.picks)}"
    cagr2, sharpe2, maxdd2 = _stats(eq_t)
    assert cagr2 > cagr, f"tbill twin CAGR {cagr2:.2%} not above paper mode {cagr:.2%}"
    assert 0.02 < cagr2 < 0.25, f"tbill twin CAGR out of sane range: {cagr2:.2%}"
    assert -0.60 < maxdd2 < -0.10, f"tbill twin MaxDD out of sane range: {maxdd2:.2%}"
    print(
        f"qlab_timed_tbill run OK: CAGR={cagr2:.2%} Sharpe={sharpe2:.2f} "
        f"MaxDD={maxdd2:.2%} (paper mode {cagr:.2%}, delta {cagr2 - cagr:+.2%})"
    )
    B2, X2 = res2.B, res2.X
    assert "CASH" in X2.columns, "tbill twin X must carry CASH (TBILL relatives)"
    Xf2 = X2.reindex(B2.index)
    port2 = (B2.shift(1) * (Xf2 - 1)).sum(axis=1).dropna()
    eq2b = (1 + port2).cumprod()
    eq2b = eq2b / eq2b.iloc[0]
    eqa2 = eq_t / eq_t.iloc[0]
    common2 = eqa2.index.intersection(eq2b.index)
    assert float((eq2b.loc[common2] - eqa2.loc[common2]).min()) >= -1e-9, (
        "tbill twin: runner-style equity below standalone equity"
    )
    gap2 = float(eq2b.loc[common2].iloc[-1] / eqa2.loc[common2].iloc[-1] - 1.0)
    assert 0.0 <= gap2 < 2.0, f"tbill twin implausible cost-drag gap: {gap2:.2%}"
    print(f"tbill twin runner accounting OK (final gap {gap2:.2%})")

    print("ALL QUANTERLAB_ROCMOM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
