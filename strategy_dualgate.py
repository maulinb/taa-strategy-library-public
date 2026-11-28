#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: u/HBCTIA (r/TQQQ) (—), "TQQQ/TLT Dual-Gate (BestFolio card)"
  - URL: https://bestfolio.app/strategies/tqqq-tlt-dual-gate
  - Status: labeled reconstruction
  - What we implemented: Daily dual gate: SPY>1.04×SMA200 AND QQQ≥0.97×SMA200 → 60% TQQQ/40% TLT; else risk-off.
  - Our deviations: Risk-off = 100% TLT assumed (card truncates the branch); between-band hysteresis assumed.
  - Validation: Ours 23.13%/0.8226/-49.96% (2010-11-24→2026-10-09); Sep2026 ours 3.01% vs Scoreboard 4.20%; YTD2026 ours 11.34% vs Scoreboard 7.60% — good
  - 2026-10-13 audit fix (MAJOR): run_daily_direct returned B_d with an
    inner .shift(1); the library runner's own shift(1) double-lagged
    every daily signal to t+2. B_d is now Convention-A signal-date
    weights (runner applies the single one-day lag); main() uses the
    runner convention. Re-validate after this change before quoting
    the figures above.

Created on Oct 9 2026

@author: maulin

TQQQ/TLT Dual-Gate (+4%/-3%) — u/HBCTIA (r/TQQQ), via BestFolio
--------------------------------------------------------------
Daily dual trend gate with hysteresis. Each day compute the 200-day SMA
(and +4%/-3% bands) for SPY and the 200-day SMA for QQQ:

  Risk-on  (BOTH gates pass):
      SPY close > SMA200 x 1.04 AND QQQ close >= SMA200 x 0.97
      -> 60% TQQQ / 40% TLT
  Risk-off (EITHER gate fails):
      SPY close < SMA200 x 0.97 OR QQQ close < SMA200 x 0.97
      -> 100% TLT                                          (ASSUMPTION)
  Between the bands -> hold the prior state (no switch)    (ASSUMPTION)

