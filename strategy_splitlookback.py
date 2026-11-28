#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2026), "Split-Lookback Momentum Pair (BestFolio card)"
  - URL: https://bestfolio.app/blog/five-momentum-strategies-1928
  - Status: labeled reconstruction
  - What we implemented: 50/50 split; slow half picks the 12m-momentum winner,
    fast half picks the avg(1/3/6m)-momentum winner, from a 6-asset menu
    (SPY/EFA/EEM/GLD/TLT/TIP); a half whose winner has negative momentum
    sits in BIL. Monthly rebalance.
  - Our deviations: the card names the menu only as "three equity funds, gold,
    long Treasuries and TIPS" — SPY/EFA/EEM assumed as the equity trio
    (BestFolio house style, cf. Pragmatic AA stand-ins); fast signal assumed
    to be the simple mean of 1/3/6m returns; negative-momentum fallback
    assumed absolute (< 0) rather than vs cash.
  - Validation: Ours 7.57%/0.46/-28.09% (2005-12→2026-10-09, real-ETF
    data only, no proxies) vs BestFolio 12.0%/0.87/-28.8% (1986→2026-09-30,
    with pre-ETF proxy chain). MaxDD matches closely; CAGR/Sharpe trail
    because our window excludes 1986-2007 (proxy-era bull run) and starts
    just before the GFC, and the equity trio is assumed.

Created on Sun Oct 11 2026

SPLIT-LOOKBACK MOMENTUM PAIR — BestFolio Research (2026)
---------------------------------------------------------
Every momentum strategy must pick a lookback, and the pick matters more
than people admit: a 12-month signal is steady but slow to react, a 1-3
month signal is quick but whippy, and backtests flatter whichever happened
to fit the test period. This strategy refuses to choose.

Rules (from the BestFolio blog):
  1. Split capital into two halves (50/50).
  2. Slow half: score assets on 12-month momentum; hold the winner.
  3. Fast half: score assets on a blend of 1, 3 and 6-month momentum;
     hold the winner.
  4. Both halves pick from the SAME 6-asset menu: three equity funds,
     gold, long Treasuries and TIPS. Cash (BIL) is the fallback when the
     winner's momentum is negative.
  5. Rebalance monthly.

When the fast and slow clocks agree, the portfolio is concentrated
(100% in one asset); when they disagree it is hedged across two
timeframes by construction — diversifying a decision, not an asset.

ALGORITHM INTUITION:
  Bets that lookback risk is diversifiable: instead of betting on one
  momentum horizon being "right", run a slow and a fast clock side by side
  and let them agree or hedge each other. The two halves are maximally
  decorrelated views of the same menu, so the blend whipsaws less than
  either half alone while staying fully in the momentum game.

WHEN IT WORKS:
  Trending regimes where the slow 12m clock rides the major trend while
  the fast clock catches rotation early — e.g. 2019-2021 equity run, 2022
  commodity/bond rotation. Works best when timeframes agree (concentration
  pays) or when the fast clock exits trouble the slow clock hasn't seen
  yet. Validated: Ours 7.57%/0.46/-28.09% (2005-12→2026-10-09); MaxDD
  matches BestFolio's -28.8% closely.

WHEN IT DOESN'T:
  Sharp V-reversals where BOTH clocks pick the falling knife (Mar 2020:
  the fast clock reacts but the slow clock is still long the pre-crash
  winner — half the book lags). Also choppy sideways markets where the
  fast clock whipsaws monthly and drags the blend; and correlated crashes
  where every menu asset has negative momentum and both halves sit in
  cash, earning nothing while missing the rebound's first leg.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: equity trio (SPY/EFA/EEM) assumed —
  card says only "three equity funds"; fast signal = mean(1/3/6m) assumed;
  negative-momentum cash fallback assumed absolute (< 0). Replication
  status: labeled reconstruction. Key parameters from source: 50/50
  split, 12m slow, mean(1/3/6m) fast, 6-asset menu, monthly rebalance.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: fast clock exits, slow clock lags (half-book whipsaw)
    Cause: V-shaped crash/recovery faster than the 12m lookback
    Mechanism: The fast half rotates to cash/Treasuries quickly, but the
    slow 12m half is still anchored on the pre-crash winner (equities) and
    rides it down. The blend is thus half-hedged at exactly the wrong
    moment — neither fully defensive nor fully positioned for the rebound.
    Recovery: Slow clock rolls off the crash months within ~6-12 months
    and re-converges with the fast clock.
    Lesson: Split-lookback diversifies horizon risk but does not remove
    it — in a V-recovery the slow half is the drag. Accept the lag as the
    price of the slow clock's steadiness in grinding trends.
    [inferred from strategy type; observed Mar-Apr 2020 across dual-clock
    momentum strategies]
  - Episode: 2022: both clocks agree on the wrong diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: With bonds falling alongside equities, both the fast and
    slow clocks can agree on duration assets that keep falling — the
    "hedged across timeframes" property fails when the failure is
    cross-asset, not cross-horizon. Cash fallback only triggers on
    negative absolute momentum, which can lag a grinding drawdown.
    Recovery: Clocks rotate to commodities/gold/cash once momentum
    leadership clearly shifts.
    Lesson: Horizon diversification is not asset diversification — when
    every menu asset trends down together, both clocks point at losers.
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "EEM", "EFA", "GLD", "SPY", "TIP", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# SPLIT-LOOKBACK MOMENTUM PAIR MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for the
# Split-Lookback Momentum Pair. Each registry entry references this via
# "tickers". Algo logic reads tickers from self.config["tickers"], never
# from literals.
_TICKERS = {
    # Three equity funds (assumed — card says only "three equity funds";
    # SPY/EFA/EEM matches BestFolio house style, cf. Pragmatic AA).
    "us_equity": "SPY",
    "dev_equity": "EFA",
    "em_equity": "EEM",
    # Gold, long Treasuries, TIPS (named explicitly by the card).
    "gold": "GLD",
    "long_treasuries": "TLT",
    "tips": "TIP",
    # Cash fallback when a half's winner has negative momentum.
    "cash": "BIL",
}

