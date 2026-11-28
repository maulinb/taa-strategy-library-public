#!/usr/bin/env python3
"""Phase 2: adapt FinRL DRL to our setting + honest walk-forward test.

  - Universe: 10 ETFs (SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC, VNQ),
    weekly steps.
  - Walk-forward: annual refits. For test year Y in 2019..2026, train on
    2015-01-01 -> Dec 31 of Y-1, test Jan 1 -> Dec 31 of Y (2026 partial).
    The model NEVER sees the test window during training.
  - Agent: PPO (most stable of the SB3 set on this task).
  - Cost: 2 bps one-way (repo convention).
  - Benchmarks on identical windows, same costs, same execution timing:
      mom_top3   : 48-week return skipping 4 weeks (12-1 equiv), top-3
                   equal-weight, monthly rebalance
      haa_simple : Maulin's spec -- 100% SPY iff TIP and SPY 40-week
                   momentum both positive, else 100% IEF; monthly
      bench_6040 : SPY/IEF 60/40, monthly rebalance
      bench_ew   : 10-ETF equal weight, monthly rebalance

Outputs:
  data/finrl_etf_weekly.parquet          cached weekly OHLCV
  data/finrl_models/phase2_ppo_Y.zip     per-fold policies
  data/finrl_phase2_weights_ppo.parquet  stitched weekly weight schedule
  data/finrl_phase2_metrics.csv          2019->2026 metrics, all contenders

Run: ~/workspace/finrl_venv/bin/python data/train_finrl_phase2.py
"""

import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from finrl_portfolio_env import FinRLPortfolioEnv, run_policy, turbulence_index
from stable_baselines3 import PPO

ETFS = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]
COST = 0.0002
SEED = 11
TEST_YEARS = list(range(2019, 2027))
OUT = os.path.join(HERE, "finrl_models")
os.makedirs(OUT, exist_ok=True)


def ensure_weekly_cache():
    """Pull daily OHLCV via yfinance once, cache weekly bars per field."""
    import yfinance as yf

    have = all(
        os.path.exists(os.path.join(HERE, f"finrl_etf_weekly_{f}.parquet"))
        for f in ["open", "high", "low", "close", "volume"]
    )
    if have:
        return
    print("pulling ETF daily data via yfinance...", flush=True)
    px = yf.download(ETFS + ["TIP"], start="2014-06-01", end="2026-10-10", auto_adjust=True, progress=False)
    if px is None or getattr(px, "empty", True):
        raise RuntimeError("empty yfinance download; not writing weekly caches")
    _close = px["Close"]
    _missing = [t for t in ETFS + ["TIP"] if t not in _close.columns or _close[t].dropna().empty]
    if _missing:
        raise RuntimeError(f"yfinance returned no data for {_missing}; not writing partial weekly caches")
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    from atomic_io import atomic_write_parquet

    for f_api, f in [("Open", "open"), ("High", "high"), ("Low", "low"), ("Close", "close"), ("Volume", "volume")]:
        d = px[f_api]
        if isinstance(d, pd.Series):  # single-ticker fallback
            d = d.to_frame(d.name or "SPY")
        w = d.resample("W-FRI").agg(agg[f_api])
        atomic_write_parquet(w, os.path.join(HERE, f"finrl_etf_weekly_{f}.parquet"))
    print("weekly cache written", flush=True)


def load_ohlcv_weekly():
    parts = {}
    for f in ["open", "high", "low", "close", "volume"]:
        p = os.path.join(HERE, f"finrl_etf_weekly_{f}.parquet")
        parts[f] = pd.read_parquet(p)
    return parts


def metrics(equity: pd.Series, freq: int = 52):
    r = equity.pct_change().dropna()
    yrs = len(equity) / freq
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / yrs) - 1.0
    vol = r.std() * np.sqrt(freq)
    sharpe = (r.mean() * freq) / vol if vol > 0 else 0.0
    dd = (equity / equity.cummax() - 1.0).min()
    return {"CAGR": cagr, "Sharpe": sharpe, "MaxDD": dd}


def backtest_weights(w: pd.DataFrame, close: pd.DataFrame, freq: int = 52):
    """Signal week t -> held from t+1; 2bps one-way."""
    w = w.reindex(close.index).ffill().fillna(0.0)
    held = w.shift(1).fillna(0.0)
    rets = close.pct_change().fillna(0.0)
    port = (held * rets).sum(axis=1)
    to = held.diff().abs().sum(axis=1)
    to.iloc[0] = held.iloc[0].abs().sum()
    port = port - to * COST
    eq = (1.0 + port).cumprod()
    return eq, float(to.mean() * freq)


