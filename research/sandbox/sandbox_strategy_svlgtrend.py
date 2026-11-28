#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site/paper: Quantpedia (2026), "Timing Value vs. Growth: Evidence from
    100 Years of Small-Value-Large-Growth Spread", published 18-Mar-2026.
    URL: https://quantpedia.com/timing-value-vs-growth-evidence-from-100-years-of-small-value-large-growth-spread/
  - Status: LABELED RECONSTRUCTION of a practitioner's published backtest
    (free Quantpedia research article; performance tables IMAGE-ONLY).
  - What we implemented (from the article text):
    * Build the small-value-minus-large-growth (SV-LG) spread. The article
      uses Fama-French 2x3 and 5x5 portfolios; investable proxy:
      IWN (small value) − IVW (large growth), 2000-2026.
    * Apply moving-average trend signals (horizons 3-12 months):
      long-only = long the spread when spread price > MA, else flat.
      LS and short-only variants also tested in the article; the short
      side is unreliable (flat since 2008 per the authors).
    * Key text findings: "long-only strategy on the small value minus
      large growth spread is the most robust approach"; trend-timed value
      "largely flat since 2008"; value outperformance clusters in 4
      episodes (1930s-40s, 1960s, 1970s, early-2000s).
  - Our deviations / labeled choices:
    (a) IWN-IVW ETF proxy only (no French 2x3/5x5 reconstruction) —
        labeled; the proxy is what an investor can actually trade.
    (b) Spread = cumulative-total-return difference (IWN wealth − IVW
        wealth, both rebased to 1.0); signal = spread level vs its X-month
        SMA on daily data, sampled at month-ends. "Long the spread" =
        long IWN / short IVW, dollar-neutral 100% gross; flat = cash at 0%.
    (c) LS mode: long the spread when price > MA, SHORT the spread when
        price < MA (always in the spread, direction flips).
    (d) Execution at month-end close (B.shift(1)); 0 bps.
    (e) HONEST-NEGATIVE CANDIDATE: the authors themselves report the
        trend-timed spread flat since 2008. Built small (4 modes) to
        verify; promotion requires Maulin's review of the negative.
  - Measured (Yahoo adjusted closes, 2000-07 -> 2026-10-20, 100% gross
    dollar-neutral spread, 0 bps):
      ma6m_longonly   0.58% / 0.17 / -24.64%
      ma6m_ls         0.73% / 0.15 / -24.80%
      ma12m_longonly -0.54% / -0.13 / -31.06%
      ma12m_ls       -0.80% / -0.10 / -36.04%
    Subperiod (ma6m_longonly): 2001->2007 CAGR 5.93% vs 2008->2026 CAGR
    0.79% — the article's "largely flat since 2008" REPLICATES exactly;
    all gains come from the early-2000s value episode. The long-only >
    LS robustness ranking holds weakly at 6M (Sharpe 0.17 vs 0.15).
  - Verdict: HONEST NEGATIVE — the source's own negative replicates.
    Kept as a documented negative; do NOT promote without Maulin's
    explicit direction. Logged in REJECTED.md on this determination.

ALGORITHM INTUITION:
  The value premium arrives in multi-year episodes, not steadily. A
  moving-average filter on the SV-LG spread is a regime detector: when
  small-value is compounding against large-growth, the spread trends and
  the MA stays long; when growth dominates (as since 2008), the spread
  sits below its MA and the book waits in cash. The bet is that value
  episodes are persistent enough at the 6-12M horizon for the filter to
  capture them — the 1930s-40s, 1960s, 1970s, and early-2000s clusters.
  The short side fails because growth-led regimes are grind-up, not
  crash-down: shorting the spread means fighting compounding large-cap
  growth with no crash payoff.

WHEN IT WORKS:
  Value-episode regimes: 2000-2007 in the ETF era (the only full episode
  our sample covers) — the spread trends up for years and the MA stays
  long. Any future sustained value rotation would be the live test.

WHEN IT DOESN'T:
  Growth-dominated regimes (2008-2026 ex-2000s): the spread chops below
  its MA; the long-only variant sits in cash (0% — opportunity cost vs
  holding growth), the LS variant bleeds shorting the spread. This is
  the article's own "flat since 2008" finding.

PAPER-UNIQUE ITEMS:
  - Trend-timing applied to the SV-LG VALUE SPREAD (not to either leg) —
    no library strategy does this.
  - The article's explicit negative: short side unreliable, flat since
    2008 — a practitioner source publishing its own dead variant.
  - 100-year framing (French data) with an investable 2000+ proxy.

