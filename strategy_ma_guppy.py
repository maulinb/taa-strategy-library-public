#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Guppy Multiple Moving Average (GMMA) trend systems.

SOURCE:
  - Paper/site: Daryl Guppy, "Trend Trading" (1998) — the GMMA charting
    framework: 6 short-term EMAs (traders: 3,5,8,10,12,15) and 6 long-term
    EMAs (investors: 30,35,40,45,50,60). All EMAs causal here via
    pandas ewm(span=..., adjust=False).
  - Replication status: LABELED RECONSTRUCTION — do-not-attribute. Guppy
    published a chart-reading framework, not a coded rule set or a
    backtest; there are no published performance figures to validate
    against. The three modes below are our operationalizations of his
    described concepts (full trader/investor agreement, band separation
    as a trend-strength meter, compression-then-breakout entries).
  - What we implemented:
    gmma_trend: classic Guppy rule — 100% SPY when ALL 6 short EMAs are
      above ALL 6 long EMAs (i.e. all 36 short-vs-long pairs agree),
      else 100% BIL. This is exactly gmma_grad == 1.0 made binary.
    gmma_grad: graduated — w = (# of 36 short-vs-long pairs with
      short>long)/36, a "trend compression meter" reading of how much of
      the GMMA structure is in bullish alignment.
    gmma_compression: Guppy's compression/squeeze idea, made mechanical.
      compression = (max(short)-min(short))/min(short); the short group
      is "compressed" when this falls below its own trailing 63-day
      20th percentile. ENTER SPY when compressed AND price closes above
      max(short) (breakout from the squeeze). EXIT to BIL when any short
      EMA < any long EMA (the trader/investor agreement breaks).
      Stateful: position is enter/exit-event driven, ffilled, starts
      flat (0). On a day with both enter and exit signals, EXIT wins
      (defensive priority).
    Signal computed on daily close; applied next trading day (one shift,
    no lookahead). Strict > for bullish comparisons (ties bearish). A
    63-day warmup covers the longest EMA span (60) and the 63-day
    compression-quantile lookback.
  - Validation: run `python3 strategy_ma_guppy.py`; per-mode CSV at
    data/ma_guppy_validation_20261012.csv. Validated 2026-10-12 on the
    canonical price cache (SPY/BIL through 2026-10-12): gmma_trend
    5.14%/0.53/-21.26%, gmma_grad 8.07%/0.74/-19.01%,
    gmma_compression 2.54%/0.33/-24.57% (window 2007-08-29 -> 2026-10-12;
    SPY buy-hold 11.15%/0.57/-55.19% over the same window).
    DATA NOTE (2026-10-12): after this validation run, data/taa_prices.csv
    was overwritten by another process (first truncated to 2016-11-02,
    then actively rewritten while this session worked). The figures above
    are from the pre-incident run; re-run __main__ once the cache is
    stable to confirm.
  - Our deviations: N/A — reconstruction, not replication.

ALGORITHM INTUITION:
  A single EMA is a point estimate of trend; twelve EMAs are a picture.
  Guppy's insight is that the *relationship* between the two groups is
  the signal: when all six fast EMAs sit above all six slow EMAs, both
  short-term traders and long-term investors are positioned long and the
  trend is institutionally backed. The distance between the groups —
  compression vs expansion — measures consensus strength: a tight bundle
  of fast EMAs (compression) means traders have reached agreement, and a
  price break above the bundle is the breakout Guppy traders trade.
  The graduated mode turns that picture into a meter: 36 pair-votes tell
  you exactly how much of the structure agrees, so exposure scales with
  conviction instead of flipping on one crossover.

