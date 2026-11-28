#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Triple simple-moving-average crossover systems.

SOURCE:
  - Paper/site: TEXTBOOK — John J. Murphy, "Technical Analysis of the
    Financial Markets" (1999), ch. 9 on moving averages: the classic
    triple-crossover method uses three SMAs (e.g. 4/9/18 days) where a
    buy signal requires price > fast SMA, fast > middle, middle > slow.
  - Replication status: LABELED RECONSTRUCTION / textbook spec —
    do-not-attribute. Murphy describes the method and its logic, not a
    coded rule set or a backtest; there are no published performance
    figures to validate against. The graduated votes/3 weighting is our
    extension (in the spirit of strategy_mavote.py's graduation): each
    mode counts its three stack-completeness votes and scales equity
    exposure linearly, with a binary >=2-vote control mode.
  - What we implemented (all SMAs causal rolling means; signal on daily
    close, applied next trading day via one shift, no lookahead):
    triple_5_10_20:  votes = (price>SMA5, SMA5>SMA10, SMA10>SMA20);
      equity = votes/3.
    triple_10_20_50: votes = (price>SMA10, SMA10>SMA20, SMA20>SMA50);
      equity = votes/3.
    triple_20_50_200: votes = (price>SMA20, SMA20>SMA50, SMA50>SMA200);
      equity = votes/3.
    triple_binary: 10/20/50 votes, binary — >=2 votes -> 100% SPY,
      <2 votes -> 100% BIL (control: isolates the value of graduation).
    Strict > for a bullish vote (ties count bearish). Weights trimmed
    before the first valid signal (longest SMA of the mode).
  - Validation: run `python3 strategy_ma_triple.py`; per-mode CSV at
    data/ma_triple_validation_20261012.csv. Validated 2026-10-12 on the
    canonical price cache (SPY/BIL through 2026-10-12): triple_5_10_20
    2.76%/0.28/-40.23% (2007-06-27 ->), triple_10_20_50 5.83%/0.59/
    -30.10% (2007-08-09 ->), triple_20_50_200 7.72%/0.75/-16.90%
    (2008-03-14 ->), triple_binary 5.36%/0.47/-36.80% (2007-08-09 ->);
    SPY buy-hold 10.90%/0.55/-55.19% from 2007-06-27. (CSV carries the
    printed 2-decimal figures; full precision was lost when the cache
    was clobbered mid-session — re-run __main__ for full precision.)
    DATA NOTE (2026-10-12): after this validation run,
    data/taa_prices.csv was overwritten by another process (first
    truncated to 2016-11-02, then actively rewritten while this session
    worked). The figures above are from the pre-incident run; re-run
    __main__ once the cache is stable to confirm.
  - Our deviations: N/A — textbook spec, not a replication.

ALGORITHM INTUITION:
  The triple crossover is the textbook refinement of the two-MA cross:
  two SMAs give a single flip; three SMAs require the whole stack to
  line up — price above the fast average, fast above the middle, middle
  above the slow. In a healthy uptrend all three relationships hold; as
  a trend ages the votes peel off top-down (price first, then the fast
  SMA, then the middle), so counting them turns the binary crossover
  into a trend-completeness meter. Full stack (3/3) = young, aligned
  trend, full equity. 0/3 = confirmed downtrend, full cash. Partial
  stacks = transition, partial exposure — de-risking before the final
  crossover fires instead of after.

WHEN IT WORKS:
  Trending markets where the SMA stack stays ordered for months: the
  10/20/50 mode rides sustained bull legs nearly fully invested, and
  the 5/10/20 mode reacts faster to new trends starting. In grinding
  bears (2022) the votes peel off progressively rather than waiting for
  one late cross.
  (Observed numbers moved to the WHEN IT WORKS (observed) section below.)

WHEN IT DOESN'T:
  Fast V-shaped crashes (2020): SMAs are slow — the stack stays bullish
  into the drop, flips bearish near the bottom, and misses the rebound;
  the 20/50/200 mode is the slowest to recover. Sideways chop: votes
  flicker 1-2-3 and the graduated modes grind sideways with partial
  whipsaw (smaller than binary, still a drag). The 5/10/20 mode is the
  noisiest of the three triples.
  (Observed numbers moved to the WHEN IT DOESN'T (observed) section below.)

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - SMA-based tight triples (5/10/20, 10/20/50, 20/50/200) complement
    strategy_mavote.py's mixed 20/50/100/200 stack: same graduation
    idea, but textbook triple-crossover horizons — short/medium/long in
    one file instead of mavote's single spread stack.
  - Stack-completeness votes (price>fast, fast>mid, mid>slow): measures
    trend *structure*, the textbook triple-crossover condition, rather
    than three independent price-vs-MA votes.
  - Four-way controlled comparison: three graduated horizons (fast,
    medium, slow — isolates the speed/noise trade-off) plus a binary
    >=2 control on the medium triple (isolates graduation's value).
  - Daily signals on SPY with BIL cash leg; each mode trimmed to its own
    longest SMA (20/50/200-day warmups respectively).

WHEN IT WORKS (observed):
  Slower triples in sustained trends: triple_20_50_200 posted
  7.72%/0.75/-16.90% (2008-03-14 -> 2026-10-12) — the best risk-adjusted
  of the file, riding multi-month legs nearly fully invested while
  sitting out the worst of early 2008 (its 200-day warmup starts it
  2008-03-14, which flatters the MaxDD vs modes that traded the early
  GFC). The speed/noise trade-off is monotonic: 20/50/200 beats
  10/20/50 (5.83%/0.59/-30.10%) beats 5/10/20 (2.76%/0.28/-40.23%).
  Note: the fast 5/10/20 triple does NOT work — 2.76% CAGR at -40.23%
  MaxDD is a failed configuration on SPY daily data, kept as a
  documented negative. [observed]

WHEN IT DOESN'T (observed):
  Fast V-shaped crashes (2020): SMAs are slow — the stack stays bullish
  into the drop, flips bearish near the bottom, and misses the rebound;
  the 20/50/200 mode is the slowest to recover. Sideways chop: votes
  flicker 1-2-3 and the graduated modes grind sideways with partial
  whipsaw (smaller than binary, still a drag). The 5/10/20 mode is the
  noisiest of the three triples — its -40.23% MaxDD shows fast triples
  can draw down almost as deep as buy-hold (-55.19%) while capturing
  little upside. [observed]

DRAWDOWN ANATOMY (observed):
  - triple_5_10_20: worst drawdown -40.23% [observed depth; peak/trough/
    recovery dates needs review — the price cache was clobbered
    mid-session before episode dates were extracted; recompute after
    the cache stabilizes]
  - triple_10_20_50: worst drawdown -30.10% [observed depth; dates needs
    review — same cache incident]
  - triple_20_50_200: worst drawdown -16.90% [observed depth; dates needs
    review — same cache incident; window starts 2008-03-14]
  - triple_binary: worst drawdown -36.80% [observed depth; dates needs
    review — same cache incident]
  Lesson (depths only): graduation shallows the medium triple's worst
  episode (-30.10% vs binary -36.80%) and here also *beat* binary on
  CAGR (5.83% vs 5.36%) — unlike mavote, where binary had the higher
  return.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "triple") — parent adds
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/ma_triple_validation_20261012.csv (written by
    __main__)
  - Plots: plots/ (dashboard PNGs named by strategy)

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - triple_10_20_50_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 5.85%/0.6144/-29.41% (1993-04-08->2026-11-23). Overlap vs original: +0.03pp CAGR. No discrepancy.
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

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
from functools import lru_cache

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
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["ma_triple_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


_TICKERS = {
    "equity": "SPY",
    "cash": "BIL",
}

BINARY_THRESHOLD = 2  # votes needed for 100% equity in binary mode


TRIPLE_MODE_REGISTRY = {
    "triple_5_10_20": {
        "tickers": _TICKERS,
        "label": "Fast triple 5/10/20, graduated: equity = votes/3",
        "windows": (5, 10, 20),
        "graduated": True,
        "citation": (
            "Textbook spec (Murphy 1999): votes = (price>SMA5, "
            "SMA5>SMA10, SMA10>SMA20); equity weight = votes/3, "
            "rest BIL."
        ),
    },
    "triple_10_20_50": {
        "tickers": _TICKERS,
        "label": "Medium triple 10/20/50, graduated: equity = votes/3",
        "windows": (10, 20, 50),
        "graduated": True,
        "citation": (
            "Textbook spec: votes = (price>SMA10, SMA10>SMA20, SMA20>SMA50); equity weight = votes/3, rest BIL."
        ),
    },
    "triple_20_50_200": {
        "tickers": _TICKERS,
        "label": "Slow triple 20/50/200, graduated: equity = votes/3",
        "windows": (20, 50, 200),
        "graduated": True,
        "citation": (
            "Textbook spec: votes = (price>SMA20, SMA20>SMA50, SMA50>SMA200); equity weight = votes/3, rest BIL."
        ),
    },
    "triple_binary": {
        "tickers": _TICKERS,
        "label": "Medium triple 10/20/50, binary: >=2 votes -> 100% SPY else BIL",
        "windows": (10, 20, 50),
        "graduated": False,
        "citation": (
            "Control mode: same 10/20/50 votes, but binary (>=2 -> 100% equity). Isolates the value of graduation."
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg (rest of the graduated allocation) is the synthetic
    # DTB3-accrued T-bill series ("TBILL", built in run() from FRED
    # DTB3 — same construction as strategy_shu_jump.py), so the track
    # record extends to the first 50-day signal (measured graded start
    # 1993-04-08) with no duration change. The 10/20/50 votes and graduation are identical
    # to the original; only the cash leg's return series changes (DTB3 ≈
    # BIL + ~0.13pp/yr, the fund's expense ratio — measured overlap cost
    # in the docstring).
    "triple_10_20_50_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "label": "Medium triple 10/20/50, extended, graduated: equity = votes/3",
        "windows": (10, 20, 50),
        "graduated": True,
        "fred": ["DTB3"],
        "citation": (
            "Textbook spec: votes = (price>SMA10, SMA10>SMA20, SMA20>SMA50); equity weight = votes/3, rest TBILL. "
            "_ext: held cash is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
}

MODE_REGISTRY = TRIPLE_MODE_REGISTRY


class TripleSMA(Algo):
    """Triple SMA crossover systems with graduated allocation."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TripleSMA":
        key = mode.lower()
        if key not in TRIPLE_MODE_REGISTRY:
            raise ValueError(f"Unknown TripleSMA mode: {mode}")
        cfg = TRIPLE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TripleSMA(
            tickers=tickers,
            mode=key,
            windows=kwargs.pop("windows", cfg["windows"]),
            graduated=kwargs.pop("graduated", cfg["graduated"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="triple_10_20_50", windows=(10, 20, 50), graduated=True, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.windows = tuple(int(w) for w in windows)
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
        """Triple stack-completeness votes per day. All inputs causal
        (rolling SMAs use only data through day t). NaN before the
        longest SMA is available."""
        f, m, s = self.windows
        sma_f = spy.rolling(f).mean()
        sma_m = spy.rolling(m).mean()
        sma_s = spy.rolling(s).mean()
        votes = (spy > sma_f).astype(float) + (sma_f > sma_m).astype(float) + (sma_m > sma_s).astype(float)
        valid = sma_s.notna()
        votes = votes.where(valid)
        if self.graduated:
            w_sig = votes / 3.0
        else:
            w_sig = (votes >= BINARY_THRESHOLD).astype(float).where(valid)
        return w_sig

    def _compute_weights(self, px):
        # Work on the clean trading-day panel: the price cache carries
        # calendar-day rows (NaN on weekends/holidays); drop them so the
        # rolling SMAs see consecutive trading days.
        cols = [self.equity, self.cash]
        px = px[cols].dropna()
        if len(px) < max(self.windows) + 1:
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
            raise RuntimeError(f"TripleSMA weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, px

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        if self.cash == "TBILL" and self.cash not in px.columns:
            # _ext mode, standalone path (main()): build the synthetic
            # DTB3 T-bill leg here; the runner path injects it in run().
            px = px.copy()
            px[self.cash] = _synthetic_tbill_prices(px.index, _load_dtb3())
        B, px_clean = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("TripleSMA: no valid weights (check data).")
        cols = [self.equity, self.cash]
        X_d = px_clean[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B.index]
        res = AlgoResult(X_d, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # _compute_weights selects [equity, cash] only, so no stale
            # BIL column can ride along. Originals (cash == "BIL") are
            # untouched.
            S = S.copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("TRIPLE SMA CROSSOVER (Murphy 1999 textbook spec, labeled reconstruction)")
    print("=" * 72)
    for mode in TRIPLE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = TripleSMA.from_registry(mode)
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

    # Benchmark: SPY buy-and-hold over the same window.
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

    out = os.path.join(DATA, "ma_triple_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
