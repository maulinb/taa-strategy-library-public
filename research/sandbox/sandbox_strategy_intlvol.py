#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Patrick Schwarz (2025), "On the Performance of
    Volatility-Managed Equity Factors — International and Further
    Evidence" (Journal of Empirical Finance 80, 101560). Abstract
    saved at
    docs/literature/schwarz_volmanaged_international_2025_abstract.html
    (ScienceDirect PDF blocked; SSRN abstract saved).
  - Status: LABELED RECONSTRUCTION of the test design on feasible
    data. The paper covers 45 international markets; we implement on
    US factors (French library) + three regional equity markets
    (SPY/EFA/EEM) — the international leg is a scope-limited proxy,
    labeled as such.
  - What we implemented (monthly):
      Nine factor/market series: Mkt-RF, HML (value), RMW
      (profitability), UMD (momentum) from French monthly data;
      SPY, EFA, EEM total-return from daily prices. Vol-managed:
      w_t = σ_target/σ̂_t, σ̂_t = trailing 36m realized vol
      (total) or trailing 36m downside vol (negative returns only);
      σ_target = series' full-sample vol. Rebalanced monthly, T+1.
      Costs: 50bp one-way on weight changes (paper: "transaction
      costs matter"; 50bp is a conservative institutional estimate
      for monthly factor rotation).
  - Paper claims tested:
      (a) vol management most promising for market, value,
          profitability, especially momentum;
      (b) downside-vol scaling beats total-vol scaling;
      (c) transaction costs largely erode the benefits.
  - Validation (2026-10-18, composite = equal-weight of 7 series,
    50bp one-way costs on managed legs):
      unmanaged 5.48%/0.51/-78.44%; managed-total 8.02%/0.71/-57.29%;
      managed-downside 8.54%/0.70/-61.13%.
      Per-series Sharpe (unman|total|downside): MKT 0.47|0.44|0.44,
      HML 0.34|0.26|0.26, RMW 0.38|0.44|0.44, UMD 0.45|0.65|0.61,
      SPY 0.65|0.66|0.67, EFA 0.34|0.24|0.26, EEM 0.40|0.47|0.46.
    VERDICT: PARTIAL. (a) 2/4 confirm: momentum (0.45→0.65) and
    profitability (0.38→0.44) benefit; market and value do NOT
    (worse when managed). (b) Downside ≈ total vol (not clearly
    better). (c) Against the paper's cost conclusion on this data:
    50bp costs do not erase the composite benefit (0.51→0.71 net).
    International leg is 3 regional markets only, not 45.

ALGORITHM INTUITION:
  Same Barroso–Santa-Clara vol timing applied to factors instead of
  the market: scale each factor's exposure inversely to its own
  trailing volatility. Schwarz's contribution is the international
  breadth and the cost accounting — asking whether the alpha
  survives realistic frictions.

WHEN IT WORKS:
  Factors with genuine vol clustering and crash risk (momentum) —
  scaling cuts exposure before the vol spike fully reprices.

WHEN IT DOESN'T:
  After costs, most of the benefit evaporates (the paper's own
  conclusion). Factors without crash dynamics just pay turnover.

PAPER-UNIQUE ITEMS:
  Downside-volatility scaling (not total vol); the cost-robustness
  test as the headline result; the "slow trading" cross-country
  explanation (not tested — we lack 45 markets).

DRAWDOWN ANATOMY:
  - The 2009 momentum crash is the canonical vol-managed save for
    UMD. Our downside-vol leg should show it. [to be observed]
  - Costs as slow bleed: 50bp/month on high-turnover legs compounds
    to several pp/year drag. [mathematical]

WHERE TO FIND RESULTS:
  - This file's __main__ prints managed vs unmanaged per series,
    total vs downside vol, gross vs net of costs.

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

INTLVOL_MODE_REGISTRY = {
    "intvol_managed": {
        "label": "Vol-managed factors+markets (total vol, 36m)",
        "kind": "managed",
        "tickers": {"universe": "factors"},
        "citation": "Schwarz (2025): w = target/trail vol.",
    },
    "intvol_downside": {
        "label": "Vol-managed (downside vol, 36m)",
        "kind": "downside",
        "tickers": {"universe": "factors"},
        "citation": "Schwarz: downside vol often stronger.",
    },
    "intvol_unmanaged": {
        "label": "Unmanaged buy-and-hold factors+markets",
        "kind": "plain",
        "tickers": {"universe": "factors"},
        "citation": "Benchmark.",
    },
}

MODE_REGISTRY = INTLVOL_MODE_REGISTRY

COST_BPS = 50


