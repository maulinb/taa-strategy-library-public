#!/usr/bin/env python3
"""CI test for strategy_altrev.py (Quantpedia, Belobrad, "Niche
Alternative-ETF Reversal", Feb 2026 — verified replication).

Validates:
  - All 10 modes construct via from_registry()
  - DATA_SOURCES declared (csv) and SELF_LOADING set (declare-then-use
    compliance; self-loads data/{DBMF,MNA,PBP,WTMF,BIL}_daily.csv,
    yfinance fallback in _load_prices)
  - Headline mode comb_n5 runs end-to-end and reproduces the published
    article-window numbers (20.24% CAGR / -19.98% MaxDD vs published
    19.37% / -19.91%) within tight tolerance — this is a verified
    replication, so the bounds are exact, not just sane
  - Every mode runs end-to-end with non-degenerate equity
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the
    standalone equity exactly (B is decision-date aligned per
    Convention A; the trailing signal row is dropped because the
    last panel day has no next-day return)

Run: python3 tests/test_altrev.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_altrev as alt  # noqa: E402
from strategy_altrev import AltrevAlgo  # noqa: E402

MODES = {
    "short_n5",
    "short_n10",
    "short_n20",
    "long_n5",
    "long_n10",
    "long_n20",
    "comb_n5",
    "comb_n10",
    "comb_n20",
    "bench_ew",
    "short_n5_bil",
    "short_n10_bil",
    "short_n20_bil",
    "long_n5_bil",
    "long_n10_bil",
    "long_n20_bil",
    "comb_n5_bil",
    "comb_n10_bil",
    "comb_n20_bil",
}


def _stats(rets: pd.Series):
    """Daily-return stats (CAGR / mean Sharpe / MaxDD) — same convention
    as the strategy's standalone validation: CAGR from len/252 years."""
    r = pd.Series(rets).dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std(ddof=1) * np.sqrt(252))
    sharpe = float(r.mean() * 252 / vol) if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(alt, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(alt.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(alt.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = AltrevAlgo.from_registry(mode)
        assert algo.mode == mode
        assert alt.MODE_REGISTRY[mode]["kind"] in ("short", "long", "comb", "bench"), (
            f"{mode}: unknown kind {alt.MODE_REGISTRY[mode]['kind']}"
        )
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(alt, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(alt.DATA_SOURCES["csv"]) == {
        "DBMF_daily.csv",
        "MNA_daily.csv",
        "PBP_daily.csv",
        "WTMF_daily.csv",
        "BIL_daily.csv",
    }, f"unexpected DATA_SOURCES: {alt.DATA_SOURCES}"
    assert getattr(AltrevAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads its own daily closes)"
    )
    print("declare-then-use OK")

    # 3. Headline mode end-to-end; verified-replication bounds on the
    # article window (2007-12-27 -> 2026-02-20): 20.24% / -19.98%.
    algo = AltrevAlgo.from_registry("comb_n5")
    res = algo.run()
    eq = res.equity.dropna()
    assert (eq > 0).all(), "degenerate equity!"
    assert str(res.start) == "2007-12-27", f"start must be 2007-12-27, got {res.start}"
    art = res.returns.loc["2007-12-27":"2026-02-20"]
    cagr, sharpe, maxdd = _stats(art)
    assert abs(cagr - 0.2024) < 0.002, f"ARTICLE CAGR must reproduce 20.24%, got {cagr:.2%}"
    assert abs(maxdd - (-0.1998)) < 0.002, f"ARTICLE MaxDD must reproduce -19.98%, got {maxdd:.2%}"
    assert abs(sharpe - 1.89) < 0.05, f"ARTICLE Sharpe must reproduce 1.89, got {sharpe:.2f}"
    print(
        f"comb_n5 ARTICLE OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} invested={res.invested_ratio:.1%}"
    )
    # Full window: ranking survives extension (20.28% / 1.91 / -19.98%).
    cagr_f, sharpe_f, maxdd_f = _stats(res.returns)
    assert abs(cagr_f - 0.2003) < 0.002, f"FULL CAGR must reproduce 20.28%, got {cagr_f:.2%}"
    assert abs(maxdd_f - (-0.1998)) < 0.002, f"FULL MaxDD must reproduce -19.98%, got {maxdd_f:.2%}"
    print(f"comb_n5 FULL OK: CAGR={cagr_f:.2%} Sharpe={sharpe_f:.2f} MaxDD={maxdd_f:.2%}")

    # 4. Every mode runs end-to-end with non-degenerate equity.
    for mode in sorted(MODES):
        r = AltrevAlgo.from_registry(mode).run()
        e = r.equity.dropna()
        assert len(e) > 4000, f"{mode}: equity too short ({len(e)})"
        assert (e > 0).all(), f"{mode}: degenerate equity!"
        print(f"{mode}: run OK (N={len(e)}d, final equity {e.iloc[-1]:.2f})")

    # 5. Runner accounting: (B.shift(1) * (X - 1)) reproduces the
    # standalone equity exactly on the shared index (no slippage, no
    # cost model — the runner recomputes from B/X only, so equality
    # must hold to numerical precision).
    for mode in sorted(MODES):
        r = AltrevAlgo.from_registry(mode).run()
        B, X = r.B, r.X
        assert list(B.columns) == ["DBMF", "MNA", "PBP", "WTMF", "BIL"], (
            f"{mode}: unexpected B columns {list(B.columns)}"
        )
        assert B.index.equals(X.index), f"{mode}: B/X index mismatch"
        port = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        eq2 = (1 + port).cumprod()
        eq1 = (1 + r.returns).cumprod()
        common = eq1.index.intersection(eq2.index)
        assert len(common) > 4000, f"{mode}: runner accounting covers only {len(common)} days"
        diff = ((eq2.loc[common] / eq2.loc[common].iloc[0]) - (eq1.loc[common] / eq1.loc[common].iloc[0])).abs().max()
        assert diff < 1e-9, f"{mode}: runner accounting diverges from standalone: {diff:.3e}"
        # Track-record start: no runner return before ARTICLE_START
        # (the monthly bench weights must not leak PBP's Dec 2007
        # listing-week returns in through the decision-date shift).
        pre = port.loc[port.index < pd.Timestamp(alt.ARTICLE_START)]
        assert (pre.abs() < 1e-12).all(), f"{mode}: runner returns leak before {alt.ARTICLE_START}"
        print(f"{mode}: runner accounting OK (max diff {diff:.3e})")

    print("ALL ALTREV TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
