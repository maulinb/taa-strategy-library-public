#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kalman-Filter Trend (QuanterLab 2026, labeled reconstruction).

SOURCE:
  - Practitioner: Serhat Girgin, QuanterLab, "A Stochastic Model Against a
    Geometric Rule: the Kalman Filter and the 200-Day Line" (Sep 2026).
  - URL: https://quanterlab.com/research/a-stochastic-model-against-a-geometric-rule-the-kalman-filter-and-the-200-day
  - Replication status: LABELED RECONSTRUCTION. The article's rule is
    fully specified in the text (we read the full methodology section at
    build time); it is "labeled" because our sampling/execution/data
    conventions differ (see deviations), not because the rule is unknown.
  - Article's rule: a Kalman Trend card on the LOG of the price, state =
    level + slope ("heading"), level and slope noise 0.0001, observation
    noise 300; hold the fund while the estimated slope is above zero, exit
    to cash when the heading points down. Noise set once before the test
    so the filter's move-weights sit 66 sessions back on average (the
    200-day line's horizon, per Levine & Pedersen 2016), never refitted.
    Baseline: hold while close > 200-day SMA.
  - Article's headline numbers (SPY, 2000-2025, DAILY signals, prices
    WITHOUT dividends, 0.02% per trade, cash earns nothing): Kalman
    +336.0% total (+5.83%/yr), Sharpe 0.53, worst drop -29.1%, 18 exits;
    200-day line +187.1% (+4.14%/yr), Sharpe 0.42, worst drop -25.7%,
    92 exits; buy-and-hold +322.4% (+5.70%/yr), Sharpe 0.38, worst drop
    -58.0%. Filter ahead of the line in 14 of 26 years; left the market
    less than a third as often on all 14 funds tested.
  - Our deviations:
      (1) DAILY signals (like the article), NOT month-end: a month-end
      sampling would not be comparable to the article's published
      figures, and the library has daily-signal precedent
      (strategy_rsi2.py). Weights decided at close t apply at open t+1
      (Convention A; the runner/main shifts B by 1). The article trades
      at the signal close, so our 1-day lag is conservative.
      (2) Total-return-adjusted SPY closes (taa_prices.csv) instead of
      the article's price-only series — our absolute CAGRs run higher by
      the dividend yield; compare Sharpe/MaxDD/exit counts, not raw CAGR.
      (3) Cash leg earns nothing (CASH pseudo-asset, exactly like the
      article) rather than the library's usual BIL — required to match
      the article's arithmetic. DUAL-CASH (Nov 20, 2026): the
      `kalmantrend_tbill` / `kalmantrend_200d_tbill` modes are the
      library-principle variants — same rule, cash earns the 3-month
      T-bill rate via a synthetic TBILL series from FRED DTB3 (same
      PIT-fixed construction as strategy_ivy.py /
      strategy_shu_jump.py). BIL the fund starts 2007-05-30 and
      would truncate the 2000 start, so the synthetic series
      preserves the full window. The zero-cash modes are unchanged
      and remain the paper-faithful ones.
      (4) No 0.02%/trade cost modeled (library convention; negligible at
      ~18 exits / 26 yrs).
      (5) The article's walk-forward "fitted twin" (yearly refit on a
      10x10 grid) is NOT implemented — only the headline "set once" rule.
      (6) Backtest window 2000-01-03 -> present (article: 2000-2025
      walks); filter burn-in from SPY inception 1993-01-29.
      (7) Weekend/holiday rows in _load_prices (Nov 20, 2026):
      the shared CSV carries all-NaN weekend rows and NaN SPY on
      US holidays; the standalone path now filters to weekdays and
      forward-fills, mirroring the runner's panel exactly
      (load_prices_with_fallback returns prices.ffill()). Before
      the fix main() read 6.02% vs the runner's 6.78% (Monday
      returns wiped by pct_change across weekend NaNs). Side
      effect, verified: the filter sees flat closes on holidays,
      which moves its slope path — the trading-day-only panel
      reads 7.28%/-29.18% (matching the article's -29.1% MaxDD),
      while the runner's ffilled panel reads 6.78%/-31.99%.
      Standalone now reproduces the runner exactly; the article
      comparison in the paper map uses the runner figures.
  - Noise choice (documented per spec): we use the article's PUBLISHED
    tuned values verbatim — Q_level = Q_slope = 1e-4, R = 300 — and
    verified the horizon match ourselves: the slope estimate's
    move-weight center of mass is ~59 sessions (≈66 stated; the 200-day
    line's is exactly 66.0 by the same math), peak weight at lag ~46
    sessions ("weighs the moves of about two months ago most"), first
    ten sessions near-zero weight. We did NOT re-tune or MLE-fit, per
    the article's "set once before the walk, never refitted".
  - Validation: see __main__ output and data/kalmantrend_validation.csv.
    Compare against the article's SPY row: Kalman 5.83%/0.53/-29.1%/18
    exits vs 200-day 4.14%/0.42/-25.7%/92 exits (price-only, 2000-2025).
  - Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-10 panel,
    2000-01-03 -> 2026-11-10; 4 ran, 0 omitted): zero-cash modes
    bit-identical to the pre-change trial — kalmantrend 6.78%/0.55/
    -31.99%, kalmantrend_200d 5.97%/0.53/-30.33%. TBILL variants:
    kalmantrend_tbill 7.33%/0.60/-29.11% (+0.55pp CAGR, MaxDD
    2.88pp shallower), kalmantrend_200d_tbill 6.52%/0.58/-25.10%
    (+0.55pp CAGR, MaxDD 5.23pp shallower). Cash share 26.6% /
    25.8% of days (1,863 / 1,805 days); realized T-bill yield on
    cash days 1.88% / 1.95% per year. The earning leg moves this
    strategy ~5.5x Maulin's "10bps" expectation — the delta is
    cash share x T-bill rate (~26% x ~1.9% ≈ 0.50pp), not a
    rounding effect; MaxDD improves because cash days now
    compound upward instead of sitting flat through drawdowns.

ALGORITHM INTUITION:
  A moving average is pure geometry — a line on the chart with no idea
  of noise, so when price hovers near the line it crosses again and
  again and every crossing is a trade. A Kalman filter comes at the same
  prices from statistics: it treats every close as a noisy reading of a
  hidden trend and updates a two-state estimate (level + slope/velocity)
  each day, trusting the new fix vs the course so far by how noisy each
  has been. Reading log prices makes a 1% move count the same at $10 and
  at $600. The "heading" (slope state) is a noise-aware trend vote: hold
  while it points up, step aside when it points down. Because the filter
  down-weights the most recent sessions and trusts the moves of ~2
  months ago most, it whipsaws far less than a 200-day line at the same
  average horizon — the article's whole edge came from false alarms not
  raised (the line bought back in 28 times before bottoms vs 2 for the
  filter across SPY's six 15%+ falls).

WHEN IT WORKS:
  Grinding, whipsaw-prone bears — the filter's edge over the 200-day
  line came almost entirely from not buying back in before the bottom:
  2000-2002 (line: 12 false re-entries; filter: 2), 2007-2009 (5 vs 0).
  Works when the market chops sideways-down for months, where geometric
  rules bleed on repeated crossings. [article Table 3 + mechanism]
  Sideways markets generally: far fewer exits than the 200-day line
  (18 vs 92 on SPY 2000-2025), so less whipsaw drag. [article headline]

WHEN IT DOESN'T:
  Fast vertical crashes — the line left first in EVERY one of SPY's six
  15%+ falls, and the filter paid for its lag in the fastest one
  (Feb-Mar 2020: filter exited 20 sessions after the peak, already
  -29.1% down; line out in 7 sessions at -12.4%). A noise-aware filter
  is slow by construction; it monetizes persistence, not turning
  points. Also lags at V-bottoms: after stepping aside it re-enters
  late, missing the first leg of sharp recoveries. In strong
  uninterrupted bull markets it adds nothing over buy-and-hold (it just
  stays in). Its worst drop was deeper than the line's on 11 of the
  article's 14 funds. [article Tables 3-4 + mechanism]

PAPER-UNIQUE ITEMS:
  - State = level + slope on LOG prices; hold iff slope > 0 exactly (no
    entry threshold band — the article's fitted twin explored one; the
    headline rule uses zero).
  - Noise fixed once, never refitted: Q_level = Q_slope = 1e-4, R = 300
    (article's card parameters, used verbatim; our measured slope
    move-weight center of mass ~59 sessions vs their stated 66).
  - Horizon matching as experimental control: both rules' move-weights
    average ~66 sessions back (Levine & Pedersen 2016), so the ONLY
    difference between the modes is the method (stochastic vs geometric).
  - Causal FILTER only — never a smoother; at signal time only closes
    up to and including the signal day enter the estimate.
  - 200-day MA baseline is the article's yardstick, implemented as the
    `kalmantrend_200d` mode with identical execution/data.
  - Article costs (0.02%/trade) and zero-yield cash: costs not modeled;
    cash modeled exactly (CASH pseudo-asset, zero yield) in the
    paper-faithful modes; the `_tbill` modes earn the 3-month T-bill
    rate instead (library cash principle, Nov 20, 2026 — see SOURCE
    deviation (3)).

DRAWDOWN ANATOMY (article Table 3 episodes; VERIFIED in our backtest —
exit dates below are ours, 2000-01-03 -> 2026-11-10, TR data, runner
panel — see SOURCE deviation (7) for why exit dates moved a day from
the earlier trading-day-panel verification):
  - Episode: Feb-Mar 2020 fast crash. OUR filter exited 2020-03-17 (~20
    sessions after the 2020-02-19 peak, matching the article's 20); the
    200-day line was out 2020-02-27 (article: 7 sessions at -12.4%).
    Cause: vertical crash faster than the filter's ~66-session memory.
    Mechanism: the slope state needs sustained negative fixes to turn;
    a 30% drop in a month is "noise" until it persists.
    Lesson: the filter is anti-whipsaw insurance, not crash insurance.
  - Episode: 2000-2002 grinding bear. OUR filter exited 2000-10-12
    (~140 sessions after the Mar-2000 peak, matching the article's 140
    at -13.3%) with only 4 exits total across 2000-2003 (2000-10-12,
    2002-02-21, 2002-05-02, 2003-01-30); OUR 200-day line exited 11
    times in 2000 alone (article: 12 false re-entries 2000-2002).
    Cause/mechanism: slow exit, but near-zero whipsaw on the way down —
    this episode is where the filter earned its edge.
    Lesson: the strategy monetizes persistence; it will always be late
    at the top.
  - Episode: 2008 GFC. OUR filter exited 2007-11-23 (~30 sessions after
    the Oct-2007 peak, matching the article's 32 at -7.9%) with zero
    whipsaw exits in 2008-2009; the 200-day line exited 12 times across
    2007-2008 (article: 5 false starts).
    Cause/mechanism: early enough exit, no whipsaw — the filter's
    cleanest win.
  - Overall (runner panel, 2000-01-03 -> 2026-11-10): 19 exits / 73.4%
    invested (Kalman) vs 99 exits / 74.2% invested (200-day) — the
    article's 18 vs 92 (2000-2025 window) reproduced closely; the
    extra exits vs the earlier 16/92 count are flat holiday closes
    in the runner's ffilled panel shifting the filter path slightly
    (see SOURCE deviation (7)).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "kalmantrend")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/kalmantrend_validation.csv (written by __main__)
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
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["kalmantrend_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles. CASH is a pseudo-asset earning exactly
# nothing (the article: "cash earns nothing") — required to match the
# article's arithmetic; NOT the library's usual BIL. The `_tbill`
# modes use TBILL instead: a synthetic T-bill total-return series
# from FRED DTB3 (see _synthetic_tbill_prices), because BIL the fund
# starts 2007-05-30 and would truncate the 2000 start.
_TICKERS = {
    "equity": "SPY",
    "cash": "CASH",
}

_TICKERS_TBILL = {
    "equity": "SPY",
    "cash": "TBILL",
}

# Kalman Trend card parameters, article's published tuned values
# (set once, never refitted).
Q_LEVEL = 1e-4
Q_SLOPE = 1e-4
R_OBS = 300.0

MA_WINDOW = 200  # 200-day baseline

# Backtest window (article walked SPY from 2000; filter burn-in from 1993).
TEST_START = "2000-01-03"


# ============================================================
# SYNTHETIC T-BILL CASH LEG (dual-cash, Nov 20, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_shu_jump.py (which matches strategy_carlsonvanguard.py):
# monthly simple return = (DTB3 annualized %) / 12, spread evenly
# (geometric) across the month's trading days, accruing at the rate
# observed at the end of month m-1 — the rate actually known when
# month m begins. Validated Nov 2026 (ivy): 1.52% CAGR vs BIL's
# 1.39% over 2007-05-30 -> 2026-11-10 (gap ~ BIL's expense ratio;
# the synthetic series carries no fund fee).
from functools import lru_cache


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


# ============================================================
# KALMAN-TREND MODE REGISTRY
# ============================================================
KALMANTREND_MODE_REGISTRY = {
    "kalmantrend": {
        "tickers": _TICKERS,
        "label": "Kalman Trend: hold SPY while filter heading (slope) > 0",
        "rule": "kalman",
        "citation": (
            "QuanterLab (Girgin, Sep 2026): Kalman filter on log "
            "prices, state = level + slope, Q=1e-4, R=300; hold "
            "while slope > 0. Labeled reconstruction — daily "
            "signals like the article (not month-end)."
        ),
    },
    "kalmantrend_200d": {
        "tickers": _TICKERS,
        "label": "200-day MA baseline: hold SPY while close > 200d SMA",
        "rule": "ma200",
        "citation": (
            "The article's yardstick: hold while today's close is "
            "above its 200-day average. Identical execution/data "
            "to kalmantrend; the method is the only difference."
        ),
    },
    "kalmantrend_tbill": {
        "tickers": _TICKERS_TBILL,
        "label": "Kalman Trend, T-bill cash: hold SPY while filter heading (slope) > 0; else TBILL",
        "rule": "kalman",
        "citation": (
            "Same Kalman rule as kalmantrend; cash earns the 3-month "
            "T-bill rate (synthetic TBILL from FRED DTB3) per the "
            "library cash principle (Nov 20, 2026) — NOT the "
            "article's zero-yield cash. BIL would truncate the 2000 "
            "start, so the DTB3 synthetic preserves the window."
        ),
    },
    "kalmantrend_200d_tbill": {
        "tickers": _TICKERS_TBILL,
        "label": "200-day MA baseline, T-bill cash: hold SPY while close > 200d SMA; else TBILL",
        "rule": "ma200",
        "citation": (
            "Same 200-day rule as kalmantrend_200d; cash earns the "
            "3-month T-bill rate (synthetic TBILL from FRED DTB3) "
            "per the library cash principle (Nov 20, 2026)."
        ),
    },
}

MODE_REGISTRY = KALMANTREND_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"KalmanTrend": ["kalmantrend", "kalmantrend_200d", "kalmantrend_tbill", "kalmantrend_200d_tbill"]}


def _kalman_gains():
    """Steady-state Kalman gain for the local-linear-trend model."""
    F = np.array([[1.0, 1.0], [0.0, 1.0]])
    H = np.array([[1.0, 0.0]])
    Q = np.diag([Q_LEVEL, Q_SLOPE])
    P = np.eye(2) * 100.0
    for _ in range(20000):
        Pp = F @ P @ F.T + Q
        S = (H @ Pp @ H.T + R_OBS).item()  # Oct 17, 2026: .item() not float() — numpy 2.x forbids float() on ndim>0
        K = (Pp @ H.T) / S
        Pn = (np.eye(2) - K @ H) @ Pp
        if np.max(np.abs(Pn - P)) < 1e-12:
            P = Pn
            break
        P = Pn
    Pp = F @ P @ F.T + Q
    S = (H @ Pp @ H.T + R_OBS).item()  # Oct 17, 2026: .item() not float() — numpy 2.x forbids float() on ndim>0
    K = (Pp @ H.T) / S
    return F, H, K


def kalman_slope(y: pd.Series) -> pd.Series:
    """Causal Kalman filter (never a smoother): estimated slope ("heading")
    of log prices. y must be a clean (NaN-free) price series."""
    F, H, K = _kalman_gains()
    logp = np.log(y.values.astype(float))
    n = len(logp)
    x = np.array([logp[0], 0.0])  # init: level = first obs, slope = 0
    slope = np.empty(n)
    for t in range(n):
        x_pred = F @ x
        innov = logp[t] - (H @ x_pred).item()  # Oct 17, 2026: .item() not float() — numpy 2.x forbids float() on ndim>0
        x = x_pred + (K.flatten() * innov)
        slope[t] = x[1]
    return pd.Series(slope, index=y.index, name="kalman_slope")


class KalmanTrend(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "KalmanTrend":
        key = mode.lower()
        if key not in KALMANTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown KalmanTrend mode: {mode}")
        cfg = KALMANTREND_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return KalmanTrend(
            tickers=tickers,
            mode=key,
            rule=kwargs.pop("rule", cfg["rule"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="kalmantrend", rule="kalman", **kwargs):
        super().__init__(min_history_months=0, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.rule = rule
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = [self.equity, self.cash]

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Weekdays only + forward-fill (Nov 20, 2026 fix): the shared
        # CSV carries all-NaN weekend rows, and pct_change() across
        # them yields NaN on every Monday — filled to 1.0, wiping
        # Monday's return. Standalone main() read 6.02% vs the
        # runner's 6.78% on the same panel until the weekday filter
        # was added. The runner's panel is ALSO forward-filled
        # (load_prices_with_fallback returns prices.ffill()), so
        # holiday rows carry flat closes — and the Kalman filter
        # sees those flat closes, which moves its slope path:
        # dropping holidays instead reads 7.28%/-29.18%, while the
        # ffilled panel reproduces the runner exactly
        # (6.78%/0.55/-31.99% — verified). Mirror the runner here
        # so the standalone path reproduces library figures; the
        # flat-holiday-close effect vs the article's trading-day
        # closes is noted in SOURCE deviation (7). No signal-rule
        # changes.
        px = px[px.index.dayofweek < 5]
        px = px.ffill()
        if self.equity not in px.columns:
            raise ValueError(f"taa_prices.csv missing: {self.equity}")
        return px

    def _compute_daily_weights(self, px_daily):
        """Daily target weights decided at close t (no lookahead).

        Convention A: the runner/main applies B.shift(1) for next-day
        execution — do NOT pre-shift here.
        """
        eq = px_daily[self.equity].dropna()
        B = pd.DataFrame(0.0, index=eq.index, columns=[self.equity, self.cash])

        if self.rule == "kalman":
            slope = kalman_slope(eq)
            in_market = slope > 0.0
        elif self.rule == "ma200":
            ma = eq.rolling(MA_WINDOW).mean()
            in_market = eq > ma
        else:
            raise ValueError(f"Unknown rule: {self.rule}")

        in_market = in_market.fillna(False)
        B.loc[in_market, self.equity] = 1.0
        B.loc[~in_market, self.cash] = 1.0

        # Warmup: no signal before TEST_START (filter burn-in + MA warmup).
        B.loc[B.index < TEST_START] = 0.0
        # (rows before TEST_START are trimmed in run_daily_direct)
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_d = self._compute_daily_weights(px)
        # Trim pre-test warmup: no weights before first valid signal day.
        active = B_d.sum(axis=1) > 1e-12
        if not active.any():
            raise RuntimeError("KalmanTrend produced no active weights")
        start = B_d.index[active][0]
        px = px.loc[start:].sort_index()
        X_d = pd.DataFrame(index=px.index)
        X_d[self.equity] = px[self.equity].pct_change(fill_method=None).add(1.0).fillna(1.0)
        if self.cash == "TBILL":
            # Library-principle variant: cash earns the 3-month T-bill
            # rate (synthetic total-return series from FRED DTB3).
            # Fails loudly if the FRED series is missing — never
            # silently degrades to zero-yield cash.
            tbill_px = _synthetic_tbill_prices(px.index, _load_dtb3())
            X_d[self.cash] = tbill_px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        else:
            X_d[self.cash] = 1.0  # cash earns nothing (article)
        B_d = B_d.loc[start:]
        # Validate weights sum to 1 on active days
        sums = B_d.sum(axis=1)
        bad = active.loc[start:] & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"KalmanTrend weights do not sum to 1.0. First bad: {B_d.index[bad][0]}")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def _count_exits(B, equity_col):
    """Number of exits from the market (1 -> 0 transitions)."""
    w = (B[equity_col] > 0.5).astype(int)
    return int(((w.shift(1) - w) == 1).sum())


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in KALMANTREND_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = KalmanTrend.from_registry(mode)
            res = algo.run(None)
            # Convention A: weights decided at close t earn from t+1.
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            s = compute_stats((1 + rets).cumprod())
            n_exits = _count_exits(res.B.shift(1).fillna(0.0), algo.equity)
            in_mkt = float((res.B[algo.equity] > 0.5).mean())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            print(
                f"  exits {n_exits}, invested {in_mkt:.1%} of days "
                f"(article SPY 2000-2025: Kalman 18 exits; 200d 92 exits)"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "exits": n_exits,
                    "invested": in_mkt,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "kalmantrend_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