SPLITLOOKBACK_MODE_REGISTRY = {
    "splitlookback_standard": {
        "label": "Split-Lookback Momentum Pair (Standard)",
        "tickers": _TICKERS,
        "slow_months": 12,
        "fast_months": [1, 3, 6],
        "citation": (
            "BestFolio Research (2026); 50/50 split, 12m slow clock vs "
            "mean(1/3/6m) fast clock, 6-asset menu, cash fallback"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SplitLookbackMomentumPair": ["splitlookback_standard"]}


# ============================================================
# SPLIT-LOOKBACK MOMENTUM PAIR
# ============================================================
class SplitLookbackMomentumPair(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SplitLookbackMomentumPair":
        key = mode.lower()

        if key not in SPLITLOOKBACK_MODE_REGISTRY:
            raise ValueError(f"Unknown Split-Lookback registry mode: {mode}")

        cfg = SPLITLOOKBACK_MODE_REGISTRY[key].copy()

        return SplitLookbackMomentumPair(
            slow_months=kwargs.pop("slow_months", cfg["slow_months"]),
            fast_months=kwargs.pop("fast_months", cfg["fast_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        slow_months=12,
        fast_months=None,
        mode="splitlookback_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config.get("tickers", _TICKERS)
        self.menu = [
            tickers["us_equity"],
            tickers["dev_equity"],
            tickers["em_equity"],
            tickers["gold"],
            tickers["long_treasuries"],
            tickers["tips"],
        ]
        self.cash = tickers["cash"]
        self.slow_months = int(slow_months)
        self.fast_months = list(fast_months or [1, 3, 6])
        self.mode = mode

        self.investable = sorted(set(self.menu) | {self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.menu].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(self.slow_months, max(self.fast_months)) + 1
        valid_dates = []
        for asset in self.menu:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        cols = self.menu + [self.cash]
        prices_m = prices_daily[cols].groupby(prices_daily.index.to_period("M")).tail(1)

        # Slow clock: 12-month total return
        slow = pd.DataFrame({a: prices_m[a].pct_change(self.slow_months) for a in self.menu})
        # Fast clock: mean of 1/3/6-month total returns
        fast = pd.DataFrame(
            {a: sum(prices_m[a].pct_change(m) for m in self.fast_months) / len(self.fast_months) for a in self.menu}
        )

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            srow = slow.loc[date].dropna()
            frow = fast.loc[date].dropna()
            if len(srow) < len(self.menu) or len(frow) < len(self.menu):
                continue  # pre-start / insufficient data

            picks = []
            for clock in (srow, frow):
                winner = clock.idxmax()
                # Cash fallback: winner with negative momentum -> BIL
                picks.append(winner if clock[winner] > 0 else self.cash)

            # Each half is 50%; agreement -> concentrated 100%
            for pick in picks:
                B.loc[date, pick] += 0.5

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (library standard): B[t] is the target decided at
        # the month-end close t; the runner holds it from t+1 via B.shift(1)
        # (next-trading-day execution). ffill carries the latest signal
        # forward as the unchanged target — no extra shift here.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Split-Lookback weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["splitlookback_standard"]:
        cfg = SPLITLOOKBACK_MODE_REGISTRY[mode]
        t = cfg["tickers"]
        tickers = sorted(
            {
                t["us_equity"],
                t["dev_equity"],
                t["em_equity"],
                t["gold"],
                t["long_treasuries"],
                t["tips"],
                t["cash"],
            }
        )

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = SplitLookbackMomentumPair.from_registry(mode)
        res = algo.run(prices)

        # Runner-convention equity (B[t] = decision at close t, held from
        # t+1) — matches the documented next-trading-day execution.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
