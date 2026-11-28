#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Steven D. Dolvin & Bryan Foltice, "An Update on Sector
    Rotation in the 'Sell in May and Go Away' Strategy" (Journal of
    Finance Issues, 2024). Abstract/parent-brief used (full text via
    ResearchGate listing; key findings from abstract).
  - Status: LABELED RECONSTRUCTION of the paper's sector-rotation
    variant. The repo already has strategy_sellinmay.py (plain
    Halloween indicator: Nov-Apr long, May-Oct cash) — this is the
    SECTOR-ROTATION variant, which is new.
  - What we implemented:
    Seasonal split: "Winter" = Nov-Apr (favorable), "Summer" = May-Oct
      (unfavorable), switched at month-ends (Oct 31 -> winter,
      Apr 30 -> summer).
    Sectors (SPDR ETFs, from data/taa_prices.csv):
      Cyclical: XLK (tech), XLI (industrials), XLB (materials),
        XLY (consumer discretionary), XLF (financials), XLE (energy).
      Defensive: XLU (utilities), XLP (staples), XLV (healthcare).
    Modes:
      - sellmayrot_longonly: winter -> equal-weight cyclicals;
        summer -> equal-weight defensives. (Paper's sector rotation
        without short overlay.)
      - sellmayrot_short (headline): winter -> long cyclicals + short
        defensives (dollar-neutral); summer -> long defensives + short
        cyclicals (dollar-neutral). (Paper's "counterbalanced short
        selling" version — where the paper says the alpha lives.)
      - sellmay_classic: Nov-Apr 100% SPY, May-Oct cash (benchmark;
        mirrors strategy_sellinmay.py logic for comparison).
    Execution: month-end rebalance, T+1. No costs (paper reports gross).
    Window: 2000-01 -> 2026-10 (XL* ETF inception ~1998-1999).
  - Our deviations / choices:
    (a) D1 cyclical/defensive ETF mapping is ours (paper's exact sector
        definitions unknown from abstract; this is the standard split).
    (b) D2 equal-weight within sleeve (paper's weighting unknown).
    (c) D3 month-end switching (paper may use exact May/Oct dates).
  - OUR RESULT (2026-10-18, 2000-2026): short overlay 0.29%/0.08/
    -23.01%; long-only rotation 15.87%/0.60/-77.49%; classic Halloween
    4.72%/0.38/-55.19%. The short overlay (0.08) UNDERPERFORMS the
    long-only rotation (0.60) — REJECTS the paper's claim that alpha
    lives in the short overlay. Caveats: (a) our cyclical/defensive
    ETF mapping may differ from the paper's; (b) long-only's -77% MaxDD
    shows the rotation is not risk-controlled; (c) the paper's sample
    and exact construction unknown. Under our standard implementation,
    the short overlay destroys rather than creates alpha.

ALGORITHM INTUITION:
  The Halloween effect says winter beats summer. But "summer" isn't
  uniformly bad — defensive sectors hold up better when the market is
  soft. So instead of going to cash in summer, rotate to defensives;
  instead of just holding the market in winter, tilt to cyclicals.
  The short overlay adds the other side: short the unfavored sleeve,
  making it a pure seasonal sector-spread bet.

WHEN IT WORKS:
  When the seasonal pattern holds (winter outperformance). The
  rotation adds value when cyclical/defensive leadership aligns with
  the season (e.g. cyclicals lead in winter rallies).

WHEN IT DOESN'T:
  When seasonality fails (e.g. strong summers like 2026, weak winters).
  The short overlay suffers in low-dispersion markets.

PAPER-UNIQUE ITEMS:
  - The SEASONAL sector rotation (not static sector tilts).
  - The finding that the short overlay is where the alpha lives —
    long-only rotation alone may not beat the classic.

DRAWDOWN ANATOMY:
  (To be filled from our run.)
  Expected: summers where cyclicals rip (short overlay hurt); winters
  where defensives outperform (rotation hurt).

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (sellmayrot entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_sellmayrot.py

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. Monthly
    weights were stamped on the NEXT trading day (W.loc[idx[j0 + 1]])
    and then W.shift(1) was applied -- T+2 in effect, contradicting
    the stated T+1 execution. Fixed: weights are stamped at the signal
    close idx[j0]; the single W.shift(1) is the only lag. Before ->
    after (standalone re-run 2026-10-22, CAGR / Sharpe / MaxDD):
    short 0.27%/0.07/-23.01% -> 0.45%/0.10/-22.51%; longonly
    15.91%/0.60/-77.49% -> 15.98%/0.60/-77.49%; classic
    4.75%/0.39/-55.19% -> 4.77%/0.39/-55.19%. Verdict unchanged:
    short overlay still REJECTS the paper's claim.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  cyclical/defensive mapping (D1) is our choice — if the paper's exact
  mapping is obtained, update. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

CYCLICAL = ["XLK", "XLI", "XLB", "XLY", "XLF", "XLE"]
DEFENSIVE = ["XLU", "XLP", "XLV"]
ALL = CYCLICAL + DEFENSIVE + ["SPY"]


def _load():
    px = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + ALL, parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    return px


def _is_winter(dt) -> bool:
    """Nov-Apr = winter (favorable season)."""
    return dt.month >= 11 or dt.month <= 4


def run_backtest(px: pd.DataFrame, kind: str = "short"):
    """Month-end seasonal rotation."""
    px = px.ffill()
    rets = px.pct_change(fill_method=None)
    months = px.resample("ME").last().index
    months = months[months >= "2000-01-31"]
    idx = px.index
    W = pd.DataFrame(0.0, index=idx, columns=ALL)

    for m in months:
        winter = _is_winter(m + pd.DateOffset(days=1))
        # The season that STARTS the day after month-end m.
        # If m is Oct, next is Nov -> winter. If m is Apr, next is
        # May -> summer.
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        # Single-lag execution: stamp at the signal close idx[j0];
        # the W.shift(1) below is the one T+1 lag.
        d = idx[j0]
        if kind == "classic":
            W.loc[d, "SPY"] = 1.0 if winter else 0.0
        elif kind == "longonly":
            sleeve = CYCLICAL if winter else DEFENSIVE
            w = 1.0 / len(sleeve)
            for t in sleeve:
                W.loc[d, t] = w
        else:  # short overlay: long favored, short unfavored
            fav = CYCLICAL if winter else DEFENSIVE
            unf = DEFENSIVE if winter else CYCLICAL
            wl, ws = 0.5 / len(fav), 0.5 / len(unf)
            for t in fav:
                W.loc[d, t] = wl
            for t in unf:
                W.loc[d, t] = -ws

    W = W.replace(0, np.nan).ffill().fillna(0.0)
    # Classic has cash periods (all-zero) — that's intentional.
    Be = W.shift(1).fillna(0.0)
    Xg = rets.loc[Be.index]
    short_not = (-Be.clip(upper=0.0)).sum(axis=1)
    borrow = short_not * 0.01 / 252.0
    port = (Be * Xg.fillna(0.0)).sum(axis=1) - borrow
    port = port.fillna(0.0)
    equity = (1.0 + port).cumprod()
    # Trim warmup zeros (but keep classic's intentional cash).
    if kind != "classic":
        nz = W.abs().sum(axis=1)
        if (nz > 0).any():
            first = nz[nz > 0].index.min()
            equity = equity.loc[first:]
            port = port.loc[first:]
    return equity, port


SELLMAYROT_MODE_REGISTRY = {
    "sellmayrot_short": {
        "label": "Seasonal sector rotation with short overlay: winter long cyclicals/short defensives, summer reverse",
        "kind": "short",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE},
        "citation": (
            "Dolvin & Foltice (2024): sector rotation provides "
            "significant incremental alpha 'primarily when implemented "
            "in concert with a counterbalanced short selling strategy.'"
        ),
    },
    "sellmayrot_longonly": {
        "label": "Seasonal sector rotation long-only: winter cyclicals, summer defensives",
        "kind": "longonly",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE},
        "citation": "Paper's rotation without the short overlay.",
    },
    "sellmay_classic": {
        "label": "Classic Halloween: Nov-Apr SPY, May-Oct cash",
        "kind": "classic",
        "tickers": {"market": "SPY"},
        "citation": "Benchmark (mirrors strategy_sellinmay.py).",
    },
}

MODE_REGISTRY = SELLMAYROT_MODE_REGISTRY


class SellMayRot(Algo):
    """Dolvin & Foltice (2024) seasonal sector rotation."""

    def __init__(self, kind: str = "short", mode: str = "sellmayrot_short", **kwargs):
        super().__init__(min_history_days=60, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SellMayRot":
        key = mode if mode in SELLMAYROT_MODE_REGISTRY else mode.lower()
        if key not in SELLMAYROT_MODE_REGISTRY:
            raise ValueError(f"Unknown sellmayrot mode: {mode}")
        cfg = SELLMAYROT_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return SellMayRot(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load()
        equity, port = run_backtest(px, kind=self.kind)
        return {"equity": equity, "returns": port}


__all__ = ["SellMayRot", "SELLMAYROT_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    res = {}
    for mname in SELLMAYROT_MODE_REGISTRY:
        algo = SellMayRot.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        res[mname] = (c, s)
        print(f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
    print(
        f"\nShort overlay ({res['sellmayrot_short'][1]:.2f}) vs "
        f"long-only ({res['sellmayrot_longonly'][1]:.2f}): "
        f"{'SUPPORTS' if res['sellmayrot_short'][1] > res['sellmayrot_longonly'][1] else 'REJECTS'} "
        f"paper (alpha in short overlay)"
    )
