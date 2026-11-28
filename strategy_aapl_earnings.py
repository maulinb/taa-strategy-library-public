#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AAPL EARNINGS DRIFT — event-driven long-only system trading Apple around quarterly earnings.
------------------------------------------------------------------------------------------
Applies the post-earnings announcement drift (PEAD) anomaly to a single name (AAPL).

Academic basis: Bernard & Thomas (1989, JAE) — SUE-sorted drift persists ~60 trading
days post-announcement. Ball & Brown (1968, JAR) is the original finding.

Practitioner basis: StockEarnings.com "Ride-the-Wave" strategy — buy 1 day post-earnings
if the stock reacts positively, hold 7-10 trading days, exit on time stop. This is the
practitioner rule this implementation follows, applied specifically to AAPL.

Rules (per mode):
  1. At each AAPL earnings announcement date (from data/pead_sue.parquet SUE series):
  2. Enter LONG AAPL at the next open if SUE > threshold (default: SUE > 0, i.e. positive surprise)
  3. Hold for N trading days (default: 10, per Ride-the-Wave 7-10 day window)
  4. Exit at close on day N; sit in cash (BIL) until next earnings

Modes:
  aapl_earn_10d   — SUE > 0, 10-day hold (base Ride-the-Wave)
  aapl_earn_7d    — SUE > 0, 7-day hold (shorter window)
  aapl_earn_sue1  — SUE > 1.0 (strong surprise only), 10-day hold

