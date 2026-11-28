#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: ReSolve Asset Management (2012), "Adaptive Asset Allocation primer"
  - URL: https://www.portfoliodb.com/portfolios/tactical-permanent-portfolio
  - Status: labeled reconstruction
  - What we implemented: Browne 4-asset base; keep assets above 200d MA; inverse-vol risk parity; scale to 7% ann vol on 60d lookback; remainder cash (BIL). Monthly.
  - Our deviations: A2: risk parity = 1/sigma (60d lookback). A3: vol scaling via 60d covariance. A4: trend filter applies to SPY/IEF/GLD; BIL always cash fallback. Card signal snapshot = prior trading day; modeled at month-end (1-day nuanc
  - Validation: Ours 6.22% CAGR / 0.96 Sharpe / -12.3% MaxDD (2008-03-14 to 2026-10-08) vs PortfolioDB 8.37% / 0.57 / -11.1% (57y). 1Y: ours +3.6% (to Sep-2026) vs pub +9.3% (endpoint-sensitive; ours +17.4% to Dec-25, +8.0% to Jun-26). Mechanics verified (realized vol 6.48%,

Created on Fri Oct  9 2026

@author: maulin

TACTICAL PERMANENT PORTFOLIO — PortfolioDB batch
---------------------------------------------------
ReSolve Asset Management's tactical take on Harry Browne's Permanent
Portfolio. Browne's equal-capital 4-asset mix hides a risk imbalance
(equities and gold contribute 5-8x more volatility than Treasuries), so
the tactical version (1) keeps only assets above their 200-day moving
average, (2) sizes survivors by risk parity, and (3) scales the whole
book to a 7% annualized volatility target, holding the remainder in
cash.

Rules (PortfolioDB Technical Notes — FULLY SPECIFIED):
  Rebalance on the last trading day of each month.
  An asset is included only if it closed above its 200-day moving
  average on the prior trading day.
  Surviving assets are weighted by risk parity.
  Portfolio volatility is then computed on a 60-day lookback; if it
  exceeds 7% annualized, the entire portfolio is scaled down
  proportionally and the remainder is held in cash.

CITATIONS:
  - ReSolve Asset Management (2012), "Adaptive Asset Allocation"
    primer — Butler, Philbrick, Gordillo & Asbury.
  - Harry Browne, "Fail-Safe Investing" — the original Permanent
    Portfolio.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/tactical-permanent-portfolio
    (card: 8.37% CAGR, Sharpe 0.57, max DD -11.08% over 57 years;
    trailing 1Y +9.3%; GFC CAGR +8.4%; avg alloc IEF 45.8% /
    SPY 24.1% / BIL 15.1% / GLD 14.9%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead). The card's "prior trading day" signal
    snapshot vs our month-end snapshot is a 1-day difference and is
    not modeled separately.

ASSUMPTIONS (flagged):
  - A1: the four investable legs are SPY (US stocks), IEF
    (intermediate-term Treasury), GLD (gold), with BIL as the cash
    asset — taken from the card's average-allocation table, which lists
    exactly these four.
  - A2: "risk parity" = inverse-volatility weighting, w_i ~ 1/sigma_i,
    with sigma_i the annualized 60-trading-day daily-return std
    (same lookback as the vol target; the card does not specify the
    risk-parity lookback).
  - A3: the 7%-target scaling uses the portfolio's annualized 60-day
    covariance volatility sqrt(w' S w); scale = 0.07/sigma_p when
    sigma_p > 7%, else 1. The card does not name the covariance
    treatment.
  - A4: the 200-day MA trend filter applies to SPY/IEF/GLD; BIL is
    always the cash fallback. If no risk asset qualifies, 100% cash.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 6.22% CAGR / 0.96 Sharpe / -12.3% MaxDD (2008-03-14 to 2026-10-08) vs PortfolioDB 8.37% / 0.57 / -11.1% (57y). 1Y: ours +3.6% (to Sep-2026) vs pub +9.3% (endpoint-sensitive; ours +17.4% to Dec-25

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A2: risk parity = 1/sigma (60d lookback). A3: vol scaling via 60d covariance. A4: trend filter applies to SPY/IEF/GLD; BIL always cash fallback. Card signal snapshot = prior trading day; modeled at month-end (1-day nuance). Replication status: assumed. Key parameters from source: 7%.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TACTICAL PERMANENT PORTFOLIO MODE REGISTRY
# ============================================================
TACTICALPP_MODE_REGISTRY = {
    "tacticalpp_standard": {
        "tickers": {"cash": "BIL"},
        "label": "Tactical Permanent Portfolio (ReSolve, 7% vol target)",
        "funds": ["SPY", "IEF", "GLD"],
        "ma_days": 200,
        "lookback_days": 60,
        "vol_target": 0.07,
        "citation": (
            "ReSolve 2012 via PortfolioDB: 200-day MA filter, "
            "inverse-vol risk parity, 60-day vol scaled to 7%, rest cash"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TacticalPermanentPortfolio": ["tacticalpp_standard"]}


# ============================================================
# TACTICAL PERMANENT PORTFOLIO
# ============================================================
class TacticalPermanentPortfolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TacticalPermanentPortfolio":
        key = mode.lower()

        if key not in TACTICALPP_MODE_REGISTRY:
            raise ValueError(f"Unknown TacticalPP registry mode: {mode}")

        cfg = TACTICALPP_MODE_REGISTRY[key].copy()

        return TacticalPermanentPortfolio(
            funds=cfg["funds"],
            ma_days=cfg["ma_days"],
            lookback_days=cfg["lookback_days"],
            vol_target=cfg["vol_target"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        ma_days=200,
        lookback_days=60,
        vol_target=0.07,
        mode="tacticalpp_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = list(funds)
        self.cash = tickers["cash"]
        self.ma_days = int(ma_days)
        self.lookback_days = int(lookback_days)
        self.vol_target = float(vol_target)
        self.mode = mode

        self.all_assets = list(self.funds) + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = max(self.ma_days, self.lookback_days) + 1
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} daily observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)

        rets_d = px.pct_change(fill_method=None)

        for date in month_ends:
            # 200-day MA trend filter on risk assets (data through date)
            hist = px.loc[:date]
            survivors = []
            for a in self.funds:
                ma = hist[a].rolling(self.ma_days).mean().iloc[-1]
                if pd.notna(ma) and hist[a].iloc[-1] > ma:
                    survivors.append(a)

            row = pd.Series(0.0, index=self.investable)
            if not survivors:
                row[self.cash] = 1.0
                B.loc[date] = row
                continue

            # Inverse-volatility risk parity (60-day lookback)
            look = rets_d.loc[:date].tail(self.lookback_days)
            vols = look[survivors].std() * np.sqrt(252)
            vols = vols.replace(0, np.nan).dropna()
            if vols.empty:
                row[self.cash] = 1.0
                B.loc[date] = row
                continue

            w = (1.0 / vols) / (1.0 / vols).sum()

            # Portfolio vol on the 60-day covariance; scale to target
            cov = look[w.index].cov() * 252.0
            sigma_p = float(np.sqrt(np.dot(w.values, np.dot(cov.values, w.values))))
            scale = 1.0 if sigma_p <= self.vol_target or sigma_p <= 0 else (self.vol_target / sigma_p)

            for a in w.index:
                row[a] = w[a] * scale
            row[self.cash] = 1.0 - scale

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly TacticalPP weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily TacticalPP weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["tacticalpp_standard"]:
        cfg = TACTICALPP_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"] + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TacticalPermanentPortfolio.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
