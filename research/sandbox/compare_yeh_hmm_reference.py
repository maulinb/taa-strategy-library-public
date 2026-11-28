"""Numerically isolate the remaining Yeh HMM reference-vs-port differences.

Run from the upstream repository root after the workflow downloads its pinned
source archive, with this repository on PYTHONPATH.
"""
import numpy as np
import pandas as pd

from regime_allocation.allocation import blend_moments as ref_blend_moments
from regime_allocation.allocation import mean_variance_weights as ref_mv_weights
from regime_allocation.allocation import regime_conditional_moments as ref_regime_moments
from regime_allocation.backtest import run_backtest, walk_forward_regime_weights
from regime_allocation.features import build_monthly
from regime_allocation.hmm_regime import fit_gaussian_hmm as ref_fit_hmm
from regime_allocation.hmm_regime import forward_filter as ref_forward_filter
from regime_allocation.hmm_regime import smoothed_probs as ref_smoothed_probs
from sklearn.preprocessing import StandardScaler

from regime_models import _forward_backward, _log_gaussian
from research.sandbox.sandbox_strategy_yeh_hmm import (
    YehHMMTactical,
    _fit_and_signal,
    _monthly_inputs,
    _yeh_smoothed_probs,
)


def _shared_smoothed_probs(X, pi, transition, means, covs):
    """Recreate the shared library smoother for the numerical comparison."""
    log_emissions = _log_gaussian(X, means, covs, reg=1e-6)
    log_transition = np.log(np.maximum(transition, 1e-300))
    log_initial = np.log(np.maximum(pi, 1e-300))
    _, probabilities, _ = _forward_backward(
        log_emissions, log_transition, log_initial
    )
    return probabilities


