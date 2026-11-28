#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Lakonishok & Lee (2001), "Are Insiders' Trades Informative?"
  - URL: https://doi.org/10.1111/0022-1082.00326
  - Status: verified replication
  - What we implemented: Aggregate S&P 500 insider buy/sell ratio quintile vs trailing 20Q; top quintile (heavy buying) -> 100% SPY; bottom quintile -> 100% BIL; middle -> 60/40.
  - Our deviations: Equal-weight aggregation (dollar-weight dominated by mega-caps); 1-month lag after quarter-end; compensation-related selling skews sales. Market-level U-shape: both heavy buying AND heavy selling beat middle quintiles.
  - Validation: Ours 8.09%/0.67/-35.97% (2007-05->2026-10) vs SPY B&H 10.77%/0.55/-55.19%; cuts DD ~19pp, costs ~2.7pp CAGR; defensive diversifier

INSIDER TRADING SENTIMENT — aggregate insider buy/sell as a market-timing signal.
------------------------------------------------------------------------------
Academic basis: Lakonishok & Lee (2001, Journal of Finance) — aggregate insider
buying predicts positive forward returns. Their heavy-buy portfolio earned
+21.2% vs +8.1% for the heavy-sell portfolio over the following year.

Signal construction:
  1. Quarterly insider stats per S&P 500 constituent from FMP
     (data/insider_sentiment.py; cached at data/insider_stats_cache.csv).
  2. Market-wide buy ratio per quarter = mean of each constituent's
     acquiredDisposedRatio (equal-weighted across companies).
  3. Rank the current quarter's ratio into quintiles vs trailing 20 quarters
     (5y). Quintile 5 = heavy insider buying -> bullish; quintile 1 = heavy
     selling -> bearish.
  4. Apply with a 1-month lag after quarter-end (insiders file within 2
     business days, but the aggregate needs time to settle; conservative).

Modes:
  insider_contrarian: Q5 -> 100% SPY; Q1 -> 100% BIL; Q2-Q4 -> 60% SPY/40% BIL.
  insider_tilt:       graduated equity % = 40% + 8% * quintile
                      (Q1=48%, Q2=56%, Q3=64%, Q4=72%, Q5=80%), rest in BIL.

CITATIONS:
  - Lakonishok & Lee (2001, JF): aggregate insider buying predicts returns.

ASSUMPTIONS (flagged):
  - A1: Equal-weighted aggregation across constituents. Dollar-weighted
    (by totalAcquired+totalDisposed) gives mega-caps dominant weight; tested
    in validation — equal-weight chosen as primary (matches L&L portfolio
    construction).
  - A2: Quintile cutoffs vs trailing 20 quarters; no lookahead (expanding
    window after the first 20 quarters).
  - A3: 1-month lag after quarter-end is conservative; FMP data is derived
    from SEC filings with up to 2-day filing lag, so the true lag is shorter.
  - A4: Insider selling is heavily skewed by compensation-related sales
    (RSU vesting, option exercises). The ratio still carries information per
    L&L, but expect a weaker signal than insider buying alone.
  - A5: month-end signals, next-month application, no lookahead.
  - A6: Modes and thresholds are OUR spec, not from L&L (they studied
    stock selection, not market timing).

Modes:
  insider_contrarian: quintile extremes -> 100% SPY / 100% BIL.
  insider_tilt:       graduated 48-80% equity by quintile.

ALGORITHM INTUITION:
  Bets that aggregate insider trading predicts forward market returns
  (Lakonishok & Lee 2001): insiders buy when they see value — often after
  price declines, i.e. they trade contrarian — and heavy insider buying has
  historically preceded positive abnormal returns. The market-wide buy ratio,
  ranked into quintiles against its own 5-year history, turns that academic
  finding into a slow-moving timing signal: heavy buying -> risk-on, heavy
  selling -> risk-off, middle quintiles -> a neutral 60/40.

WHEN IT WORKS:
  When insiders' information edge is real — heavy buying clusters ahead of
  recoveries and earnings inflections, especially outside mega-caps where
  compensation-related selling pollutes the signal less. The quarterly,
  1-month-lagged construction suits regime-level positioning, not fast
  timing. Validated: Ours 8.09%/0.67/-35.97% (2007-05->2026-10) vs SPY B&H
  10.77%/0.55/-55.19%; cuts DD ~19pp, costs ~2.7pp CAGR; defensive diversifier

