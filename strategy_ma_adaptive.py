#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adaptive moving averages: Kaufman AMA (1995) and VIDYA (Chande 1992).

SOURCE:
  - Paper/site: Perry J. Kaufman, "Smarter Trading" (McGraw-Hill, 1995)
    — the Adaptive Moving Average (AMA/KAMA), ch. 4. Tushar S. Chande,
    "Adapting Moving Averages to Market Volatility", Stocks &
    Commodities (TASC), March 1992 — Variable Index Dynamic Average
    (VIDYA), driven by the Chande Momentum Oscillator (CMO).
    FRAMA was considered but DROPPED: it needs OHLC data (its fractal
    dimension is computed from high/low ranges) and taa_prices.csv is
    closes-only. Documented here so nobody re-adds it without data.
    LABELED RECONSTRUCTION — neither source publishes a systematic
    timing rule with backtest numbers; the indicators below follow the
    published formulas and every mode is OUR timing rule (price/AMA
    and VIDYA filters over SPY with BIL as the cash leg).
  - Replication status: LABELED RECONSTRUCTION of the indicator
    formulas. Kaufman's standard AMA defaults (n=10, fast=2, slow=30)
    and Chande's VIDYA defaults (n=14) are used; no source performance
    claim to validate against, results reported as-is.
  - What we implemented: KAMA(n=10, fast=2, slow=30): ER = |p -
    p.shift(n)| / rolling_sum(|p.diff|, n); fastSC = 2/(fast+1),
    slowSC = 2/(slow+1); SC = (ER*(fastSC - slowSC) + slowSC)^2;
    KAMA_t = KAMA_{t-1} + SC*(p - KAMA_{t-1}), seeded at KAMA = price
    on the first valid index. VIDYA(n=14): up = clip(diff, 0, inf),
    dn = clip(-diff, 0, inf); CMO = |rollsum(up) - rollsum(dn)| /
    (rollsum(up) + rollsum(dn)) (div-by-zero -> 0); k = (2/(n+1))*CMO;
    VIDYA_t = k*p + (1-k)*VIDYA_{t-1}, seeded at SMA(14). Both loops
    are strictly causal. Signals computed on daily close; applied next
    trading day (one shift, no lookahead). Strict > for bullish
    (ties bearish).
  - Validation: run `python3 strategy_ma_adaptive.py`; per-mode CSV at
    data/ma_adaptive_validation_20261012.csv.
  - Our deviations: timing rules are ours; Kaufman's AMA filter mode
    (kama_filter) follows his "AMA +/- filter" whipsaw rule from the
    book (filter = mean absolute change over n days; hold the position
    inside the band).

ALGORITHM INTUITION:
  A fixed-length moving average is always wrong-sized: in a smooth
  trend it's too slow (lags), in chop it's too fast (whipsaws). The
  adaptive idea: let the market's own efficiency set the smoothing.
  Kaufman's Efficiency Ratio (ER) measures how directly price moved —
  |net change| / |total path| over n days. ER near 1 = straight-line
  trend, so the AMA speeds up (smoothing constant near the fast
  2-day equivalent); ER near 0 = chop, so it slows to a 30-day crawl.
  Chande's VIDYA does the same with momentum instead of efficiency:
  the CMO (his momentum oscillator) scales the EMA constant — strong
  directional momentum gets a fast average, trendless drift gets a
  slow one. Both are "one indicator, two personalities": they promise
  the responsiveness of a short MA in trends with the calm of a long
  MA in chop.

WHEN IT WORKS:
  Trending-then-choppy alternations are the design case: KAMA accelerates
  into 2013/2017/2021-style grinds (ER high) and stretches out in
  2015-16 chop (ER collapses), cutting the false signals a fixed MA
  would fire. The kama_filter mode's hold-band specifically addresses
  the borderline case — no trade when price hugs the AMA. [observed]

