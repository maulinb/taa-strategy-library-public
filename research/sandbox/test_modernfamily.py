"""Tests for sandbox_strategy_modernfamily.py.

Verifies: registry shape; the phase engine reproduces the six
MarketGauge glossary configurations in cycle order on a synthetic
full cycle; warmup discipline (no phase before 200 sessions, no
aggregate before >= 4 members); the member-cache-missing error names
the builder; weight-book invariants (rows sum to 1; mf_phase_spy SPY
weight equals the aggregate score); and each mode's equity
reproduces the build report's grades on the full window
(2007-05-30 -> 2026-11-19) within tolerance.
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import sandbox_strategy_modernfamily as MF  # noqa: E402

from taa_common.metrics import perf_stats  # noqa: E402

# grades from hidden_files/modernfamily_build_2026-11-24.md
EXPECTED = {
    "mf_phase_spy": (6.84, 0.69, -29.40),
    "mf_family_eq": (10.41, 0.46, -48.76),
}


def test_registry_modes():
    assert set(MF.MODERNFAMILY_MODE_REGISTRY) == set(EXPECTED)
    assert MF.MODE_REGISTRY is MF.MODERNFAMILY_MODE_REGISTRY
    for cfg in MF.MODERNFAMILY_MODE_REGISTRY.values():
        assert cfg["label"]
        assert "LABELED RECONSTRUCTION" in cfg["citation"]
    assert MF.FAMILY_TICKERS == ["IWM", "XRT", "KRE", "IYT", "IBB", "SMH"]


def test_phase_cycle_order():
    """A synthetic up -> down -> up cycle must visit the six glossary
    phases in cycle order: bullish, warning, distribution, bearish,
    recovery, accumulation (then bullish again)."""
    idx = pd.bdate_range("2000-01-03", periods=1800)
    r = np.concatenate(
        [
            np.full(600, 0.0025),  # long rise
            np.full(600, -0.0025),  # long fall
            np.full(600, 0.0025),  # long rise again
        ]
    )
    px = pd.DataFrame({t: 100.0 * np.cumprod(1.0 + r) for t in MF.FAMILY_TICKERS}, index=idx)
    ph = MF.compute_phases(px)["IWM"].dropna()
    first = {}
    for name in MF.PHASES:
        hit = ph[ph == name]
        assert len(hit) > 0, f"phase {name} never visited"
        first[name] = ph.index.get_loc(hit.index[0])
    order = ["bullish", "warning", "distribution", "bearish", "recovery", "accumulation"]
    assert [first[p] for p in order] == sorted(first[p] for p in order)


def test_warmup_and_min_members():
    idx = pd.bdate_range("2020-01-01", periods=260)
    px = pd.DataFrame({t: np.linspace(100, 130, 260) for t in MF.FAMILY_TICKERS}, index=idx)
    ph = MF.compute_phases(px)
    assert ph.iloc[:199].isna().all().all()  # no phase before 200 sessions
    assert ph.iloc[199:].notna().all().all()
    scores = MF.phase_scores(ph)
    agg = MF.aggregate_score(scores)
    assert agg.iloc[:199].isna().all()
    assert (agg.iloc[199:] == 1.0).all()  # straight-line rise = bullish everywhere
    thin = scores.copy()
    thin.iloc[:, 3:] = np.nan  # only 3 members computable
    assert MF.aggregate_score(thin).isna().all()


def test_missing_cache_error_names_builder(monkeypatch, tmp_path):
    monkeypatch.setattr(MF, "MEMBER_CACHE", str(tmp_path / "nope.csv"))
    with pytest.raises(RuntimeError, match="pull_modernfamily_members"):
        MF._load_member_cache()


@pytest.mark.parametrize("mode", list(EXPECTED))
def test_mode_grades_and_invariants(mode):
    res = MF.ModernFamily.from_registry(mode).run()
    sums = res.B.sum(axis=1)
    assert sums.iloc[0] == 0.0  # shift-in row: no position on day one
    assert np.allclose(sums.iloc[1:], 1.0, atol=1e-9)
    assert (res.B >= -1e-12).all().all()
    if mode == "mf_phase_spy":
        # B is executed (shifted) weights: B[t] must equal the score decided at t-1
        assert np.allclose(res.B["SPY"].to_numpy()[1:], res.agg_score.to_numpy()[:-1], atol=1e-9)
    st = perf_stats(res.equity)
    cagr, sharpe, maxdd = EXPECTED[mode]
    assert st["CAGR"] * 100 == pytest.approx(cagr, abs=0.15)
    assert st["Sharpe"] == pytest.approx(sharpe, abs=0.03)
    assert st["MaxDD"] * 100 == pytest.approx(maxdd, abs=0.30)
