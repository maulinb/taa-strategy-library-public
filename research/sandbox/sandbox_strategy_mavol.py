#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Vinicio Almeida & Camila Farias (2026), "Volatility
    Scaling in Multi-Asset Portfolios" (SSRN). SSRN PDF not
    retrievable; summary saved at
    docs/literature/almeida_farias_volscaling_multiasset_2026_abstract.html
    (QuantSeeker recap documenting the paper's claims).
  - Status: LABELED RECONSTRUCTION from the paper's stated design.
  - What we implemented (monthly, T+1):
      60/40 SPY/TLT portfolio, vol-targeted: each month scale total
      exposure by w_t = σ_target/σ̂_t where σ̂_t = trailing 63d
      realized vol of the 60/40 portfolio, σ_target = 10%
      (annualized). Static 60/40 as benchmark. Costs 10bp one-way.
      Regime split: "calm" months = trailing 63d portfolio vol
      below its median; "crisis" = above median (labels the paper's
      calm-vs-stress comparison on our data).
  - Paper claims tested:
      (a) vol scaling nearly doubles 60/40 Sharpe in calm regimes
          (paper: 0.75 vs 0.41);
      (b) strong vol reduction overall;
      (c) limited cost impact;
      (d) tradeoff: underperforms in sharp V-shaped recoveries
          (e.g. 2020).
  - Validation (2026-10-18, 60/40 SPY/TLT, 2002→2026, 10bp costs):
      Full: managed 10.32%/1.02/-24.47% (vol 10.18%, avg exp 1.22)
            vs static 8.84%/0.91/-26.88% (vol 9.80%).
      Calm-regime Sharpe: managed 2.35 vs static 2.36 (n=144).
      Crisis-regime Sharpe: managed 0.11 vs static 0.34.
      Cost drag: 0.13%/yr. 2020 Feb-Aug: managed +3.19% vs
      static +13.45%.
    VERDICT: MIXED. (c) CONFIRMED: cost impact tiny (0.13%/yr).
    (d) CONFIRMED dramatically: the V-recovery tradeoff is real
    (+3% vs +13% in 2020's snapback). (a) NOT confirmed: calm-regime
    Sharpe is identical (2.35 vs 2.36), not doubled — leverage
    scales mean and vol together, leaving Sharpe unchanged. (b)
    NOT confirmed: managed vol (10.18%) ≈ static (9.80%); the
    1.22x calm-time leverage offsets the targeting.

ALGORITHM INTUITION:
  A static 60/40 lets portfolio vol drift with the market — in
  2008 it became a 90/10 risk portfolio at the worst moment. Vol
  targeting leans against this: when realized vol is low, scale up
  (harvest the calm); when vol spikes, scale down (survive the
  storm). The paper's finding: most of the benefit accrues in calm
  regimes via higher average exposure, not in crises.

WHEN IT WORKS:
  Extended calm regimes (2012-2019): vol targeting runs above 100%
  exposure, compounding the equity premium at low realized vol.

WHEN IT DOESN'T:
  V-shaped recoveries (2020): the scaler de-levers into the crash
  and is still light when the snapback comes — the paper's own
  documented tradeoff.

PAPER-UNIQUE ITEMS:
  The calm-regime Sharpe doubling (0.75 vs 0.41) as the headline;
  the explicit V-recovery tradeoff; "limited cost impact" claim.

DRAWDOWN ANATOMY:
  - Mar-Apr 2020: vol scaler cut exposure as vol exploded, then
    missed part of the fastest rebound in history. Expect the
    managed leg to lag static 60/40 from the March trough.
    [to be observed]
  - 2008: scaler should cut drawdown vs static. [to be observed]

WHERE TO FIND RESULTS:
  - This file's __main__ prints full-sample + regime-split Sharpe,
    vol, CAGR, turnover, and the 2020 episode comparison.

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

MAVOL_MODE_REGISTRY = {
    "mavol_target": {
        "label": "Vol-targeted 60/40 SPY/TLT (10% target, 63d vol)",
        "kind": "target",
        "tickers": {"equity": "SPY", "bond": "TLT"},
        "citation": "Almeida & Farias (2026): scale 60/40 by target/trail vol.",
    },
    "ma6040_static": {
        "label": "Static 60/40 SPY/TLT (benchmark)",
        "kind": "static",
        "tickers": {"equity": "SPY", "bond": "TLT"},
        "citation": "Benchmark.",
    },
}

MODE_REGISTRY = MAVOL_MODE_REGISTRY

SIGMA_TARGET = 0.10
COST_BPS = 10


class MaVol(Algo):
    """Almeida & Farias (2026) multi-asset vol scaling (labeled recon)."""

    def __init__(self, kind: str = "target", mode: str = "mavol_target", **kwargs):
        super().__init__(min_history_days=63 + 30, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MaVol":
        key = mode if mode in MAVOL_MODE_REGISTRY else mode.lower()
        if key not in MAVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown mavol mode: {mode}")
        cfg = MAVOL_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return MaVol(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        out = run_backtest(kind=self.kind)
        return {"equity": out["equity"], "returns": out["ret"], "exposure": out["w"], "vol63": out["vol63"]}


__all__ = ["MaVol", "MAVOL_MODE_REGISTRY", "MODE_REGISTRY"]


def _load():
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "SPY", "TLT"], parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px.replace(0, np.nan).ffill().dropna()


def run_backtest(kind: str = "target"):
    px = _load()
    rets = px.pct_change(fill_method=None)
    # 60/40 base returns
    base = 0.6 * rets["SPY"] + 0.4 * rets["TLT"]
    vol63 = base.rolling(63).std() * np.sqrt(252)
    # monthly signals
    me = px.resample("ME").last().index
    sig_vol = vol63.resample("ME").last()
    w = (SIGMA_TARGET / sig_vol).clip(upper=1.5)
    if kind == "static":
        w = pd.Series(1.0, index=w.index)
    # T+1
    w = w.shift(1)
    mret = base.resample("ME").apply(lambda x: (1 + x).prod() - 1)
    w = w.reindex(mret.index)
    port = w * mret
    dw = w.diff().abs()
    port = port - dw * (COST_BPS / 1e4)
    port = port.dropna()
    equity = (1 + port).cumprod()
    return {"equity": equity, "ret": port, "w": w, "vol63": sig_vol.reindex(mret.index)}


def _sharpe(r: pd.Series):
    r = r.dropna()
    return float(r.mean() / r.std() * np.sqrt(12)) if r.std() else np.nan


if __name__ == "__main__":
    outs = {}
    for mname in MAVOL_MODE_REGISTRY:
        algo = MaVol.from_registry(mname)
        outs[mname] = algo.run()
    tm = outs["mavol_target"]
    st = outs["ma6040_static"]
    # regime split by median trailing vol
    med = tm["vol63"].median()
    calm = tm["vol63"] < med
    print("=== full sample ===")
    for mname, o in outs.items():
        r = o["returns"]
        yrs = (r.index[-1] - r.index[0]).days / 365.25
        cagr = float(o["equity"].iloc[-1] ** (1 / yrs) - 1)
        print(
            f"{mname}: CAGR {cagr:6.2%}  Sharpe {_sharpe(r):5.2f}  "
            f"vol {r.std() * np.sqrt(12):5.2%}  "
            f"MaxDD {(o['equity'] / o['equity'].cummax() - 1).min():7.2%}  "
            f"avg_exposure {o['exposure'].mean():.2f}"
        )
    print("=== regime split (calm = trail vol < median) ===")
    for mname, o in outs.items():
        idx = o["returns"].index
        rc = o["returns"][calm.reindex(idx).fillna(False)]
        rx = o["returns"][(~calm).reindex(idx).fillna(False)]
        print(f"{mname}: calm Sharpe {_sharpe(rc):5.2f} (n={len(rc)})  crisis Sharpe {_sharpe(rx):5.2f} (n={len(rx)})")
    # turnover / cost drag
    dw = tm["exposure"].diff().abs()
    print(f"managed turnover: {dw.mean():.3f}/mo; cost drag {(dw * (COST_BPS / 1e4)).sum() / len(dw) * 12:.2%}/yr")
    # 2020 V-recovery check
    r2020 = pd.DataFrame({k: outs[k]["returns"] for k in outs})
    q = r2020.loc["2020-02":"2020-08"]
    e = (1 + q).cumprod()
    print("2020 Feb-Aug cumulative:")
    for k in outs:
        print(f"  {k}: {e[k].iloc[-1] - 1:+7.2%}")
