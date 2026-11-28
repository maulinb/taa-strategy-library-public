#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Zheli Xiong, "Continuous Timing Signals for Growth-Defensive
    Style Allocation: Factor Attribution, Risk Matching, and
    Out-of-Sample Evidence" (arXiv:2605.20636v2 [q-fin.PM], 29 May 2026).
    PDF saved at docs/literature/growth_defensive_timing_xiong_2026.pdf.
  - Status: RULE REPLICATION of the paper's selected smooth-score policy
    (Section 5-6, config eq. 31). All formulas follow the paper exactly;
    z-score conventions documented under "Our deviations".
  - What we implemented:
    Baskets (fixed equal-weight, daily rebalanced within basket):
      G (growth/tech): QQQ, XLK, VGT, SPYG, VUG.
      D (defensive income/value): SCHD, VYM, VTV, FDVV, COWZ.
    Score inputs (direction-normalized, z = expanding z-score):
      rt  = -z(dTNX21)        rate relief (falling 10Y yield is relief)
      dt  = -z(SPY drawdown)  drawdown depth (deeper = larger)
      vht =  z(VIX pct75)     high-VIX stress (75-day rolling percentile)
      vrt = -z(dVIX21)        VIX relief (falling VIX is relief)
      g126t = z(G-D trailing 126d)  growth extension/crowding
    Softplus (tau=1.0): HighVIX=sp(vht), VIXRelief=sp(vrt),
      LowVIX=sp(-vht), GrowthExt=sp(g126t), RateQuiet=exp(-0.5*rt^2).
    Interactions: i1=rt*vht, i2=HighVIX*VIXRelief,
      i3=GrowthExt*LowVIX, i4=GrowthExt*LowVIX*RateQuiet.
    CoreScore   = 0.50*rt + 0.50*dt
    StressScore = 0.5*z(i1) + 0.5*z(i2)
    CrowdedScore= 0.5*z(i3) + 0.5*z(i4)
    RawScore    = CoreScore + 0.50*StressScore - 0.05*CrowdedScore
    Score^ = expanding z-score of RawScore.
    wG_target = 0.5 + 0.50*tanh(Score^/0.75);  wD = 1 - wG.
    wG = 0.95*wG_prev + 0.05*wG_target  (EWMA smoothing).
    Signals at day-t close, applied day t+1. Cost 10bp on 2*|dW|.
    Aligned window: 2017-06-28 -> 2026-05-15 (paper's main window;
      126-day g126 warmup from 2016-12-21 common start).
    Modes:
      - growthdef_smooth (headline): selected config above.
      - growthdef_5050: static 50/50 G/D benchmark (paper's Table 7).
      - growthdef_100G: 100% G benchmark.
  - Our deviations / choices:
    (a) D1 z-scores: paper says "expanding z-score" for Score^ and
        "direction-normalized" z() for inputs without specifying the
        window. We use expanding z-score with min_periods=252 for ALL
        z() calls (inputs and interactions), computed on data from
        2016-12-21. This is the most literal reading of "expanding".
    (b) D2 "VIXPercentile756": the paper's eq. (5) text is garbled
        ("VIXP ercentile756"). We read it as a 75-day rolling percentile
        rank of VIX. If it meant something else (e.g. 75/6?), the vht
        input differs.
    (c) D3 SPY drawdown uses expanding max from 2016-12-21.
    (d) D4 TNX from Yahoo ^TNX (data/tnx_daily.csv, pulled 2026-10-18);
        paper uses Moomoo QFQ; economically identical series.
    (e) D5 Daily (not monthly) signals per the paper; the repo's monthly
        convention is noted but the paper's method is daily.
    (f) D6 We do NOT implement the bond/credit extension (Section 11);
        core equity style-timing only, per the brief.
  - Validation: paper Table 6/7 selected config (10bp):
    19.24% CAGR, Sharpe 1.01, MaxDD -31.63%, turnover 469.67%,
    avg G 45.06% (2017-06-28 -> 2026-05-15). Our numbers: see WHERE TO
    FIND RESULTS.

ALGORITHM INTUITION:
  Growth vs defensive is a style bet, not alpha. The question is WHEN to
  lean which way. Four macro intuitions, all smoothed (no hard
  thresholds): (1) rate relief (falling yields help long-duration growth);
  (2) drawdown depth (deep selloffs precede rebounds, favor risk);
  (3) VIX stress relief (panic fading favors growth re-entry); (4) a
  crowding penalty (when growth already ripped for 126 days into calm
  VIX, fade it). The tanh maps the score to a bounded tilt (±50%), and
  EWMA keeps turnover from exploding.

WHEN IT WORKS:
  Rate-cutting cycles with growth leadership (2019, 2023-2024): rate
  relief + VIX relief stack toward growth. Post-crash rebounds (2020):
  drawdown depth + VIX relief fire together. The paper's post-2022
  window shows the value: 15.30% vs 15.45% for 100% G with far less
  drawdown (-19.89% vs -33.92%).

WHEN IT DOESN'T:
  Growth crashes the score doesn't see coming (2022 rate shock: -9.53%
  vs -30.61% for 100% G — better, but still a loss). Choppy directionless
  markets: the score whipsaws and turnover (470%/yr) eats the edge at
  higher costs. The paper is honest: 100% G wins raw CAGR in strong
  growth samples.