CITATIONS:
  - u/HBCTIA (r/TQQQ); BestFolio strategy card "TQQQ/TLT Dual-Gate
    (+4%/-3%)": https://bestfolio.app/strategies/tqqq-tlt-dual-gate
  - BestFolio, "TAA Scoreboard September 2026" (row "Dual-Gate
    (Standard)": Sep +4.2%, YTD +7.6%, 1Y +8.8%):
    https://bestfolio.app/blog/taa-scoreboard-2026-09

ASSUMPTIONS / NOTES:
  - The published card truncates the risk-off branch ("Risk-off if SPY
    close < SMA200 x 0.97 OR QQQ..."). The QQQ leg completion
    (QQQ < SMA200 x 0.97) is the obvious reading; the 100% TLT
    risk-off allocation is a documented ASSUMPTION (TLT is the card's
    named defensive asset and the risk-on mix already pairs TQQQ
    with TLT).
  - Hysteresis between the bands (hold prior state) is a documented
    ASSUMPTION, consistent with the sibling 200MA band design.
  - Initial state on the first valid date: risk-on only if both entry
    conditions hold, otherwise risk-off.
  - Daily signals on daily closes; positions applied the NEXT trading day
    (no lookahead).
  - Real fund history only: TQQQ launched 2010-02-11, so the honest
    backtest window starts late 2010 (200-day SMA warmup). No simulated
    pre-inception proxies.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 23.13%/0.8226/-49.96% (2010-11-24→2026-10-09); Sep2026 ours 3.01% vs Scoreboard 4.20%; YTD2026 ours 11.34% vs Scoreboard 7.60% — good

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Risk-off = 100% TLT assumed (card truncates the branch); between-band hysteresis assumed. Replication status: assumed. Key parameters from source: 60%, 40%.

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
    "yahoo": ["QQQ", "SPY", "TLT", "TQQQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DUAL-GATE MODE REGISTRY
# ============================================================
DUALGATE_MODE_REGISTRY = {
    "dualgate_standard": {
        "label": "TQQQ/TLT Dual-Gate (+4%/-3%) Standard",
        "tickers": {
            "risky": "TQQQ",  # 60% risk-on leveraged equity
            "defense": "TLT",  # 40% risk-on hedge; 100% risk-off
            "gate_a": "SPY",  # gate A: 200d SMA +4%/-3% bands
            "gate_b": "QQQ",  # gate B: 200d SMA -3% floor
        },
        "risk_on": {"risky": 0.60, "defense": 0.40},
        "risk_off": {"defense": 1.0},
        "sma_days": 200,
        "enter_pct": 0.04,
        "exit_pct": 0.03,
        "citation": (
            "u/HBCTIA (r/TQQQ); dual 200-day gate on SPY (+4%/-3% bands) "
            "and QQQ (-3%): 60% TQQQ/40% TLT risk-on, 100% TLT risk-off "
            "(risk-off allocation assumed)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DualGate": ["dualgate_standard"]}

SMA_DAYS = 200
ENTER_PCT = 0.04
EXIT_PCT = 0.03


# ============================================================
# TQQQ/TLT DUAL-GATE
# ============================================================
class DualGate(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DualGate":
        key = mode.lower()

        if key not in DUALGATE_MODE_REGISTRY:
            raise ValueError(f"Unknown DualGate registry mode: {mode}")

        cfg = DUALGATE_MODE_REGISTRY[key].copy()

        return DualGate(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        sma_days=SMA_DAYS,
        enter_pct=ENTER_PCT,
        exit_pct=EXIT_PCT,
        mode="dualgate_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_days=sma_days + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # risk_on / risk_off are role-keyed weights; resolve to tickers.
        self.risk_on = {tickers[role]: w for role, w in kwargs.pop("risk_on", {}).items()}
        self.risk_off = {tickers[role]: w for role, w in kwargs.pop("risk_off", {}).items()}
        self.gate_a = tickers["gate_a"]
        self.gate_b = tickers["gate_b"]
        self.sma_days = sma_days
        self.enter_pct = enter_pct
        self.exit_pct = exit_pct
        self.mode = mode

        self.investable = sorted(set(self.risk_on) | set(self.risk_off))
        self.required = sorted(set(self.investable) | {self.gate_a, self.gate_b})

    # --------------------------------------------------------
    # DAILY STATE WEIGHTS (signal date t, using data through t)
    # --------------------------------------------------------
    def _compute_daily_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.required].copy()

        a = px[self.gate_a]
        b = px[self.gate_b]
        sma_a = a.rolling(self.sma_days).mean()
        sma_b = b.rolling(self.sma_days).mean()

        enter = (a > sma_a * (1.0 + self.enter_pct)) & (b >= sma_b * (1.0 - self.exit_pct))
        exit_ = (a < sma_a * (1.0 - self.exit_pct)) | (b < sma_b * (1.0 - self.exit_pct))

        # Hysteresis state machine: 1 = risk-on, 0 = risk-off.
        state = pd.Series(np.nan, index=px.index, dtype=float)
        valid = sma_a.notna() & sma_b.notna()
        first = valid.idxmax()
        state.loc[first] = 1.0 if bool(enter.loc[first]) else 0.0
        prev = state.loc[first]
        for dt in px.index[px.index > first]:
            if enter.loc[dt]:
                prev = 1.0
            elif exit_.loc[dt]:
                prev = 0.0
            state.loc[dt] = prev

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        for ticker, w in self.risk_on.items():
            B.loc[state == 1.0, ticker] = w
        for ticker, w in self.risk_off.items():
            B.loc[state == 0.0, ticker] = w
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
        # Convention A: B_d[t] = weights decided at close t (signal on
        # close t uses data through t, no lookahead); the runner's
        # B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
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

    for mode in ["dualgate_standard"]:
        cfg = DUALGATE_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = DualGate.from_registry(mode)
        res = algo.run(prices)

        # Runner convention: B_d[t] = weights decided at close t, so the
        # one-day execution lag applies via shift(1). (Fixed 2026-10-13;
        # the pre-fix main() relied on run_daily_direct's inner shift.)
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
