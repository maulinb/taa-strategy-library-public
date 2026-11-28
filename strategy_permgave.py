#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Charles Gave (2026), "Permanent Portfolio (Gave) (BestFolio card)"
  - URL: https://bestfolio.app/strategies/permanent-portfolio-gave
  - Status: verified replication
  - What we implemented: 1/3 SPY + 1/3 BIL fixed; remaining third = GLD if GLD/IEF ratio > 84m MA else IEF; monthly.
  - Our deviations: None — fully specified; real-data window starts ~2011 (GLD 2004 + 84m MA warmup).
  - Validation: Ours 7.51%/0.9922/-13.81% (2011-11-30→2026-10-08) vs card: Card (w/ stand-ins): 7.86% CAGR, -23.03% DD, 1992-2026

Created on Fri Oct  9 05:40:00 2026

@author: maulin

PERMANENT PORTFOLIO (GAVE) — Charles Gave, via BestFolio (Sep 2026)
--------------------------------------------------------------------
Charles Gave's dynamic permanent portfolio. Always hold 1/3 SPY and
1/3 BIL. For the remaining third, compute the end-of-month ratio GLD/IEF
and its 84-month (7-year) moving average:
  - ratio > 84-month MA (gold regime): hold 1/3 GLD, 0 IEF
  - ratio < 84-month MA (bond regime): hold 1/3 IEF, 0 GLD
Rebalanced monthly.

CITATIONS:
  - Charles Gave, "Permanent Portfolio (Gave)", via BestFolio
    (published Aug 25, 2026):
    https://bestfolio.app/strategies/permanent-portfolio-gave
  - BestFolio batch post:
    https://bestfolio.app/blog/five-new-strategies-september-2026
  - Card stats (with stand-ins back to 1992): 7.86% CAGR, -23.03% max
    drawdown, 1992-02-28 to 2026-10-07.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - Real ETF data only (no synthetics): GLD starts Nov 2004, so the
    84-month moving average is first valid ~Dec 2011 and the window begins
    there (the ratio MA is computed on pre-strip history so no signal
    history is wasted).

ALGORITHM INTUITION:
  No timing bet at all — strategic asset allocation held through all markets. The bet is that diversification across imperfectly correlated assets, rebalanced periodically, beats most active timing after costs.

WHEN IT WORKS:
  Almost always, over long horizons — the base case every tactical strategy must beat. Rebalancing bonus accrues in volatile sideways markets. Validated: Ours 7.51%/0.9922/-13.81% (2011-11-30→2026-10-08) vs card: Card (w/ stand-ins): 7.86% CAGR, -23.03% DD, 1992-2026

