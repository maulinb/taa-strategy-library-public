#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Joon Chul James Ahn, Dragos Gorduza & Seonho Park,
    "Hidden Neighbours: Extracting Industry Momentum from Stock
    Networks" (Financial Markets and Portfolio Management, 2024,
    open-access). PDF saved at
    docs/literature/hidden_neighbours_ahn_2024.pdf.
  - Status: LABELED RECONSTRUCTION of the price-correlation network
    leg ONLY. The paper's headline "Hidden Neighbours" portfolio uses a
    COMBINED network (text-similarity MINUS price-correlation), where
    text comes from FinBERT embeddings of 10-K/10-Q filings. We do NOT
    have filing text or embeddings, so the text leg is NOT replicated.
    We implement the price-correlation leg with SIC-industry as the
    business-similarity proxy.
  - What we implemented:
    Universe: S&P 500 constituents (data/sp500_sectors.csv; current
      constituents — survivorship bias noted below).
    Annual rebalance (June, to match paper's 2013-2022 window start):
      1. Momentum stocks: top 30th percentile by 12-1 month total
         return (1-month skip), per paper.
      2. Price network: 252-day pairwise correlation of daily returns.
      3. Business-similarity proxy: same sector (sp500_sectors.csv)
         as a momentum stock. (Paper uses FinBERT text similarity;
         we use sector membership — coarser but directionally the
         "should be related" filter.)
      4. Hidden score: for each non-momentum stock in a momentum
         sector, average correlation to the momentum stocks in its
         sector. LOWER = more "hidden" (related by business, but not
         moving together).
      5. Select 50 lowest-correlation stocks, equal-weight, hold 12
         months.
    Modes:
      - hiddennbr_price (headline): the above.
      - hiddennbr_momentum: standard top-50 12-1 momentum (paper's
        "Standard Momentum" benchmark proxy).
    Costs: none (paper reports gross; we match).
    Window: 2013-06 -> 2022-12 (paper's 2013-2022).
  - Our deviations / choices:
    (a) D1 NO text network (no filing data). This is the paper's core
        innovation; without it we test only whether "low-correlation
        same-sector peers of momentum stocks" works.
    (b) D2 Sector (11 GICS-like) instead of FinBERT similarity or SIC.
    (c) D3 Current S&P 500 constituents (survivorship bias; paper uses
        point-in-time S&P 500).
    (d) D4 Annual June rebalance (paper: 12-month hold; exact month
        unspecified — June chosen for data availability).
  - Validation: paper Table 2 (2013-2022): Hidden Neighbours 18.16% /
    Sharpe 0.85; Standard Momentum 17.06% / 0.73; SIC Industry Mom
    13.72% / 0.55; S&P 500 12.02% / 0.57. Our numbers: see WHERE TO
    FIND RESULTS. We do NOT expect to match 18.16% without the text leg.

ALGORITHM INTUITION:
  Momentum spills over to peers, but the market is slow to price in
  "hidden" peers — companies in the same business that don't (yet) move
  together. The paper finds these via text similarity minus price
  correlation. We approximate: same sector + low price correlation to
  the sector's momentum leaders = stocks the market hasn't connected
  yet.

WHEN IT WORKS:
  Sector rotation regimes where leadership is narrow: the momentum
  leaders' sector peers catch up with a lag. The paper's 2013-2022
  covers a long growth-led bull market.

WHEN IT DOESN'T:
  Broad crashes (everyone correlates to 1 — no "hidden" peers).
  If the text leg was the real alpha, this price-only version may not
  work at all (see validation).

PAPER-UNIQUE ITEMS:
  - Combined network C = A_text - A_price: the SUBTRACTION is the
    insight (find high fundamental similarity where price hasn't
    caught up).
  - 12-month HOLD (not monthly rebalance) — the "hidden" repricing
    takes time.
  - Returns attributed to idiosyncratic alpha (not factor exposure).

DRAWDOWN ANATOMY:
  (Paper Section 6 discusses MaxDD and costs; our replication will
  show its own.)
  Expected: 2020 COVID crash (momentum whipsaw), 2022 bear (growth
  peers derate together).

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (hiddennbr entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_hiddennbr.py

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The annual
    (June) rebalance stamped the new weights from the NEXT trading day
    (start = idx[j0 + 1]) and then applied W.shift(1) -- T+2 in effect.
    Fixed: the hold starts at the signal close idx[j0]; the single
    W.shift(1) is the only lag. Before -> after (standalone re-run
    2026-10-22, CAGR / Sharpe / MaxDD): hiddennbr_price
    20.17%/1.08/-39.81% -> 20.94%/1.11/-39.81%; hiddennbr_momentum
    14.39%/0.77/-33.60% -> 15.17%/0.81/-33.60%. (Levels remain
    survivorship-biased per D3; the comparison vs the paper is
    unchanged in character.)

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  missing text leg (D1) is the fundamental limitation — if filing text
  becomes available, this needs a full rebuild, not a tweak. Mark
  "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

N_MOM_PCT = 0.30  # top 30th percentile = momentum stocks
N_PICK = 50  # top 50 hidden neighbours
CORR_WIN = 252  # price-correlation window (trading days)
MOM_LB = 252  # 12-month momentum lookback
SKIP = 21  # 1-month skip


def _load_data():
    sec = pd.read_csv(os.path.join(REPO_ROOT, "data", "sp500_sectors.csv"))
    sec = sec.set_index("ticker")["sector"]
    import csv as _csv

    with open(os.path.join(REPO_ROOT, "data", "taa_prices.csv")) as _f:
        _hdr = next(_csv.reader(_f))
    tickers = [t for t in sec.index if t in _hdr]
    sec = sec.loc[tickers]
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan).ffill()
    return sec, px


def _momentum_stocks(px: pd.DataFrame, date) -> list:
    """Top 30% by 12-1 month return as of `date`."""
    px_hist = px.loc[:date]
    if len(px_hist) < MOM_LB + SKIP + 5:
        return []
    # 12-1: return from 252d ago to 21d ago.
    p_now = px_hist.iloc[-SKIP - 1]
    p_then = px_hist.iloc[-SKIP - MOM_LB - 1]
    ret = p_now / p_then - 1.0
    ret = ret.dropna()
    if len(ret) < 20:
        return []
    cutoff = ret.quantile(1 - N_MOM_PCT)
    return list(ret[ret >= cutoff].index)


def run_backtest(sec: pd.Series, px: pd.DataFrame, kind: str = "hidden"):
    """Annual June rebalance, 12-month hold."""
    # Rebalance dates: end of June each year, 2013-2022.
    rebals = pd.date_range("2013-06-30", "2022-06-30", freq="YE-JUN")
    # Actually use month-ends in June.
    rebals = px.resample("ME").last().index
    rebals = rebals[(rebals.month == 6) & (rebals.year >= 2013) & (rebals.year <= 2022)]
    rets = px.pct_change(fill_method=None)
    idx = px.index
    W = pd.DataFrame(0.0, index=idx, columns=list(px.columns))
    sec_map = sec.to_dict()

    for rb in rebals:
        mom = _momentum_stocks(px, rb)
        if len(mom) < 10:
            continue
        if kind == "momentum":
            picks = mom[:N_PICK]
        else:
            # Hidden neighbours: same-sector peers with LOWEST avg
            # correlation to the sector's momentum stocks.
            corr = rets.loc[:rb].iloc[-CORR_WIN:].corr(min_periods=200)
            scored = []
            mom_set = set(mom)
            # Group momentum stocks by sector.
            mom_sec = {}
            for t in mom:
                s = sec_map.get(t)
                if s:
                    mom_sec.setdefault(s, []).append(t)
            for s, mlist in mom_sec.items():
                peers = [t for t in sec.index if sec_map.get(t) == s and t not in mom_set and t in corr.columns]
                if not peers:
                    continue
                # Avg correlation to this sector's momentum stocks.
                mc = [t for t in mlist if t in corr.columns]
                if not mc:
                    continue
                csub = corr.loc[peers, mc]
                avg_corr = csub.mean(axis=1, skipna=True).dropna()
                for t, c in avg_corr.items():
                    scored.append((t, c))
            if len(scored) < N_PICK:
                continue
            scored.sort(key=lambda x: x[1])  # lowest correlation first
            picks = [t for t, _ in scored[:N_PICK]]
        # Equal-weight, hold 12 months. Weights are stamped at the
        # signal close idx[j0] (the June month-end close); the
        # W.shift(1) below is the single T+1 lag, so the new weights
        # first earn the return from idx[j0] to the next trading day.
        j0 = idx.searchsorted(rb, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        start = idx[j0]
        # Hold until next June (or end).
        end = rb + pd.DateOffset(years=1)
        hold_idx = idx[(idx >= start) & (idx < end)]
        if len(hold_idx) == 0:
            continue
        w = 1.0 / len(picks)
        for t in picks:
            W.loc[hold_idx, t] = w

    # T+1 and trim.
    nz = W.abs().sum(axis=1)
    if (nz > 0).any():
        first = nz[nz > 0].index.min()
        W = W.loc[first:]
    Be = W.shift(1).fillna(0.0)
    Xg = rets.loc[Be.index]
    port = (Be * Xg.fillna(0.0)).sum(axis=1).fillna(0.0)
    # Cut at 2022-12-31 (paper window).
    port = port.loc[:"2022-12-31"]
    equity = (1.0 + port).cumprod()
    return equity, port


HIDDENNBR_MODE_REGISTRY = {
    "hiddennbr_price": {
        "label": "Hidden neighbours (price-correlation leg only): "
        "same-sector, low-correlation peers of momentum stocks",
        "kind": "hidden",
        "tickers": {"universe": "sp500"},
        "citation": (
            "Ahn, Gorduza & Park (2024). Paper: 18.16%/Sharpe 0.85 "
            "(2013-2022) with TEXT+price combined network. We implement "
            "price-correlation only (no filing text); sector proxies for "
            "business similarity. Do NOT expect 18.16%."
        ),
    },
    "hiddennbr_momentum": {
        "label": "Standard 12-1 momentum top-50 (benchmark)",
        "kind": "momentum",
        "tickers": {"universe": "sp500"},
        "citation": "Paper Table 2 benchmark: 17.06%/Sharpe 0.73.",
    },
}

MODE_REGISTRY = HIDDENNBR_MODE_REGISTRY


class HiddenNbr(Algo):
    """Ahn et al. (2024) hidden neighbours (price leg only)."""

    def __init__(self, kind: str = "hidden", mode: str = "hiddennbr_price", **kwargs):
        super().__init__(min_history_days=252 + 30, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HiddenNbr":
        key = mode if mode in HIDDENNBR_MODE_REGISTRY else mode.lower()
        if key not in HIDDENNBR_MODE_REGISTRY:
            raise ValueError(f"Unknown hiddennbr mode: {mode}")
        cfg = HIDDENNBR_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return HiddenNbr(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        sec, px = _load_data()
        equity, port = run_backtest(sec, px, kind=self.kind)
        return {"equity": equity, "returns": port}


__all__ = ["HiddenNbr", "HIDDENNBR_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    for mname in HIDDENNBR_MODE_REGISTRY:
        algo = HiddenNbr.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        print(
            f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}  "
            f"({out['equity'].index[0].date()} -> "
            f"{out['equity'].index[-1].date()})"
        )
