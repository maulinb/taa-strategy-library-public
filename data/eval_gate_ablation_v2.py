#!/usr/bin/env python3
"""Experiment 2: test-time gate ablation on trained cool_todd seed-11 models.

Rolls the existing phase2v2_finalB_s11_<Y> PPO models (trained WITH the
Mahalanobis-cooldown gate + turnover/drawdown shaping) under alternative
test-time gates, stitches 2019->2026 weight schedules, and backtests honestly
(signal week t -> t+1, 2bps). Train/test gate mismatch -- directional signal
only -- but free (inference only) and directly measures whether each gate
*actually engages*.

Variants:
  ref_cool : reproduce trained config (Mahalanobis 90th pct + cooldown) -- sanity
  vix_cool : weekly VIX > train-window 90th pct + 4w cooldown hysteresis
  dd_cool  : portfolio drawdown > 8% from running peak + 4w cooldown
  off      : no gate at all

Engagement = fraction of test weeks the gate overrode the policy (counted via
a subclass hook, identity check on _gate_target's return).

Run: ~/workspace/finrl_venv/bin/python data/eval_gate_ablation_v2.py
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
    "ref_cool": dict(turbulence_mode="cooldown", gate_series="mahal", turb_pct=0.90, turbulence_cooldown=4),
    "vix_cool": dict(turbulence_mode="vix_cool", gate_series="vix", turb_pct=0.90, turbulence_cooldown=4),
    "dd_cool": dict(turbulence_mode="dd_cool", gate_series="none", turbulence_cooldown=4, dd_trigger=0.08),
    "off": dict(turbulence_mode="off", gate_series="none"),
}


class CountEnv(FinRLPortfolioEnv):
    """Counts weeks where the gate overrode the policy target."""

    def reset(self, **kw):
        self.engaged = 0
        return super().reset(**kw)

    def _gate_target(self, target_w):
        out = super()._gate_target(target_w)
        if out is not target_w:
            self.engaged += 1
        return out


def main():
    ohlcv = load_ohlcv_weekly()
    close = ohlcv["close"][ETFS].dropna()
    vix_d = pd.read_parquet(os.path.join(HERE, "canary_gates_daily.parquet"))["VIX_Close"]
    vix_d.index = pd.to_datetime(vix_d.index)

    rows = []
    for vname, v in VARIANTS.items():
        fold_w, engaged, nweeks = [], 0, 0
        for Y in TEST_YEARS:
            te_start, te_end = f"{Y}-01-01", f"{Y}-12-31"
            tr = {k: vv.loc[: f"{Y - 1}-12-31"][ETFS] for k, vv in ohlcv.items()}
            te_lead = (pd.Timestamp(te_start) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
            te_env_d = {k: vv.loc[te_lead:te_end][ETFS] for k, vv in ohlcv.items()}
            gs = v["gate_series"]
            kw = dict(
                cost_pct=COST,
                initial_balance=1.0,
                turbulence_mode=v["turbulence_mode"],
                turbulence_cooldown=v.get("turbulence_cooldown", 4),
            )
            if gs == "vix":
                tr_vix = vix_d.reindex(tr["close"].index).ffill()
                thr = float(tr_vix.quantile(v["turb_pct"]))
                te_vix = vix_d.reindex(te_env_d["close"].index).ffill()
                kw.update(turbulence=te_vix, turbulence_threshold=thr)
            elif gs == "mahal":
                tr_tb = turbulence_index(tr["close"])
                thr = float(tr_tb.quantile(v["turb_pct"]))
                te_tb = turbulence_index(ohlcv["close"][ETFS].loc[:te_end]).loc[te_lead:te_end]
                kw.update(turbulence=te_tb, turbulence_threshold=thr)
            else:
                kw.update(turbulence=None, turbulence_threshold=None)
            if v.get("dd_trigger") is not None:
                kw["dd_trigger"] = v["dd_trigger"]
            model = PPO.load(os.path.join(OUT, f"phase2v2_finalB_s11_{Y}"))
            env = CountEnv(te_env_d, **kw)
            w = run_policy(env, model, record_from=te_start)
            fold_w.append(w)
            engaged += env.engaged
            nweeks += len(w)
        w_all = pd.concat(fold_w).sort_index()
        wp = os.path.join(HERE, f"finrl_phase2v2_ablv2_{vname}_s11.parquet")
        w_all.to_parquet(wp)
        eq, to = backtest_weights(w_all, close.loc["2019-01-01":])
        m = metrics(eq)
        m.update(
            {
                "variant": vname,
                "TO/yr": to,
                "engage%": 100.0 * engaged / max(nweeks, 1),
                "weights": os.path.basename(wp),
            }
        )
        rows.append(m)
        print(
            f"[{vname}] CAGR={m['CAGR']:.2%} Sharpe={m['Sharpe']:.2f} "
            f"MaxDD={m['MaxDD']:.2%} TO/yr={to:.1f} engaged={m['engage%']:.1f}%",
            flush=True,
        )
    df = pd.DataFrame(rows).set_index("variant")
    df.to_csv(os.path.join(HERE, "finrl_gate_ablation_v2.csv"))
    print(df.to_string())


if __name__ == "__main__":
    main()
