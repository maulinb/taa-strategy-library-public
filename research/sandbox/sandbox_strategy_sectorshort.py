#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Alexander Uyar, "Stock Selection within Sectors:
    Sector-specific Screening Models, Out-of-sample Evaluation, and
    Economic Value" (SSRN 7042599, July 2026). 38 pages.
    SSRN abstract: https://ssrn.com/abstract=7042599 (PDF
    download-blocked; abstract + parent brief used).
  - Status: LABELED RECONSTRUCTION of the paper's core finding (short
    interest as the dominant within-sector signal). The paper tests 25
    characteristics and 11 models; we implement ONLY the short-interest
    signal, which the paper identifies as "the most pervasive and
    decay-resistant signal."
  - What we implemented:
    Universe: S&P 500 constituents with GICS-style sector mapping
      (data/sp500_sectors.csv, 504 stocks).
    Signal: FINRA daily short sale volume (data/finra_shortinterest.parquet,
      2010+). For each stock, compute the 20-day mean short volume;
      z-score it vs its own 252-day history to normalize for liquidity.
      Higher z = more heavily shorted = bearish.
      THIS IS A DATA SUBSTITUTION: the paper uses Compustat short
      interest (shares short / shares outstanding, monthly). We use
      FINRA short sale VOLUME (daily flow, not outstanding stock).
      Direction should match (more shorting = bearish) but levels differ.
    Monthly rebalance (month-end):
      Within each sector, rank stocks by short-volume z-score.
      - sectorshort_ls (headline): long bottom tercile (least shorted),
        short top tercile (most shorted), equal-weight within tercile,
        dollar-neutral across the book.
      - sectorshort_longonly: long bottom tercile only (100% long).
    Execution: month-end signal -> next trading day close (T+1).
    Costs: 10bp per one-way turnover (our assumption; paper reports
      "realistic costs" for an IR 0.80 long-only).
    Window: 2011-01 -> 2026-10 (FINRA from 2010-01, need 1yr z warmup).
  - Our deviations / choices:
    (a) D1 short VOLUME (flow) vs paper's short INTEREST (stock).
        Labeled substitution; direction consistent.
    (b) D2 single signal only (paper: 25 characteristics, fixed-weight
        composites). We test whether the headline signal alone works.
    (c) D3 terciles within sector (paper: "long-short tercile books").
    (d) D4 10bp costs our assumption.
  - Validation: paper: long-short tercile books earn factor-spanning
    alphas (t~2.7-2.9); long-only net IR 0.80. OUR RESULT (2026-10-18):
    sectorshort_ls: -4.24% CAGR / -0.78 Sharpe (NEGATIVE — signal does
    not replicate with FINRA volume proxy); sectorshort_longonly:
    50.39% CAGR is SURVIVORSHIP BIAS (current S&P 500 constituents
    only; losers that left the index are missing), not a valid number.
    Verdict: NEGATIVE — cannot validate. The FINRA short-VOLUME (flow)
    proxy does not capture the paper's Compustat short-INTEREST (stock)
    signal, and the universe is survivorship-biased. Do not use these
    numbers.

ALGORITHM INTUITION:
  Short sellers are informed (or think they are). When a stock is heavily
  shorted relative to its own history AND relative to its sector peers,
  the market is telling you something is wrong. Within a sector, this is
  cleaner than across sectors (a utility and a tech stock have different
  natural short-interest baselines). Buy the least-shorted, short the
  most-shorted, sector by sector.

WHEN IT WORKS:
  Stress periods and drawdowns: the paper finds "the payoff to selection
  rises monotonically with drawdown probability" — when the market is
  worried, short sellers' information matters more. Also works in
  normal markets as a steady idiosyncratic alpha.

WHEN IT DOESN'T:
  Short squeezes (2021 meme episode): heavily-shorted stocks rip higher,
  the short leg gets carried out. Low-dispersion markets where
  short interest doesn't differentiate.