DRAWDOWN ANATOMY:
  - Episode: 2008-2009. Small-value crashed with everything; the spread
    whipsaws around its MA — expect the LS variant's worst drawdown here
    (short the spread into the 2009 value snap-back). [inferred]
  - Episode: 2020. Growth-led crash/recovery; spread below MA throughout
    — long-only flat, LS short into the fastest growth rally on record.
    [inferred]
  - Lesson: the LS variant's risk is shorting a compounding growth leg;
    the long-only variant's risk is multi-year 0% cash stretches.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_svlgtrend.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source results: Quantpedia article tables (image-only; structural
    validation only — see SOURCE).
  - HONEST-NEGATIVE WATCH: if the "flat since 2008" profile replicates,
    this stays a documented negative; promotion needs Maulin's call.
  - Paper map row: added only if/when promoted to strategy_svlgtrend.py.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers.
UNIVERSE = ["IWN", "IVW"]  # small-value leg, large-growth leg


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes for IWN and IVW (sandbox-local CSVs)."""
    frames = {}
    for t in UNIVERSE:
        df = pd.read_csv(
            os.path.join(DATA_DIR, f"svlgtrend_{t}_daily.csv"),
            index_col=0,
            parse_dates=True,
            header=[0, 1],
        )
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]
        lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
        s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
        s = s[~s.index.duplicated(keep="first")]
        frames[t] = s.rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan).ffill()
    return px[px.index.dayofweek < 5]


# ============================================================
# SV-LG TREND MODE REGISTRY (4 modes)
# ============================================================
SVLG_MODE_REGISTRY = {}
for _x in (6, 12):
    SVLG_MODE_REGISTRY[f"svlgtrend_ma{_x}m_longonly"] = {
        "label": f"SV-LG spread MA-{_x}M long-only (article's robust variant)",
        "window_months": _x,
        "style": "longonly",
        "citation": (f"Quantpedia (2026) 'Timing Value vs. Growth', long-only spread trend, MA={_x}M."),
    }
    SVLG_MODE_REGISTRY[f"svlgtrend_ma{_x}m_ls"] = {
        "label": f"SV-LG spread MA-{_x}M long-short",
        "window_months": _x,
        "style": "ls",
        "citation": (f"Quantpedia (2026), LS spread-trend variant, MA={_x}M (article: short side unreliable)."),
    }

MODE_REGISTRY = SVLG_MODE_REGISTRY


@dataclass
class SvLgTrendResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class SvLgTrend(Algo):
    """Quantpedia SV-LG spread trend timing on the IWN-IVW proxy: long the
    spread above its MA (long-only) or flip direction (LS). Monthly."""

    def __init__(self, window_months=12, style="longonly", mode="svlgtrend_ma12m_longonly", **kwargs):
        super().__init__(min_history_days=12 * 21 + 5, **kwargs)
        self.window_months = window_months
        self.style = style
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SvLgTrend":
        key = mode.lower()
        if key not in SVLG_MODE_REGISTRY:
            raise ValueError(f"Unknown SV-LG trend mode: {mode}")
        cfg = SVLG_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return SvLgTrend(
            window_months=cfg["window_months"],
            style=cfg["style"],
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> SvLgTrendResults:
        prices = _load_prices()
        idx = prices.index

        cum = (1.0 + prices.pct_change().fillna(0.0)).cumprod()
        spread = cum["IWN"] - cum["IVW"]  # SV-LG spread level

        me = spread.resample("ME").last().dropna()
        X = self.window_months
        sma = spread.rolling(X * 21, min_periods=X * 21).mean().reindex(me.index)

        monthly_w = pd.DataFrame(0.0, index=me.index, columns=UNIVERSE)
        valid = sma.notna() & me.notna()
        for t in me.index[valid]:
            above = me.loc[t] > sma.loc[t]
            if self.style == "longonly":
                if above:  # long the spread: long IWN / short IVW
                    monthly_w.loc[t, "IWN"] = 0.5
                    monthly_w.loc[t, "IVW"] = -0.5
                # else flat (cash at 0%)
            else:  # ls: always in the spread, direction flips
                sgn = 1.0 if above else -1.0
                monthly_w.loc[t, "IWN"] = 0.5 * sgn
                monthly_w.loc[t, "IVW"] = -0.5 * sgn

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        B = B.loc[me.index[valid].min() :]

        Xg = prices.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return SvLgTrendResults(B=B, X=Xg, equity=equity)


__all__ = ["SvLgTrend", "SVLG_MODE_REGISTRY", "SvLgTrendResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in SVLG_MODE_REGISTRY:
        _smoke_algo = SvLgTrend.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})")
    print("article: long-only should beat LS; gains concentrated pre-2008.")
