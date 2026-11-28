#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SINGLE-ASSET ADAPTIVE LEVERAGED VOLATILITY CONTROL
(Devanathan, Rueter, Boyd, Candes, Hastie, Kochenderfer, Apoorv, Soronow,
Zamkovsky; BlackRock AI Lab, arXiv 2603.01298v2, 30 March 2026).

Closed-loop volatility targeting. An EWMA of squared returns estimates
both the asset's volatility and the strategy's own volatility. The log
gap between strategy vol and the target moves a smoothed control state
kappa, and the risky weight is min(exp(kappa) * target / asset_vol, L).
The first 10 sessions run the open-loop rule (kappa = 0).

SOURCE:
  - Paper: "Single-Asset Adaptive Leveraged Volatility Control",
    arXiv:2603.01298v2, 30 March 2026. The PDF in this repo is dated
    1 April 2026. An earlier note said 2026-08-24; that date is not
    on the PDF.
    https://arxiv.org/abs/2603.01298 (HTML read 2026-11-08).
  - Replication status: PARTIAL reproduction of the IVV baseline in
    Section 3.1 / Table 1 / Algorithm 2. Not the 44-ETF cohort
    (that cohort was selected on test-period returns; not repeated).
    Table 1 volatility matches (14.79% vs 14.9%). CAGR and excess
    Sharpe differ by the paper's excess-return convention and by the
    Yahoo adjusted-close series.
  - What was implemented: equations (1)-(7) and Algorithm 2.
    beta = exp(-log(2)/126). Daily target = 0.15/sqrt(252). L=1.5,
    g=55, theta=0.6, kappa clipped to [-1, 1], kappa_0 = 0.
    Open-loop for the first 10 weight decisions. Cash return is lagged
    DFF/252 (see litscan_common.dff_daily: /360 misses Table 1's IVV
    Sharpe), the same rate when borrowing (c < 0). 5bp times the
    drift-aware traded notional is charged on the rebalance close.
  - Deviations: (D1) Yahoo adjusted IVV vs the paper's close-to-close
    series. (D2) DFF is lagged one session and divided by 252. The
    paper does not state a day-count. Actual/360 misses Table 1's
    IVV Sharpe (0.31) once return and vol already match; /252
    recovers it. (D3) The controller's EWMA sees the gross index return;
    the 5bp cost is subtracted from the reported return at the
    rebalance close and is not fed back into the EWMA. (D4) No extra
    borrow spread above DFF. The scan's note to model a funding spread
    is not in the Table 1 baseline, so it is not added. (D5) Sample
    comparison window is the paper's 2000-06-08 to 2024-12-31; the
    full cache is also printed.
  - Published Table 1, 2000-06-08 to 2024-12-31, volatility control:
      ann. return 8.2%, ann. vol 14.9%, Sharpe 0.42, max DD 37.1%,
      turnover 1105%, tracking error 0.4%.
    Open-loop: return 6.8%, vol 14.9%, Sharpe 0.33, max DD 38.6%.
    IVV: return 7.8%, vol 19.1%, Sharpe 0.31, max DD 55.3%.
    Sharpe is excess of the Fed Funds rate. Validation is filled by
    main().

ALGORITHM INTUITION:
  Ordinary vol targeting sets the weight from a forecast of the asset's
  volatility and never checks whether the portfolio itself came out at
  the target. This rule watches the portfolio's own recent volatility
  and nudges the weight up when the book has been quieter than 15%,
  and down when it has been louder, with a speed limit so the nudge
  cannot jump.

WHEN IT WORKS:
  Slow volatility regimes, where a lagged asset-vol forecast is
  persistently high or low and the feedback term corrects it. The
  paper's Table 1 shows a smaller tracking error than open-loop
  (0.4% vs 2.3%) at the same 14.9% realized vol.

WHEN IT DOESN'T:
  Sudden vol spikes: both the asset EWMA and the portfolio EWMA lag,
  so the book is overweight into the first shock and the leverage cap
  (1.5) does not help until estimated vol rises. High turnover (paper:
  1105%) means the 5bp cost is not decorative. The objective is
  tracking a vol target, not producing alpha.

PAPER-UNIQUE ITEMS:
  - Asset: IVV. Cash: DFF. Not a rotation across the paper's ETF list.
  - Half-life 126 trading days on both EWMAs, with the finite-sample
    factor (1-beta)/(1-beta^k).
  - Target 15% annual, leverage cap 1.5, g=55, theta=0.6,
    kappa in [-1, 1].
  - First 10 sessions open-loop.
  - Cost: 5bp of traded notional, drift-aware.
  - Weight decided at close t, earned on the next session.