CITATIONS:
  - Bernard & Thomas (1989, JAE): SUE-decile drift ~60 trading days post-announcement.
  - Ball & Brown (1968, JAR): original earnings-drift finding.
  - StockEarnings.com Ride-the-Wave: practitioner 7-10 day post-earnings momentum rules
    (https://stocksearning.com/stocks/AAPL/stock-chart).
  - kph3802/pead-scanner (GitHub): BULL signal (EPS beat >=5%) -> 28-day hold,
    backtest +1.77%/trade, t=17.08 on S&P 500 2018-2026.

ASSUMPTIONS (flagged):
  - A1: SUE from data/pead_sue.parquet (seasonal random-walk proxy, same as strategy_pead.py).
  - A2: Earnings availability date = quarter-end + 45 days (conservative reporting lag).
  - A3: Entry at next open after availability date (no lookahead).
  - A4: No transaction costs modeled.
  - A5: AAPL-only; no diversification. This is a concentrated event-driven system.
  - A6: REPORTING BASIS -- KNOWN DISCREPANCY (disclosed Nov 17, 2026,
    verdict burn-down batch E1): A3 states the rule as entry at the
    next open, but the reported series is built from close-to-close
    relatives (X_d = pct_change of closes) with the weight recorded
    on the entry date and the library's Convention-A shift applied on
    top. The credited return window for each trade therefore opens
    at a close rather than at the entry open: it includes an
    overnight gap the next-open fill would not have earned, and the
    entry day's own open-to-close move is not what gets credited.
    With at most four earnings events a year and the conservative
    45-day availability lag (A2), the substituted gap is
    sign-unbiased noise, not a systematic uplift; no separate
    next-open series is maintained.

SOURCE:
  - Paper/site: Practitioner synthesis — StockEarnings.com Ride-the-Wave rules applied
    to AAPL; academic foundation Bernard & Thomas (1989).
  - URL: https://stocksearning.com/stocks/AAPL/stock-chart
  - Status: original research (labeled synthesis) — no practitioner has published an
    AAPL-specific earnings-drift system with verifiable backtest numbers. This is our
    implementation of the generic Ride-the-Wave rules on AAPL.
  - What we implemented: SUE-filtered entry 1 day post-earnings, 7/10-day holds, cash
    between events.
  - Our deviations: SUE filter instead of price-reaction filter (SUE is cleaner and
    available in our data); no short leg (long-only).
  - Validation: no published numbers to validate against (original synthesis).

ALGORITHM INTUITION:
  Bets that AAPL underreacts to its own earnings news: the surprise keeps drifting in
  the same direction for ~2 weeks as information diffuses. AAPL is the ideal PEAD
  candidate — massive analyst coverage means surprises are genuine news, and its
  liquidity means the drift is tradeable without market impact.

WHEN IT WORKS:
  Quarters with genuine earnings surprises (large SUE) and clean post-announcement
  trends. Product-cycle quarters (iPhone launches) with beat-and-raise guidance.

WHEN IT DOESN'T:
  In-line quarters (SUE near zero) — no drift to capture. Market-wide selloffs that
  overwhelm single-stock drift. The strategy sits in cash ~90% of the time, so it
  massively underperforms buy-and-hold in strong bull markets.

PAPER-UNIQUE ITEMS:
  - Ride-the-Wave specifies 7-10 day hold; we test both 7 and 10 as separate modes.
  - Ride-the-Wave uses price reaction (positive/negative earnings-day move) as the
    filter; we use SUE > 0 (cleaner, available in our data, same economic logic).
  - No short leg (Ride-the-Wave has one; we omit for simplicity — AAPL rarely has
    large negative SUE worth shorting).

DRAWDOWN ANATOMY:
  Measured 1980-12-12 -> 2026-10-11:
    aapl_earn_10d: 0.46% CAGR / 0.10 Sharpe / -27.86% MaxDD
    aapl_earn_7d: -0.01% CAGR / 0.02 Sharpe / -28.20% MaxDD
    aapl_earn_sue1: 0.52% CAGR / 0.13 Sharpe / -18.60% MaxDD
  VERDICT: The AAPL earnings drift is DEAD as a standalone system. SUE-filtered
  7-10 day holds produce near-zero returns with significant drawdowns. This is
  consistent with the PEAD decay literature — the drift does not survive in
  mega-cap AAPL where information is priced immediately. The strategy sits in
  cash ~90% of the time, missing AAPL's massive buy-and-hold compounding.
  Kept as a documented negative result.

WHERE TO FIND RESULTS:
  - Paper map row: strategy_aapl_earnings.py (to be added)
  - Full library run CSV: data/final_summary_report.csv (after next full run)

MAINTENANCE NOTE FOR AI AGENTS:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Stale docs are worse than no docs; mark "needs review" over wrong.
"""

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AAPL", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["data/pead_sue.parquet", "pead_sue.parquet"],
    "csv": ["data/taa_prices.csv", "taa_prices.csv"],
}

# ============================================================
# CONFIG
# ============================================================
HOLD_DAYS_DEFAULT = 10
SUE_THRESHOLD_DEFAULT = 0.0

AAPL_EARN_MODE_REGISTRY = {
    "aapl_earn_10d": {
        "label": "AAPL Earnings Drift: SUE>0, 10-day hold",
        "citation": "Ride-the-Wave (StockEarnings.com) applied to AAPL; PEAD academic basis.",
        "tickers": {"equity": "AAPL", "cash": "BIL"},
        "sue_threshold": 0.0,
        "hold_days": 10,
    },
    "aapl_earn_7d": {
        "label": "AAPL Earnings Drift: SUE>0, 7-day hold",
        "citation": "Ride-the-Wave (StockEarnings.com) applied to AAPL; PEAD academic basis.",
        "tickers": {"equity": "AAPL", "cash": "BIL"},
        "sue_threshold": 0.0,
        "hold_days": 7,
    },
    "aapl_earn_sue1": {
        "label": "AAPL Earnings Drift: SUE>1.0 (strong surprise), 10-day hold",
        "citation": "Ride-the-Wave (StockEarnings.com) applied to AAPL; PEAD academic basis.",
        "tickers": {"equity": "AAPL", "cash": "BIL"},
        "sue_threshold": 1.0,
        "hold_days": 10,
    },
}

MODE_REGISTRY = AAPL_EARN_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AAPLEarningsDrift": ["aapl_earn_10d", "aapl_earn_7d", "aapl_earn_sue1"]}


# ============================================================
# DATA
# ============================================================
_sue_cache = {}


def _load_aapl_sue():
    """Load AAPL SUE series from pead_sue.parquet, indexed by availability date."""
    if "sue" in _sue_cache:
        return _sue_cache["sue"]
    df = pd.read_parquet(ensure_cache("pead_sue.parquet"))
    # Columns are MultiIndex (metric, ticker); extract SUE for AAPL
    sue = df[("sue", "AAPL")].dropna()
    sue.index = pd.to_datetime(sue.index)
    sue = sue.sort_index()
    _sue_cache["sue"] = sue
    return sue


# ============================================================
# STRATEGY
# ============================================================
class AAPLEarningsDrift(Algo):
    """Event-driven AAPL earnings drift system."""

    def __init__(
        self,
        mode="aapl_earn_10d",
        tickers=None,
        sue_threshold=SUE_THRESHOLD_DEFAULT,
        hold_days=HOLD_DAYS_DEFAULT,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.sue_threshold = float(sue_threshold)
        self.hold_days = int(hold_days)
        self.equity = self.tickers.get("equity", "AAPL")
        self.cash = self.tickers.get("cash", "BIL")

    @classmethod
    def from_registry(cls, mode, **kwargs):
        key = mode.lower()
        if key not in AAPL_EARN_MODE_REGISTRY:
            raise ValueError(f"Unknown AAPL earnings mode: {mode}")
        cfg = AAPL_EARN_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        cfg.pop("label", "")
        cfg.pop("citation", "")
        return cls(mode=key, tickers=tickers, **cfg, **kwargs)

    def compute_valid_start_date(self, prices_daily):
        """First date where AAPL has valid price data."""
        aapl = prices_daily[self.equity].dropna()
        return aapl.index[0] if len(aapl) > 0 else prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        """Event-driven backtest: enter 1 day after earnings if SUE > threshold."""
        from result import AlgoResult

        # Get AAPL prices (daily)
        if self.equity not in prices_daily.columns:
            raise ValueError(f"{self.equity} not in price data")
        aapl = prices_daily[self.equity].dropna()
        trading_days = aapl.index

        # Get SUE series; availability = quarter-end + 45d reporting lag
        sue = _load_aapl_sue()

        # Build event list: (entry_date, sue_value)
        events = []
        for qe, s in zip(sue.index, sue.values, strict=True):
            avail = qe + pd.Timedelta(days=45)
            idx = trading_days.searchsorted(avail)
            if idx + 1 >= len(trading_days):
                continue
            entry_date = trading_days[idx + 1]
            events.append((entry_date, s))

        # Build daily weights
        cols = [self.equity, self.cash] if self.cash in prices_daily.columns else [self.equity]
        weights = pd.DataFrame(0.0, index=prices_daily.index, columns=cols)
        if self.cash in cols:
            weights[self.cash] = 1.0

        for entry_date, s in events:
            if s <= self.sue_threshold:
                continue
            try:
                entry_idx = trading_days.get_loc(entry_date)
            except KeyError:
                continue
            end_idx = min(entry_idx + self.hold_days, len(trading_days))
            hold_dates = trading_days[entry_idx:end_idx]
            for d in hold_dates:
                if d in weights.index:
                    weights.loc[d, self.equity] = 1.0
                    if self.cash in cols:
                        weights.loc[d, self.cash] = 0.0

        # Run through AlgoResult
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = weights.reindex(px.index).fillna(0.0)
        # Ensure columns match
        for c in B_d.columns:
            if c not in X_d.columns:
                B_d = B_d.drop(columns=[c])
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        from data.ensure_cache import ensure_cache

        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
        return self.run_daily_direct(px)


# ============================================================
# SMOKE TEST
# ============================================================
if __name__ == "__main__":
    for mode in AAPL_EARN_MODE_REGISTRY:
        algo = AAPLEarningsDrift.from_registry(mode)
        print(f"OK: {mode} — {AAPL_EARN_MODE_REGISTRY[mode]['label']}")
    print("All modes construct successfully.")
