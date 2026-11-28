#!/usr/bin/env python3
"""CI test for strategy_momentum2.py (AlgoEdge "Momentum 2.0",
Murtazin 2026 — residual industry momentum + vol scaling, VALIDATED).

Validates:
  - All four modes exist (mom2_classic / mom2_resid /
    mom2_volscale / mom2) and construct via from_registry(),
    with .copy() semantics (mutating an instance's config
    never leaks into the registry)
  - DATA_SOURCES declared and SELF_LOADING set
    (declare-then-use compliance); both French panels resolve
    via ensure_cache (french_49_industry_vw_monthly.parquet —
    never the 48 panel — and french_ff5_monthly.parquet)
  - The D1 formation convention is the validated shift(1)
    (rolling(11).sum().shift(1)), not the article's printed
    shift(2)
  - Headline mode runs end-to-end and reproduces the article
    window validation numbers (Aug 1968-Aug 2026, after 0.1%
    costs): mom2 ann 9.91% / Sharpe 0.73 / MaxDD -23.97%
    (bounds allow small French data-vintage drift)
  - Runner accounting: the synthetic single-column B/X
    (B = 1.0 on "MOMENTUM2", X = 1 + net monthly return with a
    leading flat row) reproduces the standalone net returns
    exactly
  - Weight invariants on the REAL decision weights: held
    books are dollar-neutral (net 0), gross 2.0, exactly
    10 longs / 10 shorts at +0.1 / -0.1

Run: python3 tests/test_momentum2.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

import strategy_momentum2 as m2  # noqa: E402
from strategy_momentum2 import Momentum2Algo  # noqa: E402

MODES = {"mom2_classic", "mom2_resid", "mom2_volscale", "mom2"}
START, END = "1968-08-01", "2026-08-01"


def main():
    # 1. Registry: exactly the four validated modes.
    assert hasattr(m2, "MOMENTUM2_MODE_REGISTRY"), "MOMENTUM2_MODE_REGISTRY missing"
    assert m2.MODE_REGISTRY is m2.MOMENTUM2_MODE_REGISTRY, "MODE_REGISTRY must alias MOMENTUM2_MODE_REGISTRY"
    assert set(m2.MOMENTUM2_MODE_REGISTRY.keys()) == MODES, (
        f"unexpected modes: {sorted(m2.MOMENTUM2_MODE_REGISTRY.keys())}"
    )
    for mode in sorted(MODES):
        algo = Momentum2Algo.from_registry(mode)
        assert algo.mode == mode
        assert algo.config["tickers"]["universe"] == "french49", f"{mode}: universe role must be french49"
        algo.config["tickers"]["_probe"] = "X"
        assert "_probe" not in m2.MOMENTUM2_MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak"
        print(f"{mode}: constructed OK")
    try:
        Momentum2Algo.from_registry("mom2_48panel")
        raise AssertionError("from_registry('mom2_48panel') must raise")
    except ValueError:
        print("unknown mode correctly rejected")

    # 2. Declare-then-use compliance + the D1 formation guard.
    assert hasattr(m2, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "french_49_industry_vw_monthly.parquet" in m2.DATA_SOURCES["parquet"], (
        f"unexpected DATA_SOURCES: {m2.DATA_SOURCES}"
    )
    assert "french_ff5_monthly.parquet" in m2.DATA_SOURCES["parquet"], f"unexpected DATA_SOURCES: {m2.DATA_SOURCES}"
    assert not any("48_industry" in p for p in m2.DATA_SOURCES["parquet"]), "must never load the 48 panel (D2)"
    assert getattr(Momentum2Algo, "SELF_LOADING", False) is True, "SELF_LOADING must be True"
    import inspect

    code = inspect.getsource(m2._scores)  # code only — the docstring discusses shift(2) at length (D1)
    assert "rolling(FORM_LOOKBACK).sum().shift(1)" in code, "D1: formation must be rolling(11).sum().shift(1)"
    assert ".shift(2)" not in code, "D1: the article's printed shift(2) must not reappear in code"
    print("declare-then-use + D1 formation guard OK")

    # 3. Headline mode end-to-end; article-window numbers reproduced.
    res = Momentum2Algo.from_registry("mom2").run()
    st = m2._stats(res.returns.loc[START:END])
    assert st["n"] == 697, f"article window must cover 697 months, got {st['n']}"
    assert abs(st["ann"] - 9.91) < 0.6, f"mom2 ann must reproduce 9.91%, got {st['ann']:.2f}%"
    assert abs(st["sharpe"] - 0.73) < 0.05, f"mom2 Sharpe must reproduce 0.73, got {st['sharpe']:.2f}"
    assert abs(st["maxdd"] - (-23.97)) < 1.5, f"mom2 MaxDD must reproduce -23.97%, got {st['maxdd']:.2f}%"
    print(f"mom2 article window OK: ann={st['ann']:.2f}% Sharpe={st['sharpe']:.2f} MaxDD={st['maxdd']:.2f}%")

    # Control mode: classic must stay the weak baseline (fixes-vs-control).
    resc = Momentum2Algo.from_registry("mom2_classic").run()
    stc = m2._stats(resc.returns.loc[START:END])
    assert abs(stc["ann"] - 7.05) < 0.6, f"classic ann must reproduce 7.05%, got {stc['ann']:.2f}%"
    assert abs(stc["maxdd"] - (-56.15)) < 2.0, f"classic MaxDD must reproduce -56.15%, got {stc['maxdd']:.2f}%"
    assert st["sharpe"] > stc["sharpe"] + 0.2, "mom2 must beat classic Sharpe by >0.2 (the article's claim)"
    print(f"mom2_classic control OK: ann={stc['ann']:.2f}% Sharpe={stc['sharpe']:.2f} MaxDD={stc['maxdd']:.2f}%")

    # 4. Runner accounting: synthetic (B.shift(1) * (X - 1)) reproduces
    # the standalone net returns exactly (the leading flat row rebuilds
    # to 0.0 and is not part of res.returns).
    B, X = res.B, res.X
    assert list(B.columns) == ["MOMENTUM2"] and list(X.columns) == ["MOMENTUM2"], (
        f"synthetic B/X must be single-column MOMENTUM2, got {list(B.columns)} / {list(X.columns)}"
    )
    assert float((B - 1.0).abs().max().max()) == 0.0, "synthetic B must be constant 1.0"
    rebuilt = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    assert rebuilt.iloc[0] == 0.0, "leading flat row must rebuild to 0.0"
    rebuilt = rebuilt.loc[res.returns.index]
    diff = float((rebuilt - res.returns).abs().max())
    assert diff < 1e-9, f"runner accounting diverges from standalone: {diff:.3e}"
    print(f"runner accounting OK (max diff {diff:.3e})")

    # 5. Weight invariants on the REAL decision weights: after warmup
    # every decision row is dollar-neutral (net 0), gross 2.0, exactly
    # 10 longs at +0.1 and 10 shorts at -0.1.
    W = res.weights
    held = W[W.abs().sum(axis=1) > 0]
    assert len(held) > 700, f"expected >700 non-empty decision rows, got {len(held)}"
    net = held.sum(axis=1)
    assert float(net.abs().max()) < 1e-9, f"decision rows must be dollar-neutral: max |net| {float(net.abs().max())}"
    gross = held.abs().sum(axis=1)
    assert float((gross - 2.0).abs().max()) < 1e-9, "decision rows must have gross 2.0 ($1/$1)"
    n_long = (held > 0).sum(axis=1)
    n_short = (held < 0).sum(axis=1)
    assert int(n_long.min()) == 10 and int(n_long.max()) == 10, "exactly 10 longs per decision row"
    assert int(n_short.min()) == 10 and int(n_short.max()) == 10, "exactly 10 shorts per decision row"
    vals = np.unique(np.round(held.values, 9))
    assert set(vals.tolist()) <= {-0.1, 0.0, 0.1}, f"leg weights must be -0.1/0/+0.1, got {vals}"
    print(f"weight invariants OK ({len(held)} decision rows, net 0, gross 2.0, 10/10 legs)")

    print("ALL MOMENTUM2 TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
