#!/usr/bin/env python3
"""Final consolidated analysis for the FinRL v2 follow-up.

1. Multi-seed cool_todd (s11/s42/s123, full 2019-2026 walk-forward) vs
   benchmarks + success-bar verdict (mean +/- std across seeds).
2. Sweep tables: sweepA (turnover-penalty ladder), sweepB (gate/shaping
   variants retrained on hard folds), sweepC (VIX gate / dd gate / dSortino
   retrained on hard folds), gate ablations v1+v2 (test-time only).
3. Gate engagement rates for the retrained sweepC gate variants.

Run: ~/workspace/finrl_venv/bin/python data/analyze_finrl_final.py
"""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from finrl_portfolio_env import run_policy
from stable_baselines3 import PPO
from train_finrl_phase2 import COST, ETFS, backtest_weights, load_ohlcv_weekly, metrics
from train_finrl_phase2_v2 import CONFIGS, CountEnv


def main():
    ohlcv = load_ohlcv_weekly()
    close = ohlcv["close"][ETFS].dropna()
    test_close = close.loc["2019-01-01":]

    bench = pd.read_csv(os.path.join(HERE, "finrl_phase2_metrics.csv"), index_col=0)
    print("=== Benchmarks (2019-2026, 2bps net) ===")
    print(bench[["CAGR", "Sharpe", "MaxDD", "TO/yr"]].to_string())
    print()

    # ---- 1. multi-seed cool_todd ----
    rows = []
    for seed in [11, 42, 123]:
        p = os.path.join(HERE, f"finrl_phase2v2_finalB_cool_todd_s{seed}.parquet")
        if not os.path.exists(p):
            print(f"seed {seed}: weights MISSING")
            continue
        w = pd.read_parquet(p)
        eq, to = backtest_weights(w, test_close)
        m = metrics(eq)
        m.update({"config": "cool_todd", "seed": seed, "TO/yr": to})
        rows.append(m)
        print(
            f"[cool_todd s{seed}] CAGR={m['CAGR']:.2%} Sharpe={m['Sharpe']:.2f} MaxDD={m['MaxDD']:.2%} TO/yr={to:.1f}"
        )
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(HERE, "finrl_phase2v2_finalB_metrics.csv"), index=False)
    print()
    print("=== Success-bar verdict ===")
    mom_s = bench.loc["mom_top3", "Sharpe"]
    haa_s = bench.loc["haa_simple", "Sharpe"]
    b6040_dd = bench.loc["bench_6040", "MaxDD"]
    print(
        f"Bar: Sharpe > mom_top3 ({mom_s:.2f}) AND > haa_simple ({haa_s:.2f}) "
        f"across seeds; MaxDD within 5pp of 60/40 ({b6040_dd:.2%})"
    )
    all_ok = True
    for _, r in df.iterrows():
        ok = (r["Sharpe"] > mom_s) and (r["Sharpe"] > haa_s) and (r["MaxDD"] >= b6040_dd - 0.05)
        all_ok &= ok
        print(f"  s{int(r['seed'])}: Sharpe {r['Sharpe']:.2f} MaxDD {r['MaxDD']:.2%} -> {'PASS' if ok else 'FAIL'}")
    ms, ss = df["Sharpe"].mean(), df["Sharpe"].std()
    print(f"  mean Sharpe {ms:.2f} +/- {ss:.2f}; mean MaxDD {df['MaxDD'].mean():.2%}")
    print(f"  OVERALL: {'PASS -- DRL clears the bar' if all_ok else 'FAIL -- bar not cleared'}")
    print()

    # ---- 2. sweep tables ----
    for tag, label in [
        ("sweepA", "Turnover-penalty ladder (hard folds 2020+2022, s11)"),
        ("sweepB", "Gate/shaping retrains (hard folds 2020+2022, s11)"),
        ("sweepC", "VIX gate / dd gate / dSortino retrains (hard folds 2020+2022, s11)"),
    ]:
        p = os.path.join(HERE, f"finrl_phase2v2_{tag}_metrics.csv")
        if os.path.exists(p):
            d = pd.read_csv(p)
            print(f"=== {label} ===")
            print(d[["config", "seed", "CAGR", "Sharpe", "MaxDD", "TO/yr"]].to_string(index=False))
            print()
    for f, label in [
        ("finrl_gate_ablation.csv", "Gate ablation v1 (baseline models, test-time only)"),
        ("finrl_gate_ablation_v2.csv", "Gate ablation v2 (cool_todd s11 models, test-time only)"),
    ]:
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            d = pd.read_csv(p, index_col=0)
            print(f"=== {label} ===")
            print(d.to_string())
            print()

    # ---- 3. engagement of retrained sweepC gate variants ----
    vix_d = pd.read_parquet(os.path.join(HERE, "canary_gates_daily.parquet"))["VIX_Close"]
    vix_d.index = pd.to_datetime(vix_d.index)
    for cfg_name in ["vix_todd", "dd_todd"]:
        mp = os.path.join(HERE, f"finrl_phase2v2_sweepC_{cfg_name}_s11.parquet")
        if not os.path.exists(mp):
            print(f"{cfg_name}: weights missing, skipping engagement check")
            continue
        cfg = CONFIGS[cfg_name]
        engaged, nweeks = 0, 0
        for Y in [2020, 2022]:
            te_start, te_end = f"{Y}-01-01", f"{Y}-12-31"
            tr = {k: vv.loc[: f"{Y - 1}-12-31"][ETFS] for k, vv in ohlcv.items()}
            te_lead = (pd.Timestamp(te_start) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
            te_env_d = {k: vv.loc[te_lead:te_end][ETFS] for k, vv in ohlcv.items()}
            kw = dict(
                cost_pct=COST,
                initial_balance=1.0,
                turbulence_mode=cfg["turbulence_mode"],
                turbulence_cooldown=cfg.get("turbulence_cooldown", 4),
                turnover_penalty=cfg.get("turnover_penalty", 0.0),
                reward_mode=cfg.get("reward_mode", "return"),
                drawdown_penalty=cfg.get("drawdown_penalty", 0.0),
            )
            if cfg.get("gate_series") == "vix":
                tr_vix = vix_d.reindex(tr["close"].index).ffill()
                thr = float(tr_vix.quantile(cfg["turb_pct"]))
                te_vix = vix_d.reindex(te_env_d["close"].index).ffill()
                kw.update(turbulence=te_vix, turbulence_threshold=thr)
            else:
                kw.update(turbulence=None, turbulence_threshold=None, dd_trigger=cfg.get("dd_trigger", 0.08))
            model = PPO.load(os.path.join(HERE, "finrl_models", f"phase2v2_sweepC_{cfg_name}_s11_{Y}"))
            env = CountEnv(te_env_d, **kw)
            w = run_policy(env, model, record_from=te_start)
            engaged += env.engaged
            nweeks += len(w)
        print(f"{cfg_name} retrained gate engagement: {100.0 * engaged / max(nweeks, 1):.1f}% of weeks")


if __name__ == "__main__":
    main()