WHEN IT WORKS:
  Clean institutional trends where the EMA stack fans out and stays
  ordered (2013, 2017, 2019, 2021): trend mode stays fully invested,
  grad mode runs near full weight, and compression entries catch the
  early expansion phase. Grinding bears (2022): the long group holds the
  short group down and the system sits in BIL for months.
  Observed 2007-08-29 -> 2026-10-12: gmma_grad 8.07%/0.74/-19.01% is the
  clear winner — the 36-pair meter keeps partial exposure through
  choppy transitions instead of flipping fully out and back. gmma_trend
  (binary full-agreement) trails at 5.14%/0.53/-21.26%: requiring all 36
  pairs costs too much whipsaw. [observed]

WHEN IT DOESN'T:
  Fast V-shaped crashes (2020): twelve EMAs are all slow — the stack
  stays bullish through the 30% drop, flips bearish near the bottom,
  and re-risks late. Sideways chop: the compression mode can enter on a
  squeeze-breakout that immediately fails, then sit out the whipsaw in
  BIL — safe but return-dragging. Compression entries are the most
  timing-sensitive mode of the three and the most exposed to false
  breakouts.
  Observed 2007-08-29 -> 2026-10-12: gmma_compression managed only
  2.54%/0.33/-24.57% — the squeeze-breakout timing does not pay on SPY
  daily data; false breakouts and late re-entries after the exit rule
  (any short < any long) fires mid-trend eat the return. All three modes
  cut buy-hold's -55.19% MaxDD roughly in half, but only the graduated
  meter kept respectable upside. [observed]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - 36-pair agreement meter (gmma_grad): exposure = fraction of
    short-vs-long EMA pairs in bullish alignment — a finer confidence
    scale than mavote's 5-vote stack, at the daily-trader horizon.
  - Mechanical compression rule: trailing-quantile squeeze detector
    (63d, 20th pct) + breakout trigger + stateful position — Guppy
    described the squeeze visually; this file makes it executable.
  - Controlled trio: binary full-agreement vs graduated meter vs
    squeeze-breakout, isolating whether the GMMA's value is in the
    strict rule, the confidence scale, or the entry timing.
  - EMA-based (adjust=False, fully causal) vs mavote's and triple's
    SMA-based votes: faster response at the cost of more noise.
  - Daily signals on SPY with BIL cash leg; 2007-08 start (BIL inception
    + 63-day warmup) after trimming.