def main():
    prices = pd.read_csv("data/prices.csv", index_col=0, parse_dates=True)
    macro = pd.read_csv("data/macro.csv", index_col=0, parse_dates=True)
    panel = prices.join(macro, how="outer").sort_index()

    ref_ret, ref_feat, ref_rf = build_monthly(prices, macro)
    port_ret, port_feat, _ = _monthly_inputs(prices, macro)
    print("MONTHLY INPUT PARITY")
    print(f"reference months={len(ref_feat)} port months={len(port_feat)}")
    print(f"return max_abs_diff={np.max(np.abs(ref_ret.to_numpy() - port_ret.to_numpy())):.12g}")
    feature_diff = float(
        np.max(np.abs(ref_feat.to_numpy() - port_feat.to_numpy()))
    )
    return_diff = float(
        np.max(np.abs(ref_ret.to_numpy() - port_ret.to_numpy()))
    )
    print(f"feature max_abs_diff={feature_diff:.12g}")
    assert feature_diff < 1e-12
    assert return_diff < 1e-12

    cfg = dict(n_states=3, init_window=36, refit_freq=12,
               method="mean_variance", risk_aversion=6.0,
               target_vol=0.10, w_cap=0.70, smooth_span=3, seed=0)
    print("\nREFIT-BY-REFIT HMM / POSTERIOR PARITY")
    fit_params = {
        "n_states": 3, "seed": 0, "cov_shrink": 0.15,
        "risk_aversion": 6.0, "w_cap": 0.70,
    }
    refit_diffs = []
    for h in range(36, len(ref_feat), 12):
        scaler = StandardScaler().fit(ref_feat.iloc[:h].to_numpy())
        z = scaler.transform(ref_feat.iloc[:h].to_numpy())
        ref_params = ref_fit_hmm(z, n_states=3, seed=0)
        port_mu, port_cov, port_p, port_hmm, _, _, _ = _fit_and_signal(
            port_feat.iloc[:h], port_ret.iloc[:h].to_numpy(), fit_params
        )
        ref_p = ref_forward_filter(z, ref_params)[-1]
        ref_sm = ref_smoothed_probs(z, ref_params)
        port_sm = _yeh_smoothed_probs(
            z, port_hmm["pi"], port_hmm["A"],
            port_hmm["means"], port_hmm["covs"],
        )
        shared_sm = _shared_smoothed_probs(
            z, port_hmm["pi"], port_hmm["A"],
            port_hmm["means"], port_hmm["covs"],
        )
        ref_reg_mu, ref_reg_cov = ref_regime_moments(
            ref_ret.iloc[:h].to_numpy(), ref_sm, 3
        )
        ref_blend_mu, ref_blend_cov = ref_blend_moments(
            ref_reg_mu, ref_reg_cov, ref_p
        )
        ref_w = ref_mv_weights(ref_blend_mu, ref_blend_cov, 6.0, 0.70)
        port_w_fit = ref_mv_weights(port_mu, port_cov, 6.0, 0.70)
        pdiff = max(
            np.max(np.abs(ref_params["startprob"] - port_hmm["pi"])),
            np.max(np.abs(ref_params["transmat"] - port_hmm["A"])),
            np.max(np.abs(ref_params["means"] - port_hmm["means"])),
            np.max(np.abs(ref_params["covars"] - port_hmm["covs"])),
        )
        wdiff = float(np.max(np.abs(ref_w - port_w_fit)))
        refit_diffs.append((
            h, pdiff, float(np.max(np.abs(ref_p - port_p))),
            float(np.max(np.abs(ref_sm - port_sm))),
            float(np.max(np.abs(ref_sm - shared_sm))), wdiff
        ))
    for row in refit_diffs:
        print(
            "h=%d params=%.3g filtered=%.3g exact_smoothed=%.3g "
            "shared_smoothed=%.3g risky_w=%.3g" % row
        )
    assert max(row[1] for row in refit_diffs) < 1e-12
    assert max(row[2] for row in refit_diffs) < 1e-10
    assert max(row[3] for row in refit_diffs) < 1e-10
    assert max(row[5] for row in refit_diffs) < 1e-6

    ref_w, _ = walk_forward_regime_weights(ref_ret, ref_feat, **cfg)
    ref_bt = run_backtest(ref_w, ref_ret, ref_rf, cost_bps=10.0)

    strategy = YehHMMTactical.from_registry("yeh_hmm_mv")
    result = strategy.run(panel)
    port_w = strategy._last_monthly_targets.copy()
    ref_values = ref_w[["SPY", "TLT", "GLD", "CASH"]].to_numpy()
    port_values = port_w[["SPY", "TLT", "GLD", "_CASH"]].to_numpy()
    print("\nTARGET WEIGHT PARITY (same walk-forward month, positional alignment)")
    print(f"reference targets={len(ref_w)} port targets={len(port_w)}")
    print(f"max_abs_weight_diff={np.max(np.abs(ref_values - port_values)):.12g}")
    mean_weight_diff = float(np.mean(np.abs(ref_values - port_values)))
    max_weight_diff = float(np.max(np.abs(ref_values - port_values)))
    print(f"mean_abs_weight_diff={mean_weight_diff:.12g}")
    assert max_weight_diff < 5e-5

    daily = result.r.dropna() - 1.0
    daily = daily.iloc[1:]
    port_monthly = (1.0 + daily).resample("ME").prod() - 1.0
    port_monthly = port_monthly.reindex(ref_bt.index)
    diff = port_monthly - ref_bt["net"]
    print("\nNET MONTHLY RETURN PARITY")
    print(f"months reference={len(ref_bt)} port={port_monthly.notna().sum()}")
    print(f"max_abs_return_diff={diff.abs().max():.12g}")
    print(f"mean_abs_return_diff={diff.abs().mean():.12g}")
    correlation = float(port_monthly.corr(ref_bt["net"]))
    print(f"correlation={correlation:.12g}")
    assert float(diff.abs().max()) < 3e-4
    assert correlation > 0.99999
    worst = diff.abs().nlargest(10).index
    print("largest monthly differences:")
    for dt in worst:
        print(f"  {dt.date()} ref={ref_bt.loc[dt, 'net']:.8f} "
              f"port={port_monthly.loc[dt]:.8f} diff={diff.loc[dt]:+.8f}")

    print("\nUPSTREAM MONTHLY METRICS")
    print(ref_bt["net"].agg(["count", "mean", "std"]).to_string())
    print("\nPORT MONTHLY METRICS")
    print(port_monthly.agg(["count", "mean", "std"]).to_string())


if __name__ == "__main__":
    main()
