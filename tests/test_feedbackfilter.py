#!/usr/bin/env python3
"""CI test for strategy_feedbackfilter.py (DelphiAlpha 2026-10-13,
"How Market Feedback Loops Affect Alpha" — weekly feedback-loop
filter on multi-lookback momentum; labeled reconstruction,
PARTIAL-positive).

Validates:
  - Both modes construct via from_registry(), with .copy() semantics
    (mutating an instance never leaks into the registry)
  - DATA_SOURCES declared; SELF_LOADING set (declare-then-use
    compliance); the OHLCV cache resolves via ensure_cache (already
    registered — no new registrations)
  - End-to-end runs: B/X/equity shapes and window, weight invariants
    (every row gross 1.0 / net 0.0, each side 0.5), rebalances only
    on Fridays, filter selectivity (rate ~8.6%)
  - Headline results sane vs the validated 2026-10-23 numbers
    (loose bounds — exact values drift as data updates), including
    the paper's RELATIVE claim: filtered beats base on CAGR, Sharpe
    and MaxDD (absolute levels are low on 2016-2026 — labeled,
    expected; see the file docstring and the 2026-10-23 second-look
    audit)
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the equity
    (B is decision-date aligned, no inner shift)
  - Determinism

Run: python3 tests/test_feedbackfilter.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_feedbackfilter as ff  # noqa: E402
from strategy_feedbackfilter import FeedbackFilter  # noqa: E402

MODES = {"feedbackfilter_base", "feedbackfilter_filtered"}

# Validated root run 2026-10-23 (standalone convention of the file's
# __main__ block; 2016-01-08 -> 2026-10-09, n=2705):
#   feedbackfilter_base:     CAGR 1.72%  Sharpe 0.20  MaxDD -27.62%
#   feedbackfilter_filtered: CAGR 3.34%  Sharpe 0.34  MaxDD -24.12%
#     (filter rate 8.6%)
# Sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "feedbackfilter_base": (0.005, 0.030, 0.05, 0.35, -0.35, -0.20),
    "feedbackfilter_filtered": (0.020, 0.050, 0.20, 0.48, -0.32, -0.17),
}


def _stats(eq: pd.Series):
    """The standalone stats convention of strategy_feedbackfilter's
    __main__ block (CAGR by 252-day years; Sharpe mean/std x sqrt(252),
    pandas sample std)."""
    n = len(eq)
    cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(ff, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert ff.MODE_REGISTRY is ff.FEEDBACK_MODE_REGISTRY
    modes = list(ff.MODE_REGISTRY.keys())
    assert set(modes) == MODES, f"unexpected modes: {modes}"
    for mode in modes:
        cfg = ff.MODE_REGISTRY[mode]
        assert cfg["tickers"] == {"universe_panel": "sp500_ohlcv.parquet"}, f"{mode}: tickers {cfg['tickers']}"
        algo = FeedbackFilter.from_registry(mode)
        assert algo.mode == mode
        assert algo.filtered is cfg["filtered"]
        # from_registry must copy, never alias the registry (S2.6)
        assert algo.config is not cfg
        assert algo.tickers is not cfg["tickers"]
        algo.tickers["universe_panel"] = "XXX"
        assert cfg["tickers"]["universe_panel"] == "sp500_ohlcv.parquet", "registry mutated via instance!"
        print(f"{mode}: constructed OK (filtered={cfg['filtered']})")
    assert FeedbackFilter.from_registry("feedbackfilter_base").filtered is False
    assert FeedbackFilter.from_registry("feedbackfilter_filtered").filtered is True
    try:
        FeedbackFilter.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance + cache (already registered)
    assert hasattr(ff, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert ff.DATA_SOURCES["parquet"] == ["sp500_ohlcv.parquet"]
    assert getattr(FeedbackFilter, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads sp500_ohlcv.parquet)"
    )
    from data.ensure_cache import ensure_cache

    p = ensure_cache("sp500_ohlcv.parquet")
    assert p is not None and os.path.exists(p), "cache missing: sp500_ohlcv"
    closes, highs, lows, vols = ff._load_data()
    assert closes.shape[1] == 786, f"panel columns: {closes.shape[1]}"
    assert str(closes.index.dtype) == "datetime64[ns]"
    assert closes.index[0] == pd.Timestamp("2015-01-02")
    assert closes.index.equals(highs.index) and closes.index.equals(lows.index)
    print("data cache: sp500_ohlcv.parquet present (786 tickers, ns index)")

    # 3. End-to-end runs + invariants + sane bounds
    results = {}
    algos = {}
    for mode in modes:
        algo = FeedbackFilter.from_registry(mode)
        res = algo.run()
        results[mode] = res
        algos[mode] = algo
        eq = res.equity
        assert len(eq) == 2705, f"{mode}: equity length {len(eq)}"
        assert eq.index[0] == pd.Timestamp("2016-01-08"), f"{mode}: equity starts {eq.index[0]} (warmup leak / shift?)"
        assert eq.index[-1] == pd.Timestamp("2026-10-09")
        assert np.isfinite(eq).all() and (eq > 0).all()
        assert res.B.shape == res.X.shape == (2705, 786)
        assert res.B.index.equals(eq.index) and res.X.index.equals(eq.index)
        assert not res.B.columns.duplicated().any()

        # Weight invariants: fully invested L/S every day — gross 1.0,
        # net 0.0, each side exactly 0.5 (filtered mode renormalizes,
        # deviation (g)).
        gross = res.B.abs().sum(axis=1)
        net = res.B.sum(axis=1)
        assert np.allclose(gross, 1.0), f"{mode}: daily gross != 1.0"
        assert np.allclose(net, 0.0), f"{mode}: daily net != 0.0"
        long_side = res.B.clip(lower=0).sum(axis=1)
        short_side = res.B.clip(upper=0).sum(axis=1)
        assert np.allclose(long_side, 0.5), f"{mode}: long side != +0.5"
        assert np.allclose(short_side, -0.5), f"{mode}: short side != -0.5"

        # Rebalances happen on Fridays only.
        chg = res.B.diff().abs().sum(axis=1)
        chg_dates = chg.index[chg > 1e-12][1:]  # skip the first (entry) row
        assert len(chg_dates) > 500, f"{mode}: only {len(chg_dates)} rebalances"
        assert all(d.dayofweek == 4 for d in chg_dates), f"{mode}: a rebalance lands off-Friday"

        c, s, d = _stats(eq)
        print(f"{mode}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%} (n={len(eq)}, filter_rate={algo._filter_rate:.1%})")
        lo = BOUNDS[mode]
        assert lo[0] < c < lo[1] and lo[2] < s < lo[3] and lo[4] < d < lo[5], f"{mode} outside sane bounds: {(c, s, d)}"

    # 4. Filter behavior: off in base, selective in filtered, and the
    # two books actually differ.
    assert algos["feedbackfilter_base"]._filter_rate == 0.0
    fr = algos["feedbackfilter_filtered"]._filter_rate
    assert 0.05 < fr < 0.12, f"filter rate {fr:.1%} outside 5-12%"
    assert not np.allclose(results["feedbackfilter_base"].B.values, results["feedbackfilter_filtered"].B.values), (
        "filter never changed the book"
    )

    # 5. The paper's RELATIVE claim on this panel: the filtered book
    # beats its own control on all three headline stats (levels are
    # low — labeled and expected; the delta is the test, not the level).
    cb, sb, db = _stats(results["feedbackfilter_base"].equity)
    cf, sf_, df = _stats(results["feedbackfilter_filtered"].equity)
    assert cf > cb and sf_ > sb and df > db, f"relative claim failed: base {(cb, sb, db)} vs filtered {(cf, sf_, df)}"
    print(
        f"relative claim: filtered beats base on CAGR ({cf:.2%} > {cb:.2%}), "
        f"Sharpe ({sf_:.2f} > {sb:.2f}) and MaxDD ({df:.2%} > {db:.2%})"
    )

    # 6. Runner accounting: B is decision-date aligned (no inner
    # shift) — (B.shift(1) * (X - 1)) must reproduce each equity.
    for mode, res in results.items():
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        eq_r = (1.0 + pr.fillna(0.0)).cumprod()
        rel = float((eq_r - res.equity).abs().max() / res.equity.max())
        assert rel < 1e-9, f"{mode}: runner accounting mismatch {rel}"
    print("runner accounting: (B.shift(1) * (X - 1)) reproduces equity for all modes")

    # 7. Determinism (headline mode)
    again = FeedbackFilter.from_registry("feedbackfilter_filtered").run()
    assert np.allclose(again.equity.values, results["feedbackfilter_filtered"].equity.values)
    assert np.allclose(again.B.values, results["feedbackfilter_filtered"].B.values)
    print("determinism: headline mode reproduces exactly")

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
