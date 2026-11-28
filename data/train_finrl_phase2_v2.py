#!/usr/bin/env python3
"""Phase 2 v2: reward-shaping + gate-variant experiments for FinRL DRL.

Additive follow-up to train_finrl_phase2.py (Oct 2026). Trains PPO on
annual walk-forward folds with configurable env shaping:

  --configs : comma-separated keys from CONFIGS below
  --folds   : comma-separated test years (default 2019..2026)
  --seeds   : comma-separated SB3 seeds (default 11)
  --tag     : output tag; weights -> data/finrl_phase2v2_<tag>_s<seed>.parquet
              models  -> data/finrl_models/phase2v2_<tag>_s<seed>_<Y>.zip

Stage A (config search): --folds 2020,2022 --tag sweep  (hard folds only)
Stage B (final): winner config, --folds 2019..2026, --seeds 11,42,123

Run: ~/workspace/finrl_venv/bin/python data/train_finrl_phase2_v2.py \
       --configs cool_to0,cool_to2 --folds 2020,2022 --seeds 11 --tag sweep
"""

import argparse
import os
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from finrl_portfolio_env import FinRLPortfolioEnv, run_policy, turbulence_index
from stable_baselines3 import PPO
from train_finrl_phase2 import COST, ETFS, backtest_weights, load_ohlcv_weekly, metrics

OUT = os.path.join(HERE, "finrl_models")
os.makedirs(OUT, exist_ok=True)

# env kwargs per config. Baseline "orig" reproduces train_finrl_phase2.py.
CONFIGS = {
    "orig": dict(turbulence_mode="halve", turb_pct=0.90),
    "cool_to0": dict(turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=0.0),
    "cool_to2": dict(turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=2.0),
    "cool_to5": dict(turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=5.0),
    "cool_todd": dict(
        turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=2.0, drawdown_penalty=0.2
    ),
    "cool_todd5": dict(
        turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=5.0, drawdown_penalty=0.2
    ),
    "off_todd": dict(
        turbulence_mode="off", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=2.0, drawdown_penalty=0.2
    ),
    "cool_dsh": dict(
        turbulence_mode="cooldown", turb_pct=0.90, turbulence_cooldown=4, turnover_penalty=1.0, reward_mode="dsharpe"
    ),
    # --- Oct 2026, second follow-up round ---
    # gate_series: "mahal" (default Mahalanobis turbulence), "vix" (weekly
    # VIX level series), "none" (portfolio-state dd gate needs no series).
    "vix_todd": dict(
        turbulence_mode="vix_cool",
        turb_pct=0.90,
        turbulence_cooldown=4,
        turnover_penalty=2.0,
        drawdown_penalty=0.2,
        gate_series="vix",
    ),
    "dd_todd": dict(
        turbulence_mode="dd_cool",
        turb_pct=0.90,
        turbulence_cooldown=4,
        turnover_penalty=2.0,
        drawdown_penalty=0.2,
        dd_trigger=0.08,
        gate_series="none",
    ),
    "dsor_todd": dict(
        turbulence_mode="cooldown",
        turb_pct=0.90,
        turbulence_cooldown=4,
        turnover_penalty=2.0,
        drawdown_penalty=0.2,
        reward_mode="dsortino",
    ),
}


def load_weekly_vix():
    """Daily VIX -> Friday-weekly series (full history)."""
    d = pd.read_parquet(os.path.join(HERE, "canary_gates_daily.parquet"))["VIX_Close"]
    d = d.copy()
    d.index = pd.to_datetime(d.index)
    return d


class CountEnv(FinRLPortfolioEnv):
    """FinRLPortfolioEnv that counts test weeks where the gate overrode the policy."""

    def reset(self, **kw):
        self.engaged = 0
        return super().reset(**kw)

    def _gate_target(self, target_w):
        out = super()._gate_target(target_w)
        if out is not target_w:
            self.engaged += 1
        return out


