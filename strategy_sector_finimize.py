#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Finimize, "Sector Momentum Edge" (Dec 2024; strategies
    update: "after a strong month, time to shake things up")
  - URL: https://finimize.com/content/strategies-update-december-2024-after-a-strong-month-time-to-shake-things-up
  - Status: fully specified per survey
  - What we implemented: 11 XL* sectors; top-3 by mean of 3/6/9/12-mo total
    returns excluding the most recent month; equal-weight; each winner held
    only if its score beats cash (BIL), otherwise its 1/3 slot goes to the
    stronger of SHY/IEF by the same score; monthly
  - Our deviations: "3/6/9/12-mo returns" read as the mean composite (survey
    lineage: Faber-2010 reparameterization); bond choice SHY-vs-IEF by score
    is our documented tie-break (source says only "bonds (SHY/IEF)");
    XLC/XLRE excluded before inception
  - Validation: headline is +25.8% YTD as of Nov 2024 (a YTD figure, not a
    backtest CAGR) — our full-window numbers are recorded below; the window
    differs by construction

Sector Momentum Edge — Finimize (Dec 2024)
===========================================
Rule (survey entry #22):
  - 11 US sectors; top-3 by 3/6/9/12-mo returns (excluding the most recent
    month), equal-weight.
  - Hold a winner only if beating cash, else bonds (SHY/IEF).
  - Monthly.

Lineage: direct Faber-2010 reparameterization (per the survey's
reparameterization map: "cash/beats-cash filter instead of 10-mo SMA exit").

Modes:
  finimize_sector  - the Finimize rule as specified above

ALGORITHM INTUITION:
  Bets that sector leadership persists for a few months and that a
  multi-horizon composite (3/6/9/12m) ranks it more robustly than any single
  lookback. Skipping the most recent month avoids short-term reversal
  contamination. The beats-cash filter is the risk control: instead of a
  10-month SMA exit like Faber's, each winner must individually earn its
  place against cash — in a broad selloff the portfolio degrades gracefully
  into bonds rather than rotating among losers.

WHEN IT WORKS:
  Dispersed trending markets where a few sectors clearly lead for quarters
  at a time (2020-21 tech/energy leadership, 2023-24 mega-cap tech): the
  composite score identifies leaders early and the cash filter stays quiet.
  Validated: ours printed below (full window 2008-2026).

WHEN IT DOESN'T:
  Correlated drawdowns where every sector scores below cash (Mar 2020):
  the portfolio correctly exits to bonds but only at the next month-end,
  after the damage. Also range-bound markets where the top-3 churn monthly
  and the skip-one-month convention lags turns.

PAPER-UNIQUE ITEMS:
  - Score = mean of 3/6/9/12-month total returns, each measured to the
    month-end BEFORE the signal month (most recent month excluded). This is
    our documented reading of "top-3 by 3/6/9/12-mo returns".
  - Beats-cash: winner's composite score vs BIL's composite score (same
    construction). "Cash" = BIL.
  - Failing slot -> the stronger bond by the same composite score (IEF vs
    SHY); documented tie-break, source says only "bonds (SHY/IEF)".
  - Replication status: specified; the only published number is a YTD
    figure (+25.8% YTD as of Nov 2024), not a backtest, so no CAGR
    validation is possible.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 (inferred from strategy type): at the Feb month-end
    the top-3 scored well above cash (market near highs), so the portfolio
    held three equity sectors through the crash; the beats-cash filter
    fired only at the Mar month-end, moving slots to bonds after the fall.
    Cause: monthly signal cadence.
    Mechanism: the cash filter is evaluated on month-end composites — it
    cannot act inside the crash month.
    Lesson: the beats-cash filter protects against grinding bears, not
    flash crashes; expect equity-like drawdowns in V-shaped shocks.
  - Episode: 2022 (inferred): most months saw winners still beating cash
    (cash yields were low early in the year), so the strategy stayed in
    falling sectors; as BIL's composite rose with rates, the hurdle
    tightened and slots rotated to SHY/IEF — which themselves fell as
    rates rose. Cash would have beaten both.
    Lesson: when the hurdle itself is the thing rising, "bonds instead"
    is no shelter; the filter assumes bonds diversify.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_C.csv (our result vs the
    +25.8% YTD headline; windows stated)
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
        "IEF",
        "SHY",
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
    "Finimize": (
        "Finimize. Sector Momentum Edge (Dec 2024). "
        "https://finimize.com/content/strategies-update-december-2024"
        "-after-a-strong-month-time-to-shake-things-up"
    ),
}

ASSUMPTIONS = [
    "A1: Score = mean of 3/6/9/12-mo total returns, each ending at the "
    "month-end BEFORE the signal month (most recent month excluded).",
    "A2: Beats-cash = winner score > BIL composite score (same construction).",
    "A3: Failing 1/3 slot -> stronger of IEF/SHY by the same score "
    "(documented tie-break; source says only 'bonds (SHY/IEF)').",
    "A4: Sector eligible only with 13 full month-ends of history ending "
    "before the signal month (XLC/XLRE excluded before inception).",
]

