#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MARK MINERVINI VOLATILITY CONTRACTION PATTERN (VCP) BREAKOUT — monthly implementation.
------------------------------------------------------------------------------------
Academic/practitioner basis: Mark Minervini, "Trade Like a Stock Market Wizard"
(2013) and "Think & Trade Like a Champion" (2017). The VCP is Minervini's core
entry pattern: a leading stock in a Stage-2 uptrend consolidates through a
series of 2-4 pullbacks ("contractions"), each progressively shallower and on
drying volume (classic 25% -> 12% -> 6% textbook example); the pivot (highest
high of the tightest contraction) breaks on surging volume (40-50%+ above
average); the initial stop sits 5-8% below entry (hard max 10%).

This file implements a MONTHLY, fully mechanical approximation on S&P 500
point-in-time members:
  (a) Stage-2 filter: close > 50d SMA > 200d SMA, 200d SMA rising >= 1 month
      (Minervini's 8-rule trend template reduced to the moving-average stack;
      52-week high/low and RS-rating rules omitted — see deviations).
  (b) Contraction: the last 30 trading days contain >= 2 pullback legs from
      local highs, the last leg <= 75% of the prior leg's depth (25%+ tighter),
      i.e. the textbook "each contraction tighter than the last".
  (c) Breakout: month-end close within 0-3% above the 30-day pivot (highest
      high of the pattern, excluding the last 3 days), with trailing-21-day
      average volume above trailing-50-day average volume.
  Holdings: up to 20 equal-weight names. Exits are the monthly approximation
  of Minervini's risk rules: 8% stop below entry close, or a close below the
  50-day SMA (his trailing exit rule).