def train_fold(ohlcv, Y, cfg_name, cfg, seed, tag, skip_train=False):
    te_start, te_end = f"{Y}-01-01", f"{Y}-12-31"
    te_start, te_end = f"{Y}-01-01", f"{Y}-12-31"
    tr = {k: v.loc[: f"{Y - 1}-12-31"][ETFS] for k, v in ohlcv.items()}
    gate_series = cfg.get("gate_series", "mahal")
    if gate_series == "vix":
        vix_d = load_weekly_vix()
        turb_tr = vix_d.reindex(tr["close"].index).ffill()
        thr = float(turb_tr.quantile(cfg["turb_pct"]))
        turb_te = vix_d.reindex(ohlcv["close"].index).ffill()
    elif gate_series == "none":
        turb_tr, thr, turb_te = None, None, None
    else:
        turb_tr = turbulence_index(tr["close"])
        thr = float(turb_tr.quantile(cfg["turb_pct"]))
        turb_te = None  # computed below as before
    te_lead = (pd.Timestamp(te_start) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
    te_env_d = {k: v.loc[te_lead:te_end][ETFS] for k, v in ohlcv.items()}
    if turb_te is None:
        turb_te = turbulence_index(ohlcv["close"][ETFS].loc[:te_end])
    turb_te = turb_te.loc[te_lead:te_end]
    env_kw = dict(
        cost_pct=COST,
        initial_balance=1.0,
        turbulence=turb_tr if gate_series != "none" else None,
        turbulence_threshold=thr,
        turbulence_mode=cfg["turbulence_mode"],
        turbulence_cooldown=cfg.get("turbulence_cooldown", 4),
        turnover_penalty=cfg.get("turnover_penalty", 0.0),
        reward_mode=cfg.get("reward_mode", "return"),
        drawdown_penalty=cfg.get("drawdown_penalty", 0.0),
    )
    if cfg.get("dd_trigger") is not None:
        env_kw["dd_trigger"] = cfg["dd_trigger"]
    train_env = FinRLPortfolioEnv(tr, **env_kw)
    n_weeks = len(tr["close"])
    ts = max(30_000, n_weeks * 150)
    name = f"phase2v2_{tag}_{cfg_name}_s{seed}_{Y}"
    if skip_train:
        model = PPO.load(os.path.join(OUT, name))
        print(f"[{cfg_name} s{seed} fold {Y}] loaded existing model (skip_train)", flush=True)
    else:
        model = PPO("MlpPolicy", train_env, verbose=0, seed=seed, n_steps=1024, batch_size=256)
        model.learn(total_timesteps=ts)
        model.save(os.path.join(OUT, name))
    # test rollout with identical gate config (turb_te built above per gate_series)
    test_env = CountEnv(te_env_d, **{**env_kw, "turbulence": turb_te})
    w = run_policy(test_env, model, record_from=te_start)
    eng = 100.0 * test_env.engaged / max(len(w), 1)
    print(f"[{cfg_name} s{seed} fold {Y}] gate engaged {eng:.1f}% of test weeks", flush=True)
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="cool_to2")
    ap.add_argument("--folds", default="2019,2020,2021,2022,2023,2024,2025,2026")
    ap.add_argument("--seeds", default="11")
    ap.add_argument("--tag", default="exp")
    ap.add_argument("--skip_train", action="store_true", help="load existing model zips and only run test rollouts")
    a = ap.parse_args()
    cfgs = [c.strip() for c in a.configs.split(",") if c.strip()]
    folds = [int(y) for y in a.folds.split(",") if y.strip()]
    seeds = [int(s) for s in a.seeds.split(",") if s.strip()]
    for c in cfgs:
        assert c in CONFIGS, f"unknown config {c}"

    t0 = time.time()
    ohlcv = load_ohlcv_weekly()
    close = ohlcv["close"][ETFS].dropna()

    summary = []
    for cfg_name in cfgs:
        cfg = CONFIGS[cfg_name]
        for seed in seeds:
            fold_w = []
            for Y in folds:
                w = train_fold(ohlcv, Y, cfg_name, cfg, seed, a.tag, skip_train=a.skip_train)
                fold_w.append(w)
                print(f"[{cfg_name} s{seed} fold {Y}] done", flush=True)
            w_all = pd.concat(fold_w).sort_index()
            wp = os.path.join(HERE, f"finrl_phase2v2_{a.tag}_{cfg_name}_s{seed}.parquet")
            w_all.to_parquet(wp)
            eq, to = backtest_weights(w_all, close.loc["2019-01-01":])
            m = metrics(eq)
            m.update({"config": cfg_name, "seed": seed, "TO/yr": to, "weights": os.path.basename(wp)})
            summary.append(m)
            print(
                f"[{cfg_name} s{seed}] CAGR={m['CAGR']:.2%} Sharpe={m['Sharpe']:.2f} "
                f"MaxDD={m['MaxDD']:.2%} TO/yr={to:.1f}",
                flush=True,
            )
    df = pd.DataFrame(summary)
    df.to_csv(os.path.join(HERE, f"finrl_phase2v2_{a.tag}_metrics.csv"), index=False)
    print(df.to_string())
    print(f"done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
