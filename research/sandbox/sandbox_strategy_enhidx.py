#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Qi Jiang, Chonghui Jiang & Yunbi An (2025), "Enhanced
    indexation: can volatility timing improve portfolio
    performance?" (Quantitative Finance 25(5), 773-793; DOI
    10.1080/14697688.2025.2490630). Abstract saved at
    docs/literature/jiang_enhanced_indexation_2025_abstract.html
    (publisher PDF restricted).
  - Status: LABELED RECONSTRUCTION of the simplified mechanism.
    The paper's full model solves a constrained optimization whose
    solution = global minimum variance portfolio + mimicking
    portfolio for the vol-timing benchmark. We implement the
    operational core: (1) a vol-timing benchmark (index scaled by
    dynamic vol timing), (2) the tracking portfolio = argmin_w
    Var(r_p − r_vt_benchmark), re-estimated monthly.
  - What we implemented (monthly, T+1):
      Universe: SPY, QQQ, IWM, EFA. Vol-timing benchmark: SPY
      scaled by 15%/trailing-63d vol. Tracking portfolio: weights
      minimizing variance of (portfolio − VT-benchmark) return,
      estimated on trailing 36m, fully invested, long-only,
      rebalanced monthly. Comparison leg tracks plain SPY the same
      way (isolates the vol-timing contribution). Costs 10bp.
  - Paper claims tested: better upside AND downside participation
    vs the index (we report up/down capture ratios).
  - Validation (2026-10-18, 4-ETF universe, 10bp costs):
      enhidx_vt 11.50%/0.79/-51.21% (up-cap 1.02, down-cap 0.99);
      enhidx_plain 8.17%/0.67/-50.78% (1.00/1.00);
      spy_bh 8.24%/0.68/-50.78%.
    VERDICT: PARTIAL. Directionally confirms: vol-timed tracker has
    better upside (1.02 vs 1.00) and downside (0.99 vs 1.00)
    participation plus higher Sharpe (0.79 vs 0.68). But magnitude
    is modest and the plain tracker ≈ SPY, so most "enhancement"
    is the vol-timing beta itself — the 4-ETF universe can't test
    the paper's stock-selection alpha.

ALGORITHM INTUITION:
  Enhanced indexation tries to beat the index by a little while
  hugging it. Jiang et al. change the hug target: instead of
  tracking the raw index, track a *vol-timed version* of the index
  (which itself has better risk-adjusted returns). The optimizer
  then finds the stock mix that best mimics the vol-timed path —
  inheriting its upside participation and downside protection.

WHEN IT WORKS:
  When vol timing itself works (trending vol regimes) and the
  4-ETF universe can span the vol-timed benchmark's returns.

WHEN IT DOESN'T:
  When the tracking universe can't replicate the benchmark's
  dynamics — with only 4 broad ETFs, tracking error stays high and
  the "enhancement" is mostly the vol-timing beta itself.

PAPER-UNIQUE ITEMS:
  The vol-timing *benchmark* (not vol-timing the portfolio
  directly); the GMV+mimicking decomposition; upside AND downside
  participation as the joint success metric.

DRAWDOWN ANATOMY:
  - The vol-timed benchmark should cut 2008/2020 drawdowns vs SPY;
    the tracker inherits what the 4-ETF span allows. [to observe]

WHERE TO FIND RESULTS:
  - This file's __main__ prints CAGR/Sharpe/MaxDD + up/down
    capture vs SPY per mode.
  - Recalibration 2026-10-22: stale estimation window fixed. The
    trailing-36m estimation slice was mret.index[i-36:i] (ends at
    i-1) while the weights are held in month i+1, leaving month i
    as an undocumented 1-month gap vs the documented monthly T+1
    construction (formation at month i on data through i, held
    i+1). Fixed slice to mret.index[i-35:i+1] (36m including
    month i). Before (current data): enhidx_vt 11.55%/0.79/-51.21%
    (up-cap 1.02, down-cap 0.99); enhidx_plain 8.21%/0.67/-50.78%.
    After: enhidx_vt 11.69%/0.80/-50.66% (1.02/0.99);
    enhidx_plain 8.25%/0.68/-50.78%. Verdict UNCHANGED: PARTIAL.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above. Stale docs are worse than no docs. Mark
  "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

ENHIDX_MODE_REGISTRY = {
    "enhidx_vt": {
        "label": "Enhanced indexation vs vol-timing benchmark",
        "kind": "vt",
        "tickers": {"universe": ["SPY", "QQQ", "IWM", "EFA"]},
        "citation": "Jiang et al. (2025): track the vol-timed index.",
    },
    "enhidx_plain": {
        "label": "Enhanced indexation vs plain SPY (no vol timing)",
        "kind": "plain",
        "tickers": {"universe": ["SPY", "QQQ", "IWM", "EFA"]},
        "citation": "Isolates the vol-timing contribution.",
    },
    "spy_bh": {
        "label": "SPY buy-and-hold (benchmark)",
        "kind": "bh",
        "tickers": {"universe": ["SPY", "QQQ", "IWM", "EFA"]},
        "citation": "Benchmark.",
    },
}

MODE_REGISTRY = ENHIDX_MODE_REGISTRY

UNI = ["SPY", "QQQ", "IWM", "EFA"]
COST_BPS = 10


