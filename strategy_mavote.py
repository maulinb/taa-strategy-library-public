#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Multi-moving-average voting with graduated allocation.

SOURCE:
  - Paper/site: ORIGINAL RESEARCH — Maulin's idea, 2026-10-12. No paper
    publishes this exact rule. The building blocks are textbook: moving
    averages as trend filters (Murphy 1999; Faber 2007's 10-month MA),
    and graduated/partial de-risking instead of binary switches (cf.
    strategy_200dmadefense.py's dma200_graduated mode).
  - Replication status: ORIGINAL RESEARCH — not a replication. There is no
    source claim to validate against; results are reported as-is.
  - What we implemented: daily vote count over SPY moving averages.
    ma_vote_5: 5 votes (price>20MA, 20MA>50MA, 50MA>100MA, 100MA>200MA,
    price>200MA); equity weight = votes/5, remainder in BIL.
    ma_vote_3: 3 votes (price>50MA, 50MA>200MA, price>200MA); weight =
    votes/3.
    ma_vote_binary: same 5 votes but binary — >=3 votes -> 100% SPY,
    <3 votes -> 100% BIL (control: isolates the value of graduation).
    Signal computed on daily close; applied next trading day (one shift,
    no lookahead). Strict > for a bullish vote (ties count bearish).
  - Validation: run `python3 strategy_mavote.py`; per-mode CSV at
    data/mavote_validation_20261012.csv.
  - Our deviations: N/A — original rules.

ALGORITHM INTUITION:
  A single moving average gives a binary, jumpy answer: above it you're
  100% in, below it you're 100% out. That whipsaws — the 200DMA famously
  sells low and buys high in choppy markets. Multiple MAs of different
  lengths form a "trend stack": in a healthy uptrend price sits above the
  20MA, which sits above the 50MA, and so on down to the 200MA. Counting
  how many of those relationships hold turns a binary switch into a
  confidence meter. Full stack (5/5) = strong trend, full equity. Broken
  stack (0/5) = confirmed downtrend, full cash. In between, partial
  exposure — de-risking gradually instead of all at once.

WHEN IT WORKS:
  Trending markets with clean MA stacks: sustained bull runs keep all
  five votes bullish for months (e.g., 2013, 2017, 2019, 2021), and the
  graduated version stays nearly fully invested, tracking buy-and-hold.
  In grinding bears (2022) the votes peel off one by one, de-risking
  progressively rather than waiting for a single late trigger.
  Observed 2008-2026: ma_vote_3 8.82%/0.82/-18.87% beats the classic
  monthly 200DMA->BIL (7.06%/0.77/-19.22%) on all three metrics — the
  extra MAs add real signal. [observed]

WHEN IT DOESN'T:
  Fast V-shaped crashes (2020): all MAs are slow — the stack stays
  bullish through the 30% drop, then flips bearish near the bottom and
  misses the rebound. Same failure mode as every MA system, only
  softened by graduation. Sideways chop: votes flicker 2-3-4, causing
  partial whipsaw (smaller than binary whipsaw, but still a drag).
  Binary had the highest CAGR (9.23%) but the lowest Sharpe (0.77) —
  graduation trades a little return for a smoother ride. [observed]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - Vote-count graduation: equity = votes/N, a linear confidence scale —
    not distance bands (dma200_graduated) and not binary.
  - MA-stack votes (20>50>100>200 alignment) in addition to price-vs-MA
    votes: measures trend *structure*, not just price position.
  - Three-way controlled comparison in one file: 5-vote graduated vs
    3-vote graduated vs 5-vote binary (isolates graduation effect and
    MA-count effect separately).
  - Daily signals on SPY with BIL cash leg; 2007-05-30 start (BIL
    inception) after 200-day warmup.

DRAWDOWN ANATOMY (observed, 2008-03-14 -> 2026-10-12):
  - ma_vote_5: peak 2020-02-19, trough 2020-03-23, -20.00%, recovered
    2020-11-16. Cause: COVID crash — the MA stack stayed bullish into
    the 30-day drop (all MAs slow), flipping bearish near the bottom.
    Graduated weights softened the fall vs buy-hold (-51.48% over the
    same window) but still participated. [observed]
  - ma_vote_3: same episode, -18.87%, recovered 2020-09-01 (faster —
    fewer votes to rebuild). [observed]
  - ma_vote_binary: peak 2022-01-03, trough 2023-03-17, -20.66%,
    recovered 2024-01-29. Cause: 2022 grinding bear + 2023 whipsaw —
    binary flipped fully defensive then fully back in, mistiming the
    October 2022 bottom. [observed]
  Lesson: graduation cuts drawdown depth about as well as binary, but
  re-risks faster after V-shaped recoveries (fewer votes to flip back).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "mavote")
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/mavote_validation_20261012.csv (written by
    __main__)
  - Plots: plots/ (dashboard PNGs named by strategy)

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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["mavote_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

_TICKERS = {
    "equity": "SPY",
    "cash": "BIL",
}

MA_WINDOWS_5 = (20, 50, 100, 200)
BINARY_THRESHOLD = 3  # votes needed for 100% equity in binary mode


MAVOTE_MODE_REGISTRY = {
    "ma_vote_5": {
        "tickers": _TICKERS,
        "label": "5-MA vote, graduated: equity = votes/5",
        "n_votes": 5,
        "graduated": True,
        "citation": (
            "Original research (Maulin's idea, 2026-10-12): 5 votes "
            "(price>20MA, 20MA>50MA, 50MA>100MA, 100MA>200MA, "
            "price>200MA); equity weight = votes/5, rest BIL."
        ),
    },
    "ma_vote_3": {
        "tickers": _TICKERS,
        "label": "3-MA vote, graduated: equity = votes/3",
        "n_votes": 3,
        "graduated": True,
        "citation": (
            "Original research: 3 votes (price>50MA, 50MA>200MA, price>200MA); equity weight = votes/3, rest BIL."
        ),
    },
    "ma_vote_binary": {
        "tickers": _TICKERS,
        "label": "5-MA vote, binary: >=3 votes -> 100% SPY else BIL",
        "n_votes": 5,
        "graduated": False,
        "citation": ("Control mode: same 5 votes, but binary (>=3 -> 100% equity). Isolates the value of graduation."),
    },
}

MODE_REGISTRY = MAVOTE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MAVote": ["ma_vote_5", "ma_vote_3", "ma_vote_binary"]}


class MAVote(Algo):
    """Multi-moving-average voting with graduated allocation."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MAVote":
        key = mode.lower()
        if key not in MAVOTE_MODE_REGISTRY:
            raise ValueError(f"Unknown MAVote mode: {mode}")
        cfg = MAVOTE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MAVote(
            tickers=tickers,
            mode=key,
            n_votes=kwargs.pop("n_votes", cfg["n_votes"]),
            graduated=kwargs.pop("graduated", cfg["graduated"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="ma_vote_5", n_votes=5, graduated=True, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.n_votes = int(n_votes)
        self.graduated = bool(graduated)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = [self.equity, self.cash]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _compute_signal(self, spy):
        """Vote count per day. All inputs causal (rolling means use only
        data through day t). NaN where the 200-day MA is unavailable."""
        ma20 = spy.rolling(20).mean()
        ma50 = spy.rolling(50).mean()
        ma100 = spy.rolling(100).mean()
        ma200 = spy.rolling(200).mean()
        if self.n_votes == 5:
            votes = (
                (spy > ma20).astype(float)
                + (ma20 > ma50).astype(float)
                + (ma50 > ma100).astype(float)
                + (ma100 > ma200).astype(float)
                + (spy > ma200).astype(float)
            )
            valid = ma200.notna()
            votes = votes.where(valid)
            if self.graduated:
                w_sig = votes / 5.0
            else:
                w_sig = (votes >= BINARY_THRESHOLD).astype(float).where(valid)
        elif self.n_votes == 3:
            votes = (spy > ma50).astype(float) + (ma50 > ma200).astype(float) + (spy > ma200).astype(float)
            valid = ma200.notna() & ma50.notna()
            votes = votes.where(valid)
            w_sig = (votes / 3.0).where(valid)
        else:
            raise ValueError(f"Unsupported n_votes={self.n_votes}")
        return w_sig

    def _compute_weights(self, px):
        # Work on the clean trading-day panel: the price cache carries
        # calendar-day rows (NaN on weekends/holidays); drop them so the
        # rolling MAs see consecutive trading days.
        cols = [self.equity, self.cash]
        px = px[cols].dropna()
        if len(px) < 201:
            return px.iloc[0:0][cols], px
        spy = px[self.equity]
        w_sig = self._compute_signal(spy)
        # Next-day execution: signal decided at close t earns from t -> t+1.
        # Repo Convention A: B[t] = position decided at close t; the runner
        # applies the single execution shift B.shift(1), so no shift here
        # (the old internal shift delayed every signal an extra day).
        # Fixed Oct 2026.
        w = w_sig
        B = pd.DataFrame(0.0, index=px.index, columns=cols)
        B[self.equity] = w
        B[self.cash] = 1.0 - w
        # Trim pre-history: no weights before first valid signal.
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], px
        start = ok.index[ok][0]
        B = B.loc[start:]
        self.investable = cols
        # Validate weights sum to 1
        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"MAVote weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, px

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B, px_clean = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("MAVote: no valid weights (check data).")
        cols = [self.equity, self.cash]
        X_d = px_clean[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B.index]
        res = AlgoResult(X_d, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("MULTI-MA VOTING — graduated allocation (Maulin's idea, 2026-10-12)")
    print("=" * 72)
    for mode in MAVOTE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = MAVote.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            print(
                f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
                f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
                f"MaxDD {s['MaxDD']:7.2%}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                }
            )
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "error": str(e)})

    # Benchmarks: SPY buy-and-hold and classic 200-day defense (binary).
    try:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        start = pd.Timestamp(rows[0]["start"])
        spy = px["SPY"].loc[start:].dropna()
        bh = (1 + spy.pct_change(fill_method=None).fillna(0)).cumprod()
        s = compute_stats(bh)
        print(
            f"\n--- SPY buy-hold ---\n  {bh.index[0].date()} -> {bh.index[-1].date()}  "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}",
            flush=True,
        )
    except Exception as e:  # noqa: BLE001
        print(f"\nBuy-hold benchmark failed: {e}", flush=True)

    try:
        from strategy_200dmadefense import DMA200Defense

        algo = DMA200Defense.from_registry("dma200_cash")
        res = algo.run(None)
        # Align to our window for a fair comparison
        eq = res.equity.loc[start:]
        s = compute_stats(eq)
        print(
            f"\n--- dma200_cash (200DMA -> BIL, monthly) ---\n  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}",
            flush=True,
        )
    except Exception as e:  # noqa: BLE001
        print(f"\n200DMA benchmark failed: {e}", flush=True)

    out = os.path.join(DATA, "mavote_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
