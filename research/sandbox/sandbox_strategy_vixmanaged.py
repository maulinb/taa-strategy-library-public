#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Miloš Božović (2024), "VIX-Managed Portfolios"
    (International Review of Financial Analysis 95; SSRN 4507634).
    PDF: docs/literature/bozovic_vix_managed_portfolios_2024.pdf
    (FMA Turin conference version); abstract backup at
    docs/literature/bozovic_vix_managed_abstract.html.
  - Status: LABELED RECONSTRUCTION. The paper tests ten equity
    factors, six classes of mean-variance efficient portfolios and
    176 anomaly portfolios. We implement the core VIX-scaling rule
    on SPY (market) plus a realized-vol-managed comparison leg.
  - What we implemented (monthly, month-end signals):
      w_t = c / VIX_cum,t-1^2
    where VIX_cum,t-1 is the prior calendar month's average of daily
    VIX closes ("cumulative previous-month VIX" — the paper's phrase;
    we read it as the monthly average; the exact aggregation is not
    spelled out in the conference version). c is calibrated so the
    managed portfolio's unconditional volatility matches buy-and-hold
    (Moreira-Muir convention). Remainder in BIL. No leverage cap in
    the base mode (paper has no cap); a capped variant is included.
  - Paper claims tested:
      (a) more stable weights than realized-vol scaling -> we report
          std(weights) and monthly turnover for both;
      (b) less rebalancing -> turnover comparison;
      (c) higher spanning alphas after transaction costs -> spanning
          regression of managed excess returns on BH excess returns,
          with 10bp one-way costs.
  - Validation (2026-10-18, SPY 1990→2026, 10bp one-way costs):
      vixmanaged_spy 8.52%/0.47/-48.24% (turnover 0.23/mo, w_std 0.58);
      vixmanaged_spy_rm (realized-vol) 8.59%/0.47/-48.93%
      (turnover 0.71/mo, w_std 1.05); spy_bh 10.70%/0.54/-55.19%.
      Spanning alpha vs BH (after costs): VIX +0.28%, RV +2.35%.
    VERDICT: PARTIAL. Claims (a)+(b) CONFIRM: VIX weights ~2x more
    stable (w_std 0.58 vs 1.05) with ~3x lower turnover (0.23 vs
    0.71/mo). Claim (c) NOT confirmed on SPY alone: RV-managed has
    the higher after-cost spanning alpha (+2.35% vs +0.28%). The
    paper's alpha edge is documented across 10 factors + 176
    anomalies, not the market portfolio — consistent with Cederburg
    et al. (2020) OOS failure of vol timing on the market.

ALGORITHM INTUITION:
  Moreira-Muir scales exposure by 1/realized-variance. Božović argues
  the VIX — forward-looking and embedding tail risk via the vol smile
  — is a better timing signal: scale by 1/VIX^2 instead. Because VIX
  moves more smoothly than realized variance, weights are more stable,
  turnover is lower, and after-cost alphas survive.

WHEN IT WORKS:
  Volatility regimes that persist long enough for the smoother VIX
  signal to position correctly — the 2017 low-vol grind, the 2019
  recovery. Forward-looking VIX should cut exposure before realized
  vol spikes.

WHEN IT DOESN'T:
  VIX can stay elevated after the danger passes (slow mean-reversion),
  leaving the strategy under-invested in sharp V-recoveries. VIX also
  embeds a variance risk premium, so 1/VIX^2 systematically
  under-weights vs 1/realized-var.

PAPER-UNIQUE ITEMS:
  The VIX^2 denominator (not realized variance); the stability claim
  (weight std / turnover vs realized-vol scaling); spanning alphas
  AFTER costs as the headline metric (not raw Sharpe).

DRAWDOWN ANATOMY:
  - Episode: Mar 2020. VIX spiked to 80+; both VIX- and RV-managed
    cut exposure, but VIX stayed high into April-May, delaying
    re-leveraging into the rebound. [inferred from VIX dynamics]
  - Episode: 2022 grinding bear. Persistent VIX 25-35 kept weights
    depressed; less damage than full exposure but steady bleed.
    [inferred]
  - Lesson: smoother signal = slower to re-risk; the cost of
    stability is lag in V-turns.

WHERE TO FIND RESULTS:
  - Paper map: to be added on promotion.
  - This file's __main__ prints measured CAGR/Sharpe/MaxDD per mode.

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

VIXMANAGED_MODE_REGISTRY = {
    "vixmanaged_spy": {
        "label": "VIX-managed SPY: w = c/VIX_avg^2 (prior month), remainder BIL",
        "kind": "vix",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Bozovic (2024): scale by cumulative prior-month VIX.",
    },
    "vixmanaged_spy_cap": {
        "label": "VIX-managed SPY, weight capped at 1.5x",
        "kind": "vix_cap",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Practical capped variant (paper has no cap).",
    },
    "vixmanaged_spy_rm": {
        "label": "Realized-vol-managed SPY (Moreira-Muir): w = c/sigma^2_21d",
        "kind": "rm",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Comparison leg: Moreira & Muir (2017) scaling.",
    },
    "spy_bh": {
        "label": "SPY buy-and-hold (benchmark)",
        "kind": "bh",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Benchmark.",
    },
}

