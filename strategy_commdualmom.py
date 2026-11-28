#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Quantpedia (2026), "Dual vs. Single Momentum in Commodities:
    Enhancing Risk-Adjusted Returns through Absolute Trend Filtering"
  - URL: https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filtering/
  - Saved: docs/literature/web/commdualmom-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: RULE REPLICATION of a practitioner's published backtest
    (free Quantpedia research article with full methodology + results tables).
  - What we implemented: the exact published rule. Universe = 4 commodity
    sector ETFs (DBA agriculture, DBB base metals, DBE energy, DBP precious
    metals). At each month-end, rank all 4 by X-month rate of change, select
    the top M, equally weight. Case B (dual): hold a selected asset only if
    its price is strictly greater than its X-month SMA (same X for momentum
    and SMA lookbacks — the paper's anti-overfitting constraint); assets
    failing the filter are replaced with cash at 0% yield. Case A
    (relative-only): skip the SMA filter. X in {3, 6, 9, 12} months,
    M in {1, 2, 3} — the full 12-config grid x 2 cases = 24 modes.
  - Our deviations:
    (a) Execution at the month-end close (weight set on the EOM bar, applied
        to the next day's return via the standard B.shift(1) convention) —
        same as the paper's "rebalance at EOM".
    (b) Our window runs to 2026-10-15 (data pull date) vs the paper's
        2026-02-27.
    (c) Prices: Yahoo Finance adjusted closes (paper: EODHD adjusted closes).
    (d) Signals require the full 21*X-day history (no partial-window warmup);
        the paper's reported window starts 2007-01-05 for all configs.
    (e) Transaction costs 0 bps and 0% risk-free, exactly as the paper.
    (f) Month-end labels (fixed Oct 15, 2026, commit 82e30f20): before the
        fix, month-end bars came from prices.resample("ME").last(), which
        labels each month-end with the CALENDAR month-end date. The X-month
        SMA is computed on the daily trading-day index and sampled at
        month-ends via .reindex(me.index), so on weekend month-ends the SMA
        came back NaN for all 4 assets; the valid gate (roc/sma/price all
        non-NaN) then failed and no signal was emitted, leaving the row at
        0% — accidental 100% cash for that month. 69 of 238 calendar
        month-ends (29%, Jan 2007 -> Oct 2026) fall on weekends. The fix
        labels month-ends on the last trading day
        (trading_calendar.month_end), so the SMA reindex finds real values
        and a signal is emitted every month. This DID change signal
        content — it is not a label-only change, and the "signal content
        unchanged" phrasing used for this fix elsewhere is wrong: removing
        the accidental cash deepens the X=3/M=3 dual MaxDD from -29.69%
        to -41.00%. The pre-fix figures in the Validation line below are
        therefore stale; current figures are in
        docs/specs/strategy_commdualmom.md §11.
  - Validation: X=3/M=3 dual (paper's best config): paper reports 7.54% p.a.,
    Sharpe 0.63, MaxDD -30.07% (2007-01-05 -> 2026-02-27). Ours (pre-fix
    code, see deviation (f)): 7.48% p.a.,
    Sharpe 0.61, MaxDD -29.69% (2007-01-05 -> 2026-10-15, Yahoo adjusted
    closes) — near-exact replication on the pre-fix code. Grid structure also matches: dual
    beats relative-only on Sharpe in 11/12 cells; relative-only is
    parameter-fragile (paper's best relative cell X=6/M=1: 11.51%/0.49/
    -63.94%; ours: 10.86%/0.60/-54.61%).

ALGORITHM INTUITION:
  Dual momentum = relative strength (which commodity sectors are leading)
  plus an absolute trend veto (is the leader itself in an uptrend?). Pure
  relative momentum in commodities is forced to hold the "least declining"
  asset during broad bear markets — the paper shows 7 of 12 relative-only
  configs fail to beat a naive benchmark and drawdowns reach -83.75%.
  The SMA filter truncates the left tail: capital sits in cash instead of
  riding leaders down. The bet is that commodity leadership persists
  month-to-month AND that absolute trend is a reliable regime switch.

WHEN IT WORKS:
  Trending commodity regimes where sector leadership rotates but the complex
  stays bid — e.g., the post-2020 inflation surge. All 12 dual configs beat
  the static equal-weight benchmark on Sharpe, return, and Calmar in the
  paper's 2007-2026 test. Works when the SMA filter keeps the strategy out
  of the 2008-style and 2014-15-style commodity bear markets.

WHEN IT DOESN'T:
  Sharp V-reversals: the SMA filter exits leaders just before snap-backs and
  re-enters late (whipsaw). Range-bound commodity markets where no sector
  sustains a 3-12 month trend — the filter keeps the book mostly in cash at
  0% while the benchmark drifts. Fast leadership rotation (X=3) raises
  turnover; the paper models 0 bps costs, so real-world frictions would
  bite the short-lookback configs hardest.

PAPER-UNIQUE ITEMS:
  - The X=Y constraint: the SMA lookback is FORCED to equal the momentum
    lookback ("elegantly preventing parameter overfitting"). This is the
    paper's distinguishing design choice vs Antonacci-style dual momentum
    (which typically uses a 12m formation + 10m/12m SMA as separate params).
  - Benchmark is a static, drifted (never rebalanced) equal-weight of the
    four ETFs: 4.76% p.a. / Sharpe 0.30 / MaxDD -53.25%.
  - 0 bps transaction costs, 0% risk-free rate — the paper isolates signal
    efficacy; live implementation must haircut for frictions.
  - Best config X=3/M=3 is the best of a 12-config grid; the paper shows all
    12, and the edge is robustness across the grid, not the single best cell.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC commodity collapse. The relative-only configs held
    "least-bad" commodity ETFs through the crash (relative X=3/M=1: -69.61%
    MaxDD; X=9/M=1: -83.75%). The dual filter's cash veto is precisely the
    mechanism that avoids this: leaders below their SMA go to 0%.
    [from source]
  - Episode: 2014-2015 energy crash. Energy (DBE) leadership collapsed;
    dual configs with energy exposure cut it once price broke the SMA,
    while relative-only rode it down. Dual X=6/M=1 still drew -58.65% —
    the filter mitigates but does not eliminate single-asset concentration
    risk at M=1. [from source]
  - Episode: 2020 pandemic shock / inflation snap-back. Fast reversals are
    the known whipsaw regime for SMA-gated momentum; expect the filter to
    exit and re-enter late around V-bottoms. [inferred from strategy type]
  - Lesson: breadth M is the drawdown control — M=3 dual configs cluster at
    -30% to -38% MaxDD vs -46% to -68% at M=1. Never run the M=1 configs
    standalone. [from source]

WHERE TO FIND RESULTS:
  - Strategy file: strategy_commdualmom.py (promoted from
    research/sandbox/sandbox_strategy_commdualmom.py 2026-10-15).
  - Source results tables: the Quantpedia article (Tables 1-2), reproduced
    in the docstring validation line above.
  - Paper map row: commdualmom in data/paper_algorithm_map.csv.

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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBA", "DBB", "DBE", "DBP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["_daily.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers.
UNIVERSE = ["DBA", "DBB", "DBE", "DBP"]  # agriculture, base metals, energy, precious metals
TRADING_DAYS_PER_MONTH = 21  # paper's "X-month" lookback in daily bars


def _load_prices(cols=None) -> pd.DataFrame:
    """Daily adjusted closes for the 4-ETF universe.

    Loads from data/DB*_daily.csv if present; downloads via yfinance
    and caches otherwise (CSVs are gitignored regenerable caches).
    """
    if cols is None:
        cols = list(UNIVERSE)
    frames = {}
    for t in cols:
        csv_path = os.path.join(DATA_DIR, f"{t}_daily.csv")
        df = None
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            if df.empty:
                # header-only cache from a rate-limited download: rebuild
                df = None
        if df is None:
            import yfinance as yf

            print(f"[commdualmom] downloading {t} via yfinance...")
            df = yf.download(t, start="2007-01-01", auto_adjust=False, progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if df.empty:
                raise RuntimeError(f"[commdualmom] no data for {t}; not writing an empty cache")
            df.to_csv(csv_path)
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        col = "Adj Close" if "Adj Close" in df.columns else "Close"
        frames[t] = df[col].rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]  # weekdays only
    return px


# ============================================================
# COMMODITY DUAL-MOMENTUM MODE REGISTRY (24 modes)
# ============================================================
COMM_MODE_REGISTRY = {}
for _x in (3, 6, 9, 12):
    for _m in (1, 2, 3):
        COMM_MODE_REGISTRY[f"commdual_x{_x}_m{_m}_rel"] = {
            "label": f"Commodity relative momentum X={_x}m top-{_m} (no SMA filter)",
            "lookback_months": _x,
            "breadth": _m,
            "dual": False,
            "tickers": {"universe": list(UNIVERSE)},
            "citation": (
                f"Quantpedia (2026) 'Dual vs. Single Momentum in Commodities', Case A relative-only, X={_x}, M={_m}."
            ),
        }
        COMM_MODE_REGISTRY[f"commdual_x{_x}_m{_m}_dual"] = {
            "label": f"Commodity dual momentum X={_x}m top-{_m} + SMA filter",
            "lookback_months": _x,
            "breadth": _m,
            "dual": True,
            "tickers": {"universe": list(UNIVERSE)},
            "citation": (
                f"Quantpedia (2026) 'Dual vs. Single Momentum in Commodities', "
                f"Case B dual (price > X-mo SMA), X={_x}, M={_m}."
            ),
        }

MODE_REGISTRY = COMM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "CommDualMom": [
        "commdual_x3_m1_rel",
        "commdual_x3_m1_dual",
        "commdual_x3_m2_rel",
        "commdual_x3_m2_dual",
        "commdual_x3_m3_rel",
        "commdual_x3_m3_dual",
        "commdual_x6_m1_rel",
        "commdual_x6_m1_dual",
        "commdual_x6_m2_rel",
        "commdual_x6_m2_dual",
        "commdual_x6_m3_rel",
        "commdual_x6_m3_dual",
        "commdual_x9_m1_rel",
        "commdual_x9_m1_dual",
        "commdual_x9_m2_rel",
        "commdual_x9_m2_dual",
        "commdual_x9_m3_rel",
        "commdual_x9_m3_dual",
        "commdual_x12_m1_rel",
        "commdual_x12_m1_dual",
        "commdual_x12_m2_rel",
        "commdual_x12_m2_dual",
        "commdual_x12_m3_rel",
        "commdual_x12_m3_dual",
    ],
}


@dataclass
class CommDualMomResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class CommDualMom(Algo):
    """Quantpedia commodity dual momentum: rank by X-mo ROC, SMA veto, monthly."""

    def __init__(self, lookback_months=3, breadth=3, dual=True, mode="commdual_x3_m3_dual", tickers=None, **kwargs):
        # Longest lookback needs 12m of daily history before any signal.
        super().__init__(min_history_days=12 * TRADING_DAYS_PER_MONTH + 5, **kwargs)
        self.lookback_months = lookback_months
        self.breadth = breadth
        self.dual = dual
        self.mode = mode
        t = dict(tickers) if tickers is not None else dict(COMM_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.universe = list(t["universe"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CommDualMom":
        key = mode.lower()
        if key not in COMM_MODE_REGISTRY:
            raise ValueError(f"Unknown commodity dual-momentum mode: {mode}")
        cfg = COMM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return CommDualMom(
            lookback_months=cfg["lookback_months"],
            breadth=cfg["breadth"],
            dual=cfg["dual"],
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> CommDualMomResults:
        prices = _load_prices(self.universe)
        prices = prices.replace(0, np.nan).ffill()
        # PIT: leading NaNs (pre-inception) stay NaN — no forward tricks.
        idx = prices.index
        X = self.lookback_months
        M = self.breadth
        win = X * TRADING_DAYS_PER_MONTH

        # Month-end bars (last trading day of each calendar month).
        me = month_end(prices, "last")
        me = me.dropna(how="all")
        roc = me / me.shift(X) - 1.0  # X-month rate of change on month-end closes
        sma = prices.rolling(win, min_periods=win).mean().reindex(me.index)  # X-month SMA sampled at month-ends
        px_me = me

        # Monthly target weights decided at each month-end close.
        monthly_w = pd.DataFrame(0.0, index=me.index, columns=self.universe)
        valid = roc.notna().all(axis=1) & sma.notna().all(axis=1) & px_me.notna().all(axis=1)
        for t in me.index[valid]:
            r = roc.loc[t].rank(ascending=False, method="first")
            leaders = r[r <= M].index.tolist()
            if self.dual:
                leaders = [a for a in leaders if px_me.loc[t, a] > sma.loc[t, a]]
            if leaders:
                monthly_w.loc[t, leaders] = 1.0 / len(leaders)
            # else: all cash at 0% (row stays 0)

        # Expand to daily: weight decided at month-end close t is held for the
        # whole next month (B.shift(1) in the runner applies it from the next
        # bar's return, i.e. execution at the EOM close).
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        B = B.loc[me.index[valid].min() :]

        prices.pct_change()
        Xg = prices.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return CommDualMomResults(B=B, X=Xg, equity=equity)


__all__ = ["CommDualMom", "COMM_MODE_REGISTRY", "CommDualMomResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in COMM_MODE_REGISTRY:
        _smoke_algo = CommDualMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        _flag = " <== paper best" if _smoke_mode == "commdual_x3_m3_dual" else ""
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)}){_flag}")
    print("paper X=3/M=3 dual: 7.54% / 0.63 / -30.07% (2007-01-05 -> 2026-02-27)")
