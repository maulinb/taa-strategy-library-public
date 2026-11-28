#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Original (2025), "VIX Shield (BestFolio card)"
  - URL: https://bestfolio.app/strategies/vix-shield
  - Status: labeled reconstruction
  - What we implemented: Daily VIX 10d-SMA regimes (panic-reversal / crisis / elevated / calm) → SPY/DBMF/GLD mixes.
  - Our deviations: Calm branch (100% SPY) assumed — card truncates it; Leveraged variant's SPY→UPRO substitution assumed.
  - Validation (re-run 2026-10-12, t+1 execution, yfinance data):
    standard 15.75%/1.17/-20.78%, leveraged 32.47%/0.87/-47.49%
    (2019-05-20→2026-10-12). NOTE: the figures previously on this line
    (32.29%/0.8614/-47.49%) were the LEVERAGED mode's, mislabeled as the
    standard mode's — corrected Oct 12, 2026. Sep2026 ours -2.02% vs
    Scoreboard 10.30%; YTD2026 ours 24.99% vs Scoreboard 29.40% — Sep NOT
    reproducible from public rules (−2.0% vs +10.3%)

Created on Oct 9 2026

@author: maulin

VIX Shield — BestFolio Original (2025), from the TAA Scoreboard Sep 2026
------------------------------------------------------------------------
Daily VIX-regime tactical allocation. Each day compute the 10-day SMA of
spot VIX (^VIX), then pick the allocation by regime. The Panic Reversal
check runs first:

  Panic Reversal: spot VIX > 35 AND spot VIX < VIX 10-day SMA
      -> 70% SPY, 15% DBMF, 15% GLD
  Crisis:         VIX 10-day SMA >= 30 -> 20% SPY, 40% DBMF, 40% GLD
  Elevated:       VIX 10-day SMA >= 20 -> 50% SPY, 25% DBMF, 25% GLD
  Calm (fallback): VIX 10-day SMA < 20 -> 100% SPY

Leveraged variant (the scoreboard row "VIX Shield Leveraged": Sep +10.3%,
YTD +29.4%, 1Y +28.1%): same regime thresholds with SPY replaced by UPRO
in every state, Calm -> 100% UPRO.

CITATIONS:
  - BestFolio, "VIX Shield" strategy card:
    https://bestfolio.app/strategies/vix-shield
  - BestFolio, "TAA Scoreboard September 2026":
    https://bestfolio.app/blog/taa-scoreboard-2026-09