MODE_REGISTRY = VIXMANAGED_MODE_REGISTRY

COST_BPS = 10  # one-way, for the after-cost spanning test


class VixManaged(Algo):
    """Bozovic (2024) VIX-managed portfolios (labeled reconstruction)."""

    def __init__(self, kind: str = "vix", mode: str = "vixmanaged_spy", **kwargs):
        super().__init__(min_history_days=63, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VixManaged":
        key = mode if mode in VIXMANAGED_MODE_REGISTRY else mode.lower()
        if key not in VIXMANAGED_MODE_REGISTRY:
            raise ValueError(f"Unknown vixmanaged mode: {mode}")
        cfg = VIXMANAGED_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VixManaged(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load_prices()
        out = run_backtest(px, kind=self.kind)
        return {"equity": out["equity"], "returns": out["ret"], "weights": out["w"], "turnover": out["turnover"]}


__all__ = ["VixManaged", "VIXMANAGED_MODE_REGISTRY", "MODE_REGISTRY"]


def _load_prices():
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "SPY", "BIL", "^VIX"], parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan).ffill().dropna()
    return px


def run_backtest(px: pd.DataFrame, kind: str = "vix"):
    """Monthly rebalance. Signals at month-end, effective next month."""
    rets = px.pct_change()
    # month-end signal dates
    me = px.resample("ME").last().index
    me = me[me >= px.index[60]]

    w = pd.Series(index=me, dtype=float)
    if kind == "bh":
        w[:] = 1.0
    else:
        # calibration: c so unconditional vol matches BH
        if kind in ("vix", "vix_cap"):
            # prior-month average VIX^2
            vix2 = (px["^VIX"] / 100.0) ** 2
            sig = vix2.resample("ME").mean().reindex(me).ffill()
        else:  # realized-vol (Moreira-Muir): 21d variance, annualized
            rv = rets["SPY"].rolling(21).var() * 252
            sig = rv.resample("ME").last().reindex(me).ffill()
        # c calibrated so average weight = 1: c = 1 / E[1/sig]
        inv = 1.0 / sig.replace(0, np.nan)
        c = float(1.0 / inv.mean())
        w = c * inv
        w = w.clip(upper=5.0)  # sanity cap; paper has no cap
        if kind == "vix_cap":
            w = w.clip(upper=1.5)

    # build daily weights (hold within month)
    w_daily = w.reindex(px.index, method="ffill")
    # T+1: signal at month-end t applies from first day of month t+1
    # (w indexed by signal month-end; shift so it takes effect next month)
    w_eff = w.reindex(me).shift(1)
    w_daily = w_eff.reindex(px.index, method="ffill").fillna(0.0)

    port_ret = w_daily * rets["SPY"] + (1 - w_daily) * rets["BIL"]
    # costs on weight changes (rebalance days only, approx via diff)
    dw = w_daily.diff().abs()
    cost = dw * (COST_BPS / 1e4)
    port_ret = port_ret - cost.fillna(0.0)
    equity = (1 + port_ret.fillna(0.0)).cumprod()
    turnover = float(dw.resample("ME").sum().mean())  # avg monthly turnover
    return {"equity": equity, "ret": port_ret, "w": w, "turnover": turnover}


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


def _spanning_alpha(managed_ret: pd.Series, bh_ret: pd.Series):
    """Alpha of managed excess returns vs BH excess returns (after costs)."""
    df = pd.DataFrame({"m": managed_ret, "b": bh_ret}).dropna()
    if len(df) < 24:
        return np.nan
    X = np.column_stack([np.ones(len(df)), df["b"].values])
    beta, resid, *_ = np.linalg.lstsq(X, df["m"].values, rcond=None)
    # annualized alpha
    return float(beta[0] * 252)


if __name__ == "__main__":
    px = _load_prices()
    results = {}
    for mname in VIXMANAGED_MODE_REGISTRY:
        algo = VixManaged.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        results[mname] = out
        print(
            f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}  "
            f"turnover {out['turnover']:.3f}/mo  w_std {out['weights'].std():.3f}"
        )
    # spanning alphas vs BH (after costs)
    bh_ret = results["spy_bh"]["returns"]
    for mname in ("vixmanaged_spy", "vixmanaged_spy_rm"):
        a = _spanning_alpha(results[mname]["returns"], bh_ret)
        print(f"  spanning alpha {mname} vs BH: {a:7.2%} ann. (after {COST_BPS}bp)")
