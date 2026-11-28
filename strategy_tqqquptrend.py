#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (2024), "TQQQ/UPRO Trend SMA (BestFolio card)"
  - URL: https://bestfolio.app/strategies/tqqq-trend
  - Status: labeled reconstruction
  - What we implemented: Monthly: SPY < 200d → defense basket; else QQQ-vs-SPY 60d winner → TQQQ/UPRO mix or CTAP/MATE.
  - Our deviations: '60-day relative performance' = 60d total return assumed; real-data window starts Dec 2025 (MATE/CTAP inceptions).
  - Panel contract: prepare_panel returns the panel untrimmed — the 200-day SMA needs pre-Dec-2025 SPY history; trimming first would delay the first signal to ~Oct 2026 (Oct 28, 2026 run failure, fixed here).
  - Validation: Ours 20.55%/1.05/-11.42% (2025-12-17→2026-10-12; re-run 2026-10-12 — main() now uses the runner's t+1 formula, figures identical by construction); Sep2026 ours 3.34% vs Scoreboard 5.10%; YTD2026 ours 12.92% vs Scoreboard 8.30% — partial; real-data window only from Dec 2025

Created on Oct 9 2026

@author: maulin

TQQQ/UPRO Trend SMA — BestFolio (2024), from the TAA Scoreboard Sep 2026
-----------------------------------------------------------------------
Monthly 3-regime tactical rotation. On the last trading day of each month:

  1. SPY vs its 200-day SMA (no tolerance band):
       SPY < SMA200  ->  DEFENSE: CTA 15%, KMLM 15%, UGL 10%, IEI 20%,
                          USMV 20%, ZROZ 20%
  2. SPY > SMA200     ->  compare QQQ vs SPY 60-day relative performance:
       QQQ wins      ->  QWIN: TQQQ 25%, UPRO 10%, CTA 32.5%, KMLM 32.5%
       SPY wins      ->  SWIN: CTAP 50%, MATE 50%

The month-end signal is held through the following month (no lookahead).

CITATIONS:
  - BestFolio, "TQQQ/UPRO Trend SMA" strategy card:
    https://bestfolio.app/strategies/tqqq-trend
  - BestFolio, "TAA Scoreboard September 2026" (row "TQQQ Trend Proxy
    (testfol.io)": Sep +5.1%, YTD +8.3%, 1Y +11.1%):
    https://bestfolio.app/blog/taa-scoreboard-2026-09

ASSUMPTIONS / NOTES:
  - "60-day relative performance" = 60-trading-day total return of QQQ
    vs SPY measured to the month-end close; higher wins (ties -> QQQ).
  - Real fund history only: MATE launched 2025-12-17 and CTAP
    2022-12-09, so the honest all-real-data window starts Dec 2025
    (about 10 months). The strategy cannot be meaningfully validated on
    real data yet; this is reported as-is rather than papered over with
    proxies.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 20.41%/1.0441/-11.42% (2025-12-17→2026-10-09); Sep2026 ours 3.34% vs Scoreboard 5.10%; YTD2026 ours 12.92% vs Scoreboard 8.30% — partial; real-data window only from Dec 2025

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: '60-day relative performance' = 60d total return assumed; real-data window starts Dec 2025 (MATE/CTAP inceptions). Replication status: assumed.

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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "CTA",
        "CTAP",
        "IEI",
        "KMLM",
        "MATE",
        "QQQ",
        "SPY",
        "TQQQ",
        "UGL",
        "UPRO",
        "USMV",
        "ZROZ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TQQQ/UPRO TREND SMA MODE REGISTRY
# ============================================================
TQQQUPTREND_MODE_REGISTRY = {
    "tqqquptrend_standard": {
        "tickers": {
            "trend_signal": "SPY",
            "rs_signal_a": "QQQ",
            "rs_signal_b": "SPY",
            "defense_cta": "CTA",
            "defense_kmlm": "KMLM",
            "defense_ugl": "UGL",
            "defense_iei": "IEI",
            "defense_usmv": "USMV",
            "defense_zroz": "ZROZ",
            "qwin_tqqq": "TQQQ",
            "qwin_upro": "UPRO",
            "qwin_cta": "CTA",
            "qwin_kmlm": "KMLM",
            "swin_ctap": "CTAP",
            "swin_mate": "MATE",
        },
        "label": "TQQQ/UPRO Trend SMA Standard",
        "defense": {
            "defense_cta": 0.15,
            "defense_kmlm": 0.15,
            "defense_ugl": 0.10,
            "defense_iei": 0.20,
            "defense_usmv": 0.20,
            "defense_zroz": 0.20,
        },
        "qwin": {"qwin_tqqq": 0.25, "qwin_upro": 0.10, "qwin_cta": 0.325, "qwin_kmlm": 0.325},
        "swin": {"swin_ctap": 0.50, "swin_mate": 0.50},
        "citation": (
            "BestFolio (2024); monthly SPY 200-day trend gate with QQQ/SPY 60-day relative-strength regime split"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TQQQUptrend": ["tqqquptrend_standard"]}

SMA_DAYS = 200
RS_DAYS = 60  # "60-day" relative performance -> 60 trading days


# ============================================================
# TQQQ/UPRO TREND SMA
# ============================================================
class TQQQUptrend(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TQQQUptrend":
        key = mode.lower()

        if key not in TQQQUPTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown TQQQUptrend registry mode: {mode}")

        cfg = TQQQUPTREND_MODE_REGISTRY[key].copy()

        return TQQQUptrend(
            defense=cfg["defense"],
            qwin=cfg["qwin"],
            swin=cfg["swin"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        defense,
        qwin,
        swin,
        mode="tqqquptrend_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_days=SMA_DAYS + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.trend_signal = tickers["trend_signal"]
        self.rs_signal_a = tickers["rs_signal_a"]
        self.rs_signal_b = tickers["rs_signal_b"]
        # allocation maps are keyed by role; resolve roles to tickers here
        self.defense = {tickers[r]: w for r, w in dict(defense).items()}
        self.qwin = {tickers[r]: w for r, w in dict(qwin).items()}
        self.swin = {tickers[r]: w for r, w in dict(swin).items()}
        self.mode = mode

        self.investable = sorted(set(self.defense) | set(self.qwin) | set(self.swin))
        self.required = sorted(set(self.investable) | {self.trend_signal, self.rs_signal_a, self.rs_signal_b})

    def prepare_panel(self, panel):
        """Return the panel UNTRIMMED (panel-contract override).

        The 200-day SPY trend gate is computed on full history inside
        run_daily_direct, and positions are trimmed to the first date all
        holdings exist (MATE: Dec 2025) there. The default contract
        (drop any row with a NaN ticker) would trim the panel to
        Dec 2025 BEFORE the SMA is computed, destroying its 200-day
        warmup: the first valid signal then lands ~Oct 2026 and the
        runner's 30-row minimum rejects the mode ("equity too short
        after trim (21)" in the Oct 28, 2026 full run; (13) on Oct 17).
        Returning the panel untouched restores the documented Dec 2025
        start with a ~217-row track record.
        """
        return panel

    # --------------------------------------------------------
    # MONTHLY SIGNAL WEIGHTS (month-end m, held through m+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.required].copy()
        last_data = px.index[-1]

        # Month-end closes; drop the trailing partial month (its "month-end"
        # label lies in the future and would be a phantom signal).
        monthly = month_end(px.dropna(how="all"), "last")
        monthly = monthly[monthly.index <= last_data]

        spy = px[self.trend_signal]
        sma200 = month_end(spy.rolling(SMA_DAYS).mean(), "last")
        sma200 = sma200[sma200.index <= last_data]

        # 60-trading-day total returns to each month-end close.
        ret_a = month_end(px[self.rs_signal_a].pct_change(RS_DAYS), "last")
        ret_b = month_end(px[self.rs_signal_b].pct_change(RS_DAYS), "last")
        ret_a = ret_a[ret_a.index <= last_data]
        ret_b = ret_b[ret_b.index <= last_data]
        spy_m = month_end(spy.dropna(how="all"), "last")
        spy_m = spy_m[spy_m.index <= last_data]

        B = pd.DataFrame(np.nan, index=monthly.index, columns=self.investable)

        for dt in monthly.index:
            if pd.isna(sma200.loc[dt]) or pd.isna(ret_a.loc[dt]):
                continue
            if spy_m.loc[dt] < sma200.loc[dt]:
                alloc = self.defense
            elif ret_a.loc[dt] >= ret_b.loc[dt]:
                alloc = self.qwin
            else:
                alloc = self.swin
            for ticker, w in alloc.items():
                B.loc[dt, ticker] = w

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

        px = prices[self.required].sort_index().dropna(how="all")
        if px.empty:
            raise ValueError("No data for required tickers.")

        # Signals are computed on FULL history: the 200-day trend gate
        # needs long SPY/QQQ warmup, while positions can only start once
        # every holding exists (MATE: Dec 2025). No lookahead — month-end
        # signals use data through that month-end only.
        monthly_w = self._compute_monthly_weights(px)

        hold = px[self.investable].dropna()
        if hold.empty:
            raise ValueError("Holdings never all exist simultaneously.")
        start = hold.index[0]

        px = px.loc[start:]
        X_d = px[self.investable].pct_change().add(1.0).fillna(1.0)
        # Month-end signal held through the next month (no lookahead).
        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag.
        B_d = monthly_w.reindex(px.index, method="ffill")
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # NOTE: unlike the daily strategies we do NOT strip to the first
        # all-valid date here — the 200-day signal needs the long SPY/QQQ
        # history, and run_daily_direct starts positions only once every
        # holding exists.
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["tqqquptrend_standard"]:
        cfg = TQQQUPTREND_MODE_REGISTRY[mode]
        tk = cfg["tickers"]
        tickers = sorted(
            {tk[r] for r in list(cfg["defense"]) + list(cfg["qwin"]) + list(cfg["swin"])}
            | {tk["trend_signal"], tk["rs_signal_a"], tk["rs_signal_b"]}
        )

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2020-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TQQQUptrend.from_registry(mode)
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