SECTORS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]

LOOKBACKS = [3, 6, 9, 12]
TOP_N = 3
COST_BPS = 0.0002  # 2bps on one-way turnover

MODE_REGISTRY = {
    "finimize_sector": {
        "label": "Finimize Sector Momentum Edge (Dec 2024)",
        "tickers": {
            "cash": "BIL",  # beats-cash hurdle
            "bond_short": "SHY",  # bond fallback leg
            "bond_int": "IEF",  # bond fallback leg
        },
        "sectors": list(SECTORS_11),
        "top_n": TOP_N,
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


def composite_score(px_m, cols, end_loc):
    """Mean of 3/6/9/12-mo total returns ending at month-end end_loc-1.

    end_loc is the positional index of the signal month-end in px_m; the
    most recent month is excluded, so returns run from (end_loc-1-k) to
    (end_loc-1). Returns a Series indexed by cols (NaN where data missing).
    """
    out = {}
    for c in cols:
        rets = []
        for k in LOOKBACKS:
            a = end_loc - 1 - k
            b = end_loc - 1
            if a < 0:
                rets.append(np.nan)
                continue
            pa = px_m[c].iloc[a]
            pb = px_m[c].iloc[b]
            if pd.isna(pa) or pd.isna(pb) or pa == 0:
                rets.append(np.nan)
                continue
            rets.append(pb / pa - 1.0)
        out[c] = np.nanmean(rets) if not all(pd.isna(rets)) else np.nan
    return pd.Series(out)


# ============================================================
# FINIMIZE SECTOR MOMENTUM EDGE
# ============================================================
class FinimizeSector(Algo):
    """Finimize Sector Momentum Edge (Dec 2024)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="finimize_sector", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        tickers = self.config["tickers"]
        self.sectors = list(self.config["sectors"])
        self.cash = tickers["cash"]
        self.bond_short = tickers["bond_short"]
        self.bond_int = tickers["bond_int"]
        self.top_n = int(self.config.get("top_n", TOP_N))
        self.tickers = list(self.sectors) + [self.cash, self.bond_short, self.bond_int]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="finimize_sector", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown Finimize mode: {mode}")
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
        me_idx = px_m.index
        bonds = [self.bond_int, self.bond_short]

        Bm = pd.DataFrame(np.nan, index=me_idx, columns=cols)
        # Positional loop: score at signal month-end i uses months < i only.
        for i in range(len(me_idx)):
            if i < max(LOOKBACKS) + 1:
                continue
            scores = composite_score(px_m, self.sectors, i)
            scores = scores.dropna()
            if len(scores) < self.top_n:
                continue
            hurdle = composite_score(px_m, [self.cash], i)[self.cash]
            if pd.isna(hurdle):
                continue
            # Bond choice by the same score (A3)
            bscores = composite_score(px_m, bonds, i)
            if bscores.notna().all():
                bond_pick = self.bond_int if bscores[self.bond_int] >= bscores[self.bond_short] else self.bond_short
            else:
                # Fallback: whichever bond has a price at month-end
                px_row = px_m[bonds].iloc[i]
                valid = [b for b in bonds if pd.notna(px_row[b])]
                if not valid:
                    continue
                bond_pick = valid[0]
            if pd.isna(px_m[bond_pick].iloc[i]):
                continue
            top = scores.sort_values(ascending=False).head(self.top_n).index
            row = pd.Series(0.0, index=cols)
            for s in top:
                if scores[s] > hurdle:
                    row[s] = 1.0 / self.top_n
                else:
                    row[bond_pick] += 1.0 / self.top_n
            Bm.loc[me_idx[i]] = row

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
        # Direct delegation (no strip): NaN-aware scoring excludes
        # sectors lacking history; stripping would discard history.
        return self.run_daily_direct(S)


def main():
    import matplotlib

    matplotlib.use("Agg")
    from utils_plotting import compute_stats, plot_standard_dashboard

    px_sec = load_sector_panel()
    cfg0 = MODE_REGISTRY["finimize_sector"]
    broad = load_broad_prices(
        [cfg0["tickers"]["cash"], cfg0["tickers"]["bond_short"], cfg0["tickers"]["bond_int"], "SPY"]
    )
    broad = broad.reindex(px_sec.index).ffill()
    px = px_sec.join(broad, how="left").sort_index()

    for mode in MODE_REGISTRY:
        algo = FinimizeSector.from_registry(mode)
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
            f"{mode:16s} {first.date()} -> {eq.index[-1].date()}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}"
        )

        # SPY is in the panel for the benchmark leg only (not traded).
        bench = (1.0 + px["SPY"].pct_change().loc[first:].fillna(0.0)).cumprod()
        plot_standard_dashboard(
            equity=eq,
            benchmark=bench,
            port_rets=port.loc[first:],
            weights=res.B.loc[first:],
            title=f"Finimize Sector Momentum Edge ({mode})",
        )


if __name__ == "__main__":
    main()
