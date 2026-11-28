#!/usr/bin/env python3
"""Phase 1: faithful recreation of the FinRL paper's portfolio experiment.

Paper: Liu et al., NeurIPS 2020 DRL Workshop, Table 2.
  - Universe: DJIA constituents (we use 29 tradeable; DWDP excluded -- no
    continuous history after the 2019 DowDuPont split).
  - Test window: 2019-01-01 -> 2020-09-23 (exactly the paper's window).
  - Train window: 2016-01-01 -> 2018-12-31 (paper does not state it; the
    FinRL tutorial used 2016+ for training -- documented assumption).
  - Transaction cost: 0.1% (paper/tutorial value).
  - Initial value: $1,000,000.
  - Agents: PPO, SAC (task) + TD3 (paper's Table 2 used TD3/DDPG).
  - Baselines on the identical test window: DJIA buy-and-hold (equal-weight
    of the 29 = our DJIA proxy), min-variance (expanding covariance,
    monthly rebalance).

Outputs:
  data/finrl_models/phase1_{ppo,sac,td3}.zip      trained policies
  data/finrl_phase1_weights_{ppo,sac,td3}.parquet daily weight schedules
  data/finrl_phase1_metrics.csv                  test-window metrics

Run with the finrl venv: ~/workspace/finrl_venv/bin/python data/train_finrl_phase1.py
"""

import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from finrl_portfolio_env import FinRLPortfolioEnv, run_policy, turbulence_index
from stable_baselines3 import PPO, SAC, TD3

TICKERS = [
    'AAPL',
    'AXP',
    'BA',
    'CAT',
    'CSCO',
    'CVX',
    'DIS',
    'GS',
    'HD',
    'IBM',
    'INTC',
    'JNJ',
    'JPM',
    'KO',
    'MCD',
    'MMM',
    'MRK',
    'MSFT',
    'NKE',
    'PFE',
    'PG',
    'RTX',
    'TRV',
    'UNH',
    'V',
    'VZ',
    'WBA',
    'WMT',
    'XOM',
]  # 29; DWDP excluded
TRAIN_START, TRAIN_END = "2016-01-01", "2018-12-31"
TEST_START, TEST_END = "2019-01-01", "2020-09-23"  # paper's Table 2 window
WARMUP_START = "2015-01-02"  # indicator warmup (causal; no lookahead)
COST_PCT = 0.001
INITIAL = 1_000_000.0
SEED = 7
OUT = os.path.join(HERE, "finrl_models")
os.makedirs(OUT, exist_ok=True)


def load_panel():
    px = pd.read_parquet(os.path.join(HERE, "dow30_ohlcv.parquet"))
    o = {f.lower(): px[f][TICKERS] for f in ["Open", "High", "Low", "Close", "Volume"]}
    return {k: v.loc[WARMUP_START:TEST_END] for k, v in o.items()}


def slice_ohlcv(ohlcv, start, end):
    return {k: v.loc[start:end] for k, v in ohlcv.items()}


def make_env(ohlcv, turb=None, thr=None):
    return FinRLPortfolioEnv(
        ohlcv,
        cost_pct=COST_PCT,
        initial_balance=INITIAL,
        turbulence=turb,
        turbulence_threshold=thr,
    )


def metrics(equity: pd.Series):
    r = equity.pct_change().dropna()
    n = len(equity) - 1
    yrs = n / 252.0
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / yrs) - 1.0
    vol = r.std() * np.sqrt(252)
    sharpe = (r.mean() * 252) / vol if vol > 0 else 0.0
    dd = (equity / equity.cummax() - 1.0).min()
    return {"final": equity.iloc[-1], "CAGR": cagr, "ann_std": vol, "Sharpe": sharpe, "MaxDD": dd}


