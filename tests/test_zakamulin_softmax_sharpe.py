import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_softmax_sharpe import (
    annualized_rolling_sharpe, apply_decision_weights_next_month,
    build_decision_weights, softmax_sharpe_weights,
)


def test_equal_sharpes_preserve_prior():
    sr = pd.Series({"A": .5, "B": .5, "C": .5})
    prior = pd.Series({"A": .2, "B": .3, "C": .5})
    np.testing.assert_allclose(softmax_sharpe_weights(sr, 25, prior), prior)


def test_equal_prior_softmax_formula():
    sr = pd.Series({"A": 0., "B": .1})
    got = softmax_sharpe_weights(sr, 25)
    assert np.isclose(got["B"], np.exp(2.5) / (1 + np.exp(2.5)))
    assert np.isclose(got.sum(), 1.0) and (got > 0).all()


def test_large_scores_are_stable():
    got = softmax_sharpe_weights(pd.Series({"A": 100., "B": 101., "C": 99.}), 100)
    assert np.isfinite(got).all() and np.isclose(got.sum(), 1.0)
    assert got["B"] > got["A"] > got["C"]


@pytest.mark.parametrize("theta", [0., -1., np.inf, np.nan])
def test_invalid_theta_rejected(theta):
    with pytest.raises(ValueError):
        softmax_sharpe_weights(pd.Series({"A": .1, "B": .2}), theta)


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError):
        softmax_sharpe_weights(pd.Series({"A": .1, "B": np.nan}))
    with pytest.raises(ValueError):
        softmax_sharpe_weights(pd.Series({"A": .1, "B": .2}),
                               prior_weights=pd.Series({"A": 1., "B": 0.}))


def test_rolling_sharpe_requires_full_window_and_annualizes():
    idx = pd.date_range("2000-01-31", periods=4, freq="ME")
    r = pd.DataFrame({"A": [.01, .02, .03, .04]}, index=idx)
    got = annualized_rolling_sharpe(r, window=3)
    assert got.iloc[:2].isna().all().all()
    expected = r.A.iloc[:3].mean() / r.A.iloc[:3].std(ddof=1) * np.sqrt(12)
    assert np.isclose(got.iloc[2].A, expected)


def test_decision_weights_are_simplex_after_120_observations():
    idx = pd.date_range("1963-07-31", periods=125, freq="ME")
    rng = np.random.default_rng(4)
    r = pd.DataFrame(rng.normal(.005, .03, (125, 3)), index=idx, columns=list("ABC"))
    w = build_decision_weights(r, window=120)
    assert w.iloc[:119].isna().all().all()
    assert w.iloc[119:].notna().all().all()
    np.testing.assert_allclose(w.iloc[119:].sum(axis=1), 1.0)
    assert (w.iloc[119:] > 0).all().all()


def test_future_data_does_not_change_prior_decisions():
    idx = pd.date_range("1963-07-31", periods=130, freq="ME")
    rng = np.random.default_rng(10)
    r = pd.DataFrame(rng.normal(.004, .025, (130, 3)), index=idx, columns=list("ABC"))
    original = build_decision_weights(r, window=120)
    changed = r.copy()
    changed.loc[idx[125]:] = .5
    altered = build_decision_weights(changed, window=120)
    pd.testing.assert_frame_equal(original.loc[:idx[124]], altered.loc[:idx[124]])


def test_decisions_apply_to_following_month_only():
    idx = pd.date_range("2000-01-31", periods=3, freq="ME")
    w = pd.DataFrame([[1., 0.], [0., 1.], [.5, .5]], index=idx, columns=["A", "B"])
    r = pd.DataFrame([[.1, .2], [.3, .4], [.5, .6]], index=idx, columns=["A", "B"])
    got = apply_decision_weights_next_month(w, r)
    assert np.isnan(got.iloc[0])
    assert np.isclose(got.iloc[1], .3)
    assert np.isclose(got.iloc[2], .6)


def test_duplicate_calendar_months_are_rejected():
    idx = pd.to_datetime(["2000-01-31", "2000-01-30", "2000-02-29"])
    r = pd.DataFrame({"A": [0.01, 0.02, 0.03]}, index=idx)
    with pytest.raises(ValueError, match="one row per calendar month"):
        annualized_rolling_sharpe(r, window=2)
    with pytest.raises(ValueError, match="one row per calendar month"):
        build_decision_weights(r, window=2)


def test_duplicate_asset_columns_are_rejected():
    idx = pd.date_range("2000-01-31", periods=3, freq="ME")
    r = pd.DataFrame([[0.01, 0.02], [0.02, 0.01], [0.03, 0.04]], index=idx, columns=["A", "A"])
    with pytest.raises(ValueError, match="unique asset columns"):
        build_decision_weights(r, window=2)


def test_missing_asset_window_does_not_get_imputed():
    idx = pd.date_range("2000-01-31", periods=4, freq="ME")
    r = pd.DataFrame({"A": [.01, .02, .03, .04], "B": [.02, np.nan, .01, .03]}, index=idx)
    assert build_decision_weights(r, window=3).isna().all().all()

def test_nonuniform_prior_enters_softmax_as_kl_reference_distribution():
    sr = pd.Series({"A": 0.10, "B": 0.20, "C": -0.05})
    prior = pd.Series({"A": 0.60, "B": 0.30, "C": 0.10})
    theta = 25.0
    got = softmax_sharpe_weights(sr, theta, prior)
    expected_logits = np.log(prior) + theta * sr
    expected = np.exp(expected_logits - expected_logits.max())
    expected /= expected.sum()
    np.testing.assert_allclose(got.loc[prior.index], expected, rtol=1e-12, atol=1e-12)
    # Pairwise odds expose the prior-times-exponential structure directly.
    assert np.isclose(
        got["B"] / got["A"],
        (prior["B"] / prior["A"]) * np.exp(theta * (sr["B"] - sr["A"])),
    )

