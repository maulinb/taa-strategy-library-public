#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: XXXMrHOLLYWOOD (r/TQQQ) (—), "TQQQ/QQQ 200MA Band (BestFolio card)"
  - URL: https://bestfolio.app/blog/taa-scoreboard-2026-09
  - Status: community spec
  - What we implemented: Daily: SPY > 1.04×SMA200 → 100% TQQQ; SPY < 0.97×SMA200 → 100% QQQ; between → hold.
  - Our deviations: Initial-state rule only (aggressive if above +4% band at inception).
  - Validation: Ours 39.46%/0.83/-59.85% (2010-11-24→2026-10-12; re-run 2026-10-12 — main() now uses the runner's t+1 formula, figures identical by construction) vs Scoreboard: Sep2026 ours 8.71% vs 8.70%; YTD2026 ours 24.19% vs 20.10% — Sep exact

Created on Oct 9 2026

@author: maulin

TQQQ/QQQ 200MA Band (+4%/-3%) — XXXMrHOLLYWOOD (r/TQQQ), via BestFolio
---------------------------------------------------------------------
Daily trend band on SPY with hysteresis. Each day compare the SPY close
to its 200-day simple moving average:

  SPY close > 1.04 x SMA200  ->  aggressive: 100% TQQQ
  SPY close < 0.97 x SMA200  ->  defensive:  100% QQQ
  Between the bands          ->  hold the prior state (no switch)

The band is meant to cut whipsaw: a wider band waits longer to exit,
which is also why the deep-history drawdown is so severe (-95.8% on the
card's simulated series).

CITATIONS:
  - XXXMrHOLLYWOOD (r/TQQQ); BestFolio strategy card "TQQQ/QQQ 200MA
    Band (+4%/-3%)".
  - BestFolio, "TAA Scoreboard September 2026" (row: Sep +8.7%,
    YTD +20.1%, 1Y +22.6%):
    https://bestfolio.app/blog/taa-scoreboard-2026-09
  - BestFolio, "A wider trend band can create a deeper drawdown":
    https://bestfolio.app/blog/volatility-scaled-trend-band

ASSUMPTIONS / NOTES:
  - Initial state on the first valid date: aggressive if SPY is above
    the +4% band, otherwise defensive (documented ASSUMPTION).
  - Daily signals on daily closes; positions applied the NEXT trading day
    (no lookahead).
  - Real fund history only: TQQQ launched 2010-02-11, so the honest
    backtest window starts late 2010 (200-day SMA warmup). No simulated
    pre-inception proxies.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 39.56%/0.8278/-59.85% (2010-11-24→2026-10-09); Sep2026 ours 8.71% vs Scoreboard 8.70%; YTD2026 ours 24.19% vs Scoreboard 20.10% — Sep exact

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Initial-state rule only (aggressive if above +4% band at inception). Replication status: community. Key parameters from source: 100%, 100%.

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
      data/bestfolio_october_replication_long.csv
      data/letf_validation.csv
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
    "yahoo": ["BIL", "QQQ", "SPY", "TQQQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TQQQ/QQQ 200MA BAND MODE REGISTRY
# ============================================================
TQQQBAND_MODE_REGISTRY = {
    "tqqqband_standard": {
        "tickers": {"aggressive": "TQQQ", "defensive": "QQQ", "signal": "SPY"},
        "label": "TQQQ/QQQ 200MA Band (+4%/-3%) Standard",
        "sma_days": 200,
        "enter_pct": 0.04,
        "exit_pct": 0.03,
        "vol_scaled": False,
        "citation": (
            "XXXMrHOLLYWOOD (r/TQQQ); SPY vs 200-day SMA band, +4% enter TQQQ / -3% exit to QQQ, hold between bands"
        ),
    },
    "tqqqband_volscaled": {
        "tickers": {"aggressive": "TQQQ", "defensive": "BIL", "signal": "QQQ"},
        "label": "TQQQ/BIL 200MA Band, volatility-scaled buffer",
        "sma_days": 200,
        "enter_pct": None,
        "exit_pct": None,
        "vol_scaled": True,
        "citation": (
            "BestFolio 'A wider trend band can create a deeper drawdown': "
            "QQQ vs 200-day SMA; buffer = clip(0.09 - 0.075 x vol pctile, "
            "0.005, 0.20); 20d realized vol ranked vs prior 756d; "
            "TQQQ when risk-on, BIL when risk-off"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TQQQBand": ["tqqqband_standard", "tqqqband_volscaled"]}

SMA_DAYS = 200
ENTER_PCT = 0.04
EXIT_PCT = 0.03


# ============================================================
# TQQQ/QQQ 200MA BAND
# ============================================================
class TQQQBand(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TQQQBand":
        key = mode.lower()

        if key not in TQQQBAND_MODE_REGISTRY:
            raise ValueError(f"Unknown TQQQBand registry mode: {mode}")

        cfg = TQQQBAND_MODE_REGISTRY[key].copy()

        return TQQQBand(
            sma_days=cfg["sma_days"],
            enter_pct=cfg["enter_pct"],
            exit_pct=cfg["exit_pct"],
            vol_scaled=cfg.get("vol_scaled", False),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sma_days=SMA_DAYS,
        enter_pct=ENTER_PCT,
        exit_pct=EXIT_PCT,
        vol_scaled=False,
        mode="tqqqband_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_days=sma_days + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.aggressive = tickers["aggressive"]
        self.defensive = tickers["defensive"]
        self.signal = tickers["signal"]
        self.sma_days = sma_days
        self.enter_pct = enter_pct
        self.exit_pct = exit_pct
        self.vol_scaled = bool(vol_scaled)
        self.mode = mode

        self.investable = [self.aggressive, self.defensive]
        self.required = self.investable + [self.signal]

    # --------------------------------------------------------
    # VOLATILITY-SCALED BUFFER
    # --------------------------------------------------------
    def _vol_scaled_buffer(self, sig: pd.Series) -> pd.Series:
        """Symmetric band half-width from 20d realized vol percentile.

        buffer = clip(0.09 - 0.075 x vol_pctile, 0.005, 0.20), where
        vol_pctile ranks current 20-day realized vol against the prior
        756 trading days. No lookahead: all inputs use data through t.
        """
        rets = np.log(sig / sig.shift(1))
        vol20 = rets.rolling(20).std()

        def _pctile(window):
            # window: 756 vols ending at t; rank of the last value
            v = window.iloc[-1]
            if np.isnan(v):
                return np.nan
            return (window <= v).mean()

        pctile = vol20.rolling(756).apply(_pctile, raw=False)
        buffer = (0.09 - 0.075 * pctile).clip(0.005, 0.20)
        return buffer

    # --------------------------------------------------------
    # DAILY STATE WEIGHTS (signal date t, using data through t)
    # --------------------------------------------------------
    def _compute_daily_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.required].copy()

        sig = px[self.signal]
        sma = sig.rolling(self.sma_days).mean()

        if self.vol_scaled:
            buf = self._vol_scaled_buffer(sig)
            enter = sig > sma * (1.0 + buf)
            exit_ = sig < sma * (1.0 - buf)
            valid = sma.notna() & buf.notna()
        else:
            enter = sig > sma * (1.0 + self.enter_pct)
            exit_ = sig < sma * (1.0 - self.exit_pct)
            valid = sma.notna()

        # Hysteresis state machine: 1 = aggressive, 0 = defensive.
        state = pd.Series(np.nan, index=px.index, dtype=float)
        first = valid.idxmax()
        # Initial state: aggressive only if already above the entry band.
        state.loc[first] = 1.0 if bool(enter.loc[first]) else 0.0
        prev = state.loc[first]
        for dt in px.index[px.index > first]:
            if enter.loc[dt]:
                prev = 1.0
            elif exit_.loc[dt]:
                prev = 0.0
            state.loc[dt] = prev

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B.loc[state == 1.0, self.aggressive] = 1.0
        B.loc[state == 0.0, self.defensive] = 1.0
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        missing = [t for t in self.required if t not in prices.columns]
        if missing:
            raise ValueError(f"Missing required tickers: {missing}")

        px = prices[self.required].sort_index().dropna()
        if px.empty:
            raise ValueError("No date where all required tickers have data.")

        signal_w = self._compute_daily_weights(px)
        allocated = signal_w.sum(axis=1) > 0
        if not allocated.any():
            raise ValueError("No valid signal date (indicators never valid).")
        start = allocated.idxmax()

        px = px.loc[start:]
        X_d = px[self.investable].pct_change().add(1.0).fillna(1.0)
        # Signal on close t applies to t+1 (no lookahead).
        B_d = signal_w.loc[start:].fillna(0.0)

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

    for mode in ["tqqqband_standard", "tqqqband_volscaled"]:
        cfg = TQQQBAND_MODE_REGISTRY[mode]
        tk = cfg["tickers"]
        tickers = [tk["aggressive"], tk["defensive"], tk["signal"]]

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TQQQBand.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(
            f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | $1 -> ${equity.iloc[-1]:.2f}"
        )


if __name__ == "__main__":
    main()
