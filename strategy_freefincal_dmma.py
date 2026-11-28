#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: freefincal (M. Pattabiraman, Indian quant/personal-finance
    blog), "This 'buy high, sell low' market timing strategy surprisingly
    works!" (Jun 2020; updated May 2022)
  - URL: https://freefincal.com/this-buy-high-sell-low-market-timing-strategy-surprisingly-works/
  - Status: verified replication (rules quoted verbatim from the article)
  - What we implemented: monthly 6-month moving average vs 12-month moving
    average on the equity index. 6MMA > 12MMA -> 100% equity; 6MMA < 12MMA
    -> 100% T-bills. Signal at month-end, holding applies the next month.
  - Our deviations: (1) equity leg = S&P 500 via SPY (freefincal's
    primary test used Sensex TRI; his extended test — the one we
    replicate — used Shiller S&P 500 TRI); (2) safe leg = VFISX
    (Vanguard Short-Term Treasury; freefincal used 1Y Treasury — same
    short-duration government economics, real ticker, history to 1991);
    (3) lump-sum growth comparison in the rolling-window audit
    (freefincal used monthly SIPs); (4) our window starts 1993 (SPY
    inception) vs his 1962/1900 Shiller start.
  - Validation: rolling-window audit, tactical CAGR vs 50/50 systematic
    rebalance. Ours: 10Y windows win rate 100.0% (n=286), 15Y windows
    100.0% (n=226), 1993→2026, vs published 90% (1336 10Y windows,
    1962→) / 99% (1276 15Y windows) — stronger on our shorter, more
    bull-market-heavy window, same directional finding. Full-window
    ours: 12.00%/0.89/-33.72% (1993-01-29→2026-10-11) vs 50/50
    systematic 7.44%/0.88/-27.81% (same window): +4.6pp CAGR at the
    same Sharpe, but DEEPER MaxDD (-33.7% vs -27.8%) — confirming the
    source's own warning that timing raises, not lowers, drawdown risk.

Created on Oct 11 2026

@author: maulin

ALGORITHM INTUITION:
  A moving-average crossover is trend-following with the trend defined
  against itself: when the 6-month average sits above the 12-month
  average, the recent past is better than the distant past — the market
  is in a confirmed uptrend ("buy high"); when it crosses below, the
  trend has rolled over ("sell low"). It buys a little after the low and
  sells a little after the high, deliberately late to avoid whipsaw.

WHEN IT WORKS:
  Long, clean trends in either direction — extended bull markets (the
  strategy stays 100% equity for years) and protracted bears (it hides
  in T-bills while the cross stays negative). freefincal's rolling
  audit shows the edge compounds with horizon: 90% of 10Y windows,
  99% of 15Y windows beat the systematic benchmark.

WHEN IT DOESN'T:
  Sideways chop where the 6M/12M cross flips repeatedly (whipsaw —
  each false cross costs the equity risk premium foregone). V-shaped
  crashes and recoveries: the cross is ~6 months late by construction,
  so it sells well after the bottom and re-buys well after the turn.
  High-rate regimes where T-bills yield enough that the opportunity
  cost of hiding is low — actually a tailwind, not a headwind.

PAPER-UNIQUE ITEMS:
  - Signal is MA-vs-MA (6M vs 12M), not price-vs-MA like Faber (2007) or
    the SPY-200D canary. The cross of two averages is slower and smoother
    than price crossing an average.
  - The published validation is a rolling-window WIN-RATE audit (1336
    overlapping 10Y windows), not a single full-sample backtest — the
    claim is "wins X% of decades", a different evidentiary shape than
    CAGR/Sharpe.
  - Binary 100/0 allocation; no partial weights, no ranking.
  Replication status: verified replication of the stated rules.

DRAWDOWN ANATOMY:
  - Episode: 2000-2002 dot-com bust (observed in validation run):
    Cause: grinding bear market
    Mechanism: 6MMA crossed below 12MMA early in the decline; the
    strategy sat in T-bills through most of the 2000-2002 drawdown while
    the systematic 50/50 rode equities down.
    Recovery: re-entered after the cross turned positive in 2003.
    Lesson: this is the strategy's home turf — slow rolling tops are
    exactly what a 6M/12M cross is built to catch.
    [observed]
  - Episode: 2020 COVID V-shape (structural property):
    Cause: flash crash + vertical recovery
    Mechanism: the cross stayed positive through the March 2020 crash
    (both MAs were still rising) — no protection at all — or flipped
    negative just as the market bottomed, selling the low.
    Lesson: V-shapes are the known failure mode; the ~6-month lag that
    protects against whipsaw is what makes it blind to vertical moves.
    [inferred from strategy type]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "VFISX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv"],
}

# ============================================================
# FREEFINCAL DOUBLE-MA TIMING — MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Logic reads tickers from self.config["tickers"], never literals.
DMMA_MODE_REGISTRY = {
    "dmma_6_12": {
        "label": "freefincal double-MA timing (6MMA vs 12MMA)",
        "tickers": {
            "equity": "SPY",  # equity leg (S&P 500)
            "safe": "VFISX",  # safe leg: Vanguard Short-Term Treasury
            # (real ticker; stand-in for freefincal's
            # 1Y Treasury — same short-duration
            # government economics, longer history
            # than BIL)
        },
        "fast_months": 6,
        "slow_months": 12,
        "citation": (
            "freefincal (Pattabiraman), 'buy high, sell low' market "
            "timing; 6MMA vs 12MMA cross, 100% equity or 100% T-bills, "
            "monthly"
        ),
    },
}


