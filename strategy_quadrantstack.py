#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: u/Separate-Ad-9633 (r/LETFs) (2026), "TQQQ Quadrant Stack (BestFolio card)"
  - URL: https://bestfolio.app/strategies/tqqq-quadrant-stack
  - Status: labeled reconstruction
  - What we implemented: 30% TQQQ + 20% ZROZ + 20% AVDV + 20% RSST + 10% GDE; SPY<200d → TQQQ sleeve to ZROZ/GLD/DBMF; TLT<200d → ZROZ splits to GLD/DBMF.
  - Our deviations: Both-gates-firing order assumed (SPY gate first, then TLT gate splits resulting ZROZ); real-data window starts Sep 2023 (RSST).
  - Validation: Ours 23.27%/0.9865/-22.74% (2023-09-06→2026-10-08) vs card: Card (w/ stand-ins): 18.57% CAGR, -37.72% DD, 1996-2026; real-data window starts at RSST inception (Sep 2023)

Created on Fri Oct  9 05:50:00 2026

@author: maulin

TQQQ QUADRANT STACK — u/Separate-Ad-9633 (r/LETFs), via BestFolio (Sep 2026)
------------------------------------------------------------------------------
Fully-invested leveraged stack. Base book: 30% TQQQ, 20% ZROZ, 20% AVDV,
20% RSST, 10% GDE. Two independent 200-day trend gates, evaluated at each
month-end on daily closes:
  - SPY < 200-day SMA: the 30% TQQQ sleeve is redistributed to 10% ZROZ,
    10% GLD (gold) and 10% DBMF (managed futures).
  - TLT < 200-day SMA: all current ZROZ splits half to GLD, half to DBMF.
Monthly rebalance across the resulting quadrants. The diversifier side
(AVDV/RSST/GDE) never trades on the gates.

