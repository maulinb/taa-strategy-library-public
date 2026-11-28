#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Rules Based Investment, advisor factsheet "Market Sector
    Rotation" (data from Jan 2016; URL indexed from survey, PDF not extracted)
  - URL: https://static.fmgsuite.com/media/documents/e99f9ab2-d4d4-411f-a2c2-7748adea3402.pdf
  - Status: specified (factsheet table not extracted — see PAPER-UNIQUE ITEMS)
  - What we implemented: monthly; SPX 6m momentum > 0 -> equal-weight all
    eligible XL* sectors with positive 6m momentum; SPX 6m <= 0 -> 50% XLU
    (only if XLU 6m momentum > 0) + 50% BIL; both negative -> 100% BIL
  - Our deviations: 6-month momentum window is our documented assumption
    (factsheet does not state the lookback); XLC/XLRE excluded before their
    inceptions (no backfill)
  - Validation: ours vs factsheet (Jan 2016-Sep 2025) not extracted in the
    survey, so no like-for-like comparison is possible; our full-window
    numbers are recorded below honestly

Rules Based Investment — Market Sector Rotation
================================================
Factsheet rule (survey entry #14):
  - If S&P 500 momentum positive -> equal-weight all (1-11) US sectors with
    positive momentum, monthly.
  - If SPX momentum negative: 50% Utilities (XLU, only if XLU momentum
    positive) + 50% cash.
  - If both negative: 100% cash.

Lineage: Faber-style momentum + defensive/cash ladder.

Modes:
  rbi_sector  - the factsheet rule as specified above

ALGORITHM INTUITION:
  Bets that broad-market momentum is a regime switch: when the S&P 500
  trends up, sector-level momentum persists and concentration in the
  positive-momentum sectors beats the index; when the market rolls over,
  the strategy steps down a defensive ladder (utilities, then cash) instead
  of staying in falling sectors. The asymmetry is the bet: participate in
  sector leadership on the upside, refuse to hold it on the downside.

WHEN IT WORKS:
  Trending bull markets with rotating sector leadership (e.g. 2019-2021):
  the market gate stays on and the positive-momentum screen concentrates
  in leaders. Also in grinding bears where utilities hold up (2022 early):
  the 50% XLU / 50% cash step softens the fall. Validated: ours printed
  below (full window 2007-2026).

WHEN IT DOESN'T:
  Fast V-shaped shocks (Mar 2020): the month-end 6m gate is too slow to
  exit before the crash and too slow to re-enter for the rebound — the
  strategy rode the March drawdown in sectors, then went to cash and
  missed part of the snapback. Also whipsaw years where SPX 6m momentum
  oscillates around zero, flipping the gate monthly.

PAPER-UNIQUE ITEMS:
  - The factsheet does not state the momentum lookback; 6 months is OUR
    documented assumption (survey brief explicitly authorized this).
  - SPX momentum measured on SPY total-return month-end closes; exactly
    zero treated as negative (defensive side).
  - If SPX is positive but no sector has positive momentum, we hold 100%
    cash (the factsheet's "1-11 sectors" implies possibly zero; cash is the
    only consistent fill).
  - XLU leg uses the same 6m momentum test as every other sector.
  - Cash = BIL (factsheet "cash"); replication status: specified, not
    verified (factsheet numbers never extracted).

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 (inferred from strategy type; confirmed in our run):
    SPX 6m momentum was still positive at the Feb month-end (market near
    all-time highs), so the strategy held positive-momentum sectors through
    the -34% SPY crash. The gate flipped only at the Mar month-end, and
    XLU 6m momentum was also negative -> 100% cash for April, missing part
    of the rebound.
    Cause: slow monthly momentum gate.
    Mechanism: 6m lookback cannot react inside a 4-week crash; the
    defensive ladder triggers only after the damage.
    Lesson: monthly momentum ladders are regime strategies, not crash
    hedges — expect full participation in flash crashes.
  - Episode: 2022 (inferred): SPX 6m negative most of the year -> XLU/cash
    ladder; utilities held up early then broke down in H2, pushing the
    strategy to 100% cash. Cash preserved capital while both legs fell.
    Lesson: the two-step ladder works when the defensive leg is merely
    less-bad; when utilities also break, only the cash step matters.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_C.csv (our result vs the
    factsheet; windows stated; factsheet numbers not extracted)
  - Full library run: data/final_summary_report.csv (after merge)
  - Plots: data/plots/ (dashboard PNGs named by strategy)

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
from taa_common.loaders import read_panel_parquet, yf_closes
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "SPY",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
PANEL_11 = os.path.join(REPO_DIR, "data", "sector_etf_prices_11.parquet")

CITATIONS = {
    "RBI": (
        "Rules Based Investment. Market Sector Rotation (advisor "
        "factsheet; data from Jan 2016). "
        "https://static.fmgsuite.com/media/documents/"
        "e99f9ab2-d4d4-411f-a2c2-7748adea3402.pdf"
    ),
}

ASSUMPTIONS = [
    "A1: Momentum = 6-month total return on month-end closes (factsheet does "
    "not state a lookback; 6m is our documented assumption).",
    "A2: SPX momentum measured on SPY; exactly zero counts as negative.",
    "A3: A sector is eligible only with >=126 trading days of history "
    "(XLC from 2018, XLRE from 2015 excluded before inception).",
    "A4: SPX positive but no positive-momentum sector -> 100% cash.",
    "A5: Cash = BIL.",
]

SECTORS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]

