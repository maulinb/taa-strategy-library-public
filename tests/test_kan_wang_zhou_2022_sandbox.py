import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_kan_wang_zhou_2022 import (
    apply_next_period_weights, optimal_combining_coefficient,
    risky_only_two_fund_weights, rolling_ro2f_weights,
)


def test_paper_combining_coefficient_matches_kappa2_h2():
    t, n, gamma, psi = 120, 10, 3.0, 0.25
    kappa2 = ((t-n)*(t-n-3))/(gamma*t*(t-2))
    h2 = psi/(psi+(n-1)/t)
    assert optimal_combining_coefficient(t,n,gamma,psi) == pytest.approx(kappa2*h2)


def test_zero_signal_strength_reduces_to_sample_gmv():
    mu = np.array([.01,.02,.015])
    cov = np.array([[.04,.01,.005],[.01,.05,.008],[.005,.008,.03]])
    got = risky_only_two_fund_weights(mu,cov,3.0,0.0,sample_size=30)
    v = np.linalg.solve(cov,np.ones(3)); expected=v/v.sum()
    np.testing.assert_allclose(got.to_numpy(),expected)


def test_risky_only_weights_fully_invested():
    mu=np.array([.01,.02,.015,.012])
    cov=np.array([[.04,.01,.005,.002],[.01,.05,.008,.003],
                  [.005,.008,.03,.004],[.002,.003,.004,.025]])
    w=risky_only_two_fund_weights(mu,cov,3.0,.3,sample_size=40)
    assert w.sum()==pytest.approx(1.0,abs=1e-10)
    v=np.linalg.solve(cov,np.ones(4)); wg=v/v.sum()
    assert (w-wg).sum()==pytest.approx(0.0,abs=1e-10)


@pytest.mark.parametrize("t,n",[(13,10),(20,17),(10,10)])
def test_coefficient_rejects_invalid_small_sample(t,n):
    with pytest.raises(ValueError,match="T > N"):
        optimal_combining_coefficient(t,n,3.0,.2)


def test_coefficient_rejects_invalid_inputs():
    with pytest.raises(ValueError): optimal_combining_coefficient(120,10,0,.2)
    with pytest.raises(ValueError): optimal_combining_coefficient(120,10,3,-.1)


def test_rolling_weights_are_causal():
    rng=np.random.default_rng(19)
    idx=pd.period_range("2000-01",periods=150,freq="M")
    r=pd.DataFrame(rng.normal(.005,.04,(150,4)),index=idx,columns=list("ABCD"))
    psi=pd.Series(.2,index=idx)
    w=rolling_ro2f_weights(r,psi,window=24,risk_aversion=3)
    assert w.iloc[:24].isna().all().all()
    assert np.isfinite(w.iloc[24:].to_numpy()).all()
    r2=r.copy(); r2.iloc[30:]+=5
    w2=rolling_ro2f_weights(r2,psi,window=24,risk_aversion=3)
    pd.testing.assert_frame_equal(w.iloc[:30],w2.iloc[:30])


def test_application_lags_weights_one_period():
    idx=pd.period_range("2000-01",periods=5,freq="M")
    r=pd.DataFrame({"A":[.1,.2,-.1,0,.05],"B":[0,.1,.1,-.1,.02]},index=idx)
    w=pd.DataFrame({"A":[.5]*5,"B":[.5]*5},index=idx)
    got=apply_next_period_weights(r,w)
    assert np.isnan(got.iloc[0])
    assert got.iloc[1]==pytest.approx(.15)
    assert got.iloc[2]==pytest.approx(0)
