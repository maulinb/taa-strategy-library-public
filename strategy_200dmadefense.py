#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
200DMA Defensive Rotation — strategies triggered by S&P 500 falling below
its 200-day moving average, with DIFFERENT defensive actions.

SOURCE:
  - Paper/site: Original research / practitioner synthesis. The 200-day MA
    as a trend filter is textbook (Murphy 1999; Siegel; Faber 2007 uses the
    10-month MA equivalent). The specific defensive rotations tested here
    (gold, low-vol equity, managed futures, momentum-selected defense,
    graduated de-risking) are our own constructions — no single paper
    publishes these exact rules.
  - Replication status: ORIGINAL RESEARCH — not a replication. The 200DMA
    trigger itself is well-documented; the defensive-asset choices are the
    novel contribution being tested.
  - What we implemented: Monthly check. If SPY close > 200-day SMA of daily
    closes -> 100% SPY. If SPY < 200-day SMA -> rotate to the mode's
    defensive asset (not just cash). Signal computed on month-end daily
    close; applied next trading day (no lookahead).
  - Validation: see data/200dmadefense_validation.csv (written by __main__).
  - Our deviations: N/A — original rules.

ALGORITHM INTUITION:
  The 200-day MA is the market's long-term trend line. When SPY breaks below
  it, the primary trend has turned down. But "go to cash" is not the only
  answer — and in some regimes (e.g., 2022's rate shock) cash-like assets
  with duration also fell. These modes test whether rotating to assets with
  different crisis behavior (gold's safe-haven bid, low-vol's defensive
  equity tilt, managed futures' crisis alpha, or adaptively picking the
  strongest defensive asset) beats the plain cash parking.

WHEN IT WORKS:
  Sustained bear markets where the 200DMA correctly identifies the regime
  shift early enough (2008, 2022): the trigger fires within weeks of the
  top and avoids the bulk of the decline. Gold rotation works best when
  the crisis is deflationary/panic-driven (2008, 2020). Managed futures
  work best in trending crises (2008).
  [inferred from strategy type — update with observed]

WHEN IT DOESN'T:
  Whipsaw markets (2010 flash crash, 2011 debt ceiling, 2015-2016): the
  200DMA triggers late on the way down and re-triggers late on the way up,
  selling low and buying high. Fast V-shaped crashes (2020): the 200DMA is
  too slow — SPY falls 30% before the MA breaks. Gold rotation fails when
  the crisis is inflation-driven and real rates spike (2022: gold fell
  alongside everything).
  [inferred from strategy type — update with observed]

PAPER-UNIQUE ITEMS:
  - Six defensive actions tested against the same trigger (controlled
    comparison — only the defensive leg varies).
  - 200dma_bestdefense: adaptively picks the strongest defensive asset by
    3-month momentum each month (TLT/GLD/BIL/USMV) — tests whether
    "rotate to what's working" beats a fixed defensive asset.
  - 200dma_graduated: scales equity 100%/50%/0% by distance below 200DMA
    (0% / -5% / -10% bands) — tests partial de-risking vs binary.
  - Monthly signal, next-day application, no lookahead throughout.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (expected): 200DMA broke in early 2008; defensive
    legs avoided the worst. Gold mode likely best (gold +5% in 2008).
    Managed futures mode likely strong (trend-following profited).
    [inferred — update with observed after validation]
  - Episode: 2020 COVID crash (expected): 200DMA too slow for the 30-day
    crash — likely stayed in SPY through most of the drop, then went
    defensive near the bottom and missed the rebound. Classic MA whipsaw.
    [inferred — update with observed after validation]
  - Episode: 2022 bear market (expected): 200DMA fired correctly; but
    TLT/SHY defensive legs also fell (rate shock). Gold and managed
    futures modes may have diverged positively here.
    [inferred — update with observed after validation]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "200dmadefense")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/200dmadefense_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBMF", "GLD", "IEF", "SPY", "TLT", "USMV"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["200dmadefense_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # risk-on asset
    "gold": "GLD",  # safe-haven defensive
    "lowvol": "USMV",  # defensive equity
    "mgdfut": "DBMF",  # managed futures
    "bond_lt": "TLT",  # long Treasuries
    "bond_im": "IEF",  # intermediate Treasuries
    "cash": "BIL",  # T-bill cash (control)
}

MA_WINDOW = 200  # 200-day simple moving average
GRAD_BAND1 = 0.05  # graduated: -5% below MA -> 50% equity
GRAD_BAND2 = 0.10  # graduated: -10% below MA -> 0% equity
DEF_MOM_LOOKBACK = 63  # best-defense: 3-month momentum lookback (trading days)