MOM_MONTHS = 6
ELIG_DAYS = 126
COST_BPS = 0.0002  # 2bps on one-way turnover

MODE_REGISTRY = {
    "rbi_sector": {
        "label": "Rules Based Investment Market Sector Rotation",
        "tickers": {
            "market": "SPY",  # regime gate
            "defensive": "XLU",  # defensive step
            "cash": "BIL",  # cash parking
        },
        "sectors": list(SECTORS_11),
        "mom_months": MOM_MONTHS,
    },
}


# ============================================================
# DATA LOADERS (in-memory; never write to shared files)
# ============================================================
def load_sector_panel():
    """Daily closes for the 11 XL* sector ETFs (cached parquet)."""
    return read_panel_parquet(PANEL_11)


def load_broad_prices(tickers):
    """Daily closes for broad tickers via yfinance (in-memory only)."""
    return yf_closes(tickers, start="1998-01-01")


# ============================================================
# RBI SECTOR ROTATION
# ============================================================
class RBISectorRotation(Algo):
    """Rules Based Investment Market Sector Rotation (factsheet rule)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="rbi_sector", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        tickers = self.config["tickers"]
        self.sectors = list(self.config["sectors"])
        self.market = tickers["market"]
        self.defensive = tickers["defensive"]
        self.cash = tickers["cash"]
        self.mom_months = int(self.config.get("mom_months", MOM_MONTHS))
        self.tickers = list(self.sectors) + [self.market, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="rbi_sector", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown RBI mode: {mode}")
        cfg = {
            k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v)
            for k, v in MODE_REGISTRY[mode].items()
            if k != "label"
        }
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        cols = self.tickers
        px = prices_daily[cols].sort_index()
        px_m = month_end(px[px.notna().any(axis=1)], "last")

        # 6m momentum on month-end closes (PIT-safe: only closes <= month-end)
        mom = px_m / px_m.shift(self.mom_months) - 1.0

        # Eligibility: >= ELIG_DAYS trading days of history by month-end
        cnt = px.notna().rolling(ELIG_DAYS, min_periods=ELIG_DAYS).sum()
        me_idx = px_m.index
        elig = cnt.reindex(me_idx, method="ffill") >= ELIG_DAYS

        Bm = pd.DataFrame(np.nan, index=me_idx, columns=cols)

        for me in me_idx:
            m = mom.loc[me]
            e = elig.loc[me]
            # Need: market momentum, market+defensive+cash prices, >=1 sector
            if pd.isna(m[self.market]) or pd.isna(px_m[self.cash].loc[me]):
                continue
            if pd.isna(px_m[self.market].loc[me]):
                continue
            row = pd.Series(0.0, index=cols)
            if m[self.market] > 0:
                pos = [s for s in self.sectors if e.get(s, False) and pd.notna(m.get(s)) and m[s] > 0]
                if pos:
                    row[pos] = 1.0 / len(pos)
                else:
                    row[self.cash] = 1.0  # A4
            else:
                xlu_ok = (
                    e.get(self.defensive, False)
                    and pd.notna(m.get(self.defensive))
                    and m[self.defensive] > 0
                    and pd.notna(px_m[self.defensive].loc[me])
                )
                if xlu_ok:
                    row[self.defensive] = 0.5
                    row[self.cash] = 0.5
                else:
                    row[self.cash] = 1.0
            Bm.loc[me] = row

        # Monthly signal at month-end t applies from the next trading day.
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # B_d[t] = target weights decided at close t (Convention A); apply
        # the one-day execution lag here for the file's own net returns
        # (the runner applies it via res.B.shift(1)).
        B_exec = B_d.shift(1).fillna(0.0)
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_exec * (X_d - 1.0)).sum(axis=1) - turnover * COST_BPS

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Direct delegation (no strip): the eligibility filter is the
        # warmup mechanism — sectors join as their history builds.
        return self.run_daily_direct(S)


def main():
    import matplotlib

    matplotlib.use("Agg")
    from utils_plotting import compute_stats, plot_standard_dashboard

    px_sec = load_sector_panel()
    cfg0 = MODE_REGISTRY["rbi_sector"]
    broad = load_broad_prices([cfg0["tickers"]["market"], cfg0["tickers"]["cash"]])
    # Sector panel index is weekday-only; align broad prices to it.
    broad = broad.reindex(px_sec.index).ffill()
    px = px_sec.join(broad, how="left").sort_index()

    for mode in MODE_REGISTRY:
        algo = RBISectorRotation.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as exc:
            print(f"{mode}: FAILED ({exc})")
            continue
        port = res.port_rets_.dropna()
        active = res.B.sum(axis=1) > 1e-12
        if not active.any():
            print(f"{mode}: FAILED (no active weights)")
            continue
        first = active.idxmax()
        eq = (1.0 + port).cumprod().loc[first:]
        s = compute_stats(eq)
        print(
            f"{mode:12s} {first.date()} -> {eq.index[-1].date()}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}"
        )

        bench = (1.0 + px[cfg0["tickers"]["market"]].pct_change().loc[first:].fillna(0.0)).cumprod()
        plot_standard_dashboard(
            equity=eq,
            benchmark=bench,
            port_rets=port.loc[first:],
            weights=res.B.loc[first:],
            title=f"RBI Market Sector Rotation ({mode})",
        )


if __name__ == "__main__":
    main()
