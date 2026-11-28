"""Tests for sandbox_strategy_carvertrend.py.

Verifies: registry shape; the pinned published constants (EWMAC
scalar ladder from book table 49, ch. 15 instrument/forecast
weights, FDM, vol target, IDM); forecast calibration of the
continuous modes (mean |combined F| near Carver's target of 10,
cap binding infrequently); the starter system's structural
invariant (positions never flip sign without passing through flat —
exits are stop-only and re-entry needs a flat day); and that each
mode's equity reproduces the build report's grades on
2012-03-14 -> 2026-11-19 within tolerance.
"""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import sandbox_strategy_carvertrend as C  # noqa: E402

# grades from hidden_files/carver_build_2026-11-24.md (gross, 0 bps)
EXPECTED = {
    "carver_simple": (8.95, 0.65, -33.15),
    "carver_ewmac_multi": (7.03, 0.45, -45.30),
    "carver_ch15_trend": (14.30, 0.68, -38.25),
}


def _grade(mode: str):
    eq = C.CarverTrend.from_registry(mode).run().equity
    yrs = len(eq) / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) * 100
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0))
    maxdd = float((eq / eq.cummax() - 1.0).min()) * 100
    return cagr, sharpe, maxdd


def test_registry_modes():
    assert set(C.CARVER_MODE_REGISTRY) == set(EXPECTED)
    assert C.MODE_REGISTRY is C.CARVER_MODE_REGISTRY
    for cfg in C.CARVER_MODE_REGISTRY.values():
        assert cfg["label"]


def test_published_constants():
    # Book table 49 scalar ladder (futures_chapter15 config verbatim).
    assert [(lf, ls, sc) for lf, ls, sc in C.EWMAC_RULES] == [
        (2, 8, 10.6),
        (4, 16, 7.5),
        (8, 32, 5.3),
        (16, 64, 3.75),
        (32, 128, 2.65),
        (64, 256, 1.87),
    ]
    # Ch. 15 instrument weights, renormalised after dropping MXP.
    raw = {"SHY": 0.117, "IEF": 0.117, "IEV": 0.20, "VIXY": 0.098, "CORN": 0.233}
    for tkr, w in raw.items():
        assert C.INSTRUMENT_WEIGHTS[tkr] == pytest.approx(w / 0.765, abs=1e-9)
    assert sum(C.INSTRUMENT_WEIGHTS.values()) == pytest.approx(1.0)
    # Ch. 15 EWMAC forecast weights renormalised (carry excluded, D2).
    assert C.CH15_EWMAC_WEIGHTS == {"ewmac16_64": 0.42, "ewmac32_128": 0.16, "ewmac64_256": 0.42}
    assert C.CH15_FDM == 1.31
    assert C.VOL_TARGET == 0.20
    assert C.IDM == 1.89
    assert C.FORECAST_CAP == 20.0


def test_warmup_no_positions():
    res = C.CarverTrend.from_registry("carver_ewmac_multi").run()
    assert res.B.iloc[: C.WARMUP_SESSIONS].abs().sum().sum() == 0.0
    assert str(res.equity.index[0].date()) == "2012-03-14"


def test_multi_forecast_calibration():
    res = C.CarverTrend.from_registry("carver_ewmac_multi").run()
    f = res.forecasts.iloc[C.WARMUP_SESSIONS :]
    mean_abs = float(f.abs().mean().mean())
    assert 7.0 <= mean_abs <= 11.0  # Carver's calibration target is 10
    cap_share = float((f.abs() >= C.FORECAST_CAP - 1e-9).mean().mean())
    assert cap_share < 0.10


def test_starter_never_flips_without_flat():
    res = C.CarverTrend.from_registry("carver_simple").run()
    for tkr in C.UNIVERSE:
        s = np.sign(res.B[tkr])
        direct = ((s != 0) & (s.shift(1) != 0) & (s != s.shift(1))).sum()
        assert int(direct) == 0
    assert int(res.trades.sum()) > 50  # the stop machinery actually trades


@pytest.mark.parametrize("mode", list(EXPECTED))
def test_mode_reproduces_report_grade(mode):
    cagr, sharpe, maxdd = _grade(mode)
    e_cagr, e_sharpe, e_maxdd = EXPECTED[mode]
    assert cagr == pytest.approx(e_cagr, abs=0.4)
    assert sharpe == pytest.approx(e_sharpe, abs=0.04)
    assert maxdd == pytest.approx(e_maxdd, abs=0.4)
