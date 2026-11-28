#!/usr/bin/env python3
"""Final analysis for FinRL v2: multi-seed cool_todd vs benchmarks + success criteria."""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from train_finrl_phase2 import ETFS, backtest_weights, load_ohlcv_weekly, metrics

ohlcv = load_ohlcv_weekly()
close = ohlcv["close"][ETFS].dropna()
test_close = close.loc["2019-01-01":]

# benchmarks from original phase-2 (identical window/costs)
bench = pd.read_csv(os.path.join(HERE, "finrl_phase2_metrics.csv"), index_col=0)
print("=== Benchmarks (2019-2026, 2bps) ===")
print(bench[["CAGR", "Sharpe", "MaxDD", "TO/yr"]].to_string())
print()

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
    print(f"[cool_todd s{seed}] CAGR={m['CAGR']:.2%} Sharpe={m['Sharpe']:.2f} MaxDD={m['MaxDD']:.2%} TO/yr={to:.1f}")

if rows:
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(HERE, "finrl_phase2v2_finalB_metrics.csv"), index=False)
    print()
    print("=== Success criteria check ===")
    mom_s = bench.loc["mom_top3", "Sharpe"]
    haa_s = bench.loc["haa_simple", "Sharpe"]
    b6040_dd = bench.loc["bench_6040", "MaxDD"]
    print(
        f"Targets: Sharpe > mom_top3 ({mom_s:.2f}) AND > haa_simple ({haa_s:.2f}); "
        f"MaxDD within 5pp of 60/40 ({b6040_dd:.2%})"
    )
    for _, r in df.iterrows():
        beat_mom = r["Sharpe"] > mom_s
        beat_haa = r["Sharpe"] > haa_s
        dd_ok = r["MaxDD"] >= b6040_dd - 0.05
        print(
            f"  s{int(r['seed'])}: Sharpe {r['Sharpe']:.2f} "
            f"(mom:{'Y' if beat_mom else 'n'} haa:{'Y' if beat_haa else 'n'}) "
            f"MaxDD {r['MaxDD']:.2%} ({'OK' if dd_ok else 'FAIL'})"
        )
    print(f"  mean Sharpe: {df['Sharpe'].mean():.2f} ± {df['Sharpe'].std():.2f}")