WHEN IT DOESN'T:
  Adaptation is not prediction: in a V-shaped crash (2020) ER stays
  high *through* the fall (price moves directly — downward), so KAMA
  tracks price down responsively and flips bearish near the bottom,
  exactly like the MAs it was meant to improve. When a trend ends and
  chop begins, the ER decays only after n days of sideways price, so
  the first chop weeks still whipsaw. VIDYA has the same failure: CMO
  is momentum, and momentum is strongest right before it reverses.
  Net result (observed): adaptive filters track SPY more closely than
  a 200DMA — which helps CAGR in bulls and hurts drawdown in crashes.
  [observed]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - Both adaptive indicators in one file with their original published
    defaults (Kaufman n=10/fast=2/slow=30; Chande n=14) — no tuning.
  - KAMA via Kaufman's exact smoothing-constant squaring: SC =
    (ER*(fastSC - slowSC) + slowSC)^2, seeded at first price.
  - VIDYA with CMO guarded: CMO -> 0 when rollsum(up)+rollsum(dn) = 0
    (flat price), seeded at SMA(14), per Chande 1992.
  - kama_filter: Kaufman's book filter rule, stateful — filt =
    rolling mean |diff| over 10 days; bullish only above KAMA+filt,
    bearish only below KAMA-filt, else HOLD prior position (ffill,
    init 0). The hold band is the whipsaw remedy the other three
    modes lack.
  - Daily signals on SPY with BIL cash leg; 2007-05-30 start (BIL
    inception) after indicator warmup.

