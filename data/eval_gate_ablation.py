#!/usr/bin/env python3
"""Experiment 1: gate ablation WITHOUT retraining.

Rolls the existing phase-2 seed-11 PPO models (trained WITH the 90th-pct
halve gate) under different test-time gate settings, stitches the
2019->2026 weight schedules, and backtests honestly (signal week t -> t+1,
2bps). Directional signal only -- train/test gate mismatch -- but free.

Variants:
  g90_halve  : reproduce original (90th pct, halve) -- sanity check
  g99_halve  : higher threshold (99th pct), halve
  off        : no gate at all
  g90_cool   : 90th pct with cooldown hysteresis (2-streak engage, 4w hold)

Run: ~/workspace/finrl_venv/bin/python data/eval_gate_ablation.py
"""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from finrl_portfolio_env import FinRLPortfolioEnv, run_policy, turbulence_index
from stable_baselines3 import PPO
from train_finrl_phase2 import COST, ETFS, TEST_YEARS, backtest_weights, load_ohlcv_weekly, metrics

OUT = os.path.join(HERE, "finrl_models")

VARIANTS = {
    "g90_halve": dict(turbulence_mode="halve", turb_pct=0.90),
    "g99_halve": dict(turbulence_mode="halve", turb_pct=0.99),
    "off": dict(turbulence_mode="off", turb_pct=0.90),
    "g90_cool": dict(turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4),
}


def main():
    ohlcv = load_ohlcv_weekly()
    close = ohlcv["close"][ETFS].dropna()
    rows = []
    for vname, v in VARIANTS.items():
        fold_w = []
        for Y in TEST_YEARS:
            te_start, te_end = f"{Y}-01-01", f"{Y}-12-31"
            tr = {k: vv.loc[: f"{Y - 1}-12-31"][ETFS] for k, vv in ohlcv.items()}
            thr = float(turbulence_index(tr["close"]).quantile(v["turb_pct"]))
            te_lead = (pd.Timestamp(te_start) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
            te_env_d = {k: vv.loc[te_lead:te_end][ETFS] for k, vv in ohlcv.items()}
            turb_te = turbulence_index(ohlcv["close"][ETFS].loc[:te_end]).loc[te_lead:te_end]
            model = PPO.load(os.path.join(OUT, f"phase2_ppo_{Y}"))
            env = FinRLPortfolioEnv(
                te_env_d,
                cost_pct=COST,
                initial_balance=1.0,
                turbulence=turb_te,
                turbulence_threshold=thr,
                turbulence_mode=v["turbulence_mode"],
                turbulence_cooldown=v.get("turbulence_cooldown", 4),
            )
            w = run_policy(env, model, record_from=te_start)
            fold_w.append(w)
        w_all = pd.concat(fold_w).sort_index()
        eq, to = backtest_weights(w_all, close.loc["2019-01-01":])
        m = metrics(eq)
        m.update({"variant": vname, "TO/yr": to})
        rows.append(m)
        print(
            f"[{vname}] CAGR={m['CAGR']:.2%} Sharpe={m['Sharpe']:.2f} MaxDD={m['MaxDD']:.2%} TO/yr={to:.1f}", flush=True
        )
    df = pd.DataFrame(rows).set_index("variant")
    df.to_csv(os.path.join(HERE, "finrl_gate_ablation.csv"))
    print(df.to_string())


if __name__ == "__main__":
    main()