# ============================================================
# 200DMA DEFENSIVE ROTATION MODE REGISTRY
# ============================================================
DMA200DEFENSE_MODE_REGISTRY = {
    "dma200_cash": {
        "tickers": _TICKERS,
        "label": "200DMA -> Cash (BIL) — classic control",
        "defense": "cash",
        "citation": (
            "Control: SPY > 200d SMA -> SPY; SPY < 200d SMA -> BIL. "
            "The textbook rule; everything else is compared to this."
        ),
    },
    "dma200_gold": {
        "tickers": _TICKERS,
        "label": "200DMA -> Gold (GLD)",
        "defense": "gold",
        "citation": ("SPY < 200d SMA -> GLD. Tests gold's safe-haven bid as the defensive leg instead of cash."),
    },
    "dma200_lowvol": {
        "tickers": _TICKERS,
        "label": "200DMA -> Low-vol equity (USMV)",
        "defense": "lowvol",
        "citation": (
            "SPY < 200d SMA -> USMV. Stay in equities but rotate to defensive low-volatility stocks instead of exiting."
        ),
    },
    "dma200_mgdfut": {
        "tickers": _TICKERS,
        "label": "200DMA -> Managed futures (DBMF)",
        "defense": "mgdfut",
        "citation": ("SPY < 200d SMA -> DBMF. Tests managed-futures crisis alpha as the defensive leg."),
    },
    "dma200_bestdefense": {
        "tickers": _TICKERS,
        "label": "200DMA -> Best defensive asset by 3m momentum",
        "defense": "bestdefense",
        "citation": ("SPY < 200d SMA -> highest 63d-momentum among TLT/GLD/BIL/USMV. Adaptive defensive selection."),
    },
    "dma200_graduated": {
        "tickers": _TICKERS,
        "label": "200DMA graduated: 100/50/0% equity by distance below MA",
        "defense": "graduated",
        "citation": (
            "Equity = 100% when SPY >= 200d SMA; 50% when 5-10% "
            "below; 0% (BIL) when >10% below. Tests partial "
            "de-risking vs binary switch."
        ),
    },
}

MODE_REGISTRY = DMA200DEFENSE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "DMA200Defense": [
        "dma200_cash",
        "dma200_gold",
        "dma200_lowvol",
        "dma200_mgdfut",
        "dma200_bestdefense",
        "dma200_graduated",
    ],
}

DEFENSE_UNIVERSE = ["bond_lt", "gold", "cash", "lowvol"]  # roles for bestdefense


class DMA200Defense(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMA200Defense":
        key = mode.lower()
        if key not in DMA200DEFENSE_MODE_REGISTRY:
            raise ValueError(f"Unknown DMA200Defense mode: {mode}")
        cfg = DMA200DEFENSE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return DMA200Defense(
            tickers=tickers,
            mode=key,
            defense=kwargs.pop("defense", cfg["defense"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="dma200_cash", defense="cash", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.defense = defense
        self.equity = self.tickers["equity"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = {self.equity}
        if self.defense == "bestdefense":
            needed.update(self.tickers[r] for r in DEFENSE_UNIVERSE)
        elif self.defense == "graduated":
            needed.add(self.tickers["cash"])
        else:
            needed.add(self.tickers[self.defense])
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _compute_monthly_weights(self, px_daily):
        spy_clean = px_daily[self.equity].dropna()
        ma200_clean = spy_clean.rolling(MA_WINDOW).mean()
        # Reindex to full daily index (NaN where insufficient history)
        ma200 = ma200_clean.reindex(px_daily.index)
        spy = px_daily[self.equity]

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        cols = sorted(set(px_daily.columns))
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = ma200.dropna().index.min()
        if pd.isna(first_valid):
            return B

        # Precompute 63d momentum for bestdefense (on clean data)
        mom = None
        if self.defense == "bestdefense":
            def_px = px_daily[[self.tickers[r] for r in DEFENSE_UNIVERSE]]
            mom = def_px / def_px.shift(DEF_MOM_LOOKBACK) - 1.0

        for rdate in months:
            if rdate < first_valid:
                continue
            # Last daily observation on or before month-end (no lookahead)
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            s = spy.loc[d]
            m = ma200.loc[d]
            if not (np.isfinite(s) and np.isfinite(m)):
                continue

            if s >= m:
                # Above trend: full equity
                B.loc[rdate, self.equity] = 1.0
            elif self.defense == "graduated":
                dist = (m - s) / m  # positive = below MA
                if dist < GRAD_BAND1:
                    B.loc[rdate, self.equity] = 1.0
                elif dist < GRAD_BAND2:
                    B.loc[rdate, self.equity] = 0.5
                    B.loc[rdate, self.tickers["cash"]] = 0.5
                else:
                    B.loc[rdate, self.tickers["cash"]] = 1.0
            elif self.defense == "bestdefense":
                mrow = mom.loc[d]
                mrow = mrow.dropna()
                if len(mrow) == 0:
                    B.loc[rdate, self.tickers["cash"]] = 1.0
                else:
                    best_ticker = mrow.idxmax()
                    B.loc[rdate, best_ticker] = 1.0
            else:
                B.loc[rdate, self.tickers[self.defense]] = 1.0

        # Trim pre-history: no weights before first valid signal
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        # Validate weights sum to 1
        sums = B.sum(axis=1)
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"DMA200Defense weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in DMA200DEFENSE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = DMA200Defense.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "200dmadefense_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