CITATIONS:
  - u/Separate-Ad-9633 (r/LETFs), "TQQQ Quadrant Stack", via BestFolio
    (published Aug 25, 2026):
    https://bestfolio.app/strategies/tqqq-quadrant-stack
  - BestFolio batch post:
    https://bestfolio.app/blog/five-new-strategies-september-2026
  - Card stats (with stand-ins/simulations back to 1996): 18.57% CAGR,
    -37.72% max drawdown, 1996-11-29 to 2026-10-07.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - ASSUMPTION: when both gates fire at the same month-end, the SPY gate is
    applied first and the TLT gate then splits the resulting ZROZ (i.e. the
    20% base plus the 10% routed from TQQQ). The card says "all current
    ZROZ", which supports this ordering.
  - Real ETF data only (no synthetics): RSST starts Sep 2023, so the window
    begins there; the SPY/TLT 200-day gate SMAs use pre-strip history so
    the gates are live from the first month. The card's pre-2023 history
    uses documented stand-ins (RSST->SPY+KMLM, GDE->SPY+GLD, AVDV->DISVX,
    DBMF->KMLM, TQQQ->simulated 3x QQQ, ZROZ->1.4x TLT) — a natural
    follow-up if a longer window is wanted.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 23.27%/0.9865/-22.74% (2023-09-06→2026-10-08) vs card: Card (w/ stand-ins): 18.57% CAGR, -37.72% DD, 1996-2026; real-data window starts at RSST inception (Sep 2023)

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Both-gates-firing order assumed (SPY gate first, then TLT gate splits resulting ZROZ); real-data window starts Sep 2023 (RSST). Replication status: assumed. Key parameters from source: 30%, 20%, 20%, 20%, 10%.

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
    "yahoo": ["AVDV", "DBMF", "GDE", "GLD", "RSST", "SPY", "TLT", "TQQQ", "ZROZ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TQQQ QUADRANT STACK MODE REGISTRY
# ============================================================
QUADSTACK_MODE_REGISTRY = {
    "quadrantstack_standard": {
        "tickers": {
            "tqqq": "TQQQ",
            "zroz": "ZROZ",
            "avdv": "AVDV",
            "rsst": "RSST",
            "gde": "GDE",
            "spy_gate": "SPY",
            "tlt_gate": "TLT",
            "gold": "GLD",
            "managed_futures": "DBMF",
        },
        "label": "TQQQ Quadrant Stack (standard)",
        "base": {"tqqq": 0.30, "zroz": 0.20, "avdv": 0.20, "rsst": 0.20, "gde": 0.10},
        "sma_days": 200,
        "citation": (
            "u/Separate-Ad-9633 (r/LETFs) via BestFolio (Sep 2026): base "
            "30% TQQQ / 20% ZROZ / 20% AVDV / 20% RSST / 10% GDE; SPY "
            "200-day break routes TQQQ sleeve to ZROZ/GLD/DBMF (10% each); "
            "TLT 200-day break splits all current ZROZ half GLD half DBMF"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TQQQQuadrantStack": ["quadrantstack_standard"]}


# ============================================================
# TQQQ QUADRANT STACK
# ============================================================
class TQQQQuadrantStack(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TQQQQuadrantStack":
        key = mode.lower()

        if key not in QUADSTACK_MODE_REGISTRY:
            raise ValueError(f"Unknown Quadrant Stack registry mode: {mode}")

        cfg = QUADSTACK_MODE_REGISTRY[key].copy()

        return TQQQQuadrantStack(
            base=kwargs.pop("base", cfg["base"]),
            sma_days=kwargs.pop("sma_days", cfg["sma_days"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        base,
        sma_days=200,
        mode="quadrantstack_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=11, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # "base" is role -> weight; resolve roles to tickers here.
        self.base = {tickers[role]: w for role, w in dict(base).items()}
        self.spy_gate = tickers["spy_gate"]
        self.tlt_gate = tickers["tlt_gate"]
        self.gold = tickers["gold"]
        self.managed_futures = tickers["managed_futures"]
        self.sma_days = int(sma_days)
        self.mode = mode

        self.investable = sorted(set(self.base) | {self.spy_gate, self.tlt_gate, self.gold, self.managed_futures})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        # The backtest starts when every holding exists. Gate SMAs are
        # computed on the pre-strip panel (see run()), so the gate assets'
        # own history does not constrain the start.
        holdings = list(self.base.keys()) + [self.gold, self.managed_futures]
        valid_dates = []
        for asset in holdings:
            s = prices_daily[asset].dropna()
            if s.empty:
                raise ValueError(f"{asset} has no valid observations.")
            valid_dates.append(s.index[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame, gate_prices: pd.DataFrame = None):
        """Monthly Quadrant Stack weights.

        Parameters
        ----------
        prices_daily : holdings price panel (stripped to common history).
        gate_prices : price panel used for the 200-day gate SMAs. Defaults
            to ``prices_daily``; pass the pre-strip panel so the SPY/TLT
            gates use their full history even when a holding (RSST) starts
            later.
        """
        if gate_prices is None:
            gate_prices = prices_daily

        t = self.config["tickers"]
        tqqq, zroz = t["tqqq"], t["zroz"]

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        # 200-day SMAs of daily closes, sampled at month-end
        sma = gate_prices[[self.spy_gate, self.tlt_gate]].rolling(self.sma_days).mean()
        sma_m = sma[sma.notna().any(axis=1)].groupby(sma[sma.notna().any(axis=1)].index.to_period("M")).tail(1)

        gate_m = gate_prices[[self.spy_gate, self.tlt_gate]].groupby(gate_prices.index.to_period("M")).tail(1)
        below = gate_m < sma_m.reindex(gate_m.index)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            w = dict(self.base)
            srow = below.loc[date].dropna()

            spy_below = bool(srow.get(self.spy_gate, False))
            tlt_below = bool(srow.get(self.tlt_gate, False))

            if not srow.empty:
                # Gate 1 (SPY): TQQQ sleeve -> 10% ZROZ / 10% GLD / 10% DBMF
                if spy_below:
                    tqqq_w = w.pop(tqqq, 0.0)
                    w[zroz] = w.get(zroz, 0.0) + tqqq_w / 3.0
                    w[self.gold] = w.get(self.gold, 0.0) + tqqq_w / 3.0
                    w[self.managed_futures] = w.get(self.managed_futures, 0.0) + tqqq_w / 3.0

                # Gate 2 (TLT): all current ZROZ -> half GLD, half DBMF
                if tlt_below:
                    zroz_w = w.pop(zroz, 0.0)
                    w[self.gold] = w.get(self.gold, 0.0) + zroz_w / 2.0
                    w[self.managed_futures] = w.get(self.managed_futures, 0.0) + zroz_w / 2.0
            # else: warmup — hold the base book (pre-start only)

            row = pd.Series(0.0, index=self.investable)
            for asset, weight in w.items():
                row[asset] = weight

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Quadrant Stack weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
        gate_prices: pd.DataFrame = None,
    ) -> AlgoResult:
        """Run the strategy.

        ``gate_prices`` optionally supplies the pre-strip panel for the
        200-day gate SMAs (see _compute_monthly_weights).
        """

        monthly_weights = self._compute_monthly_weights(prices_daily, gate_prices)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Quadrant Stack weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        # Pass the pre-strip panel so the SPY/TLT 200-day gate SMAs use
        # their full history (RSST starts later than the gate assets).
        return self.run_daily_direct(S_clean, gate_prices=S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["quadrantstack_standard"]:
        cfg = QUADSTACK_MODE_REGISTRY[mode]
        base_tickers = [cfg["tickers"][r] for r in cfg["base"]]
        tickers = sorted(
            set(base_tickers)
            | {
                cfg["tickers"]["spy_gate"],
                cfg["tickers"]["tlt_gate"],
                cfg["tickers"]["gold"],
                cfg["tickers"]["managed_futures"],
            }
        )

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2022-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TQQQQuadrantStack.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