DRAWDOWN ANATOMY:
  (observed, closed-loop, paper window, DFF/252):
  1. 2000-09-01 to 2003-03-11, -39.47%, recovered 2006-09-20.
     Leverage was still high into the first leg of the bear; the
     EWMA lags a regime break. This is the sample max drawdown.
  2. 2007-10-09 to 2009-03-09, -31.33%, recovered 2010-12-21.
  3. 2021-11-18 to 2022-06-16, -19.54%, recovered 2023-07-12.
  Table 1 max DD is 37.1%. Ours is -39.47%. Return 7.97% vs 8.2%,
  vol 14.79% vs 14.9%, excess Sharpe 0.47 vs 0.42. Verdict: PARTIAL.
  Open-loop on the same window: return 6.84% vs 6.8%, vol 14.93% vs
  14.9%, max DD -38.79% vs -38.6%, excess Sharpe 0.39 vs 0.33.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv, file strategy_adaptlevvol.py
    (key on the name, not the row number). Marked PARTIAL.
  - Validation script: python3 strategy_adaptlevvol.py
  - Spec: docs/specs/strategy_adaptlevvol.md
  - Source capture: docs/literature/devanathan_2026_adaptlevvol/source.md
  - Table 1 pin: tests/test_adaptlevvol.py (excess-return vol 14.79%).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
_SANDBOX = os.path.join(_ROOT, "research", "sandbox")
if _SANDBOX not in sys.path:
    sys.path.insert(0, _SANDBOX)

from litscan_common import (  # noqa: E402
    algo_result_from_weights,
    dff_daily,
    drawdown_episodes,
    fmp_report,
    fmt_perf,
    load_etf,
    names_from_tickers,
    perf,
)

from algo import Algo  # noqa: E402

# Synthetic cash column. Not a Yahoo ticker. algo_result_from_weights
# treats this name as the lagged-rate sleeve, so the string has to stay
# "CASH" unless that helper learns another name.
CASH_COLUMN = "CASH"

