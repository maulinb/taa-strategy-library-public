import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pandas as pd
import pytest
from strategy_haa_gated_triplet import HAAGatedTriplet


def _panel(n=60):
    dates = pd.date_range("2018-01-31", periods=n, freq="ME")
    rng = np.random.default_rng(7)
    cols = ["BIL", "EEM", "GLDM", "IEF", "IEFA", "IWM", "PDBC", "QQQ",
            "SPY", "TIP", "TLT", "VNQ"]
    # Smooth positive prices with distinct returns/correlations.
    rets = rng.normal(0.006, 0.025, (n, len(cols)))
    p = pd.DataFrame(100 * np.cumprod(1 + rets, axis=0), index=dates, columns=cols)
    return p


def test_registry_constructs():
    a = HAAGatedTriplet.from_registry()
    assert a.canary == "TIP" and a.config["group_n"] == 3


def test_monthly_weights_are_valid():
    p = _panel()
    a = HAAGatedTriplet.from_registry()
    w = a._compute_monthly_weights(p)
    active = w.notna().any(axis=1)
    assert active.any()
    sums = w.loc[active].fillna(0).sum(axis=1)
    assert np.allclose(sums, 1.0)
    assert set(w.columns) == set(a.investable)



def test_future_prices_do_not_change_prior_decisions():
    p = _panel()
    algo = HAAGatedTriplet.from_registry()
    baseline = algo._compute_monthly_weights(p)
    cutoff = p.index[42]
    changed = p.copy()
    changed.loc[changed.index > cutoff] *= np.linspace(
        0.2, 4.0, (changed.index > cutoff).sum()
    )[:, None]
    revised = algo._compute_monthly_weights(changed)
    pd.testing.assert_frame_equal(
        baseline.loc[:cutoff], revised.loc[:cutoff], check_freq=False
    )


def test_score_does_not_fill_missing_months():
    from strategy_haa_gated_triplet import HAAGatedTriplet

    prices = pd.Series(
        [100.0, 102.0, np.nan, 108.0, 110.0],
        index=pd.date_range("2020-01-31", periods=5, freq="ME"),
    )
    score = HAAGatedTriplet._score(prices, [1])
    assert np.isnan(score.iloc[2])
    assert np.isnan(score.iloc[3])


def test_risk_off_uses_best_defensive():
    p = _panel()
    # Force TIP negative across all horizons; make IEF outperform BIL.
    p["TIP"] = np.linspace(150, 80, len(p))
    p["IEF"] = np.linspace(80, 130, len(p))
    p["BIL"] = np.linspace(100, 102, len(p))
    a = HAAGatedTriplet.from_registry()
    w = a._compute_monthly_weights(p)
    last = w.iloc[-1].dropna()
    assert len(last) == 1 and last.index[0] == "IEF"


def test_run_uses_month_end_decision_for_following_period_once():
    p = _panel(n=72)
    algo = HAAGatedTriplet.from_registry()
    result = algo.run_daily_direct(p)
    assert result.B.index.equals(result.X.index)
    assert np.allclose(result.B.sum(axis=1), 1.0)
    # Convention A: the decision stored at t earns the return in t+1.
    # AlgoResult itself applies the one-period shift; the strategy must not.
    expected_next = 1.0 + ((result.X.iloc[1] - 1.0) * result.B.iloc[0]).sum()
    assert result.r.iloc[1] == pytest.approx(expected_next)



def test_daily_returns_do_not_forward_fill_missing_prices():
    p = _panel(n=72)
    missing_date = p.index[-2]
    p.loc[missing_date, "SPY"] = np.nan
    result = HAAGatedTriplet.from_registry().run_daily_direct(p)
    # A missing close and the first close after it cannot form a valid
    # one-period return; the adapter represents both as neutral, not stale.
    assert result.X.loc[missing_date, "SPY"] == pytest.approx(1.0)
    assert result.X.iloc[-1]["SPY"] == pytest.approx(1.0)


def test_risk_on_falls_back_to_bil_when_fewer_than_three_beat_cash():
    p = _panel(n=72)
    t = np.arange(len(p), dtype=float)
    p["TIP"] = 100.0 * (1.012 ** t)
    p["BIL"] = 100.0 * (1.002 ** t)
    for asset in ["SPY", "QQQ", "IWM", "VNQ", "IEF", "TLT",
                  "IEFA", "EEM", "PDBC", "GLDM"]:
        p[asset] = 100.0 * (1.001 ** t)
    w = HAAGatedTriplet.from_registry()._compute_monthly_weights(p)
    selected = w.iloc[-1].dropna()
    assert selected.to_dict() == {"BIL": 1.0}


def test_risk_on_selects_three_equal_weight_assets():
    p = _panel(n=72)
    t = np.arange(len(p), dtype=float)
    p["TIP"] = 100.0 * (1.012 ** t)
    p["BIL"] = 100.0 * (1.001 ** t)
    for j, asset in enumerate(["SPY", "QQQ", "IWM", "VNQ", "IEF",
                               "TLT", "IEFA", "EEM", "PDBC", "GLDM"]):
        p[asset] = 100.0 * (1.014 ** t) * (
            1.0 + 0.003 * np.sin(t * (0.17 + 0.013 * j) + j)
        )
    w = HAAGatedTriplet.from_registry()._compute_monthly_weights(p)
    selected = w.iloc[-1].dropna()
    assert len(selected) == 3
    assert np.allclose(selected.to_numpy(), 1.0 / 3.0)


if __name__ == "__main__":
    test_registry_constructs()
    test_monthly_weights_are_valid()
    test_future_prices_do_not_change_prior_decisions()
    test_score_does_not_fill_missing_months()
    test_risk_off_uses_best_defensive()
    test_run_uses_month_end_decision_for_following_period_once()
    test_risk_on_falls_back_to_bil_when_fewer_than_three_beat_cash()
    test_risk_on_selects_three_equal_weight_assets()
    print("HAA-Gated Triplet tests passed")