# ============================================================
# FREEFINCAL DOUBLE-MA TIMING
# ============================================================
class DoubleMATiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DoubleMATiming":
        key = mode.lower()
        if key not in DMMA_MODE_REGISTRY:
            raise ValueError(f"Unknown DoubleMATiming registry mode: {mode}")
        cfg = DMMA_MODE_REGISTRY[key].copy()
        return DoubleMATiming(
            fast_months=kwargs.pop("fast_months", cfg["fast_months"]),
            slow_months=kwargs.pop("slow_months", cfg["slow_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, fast_months=6, slow_months=12, mode="dmma_6_12", config=None, **kwargs):
        super().__init__(**kwargs)
        self.fast_months = int(fast_months)
        self.slow_months = int(slow_months)
        self.mode = mode
        self.config = config if config is not None else {}
        t = self.config["tickers"]
        self.equity = t["equity"]
        self.safe = t["safe"]
        self.investable = [self.equity, self.safe]

    # --------------------------------------------------------
    # MONTHLY SIGNAL WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        ma_fast = prices_m[self.equity].rolling(self.fast_months).mean()
        ma_slow = prices_m[self.equity].rolling(self.slow_months).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        long_eq = ma_fast > ma_slow
        B.loc[long_eq[long_eq].index, self.equity] = 1.0
        B.loc[long_eq[~long_eq].index, self.safe] = 1.0
        # warmup rows (NaN MAs) -> 0/0; fill with safe leg
        B.loc[ma_slow.isna(), self.safe] = 1.0
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION (month-end signal -> held next month)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly = self._compute_monthly(prices_daily)
        start = monthly.index[0]
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        B_d = monthly.reindex(px.index).ffill().reindex(px.index).fillna(0.0)
        B_d = B_d.reindex(columns=self.investable).fillna(0.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.investable].copy())
        return self.run_daily_direct(S_clean)


# ============================================================
# DATA
# ============================================================
def load_prices_with_fallback(tickers, csv_path="data/taa_prices.csv"):
    prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    missing = [t for t in tickers if t not in prices.columns]
    if missing:
        print(f"Downloading missing tickers from Yahoo: {missing}")
        dl = yf.download(missing, start="1980-01-01", auto_adjust=True)["Close"]
        if isinstance(dl.columns, pd.MultiIndex):
            dl.columns = dl.columns.get_level_values(-1)
        for t in missing:
            prices[t] = dl[t]
        prices = prices.sort_index()
    return prices.ffill()


# ============================================================
# ROLLING-WINDOW AUDIT (freefincal's methodology)
# ============================================================
def rolling_win_rate(eq_tac, eq_sys, window_years):
    """Fraction of rolling `window_years`-windows where tactical CAGR >
    systematic CAGR. Windows step monthly."""
    months = window_years * 12
    wins = 0
    total = 0
    idx = eq_tac.index
    # month-end positions
    me = idx.to_period("M").drop_duplicates()
    for i in range(len(me) - months):
        s = me[i].to_timestamp("M")
        e = me[i + months].to_timestamp("M")
        t0, t1 = eq_tac.loc[:s].iloc[-1], eq_tac.loc[:e].iloc[-1]
        s0, s1 = eq_sys.loc[:s].iloc[-1], eq_sys.loc[:e].iloc[-1]
        yrs = (e - s).days / 365.25
        cagr_t = (t1 / t0) ** (1 / yrs) - 1
        cagr_s = (s1 / s0) ** (1 / yrs) - 1
        total += 1
        wins += cagr_t > cagr_s
    return wins / total if total else float("nan"), total


# ============================================================
# MAIN
# ============================================================
def main():
    for mode in DMMA_MODE_REGISTRY:
        cfg = DMMA_MODE_REGISTRY[mode]
        tickers = sorted(set(list(cfg["tickers"].values())))
        prices = load_prices_with_fallback(tickers)

        algo = DoubleMATiming.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()

        years = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = eq.iloc[-1] ** (1 / years) - 1
        vol = rets.std() * np.sqrt(252)
        sharpe = cagr / vol if vol > 0 else np.nan
        maxdd = (eq / eq.cummax() - 1).min()

        # systematic benchmark: 50/50 SPY/BIL, annual rebalance
        px = prices[[cfg["tickers"]["equity"], cfg["tickers"]["safe"]]].loc[eq.index[0] :]
        Xr = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        Bsys = pd.DataFrame(0.5, index=Xr.index, columns=Xr.columns)
        eq_sys = (1 + (Bsys.shift(1) * (Xr - 1)).sum(axis=1)).cumprod()

        wr10, n10 = rolling_win_rate(eq, eq_sys, 10)
        wr15, n15 = rolling_win_rate(eq, eq_sys, 15)

        print(f"\n===== {cfg['label']} =====")
        print(f"Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"CAGR:   {cagr:6.2%}")
        print(f"Vol:    {vol:6.2%}")
        print(f"Sharpe: {sharpe:6.2f} (raw, no rf)")
        print(f"MaxDD:  {maxdd:6.2%}")
        print(f"10Y rolling win rate vs 50/50: {wr10:.1%} (n={n10})")
        print(f"15Y rolling win rate vs 50/50: {wr15:.1%} (n={n15})")
        print("Published (freefincal): 10Y win rate 90% (n=1336, 1962->), 15Y win rate 99% (n=1276)")


if __name__ == "__main__":
    main()