WHEN IT DOESN'T:
  Insider selling is dominated by compensation-related transactions (RSU
  vesting, option exercises), so the sell side of the ratio is mostly noise.
  The quarterly signal plus 1-month lag is far too slow for fast crashes —
  insiders keep buying into the fall (2008, 2020), leaving the strategy fully
  long into the drawdown. Insiders can also be systematically wrong (value
  traps, secular decliners buying their own decline).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Equal-weight aggregation (dollar-weight dominated by mega-caps); 1-month lag after quarter-end; compensation-related selling skews sales. Market-level U-shape: both heavy buying AND heavy selling beat middle quintiles. Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC: rode the full drawdown (strategy MaxDD -35.97%)
    Cause: slow signal + contrarian insiders buying the dip all the way down
    Mechanism: Insiders buy after price declines (the L&L contrarian pattern),
    so the buy ratio stayed in the top quintile — 100% SPY — through most of
    the -50%+ decline. The quarterly signal with a 1-month lag cannot react
    to a fast crash; by the time the quintile rolled over, the damage was done.
    Recovery: With the equity market; the signal turned bullish early in 2009
    and captured the rebound.
    Lesson: Insider sentiment is a slow regime signal, not crash protection.
    Pair it with a trend filter if drawdown control is the goal.
    [observed in our 2007-2026 backtest]
  - Episode: Mar 2020: stayed long into the -34% crash
    Cause: fast crash vs quarterly signal
    Mechanism: Same mechanism as 2008 on a shorter fuse — the Q1 signal was
    set before the crash and the next update came a month after the bottom.
    Recovery: Quick (V-shaped); the signal stayed bullish through the rebound.
    Lesson: Accept that this signal will always be fully exposed to gap
    crashes; size it as a diversifier, not a hedge.
    [inferred from signal construction; consistent with 2008 behavior]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/insider_stats_cache.csv (FMP insider source data)
    NOTE: data/insider_opportunistic.csv (Cohen/Malloy/Pomorski filtered
    signal for the insider_opportunistic mode) is not present in data/ as of
    Oct 10 2026 — that mode raises FileNotFoundError until the cache is built
    (see load_opportunistic_signal docstring).
  - Plots: plots/ (dashboard PNGs named by strategy)
  - _ext MODE (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): insider_opportunistic_ext holds
    the synthetic DTB3 T-bill series (TBILL) as the cash leg instead
    of the BIL fund; the opportunistic signal and quintile ladder are
    unchanged. BIL is HELD (Q1 -> 100% cash; 60/40 in the middle
    quintiles). Cash-leg construction: _synthetic_tbill_prices (this
    file; ivy / kalmantrend construction — monthly DTB3/12 accrued
    at the prior month-end rate, spread geometrically over the
    month's trading days). Seam: none — TBILL is a series, not a
    splice. First ranked quintile Apr 2005, so the _ext starts
    2005-04-30 as listed; it sits in cash Apr 2005–Apr 2006 (first
    opportunistic quintile Apr 2006). Measured overlap cost and
    full-window figures: see docs/specs/strategy_insider.md and the
    batch-D1 report (lowdd_ext_batch_D1_2026-11-25.md). No stress
    throttle on this mode. NOTE: the original insider_opportunistic
    has no paper-map row of its own; the _ext row is modeled on the
    contrarian/tilt rows (Lakonishok & Lee 2001 + Cohen/Malloy/
    Pomorski 2012).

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
import warnings
from functools import lru_cache

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def _safe_ensure_cache(name):
    """ensure_cache() wrapper that never raises at import time.

    FIX (2026-10-12, CRITICAL): the module-level ensure_cache() calls raised
    RuntimeError at import when FMP_API_KEY was not set (the builder needs
    the key), which crashed the import and took the strategy out of the
    runner entirely. Now the import always succeeds; the cache path is None
    when unavailable, and the signal loaders raise a clear, actionable
    error at run time so the runner skips the strategy with a message.
    """
    try:
        return ensure_cache(name)
    except Exception as e:  # noqa: BLE001 - import must never crash
        print(
            f"[strategy_insider] WARNING: {name} unavailable ({e}). "
            f"Set FMP_API_KEY and run data/insider_sentiment.py to enable "
            f"insider strategies; they will be skipped until then."
        )
        return None


CACHE = _safe_ensure_cache("insider_stats_cache.csv")

Q_HISTORY = 20  # trailing quarters for quintile ranking (5y)


# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "SPY",
    ],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": [
        "fred_cache.csv",
        "insider_opportunistic.csv",
        "insider_stats_cache.csv",
    ],
}