DRAWDOWN ANATOMY (observed, 2007-08-29 -> 2026-10-12):
  - gmma_trend: worst drawdown -21.26% [observed depth; peak/trough/
    recovery dates needs review — the price cache was clobbered
    mid-session before episode dates were extracted; recompute after
    the cache stabilizes]
  - gmma_grad: worst drawdown -19.01% [observed depth; dates needs
    review — same cache incident]
  - gmma_compression: worst drawdown -24.57% [observed depth; dates
    needs review — same cache incident]
  Lesson (depths only): graduation shallows the worst episode vs the
  binary rule (-19.01% vs -21.26%), while the compression mode's
  stop-start entries deepen it (-24.57%) despite spending the most time
  in cash.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "guppy") — parent adds
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/ma_guppy_validation_20261012.csv (written by
    __main__)
  - Plots: plots/ (dashboard PNGs named by strategy)
  - _ext MODE (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): gmma_grad_ext holds the synthetic
    DTB3 T-bill series (TBILL) as the cash leg instead of the BIL fund;
    the graduated GMMA rule is unchanged. BIL is HELD (the graduated
    remainder sleeve). Cash-leg construction: _synthetic_tbill_prices
    (this file; ivy / kalmantrend construction — monthly DTB3/12
    accrued at the prior month-end rate, spread geometrically over
    the month's trading days). Seam: none — TBILL is a series, not a
    splice. First signal 1993-04-26 (63d warmup from SPY inception).
    Measured overlap cost and full-window figures: see docs/specs/
    strategy_ma_guppy.md and the batch-D1 report
    (lowdd_ext_batch_D1_2026-11-25.md). No stress throttle on this
    mode.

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
    "csv": ["fred_cache.csv", "ma_guppy_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

_TICKERS = {
    "equity": "SPY",
    "cash": "BIL",
}

_TICKERS_TBILL = {
    "equity": "SPY",
    "cash": "TBILL",
}

SHORT_SPANS = (3, 5, 8, 10, 12, 15)
LONG_SPANS = (30, 35, 40, 45, 50, 60)
N_PAIRS = len(SHORT_SPANS) * len(LONG_SPANS)  # 36
WARMUP_DAYS = 63  # covers the longest EMA span (60) and the 63d
# compression-quantile lookback
COMPRESSION_LOOKBACK = 63
COMPRESSION_QUANTILE = 0.2


GUPPY_MODE_REGISTRY = {
    "gmma_trend": {
        "tickers": _TICKERS,
        "label": ("Classic Guppy rule: all 6 short EMAs above all 6 long EMAs -> 100% SPY, else 100% BIL"),
        "citation": (
            "Labeled reconstruction of Guppy (1998) 'Trend "
            "Trading': the classic rule — full trader/investor "
            "agreement (all 36 short-vs-long pairs bullish) "
            "means 100% equity, anything less means cash."
        ),
    },
    "gmma_grad": {
        "tickers": _TICKERS,
        "label": ("Graduated: equity weight = (# of 36 short-vs-long pairs with short>long)/36"),
        "citation": (
            "Labeled reconstruction: the GMMA agreement structure "
            "as a confidence meter — weight = bullish pairs / 36, "
            "rest in BIL."
        ),
    },
    "gmma_compression": {
        "tickers": _TICKERS,
        "label": (
            "Squeeze-breakout: enter SPY when short-group compression "
            "< trailing 63d 20th pctile AND price > max(short); "
            "exit to BIL when any short < any long"
        ),
        "citation": (
            "Labeled reconstruction of Guppy's compression idea: "
            "compression=(max(short)-min(short))/min(short); "
            "enter on squeeze+breakout, exit when trader/investor "
            "agreement breaks. Stateful, starts flat."
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026): the held BIL
    # cash leg is replaced by the synthetic DTB3 T-bill series (TBILL;
    # see _synthetic_tbill_prices below). BIL the fund starts
    # 2007-05-30 and binds the original; the 63d GMMA warmup then
    # puts the first signal at 1993-04-26. Rule unchanged. No stress
    # throttle on this mode.
    "gmma_grad_ext": {
        "tickers": _TICKERS_TBILL,
        "label": ("Graduated: equity weight = (# of 36 short-vs-long pairs with short>long)/36, DTB3 cash"),
        "citation": (
            "Labeled reconstruction: the GMMA agreement structure "
            "as a confidence meter — weight = bullish pairs / 36, "
            "rest in TBILL (synthetic DTB3 T-bill series, lowdd _ext)."
        ),
    },
}

MODE_REGISTRY = GUPPY_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GuppyGMMA": ["gmma_trend", "gmma_grad", "gmma_compression", "gmma_grad_ext"]}


# ============================================================
# SYNTHETIC T-BILL CASH LEG (low-drawdown _ext, Nov 25, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized %)
# / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1 — the rate
# actually known when month m begins. Validated Nov 2026 (ivy):
# 1.52% CAGR vs BIL's 1.39% over 2007-05-30 -> 2026-11-10 (gap ~
# BIL's expense ratio; the synthetic series carries no fund fee).
# The _ext mode holds TBILL, never VFISX (VFISX is 1-3y duration,
# not cash — audit §3.1 rule 4 / §4).


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=os.path.join(DATA, "fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series (see above)."""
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


class GuppyGMMA(Algo):
    """Guppy Multiple Moving Average trend systems (labeled reconstruction)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GuppyGMMA":
        key = mode.lower()
        if key not in GUPPY_MODE_REGISTRY:
            raise ValueError(f"Unknown GuppyGMMA mode: {mode}")
        cfg = GUPPY_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return GuppyGMMA(
            tickers=tickers,
            mode=key,
            **kwargs,
        )

    def __init__(self, tickers, mode="gmma_trend", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # _ext mode: TBILL is synthetic (not a column of taa_prices.csv)
        # — build it from FRED DTB3 on the cache index.
        if self.cash == "TBILL":
            px["TBILL"] = _synthetic_tbill_prices(px.index, _load_dtb3())
        needed = [self.equity, self.cash]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _ema_panels(self, spy):
        """Causal EMA panels via ewm(adjust=False). Returns (shorts, longs)
        DataFrames with one column per span."""
        shorts = pd.concat({f"s{n}": spy.ewm(span=n, adjust=False).mean() for n in SHORT_SPANS}, axis=1)
        longs = pd.concat({f"l{n}": spy.ewm(span=n, adjust=False).mean() for n in LONG_SPANS}, axis=1)
        return shorts, longs

    def _compute_signal(self, spy):
        """Signal per day, NaN outside the warmup. All inputs causal."""
        # Dispatch on the base mode: _ext modes share the original's
        # rule (only the cash leg differs).
        m = self.mode.removesuffix("_ext")
        shorts, longs = self._ema_panels(spy)
        valid = pd.Series(True, index=spy.index)
        valid.iloc[:WARMUP_DAYS] = False

        short_min = shorts.min(axis=1)
        short_max = shorts.max(axis=1)
        long_max = longs.max(axis=1)

        if m == "gmma_trend":
            # All 6 short EMAs above all 6 long EMAs == all 36 pairs agree.
            bullish = short_min > long_max
            w_sig = bullish.astype(float).where(valid)
        elif m == "gmma_grad":
            pairs = sum(
                (shorts[c] > longs[d]).astype(float) for c in shorts.columns for d in longs.columns
            )  # 36 pairwise votes
            w_sig = (pairs / N_PAIRS).where(valid)
        elif m == "gmma_compression":
            comp = (short_max - short_min) / short_min
            thresh = comp.rolling(COMPRESSION_LOOKBACK).quantile(COMPRESSION_QUANTILE)
            valid_c = valid & thresh.notna()
            compressed = (comp < thresh).fillna(False)
            enter_sig = compressed & (spy > short_max) & valid_c
            exit_sig = (short_min < long_max) & valid_c
            pos = pd.Series(np.nan, index=spy.index, dtype=float)
            pos[enter_sig] = 1.0
            pos[exit_sig] = 0.0  # exit wins on same-day conflict
            pos = pos.ffill().fillna(0.0)  # starts flat
            w_sig = pos.where(valid_c)
        else:
            raise ValueError(f"Unknown mode: {self.mode}")
        return w_sig

    def _compute_weights(self, px):
        # Work on the clean trading-day panel: the price cache carries
        # calendar-day rows (NaN on weekends/holidays); drop them so the
        # EMAs see consecutive trading days.
        cols = [self.equity, self.cash]
        px = px[cols].dropna()
        if len(px) < WARMUP_DAYS + 2:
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
            raise RuntimeError(f"GuppyGMMA weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, px

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        # _ext mode: the runner's panel carries no TBILL column (it is
        # a synthetic series, not a ticker) — build it on the handed
        # index from FRED DTB3. Fails loudly if DTB3 is unavailable;
        # never silently degrades to 0% cash.
        if self.cash == "TBILL" and "TBILL" not in px.columns:
            px = px.copy()
            px["TBILL"] = _synthetic_tbill_prices(px.index, _load_dtb3())
        B, px_clean = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("GuppyGMMA: no valid weights (check data).")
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
    print("GUPPY MULTIPLE MOVING AVERAGE (Guppy 1998, labeled reconstruction)")
    print("=" * 72)
    for mode in GUPPY_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = GuppyGMMA.from_registry(mode)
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

    out = os.path.join(DATA, "ma_guppy_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
