#!/usr/bin/env python3
"""Standalone validation of strategy_tutor_student.py — all 6 modes from scratch.
Saves to data/tutor_student_validation.csv (persistent)."""

import os
import sys
import time

sys.path.insert(0, "/home/hatch/workspace/taa-repo")
os.chdir("/home/hatch/workspace/taa-repo")

import numpy as np
import pandas as pd
import yfinance as yf
from strategy_tutor_student import (
    BAA_UNIVERSE,
    DAA_UNIVERSE,
    TutorStudent,
)


def metrics(equity):
    eq = equity.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252))
    sharpe = cagr / vol if vol > 0 else 0.0
    mdd = float((eq / eq.cummax() - 1).min())
    return {
        "CAGR": cagr,
        "Sharpe": sharpe,
        "MaxDD": mdd,
        "start": str(eq.index[0].date()),
        "end": str(eq.index[-1].date()),
    }


OUT_CSV = "data/tutor_student_validation.csv"
PRICE_CACHE = "data/tutor_student_prices.parquet"

# Load cached prices if fresh (< 7 days), else download
use_cache = False
if os.path.exists(PRICE_CACHE):
    age_days = (time.time() - os.path.getmtime(PRICE_CACHE)) / 86400
    if age_days < 7:
        print(f"Loading cached prices ({age_days:.1f} days old)...", flush=True)
        px = pd.read_parquet(PRICE_CACHE)
        use_cache = True

if not use_cache:
    all_tickers = sorted(set(BAA_UNIVERSE) | set(DAA_UNIVERSE) | {"^GSPC"})
    print(f"Downloading {len(all_tickers)} tickers...", flush=True)
    px = yf.download(all_tickers, start="1990-01-01", auto_adjust=True, progress=False)["Close"].ffill()
    print(f"Price panel: {px.index[0].date()} -> {px.index[-1].date()}, shape {px.shape}", flush=True)
    px.to_parquet(PRICE_CACHE)
    print(f"Saved to {PRICE_CACHE}", flush=True)

results = {}
for mode in ["baa_tutor", "baa_student_bc", "baa_student_rl", "daa_tutor", "daa_student_bc", "daa_student_rl"]:
    t0 = time.time()
    print(f"\n=== {mode} ===", flush=True)
    algo = TutorStudent.from_registry(mode)
    res = algo.run(px)
    eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()).cumprod()
    m = metrics(eq)
    m["secs"] = round(time.time() - t0, 1)
    if algo._info:
        m["refits"] = algo._info.get("refits")
        m["pred_start"] = str(algo._info.get("pred_start").date())
    results[mode] = m
    print(
        f"  CAGR {m['CAGR']:.2%}  Sharpe {m['Sharpe']:.3f}  MaxDD {m['MaxDD']:.2%}  "
        f"({m['start']}->{m['end']}) [{m['secs']}s]",
        flush=True,
    )
    # Incremental save
    pd.DataFrame(results).T.to_csv(OUT_CSV)

df = pd.DataFrame(results).T
print("\n" + df.to_string())
print(f"\nSaved to {OUT_CSV}")