PAPER-UNIQUE ITEMS:
  - Sector-SPECIFIC: the signal is ranked WITHIN sector, not across the
    market. Cross-sector short interest is meaningless (different
    baselines).
  - "Favourable zone is frequently an interior zone rather than an
    extreme" — but for short interest, the paper finds monotonic
    (more short = worse), so terciles are appropriate.
  - Walk-forward + FDR control: the paper's credibility comes from
    pre-registration and multiple-testing discipline, not just backtest.

DRAWDOWN ANATOMY:
  (Expected; our replication will confirm.)
  1. Short squeezes: Jan 2021 (GME/AMC episode) — heavily-shorted
     names spike, short leg suffers.
  2. Factor rotations: when value/momentum regime shifts, the
     short-interest signal (correlated with other factors) can lag.
  Lesson: short-interest is a "smart money" signal, but crowded shorts
  are squeeze fuel.

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (sectorshort entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_sectorshort.py

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. Monthly
    weights were stamped on the NEXT trading day (W.loc[idx[j0 + 1]])
    and then W.shift(1) was applied -- T+2 in effect, contradicting
    the stated T+1 execution. Fixed: weights are stamped at the signal
    close idx[j0]; the single W.shift(1) is the only lag. Before ->
    after (standalone re-run 2026-10-22, CAGR / Sharpe / MaxDD):
    sectorshort_ls -4.23%/-0.77/-52.93% -> -3.80%/-0.69/-49.54%;
    sectorshort_longonly 50.36%/1.03/-82.19% -> 50.29%/1.03/-82.19%
    (still survivorship-biased, not a valid number). Verdict
    unchanged: NEGATIVE.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  short-volume vs short-interest substitution (D1) is the key caveat —
  if Compustat short interest becomes available, re-validate. Mark
  "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

COST_BPS = 0.0010  # 10bp per one-way turnover (our assumption)


def _load_data():
    """Sector mapping, FINRA short volume, price panel."""
    sec = pd.read_csv(os.path.join(REPO_ROOT, "data", "sp500_sectors.csv"))
    sec = sec.set_index("ticker")["sector"]
    # FINRA short volume: MultiIndex columns (short_volume, ticker).
    si = pd.read_parquet(os.path.join(REPO_ROOT, "data", "finra_shortinterest.parquet"))
    if isinstance(si.columns, pd.MultiIndex):
        si = si["short_volume"]
    si.columns = [c.upper().replace(".", "-") for c in si.columns]
    # Prices for the same tickers.
    tickers = [t for t in sec.index if t in si.columns]
    # Keep only tickers present in the price panel.
    import csv as _csv

    with open(os.path.join(REPO_ROOT, "data", "taa_prices.csv")) as _f:
        _hdr = next(_csv.reader(_f))
    tickers = [t for t in tickers if t in _hdr]
    sec = sec.loc[tickers]
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    si = si.reindex(px.index).fillna(0.0)
    return sec, si, px


def _signal(si: pd.DataFrame) -> pd.DataFrame:
    """20-day mean short volume, z-scored vs 252-day history (per stock)."""
    m20 = si.rolling(20, min_periods=15).mean()
    mu = m20.rolling(252, min_periods=200).mean()
    sd = m20.rolling(252, min_periods=200).std()
    z = (m20 - mu) / sd.replace(0, np.nan)
    return z


def run_backtest(sec: pd.Series, si: pd.DataFrame, px: pd.DataFrame, long_only: bool = False):
    """Monthly sector-neutral short-interest terciles."""
    z = _signal(si)
    rets = px.pct_change(fill_method=None)
    # Month-ends.
    months = px.resample("ME").last().index
    months = months[months >= "2011-01-31"]
    tickers = list(sec.index)
    sec_map = sec.to_dict()

    records = []
    for m in months:
        # Signal at month-end m (using data up to m).
        zrow = z.loc[:m].iloc[-1].dropna()
        # Group by sector.
        by_sec = {}
        for t in zrow.index:
            s = sec_map.get(t)
            if s:
                by_sec.setdefault(s, []).append((t, zrow[t]))
        longs, shorts = [], []
        for s, lst in by_sec.items():
            if len(lst) < 6:
                continue
            lst.sort(key=lambda x: x[1])
            n = len(lst)
            q = n // 3
            longs.extend([t for t, _ in lst[:q]])
            shorts.extend([t for t, _ in lst[2 * q :]])
        if not longs:
            continue
        records.append((m, longs, shorts))

    # Build daily weights (T+1 execution).
    idx = px.index
    W = pd.DataFrame(0.0, index=idx, columns=tickers)
    for m, longs, shorts in records:
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        # Single-lag execution: stamp at the signal close idx[j0];
        # the W.shift(1) below is the one T+1 lag.
        d = idx[j0]
        wl = 1.0 / len(longs) if longs else 0.0
        ws = 1.0 / len(shorts) if shorts else 0.0
        for t in longs:
            if t in W.columns:
                W.loc[d, t] = wl
        if not long_only:
            for t in shorts:
                if t in W.columns:
                    W.loc[d, t] = -ws
    # Hold until next rebalance.
    W = W.replace(0, np.nan).ffill().fillna(0.0)
    # No zero-filling through warmup: trim before first non-zero.
    nz = W.abs().sum(axis=1)
    if (nz > 0).any():
        first = nz[nz > 0].index.min()
        W = W.loc[first:]
    # T+1: weights set at close apply to next-day return.
    Be = W.shift(1).fillna(0.0)
    Xg = rets.loc[Be.index]
    turnover = (W - W.shift(1).fillna(0.0)).abs().sum(axis=1)
    short_not = (-Be.clip(upper=0.0)).sum(axis=1)
    borrow = short_not * 0.01 / 252.0  # 1%/yr borrow
    port = (Be * Xg.fillna(0.0)).sum(axis=1) - turnover * COST_BPS - borrow
    port = port.fillna(0.0)
    equity = (1.0 + port).cumprod()
    return equity, port


SECTORSHORT_MODE_REGISTRY = {
    "sectorshort_ls": {
        "label": "Uyar within-sector short-interest: long least-shorted "
        "tercile / short most-shorted tercile (headline)",
        "long_only": False,
        "tickers": {"universe": "sp500", "signal": "finra_shortinterest"},
        "citation": (
            "Uyar (SSRN 7042599, 2026): short interest is the strongest "
            "within-sector signal. Long-short tercile books earn "
            "factor-spanning alphas (t~2.7-2.9). We use FINRA short "
            "VOLUME (not Compustat short interest) — labeled substitution."
        ),
    },
    "sectorshort_longonly": {
        "label": "Uyar short-interest long-only: least-shorted tercile",
        "long_only": True,
        "tickers": {"universe": "sp500", "signal": "finra_shortinterest"},
        "citation": ("Paper: long-only tracking-error-targeted retains net IR 0.80 at realistic costs."),
    },
}

MODE_REGISTRY = SECTORSHORT_MODE_REGISTRY


class SectorShort(Algo):
    """Uyar (2026) within-sector short-interest stock selection."""

    def __init__(self, long_only: bool = False, mode: str = "sectorshort_ls", **kwargs):
        super().__init__(min_history_days=252 + 30, **kwargs)
        self.long_only = long_only
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorShort":
        key = mode if mode in SECTORSHORT_MODE_REGISTRY else mode.lower()
        if key not in SECTORSHORT_MODE_REGISTRY:
            raise ValueError(f"Unknown sectorshort mode: {mode}")
        cfg = SECTORSHORT_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return SectorShort(long_only=cfg["long_only"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        sec, si, px = _load_data()
        equity, port = run_backtest(sec, si, px, long_only=self.long_only)
        return {"equity": equity, "returns": port}


__all__ = ["SectorShort", "SECTORSHORT_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    for mname in SECTORSHORT_MODE_REGISTRY:
        algo = SectorShort.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        print(
            f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}  "
            f"({out['equity'].index[0].date()} -> "
            f"{out['equity'].index[-1].date()})"
        )
