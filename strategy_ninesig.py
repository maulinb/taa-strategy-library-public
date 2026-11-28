#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

9SIG (Jason Kelly's Signal system) — BestFolio blog queue
-----------------------------------------------------------
Aggressive variant of Kelly's Signal system: a leveraged Nasdaq stock
sleeve (TQQQ) + bond reservoir (AGG), targeting 9% stock-sleeve growth
per quarter. Sell the overshoot into bonds; buy the shortfall out of
bonds. Plus the 200-day Nasdaq-100 SMA override variant.

Base quarterly mechanics (BestFolio's corrected engine, public):
  - Start 60% TQQQ / 40% AGG.
  - Signal line grows 9% per quarter, compounding, never adjusted down.
  - Quarterly rebalance: sell surplus above the signal line into bonds;
    buy the shortfall below it out of bonds.
  - Buys capped at 90% of current bond value (Kelly's throttle); bonds
    never fall below 10% of portfolio (floor).
  - 30 Down: at quarter-end, if TQQQ <= 70% of its 8-quarter rolling
    high -> skip the next 2 sell signals (buys normal). Window exits
    after 2 skips, on recovery above 70%, or after 8 quarters with a
    forced base reset.
  - Base reset: after a sell quarter, if bonds > 30% of portfolio ->
    snap to 60/40 and reset the signal line.
  - Spike reset: TQQQ +100% or more in a single quarter, outside a
    30-Down window -> snap to 60/40, reset signal line.
  - No contributions.

SMA override variant (BestFolio Oct 2026):
  - When the Nasdaq-100 (unleveraged, QQQ) closes below its 200-day
    SMA, the stock sleeve moves to cash (BIL); bond sleeve untouched;
    quarterly mechanics keep running. Signal computed on the close,
    execution delayed to the next close.

CITATIONS:
  - BestFolio, "9Sig Backtest: Kelly's TQQQ Rules Since 1999":
    https://bestfolio.app/blog/kelly-signal-danger
    (real TQQQ 2010-02→2026-04: 39.4% CAGR, -72.1% MaxDD, 0.82 Sharpe;
    extended 1999-07→2026-04: 8.28%, -99.73%, 0.44)
  - BestFolio, "9Sig reached practical ruin... 200-day override...":
    https://bestfolio.app/blog/9sig-deep-history-sma-override
    (1999→: 8.91%/-99.73% -> 22.05%/-68.68% with override;
    2010 window: 39.86% -> 31.53% with override)

NOTES:
  - Dollar-based sleeve simulation (not weight-based): the signal line
    is a dollar target, so sleeves are tracked in dollars and converted
    to weights daily.
  - Month-end signals apply to the following period (no lookahead);
    the SMA override executes on the next close after the signal.
  - Real ETF data only: TQQQ starts Feb 2010, so the window begins
    there (no synthetic pre-2010 TQQQ reconstruction here).

ASSUMPTIONS (flagged):
  - A1: 30-Down trigger evaluated at quarter-ends on TQQQ quarter-end
    closes vs the prior 8 quarter-end closes (BestFolio: "8-quarter
    rolling high of the plan's own stock ETF").
  - A2: on reset quarters the signal line is set to the new stock
    sleeve value and does not additionally grow 9% that quarter.
  - A3: override cash = BIL (BestFolio used era overnight rates).
  - A4: buys during an active override go into the sleeve's current
    holding (cash); quarterly mechanics otherwise unchanged.
  - A5: quarter-ends = last trading day of Mar/Jun/Sep/Dec.
TIMING (fixed Oct 13, 2026): run_daily_direct() returns decision-date-aligned
weights per Convention A (docs/AGENT_PROCEDURES.md section 2.1) — B.loc[t]
is the portfolio DECIDED at day t's close (pre-rebalance holdings, recorded
after that day's growth and before any quarter-end rebalance at its close),
held during day t+1. The runner applies B.shift(1) for the one-day
execution lag; do NOT pre-shift inside the strategy (the earlier
pre-rebalance "holding-date" recording convention double-lagged under the
runner's shift, hence this fix). main() applies B.shift(1) itself when
computing equity directly since it bypasses the runner.

SOURCE:
  - Paper/site: Jason Kelly's 9Sig (Signal) system via BestFolio ("9Sig Backtest: Kelly's TQQQ Rules Since 1999"; "9Sig reached practical ruin... 200-day override...")
  - URL: https://bestfolio.app/blog/kelly-signal-danger
  - Status: verified replication of BestFolio's corrected engine
  - What we implemented: Dollar-based quarterly simulation: 60% TQQQ / 40% AGG start; signal line grows 9%/quarter (never down); sell surplus above the line into bonds / buy shortfall out of bonds (buys capped at 90% of bond value, bonds floored at 10%); 30-Down (TQQQ <= 70% of 8-quarter high -> skip next 2 sells); base reset (post-sell bonds > 30% -> 60/40 + line reset); spike reset (+100%/quarter -> 60/40 + reset). SMA override variant: QQQ < 200d SMA -> stock sleeve to BIL (executes next close).
  - Our deviations: Real TQQQ from Feb 2010 (no synthetic pre-2010 reconstruction); no contributions.
  - Validation: BestFolio extended 1999-07→2026-04: 8.28% / 0.44 / -99.73%; with SMA override 22.05% / -68.68%. Real-TQQQ 2010-02→2026-04: 39.4% / 0.82 / -72.1%.
  - NOTE 2026-10-13: B is now decision-aligned (was execution-aligned/pre-rebalance recording, which double-lagged under the runner's B.shift(1)); loop output shifted back one day. main() now uses B.shift(1).

ALGORITHM INTUITION:
  Bets that a leveraged equity sleeve mean-reverts around an aggressive growth target: sell the overshoot into the bond reservoir, buy the shortfall out of it — a mechanical "buy low, sell high" around a 9%-per-quarter line. The 30-Down rule suspends selling into crashes (don't sell the bottom), and the SMA override cuts the stock sleeve entirely when the Nasdaq trend breaks. The bond reservoir is both funding source and shock absorber.

WHEN IT WORKS:
  Oscillating bull markets — the sleeve repeatedly crosses its signal line, harvesting surplus into bonds on strength and reloading on weakness. The 9% quarterly target roughly matches strong Nasdaq regimes, so the line stays relevant.

WHEN IT DOESN'T:
  Secular bears in the leveraged sleeve: TQQQ fell ~99.7% peak-to-trough in the extended backtest (volatility decay + trend). The 30-Down rule only skips two sells — in a grinding bear the signal line keeps ratcheting up while the sleeve bleeds, and buys drain the bond reservoir. Without the SMA override this is a ruin machine in the wrong decade.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: real TQQQ only (Feb 2010+); no contributions; override cash = BIL (BestFolio used era overnight rates). Replication status: verified against BestFolio's corrected engine. Key parameters from source: 9%/quarter signal; 90% buy cap; 10% bond floor; 30% 8-quarter trigger; 2-skip 30-Down; 30% base-reset threshold; 200d SMA override.

DRAWDOWN ANATOMY:
  - Episode: 2000-2002 / 2022 (extended backtest): -99.73% peak-to-trough
    Cause: volatility decay + grinding bear in 3x leverage
    Mechanism: Daily-reset 3x leverage in a prolonged downtrend compounds losses faster than any rebalance can offset; the 30-Down rule skips only 2 sells and the signal line never adjusts down, so the plan kept "buying the dip" into a -90%+ decline.
    Recovery: Required the SMA override (with override: -68.68%, 22.05% CAGR) — without it, effectively no recovery within the window.
    Lesson: Leveraged signal-line plans are the most regime-fragile construction in the library. The override is not optional — it's the strategy.
    [observed in BestFolio's extended backtest]
  - Episode: Mar 2020: -70%+ in weeks for the base variant
    Cause: flash crash into full 3x exposure
    Mechanism: 60%+ TQQQ into a -30% Nasdaq month = catastrophic sleeve loss before any quarterly mechanic could react; the SMA override (daily) was the only defense.
    Recovery: With the Nasdaq rebound; the override re-entered on trend repair.
    Lesson: Quarterly mechanics cannot protect a 3x sleeve from a monthly crash — the daily SMA override carries the entire defense.
    [observed Mar 2020]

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
    "yahoo": ["AGG", "BIL", "QQQ", "TQQQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# 9SIG MODE REGISTRY
# ============================================================
NINESIG_MODE_REGISTRY = {
    "ninesig_base": {
        "label": "9Sig base (Kelly quarterly mechanics)",
        # Per-algorithm ticker roles — the single place to update tickers.
        "tickers": {"stock": "TQQQ", "bond": "AGG", "cash": "BIL", "sma_ticker": "QQQ"},
        "target_q": 0.09,
        "start_stock_w": 0.60,
        "use_override": False,
        "citation": (
            "Jason Kelly via BestFolio: quarterly 9% signal line, "
            "60/40 start, 90% buy cap, 10% bond floor, 30-Down, "
            "base/spike resets; TQQQ+AGG"
        ),
    },
    "ninesig_sma200_override": {
        "label": "9Sig + 200-day Nasdaq-100 SMA override",
        # Per-algorithm ticker roles — the single place to update tickers.
        "tickers": {"stock": "TQQQ", "bond": "AGG", "cash": "BIL", "sma_ticker": "QQQ"},
        "target_q": 0.09,
        "start_stock_w": 0.60,
        "use_override": True,
        "citation": ("BestFolio Oct 2026: base 9Sig + stock sleeve to cash when QQQ < 200d SMA (next-close execution)"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NineSig": ["ninesig_base", "ninesig_sma200_override"]}


# ============================================================
# 9SIG
# ============================================================
class NineSig(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "NineSig":
        key = mode.lower()

        if key not in NINESIG_MODE_REGISTRY:
            raise ValueError(f"Unknown 9Sig registry mode: {mode}")

        cfg = NINESIG_MODE_REGISTRY[key].copy()

        return NineSig(
            target_q=kwargs.pop("target_q", cfg["target_q"]),
            start_stock_w=kwargs.pop("start_stock_w", cfg["start_stock_w"]),
            use_override=kwargs.pop("use_override", cfg["use_override"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self, target_q=0.09, start_stock_w=0.60, use_override=False, mode="ninesig_base", config=None, **kwargs
    ):
        super().__init__(min_history_months=15, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.stock = tickers["stock"]
        self.bond = tickers["bond"]
        self.cash = tickers["cash"]
        self.sma_ticker = tickers["sma_ticker"]
        self.target_q = float(target_q)
        self.start_stock_w = float(start_stock_w)
        self.use_override = bool(use_override)
        self.mode = mode

        self.all_assets = [self.stock, self.bond, self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets + [self.sma_ticker] if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        # Need: 200d SMA on sma_ticker + 8 quarters of TQQQ + 1 quarter.
        need = {}
        for a in self.all_assets:
            s = prices_daily[a].dropna()
            need[a] = s.index[0]
        s_sma = prices_daily[self.sma_ticker].dropna()
        qends = s_sma.groupby(s_sma.index.to_period("Q")).tail(1)
        # 200 trading days for SMA + 9 quarters history.
        start = max(s_sma.index[200], qends.index[9] if len(qends) > 9 else s_sma.index[-1])
        start = max(start, max(need.values()))
        return start

    # --------------------------------------------------------
    # DAILY SIMULATION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        for a in self.all_assets + [self.sma_ticker]:
            if a not in prices_daily.columns:
                raise ValueError(f"Missing required asset: {a}")

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        cols = sorted(set(self.all_assets + [self.sma_ticker]))
        px = prices_daily[cols].loc[start_date:].sort_index()
        rets = px.pct_change(fill_method=None)

        # --- Precompute signals ---
        # SMA override: QQQ close < 200d SMA -> stock sleeve to cash.
        sma200 = px[self.sma_ticker].rolling(200).mean()
        below_sma = px[self.sma_ticker] < sma200
        # Execution delayed to next close: holding on day t uses signal t-1.
        override_active = below_sma.shift(1).fillna(False)

        # Quarter-ends: last trading day of each calendar quarter.
        qends = px.groupby(px.index.to_period("Q")).tail(1).index
        is_qend = px.index.isin(qends)

        # TQQQ quarter-end closes for 30-Down rolling high.
        tqqq_q = px[self.stock].loc[qends]

        dates = px.index
        n = len(dates)

        w_stock = np.zeros(n)
        w_bond = np.zeros(n)
        w_cash = np.zeros(n)

        # --- State (dollar values) ---
        s_val = initial_wealth * self.start_stock_w
        b_val = initial_wealth * (1.0 - self.start_stock_w)
        signal = s_val  # signal line starts at initial stock sleeve value
        td_active = False
        td_skips = 0
        td_quarters = 0

        for i, date in enumerate(dates):
            # 1) Sleeve growth.
            if i > 0:
                r_b = rets[self.bond].iloc[i]
                r_b = 0.0 if pd.isna(r_b) else r_b
                if self.use_override and override_active.iloc[i]:
                    r_s = rets[self.cash].iloc[i]
                else:
                    r_s = rets[self.stock].iloc[i]
                r_s = 0.0 if pd.isna(r_s) else r_s
                s_val *= 1.0 + r_s
                b_val *= 1.0 + r_b

            total = s_val + b_val
            if total <= 0:
                # Ruin: park remainder (should be ~0) in cash.
                s_val, b_val = 0.0, 0.0
                w_cash[i] = 1.0
                continue

            # 2) Record weights BEFORE any quarter-end rebalance: these are
            # the weights actually held during day i, so AlgoResult attributes
            # day i's return to the pre-rebalance portfolio. Fixed Oct 2026:
            # weights were recorded post-rebalance, crediting the quarter-end
            # day's return to weights only decided at its close.
            total = s_val + b_val
            if total > 0:
                in_cash = self.use_override and bool(override_active.iloc[i])
                w_stock[i] = 0.0 if in_cash else s_val / total
                w_cash[i] = (s_val / total) if in_cash else 0.0
                w_bond[i] = b_val / total
            else:
                w_cash[i] = 1.0

            # 3) Quarter-end mechanics (rebalance at the close; the new
            # weights take effect the next trading day).
            if is_qend[i]:
                tqqq_close = px[self.stock].iloc[i]
                # 8-quarter rolling high (prior 8 quarter-ends).
                qpos = tqqq_q.index.get_loc(date) if date in tqqq_q.index else None
                if qpos is not None and qpos >= 8:
                    roll_high = tqqq_q.iloc[qpos - 8 : qpos].max()
                else:
                    roll_high = np.nan

                # 30-Down trigger.
                if not td_active and pd.notna(roll_high) and roll_high > 0 and tqqq_close <= 0.70 * roll_high:
                    td_active = True
                    td_skips = 2
                    td_quarters = 0

                reset_this_q = False

                if td_active:
                    td_quarters += 1
                    if pd.notna(roll_high) and roll_high > 0 and tqqq_close > 0.70 * roll_high:
                        td_active = False  # recovery exit
                    elif td_quarters >= 8:
                        # Forced base reset + exit.
                        total = s_val + b_val
                        s_val = total * 0.60
                        b_val = total * 0.40
                        signal = s_val
                        td_active = False
                        reset_this_q = True

                # Spike reset: TQQQ +100%/q outside a 30-Down window.
                spiked = False
                if not reset_this_q and qpos is not None and qpos >= 1 and not td_active:
                    qret = tqqq_close / tqqq_q.iloc[qpos - 1] - 1.0
                    if qret >= 1.0:
                        total = s_val + b_val
                        s_val = total * 0.60
                        b_val = total * 0.40
                        signal = s_val
                        spiked = True
                        reset_this_q = True

                # Normal quarterly rebalance.
                if not reset_this_q and not spiked:
                    total = s_val + b_val
                    if s_val >= signal:
                        # Sell signal.
                        if td_active and td_skips > 0:
                            td_skips -= 1  # skip the sell
                        else:
                            surplus = s_val - signal
                            s_val = signal
                            b_val += surplus
                            total = s_val + b_val
                            # Base reset: bonds > 30% after a sell quarter.
                            if b_val / total > 0.30:
                                s_val = total * 0.60
                                b_val = total * 0.40
                                signal = s_val
                                reset_this_q = True
                    else:
                        # Buy signal: pull the shortfall from bonds.
                        shortfall = signal - s_val
                        buy = min(shortfall, 0.90 * b_val, max(0.0, b_val - 0.10 * total))
                        s_val += buy
                        b_val -= buy

                # Advance the signal line (not on reset quarters).
                if not reset_this_q:
                    signal *= 1.0 + self.target_q

        B = (
            pd.DataFrame(
                {self.stock: w_stock, self.bond: w_bond, self.cash: w_cash},
                index=dates,
            )
            .reindex(columns=self.investable)
            .fillna(0.0)
        )

        # First active day must be fully invested.
        first = B[B.sum(axis=1) > 1e-12].index
        assert len(first) > 0
        assert abs(B.loc[first[0]].sum() - 1.0) < 1e-6

        # Runner convention (Convention A): B must be decision-aligned —
        # B[t] = portfolio decided at day t's close, held during day t+1.
        # The loop above records pre-rebalance holdings, i.e. the portfolio
        # HELD during day t (B_pre[t]). Shift back one day so the runner's
        # B.shift(1) credits each day's close-to-close return to the
        # portfolio actually held that day. (Recording pre-rebalance fixed
        # an Oct 2026 AlgoResult-semantics lookahead, but under the
        # runner's shift it double-lags every daily decision by a day;
        # this restores single-lag execution. The SMA override already
        # uses signal_{t-1} for day t's holdings, so the shifted B stays
        # decision-aligned.)
        B_pre = B
        B = B_pre.shift(-1)
        B.iloc[-1] = B_pre.iloc[-1]  # last row never earns; keep for plots

        X_d = px[self.investable].pct_change(fill_method=None).add(1.0).fillna(1.0)

        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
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

    for mode in ["ninesig_base", "ninesig_sma200_override"]:
        cfg = NINESIG_MODE_REGISTRY[mode]
        universe = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = NineSig.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        # Runner convention: B is decision-aligned; shift(1) for next-day
        # execution (same-day would be a 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
