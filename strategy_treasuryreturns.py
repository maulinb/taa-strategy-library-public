#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Baltussen, Martens & Penninga (—), "Predicting Bond Returns: 70 Years of International Evidence (ETF implementation 2020)"
  - URL: https://bestfolio.app/strategies/predicting-treasury
  - Status: labeled reconstruction
  - What we implemented: 4 z-scored signals (yield spread, bond trend, inverted equity/commodity returns) averaged → w_IEF=(avg+1)/2, rest BIL.
  - Our deviations: Yield proxy = 10Y-3M term-spread z-score assumed; bond trend = sign(12m IEF) assumed; commodity leg = ^SPGSCI assumed; remainder→BIL assumed.
  - Validation: Ours 2.95%/0.70/-10.14% (2007-05-31→2026-10-12; re-run 2026-10-12 after Convention-A timing fix) vs card: Card: 4.6% CAGR / -10.4% DD from 1988 (stand-ins); ours real-data only (120m z needs ^SPGSCI from 1998)

Created on Fri Oct  9 2026

@author: maulin

PREDICTING US TREASURY RETURNS — BestFolio new-research batch
---------------------------------------------------------------
ETF implementation of the four-signal bond-timing ensemble from
Baltussen, Martens & Penninga's "Predicting Bond Returns: 70 Years of
International Evidence". Each month, four z-scored signals are averaged
and mapped to a continuous allocation between IEF (intermediate
Treasuries) and T-bills (BIL):

  w_IEF = (avg_signal + 1) / 2 ;  w_BIL = 1 - w_IEF

The four signals (positive = bullish for bonds):
  1. Yield proxy   : z-score of the 10Y-3M term spread, 120m rolling
  2. Bond trend    : binary +1/-1 (sign of trailing 12m IEF return)
  3. Inverted equity returns    : -z(12m SPY return, 120m), clipped [-1,1]
  4. Inverted commodity returns : -z(12m commodity return, 120m), clipped [-1,1]

Rules (from the BestFolio strategy card, verified Oct 9 2026):
  "Compute 4 z-scored signals from ETF returns (120-month rolling window);
   Bond trend is binary (+1/-1); other 3 are continuous z-scores clipped
   to [-1, +1]; Average all 4 signals; map to continuous bond allocation:
   (avg + 1) / 2; Allocate [remainder to T-bills]." Monthly rebalance.

CITATIONS:
  - Baltussen, Martens & Penninga, "Predicting Bond Returns: 70 Years of
    International Evidence" (paper); ETF implementation 2020-06-19.
  - BestFolio strategy card:
    https://bestfolio.app/strategies/predicting-treasury
  - Batch post: https://bestfolio.app/blog/six-new-strategies-august-2026

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ASSUMPTIONS (flagged — card does not specify):
  - A1: "yield proxy" = z-score of the 10Y-3M Treasury term-spread *level*
    (FRED DGS10 minus DGS3MO, month-end), 120-month rolling. Positive
    spread -> positive signal (term premium predicts bond returns).
  - A2: "bond trend" binary = sign of the trailing 12-month IEF total
    return (>= 0 -> +1, else -1).
  - A3: the z-scored return signals use trailing 12-month total returns,
    z-scored over a 120-month rolling window.
  - A4: commodity leg = ^SPGSCI (S&P GSCI excess-return index, from 1998);
    the card's backtest starts 1988 via stand-ins we do not replicate.
  - A5: "Allocate…" (card text truncated) = remainder to BIL (T-bills).

ALGORITHM INTUITION:
  Bets that bond returns are forecastable from carry (term/credit spreads), trend (bond momentum), or equity-gated regimes (flight-to-safety). Duration is the lever: long duration when conditions favor bonds, short when they don't.

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress. Validated: Ours ?/0.69/? (2007-05-31→2026-10-08) vs card: Card: 4.6% CAGR / -10.4% DD from 1988 (stand-ins); ours real-data only (120m z needs ^SPGSCI from 1998)

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Yield proxy = 10Y-3M term-spread z-score assumed; bond trend = sign(12m IEF) assumed; commodity leg = ^SPGSCI assumed; remainder→BIL assumed. Replication status: assumed.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY", "^SPGSCI"],
    "fmp": [],
    "fred": ["DGS10", "DGS3MO"],
    "parquet": [],
    "csv": ["data/treasury_inputs.csv"],
}

