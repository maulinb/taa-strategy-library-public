"""Numerically isolate the remaining Yeh HMM reference-vs-port differences.

Run from the upstream repository root after the workflow downloads its pinned
source archive, with this repository on PYTHONPATH.
"""
import numpy as np
import pandas as pd

from regime_allocation.features import build_monthly
from regime_allocation.backtest import walk_forward_regime_weights, run_backtest
from research.sandbox.sandbox_strategy_yeh_hmm import (
    YehHMMTactical, _monthly_inputs,
)


def main():
    prices = pd.read_csv("data/prices.csv", index_col=0, parse_dates=True)
    macro = pd.read_csv("data/macro.csv", index_col=0, parse_dates=True)
    panel = prices.join(macro, how="outer").sort_index()

    ref_ret, ref_feat, ref_rf = build_monthly(prices, macro)
    port_ret, port_feat, _ = _monthly_inputs(prices, macro)
    print("MONTHLY INPUT PARITY")
    print(f"reference months={len(ref_feat)} port months={len(port_feat)}")
    print(f"return max_abs_diff={np.max(np.abs(ref_ret.to_numpy() - port_ret.to_numpy())):.12g}")
    print(f"feature max_abs_diff={np.max(np.abs(ref_feat.to_numpy() - port_feat.to_numpy())):.12g}")

    cfg = dict(n_states=3, init_window=36, refit_freq=12,
               method="mean_variance", risk_aversion=6.0,
               target_vol=0.10, w_cap=0.70, smooth_span=3, seed=0)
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
    print(f"mean_abs_weight_diff={np.mean(np.abs(ref_values - port_values)):.12g}")

    daily = result.r.dropna() - 1.0
    daily = daily.iloc[1:]
    port_monthly = (1.0 + daily).resample("ME").prod() - 1.0
    port_monthly = port_monthly.reindex(ref_bt.index)
    diff = port_monthly - ref_bt["net"]
    print("\nNET MONTHLY RETURN PARITY")
    print(f"months reference={len(ref_bt)} port={port_monthly.notna().sum()}")
    print(f"max_abs_return_diff={diff.abs().max():.12g}")
    print(f"mean_abs_return_diff={diff.abs().mean():.12g}")
    print(f"correlation={port_monthly.corr(ref_bt['net']):.12g}")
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