PAPER-UNIQUE ITEMS:
  - Continuous smooth score (softplus + tanh + EWMA) instead of
    regime labels or if-then rules.
  - The crowding penalty (i3, i4): long growth after it already ran is
    penalized, especially into calm VIX and quiet rates.
  - Factor attribution FIRST (G-D is -0.552 HML, 0.273 MKT): the paper
    frames it as style timing, not alpha discovery.
  - Honest benchmarking: vol-matched 100% G beats it on Sharpe-adjusted
    terms in some windows; the claim is risk-adjusted efficiency, not
    dominance.

DRAWDOWN ANATOMY:
  (From the paper's Tables 7/10/11.)
  1. 2022 rate shock: -9.53% (policy) vs -30.61% (100% G). Rate relief
     went negative (rising yields), crowding penalty fired — the score
     de-risked growth into the crash. Mechanism: rt deeply negative.
  2. 2020 COVID: defensive basket D drew down more than expected;
     policy still navigated via drawdown-depth + VIX-relief.
  3. 2018 Q4: moderate stress; score's stress-relief terms cushioned.
  Lesson: the score's value is drawdown mitigation, not return
  maximization — it gives up upside in raging growth tapes (2023:
  +29.38% vs +48.31% for 100% G).

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (growthdef entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_growthdef.py

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The z-score
  conventions (D1) and VIX-percentile reading (D2) are the two fragile
  assumptions — any change re-runs validation. Mark "needs review" over
  wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Explicit data sources (self-loading; declare-then-use exempt).
# TNX (^TNX daily yield) auto-builds via data/pull_tnx_daily.py on first use.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["tnx_daily.csv"],
}

G_ETFS = ["QQQ", "XLK", "VGT", "SPYG", "VUG"]
D_ETFS = ["SCHD", "VYM", "VTV", "FDVV", "COWZ"]

# Selected config: paper eq. (31).
ALPHA = 0.50
LAM_S = 0.50
LAM_C = 0.05
MAX_TILT = 0.50
TAU_W = 0.75
ETA = 0.05
SOFTPLUS_TAU = 1.0
COST_BPS = 0.0010  # 10bp on 2*|dW|

COMMON_START = "2016-12-21"  # paper's common G/D source start
ALIGN_START = "2017-06-28"  # 126-trading-day warmup for g126
ALIGN_END = "2026-05-15"  # paper's main window end
Z_MINP = 63  # min periods for expanding z-scores (3 months;
# paper's "expanding" is unspecified; 63 keeps the
# aligned window close to 2017-06-28)


def _load_data():
    """Daily closes: G/D ETFs, SPY, VIX from repo panel; TNX from CSV."""
    tickers = G_ETFS + D_ETFS + ["SPY", "^VIX"]
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    px = df.replace(0, np.nan).ffill()
    tnx_path = ensure_cache("tnx_daily.csv")
    tnx = pd.read_csv(tnx_path, parse_dates=["Date"]).set_index("Date").sort_index()
    tnx = tnx[~tnx.index.duplicated(keep="first")]
    return px, tnx["^TNX"].reindex(px.index).ffill()


def _zexp(s: pd.Series, minp: int = Z_MINP) -> pd.Series:
    """Expanding z-score."""
    m = s.expanding(min_periods=minp).mean()
    sd = s.expanding(min_periods=minp).std()
    return (s - m) / sd.replace(0, np.nan)


def _softplus(x, tau: float = SOFTPLUS_TAU):
    return tau * np.log1p(np.exp(np.clip(x / tau, -50, 50)))


def compute_scores(px: pd.DataFrame, tnx: pd.Series):
    """Return (wG_target_raw, diagnostics) indexed by date."""
    # Basket returns (equal-weight, daily).
    g_ret = px[G_ETFS].pct_change(fill_method=None).mean(axis=1, skipna=False)
    d_ret = px[D_ETFS].pct_change(fill_method=None).mean(axis=1, skipna=False)
    # Require full baskets (COWZ starts 2016-12-21).
    valid = px[G_ETFS + D_ETFS].notna().all(axis=1)
    g_ret = g_ret.where(valid)
    d_ret = d_ret.where(valid)

    spy = px["SPY"]
    vix = px["^VIX"].ffill()

    # --- Inputs (paper eq. 3-7) ---
    d_tnx21 = tnx.diff(21)
    rt = -_zexp(d_tnx21)  # rate relief
    dd = spy / spy.expanding().max() - 1.0  # <= 0
    dt = -_zexp(dd)  # drawdown depth
    vix_pct75 = vix.rolling(75, min_periods=50).rank(pct=True)
    vht = _zexp(vix_pct75)  # high-VIX stress
    d_vix21 = vix.diff(21)
    vrt = -_zexp(d_vix21)  # VIX relief
    gd_126 = (1.0 + (g_ret - d_ret)).rolling(126, min_periods=120).apply(np.prod, raw=True) - 1.0
    g126t = _zexp(gd_126)  # growth extension

    # --- Smooth components (eq. 9-13) ---
    high_vix = _softplus(vht)
    vix_relief = _softplus(vrt)
    low_vix = _softplus(-vht)
    growth_ext = _softplus(g126t)
    rate_quiet = np.exp(-0.5 * rt**2)

    # --- Interactions (eq. 14-17) ---
    i1 = rt * vht
    i2 = high_vix * vix_relief
    i3 = growth_ext * low_vix
    i4 = growth_ext * low_vix * rate_quiet

    # --- Scores (eq. 18-21) ---
    core = ALPHA * rt + (1 - ALPHA) * dt
    stress = 0.5 * _zexp(i1) + 0.5 * _zexp(i2)
    crowded = 0.5 * _zexp(i3) + 0.5 * _zexp(i4)
    raw = core + LAM_S * stress - LAM_C * crowded

    score_hat = _zexp(raw)
    wG_target = 0.5 + MAX_TILT * np.tanh(score_hat / TAU_W)
    wG_target = wG_target.clip(0, 1)

    diag = pd.DataFrame(
        {
            "rt": rt,
            "dt": dt,
            "vht": vht,
            "vrt": vrt,
            "g126t": g126t,
            "raw": raw,
            "score_hat": score_hat,
            "wG_target": wG_target,
        }
    )
    return wG_target, diag, g_ret, d_ret


def run_policy(
    wG_target: pd.Series, g_ret: pd.Series, d_ret: pd.Series, start: str = ALIGN_START, end: str = ALIGN_END
):
    """EWMA smoothing, T+1 execution, 10bp costs. Return (equity, stats)."""
    w = wG_target.loc[start:end].dropna()
    g = g_ret.loc[w.index]
    d = d_ret.loc[w.index]
    # EWMA on realized weights.
    w_sm = pd.Series(np.nan, index=w.index)
    prev = 0.5
    for t, wt in w.items():
        prev = (1 - ETA) * prev + ETA * wt
        w_sm[t] = prev
    # T+1: signal at t close applies from t+1.
    w_exec = w_sm.shift(1)
    port = w_exec * g + (1 - w_exec) * d
    turnover = (w_sm - w_sm.shift(1)).abs().shift(1).fillna(0.0)
    # Paper eq. (24): Cost = 2|dW| * 10bp.
    port = port - 2 * turnover * 0.0010
    port = port.fillna(0.0)
    equity = (1.0 + port).cumprod()
    # Trim leading warmup zeros (no zero-filling through warmup).
    nz = port.abs()
    if (nz > 0).any():
        first = nz[nz > 0].index.min()
        equity = equity.loc[first:]
        port = port.loc[first:]
    return equity, port, w_sm


GROWTHDEF_MODE_REGISTRY = {
    "growthdef_smooth": {
        "label": "Xiong smooth-score growth/defensive timing (headline, selected config)",
        "kind": "smooth",
        "tickers": {"G": G_ETFS, "D": D_ETFS, "vix": "^VIX", "tnx": "^TNX", "spy": "SPY"},
        "citation": (
            "Xiong (arXiv:2605.20636, 2026), selected smooth-score policy "
            "(eq.31): 50% max tilt. Paper Table 7 (10bp, 2017-06-28 -> "
            "2026-05-15): 19.24% CAGR, Sharpe 1.01, MaxDD -31.63%."
        ),
    },
    "growthdef_5050": {
        "label": "Static 50/50 G/D benchmark",
        "kind": "5050",
        "tickers": {"G": G_ETFS, "D": D_ETFS},
        "citation": "Paper Table 7 benchmark: 17.12% CAGR, Sharpe 0.91.",
    },
    "growthdef_100G": {
        "label": "100% G benchmark",
        "kind": "100G",
        "tickers": {"G": G_ETFS},
        "citation": "Paper Table 7 benchmark: 21.34% CAGR, Sharpe 0.94.",
    },
}

MODE_REGISTRY = GROWTHDEF_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GrowthDef": ["growthdef_smooth", "growthdef_5050", "growthdef_100G"]}


class GrowthDef(Algo):
    """Xiong (2026) continuous smooth-score growth/defensive allocation."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # daily data (declare-then-use exempt).
    SELF_LOADING = True

    def __init__(self, kind: str = "smooth", mode: str = "growthdef_smooth", **kwargs):
        super().__init__(min_history_days=252 * 2, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GrowthDef":
        key = mode if mode in GROWTHDEF_MODE_REGISTRY else mode.lower()
        if key not in GROWTHDEF_MODE_REGISTRY:
            raise ValueError(f"Unknown growthdef mode: {mode}")
        cfg = GROWTHDEF_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return GrowthDef(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px, tnx = _load_data()
        wG_target, diag, g_ret, d_ret = compute_scores(px, tnx)
        if self.kind == "smooth":
            equity, port, w_sm = run_policy(wG_target, g_ret, d_ret)
        elif self.kind == "5050":
            w = pd.Series(0.5, index=g_ret.loc[ALIGN_START:ALIGN_END].index)
            port = 0.5 * g_ret.loc[w.index] + 0.5 * d_ret.loc[w.index]
            port = port.fillna(0.0)
            equity = (1.0 + port).cumprod()
            w_sm = w
        else:  # 100G
            port = g_ret.loc[ALIGN_START:ALIGN_END].fillna(0.0)
            equity = (1.0 + port).cumprod()
            w_sm = pd.Series(1.0, index=port.index)
        nz = port.abs()
        if (nz > 0).any():
            first = nz[nz > 0].index.min()
            equity = equity.loc[first:]
            port = port.loc[first:]
            w_sm = w_sm.loc[first:]
        # Runner interface: AlgoResult(X=price relatives, B=weights).
        # B has G/D columns; runner applies B.shift(1).
        idx = w_sm.index
        B = pd.DataFrame({"G": w_sm, "D": 1.0 - w_sm}, index=idx).fillna(0.0)
        X = pd.DataFrame(
            {
                "G": (1.0 + g_ret.reindex(idx)).fillna(1.0),
                "D": (1.0 + d_ret.reindex(idx)).fillna(1.0),
            },
            index=idx,
        )
        res = AlgoResult(X, B)
        res._diag = diag
        res._equity = equity
        return res


__all__ = ["GrowthDef", "GROWTHDEF_MODE_REGISTRY", "MODE_REGISTRY", "compute_scores"]


def _stats(equity: pd.Series):
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    cagr = float(s["CAGR"])
    sharpe = float(s["Sharpe"])
    dd = float(s["MaxDD"])
    return cagr, sharpe, dd


if __name__ == "__main__":
    for mname in GROWTHDEF_MODE_REGISTRY:
        algo = GrowthDef.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        print(
            f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}  "
            f"({out['equity'].index[0].date()} -> "
            f"{out['equity'].index[-1].date()})"
        )