# ============================================================
# TREASURY-RETURNS MODE REGISTRY
# ============================================================
TREASURYRET_MODE_REGISTRY = {
    "treasury_4signal": {
        "tickers": {"bond_asset": "IEF", "cash_asset": "BIL", "equity_asset": "SPY", "commodity_asset": "^SPGSCI"},
        "label": "Predicting US Treasury Returns (4-signal ensemble)",
        "zscore_window": 120,
        "trend_months": 12,
        "citation": (
            "Baltussen, Martens & Penninga (2020); 4 z-scored signals "
            "(yield proxy, bond trend +/-1, inverted equity, inverted "
            "commodity), avg -> w_IEF = (avg+1)/2, rest BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TreasuryReturns": ["treasury_4signal"]}


def _zscore(s: pd.Series, window: int) -> pd.Series:
    mu = s.rolling(window, min_periods=window).mean()
    sd = s.rolling(window, min_periods=window).std()
    return (s - mu) / sd


def load_treasury_inputs(tickers, cache_path="data/treasury_inputs.csv"):
    """Build the monthly signal panel: term spread (FRED) + ETF returns.

    Returns a month-end DataFrame with columns: spread, ief, spy, gsci.
    Tickers come from the registry's "tickers" roles (bond/equity/commodity
    legs); the cached CSV (if present) is used as-is.
    """
    if os.path.exists(cache_path):
        df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index)
        return df

    from pandas_datareader import data as pdr

    dgs10 = pdr.DataReader("DGS10", "fred", "1985-01-01").iloc[:, 0]
    dgs3m = pdr.DataReader("DGS3MO", "fred", "1985-01-01").iloc[:, 0]
    spread = month_end(dgs10 - dgs3m, "last").rename("spread")

    px = yf.download(
        [tickers["bond_asset"], tickers["equity_asset"], tickers["commodity_asset"], tickers["cash_asset"]],
        start="1995-01-01",
        auto_adjust=True,
        progress=False,
    )["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px_m = month_end(px[px.notna().any(axis=1)], "last").rename(
        columns={tickers["bond_asset"]: "ief", tickers["equity_asset"]: "spy", tickers["commodity_asset"]: "gsci"}
    )[["ief", "spy", "gsci"]]

    df = pd.concat([spread, px_m], axis=1).sort_index()
    df.to_csv(cache_path)
    return df


# ============================================================
# PREDICTING US TREASURY RETURNS
# ============================================================
class TreasuryReturns(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TreasuryReturns":
        key = mode.lower()

        if key not in TREASURYRET_MODE_REGISTRY:
            raise ValueError(f"Unknown TreasuryReturns registry mode: {mode}")

        cfg = TREASURYRET_MODE_REGISTRY[key].copy()

        return TreasuryReturns(
            zscore_window=cfg["zscore_window"],
            trend_months=cfg["trend_months"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        zscore_window=120,
        trend_months=12,
        mode="treasury_4signal",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=zscore_window + 13, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.bond_asset = tickers["bond_asset"]
        self.cash_asset = tickers["cash_asset"]
        self.equity_asset = tickers["equity_asset"]
        self.commodity_asset = tickers["commodity_asset"]
        self.zscore_window = int(zscore_window)
        self.trend_months = int(trend_months)
        self.mode = mode

        self.investable = sorted({self.bond_asset, self.cash_asset})
        self._start_date = None

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        panel = load_treasury_inputs(self.config["tickers"])
        W = self.zscore_window
        M = self.trend_months

        # 1. Yield proxy: z-score of the term-spread level (A1)
        s_yield = _zscore(panel["spread"], W).clip(-1, 1)

        # 2. Bond trend: binary +1/-1 on trailing 12m IEF return (A2)
        r_ief = panel["ief"].pct_change(M)
        s_trend = pd.Series(np.where(r_ief >= 0, 1.0, -1.0), index=r_ief.index).where(r_ief.notna())

        # 3/4. Inverted equity / commodity: -z(12m return), clipped (A3, A4)
        s_eq = (-_zscore(panel["spy"].pct_change(M), W)).clip(-1, 1)
        s_cm = (-_zscore(panel["gsci"].pct_change(M), W)).clip(-1, 1)

        sig = pd.concat([s_yield, s_trend, s_eq, s_cm], axis=1)
        # All 4 signals are required — no partial-signal months.
        sig = sig.dropna()
        avg = sig.mean(axis=1)
        w_bond = ((avg + 1.0) / 2.0).clip(0, 1)

        B = pd.DataFrame(0.0, index=w_bond.dropna().index, columns=self.investable)
        B[self.bond_asset] = w_bond.dropna()
        B[self.cash_asset] = 1.0 - B[self.bond_asset]

        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        B = self._compute_monthly_weights(prices_daily)
        if B.empty:
            raise ValueError("No valid Treasury-returns signals in sample.")

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)
        first_signal = B.index[0]
        # start at the later of: first valid signal, all prices valid
        first_px = max(prices_m[a].dropna().index[0] for a in self.investable)
        return max(first_signal, first_px)

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily TreasuryReturns weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["treasury_4signal"]:
        cfg = TREASURYRET_MODE_REGISTRY[mode]
        tk = cfg["tickers"]
        tickers = sorted({tk["bond_asset"], tk["cash_asset"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TreasuryReturns.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | window {equity.index[0].date()} "
            f"-> {equity.index[-1].date()}"
        )


if __name__ == "__main__":
    main()
