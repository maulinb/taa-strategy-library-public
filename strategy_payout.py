#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NET PAYOUT YIELD — aggregate corporate payout as a market-timing signal.
-------------------------------------------------------------------------
Academic basis: Boudoukh, Michaely, Richardson & Roberts (2007, Journal of
Finance) — "On the Importance of Measuring Payout Yield: Implications for
Asset Pricing."

  Net Payout Yield = (dividends + repurchases - issuances) / market cap

Boudoukh et al. show that total payout yield (div + buybacks) beats dividend
yield alone, and netting out issuance improves it further. High aggregate net
payout yield -> management thinks stocks are cheap -> bullish for forward
market returns.

Signal construction:
  1. Per S&P 500 constituent, quarterly from FMP cash-flow statements:
       dividends paid + repurchase of common stock - issuance of common stock
     scaled by quarter-end market cap.
  2. Cap-weighted aggregate across constituents -> market net payout yield.
  3. Rank current quarter into terciles vs trailing 40 quarters (10y).
  4. 1-quarter lag (10-Q filing lag; conservative).

Modes:
  payout_timing: top tercile -> 100% SPY; bottom tercile -> 50% SPY/50% BIL;
                 middle tercile -> 80% SPY / 20% BIL.

CITATIONS:
  - Boudoukh, Michaely, Richardson & Roberts (2007, JF).

ASSUMPTIONS (flagged):
  - A1: Cap-weighted aggregation (matches Boudoukh et al. market-level
    construction).
  - A2: Tercile cutoffs vs trailing 16 quarters (4y); no lookahead
    (expanding window after the first 16 quarters). 10y infeasible —
    FMP quarterly cash-flow history covers ~5y.
  - A3: 1-quarter lag after quarter-end covers 10-Q filing deadlines
    (40 days for large filers; conservative). FIX 2026-10-12: the tercile
    is ffill-reindexed (not exact-reindexed) onto trading month-ends —
    ~2/7 of quarter-ends fall on weekends and their signals were silently
    dropped, leaving a stale tercile; now they take effect at the next
    trading month-end (no lookahead; weekend signals land one month late).
  - A4: Buybacks collapse in crashes (2008, 2020) — this is a slow
    valuation overlay, NOT a crash trigger. Do not expect drawdown
    protection.
  - A5: Historical market caps via price-ratio method: mktcap(t) =
    mktcap(now) x price(t)/price(now). FMP's historical-market-cap
    endpoint returns only ~3 months; this extends it. Assumes shares
    outstanding roughly constant (ignores buyback-driven shrink —
    conservative, understates past yields slightly).
  - A6: Mode and thresholds are OUR SPEC (Boudoukh et al. studied return
    predictability, not a trading rule).
  - A7: month-end signals, next-month application, no lookahead.

SOURCE:
  - Paper/site: Boudoukh, Michaely, Richardson & Roberts (2007), "On the Importance of Measuring Payout Yield: Implications for Asset Pricing" (Journal of Finance)
  - URL: https://doi.org/10.1111/j.1540-6261.2007.01216.x
  - Status: verified academic basis; trading rule is OUR SPEC (labeled)
  - What we implemented: Quarterly market-wide net payout yield (dividends + repurchases - issuances, scaled by market cap, cap-weighted across S&P 500 constituents from FMP cash-flow statements), ranked into terciles vs trailing 16 quarters, applied with a 1-quarter lag. Top tercile -> 100% SPY; middle -> 80/20; bottom -> 50/50 SPY/BIL.
  - Our deviations: Tercile cutoffs vs 16Q not 40Q (FMP history ~5y); price-ratio historical market caps (A5); mode thresholds are our spec, not from the paper.
  - Validation: Paper documents return predictability (no strategy backtest to match); our rule is sanity-checked as a slow valuation overlay.

ALGORITHM INTUITION:
  Bets that aggregate corporate payout reveals management's view of value: when companies return lots of cash net of issuance, they think their stock is cheap — historically a bullish forward-return signal (Boudoukh et al.). The tercile ranking turns a slow-moving valuation ratio into a three-state equity dial: full risk when payout is rich, half risk when it's thin.

WHEN IT WORKS:
  As a slow valuation overlay — high payout yields have preceded strong multi-year returns (post-2009, when buybacks resumed aggressively). Works as a complement to faster signals, adding a value anchor to momentum-heavy blends.

WHEN IT DOESN'T:
  Buybacks collapse in crashes (2008, 2020), so the signal goes quiet exactly when you'd want guidance — and the 1-quarter lag means it can't react to fast regime changes. Secular trends in payout policy (the buyback era) can also strand the tercile cutoffs: what was "high" in 2005 is normal in 2025.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 16Q (not 40Q) trailing window; price-ratio historical market caps; the entire trading rule (terciles -> allocations) is our spec — the paper studies predictability, not a rule. Replication status: academic basis verified; rule labeled original. Key parameters from source: net payout yield definition (div + buybacks - issuance).