class EnhIdx(Algo):
    """Jiang et al. (2025) vol-timing enhanced indexation."""

    def __init__(self, kind: str = "vt", mode: str = "enhidx_vt", **kwargs):
        super().__init__(min_history_days=365 * 3 + 63, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EnhIdx":
        key = mode if mode in ENHIDX_MODE_REGISTRY else mode.lower()
        if key not in ENHIDX_MODE_REGISTRY:
            raise ValueError(f"Unknown enhidx mode: {mode}")
        cfg = ENHIDX_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return EnhIdx(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        out = run_backtest(kind=self.kind)
        return {"equity": out["equity"], "returns": out["ret"]}


__all__ = ["EnhIdx", "ENHIDX_MODE_REGISTRY", "MODE_REGISTRY"]


def _load():
    px = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNI, parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px.replace(0, np.nan).ffill()


def _tracking_weights(rets_36m: pd.DataFrame, bench_36m: pd.Series):
    """Long-only min-tracking-variance weights vs benchmark."""
    # min_w Var(w'r - b) s.t. sum w = 1, w >= 0
    # closed form (unconstrained): w = w_gmv + adjustment; then clip
    S = rets_36m.cov() * 12
    sb = (
        rets_36m.covwith(bench_36m) * 12
        if hasattr(rets_36m, "covwith")
        else rets_36m.apply(lambda c: c.cov(bench_36m)) * 12
    )
    n = len(UNI)
    try:
        with np.errstate(invalid="ignore", divide="ignore"):
            Sinv = np.linalg.pinv(S.values)
            ones = np.ones(n)
            # min Var(w'r - b): w* = Sinv (sb + λ·1), λ from budget constraint
            # solve for λ: 1'w = 1
            a = Sinv @ sb.values
            b = Sinv @ ones
            denom = ones @ b
            lam = (1 - ones @ a) / denom if abs(denom) > 1e-10 else 0.0
            w = a + lam * b
    except Exception:
        w = np.ones(n) / n
    w = np.nan_to_num(w, nan=1.0 / n, posinf=1.0, neginf=0.0)
    w = np.clip(w, 0, None)
    w = w / w.sum() if w.sum() > 0 else np.ones(n) / n
    return pd.Series(w, index=UNI)


def run_backtest(kind: str = "vt"):
    px = _load()
    rets_d = px.pct_change(fill_method=None)
    # vol-timing benchmark: SPY scaled by 15%/63d vol
    vol63 = rets_d["SPY"].rolling(63).std() * np.sqrt(252)
    w_vt = (0.15 / vol63).clip(upper=2.0)
    bench_vt = (w_vt.shift(1) * rets_d["SPY"]).dropna()

    mret = rets_d.resample("ME").apply(lambda x: (1 + x).prod() - 1)
    bench_vt_m = bench_vt.resample("ME").apply(lambda x: (1 + x).prod() - 1)
    spy_m = mret["SPY"]

    target = bench_vt_m if kind == "vt" else spy_m
    port = pd.Series(index=mret.index, dtype=float)
    w_prev = None
    for i, dt in enumerate(mret.index):
        if i < 36 or i + 1 >= len(mret):
            continue
        # Trailing 36m INCLUDING formation month i (data through i);
        # weights are held in month i+1 (T+1) — no stale gap month.
        win_idx = mret.index[i - 35 : i + 1]
        hist = mret.loc[win_idx, UNI].dropna()
        bt = target.reindex(win_idx).dropna()
        common = hist.index.intersection(bt.index)
        hist = hist.reindex(common)
        bt = bt.reindex(common)
        if len(hist) < 24:
            continue
        w = _tracking_weights(hist, bt)
        # next month return
        nxt = mret.index[i + 1]
        r = float((w * mret.loc[nxt, UNI]).sum())
        if w_prev is not None:
            dw = float((w - w_prev).abs().sum())
            r -= dw * (COST_BPS / 1e4)
        port.loc[nxt] = r
        w_prev = w
    port = port.dropna()
    if kind == "bh":
        port = spy_m.reindex(port.index)
    equity = (1 + port).cumprod()
    return {"equity": equity, "ret": port}


def _stats(equity: pd.Series, bench: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    # up/down capture vs SPY monthly (bench already in return space)
    df = pd.DataFrame({"r": r, "b": bench}).dropna()
    up = df[df["b"] > 0]
    dn = df[df["b"] <= 0]
    up_cap = float((up["r"].mean() / up["b"].mean())) if len(up) > 6 and up["b"].mean() != 0 else np.nan
    dn_cap = float((dn["r"].mean() / dn["b"].mean())) if len(dn) > 6 and dn["b"].mean() != 0 else np.nan
    return cagr, sharpe, dd, up_cap, dn_cap


if __name__ == "__main__":
    px = _load()
    spy_m = px["SPY"].pct_change(fill_method=None).resample("ME").apply(lambda x: (1 + x).prod() - 1)
    for mname in ENHIDX_MODE_REGISTRY:
        algo = EnhIdx.from_registry(mname)
        out = algo.run()
        if mname == "spy_bh":
            # bh equity directly
            eq = (1 + spy_m.reindex(out["equity"].index)).cumprod()
            out = {"equity": eq, "returns": spy_m.reindex(out["equity"].index)}
        c, s, d, uc, dc = _stats(out["equity"], spy_m.reindex(out["equity"].index))
        print(f"{mname}: CAGR {c:6.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}  up-cap {uc:5.2f}  down-cap {dc:5.2f}")