ADAPTLEVVOL_MODE_REGISTRY = {
    "ivv_control": {
        "tickers": {"risky": "IVV"},
        "params": {"mode_kind": "control", "cost_bps": 5.0},
        "description": "Table 1 closed-loop controller on IVV, 5bp, DFF cash.",
    },
    "ivv_openloop": {
        "tickers": {"risky": "IVV"},
        "params": {"mode_kind": "openloop", "cost_bps": 5.0},
        "description": "Algorithm 1 open-loop on IVV, same target, cap, cost, and DFF.",
    },
    "ivv_control_nocost": {
        "tickers": {"risky": "IVV"},
        "params": {"mode_kind": "control", "cost_bps": 0.0},
        "description": "Closed-loop with the spread set to 0. Not Table 1.",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AdaptLevVol": ["ivv_control", "ivv_openloop", "ivv_control_nocost"]}


def _yahoo_names() -> list[str]:
    """Risky tickers declared on the modes. The cash column is not one of them."""
    names: list[str] = []
    for cfg in ADAPTLEVVOL_MODE_REGISTRY.values():
        for value in cfg["tickers"].values():
            if value != CASH_COLUMN and value not in names:
                names.append(value)
    return names


DATA_SOURCES = {
    "yahoo": _yahoo_names(),
    "fmp": [],
    "fred": ["DFF"],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv", "data/litscan_20261108_fred.csv"],
}


def _ewma_vol(r: np.ndarray, beta: float) -> np.ndarray:
    """Equation (1): sqrt of the normalized EWMA of squared returns."""
    u = 0.0
    out = np.full(len(r), np.nan)
    k = 0
    one_m = 1.0 - beta
    for i, ri in enumerate(r):
        if not np.isfinite(ri):
            continue
        k += 1
        u = one_m * ri * ri + beta * u
        out[i] = u / (1.0 - beta**k)
    return np.sqrt(out)


def compute_returns(
    prices: pd.DataFrame,
    risky: str,
    mode_kind: str = "control",
    cost_bps: float = 5.0,
    halflife: int = 126,
    target_ann: float = 0.15,
    leverage: float = 1.5,
    gain: float = 55.0,
    theta: float = 0.6,
    open_loop_n: int = 10,
    rf: pd.Series | None = None,
    cash_column: str = CASH_COLUMN,
) -> pd.Series:
    """Daily net index returns. Weights use information through close t-1
    to earn the return on day t. The series is NaN until the first weight
    has been set.
    """
    if risky not in prices.columns:
        raise RuntimeError(f"adaptlevvol prices missing {risky}")
    px = prices[risky].dropna().sort_index()
    asset = px.pct_change()
    if rf is None:
        rf = dff_daily(px.index)
    rf = rf.reindex(asset.index)
    beta = float(np.exp(-np.log(2.0) / halflife))
    target = target_ann / np.sqrt(252.0)
    sig_asset = _ewma_vol(asset.to_numpy(dtype=float), beta)
    cost_rate = cost_bps / 10000.0
    idx = asset.index
    n = len(idx)
    r_net = np.full(n, np.nan)
    r_gross_hist = np.full(n, np.nan)
    weights = np.full(n, np.nan)
    kappa = 0.0
    w_prev = None
    c_prev = None
    n_weights = 0
    u_ind = 0.0
    k_ind = 0
    one_m = 1.0 - beta

    for i in range(n):
        ra = asset.iloc[i]
        rc = rf.iloc[i]
        gross = np.nan
        if w_prev is not None and np.isfinite(ra) and np.isfinite(rc):
            gross = float(w_prev * ra + c_prev * rc)
            r_gross_hist[i] = gross
            k_ind += 1
            u_ind = one_m * gross * gross + beta * u_ind
        sig_i = sig_asset[i]
        if not np.isfinite(sig_i) or sig_i <= 0 or not np.isfinite(ra):
            continue
        use_control = mode_kind == "control" and n_weights >= open_loop_n and k_ind > 0
        if use_control:
            sig_ind = np.sqrt(u_ind / (1.0 - beta**k_ind))
            if sig_ind <= 0:
                continue
            err = np.log(sig_ind / target)
            raw = float(np.clip(-gain * err, -1.0, 1.0))
            kappa = (1.0 - theta) * raw + theta * kappa
        else:
            kappa = 0.0
        w = min(np.exp(kappa) * target / sig_i, leverage)
        w = float(max(w, 0.0))
        c = 1.0 - w
        cost = 0.0
        if w_prev is not None and np.isfinite(gross):
            denom = 1.0 + gross
            w_drift = (w_prev * (1.0 + ra) / denom) if denom != 0 else w_prev
            cost = cost_rate * abs(w - w_drift)
            r_net[i] = gross - cost
        weights[i] = w
        w_prev, c_prev = w, c
        n_weights += 1
    out = pd.Series(r_net, index=idx, name=mode_kind)
    out.attrs["weights"] = pd.Series(weights, index=idx)
    out.attrs["risky"] = risky
    out.attrs["cash_column"] = cash_column
    return out


class AdaptLevVol(Algo):
    """Closed-loop single-asset volatility control."""

    SELF_LOADING = True

    def __init__(self, mode: str = "ivv_control"):
        super().__init__()
        if mode not in ADAPTLEVVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown adaptlevvol mode: {mode}")
        self.mode = mode
        cfg = ADAPTLEVVOL_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = ADAPTLEVVOL_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = AdaptLevVol(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        """Decision-date IVV and cash weights. No inner shift on B.

        The 5bp cost is not inside the runner's B*(X-1) formula. The net
        series used for the paper comparison is on the result as net_returns.
        """
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            ensure_cache("litscan_20261108_fred.csv")
            prices_daily = load_etf(names_from_tickers(self.tickers))
            rate = dff_daily(prices_daily.index)
        elif "DFF" in prices_daily.columns:
            rate = (pd.to_numeric(prices_daily["DFF"], errors="coerce") / 100.0 / 252.0).shift(1)
        else:
            rate = dff_daily(prices_daily.index)
        risky = self.tickers["risky"]
        cash_column = CASH_COLUMN
        net = compute_returns(prices_daily, risky, rf=rate, cash_column=cash_column, **self.params)
        w = net.attrs["weights"]
        weights = pd.DataFrame({risky: w, cash_column: (1.0 - w).where(w.notna())})
        result = algo_result_from_weights(prices_daily, weights, initial_wealth, cash_simple=rate)
        result.mode = self.mode
        result.net_returns = net
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-10) run() used to wrap the result in a bare
        AdaptLevVolResult object with .returns/.stats but no .B/.X, which
        the runner reads at run_all_strategies.py:1614-1615. The wrapper is
        gone; main() now reads the costed net series off the AlgoResult
        (result.net_returns, set by run_daily_direct) instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print("ADAPTIVE LEVERAGED VOL CONTROL — arXiv 2603.01298, IVV baseline")
    print("Published vol-control 2000-06-08..2024-12-31: ret 8.2% vol 14.9% Sharpe 0.42 MaxDD 37.1%")
    print("Sharpe below is excess of lagged DFF. MaxDD is signed.")
    print("=" * 78)
    risky = ADAPTLEVVOL_MODE_REGISTRY["ivv_control"]["tickers"]["risky"]
    px = load_etf(names_from_tickers(ADAPTLEVVOL_MODE_REGISTRY["ivv_control"]["tickers"]))
    asset = px[risky].dropna().pct_change().dropna()
    paper_asset = asset.loc["2000-06-08":"2024-12-31"]
    print(f"{risky} paper window: " + fmt_perf(perf(paper_asset, rf=dff_daily(paper_asset.index))))
    for mode in ADAPTLEVVOL_MODE_REGISTRY:
        res = AdaptLevVol.from_registry(mode).run(px)
        rets = res.net_returns.dropna()
        paper = rets.loc["2000-06-08":"2024-12-31"]
        print(f"\n{mode} FULL excess:  {fmt_perf(perf(rets))}")
        print(f"{mode} PAPER excess: {fmt_perf(perf(paper, rf=dff_daily(paper.index)))}")
        w = res.net_returns.attrs["weights"].dropna()
        turnover = float(w.diff().abs().sum())
        print(f"  sum |dw| (not annualized) {turnover:.1f}  mean w {w.mean():.3f}  max w {w.max():.3f}")
        for ep in drawdown_episodes(rets.loc["2000-06-08":"2024-12-31"], 3):
            print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()