class IntlVol(Algo):
    """Schwarz (2025) vol-managed equity factors (labeled reconstruction)."""

    def __init__(self, kind: str = "managed", mode: str = "intvol_managed", **kwargs):
        super().__init__(min_history_days=365 * 3 + 30, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IntlVol":
        key = mode if mode in INTLVOL_MODE_REGISTRY else mode.lower()
        if key not in INTLVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown intvol mode: {mode}")
        cfg = INTLVOL_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return IntlVol(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        out = run_backtest(kind=self.kind)
        return {"equity": out["equity"], "returns": out["ret"]}


__all__ = ["IntlVol", "INTLVOL_MODE_REGISTRY", "MODE_REGISTRY"]


def _load_series():
    """Monthly excess-return series for factors + regional markets."""
    ff5 = pd.read_parquet(os.path.join(REPO_ROOT, "data", "french_ff5_monthly.parquet"))
    mom = pd.read_parquet(os.path.join(REPO_ROOT, "data", "french_mom_monthly.parquet"))
    # French data is in percent
    series = pd.DataFrame(
        {
            "MKT": ff5["Mkt-RF"] / 100.0,
            "HML": ff5["HML"] / 100.0,
            "RMW": ff5["RMW"] / 100.0,
            "UMD": mom["Mom"] / 100.0,
        }
    )
    # regional markets: monthly total return from daily; align to month-end
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "SPY", "EFA", "EEM"], parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index().replace(0, np.nan).ffill()
    mret = px.pct_change(fill_method=None).resample("ME").apply(lambda x: (1 + x).prod() - 1)
    mret.index = mret.index.map(lambda d: d.replace(day=1))  # French is MS
    for t in ("SPY", "EFA", "EEM"):
        series[t] = mret[t]
    series = series.dropna(how="all")
    return series


def run_backtest(kind: str = "managed"):
    s = _load_series()
    # equal-weight composite of the 7 series (each vol-managed separately)
    rets = pd.DataFrame(index=s.index)
    for col in s.columns:
        x = s[col].dropna()
        if kind == "plain":
            rets[col] = x
            continue
        if kind == "downside":
            # downside deviation: sqrt(mean(min(r,0)^2)) over trailing 36m
            dd2 = (x.clip(upper=0.0) ** 2).rolling(36).mean()
            vol = np.sqrt(dd2 * 12) * np.sqrt(2)  # x2: half the obs are <0
        else:
            vol = x.rolling(36).std() * np.sqrt(12)
        target = float(x.std() * np.sqrt(12))
        w = (target / vol).clip(upper=2.0).shift(1).fillna(1.0)
        # align
        w = w.reindex(x.index)
        r = w * x
        # costs on weight changes
        dw = w.diff().abs()
        r = r - dw * (COST_BPS / 1e4)
        rets[col] = r
    # composite: equal weight across available series
    comp = rets.mean(axis=1, skipna=True).dropna()
    equity = (1 + comp).cumprod()
    return {"equity": equity, "ret": comp, "by_series": rets}


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    s = _load_series()
    print(f"data: {s.index[0].date()} -> {s.index[-1].date()}, {len(s.columns)} series")
    outs = {}
    for mname in INTLVOL_MODE_REGISTRY:
        algo = IntlVol.from_registry(mname)
        out = algo.run()
        outs[mname] = out
        c, sh, d = _stats(out["equity"])
        print(f"{mname}: CAGR {c:6.2%}  Sharpe {sh:5.2f}  MaxDD {d:7.2%}")
    # per-series gross comparison (no-cost managed vs unmanaged)
    print("\nper-series Sharpe (unmanaged | managed-total | managed-downside):")
    for col in s.columns:
        x = s[col].dropna()
        sh_u = float(x.mean() / x.std() * np.sqrt(12))
        # quick gross managed Sharpe
        vol = x.rolling(36).std() * np.sqrt(12)
        tgt = float(x.std() * np.sqrt(12))
        w = (tgt / vol).clip(upper=2.0).shift(1).fillna(1.0)
        rm = (w * x).dropna()
        sh_m = float(rm.mean() / rm.std() * np.sqrt(12))
        neg = x.where(x < 0)
        dd2 = (x.clip(upper=0.0) ** 2).rolling(36).mean()
        vold = np.sqrt(dd2 * 12) * np.sqrt(2)
        wd = (tgt / vold).clip(upper=2.0).shift(1).fillna(1.0)
        rd = (wd * x).dropna()
        sh_d = float(rd.mean() / rd.std() * np.sqrt(12))
        print(f"  {col:4s}: {sh_u:5.2f} | {sh_m:5.2f} | {sh_d:5.2f}")