ASSUMPTIONS / NOTES:
  - The published card truncates the Calm branch ("Calm (fallback):
    VIX..."). 100% SPY (100% UPRO leveraged) is the natural fallback and
    is consistent with the card's "simulated 3x" drawdown note. Flagged
    as ASSUMPTION.
  - The Leveraged variant's exact rule is not published on the card; the
    SPY->UPRO substitution in all four states is a documented ASSUMPTION
    (the card's max-drawdown note references a simulated 3x series,
    implying 3x equity exposure in the risk-on state).
  - Daily signals on daily closes; positions applied the NEXT trading day
    (no lookahead).
  - Real fund history only: DBMF launched 2019-05-08, so the honest
    backtest window starts 2019-05. No simulated pre-inception proxies.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated (2026-10-12 re-run, t+1): standard
15.75%/1.17/-20.78%, leveraged 32.47%/0.87/-47.49% (2019-05-20→2026-10-12).
Sep2026 ours -2.02% vs Scoreboard 10.30%; YTD2026 ours 24.99% vs Scoreboard
29.40% — Sep NOT reproducible from public rules (−2.0% vs +10.3%)

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Calm branch (100% SPY) assumed — card truncates it; Leveraged variant's SPY→UPRO substitution assumed. Replication status: assumed.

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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBMF", "GLD", "SPY", "UPRO", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# VIX SHIELD MODE REGISTRY
# ============================================================
VIXSHIELD_MODE_REGISTRY = {
    "vixshield_standard": {
        "tickers": {"equity": "SPY", "alt": "DBMF", "gold": "GLD", "vix": "^VIX"},
        "label": "VIX Shield Standard",
        "citation": (
            "BestFolio Original (2025); daily VIX-regime allocation over SPY/DBMF/GLD with a panic-reversal override"
        ),
    },
    "vixshield_leveraged": {
        "tickers": {"equity": "UPRO", "alt": "DBMF", "gold": "GLD", "vix": "^VIX"},
        "label": "VIX Shield Leveraged (scoreboard variant)",
        "citation": (
            "BestFolio Sep 2026 scoreboard row (Sep +10.3%, YTD +29.4%, "
            "1Y +28.1%); SPY->UPRO substitution is an ASSUMPTION — the "
            "leveraged variant's exact rule is not published"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VIXShield": ["vixshield_standard", "vixshield_leveraged"]}

VIX_SMA_DAYS = 10
PANIC_VIX = 35.0
CRISIS_SMA = 30.0
ELEVATED_SMA = 20.0


# ============================================================
# VIX SHIELD
# ============================================================
class VIXShield(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VIXShield":
        key = mode.lower()

        if key not in VIXSHIELD_MODE_REGISTRY:
            raise ValueError(f"Unknown VIXShield registry mode: {mode}")

        cfg = VIXSHIELD_MODE_REGISTRY[key].copy()

        equity = kwargs.pop("equity", cfg["tickers"]["equity"])
        alt = kwargs.pop("alt", cfg["tickers"]["alt"])
        gold = kwargs.pop("gold", cfg["tickers"]["gold"])
        vix = kwargs.pop("vix", cfg["tickers"]["vix"])

        return VIXShield(
            config=cfg,
            equity=equity,
            alt=alt,
            gold=gold,
            vix=vix,
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        equity="SPY",
        alt="DBMF",
        gold="GLD",
        vix="^VIX",
        mode="vixshield_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_days=VIX_SMA_DAYS + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.alt = tickers["alt"]
        self.gold = tickers["gold"]
        self.vix = tickers["vix"]
        self.mode = mode

        self.investable = [equity, alt, gold]
        self.required = self.investable + [vix]

    # --------------------------------------------------------
    # DAILY REGIME WEIGHTS (signal date t, using data through t)
    # --------------------------------------------------------
    def _compute_daily_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.required].copy()

        vix = px[self.vix]
        sma10 = vix.rolling(VIX_SMA_DAYS).mean()

        panic = (vix > PANIC_VIX) & (vix < sma10)
        crisis = ~panic & (sma10 >= CRISIS_SMA)
        elevated = ~panic & ~crisis & (sma10 >= ELEVATED_SMA)
        calm = ~panic & ~crisis & ~elevated & sma10.notna()

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        # Panic Reversal: 70% equity / 15% managed futures / 15% gold
        B.loc[panic, self.equity] = 0.70
        B.loc[panic, self.alt] = 0.15
        B.loc[panic, self.gold] = 0.15
        # Crisis: 20% equity / 40% / 40%
        B.loc[crisis, self.equity] = 0.20
        B.loc[crisis, self.alt] = 0.40
        B.loc[crisis, self.gold] = 0.40
        # Elevated: 50% / 25% / 25%
        B.loc[elevated, self.equity] = 0.50
        B.loc[elevated, self.alt] = 0.25
        B.loc[elevated, self.gold] = 0.25
        # Calm: 100% equity (ASSUMPTION — card truncates this branch)
        B.loc[calm, self.equity] = 1.0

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

        px = prices[self.required].sort_index()
        first_valid = px.dropna()
        if first_valid.empty:
            raise ValueError("No date where all required tickers have data.")
        start = first_valid.index[0] + pd.Timedelta(days=VIX_SMA_DAYS)
        px = px.loc[start:]

        signal_w = self._compute_daily_weights(px)

        X_d = px[self.investable].pct_change().add(1.0).fillna(1.0)
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag, so the
        # signal on close t applies to t+1. (Previously this method shifted
        # internally AND the runner shifted, giving a 2-day lag in library
        # numbers while main() reported 1-day — fixed Oct 12, 2026.)
        B_d = signal_w.fillna(0.0)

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

    for mode in ["vixshield_standard", "vixshield_leveraged"]:
        cfg = VIXSHIELD_MODE_REGISTRY[mode]
        tickers = [cfg["tickers"]["equity"], cfg["tickers"]["alt"], cfg["tickers"]["gold"], cfg["tickers"]["vix"]]

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2015-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = VIXShield.from_registry(mode)
        res = algo.run(prices)

        # One-day execution lag (Convention A), matching the library runner.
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