def main():
    t0 = time.time()
    ensure_weekly_cache()
    ohlcv = load_ohlcv_weekly()
    close = ohlcv["close"][ETFS].dropna()
    tip = ohlcv["close"]["TIP"].reindex(close.index).ffill()

    # ---------------- walk-forward DRL ----------------
    fold_weights = []
    for Y in TEST_YEARS:
        tr_end = f"{Y - 1}-12-31"
        te_start, te_end = f"{Y}-01-01", f"{Y}-12-31"
        # train on all history up to Y-1 (2014-06+ gives indicator warmup)
        tr = {k: v.loc[:tr_end][ETFS] for k, v in ohlcv.items()}
        # test env gets a 3-month lead-in for indicator formation; weights
        # recorded from te_start only (lead-in is past data: no lookahead)
        te_lead = (pd.Timestamp(te_start) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
        te_env_d = {k: v.loc[te_lead:te_end][ETFS] for k, v in ohlcv.items()}
        te = {k: v.loc[te_start:te_end][ETFS] for k, v in ohlcv.items()}
        if len(te["close"]) < 8:
            continue
        turb_tr = turbulence_index(tr["close"])
        thr = float(turb_tr.quantile(0.90))
        turb_te = turbulence_index(ohlcv["close"][ETFS].loc[:te_end]).loc[te_lead:te_end]

        train_env = FinRLPortfolioEnv(
            tr, cost_pct=COST, initial_balance=1.0, turbulence=turb_tr, turbulence_threshold=thr
        )
        n_weeks = len(tr["close"])
        ts = max(30_000, n_weeks * 150)
        print(f"[fold {Y}] train {n_weeks}w -> {ts} steps...", flush=True)
        model = PPO("MlpPolicy", train_env, verbose=0, seed=SEED, n_steps=1024, batch_size=256)
        model.learn(total_timesteps=ts)
        model.save(os.path.join(OUT, f"phase2_ppo_{Y}"))
        test_env = FinRLPortfolioEnv(
            te_env_d, cost_pct=COST, initial_balance=1.0, turbulence=turb_te, turbulence_threshold=thr
        )
        w = run_policy(test_env, model, record_from=te_start)
        fold_weights.append(w)
        print(f"[fold {Y}] done, {len(w)} test weeks", flush=True)

    w_drl = pd.concat(fold_weights).sort_index()
    w_drl.to_parquet(os.path.join(HERE, "finrl_phase2_weights_ppo.parquet"))
    test_close = close.loc["2019-01-01":]
    eq_drl, to_drl = backtest_weights(w_drl, test_close)

    # ---------------- benchmarks (identical window/costs) ----------------
    test_close.pct_change()
    idx = test_close.index
    me = idx.to_series().resample("ME").last().index

    def monthly_rebalance(sig_fn):
        w = pd.DataFrame(0.0, index=idx, columns=ETFS)
        for d in me:
            if d < idx[0] or d > idx[-1]:
                continue
            wgt = sig_fn(d)
            w.loc[d:] = wgt
        return w.loc["2019-01-01":]

    def sig_mom(d):
        hist = test_close.loc[:d]
        if len(hist) < 60:
            return np.ones(len(ETFS)) / len(ETFS)
        mom = hist.iloc[-52] / hist.iloc[-4] - 1.0  # 48w skip 4w
        top = mom.nlargest(3).index
        wgt = np.zeros(len(ETFS))
        wgt[[ETFS.index(t) for t in top]] = 1.0 / 3.0
        return wgt

    def sig_haa(d):
        # Maulin's HAA-Simple: TIP & SPY 40w momentum both positive -> SPY else IEF
        hist_c, hist_tip = test_close.loc[:d], tip.loc[:d]
        if len(hist_c) < 45:
            return np.zeros(len(ETFS))
        sp = hist_c["SPY"].iloc[-1] / hist_c["SPY"].iloc[-40] - 1.0
        tp = hist_tip.iloc[-1] / hist_tip.iloc[-40] - 1.0
        wgt = np.zeros(len(ETFS))
        wgt[ETFS.index("SPY" if (sp > 0 and tp > 0) else "IEF")] = 1.0
        return wgt

    def sig_6040(d):
        wgt = np.zeros(len(ETFS))
        wgt[ETFS.index("SPY")] = 0.6
        wgt[ETFS.index("IEF")] = 0.4
        return wgt

    def sig_ew(d):
        return np.ones(len(ETFS)) / len(ETFS)

    rows = []
    m = metrics(eq_drl)
    m.update({"mode": "drl_ppo_wf", "TO/yr": to_drl})
    rows.append(m)
    for name, fn in [("mom_top3", sig_mom), ("haa_simple", sig_haa), ("bench_6040", sig_6040), ("bench_ew", sig_ew)]:
        w = monthly_rebalance(fn)
        eq, to = backtest_weights(w, test_close)
        mm = metrics(eq)
        mm.update({"mode": name, "TO/yr": to})
        rows.append(mm)
        print(f"[{name}] CAGR={mm['CAGR']:.2%} Sharpe={mm['Sharpe']:.2f} MaxDD={mm['MaxDD']:.2%}", flush=True)

    df = pd.DataFrame(rows).set_index("mode")
    df.to_csv(os.path.join(HERE, "finrl_phase2_metrics.csv"))
    print(df.to_string())
    print(f"done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