# ============================================================
# MODE REGISTRY
# ============================================================
INSIDER_MODE_REGISTRY = {
    "insider_contrarian": {
        "label": "Insider contrarian (Q5->100% SPY, Q1->100% BIL, else 60/40)",
        # Per-algorithm ticker roles. The old "funds": ["SPY", "BIL"] list
        # carried positional roles (funds[0]=equity, funds[1]=cash); the roles
        # are now named explicitly. Logic reads self.config["tickers"].
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "citation": (
            "Original (Oct 2026): aggregate insider buy ratio quintile vs trailing 20Q; L&L (2001) academic basis."
        ),
    },
    "insider_tilt": {
        "label": "Insider tilt (equity % = 40% + 8% x quintile, 48-80%)",
        # Per-algorithm ticker roles. The old "funds": ["SPY", "BIL"] list
        # carried positional roles (funds[0]=equity, funds[1]=cash); the roles
        # are now named explicitly. Logic reads self.config["tickers"].
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "citation": ("Original (Oct 2026): graduated equity by insider-sentiment quintile; L&L (2001) academic basis."),
    },
    "insider_opportunistic": {
        "label": "Insider opportunistic (Cohen/Malloy/Pomorski filter; "
        "opp buys Q5->100% SPY, Q1->100% BIL, else 60/40)",
        # Per-algorithm ticker roles. The old "funds": ["SPY", "BIL"] list
        # carried positional roles (funds[0]=equity, funds[1]=cash); the roles
        # are now named explicitly. Logic reads self.config["tickers"].
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "citation": (
            "Cohen, Malloy & Pomorski (2012, JF): routine traders discarded; "
            "signal = opportunistic purchases only (+ cluster 2x weight); "
            "quintile rule OUR SPEC."
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026): the held BIL
    # cash leg is replaced by the synthetic DTB3 T-bill series (TBILL;
    # see _synthetic_tbill_prices below). BIL the fund starts
    # 2007-05-30 and binds the original; the opportunistic signal's
    # first ranked quintile is Apr 2005 (20-quarter warmup on data
    # from 2000), so the _ext starts 2005-04-30. Signal and quintile
    # ladder unchanged. No stress throttle on this mode.
    "insider_opportunistic_ext": {
        "label": "Insider opportunistic, DTB3 cash (Cohen/Malloy/Pomorski filter; "
        "opp buys Q5->100% SPY, Q1->100% TBILL, else 60/40)",
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "citation": (
            "Cohen, Malloy & Pomorski (2012, JF): routine traders discarded; "
            "signal = opportunistic purchases only (+ cluster 2x weight); "
            "quintile rule OUR SPEC; cash leg DTB3 TBILL (lowdd _ext)."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "InsiderSentiment": ["insider_contrarian", "insider_tilt", "insider_opportunistic", "insider_opportunistic_ext"]
}

OPP_CACHE = _safe_ensure_cache("insider_opportunistic.csv")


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


# ============================================================
# SIGNAL
# ============================================================
def load_insider_signal():
    """Market-wide insider buy-ratio per quarter -> monthly signal.

    Returns Series indexed by month-end with the quintile (1-5) of the
    aggregate insider buy ratio, lagged 1 month after quarter-end.
    """
    if CACHE is None:
        raise RuntimeError(
            "insider_stats_cache.csv unavailable: FMP_API_KEY was not set "
            "when strategy_insider was imported, so the cache could not be "
            "built. Set FMP_API_KEY and run `python3 data/insider_sentiment.py`, "
            "then re-import."
        )
    # CACHE guaranteed by ensure_cache() at import (auto-generates if missing).
    df = pd.read_csv(CACHE)
    df = df.dropna(subset=["year", "quarter", "acquiredDisposedRatio"])
    df["year"] = df["year"].astype(int)
    df["quarter"] = df["quarter"].astype(int)
    # FMP data-quality filter: drop placeholder rows with impossible years
    # (observed: years 2027-2035 and pre-1990 with 0.0 ratios)
    cur_year = pd.Timestamp.now().year
    df = df[(df["year"] >= 2000) & (df["year"] <= cur_year)]
    df = df[(df["quarter"] >= 1) & (df["quarter"] <= 4)]
    # drop empty quarters (no insider activity recorded at all)
    txn = df["acquiredTransactions"].fillna(0) + df["disposedTransactions"].fillna(0)
    df = df[txn > 0]

    # Equal-weighted mean buy ratio per quarter across constituents
    agg = (
        df.groupby(["year", "quarter"])["acquiredDisposedRatio"]
        .mean()
        .reset_index()
        .sort_values(["year", "quarter"])
        .reset_index(drop=True)
    )

    # Quarter-end month: Q1->Mar, Q2->Jun, Q3->Sep, Q4->Dec
    q_end_month = {1: 3, 2: 6, 3: 9, 4: 12}
    agg["date"] = pd.to_datetime(
        agg["year"].astype(str) + "-" + agg["quarter"].map(q_end_month).astype(str).str.zfill(2) + "-01"
    ) + pd.offsets.MonthEnd(0)

    # 1-month lag after quarter-end: signal available end of M+1
    agg["sig_date"] = agg["date"] + pd.offsets.MonthEnd(1)
    agg = agg.set_index("sig_date").sort_index()

    # Expanding-window quintile vs trailing Q_HISTORY quarters (no lookahead)
    quint = pd.Series(index=agg.index, dtype=float)
    ratio = agg["acquiredDisposedRatio"]
    for i in range(len(agg)):
        if i < Q_HISTORY:
            continue  # not enough history
        window = ratio.iloc[i - Q_HISTORY : i]
        cur = ratio.iloc[i]
        # quintile of cur within window: 1..5
        q = (window <= cur).mean()  # percentile rank
        quint.iloc[i] = min(5, max(1, int(np.ceil(q * 5))))
    quint = quint.dropna()
    return quint


# ============================================================
# OPPORTUNISTIC SIGNAL (Cohen/Malloy/Pomorski 2012)
# ============================================================
def load_opportunistic_signal():
    """Opportunistic purchase count per quarter -> monthly quintile.

    Built by data/build_opportunistic.py from individual FMP transactions:
    routine traders discarded, opportunistic purchases only, cluster events
    (3+ buyers/30d) counted 2x. Returns monthly quintile (1-5), 1-month lag.
    """
    if OPP_CACHE is None:
        raise RuntimeError(
            "insider_opportunistic.csv unavailable: FMP_API_KEY was not set "
            "when strategy_insider was imported, so the cache could not be "
            "built. Set FMP_API_KEY and run `python3 data/build_opportunistic.py`, "
            "then re-import."
        )
    # OPP_CACHE guaranteed by ensure_cache() at import (auto-generates if missing).
    df = pd.read_csv(OPP_CACHE)
    df["year"] = df["year"].astype(int)
    df["quarter"] = df["quarter"].astype(int)
    # score = opportunistic buys + cluster bonus
    df["score"] = df["opp_buy_count"] + df["cluster_symbols"]
    df = df.sort_values(["year", "quarter"]).reset_index(drop=True)

    q_end_month = {1: 3, 2: 6, 3: 9, 4: 12}
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["quarter"].map(q_end_month).astype(str).str.zfill(2) + "-01"
    ) + pd.offsets.MonthEnd(0)
    df["sig_date"] = df["date"] + pd.offsets.MonthEnd(1)
    df = df.set_index("sig_date").sort_index()

    quint = pd.Series(index=df.index, dtype=float)
    score = df["score"]
    for i in range(len(df)):
        if i < Q_HISTORY:
            continue
        window = score.iloc[i - Q_HISTORY : i]
        cur = score.iloc[i]
        q = (window <= cur).mean()
        quint.iloc[i] = min(5, max(1, int(np.ceil(q * 5))))
    return quint.dropna()


# ============================================================
# STRATEGY
# ============================================================
class InsiderSentiment(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "InsiderSentiment":
        key = mode.lower()
        if key not in INSIDER_MODE_REGISTRY:
            raise ValueError(f"Unknown InsiderSentiment registry mode: {mode}")
        cfg = INSIDER_MODE_REGISTRY[key].copy()
        return InsiderSentiment(
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, mode="insider_contrarian", config=None, **kwargs):
        super().__init__(min_history_months=0, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = [tickers["equity"], tickers["cash"]]
        if len(self.funds) != 2:
            raise ValueError("InsiderSentiment needs exactly [equity, cash] funds.")
        self.mode = mode
        self.investable = list(self.funds)
        self._quint = None

    def _equity_pct_monthly(self, month_ends: pd.DatetimeIndex) -> pd.Series:
        # Dispatch on the base mode: _ext modes share the original's
        # signal and ladder (only the cash leg differs).
        mode = self.mode.removesuffix("_ext")
        if mode == "insider_opportunistic":
            if self._quint is None or getattr(self, "_opp_mode", False) is not True:
                self._quint = load_opportunistic_signal()
                self._opp_mode = True
        elif self._quint is None:
            self._quint = load_insider_signal()
        q = self._quint.reindex(month_ends).ffill()

        if mode == "insider_contrarian":
            eq = pd.Series(0.60, index=month_ends)
            eq[q == 5] = 1.00
            eq[q == 1] = 0.00
            eq[q.isna()] = np.nan
        elif mode == "insider_tilt":
            eq = 0.40 + 0.08 * q
            eq[q.isna()] = np.nan
        elif mode == "insider_opportunistic":
            # Same quintile ladder as contrarian, but on the filtered signal:
            # heavy opportunistic buying -> bullish; none -> bearish.
            eq = pd.Series(0.60, index=month_ends)
            eq[q == 5] = 1.00
            eq[q == 1] = 0.00
            eq[q.isna()] = np.nan
        else:
            raise ValueError(f"Unknown mode: {self.mode}")
        return eq

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        month_ends = prices_m.index

        eq = self._equity_pct_monthly(month_ends)

        eq_t, cs_t = self.funds[0], self.funds[1]
        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        B[eq_t] = eq.fillna(0.0)
        B[cs_t] = 1.0 - B[eq_t]
        # pre-signal: park in cash (never emit equity % before history exists)
        B.loc[eq.isna(), cs_t] = 1.0
        B.loc[eq.isna(), eq_t] = 0.0
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        price_start = px.index[0]
        quint = load_insider_signal()
        sig_start = quint.index[0]
        return max(price_start, sig_start)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        # _ext mode: the runner's panel carries no TBILL column (it is
        # a synthetic series, not a ticker) — build it on the handed
        # index from FRED DTB3 before any leg is selected. Fails loudly
        # if DTB3 is unavailable; never silently degrades to 0% cash.
        if self.funds[1] == "TBILL":
            prices_daily = prices_daily.copy()
            prices_daily["TBILL"] = _synthetic_tbill_prices(prices_daily.index, _load_dtb3())
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        # shift artifact: first rows sum to 0 -> park in cash
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.funds[1]] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Strip on the mode's own fund set only: the runner may hand extra
        # columns (e.g. BIL, kept by row-scoped panel prep), and stripping
        # on those would re-bind an _ext mode to BIL inception.
        cols = [c for c in self.funds if c in S.columns]
        S_clean, _ = self.strip_until_all_tickers_valid(S[cols])
        return self.run_daily_direct(S_clean)


def main():
    import yfinance as yf

    from utils_plotting import compute_stats

    warnings.filterwarnings("ignore")
    for mode in INSIDER_MODE_REGISTRY:
        funds = list(INSIDER_MODE_REGISTRY[mode]["tickers"].values())
        print(f"\n=== {mode} ===")
        px = yf.download(funds, start="2003-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill().dropna()
        algo = InsiderSentiment.from_registry(mode)
        res = algo.run(px)
        B = res.B.fillna(0)
        X = res.X.reindex(B.index)
        eq = (1 + (B * (X - 1)).sum(axis=1).dropna()).cumprod()
        s = compute_stats(eq)
        print(f"  {px.index[0].date()} -> {px.index[-1].date()}")
        print(f"  CAGR {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.2f} / MaxDD {s['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