WHEN IT DOESN'T:
  Deep single-asset drawdowns (2008 for equity-heavy mixes, 2022 for 60/40) — no protection by design. This is the benchmark, not the hedge.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None — fully specified; real-data window starts ~2011 (GLD 2004 + 84m MA warmup). Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: 2008: -35% to -55% for equity-heavy mixes; 2022: -15% to -20% for 60/40
    Cause: no protection by design
    Mechanism: Static allocation holds through all drawdowns — that is the strategy. Diversification softens but does not prevent losses.
    Recovery: Historical: 2-5 years to new highs after major drawdowns.
    Lesson: This is the benchmark. If you can't tolerate the drawdown, you need a tactical overlay — but recognize that the overlay has its own failure modes.
    [historical record]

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
    "yahoo": ["BIL", "GLD", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# PERMANENT PORTFOLIO (GAVE) MODE REGISTRY
# ============================================================
PERMGAVE_MODE_REGISTRY = {
    "gave_standard": {
        "tickers": {"equity": "SPY", "cash": "BIL", "gold": "GLD", "bond": "IEF"},
        "label": "Permanent Portfolio (Gave)",
        "third": 1.0 / 3.0,
        "ratio_ma_months": 84,
        "citation": (
            "Charles Gave via BestFolio (Sep 2026): always 1/3 SPY + 1/3 "
            "BIL; third sleeve is GLD when month-end GLD/IEF ratio exceeds "
            "its 84-month MA, else IEF"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PermanentPortfolioGave": ["gave_standard"]}


# ============================================================
# PERMANENT PORTFOLIO (GAVE)
# ============================================================
class PermanentPortfolioGave(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PermanentPortfolioGave":
        key = mode.lower()

        if key not in PERMGAVE_MODE_REGISTRY:
            raise ValueError(f"Unknown Gave registry mode: {mode}")

        cfg = PERMGAVE_MODE_REGISTRY[key].copy()

        return PermanentPortfolioGave(
            third=kwargs.pop("third", cfg["third"]),
            ratio_ma_months=kwargs.pop("ratio_ma_months", cfg["ratio_ma_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        third=1.0 / 3.0,
        ratio_ma_months=84,
        mode="gave_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=ratio_ma_months + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.gold = tickers["gold"]
        self.bond = tickers["bond"]
        self.third = float(third)
        self.ratio_ma_months = int(ratio_ma_months)
        self.mode = mode

        self.investable = sorted({self.equity, self.cash, self.gold, self.bond})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        # First date where every holding exists.
        first_valid = max(prices_daily[asset].dropna().index[0] for asset in self.investable)
        return first_valid

    def _ratio_valid_start(self, signal_prices: pd.DataFrame) -> pd.Timestamp:
        """First month-end where the 84-month GLD/IEF ratio MA is valid,
        measured on the (possibly pre-strip) signal panel."""
        prices_m = signal_prices[[self.gold, self.bond]].groupby(signal_prices.index.to_period("M")).tail(1)
        ratio = prices_m[self.gold] / prices_m[self.bond]
        valid = ratio.dropna()
        if len(valid) < self.ratio_ma_months + 1:
            raise ValueError(
                f"Only {len(valid)} monthly ratio observations; at least {self.ratio_ma_months + 1} required."
            )
        return valid.index[self.ratio_ma_months]

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame, signal_prices: pd.DataFrame = None):
        """Monthly Gave weights.

        ``signal_prices`` optionally supplies the pre-strip panel for the
        GLD/IEF ratio and its 84-month MA (both predate BIL).
        """
        if signal_prices is None:
            signal_prices = prices_daily

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        # Month-end GLD/IEF ratio and its 84-month moving average
        sig_m = signal_prices[[self.gold, self.bond]].groupby(signal_prices.index.to_period("M")).tail(1)
        ratio = sig_m[self.gold] / sig_m[self.bond]
        ratio_ma = ratio.rolling(self.ratio_ma_months).mean()
        gold_regime = (ratio > ratio_ma).reindex(prices_m.index)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            row[self.equity] = self.third
            row[self.cash] = self.third
            if pd.isna(gold_regime.loc[date]):
                # Warmup: park the third sleeve in bonds (pre-start only)
                row[self.bond] = self.third
            elif gold_regime.loc[date]:
                row[self.gold] = self.third
            else:
                row[self.bond] = self.third

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Gave weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
        signal_prices: pd.DataFrame = None,
    ) -> AlgoResult:
        """Run the strategy.

        ``signal_prices`` optionally supplies the pre-strip panel for the
        GLD/IEF ratio MA (see _compute_monthly_weights).
        """

        monthly_weights = self._compute_monthly_weights(prices_daily, signal_prices)

        start_date = self.compute_valid_start_date(prices_daily)
        # The 84-month ratio MA needs its own (longer) history.
        sig = signal_prices if signal_prices is not None else prices_daily
        start_date = max(start_date, self._ratio_valid_start(sig))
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
                raise RuntimeError(f"Daily Gave weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        # Pass the pre-strip panel so the 84-month GLD/IEF ratio MA uses
        # its full history (both predate BIL).
        return self.run_daily_direct(S_clean, signal_prices=S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["gave_standard"]:
        cfg = PERMGAVE_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2003-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = PermanentPortfolioGave.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