DRAWDOWN ANATOMY:
  - Episode: 2008-2009: signal went silent into the crash
    Cause: buyback collapse (the signal's input vanished)
    Mechanism: Companies slashed buybacks to preserve cash, so net payout yield — the bullish input — collapsed for mechanical, not valuation, reasons. The tercile ranking became noise driven by issuance, and the 1-quarter lag left the strategy at its pre-crash equity stance through the worst months.
    Recovery: As buybacks resumed in 2009-2010, the signal re-anchored.
    Lesson: Payout-based signals are procyclical inputs — they fail exactly when valuation signals are most needed. Never use as a standalone hedge.
    [inferred from construction and A4; needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/payout_cache.csv (FMP payout source data)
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
import warnings

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
# The payout signal is read from the builder-produced CSV cache (FMP-sourced
# upstream); the strategy itself never calls FMP.
DATA_SOURCES = {
    "yahoo": ["SPY", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["payout_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CACHE = ensure_cache("payout_cache.csv")

Q_HISTORY = 16  # trailing quarters for tercile ranking (4y; FMP quarterly
# cash-flow history is ~5y max, so 10y is infeasible; labeled A2)


# ============================================================
# MODE REGISTRY
# ============================================================
PAYOUT_MODE_REGISTRY = {
    "payout_timing": {
        "label": "Payout timing (top tercile->100% SPY, bottom->50/50, mid->80/20)",
        # Per-algorithm ticker roles — the single place to update tickers.
        # "funds" stays the role-less universe list (never merged here).
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "funds": ["SPY", "BIL"],
        "citation": ("Boudoukh et al. (2007, JF): net payout yield predicts market returns; tercile rule OUR SPEC."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PayoutTiming": ["payout_timing"]}


# ============================================================
# SIGNAL
# ============================================================
def load_payout_signal():
    """Market-wide net payout yield per quarter -> monthly tercile signal.

    Returns Series indexed by month-end with the tercile (1-3) of aggregate
    net payout yield, lagged 1 quarter after quarter-end.
    """
    # CACHE is guaranteed present: ensure_cache() at module import generates
    # it via data/pull_payout.py when missing.
    df = pd.read_csv(CACHE)
    df = df.dropna(subset=["year", "quarter", "net_payout_yield"])
    df["year"] = df["year"].astype(int)
    df["quarter"] = df["quarter"].astype(int)
    cur_year = pd.Timestamp.now().year
    df = df[(df["year"] >= 2000) & (df["year"] <= cur_year)]
    df = df[(df["quarter"] >= 1) & (df["quarter"] <= 4)]
    df = df.sort_values(["year", "quarter"]).reset_index(drop=True)

    # Quarter-end month -> signal available end of next quarter (1Q lag)
    q_end_month = {1: 3, 2: 6, 3: 9, 4: 12}
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["quarter"].map(q_end_month).astype(str).str.zfill(2) + "-01"
    ) + pd.offsets.MonthEnd(0)
    df["sig_date"] = df["date"] + pd.offsets.MonthEnd(3)
    df = df.set_index("sig_date").sort_index()

    # Expanding-window tercile vs trailing Q_HISTORY quarters
    terc = pd.Series(index=df.index, dtype=float)
    npy = df["net_payout_yield"]
    for i in range(len(df)):
        if i < Q_HISTORY:
            continue
        window = npy.iloc[i - Q_HISTORY : i]
        cur = npy.iloc[i]
        p = (window <= cur).mean()
        terc.iloc[i] = 1 if p < 1 / 3 else (3 if p >= 2 / 3 else 2)
    terc = terc.dropna()
    return terc


# ============================================================
# STRATEGY
# ============================================================
class PayoutTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PayoutTiming":
        key = mode.lower()
        if key not in PAYOUT_MODE_REGISTRY:
            raise ValueError(f"Unknown PayoutTiming registry mode: {mode}")
        cfg = PAYOUT_MODE_REGISTRY[key].copy()
        return PayoutTiming(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="payout_timing", config=None, **kwargs):
        super().__init__(min_history_months=0, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.funds = list(funds)
        if len(self.funds) != 2:
            raise ValueError("PayoutTiming needs exactly [equity, cash] funds.")
        self.mode = mode
        self.investable = list(self.funds)
        self._terc = None

    def _equity_pct_monthly(self, month_ends: pd.DatetimeIndex) -> pd.Series:
        if self._terc is None:
            self._terc = load_payout_signal()
        # ffill reindex (not exact reindex): ~2/7 of quarter-end sig_dates
        # fall on weekends and would otherwise be silently dropped, leaving
        # the strategy on a stale tercile. The signal is still never used
        # before its sig_date (no lookahead). (Fixed 2026-10-12 audit.)
        t = self._terc.reindex(month_ends, method="ffill")

        eq = pd.Series(0.80, index=month_ends)  # middle tercile default
        eq[t == 3] = 1.00  # top tercile: high payout -> bullish
        eq[t == 1] = 0.50  # bottom tercile: low payout -> cautious
        eq[t.isna()] = np.nan
        return eq

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        month_ends = prices_m.index

        eq = self._equity_pct_monthly(month_ends)

        eq_t, cs_t = self.equity, self.cash
        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        B[eq_t] = eq.fillna(0.0)
        B[cs_t] = 1.0 - B[eq_t]
        B.loc[eq.isna(), cs_t] = 1.0
        B.loc[eq.isna(), eq_t] = 0.0
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        price_start = px.index[0]
        terc = load_payout_signal()
        sig_start = terc.index[0]
        return max(price_start, sig_start)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    import yfinance as yf

    from utils_plotting import compute_stats

    warnings.filterwarnings("ignore")
    for mode in PAYOUT_MODE_REGISTRY:
        funds = PAYOUT_MODE_REGISTRY[mode]["funds"]
        print(f"\n=== {mode} ===")
        try:
            px = yf.download(funds, start="2003-01-01", auto_adjust=True, progress=False)["Close"]
        except Exception as e:
            print(f"  price download failed: {e}")
            continue
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill().dropna()
        algo = PayoutTiming.from_registry(mode, funds=funds)
        res = algo.run(px)
        B = res.B.fillna(0)
        X = res.X.reindex(B.index)
        eq = (1 + (B * (X - 1)).sum(axis=1).dropna()).cumprod()
        s = compute_stats(eq)
        print(f"  {px.index[0].date()} -> {px.index[-1].date()}")
        print(f"  CAGR {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.2f} / MaxDD {s['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