def test_equity_from_weights(w: pd.DataFrame, close: pd.DataFrame):
    """Honest backtest of a weight schedule: signal day t -> held t+1."""
    w = w.reindex(close.index).ffill().fillna(0.0)
    w_held = w.shift(1).fillna(0.0)  # trade at t+1 on signal from t
    rets = close.pct_change().fillna(0.0)
    port = (w_held * rets).sum(axis=1)
    to = w_held.diff().abs().sum(axis=1).fillna(w_held.iloc[0].abs().sum())
    port = port - to * COST_PCT
    return (1.0 + port).cumprod() * INITIAL, float(to.mean() * 252)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents", default="ppo,sac,td3", help="comma-separated subset to train/evaluate")
    ap.add_argument("--skip-train", action="store_true", help="skip training; load existing models and evaluate")
    args = ap.parse_args()
    want = [a.strip() for a in args.agents.split(",") if a.strip()]

    t0 = time.time()
    ohlcv = load_panel()
    ohlcv["close"]

    # train env starts at WARMUP_START so indicators are formed when the
    # agent starts learning (first ~2 months see neutral indicator values;
    # no lookahead -- all features causal)
    tr = slice_ohlcv(ohlcv, WARMUP_START, TRAIN_END)
    # test env gets a 3-month lead-in so indicators are formed at TEST_START;
    # only weights from TEST_START onward are recorded (no lookahead: the
    # lead-in is strictly before the test window)
    te_env = slice_ohlcv(ohlcv, "2018-10-01", TEST_END)
    te = slice_ohlcv(ohlcv, TEST_START, TEST_END)

    # turbulence: fit on train, threshold = 90th pct of train turbulence
    turb_tr = turbulence_index(tr["close"])
    thr = float(turb_tr.quantile(0.90))
    # test turbulence: causal expanding over train+test (no future leak),
    # aligned positionally to the test env's dates (incl. lead-in)
    turb_full = turbulence_index(ohlcv["close"].loc[WARMUP_START:TEST_END])
    turb_te = turb_full.loc["2018-10-01":TEST_END]

    train_env = make_env(tr, turb_tr, thr)

    agents = {
        "ppo": (PPO, {"n_steps": 2048, "total_timesteps": 150_000}),
        "sac": (SAC, {"total_timesteps": 100_000, "learning_starts": 5000}),
        "td3": (TD3, {"total_timesteps": 100_000, "learning_starts": 5000}),
    }
    rows = []
    for name, (cls, kw) in agents.items():
        if name not in want:
            continue
        model_path = os.path.join(OUT, f"phase1_{name}")
        ts = kw.pop("total_timesteps")
        if args.skip_train and os.path.exists(model_path + ".zip"):
            print(f"[{name}] loading existing model...", flush=True)
            model = cls.load(model_path)
        else:
            print(f"[{name}] training {ts} steps...", flush=True)
            model = cls("MlpPolicy", train_env, verbose=0, seed=SEED, **kw)
            model.learn(total_timesteps=ts)
            model.save(model_path)
        # roll on test (with lead-in; record from TEST_START)
        test_env = make_env(te_env, turb_te, thr)
        w = run_policy(test_env, model, record_from=TEST_START)
        w.to_parquet(os.path.join(HERE, f"finrl_phase1_weights_{name}.parquet"))
        eq, to_yr = test_equity_from_weights(w, te["close"])
        m = metrics(eq)
        m.update({"agent": name, "turnover_yr": to_yr})
        rows.append(m)
        print(
            f"[{name}] test: CAGR={m['CAGR']:.2%} Sharpe={m['Sharpe']:.2f} MaxDD={m['MaxDD']:.2%} TO/yr={to_yr:.1f}",
            flush=True,
        )
        # incremental save: a killed run keeps completed agents' metrics
        pd.DataFrame(rows).set_index("agent").to_csv(os.path.join(HERE, "finrl_phase1_metrics.csv"))

    # baselines on identical window
    tc = te["close"].loc[TEST_START:TEST_END]
    # DJIA buy-and-hold: actual price-weighted index (^DJI), not an
    # equal-weight proxy (which understates it by ~2pp here)
    dji = pd.read_parquet(os.path.join(HERE, "djia_index_2019_2020.parquet")).iloc[:, 0]
    dji = dji.reindex(tc.index).ffill().dropna()
    eq_djia = (dji / dji.iloc[0]) * INITIAL
    rows.append({"agent": "djia_bh", **metrics(eq_djia), "turnover_yr": 0.0})
    # min-variance: expanding covariance, monthly rebalance, long-only
    rets = tc.pct_change()
    me = tc.resample("ME").last().index
    w_mv = pd.DataFrame(0.0, index=tc.index, columns=tc.columns)
    cur = np.ones(len(TICKERS)) / len(TICKERS)
    for d in me:
        hist = rets.loc[:d].dropna()
        if len(hist) > 60:
            cov = np.cov(hist.values[-252:], rowvar=False) + 1e-6 * np.eye(len(TICKERS))
            inv = np.linalg.inv(cov)
            raw = inv @ np.ones(len(TICKERS))
            raw = np.clip(raw, 0, None)
            cur = raw / raw.sum() if raw.sum() > 0 else cur
        w_mv.loc[d:] = cur
    w_mv = w_mv.loc[TEST_START:TEST_END]
    eq_mv, to_mv = test_equity_from_weights(w_mv, tc)
    rows.append({"agent": "minvar", **metrics(eq_mv), "turnover_yr": to_mv})

    df = pd.DataFrame(rows).set_index("agent")
    df.to_csv(os.path.join(HERE, "finrl_phase1_metrics.csv"))
    print(df.to_string())
    print(f"done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