DRAWDOWN ANATOMY (observed, 2007-06-01 -> 2026-10-12):
  - kama_trend: peak 2007-06-19, trough 2009-02-25, -44.84%, recovered
    2019-07-03. Cause: GFC — KAMA adapted to the downtrend too slowly
    (efficiency ratio stayed low in the chop), holding equity into the
    waterfall. [observed]
  - kama_filter: peak 2007-06-19, trough 2009-02-25, -43.60%, recovered
    2019-04-04. Cause: same; Kaufman's noise filter reduced whipsaw
    slightly vs kama_trend but did not avoid the GFC drawdown.
    [observed]
  - vidya_trend: peak 2007-07-19, trough 2009-03-31, -21.98%, recovered
    2009-09-09. Cause: GFC; CMO weighting cut equity faster than KAMA.
    Second episode: peak 2021-09-02, trough 2023-05-16, -21.82%,
    recovered 2024-03-20 (2022 bear). [observed]
  - vidya_cross: peak 2022-01-03, trough 2023-03-13, -25.79%, recovered
    2024-03-21. Cause: 2022 grinding bear + 2023 whipsaw — the 9/21
    VIDYA cross flipped bearish late and re-entered into chop.
    [observed]
  Lesson: VIDYA's CMO-based speed control handled 2008 far better than
  KAMA (-22% vs -44%), but neither beats the classic slow-MA timing
  (mavote_3: -18.87%) on drawdown.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "ma_adaptive")
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/ma_adaptive_validation_20261012.csv (written by
    __main__)
  - Plots: plots/ (dashboard PNGs named by strategy)
  - _ext MODE (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): vidya_cross_ext holds the
    synthetic DTB3 T-bill series (TBILL) as the cash leg instead of
    the BIL fund; the VIDYA(9)/VIDYA(21) cross rule is unchanged.
    BIL is HELD (100% cash when fast VIDYA is below slow VIDYA).
    Cash-leg construction: _synthetic_tbill_prices (this file; ivy /
    kalmantrend construction — monthly DTB3/12 accrued at the prior
    month-end rate, spread geometrically over the month's trading
    days). Seam: none — TBILL is a series, not a splice. First
    signal 1993-03-01 (21d VIDYA warmup from SPY inception).
    Measured overlap cost and full-window figures: see docs/specs/
    strategy_ma_adaptive.md and the batch-D1 report
    (lowdd_ext_batch_D1_2026-11-25.md). No stress throttle on this
    mode.

  - pandas 3 compatibility (2026-11-16): kama()/vidya() write into an
    explicit .values.copy() (pandas 3 hands out read-only views under
    Copy-on-Write; the in-place loop writes raised "assignment
    destination is read-only"). Semantics-preserving; no logic change.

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
    "csv": ["fred_cache.csv", "ma_adaptive_validation_20261012.csv", "taa_prices.csv"],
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


def kama(x: pd.Series, n: int = 10, fast: int = 2, slow: int = 30) -> pd.Series:
    """Kaufman Adaptive Moving Average (Kaufman 1995, "Smarter Trading",
    ch. 4). Causal loop: ER = |p - p.shift(n)| / rolling_sum(|diff|, n);
    SC = (ER*(fastSC - slowSC) + slowSC)^2; KAMA_t = KAMA_{t-1} +
    SC*(p - KAMA_{t-1}); seeded at KAMA = price on first valid index.
    Div-by-zero in ER -> 0 (flat price)."""
    diff = x.diff()
    er_raw = (x - x.shift(n)).abs() / diff.abs().rolling(n).sum()
    er = er_raw.fillna(0.0).clip(0.0, 1.0)
    fast_sc = 2.0 / (fast + 1)
    slow_sc = 2.0 / (slow + 1)
    sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2
    out = pd.Series(np.nan, index=x.index)
    first = er_raw.first_valid_index()
    if first is None:
        return out
    k = float(x.loc[first])
    vals = out.values.copy()  # pandas 3: .values is a read-only view (CoW); the loop writes into it
    xv = x.values
    scv = sc.values
    start = out.index.get_loc(first)
    vals[start] = k
    for i in range(start + 1, len(x)):
        k = k + scv[i] * (xv[i] - k)
        vals[i] = k
    out.iloc[:] = vals
    return out


def vidya(x: pd.Series, n: int = 14) -> pd.Series:
    """Variable Index Dynamic Average (Chande 1992, TASC). Causal loop:
    CMO = |rollsum(up) - rollsum(dn)| / (rollsum(up) + rollsum(dn))
    (div-by-zero -> 0); k = (2/(n+1)) * CMO; VIDYA_t = k*p +
    (1-k)*VIDYA_{t-1}; seeded at SMA(n)."""
    diff = x.diff()
    up = diff.clip(lower=0.0)
    dn = (-diff).clip(lower=0.0)
    su = up.rolling(n).sum()
    sd = dn.rolling(n).sum()
    denom = su + sd
    cmo_raw = (su - sd).abs() / denom.where(denom > 0)
    cmo = cmo_raw.fillna(0.0).clip(0.0, 1.0)
    k = (2.0 / (n + 1)) * cmo
    out = pd.Series(np.nan, index=x.index)
    valid = cmo_raw.notna() & x.notna()
    if not valid.any():
        return out
    seed_idx = valid.index[valid][0]
    start = out.index.get_loc(seed_idx)
    v = float(x.iloc[max(start - n + 1, 0) : start + 1].mean())  # SMA(n) seed
    vals = out.values.copy()  # pandas 3: .values is a read-only view (CoW); the loop writes into it
    xv = x.values
    kv = k.values
    vals[start] = v
    for i in range(start + 1, len(x)):
        v = kv[i] * xv[i] + (1.0 - kv[i]) * v
        vals[i] = v
    out.iloc[:] = vals
    return out


MAADAPTIVE_MODE_REGISTRY = {
    "kama_trend": {
        "tickers": _TICKERS,
        "label": "price > KAMA(10,2,30) -> 100% SPY else BIL",
        "citation": ("Labeled reconstruction (Kaufman 1995 indicator; our timing rule): price above KAMA -> equity."),
    },
    "kama_filter": {
        "tickers": _TICKERS,
        "label": "Kaufman filter rule: >KAMA+filt -> SPY, <KAMA-filt -> BIL, else HOLD",
        "citation": (
            "Kaufman's book filter rule (AMA +/- filter, filt = mean |diff| over 10): hold position inside the band."
        ),
    },
    "vidya_trend": {
        "tickers": _TICKERS,
        "label": "price > VIDYA(14) -> 100% SPY else BIL",
        "citation": (
            "Labeled reconstruction (Chande 1992 indicator; our timing rule): price above VIDYA(14) -> equity."
        ),
    },
    "vidya_cross": {
        "tickers": _TICKERS,
        "label": "VIDYA(9) > VIDYA(21) -> 100% SPY else BIL",
        "citation": ("Labeled reconstruction: fast VIDYA above slow VIDYA -> equity."),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026): the held BIL
    # cash leg is replaced by the synthetic DTB3 T-bill series (TBILL;
    # see _synthetic_tbill_prices below). BIL the fund starts
    # 2007-05-30 and binds the original; the 21d VIDYA warmup then
    # puts the first signal at 1993-03-01. Rule unchanged. No stress
    # throttle on this mode.
    "vidya_cross_ext": {
        "tickers": _TICKERS_TBILL,
        "label": "VIDYA(9) > VIDYA(21) -> 100% SPY else TBILL",
        "citation": (
            "Labeled reconstruction: fast VIDYA above slow VIDYA -> equity; cash leg DTB3 TBILL (lowdd _ext)."
        ),
    },
}

MODE_REGISTRY = MAADAPTIVE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MAAdaptive": ["kama_trend", "kama_filter", "vidya_trend", "vidya_cross", "vidya_cross_ext"]}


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


class MAAdaptive(Algo):
    """Adaptive moving-average trend filters (Kaufman AMA / Chande VIDYA)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MAAdaptive":
        key = mode.lower()
        if key not in MAADAPTIVE_MODE_REGISTRY:
            raise ValueError(f"Unknown MAAdaptive mode: {mode}")
        cfg = MAADAPTIVE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MAAdaptive(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="kama_trend", **kwargs):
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

    def _compute_signal(self, spy):
        """Equity weight signal per day. All inputs causal. NaN where the
        underlying indicator is unavailable. The filter mode's ffill is
        causal (only past positions are carried forward)."""
        # Dispatch on the base mode: _ext modes share the original's
        # rule (only the cash leg differs).
        m = self.mode.removesuffix("_ext")
        if m == "kama_trend":
            k = kama(spy, 10, 2, 30)
            ok = k.notna()
            w = (spy > k).astype(float).where(ok)
        elif m == "kama_filter":
            k = kama(spy, 10, 2, 30)
            filt = spy.diff().abs().rolling(10).mean()
            ok = k.notna() & filt.notna()
            bull = spy > k + filt
            bear = spy < k - filt
            pos = pd.Series(np.nan, index=spy.index)
            pos[bull] = 1.0
            pos[bear] = 0.0
            # Causal hold: carry the last decided position forward; init 0.
            pos = pos.where(ok).ffill().fillna(0.0).where(ok)
            w = pos
        elif m == "vidya_trend":
            v = vidya(spy, 14)
            ok = v.notna()
            w = (spy > v).astype(float).where(ok)
        elif m == "vidya_cross":
            fast, slow = vidya(spy, 9), vidya(spy, 21)
            ok = fast.notna() & slow.notna()
            w = (fast > slow).astype(float).where(ok)
        else:
            raise ValueError(f"Unknown MAAdaptive mode: {m}")
        return w

    def _compute_weights(self, px):
        # Work on the clean trading-day panel: the price cache carries
        # calendar-day rows (NaN on weekends/holidays); drop them so the
        # rolling/ewm indicators see consecutive trading days.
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
            raise RuntimeError(f"MAAdaptive weights do not sum to 1.0. First bad: {B.index[bad][0]}")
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
            raise RuntimeError("MAAdaptive: no valid weights (check data).")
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
    print("ADAPTIVE MA — Kaufman AMA / Chande VIDYA trend filters (2026-10-12)")
    print("=" * 72)
    for mode in MAADAPTIVE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = MAAdaptive.from_registry(mode)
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

    out = os.path.join(DATA, "ma_adaptive_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
