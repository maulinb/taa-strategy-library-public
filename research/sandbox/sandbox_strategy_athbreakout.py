#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Zarattini, Pagani & Wilcox (2025), "Does Trend-Following Still Work on
    Stocks?", SSRN abstract_id=5084316. First version Nov 26, 2024; this
    version Jan 17, 2025. PDF saved at
    docs/literature/zarattini_trend_following_stocks_2025/paper-page.pdf
    (+ source.md with URL, capture date 2026-10-19, and claim list).
    Extends Wilcox & Crittenden (2005).
  - Status: LABELED RECONSTRUCTION. Entry/exit/sizing/cost rules are
    paper-faithful; the Turnover Control thresholds are PROPRIETARY
    (paper footnote 11: "please contact us via email") so our TC parameters
    are documented reconstruction choices, not the paper's values.
  - What we implemented (paper rule):
    Universe: liquid US stocks (paper: Russell 3000 members). Filters at
      close t: unadjusted close > $10; 42-day avg dollar volume > $1M
      CPI-adjusted back in time ($80k in 1951, $300k in 1980, $600k in 2005).
      Filters gate ENTRIES only; held stocks are kept until stopped out.
    Entry: close_t >= all-time-high adjusted close (in history) and not held
      -> buy at open t+1.
    Exit: trailing stop Stop_t = ATH_t * (1 - 10*ATR42_t/Close_t), ratcheted
      UP only (never lowered); close_t < stop -> sell at open t+1.
    Sizing (computed at close t, traded at open t+1):
      w~_t,i = (30% / sigma42_t,i) * (1 / max(200, N_t)),
      N_t = holdings after today's signal update; if sum(w~) > 2, scale all
      by 2/sum(w~) (200% leverage cap, US brokerage limit).
    Costs (net modes): IBKR $0.0035/share, $0.35 minimum per ticket (sells:
      doubled + SEC fee); I-Star slippage 708*(Q/ADV30)^0.55*(sig30)^0.71 bps;
      interest: French daily RF on cash, 2xRF (min +100bp ann.) on borrowing.
    Turnover Control (paper framework, our thresholds): (1) skip rebalance
      adjustments < 25bp of NAV; (2) split orders > 2% of 30-day ADV over up
      to 3 days; (3) skip rebalances whose est. commission > 1% of notional.
      Entries and stop-exits are never skipped.
  - Our deviations:
    (a) D1 universe: S&P 500 + S&P 600 PIT membership (1,571 tickers, repo
        data/membership/*.csv) instead of Russell 3000 (no PIT Russell
        history available). Mid-caps underrepresented.
    (b) D2 window: repo panels start 2015-01-02 (sp500) / 2019-01-02 (sp600);
        backtest ~2015-03 -> 2026-10 vs paper's 1991-2024. The 1990s/2000s
        episodes are OUTSIDE our window - validate PATTERN, not levels.
    (c) D3 closes are split-adjusted but NOT dividend-adjusted (paper uses
        split+dividend adjusted closes for the ATH). Our ATH reference drifts
        ~1.5-2%/yr below the paper's total-return ATH; entries trigger
        slightly later after dividend-heavy run-ups.
    (d) D4 TC thresholds are ours (paper's proprietary): 25bp skip band,
        2%-of-ADV / 3-day split, 1% commission guard.
    (e) D5 fractional shares allowed in net mode (paper: no fractional
        shares); AUM compounds instead of resetting each January.
    (f) D6 "42-day ATR" implemented as the simple 42-day mean of daily true
        ranges (paper does not specify Wilder vs simple).
    (g) D7 cash earns French RF / borrowing pays 2xRF(min +100bp) - included,
        matching paper section 4.7; dividends are NOT in the panel
        (price-only), so our gross runs ~1.5-2pp/yr below paper character.
  - Validation targets (PATTERN, not exact - different universe/period):
    paper theoretical 1991-2024: 15.02% CAGR / 0.85 Sharpe / -31.75% MaxDD /
    6.19% alpha / 0.66 beta; skew: avg +0.50R/trade, win 1.90R, loss -0.70R,
    43.9% win rate, <7% of trades drive all profit; net $1M AUM: 9.01% CAGR
    without TC -> 13.40% with TC (commission drag collapses).

ALGORITHM INTUITION:
  An all-time-high breakout is the least ambiguous uptrend definition: a
  stock at its ATH is, by any standard, trending up. The 10xATR42 trailing
  stop is deliberately wide so winners are ridden for years (paper's avg
  winning trade: 370 days) while losers are cut at a volatility-scaled
  distance. Volatility targeting (30% / sigma) equalizes each holding's risk
  contribution; the max(200, N) denominator stops the book concentrating
  when few stocks qualify (bear markets). The return distribution does the
  work: ~44% win rate with a fat right tail (<7% of trades = all profit).
  Turnover Control exists because daily rebalancing of a 200-1500 stock book
  generates hundreds of tiny tickets whose minimum commissions destroy small
  accounts ($100k: 2.45% -> 12.97% CAGR with TC).

WHEN IT WORKS:
  Dispersed, trending bull markets with broad ATH participation (paper's
  2024: >15% annual alpha as mega-cap concentration left laggards behind;
  2013: +56.1%; 2003: +45.9%). Sustained multi-year trends where the wide
  stop keeps the book in long winners.

WHEN IT DOESN'T:
  V-shaped recoveries: after crashes the book is stopped into cash and
  misses the rebound (2009: +2.3% vs market +28.3%; 2020: -0.1% vs +24.1%
  [observed by source]). Sharp momentum crashes where overnight gaps blow
  through stops (8% of trades lose more than 1R). Choppy years with no
  follow-through (2011: +0.1%; 2018: -9.1%).

PAPER-UNIQUE ITEMS:
  - ATH-breakout ENTRY on individual stocks (not cross-sectional momentum
    rank): close >= highest adjusted close in history -> buy next open.
  - The 10x 42-day-ATR trailing stop, ratcheted upward only, keyed to the
    running ATH (not entry price).
  - Position sizing (30%/sigma42)/max(200,N) with a hard 200% leverage cap
    via proportional scale-down.
  - The Turnover Control framework: sub-threshold rebalance skipping +
    multi-day splitting of large orders + commission-vs-notional guard.
  - R-multiple trade accounting (PnL / initial risk) as the validation
    lens: <7%-of-trades skew is the paper's headline statistic.

DRAWDOWN ANATOMY:
  - Episode: 2008, -23.6% year (-31.75% MaxDD) [observed by source].
    Trend book stayed in ATH names into the crisis; wide stops gave back
    trend gains. Still beat the market (-36.6%) via cash build as stops
    tripped. Lesson: the stop system cuts beta (0.66) but not fast-crash
    drawdown.
  - Episode: Mar 2020, -13.3% month, flat year -0.1% vs market +24.1%
    [observed by source]. Stops tripped in the crash; the V-recovery
    happened with the book in cash. Lesson: the strategy's worst relative
    regime is the sharp rebound, not the crash itself.
  - Episode: 2022, -17.0% (-8.1% Jan) [observed by source]. Bear market
    with repeated failed breakouts; replacement trades also stopped out
    (compounding realized losses - paper section 4.6 mechanism 1).
  - Lesson: drawdowns come from whipsaw replacement and post-crash cash,
    not from single-stock blowups (vol sizing + wide stops contain those).

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_athbreakout.py
    (this file). NOT in the runner/CI/dashboard. Do NOT promote without
    Maulin's review; do NOT touch paper_algorithm_map.csv.
  - Data: data/sp500_ohlcv.parquet (2015-01-02->2026-10-09, 786 tickers) +
    data/sp600_ohlcv.parquet (2019-01-02->2026-10-09, 886 tickers) +
    data/membership/{sp500,sp600}.csv (PIT) + data/french_rf_daily.parquet
    + data/spy_daily.parquet (trading calendar). Caches linked via
    data/ensure_cache.py registry.
  - Paper numbers: theoretical 15.02%/0.85/-31.75%, alpha 6.19%, beta 0.66
    (1991-2024); skew <7% of trades = all profit; net $1M 9.01% -> 13.40%.
  - Our validation (run_validation(), 2015-03-05->2026-10-09, 1,571 PIT
    tickers, 3,142 completed trades, price-only):
      gross (no costs): 6.23% CAGR / 0.47 Sharpe / -28.32% MaxDD /
        beta 0.67 / alpha -1.31%
      athbreakout_base (TC, net $1M): 5.40% / 0.40 / -28.48% /
        beta 0.69 / alpha -2.28%; cost drag 0.08%/yr (12,374 tickets)
      athbreakout_notc (no TC, net $1M): 2.50% / 0.24 / -31.73% /
        beta 0.67 / alpha -4.78%; cost drag 2.90%/yr (702,921 tickets)
      skew (gross trades): avg +0.09R, win 36.6%, avg win +1.33R,
        avg loss -0.62R, avg win duration 337 days, P(R>1)=16.1%,
        P(R<-1)=7.1%, top 1.18% of trades = 100% of profit (<7% VALIDATED),
        beta 0.67 ~= paper 0.66 (VALIDATED).
      VERDICT: PATTERN-VALIDATED labeled reconstruction. Mechanisms
      replicate (extreme positive skew, TC collapses commission drag
      2.90pp->0.08pp/yr, beta ~0.67, wide-stop long winners incl. genuine
      multi-baggers: CRS +19.3R, COOP +14.3R, MSTR +11.7R). LEVELS trail
      the paper (6.2% vs 15.0% gross; alpha negative vs +6.19%) - explained
      by D1/D2/D3/D7 (S&P 500+600 not Russell 3000, 2015-2026 mega-cap
      bull not 1991-2024, price-only ATH, no dividends ~1.5-2pp/yr).
      Not an exact replication; do not quote 15.02% for this build.
  - Paper map row: added only if/when promoted to strategy_athbreakout.py.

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
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache
from result import AlgoResult  # noqa: F401

ensure_cache("sp500_ohlcv.parquet")
ensure_cache("sp600_ohlcv.parquet")
ensure_cache("french_rf_daily.parquet")
ensure_cache("spy_daily.parquet")

# ============================================================
# Paper parameters (single place to update rules)
# ============================================================
PRICE_MIN = 10.0  # unadjusted close must exceed $10
DV_LOOKBACK = 42  # average-dollar-volume window (trading days)
DV_MIN_USD = 1_000_000.0  # CPI-adjusted to base year below
ATR_LEN = 42  # trailing-stop ATR window
ATR_MULT = 10.0  # stop distance in ATRs
MAX_STOP_DIST = 0.95  # clamp: stop never below 5% of price
VOL_LEN = 42  # sizing-vol window
VOL_TARGET = 0.30  # 30% annualized vol target
MIN_DENOM = 200  # max(200, N) in sizing denominator
MAX_LEVERAGE = 2.0  # 200% leverage cap
WARMUP = 42  # indicator warmup (trading days)
SQRT252 = np.sqrt(252.0)

# Transaction-cost model (paper section 4.7)
COMM_PER_SHARE = 0.0035  # IBKR tier pricing
COMM_MIN = 0.35  # minimum per ticket
COMM_SELL_MULT = 2.0  # sells: commission doubled + SEC fee
SEC_FEE_PER_M = 8.0  # $ per $1M notional on sells
ISTAR_A1, ISTAR_A2, ISTAR_A3 = 708.0, 0.55, 0.71  # I-Star MI params
ISTAR_CAP_BPS = 500.0
ADV_LEN = 30  # ADV window for slippage model
SIG_LEN = 30  # volatility window for slippage model

# Turnover Control (OUR reconstruction thresholds - paper's are proprietary)
TC_REBAL_SKIP_ABS = 0.0025  # skip rebalance if |dW| < 25bp of NAV
TC_COMM_FRAC_MAX = 0.01  # skip rebalance if est commission > 1% notional
TC_ADV_FRAC = 0.02  # split orders larger than 2% of 30-day ADV
TC_MAX_SPLIT_DAYS = 3  # max slices for a large order

# CPI-U annual averages (FRED CPIAUCSL), approximate; 2025/2026 estimated.
CPI_U = {
    2015: 237.0,
    2016: 240.0,
    2017: 245.1,
    2018: 251.1,
    2019: 255.7,
    2020: 258.8,
    2021: 271.0,
    2022: 292.7,
    2023: 304.7,
    2024: 314.2,
    2025: 321.0,
    2026: 327.0,
}
CPI_BASE = CPI_U[2024]

KIND_NONE, KIND_EXIT, KIND_ENTER, KIND_REBAL = 0, 1, 2, 3


# ============================================================
# Data loading (declare-then-use; caches linked via ensure_cache)
# ============================================================
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "sp600_ohlcv.parquet", "french_rf_daily.parquet", "spy_daily.parquet"],
    "csv": ["membership/sp500.csv", "membership/sp600.csv"],
}


def _trading_calendar() -> pd.DatetimeIndex:
    """Market-open dates from raw SPY (holidays are absent, not ffilled).

    The OHLCV panels contain rows for some market holidays (e.g. Labor Day
    2026-09-07) with NaN/flat bars; trading on those rows marks positions
    at $0 and corrupts the equity curve. Intersecting with SPY's raw
    date index keeps true trading days only.
    """
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "spy_daily.parquet"))
    idx = pd.DatetimeIndex(pd.to_datetime(df.index))
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx


def _load_universe() -> pd.DataFrame:
    """Combined S&P 500 + S&P 600 OHLCV panel, MultiIndex (field, ticker).

    Overlapping tickers resolve to the sp500 panel (longer history).
    """
    a = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    b = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp600_ohlcv.parquet"))
    frames = {}
    for f in ("Open", "High", "Low", "Close", "Volume"):
        fa, fb = a[f], b[f]
        overlap = fa.columns.intersection(fb.columns)
        m = pd.concat([fa, fb.drop(columns=overlap)], axis=1)
        m = m.loc[:, ~m.columns.duplicated(keep="first")]
        frames[f] = m.sort_index()
    px = pd.concat(frames, axis=1).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    cal = _trading_calendar()
    px = px.loc[px.index.intersection(cal)].sort_index()
    return px


def _load_membership(tickers, idx) -> np.ndarray:
    """Point-in-time membership matrix (T x N bool) for sp500+sp600."""
    m = pd.concat(
        [
            pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv")),
            pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp600.csv")),
        ],
        ignore_index=True,
    )
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    tset = set(tickers)
    pos = {t: i for i, t in enumerate(tickers)}
    mem = np.zeros((len(idx), len(tickers)), dtype=bool)
    lo, hi = idx[0], idx[-1]
    for r in m.itertuples():
        if r.ticker not in tset or pd.isna(r.date_added):
            continue
        s = max(r.date_added, lo)
        e = r.date_removed if pd.notna(r.date_removed) else hi
        e = min(e, hi)
        if e < s:
            continue
        i0 = idx.searchsorted(s)
        i1 = idx.searchsorted(e, side="right")
        mem[i0:i1, pos[r.ticker]] = True
    return mem


def _load_rf(idx) -> np.ndarray:
    """French daily risk-free rate as a decimal, aligned to idx."""
    rf = pd.read_parquet(os.path.join(REPO_ROOT, "data", "french_rf_daily.parquet"))["RF"] / 100.0
    return rf.reindex(idx).ffill().fillna(0.0).values


# ============================================================
# Simulation engine: daily signals at close, execution at next open
# ============================================================


@dataclass
class SimOut:
    dates: pd.DatetimeIndex
    equity: pd.Series  # close-marked (benchmark-consistent)
    equity_open: pd.Series  # open-marked (execution-consistent)
    weights: pd.DataFrame  # executed weights at each open
    X: pd.DataFrame  # open-to-open price relatives
    trades: pd.DataFrame  # completed (signal-exit) trades with R multiples
    diagnostics: dict = field(default_factory=dict)


def _features(px: pd.DataFrame):
    """Rolling features as numpy arrays (T x N)."""
    close = px["Close"]
    high = px["High"]
    low = px["Low"]
    op = px["Open"]
    vol = px["Volume"]
    idx = px.index
    tickers = close.columns.tolist()
    dv = close * vol
    dv42 = dv.rolling(DV_LOOKBACK, min_periods=DV_LOOKBACK).mean().values
    prev_c = close.shift(1)
    tr = np.maximum.reduce(
        [(high - low).values, np.abs(high.values - prev_c.values), np.abs(low.values - prev_c.values)]
    )
    atr = pd.DataFrame(tr, index=idx, columns=tickers).rolling(ATR_LEN, min_periods=ATR_LEN).mean().values
    lr = np.log(close / close.shift(1))
    vol42 = lr.rolling(VOL_LEN, min_periods=VOL_LEN).std().values * SQRT252
    adv30 = vol.rolling(ADV_LEN, min_periods=ADV_LEN).mean().values
    sig30 = lr.rolling(SIG_LEN, min_periods=SIG_LEN).std().values
    return (idx, tickers, op.values, close.values, vol42, dv42, atr, adv30, sig30)


def _simulate(
    turnover_control: bool = True, costs_on: bool = True, aum: float = 1_000_000.0, interest_on: bool = True
) -> SimOut:
    px = _load_universe()
    idx, tickers, O, C, vol42, dv42, atr, adv30, sig30 = _features(px)
    T, N = C.shape
    mem = _load_membership(tickers, idx)
    rf = _load_rf(idx)
    yrs = idx.year.values
    thresh = np.array([DV_MIN_USD * CPI_U.get(int(y), CPI_U[2026]) / CPI_BASE for y in yrs])

    held = np.zeros(N, dtype=bool)
    stop = np.full(N, np.nan)
    ath = np.full(N, -np.inf)
    seen = np.zeros(N, dtype=bool)
    entry_day = np.full(N, -1, dtype=np.int64)
    entry_px = np.full(N, np.nan)  # VWAP of entry fills
    init_stop = np.full(N, np.nan)
    e_cost = np.zeros(N)  # entry-fill cost accumulator
    e_sh = np.zeros(N)  # entry-fill share accumulator
    shares = np.zeros(N)
    cash = float(aum)

    pending = []  # split-order slices: dict(j, kind, dshares, left)
    trades = []
    comm_paid = 0.0
    slip_paid = 0.0
    n_tickets = 0

    eq_dates, eq_vals, w_rows = [], [], []
    eqc_vals = []  # close-marked equity (benchmark-consistent)
    order_kind = np.zeros(N, dtype=np.int8)
    order_w = np.zeros(N)

    def finalize_entry(j):
        """Set entry VWAP from accumulated fills; un-hold if never filled."""
        if e_sh[j] > 0:
            entry_px[j] = e_cost[j] / e_sh[j]
        else:
            held[j] = False
            entry_day[j] = -1
            init_stop[j] = np.nan
        e_cost[j] = 0.0
        e_sh[j] = 0.0

    def cancel_pending(j):
        """Drop pending slices for j (used on stop-exits)."""
        nonlocal_pending = [p for p in pending if p["j"] != j]
        dropped_enter = any(p["j"] == j and p["kind"] == KIND_ENTER for p in pending)
        pending[:] = nonlocal_pending
        if dropped_enter:
            finalize_entry(j)

    def exec_slice(j, dshares, t, kind):
        """Execute one slice at open t. Returns executed signed shares."""
        nonlocal cash, comm_paid, slip_paid, n_tickets
        o = O[t, j]
        if not np.isfinite(o) or o <= 0 or dshares == 0:
            return 0.0
        q = abs(dshares)
        bps, comm, sec = 0.0, 0.0, 0.0
        if costs_on:
            adv = adv30[t, j]
            sg = sig30[t, j]
            if np.isfinite(adv) and adv > 0 and np.isfinite(sg) and sg > 0:
                bps = ISTAR_A1 * (q / adv) ** ISTAR_A2 * sg**ISTAR_A3
                bps = min(bps, ISTAR_CAP_BPS)
            comm = max(COMM_MIN, COMM_PER_SHARE * q)
            if dshares < 0:
                comm *= COMM_SELL_MULT
                sec = SEC_FEE_PER_M * (q * o) / 1e6
        px_exec = o * (1.0 + np.sign(dshares) * bps / 1e4)
        cash -= dshares * px_exec + comm + sec
        shares[j] += dshares
        comm_paid += comm + sec
        slip_paid += q * o * bps / 1e4
        n_tickets += 1
        if kind == KIND_ENTER:
            e_cost[j] += q * px_exec
            e_sh[j] += q
        elif kind == KIND_EXIT:
            # exits run in a single slice: finalize the trade now
            if np.isfinite(entry_px[j]) and (entry_px[j] - init_stop[j]) > 0:
                rmult = (px_exec - entry_px[j]) / (entry_px[j] - init_stop[j])
                trades.append(
                    {
                        "ticker": tickers[j],
                        "entry_day": idx[entry_day[j]].date().isoformat() if entry_day[j] >= 0 else None,
                        "exit_day": idx[t].date().isoformat(),
                        "duration_days": int(t - entry_day[j]) if entry_day[j] >= 0 else None,
                        "entry_px": float(entry_px[j]),
                        "exit_px": float(px_exec),
                        "init_stop": float(init_stop[j]),
                        "R": float(rmult),
                    }
                )
            entry_px[j] = np.nan
            init_stop[j] = np.nan
            entry_day[j] = -1
        return dshares

    for t in range(WARMUP, T):
        o = O[t]
        # --- 1. overnight interest on cash ---
        if interest_on and t > WARMUP:
            r = rf[t - 1]
            if cash >= 0:
                cash *= 1 + r
            else:  # leveraged: borrowing cost grows the negative balance
                cash *= 1 + max(2 * r, r + 0.01 / 252)
        o_num = np.nan_to_num(o, nan=0.0)

        # --- 2a. pending split slices (oldest first) ---
        keep = []
        for p in pending:
            j = p["j"]
            ex = exec_slice(j, p["dshares"], t, p["kind"])
            if ex == 0.0:
                if t < T - 1:  # NaN open: retry tomorrow
                    keep.append(p)
                elif p["kind"] == KIND_ENTER:
                    finalize_entry(j)
                continue
            if p["kind"] == KIND_EXIT:
                held[j] = False
            p["left"] -= 1
            if p["left"] > 0:
                keep.append(p)
            elif p["kind"] == KIND_ENTER:
                finalize_entry(j)
        pending = keep
        E_mid = float(shares @ o_num + cash)

        # --- 2b. new orders decided at close t-1 ---
        if t > WARMUP and E_mid > 0:
            # stop-exits first: full close, never split (stop discipline)
            for j in np.where(order_kind == KIND_EXIT)[0]:
                if abs(shares[j]) < 1e-9:
                    held[j] = False
                    continue
                ex = exec_slice(j, -shares[j], t, KIND_EXIT)
                if ex == 0.0:
                    pending.append({"j": int(j), "kind": KIND_EXIT, "dshares": float(-shares[j]), "left": 1})
                else:
                    held[j] = False
            cur_w = shares * o_num / E_mid
            # entries + rebalances
            er = np.where((order_kind == KIND_ENTER) | (order_kind == KIND_REBAL))[0]
            if len(er):
                tgt = order_w[er].copy()
                dw = tgt - cur_w[er]
                if turnover_control:
                    is_rebal = order_kind[er] == KIND_REBAL
                    skip = np.zeros(len(er), dtype=bool)
                    rb = np.where(is_rebal)[0]
                    if len(rb):
                        rj = er[rb]
                        skip_r = np.abs(dw[rb]) < TC_REBAL_SKIP_ABS
                        oj = np.maximum(o[rj], 1e-9)
                        dsh = dw[rb] * E_mid / oj
                        est_c = np.maximum(COMM_MIN, COMM_PER_SHARE * np.abs(dsh))
                        skip_r |= est_c > TC_COMM_FRAC_MAX * np.abs(dsh) * oj
                        skip[rb] = skip_r
                    dw[skip] = 0.0
                for k, j in enumerate(er):
                    if dw[k] == 0.0 or not np.isfinite(o[j]) or o[j] <= 0:
                        if order_kind[j] == KIND_ENTER and dw[k] == 0.0:
                            pass  # zero-size entry: finalize below
                        continue
                    dshares = dw[k] * E_mid / o[j]
                    if abs(dshares) < 1e-9:
                        continue
                    kind = int(order_kind[j])
                    # turnover control: split large orders over days
                    n_slice = 1
                    if turnover_control:
                        notional = abs(dshares) * o[j]
                        dav = adv30[t, j] * o[j]
                        if np.isfinite(dav) and dav > 0 and notional > TC_ADV_FRAC * dav:
                            n_slice = min(TC_MAX_SPLIT_DAYS, int(np.ceil(notional / (TC_ADV_FRAC * dav))))
                            n_slice = max(n_slice, 1)
                    per = dshares / n_slice
                    ex = exec_slice(j, per, t, kind)
                    if ex != 0.0 and n_slice > 1:
                        pending.append({"j": int(j), "kind": kind, "dshares": float(per), "left": n_slice - 1})
                    if kind == KIND_ENTER and n_slice == 1:
                        finalize_entry(j)
                # entries that never got a fill (zero-size / NaN open):
                # finalize only if no entry price was recorded (the trade
                # loop already finalized successful fills above; entry_px
                # is NaN until a fill is recorded).
                for j in er[order_kind[er] == KIND_ENTER]:
                    if (
                        np.isnan(entry_px[j])
                        and e_sh[j] == 0
                        and not any(p["j"] == j and p["kind"] == KIND_ENTER for p in pending)
                    ):
                        finalize_entry(j)

        # --- 3. mark equity at open (execution-consistent) ---
        E_open = float(shares @ o_num + cash)
        eq_dates.append(idx[t])
        eq_vals.append(E_open)
        w_rows.append(shares * o_num / E_open if E_open > 0 else np.zeros(N))
        if t == T - 1:
            # close-marked on the final day too (positions held, not
            # liquidated; unrealized)
            eqc_vals.append(float(shares @ np.nan_to_num(C[t], nan=0.0) + cash))
            break

        # --- 4. signals at close t (execute at open t+1) ---
        c = C[t]
        finite = np.isfinite(c) & np.isfinite(o)
        qual = mem[t] & finite & (c > PRICE_MIN) & np.isfinite(dv42[t]) & (dv42[t] > thresh[t])
        held_before = held.copy()
        entry_sig = qual & seen & (c >= ath) & ~held_before
        # ATH update AFTER the entry check (paper: vs history)
        ath = np.where(finite, np.maximum(ath, c), ath)
        seen |= finite
        # trailing-stop update (ratchet up only), then exit check
        with np.errstate(divide="ignore", invalid="ignore"):
            dist = np.where(finite, ATR_MULT * atr[t] / np.maximum(c, 1e-9), np.nan)
        dist = np.minimum(dist, MAX_STOP_DIST)
        cand = ath * (1.0 - dist)
        upd = held_before & finite & np.isfinite(cand)
        stop[upd] = np.maximum(np.where(np.isnan(stop[upd]), -np.inf, stop[upd]), cand[upd])
        exit_sig = held_before & finite & (c < stop)

        for j in np.where(exit_sig)[0]:
            cancel_pending(int(j))
        init_stop[entry_sig] = cand[entry_sig]
        entry_day[entry_sig] = t
        entry_px[entry_sig] = np.nan  # (re-)entry: price set at fill time
        e_cost[entry_sig] = 0.0
        e_sh[entry_sig] = 0.0
        held = (held_before & ~exit_sig) | entry_sig

        # position sizing: (30%/sigma) / max(200, N), 200% leverage cap
        n_hold = int(held.sum())
        order_kind[:] = KIND_NONE
        order_w[:] = 0.0
        if n_hold:
            sig = vol42[t].copy()
            bad = ~np.isfinite(sig) | (sig <= 0)
            sig[bad] = np.nanmedian(sig[~bad]) if (~bad).any() else 0.30
            w = np.where(held, (VOL_TARGET / sig) / max(MIN_DENOM, n_hold), 0.0)
            wbar = w.sum()
            if wbar > MAX_LEVERAGE:
                w *= MAX_LEVERAGE / wbar
            order_w[held] = w[held]
            pend_exit = np.zeros(N, dtype=bool)
            for p in pending:
                if p["kind"] == KIND_EXIT:
                    pend_exit[p["j"]] = True
            order_kind[exit_sig & ~pend_exit] = KIND_EXIT
            order_kind[entry_sig] = KIND_ENTER
            cont = held & held_before & ~exit_sig
            # continuing positions with pending slices: let fills finish
            # (1-day stale target) rather than cancel/replace
            has_pend = np.zeros(N, dtype=bool)
            for p in pending:
                has_pend[p["j"]] = True
            order_kind[cont & ~has_pend] = KIND_REBAL

        # close-marked equity (benchmark-consistent: same close-to-close
        # window as SPY); shares/cash already reflect this morning's
        # executions.
        eqc_vals.append(float(shares @ np.nan_to_num(C[t], nan=0.0) + cash))

    # final equity: close-marked series is the primary output (standard
    # "account value at the close"); open-marked kept for reference.
    dates = pd.DatetimeIndex(eq_dates)
    equity = pd.Series(eqc_vals, index=dates, name="equity")
    equity_open = pd.Series(eq_vals, index=dates, name="equity_open")
    weights = pd.DataFrame(np.array(w_rows), index=dates, columns=tickers)
    oo = pd.DataFrame(O[WARMUP:T], index=dates, columns=tickers)
    X = (oo / oo.shift(1)).fillna(1.0)
    trades_df = pd.DataFrame(trades)
    years = len(dates) / 252.0
    avg_eq = float(equity.mean())
    diagnostics = {
        "n_trades": len(trades_df),
        "comm_paid": comm_paid,
        "slip_paid": slip_paid,
        "n_tickets": n_tickets,
        "cost_drag_ann": ((comm_paid + slip_paid) / avg_eq / years if avg_eq > 0 and years > 0 else np.nan),
        "turnover_control": turnover_control,
        "costs_on": costs_on,
        "aum": aum,
        "n_tickers": N,
        "start": str(dates[0].date()),
        "end": str(dates[-1].date()),
    }
    return SimOut(
        dates=dates,
        equity=equity,
        equity_open=equity_open,
        weights=weights,
        X=X,
        trades=trades_df,
        diagnostics=diagnostics,
    )


# ============================================================
# ATH-BREAKOUT MODE REGISTRY
# ============================================================
ATH_MODE_REGISTRY = {
    "athbreakout_base": {
        "label": "ATH-breakout + 10xATR42 trailing stop + Turnover Control "
        "(paper-faithful net implementation, $1M AUM)",
        "turnover_control": True,
        "costs_on": True,
        "aum": 1_000_000.0,
        "tickers": {"universe": "SP500_SP600_PIT", "benchmark": "SPY"},
        "citation": (
            "Zarattini, Pagani & Wilcox (2025) 'Does Trend-Following Still "
            "Work on Stocks?' (SSRN 5084316): ATH entry, 10xATR42 ratcheted "
            "stop, (30%/sig)/max(200,N) sizing, 200% cap, IBKR+I-Star costs, "
            "Turnover Control (our thresholds: 25bp skip, 2%-ADV/3-day "
            "split, 1% commission guard)."
        ),
    },
    "athbreakout_notc": {
        "label": "ATH-breakout WITHOUT Turnover Control (ablation: daily full rebalance to target, same cost model)",
        "turnover_control": False,
        "costs_on": True,
        "aum": 1_000_000.0,
        "tickers": {"universe": "SP500_SP600_PIT", "benchmark": "SPY"},
        "citation": (
            "Ablation of athbreakout_base: identical entry/exit/sizing/costs, "
            "but every rebalance executes daily (paper's pre-TC behavior with "
            "'frequent small position rebalancings'). Quantifies what the "
            "Turnover Control saves."
        ),
    },
}

MODE_REGISTRY = ATH_MODE_REGISTRY


@dataclass
class ATHBreakoutResults:
    B: pd.DataFrame  # executed weights at each open (date-aligned)
    X: pd.DataFrame  # open-to-open price relatives
    equity: pd.Series  # close-marked equity (benchmark-consistent)
    equity_open: pd.Series  # open-marked equity (execution-consistent)
    trades: pd.DataFrame  # completed signal-exit trades with R multiples
    diagnostics: dict = field(default_factory=dict)


class ATHBreakout(Algo):
    """Zarattini/Pagani/Wilcox (2025) ATH-breakout trend portfolio.

    PIT stock-picker: manages its own S&P 500 + S&P 600 point-in-time
    universe; self-loads all data, ignores the runner panel. Daily signals
    at close, execution at next open (paper section 4.4).
    """

    PIT_MANAGED_UNIVERSE = True

    def __init__(
        self,
        turnover_control: bool = True,
        costs_on: bool = True,
        aum: float = 1_000_000.0,
        mode: str = "athbreakout_base",
        **kwargs,
    ):
        super().__init__(min_history_days=WARMUP + 5, **kwargs)
        self.turnover_control = turnover_control
        self.costs_on = costs_on
        self.aum = aum
        self.mode = mode
        # Ticker-role convention: per-mode "tickers" dict; logic reads
        # config, never literals.
        self.tickers = ATH_MODE_REGISTRY.get(mode, {}).get("tickers", {})

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ATHBreakout":
        key = mode if mode in ATH_MODE_REGISTRY else mode.lower()
        if key not in ATH_MODE_REGISTRY:
            raise ValueError(f"Unknown ATHBreakout mode: {mode}")
        cfg = ATH_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return ATHBreakout(
            turnover_control=cfg["turnover_control"], costs_on=cfg["costs_on"], aum=cfg["aum"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> ATHBreakoutResults:
        sim = _simulate(turnover_control=self.turnover_control, costs_on=self.costs_on, aum=self.aum)
        return ATHBreakoutResults(
            B=sim.weights,
            X=sim.X,
            equity=sim.equity,
            equity_open=sim.equity_open,
            trades=sim.trades,
            diagnostics=sim.diagnostics,
        )


__all__ = ["ATHBreakout", "ATH_MODE_REGISTRY", "ATHBreakoutResults", "MODE_REGISTRY", "run_validation"]


# ============================================================
# Validation
# ============================================================


def _load_spy(idx) -> pd.Series:
    p = os.path.join(REPO_ROOT, "data", "spy_daily.parquet")
    df = pd.read_parquet(p)
    s = None
    if isinstance(df.columns, pd.MultiIndex):
        for lvl in ("Close", "close", "Adj Close"):
            if lvl in df.columns.get_level_values(0):
                sub = df[lvl]
                s = sub["SPY"] if "SPY" in sub.columns else sub.iloc[:, 0]
                break
    else:
        for c in ("Close", "close", "Adj Close", "SPY"):
            if c in df.columns:
                s = df[c]
                break
        if s is None:
            s = df.iloc[:, 0]
    s = pd.Series(s, index=pd.to_datetime(df.index)).sort_index()
    return s.reindex(idx).ffill()


def _perf(equity: pd.Series, bench: pd.Series = None):
    r = equity.pct_change().dropna()
    n = len(r)
    yrs = n / 252.0
    cagr = float((equity.iloc[-1] / equity.iloc[0]) ** (1.0 / yrs) - 1.0) if n > 0 and equity.iloc[0] > 0 else np.nan
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    vol = float(r.std() * np.sqrt(252.0))
    maxdd = float((equity / equity.cummax() - 1.0).min())
    alpha = beta = np.nan
    if bench is not None:
        br = bench.pct_change().dropna()
        common = r.index.intersection(br.index)
        if len(common) > 60:
            x = br.loc[common].values
            y = r.loc[common].values
            b, a = np.polyfit(x, y, 1)
            beta = float(b)
            alpha = float(((1 + a) ** 252 - 1))
    return {
        "CAGR": cagr,
        "Sharpe": sharpe,
        "Vol": vol,
        "MaxDD": maxdd,
        "Alpha": alpha,
        "Beta": beta,
        "start": str(equity.index[0].date()),
        "end": str(equity.index[-1].date()),
    }


def _skew_stats(trades: pd.DataFrame):
    """Paper's R-multiple skew diagnostics (section 3.5, Figure 12)."""
    t = trades.dropna(subset=["R"])
    t = t[np.isfinite(t["R"]) & ((t["entry_px"] - t["init_stop"]) > 0)]
    r = t["R"].values
    n = len(r)
    if n == 0:
        return {"n_trades": 0}
    win = r > 0
    rs = np.sort(r)
    cum = np.cumsum(rs)
    total = cum[-1]
    # paper Figure 12 (orange curve): trades sorted ascending (worst first);
    # the LAST k trades (biggest winners) generate the entire total profit.
    # Find the smallest top-fraction whose sum reaches 100% of total.
    rs_desc = rs[::-1]
    cum_desc = np.cumsum(rs_desc)
    cross = np.where((cum_desc >= total) & (total > 0))[0]
    frac_top = float((cross[0] + 1) / n) if len(cross) else np.nan
    k = max(1, int(round(0.07 * n)))
    top7 = float(rs_desc[:k].sum() / total) if total > 0 else np.nan
    dur = pd.to_numeric(t["duration_days"], errors="coerce").values
    return {
        "n_trades": int(n),
        "avg_R": float(r.mean()),
        "win_rate": float(win.mean()),
        "avg_win_R": float(r[win].mean()) if win.any() else np.nan,
        "avg_loss_R": float(r[~win].mean()) if (~win).any() else np.nan,
        "avg_win_days": float(np.nanmean(dur[win])) if win.any() else np.nan,
        "pct_R_gt_1": float((r > 1).mean()),
        "pct_R_lt_m1": float((r < -1).mean()),
        # paper's headline: smallest top-fraction of trades whose cumulated
        # R reaches 100% of total profit (<7% in the paper)
        "top_frac_for_all_profit": frac_top,
        "top7pct_share_of_profit": top7,
    }


def run_validation():
    """Run both modes + gross reference; print measured-vs-published."""
    print(
        "Paper targets (1991-2024, Russell 3000, gross): 15.02% CAGR / "
        "0.85 Sharpe / -31.75% MaxDD / 6.19% alpha / 0.66 beta;"
    )
    print("  skew: avg +0.50R, win 1.90R, loss -0.70R, 43.9% win, <7% of trades = all profit;")
    print("  net $1M AUM: 9.01% CAGR w/o TC -> 13.40% with TC.")
    print(
        "Ours: S&P 500+600 PIT, 2015/2019->2026-10, price-only (no dividends). PATTERN validation, not exact levels.\n"
    )

    sims = {}
    for mode in ATH_MODE_REGISTRY:
        algo = ATHBreakout.from_registry(mode)
        sim = _simulate(turnover_control=algo.turnover_control, costs_on=algo.costs_on, aum=algo.aum)
        sims[mode] = sim
    gross = _simulate(turnover_control=False, costs_on=False, interest_on=False)

    spy = None
    try:
        spy = _load_spy(sims["athbreakout_base"].dates)
    except Exception as e:  # noqa: BLE001 - benchmark optional
        print(f"(SPY benchmark unavailable: {e})")

    for mode, sim in sims.items():
        p = _perf(sim.equity, spy)
        d = sim.diagnostics
        print(
            f"[{mode}] {d['start']} -> {d['end']} "
            f"({d['n_tickers']} tickers, {d['n_trades']} trades, "
            f"{d['n_tickets']} tickets)"
        )
        print(
            f"  CAGR={p['CAGR']:.2%} Sharpe={p['Sharpe']:.2f} "
            f"Vol={p['Vol']:.2%} MaxDD={p['MaxDD']:.2%} "
            f"Alpha={p['Alpha']:.2%} Beta={p['Beta']:.2f}"
        )
        print(f"  cost drag: {d['cost_drag_ann']:.2%}/yr (comm ${d['comm_paid']:,.0f} + slip ${d['slip_paid']:,.0f})")
    pg = _perf(gross.equity, spy)
    print(
        f"[gross, no costs] CAGR={pg['CAGR']:.2%} Sharpe={pg['Sharpe']:.2f} "
        f"Vol={pg['Vol']:.2%} MaxDD={pg['MaxDD']:.2%} "
        f"Alpha={pg['Alpha']:.2%} Beta={pg['Beta']:.2f}"
    )

    print("\nSkew diagnostics (gross trades vs paper 3.5):")
    sk = _skew_stats(gross.trades)
    for k, v in sk.items():
        if isinstance(v, float):
            print(f"  {k}: {v:.4f}" if abs(v) < 10 else f"  {k}: {v:.2f}")
        else:
            print(f"  {k}: {v}")
    print(
        "  paper: n=66k+, avg_R=0.50, win_rate=0.439, avg_win_R=1.90, "
        "avg_loss_R=-0.70, avg_win_days=370, P(R>1)=0.22, P(R<-1)=0.08, "
        "top_frac_for_all_profit<0.07"
    )

    b = sims["athbreakout_base"].diagnostics
    nc = sims["athbreakout_notc"].diagnostics
    print(
        f"\nTurnover-Control effect @ $1M AUM: drag with TC "
        f"{b['cost_drag_ann']:.2%}/yr vs without TC "
        f"{nc['cost_drag_ann']:.2%}/yr "
        f"(tickets {b['n_tickets']} vs {nc['n_tickets']})"
    )
    print("  paper $1M: CAGR 9.01% -> 13.40% (drag ~6.0pp -> ~1.6pp)")

    # yearly returns, base mode
    eq = sims["athbreakout_base"].equity
    yr = eq.resample("YE").last().pct_change()
    yr.index = yr.index.year
    print("\nBase-mode yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))
    return {"modes": {m: _perf(s.equity, spy) for m, s in sims.items()}, "gross": pg, "skew": sk}


# ============================================================
if __name__ == "__main__":
    run_validation()