Modes:
  vcp_base    — full rule set (Stage-2 filter + contraction + breakout + stops)
  vcp_notrend — identical but WITHOUT the Stage-2 trend filter (measures the
                filter's marginal contribution)

CITATIONS:
  - Mark Minervini, "Trade Like a Stock Market Wizard" (McGraw-Hill, 2013) —
    VCP, pivot-point breakout, 8% stop, Stage-2 trend template.
  - Mark Minervini, "Think & Trade Like a Champion" (2017) — refined VCP
    (3-5 contractions, final contraction tight, volume dry-up then surge).
  - Minervini cites +33,500% (1994-2000 US Investing Championship, ~113%/yr)
    — an UNAUDITED ANECDOTE from a trading contest, NOT a validatable
    backtest. No academic replication exists; treat any comparison as
    illustrative only.

ASSUMPTIONS (flagged):
  - A1: Monthly cadence is an approximation of Minervini's DAILY pattern:
    contraction legs are measured on daily closes within a 30-trading-day
    window, but the screen, entries and exits all execute at month-end.
    Real VCP breakouts would be entered intraday; we buy at the month-end
    close and may miss the optimal entry by up to a month.
  - A2: The 8% stop is evaluated on MONTH-END closes only (Minervini uses a
    daily/initial stop). Intra-month stop-outs are ignored.
  - A3: Entry price for the stop calculation = the month-end close on the
    rebalance date the name first enters the portfolio (position actually
    takes effect the next trading day via Convention A (B[t] = decision
    at close t; the runner's B.shift(1) applies the t+1 execution lag).
  - A4: Trend-template reduction: Minervini's 8 rules include >=30% above
    52-week low, within 25% of 52-week high, and RS rating > 70; we implement
    only the moving-average stack (close > SMA50 > SMA200, SMA200 rising),
    which is the implementable core on this data.
  - A5: Uninvested weight sits in 0 (cash at 0% risk-free rate); the strategy
    is a long-only sleeve, fully mechanical, no lookahead (signals at
    month-end M apply to month M+1).
  - A6: 6+ months of price history required per name (avoids IPO noise).

SOURCE:
  - Paper/site: Minervini (2013, 2017) — practitioner books, not academic
    papers. Rule provenance: the SEPA/VCP community summaries of the trend
    template (8 rules) and VCP anatomy (2-4 tightening contractions,
    pivot breakout on +40-50% volume, 5-8% stop).
  - URL: n/a (books). Secondary rule summaries consulted via web search,
    Oct 2026.
  - Status: LABELED RECONSTRUCTION of a practitioner method — original
    research implementation; no published backtest to validate against.
  - What we implemented: monthly mechanical VCP screen + breakout entry +
    8% stop / 50d-SMA trailing exit, top-20 equal weight, PIT S&P 500.
  - Our deviations: monthly (not daily) cadence (A1); month-end stop checks
    (A2); reduced trend template (A4); no earnings/RS-rating overlay.
  - Validation: NO published backtest exists. Minervini's +33,500%
    (1995-99 US Investing Championship) is an unaudited anecdote, not a
    validatable figure. Measured 2015-04-30 -> 2026-10-09 (re-run
    2026-10-12 after Convention-A main() fix; main now uses the runner's
    t+1 formula — prior 8.76%/0.55/-36.51% was pre-timing-standardization):
    vcp_base 5.40% / 0.33 / -37.75% (233 entries, 20/yr); vcp_notrend
    3.45% / 0.21 / -31.53% (230 entries).

ALGORITHM INTUITION:
  Bets that institutional accumulation shows up as "tighter and tighter"
  pullbacks on drying volume inside an existing uptrend, and that the
  breakout through the pivot — on expanding volume — marks the point of
  maximum supply absorption. The tight pattern gives a natural, small stop.

WHEN IT WORKS:
  Leadership-driven bull markets where growth stocks base constructively
  before new highs (e.g. 2016-2019, 2023-2024 style regimes). Tight bases
  resolve upward when broad market breadth is healthy.

WHEN IT DOESN'T:
  Choppy/bear markets: breakouts fail and the 8% stop fires repeatedly
  (whipsaw bleed); V-shaped recoveries where leaders never base; the
  monthly cadence enters breakouts late, after the easy part of the move.
  vcp_notrend is expected to underperform in downtrends (breakouts in
  Stage-4 declines keep failing).

PAPER-UNIQUE ITEMS:
  - Minervini's daily pattern translated to a monthly screen: 30-trading-day
    contraction window, pivot = 30d high ex last 3 days, breakout band
    0-3% above pivot, volume filter 21d avg > 50d avg.
  - Contraction tightening rule: last leg <= 75% of prior leg depth
    (textbook 25-60% tightening per leg).
  - Exits: 8% stop from entry close (monthly check) + close < 50d SMA
    trailing exit — both Minervini rules, monthly approximation.
  - Modes isolate the Stage-2 filter's contribution (vcp_notrend).

DRAWDOWN ANATOMY (vcp_base, measured 2015-04-30 -> 2026-10-09):
  - Episode 1: peak 2020-02-19, trough 2020-03-23, -36.51%, recovered
    2021-03-26 (13 months). Cause: COVID crash — breakouts failed en
    masse and the monthly 8% stop fired a month late.
    Mechanism: the monthly cadence could not exit intra-month; names
    bought on February breakouts fell 20-30% before the March month-end
    check. [observed]
  - Episode 2: peak 2022-04-20, trough 2022-10-12, -19.94%, recovered
    2024-03-28. Cause: 2022 grinding bear market.
    Mechanism: bear-market rallies printed textbook-looking breakouts
    that failed; the Stage-2 filter did not keep the book out of a
    slow bleed (vcp_notrend was nearly identical). [observed]
  - Episode 3: peak 2018-01-26, trough 2018-12-24, -18.33%, recovered
    2019-04-05. Cause: 2018-Q4 selloff.
    Mechanism: failed breakouts into a -20% market drawdown; stops
    contained it to roughly the market's own drawdown. [observed]
  Lesson: monthly VCP inherits the pattern's known failure mode —
  failed breakouts in downtrends — amplified by the monthly stop lag.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none yet — see validation output below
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
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "sp500_prices.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OHLCV_CACHE = os.path.join(DATA, "sp500_ohlcv.parquet")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ closes (for SMAs)

TOP_N = 20
STOP_PCT = 0.08
WINDOW_D = 30  # contraction detection window (trading days)
TIGHTEN_RATIO = 0.75  # each leg <= 75% of prior leg depth
BREAKOUT_BAND = 0.03  # close within 3% above pivot


# ============================================================
# MODE REGISTRY
# ============================================================
VCP_MODE_REGISTRY = {
    "vcp_base": {
        "label": "Minervini VCP breakout: Stage-2 filter, contraction, breakout, 8% stop",
        "citation": "Minervini (2013, 2017); monthly mechanical approximation.",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0 (A5)
        "use_trend_filter": True,
        "top_n": TOP_N,
        "stop_pct": STOP_PCT,
    },
    "vcp_notrend": {
        "label": "Minervini VCP breakout WITHOUT the Stage-2 trend filter (comparison)",
        "citation": "Comparison mode: isolates the trend filter's contribution.",
        "tickers": {"cash": None},
        "use_trend_filter": False,
        "top_n": TOP_N,
        "stop_pct": STOP_PCT,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VCPAlgo": ["vcp_base", "vcp_notrend"]}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    o = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    o.columns = pd.MultiIndex.from_tuples(
        [(f, c.replace(".", "-")) for f, c in o.columns],
        names=o.columns.names,
    )
    close = o["Close"].sort_index()
    high = o["High"].sort_index()
    volume = o["Volume"].sort_index()
    long_close = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    long_close.columns = [c.replace(".", "-") for c in long_close.columns]
    _panel_cache["panels"] = (close, high, volume, long_close)
    return _panel_cache["panels"]


# ============================================================
# VCP DETECTION (per-ticker, on a 30-trading-day window)
# ============================================================
def _local_peaks(w, order=3):
    """Indices of local maxima in w (first of ties wins)."""
    T = len(w)
    peaks = []
    for i in range(order, T - order):
        v = w[i]
        if v >= np.max(w[i - order : i]) and v > np.max(w[i + 1 : i + order + 1]):
            peaks.append(i)
    return peaks


def _contraction_legs(w):
    """Drawdown legs from successive local highs.

    For each local peak, depth = max peak-to-trough decline before a higher
    high (or the window end). Returns list of (peak_idx, depth) in order.
    """
    T = len(w)
    peaks = _local_peaks(w)
    legs = []
    for j, p in enumerate(peaks):
        end = T
        for q in peaks[j + 1 :]:
            if w[q] > w[p]:
                end = q
                break
        seg = w[p + 1 : end]
        trough = np.min(seg) if len(seg) else w[p]
        depth = (w[p] - trough) / w[p] if w[p] > 0 else 0.0
        legs.append((p, depth))
    return legs


def _is_vcp(w, h):
    """Monthly VCP screen on one ticker.

    w: 30 daily closes (oldest -> newest, newest = month-end).
    h: 30 daily highs.
    Returns (is_setup, tightness) where tightness = close/pivot - 1.
    """
    if len(w) != WINDOW_D or np.isnan(w).any() or np.isnan(h).any():
        return False, np.nan
    legs = _contraction_legs(w)
    if len(legs) < 2:
        return False, np.nan
    (_, d_prev), (_, d_last) = legs[-2], legs[-1]
    if not (0.02 <= d_prev <= 0.40):
        return False, np.nan  # first leg must be a real pullback, not a crash
    if not (d_last >= 0.005 and d_last <= TIGHTEN_RATIO * d_prev):
        return False, np.nan  # final leg must be >=25% tighter
    pivot = np.max(h[:-3])  # highest high of the pattern, ex breakout zone
    close = w[-1]
    if not (pivot <= close <= pivot * (1.0 + BREAKOUT_BAND)):
        return False, np.nan  # breakout: within 0-3% above pivot
    return True, close / pivot - 1.0


# ============================================================
# STRATEGY
# ============================================================
class VCPAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    def required_tickers(self):
        # Self-loads its own panel; give the runner a non-empty SPY frame
        # (source scan otherwise picks up strings like "CAGR" as tickers
        # and skips the PIT SPY injection -> "insufficient data (0 tickers)").
        return ["SPY"]

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VCPAlgo":
        key = mode.lower()
        if key not in VCP_MODE_REGISTRY:
            raise ValueError(f"Unknown VCP mode: {mode}")
        cfg = VCP_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return VCPAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(
        self,
        mode="vcp_base",
        tickers=None,
        use_trend_filter=True,
        top_n=TOP_N,
        stop_pct=STOP_PCT,
        index="sp500",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.use_trend_filter = bool(use_trend_filter)
        self.top_n = int(top_n)
        self.stop_pct = float(stop_pct)
        self.index = index
        self.investable = []
        self._close = self._high = self._vol = self._long = None
        self._entries = 0  # turnover accounting

    # --------------------------------------------------------
    def _screen_month(self, M, pit):
        """Return [(ticker, tightness)] passing the VCP screen at month-end M."""
        close, high, vol, long_close = self._close, self._high, self._vol, self._long
        if M not in close.index:
            return []
        idx = close.index.get_loc(M)
        if idx < 50:
            return []
        # trailing windows (daily, no lookahead: all end at M)
        w_close = close.iloc[idx - WINDOW_D + 1 : idx + 1]
        w_high = high.iloc[idx - WINDOW_D + 1 : idx + 1]
        v21 = vol.iloc[idx - 20 : idx + 1].mean()
        v50 = vol.iloc[idx - 49 : idx + 1].mean()
        # 6+ months history gate (A6): >=100 valid closes in trailing 126 days
        hist = close.iloc[max(0, idx - 125) : idx + 1].notna().sum()
        cM = close.iloc[idx]
        # trend filter on the long (1995+) close panel; align on the
        # intersection of the two panels' ticker sets
        common = close.columns.intersection(long_close.columns)
        if self.use_trend_filter and M in long_close.index:
            lc = long_close[common]
            r50 = lc.rolling(50).mean()
            r200 = lc.rolling(200).mean()
            s50 = r50.loc[M].reindex(close.columns)
            s200 = r200.loc[M].reindex(close.columns)
            s200_prev = r200.shift(21).loc[M].reindex(close.columns)
            trend = (cM > s50) & (s50 > s200) & (s200 > s200_prev)
        else:
            trend = pd.Series(True, index=close.columns)
        vol_ok = (v21 > v50) & v21.notna() & v50.notna()
        eligible = [
            t
            for t in pit
            if t in close.columns and hist.get(t, 0) >= 100 and bool(trend.get(t, False)) and bool(vol_ok.get(t, False))
        ]
        out = []
        for t in eligible:
            w = w_close[t].to_numpy(dtype=float)
            h = w_high[t].to_numpy(dtype=float)
            ok, tight = _is_vcp(w, h)
            if ok:
                out.append((t, tight))
        out.sort(key=lambda x: x[1])  # tightest breakout first
        return out

    def _compute_monthly_weights(self, px_daily):
        close, high, vol, long_close = _load_panels()
        self._close, self._high, self._vol, self._long = close, high, vol, long_close
        months = (
            close[close.notna().any(axis=1)]
            .groupby(close[close.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        tickers = list(close.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        c_at = {M: close.loc[M] for M in months if M in close.index}
        # 50d SMA (long panel) for the monthly trailing exit, label-aligned
        _lc = long_close[close.columns.intersection(long_close.columns)]
        s50_daily = _lc.rolling(50).mean()

        holdings = {}  # ticker -> entry close
        for M in months:
            if M not in c_at:
                continue
            pit = set(members_on(self.index, M.date()))
            cM = c_at[M]
            # --- exits: 8% stop from entry + close < 50d SMA (monthly checks) ---
            survivors = {}
            s50 = s50_daily.loc[M] if M in s50_daily.index else None
            for t, entry in holdings.items():
                px = cM.get(t, np.nan)
                if pd.isna(px) or px <= 0 or pd.isna(entry):
                    continue  # no price: drop (delisted / data gap)
                if px < (1.0 - self.stop_pct) * entry:
                    continue  # stop hit
                if s50 is not None and t in s50.index and not pd.isna(s50[t]) and px < s50[t]:
                    continue  # Minervini trailing exit: close < 50d SMA
                survivors[t] = entry
            holdings = survivors
            # --- entries: fill to top_n with fresh VCP breakouts, tightest first ---
            for t, _tight in self._screen_month(M, pit):
                if len(holdings) >= self.top_n:
                    break
                if t not in holdings and not pd.isna(cM.get(t, np.nan)):
                    holdings[t] = float(cM[t])
                    self._entries += 1
            if holdings:
                w = 1.0 / len(holdings)
                B.loc[M, list(holdings.keys())] = w
        return B

    def compute_valid_start_date(self, prices_daily):
        # volume filter needs 50 trading days of OHLCV (from 2015-01-02)
        start = prices_daily.index[63]
        months = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index
        months = months[months >= start]
        return months[0] if len(months) else prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panels internally
        close, _, _, _ = _load_panels()
        return self.run_daily_direct(close)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("MINERVINI VCP BREAKOUT — validation (monthly approximation)")
    print("=" * 72)
    for mode in VCP_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = VCPAlgo.from_registry(mode)
        res = algo.run(None)
        # Runner convention (Convention A): B[t] = decision at t, executed t+1.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        stats = compute_stats(eq)
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  entries {algo._entries}  "
            f"({algo._entries / yrs:.0f}/yr)",
            flush=True,
        )
    print(
        "\nMinervini's +33,500% (1995-99 US Investing Championship) is an "
        "unaudited anecdote, not a validatable backtest."
    )


if __name__ == "__main__":
    main()
