#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

MOMENTUM TURNING POINTS — "SIMPLE" (Goulding / Harvey / Mazzoleni,
AllocateSmartly long-only adaptation)
-------------------------------------------------------------------
Paper idea in brief (summarized, not quoted): two time-series momentum
speeds are read off monthly EXCESS returns (over T-bills): SLOW = sign
of the trailing 12-month return, FAST = sign of the trailing 1-month
return. The 12-month figure is the ARITHMETIC average of the twelve
individual monthly returns, not the compounded return. The four
combinations define market-cycle states — Bull (both non-negative),
Correction (12m up, 1m down), Bear (both negative), Rebound (12m down,
1m up). The paper's MED blend uses a fixed mixing weight a=1/2:
  w_MED = 0.5 * w_SLOW + 0.5 * w_FAST  in {-1, 0, +1},
rebalanced monthly; MED is flat through Corrections and Rebounds.

AllocateSmartly's "Simple" adaptation (what this file implements):
  - Universe: SPY only (benchmark: S&P 500). Long-only, no leverage.
  - Risk-free / cash leg: BIL (1-3m T-bill ETF).
  - At the close on the last trading day of month M, from SPY and BIL
    month-end total-return prices:
      excess_m  = (SPY_m / SPY_{m-1} - 1) - (BIL_m / BIL_{m-1} - 1)
      sig12     = arithmetic mean of excess over trailing 12 months
      sig1      = excess of the most recent month
  - Long-only mapping of the paper's w_MED (Assumption A1):
      Bull       (sig12 >= 0, sig1 >= 0): 100% SPY
      Correction (sig12 >= 0, sig1 <  0):  50% SPY + 50% BIL
      Bear       (sig12 <  0, sig1 <  0): 100% BIL
      Rebound    (sig12 <  0, sig1 >= 0):  50% SPY + 50% BIL
  - Signals computed at month-end M apply to month M+1 (no lookahead).
  - Warmup: 12 monthly excess returns (13 month-ends) of SPY+BIL; no
    weights emitted before that.

Modes:
  mtp_simple — the single long-only adaptation described above.

CITATIONS:
  - Christian L. Goulding, Campbell R. Harvey, Michele G. Mazzoleni,
    "Momentum Turning Points" (SSRN 3489539, 2020). Table D.1/D.2
    (Internet Appendix): MED (a=1/2) Sharpe 0.51, 1969-2018, long/short
    on US Mkt-RF. Note: main-text Table 2's static-speed sweep reports
    a=1/2 Sharpe 0.48 (a=3/4: 0.51); the 0.51 MED figure used as the
    fidelity target comes from Tables D.1/D.2.
  - AllocateSmartly, "Momentum Turning Points" (allocatesmartly.com/
    momentum-turning-points): "Simple" = SPY-only version; differences
    vs authors: (a) long-only, (b) no leverage, (c) trades on SPY data
    (they compute the blending weight on French data), (d) Simple used
    a walked-forward 5-year calculation of the blending weight.

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - Signals use >= 0 for the positive branch, matching the paper's
    "nonnegative" convention.
  - No weights are emitted before sufficient history exists (no
    zero-filling through the warmup).

ASSUMPTIONS (flagged):
  - A1: long-only mapping of w_MED: Bull -> 100% SPY; Correction and
    Rebound (paper: w_MED = 0, flat) -> 50% SPY + 50% BIL; Bear
    (paper: w_MED = -1, short) -> 100% BIL cash. This preserves the
    paper's 0.5 blending magnitudes inside a long-only wrapper.
  - A2: BIL stands in for the T-bill risk-free rate (BIL inception
    2007, so the backtest starts ~2008; the paper used T-bill/French RF).
  - A3: fixed a=1/2 (paper's MED) instead of AllocateSmartly's
    walked-forward 5-year optimal blending weight.
  - A4: SPY-only universe per AllocateSmartly "Simple" (the paper's
    baseline test asset was the US market factor Mkt-RF).

SOURCE:
  - Paper/site: Goulding, Harvey & Mazzoleni (2020), "Momentum Turning Points" (SSRN 3489539); AllocateSmartly "Simple" long-only adaptation
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3489539
  - Status: verified replication of the "Simple" adaptation (paper itself is long/short)
  - What we implemented: Two momentum speeds on monthly SPY excess returns over BIL — SLOW = sign of trailing-12m arithmetic mean, FAST = sign of trailing-1m. Four states: Bull (both >= 0) -> 100% SPY; Correction (12m up, 1m down) -> 50/50; Bear (both < 0) -> 100% BIL; Rebound (12m down, 1m up) -> 50/50. Month-end signals apply to the next month.
  - Our deviations: Long-only SPY/BIL mapping of the paper's MED blend (paper: long/short on Mkt-RF, w in {-1,0,+1}); SPY data instead of French factors; fixed 50/50 in Correction/Rebound (paper's MED weight is walked-forward).
  - Validation: Paper MED Sharpe 0.51 (1969-2018, long/short, Internet Appendix Tables D.1/D.2); our long-only adaptation is not directly comparable — validate directionally.
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

ALGORITHM INTUITION:
  Bets that momentum has two speeds telling different stories: the 12-month speed says which regime you're in, the 1-month speed says whether it's turning. When both agree (Bull/Bear), take the full position; when they disagree (Correction/Rebound), the turn may be starting — halve exposure instead of whipsawing between extremes. It's momentum with a built-in humility dial.

WHEN IT WORKS:
  Clean regime transitions — the 1-month speed catches the turn early (early 2009 rebound, late 2007 breakdown) while the 12-month speed keeps you positioned through noise. The 50/50 states cut whipsaw vs binary momentum.

WHEN IT DOESN'T:
  Choppy markets where the 1-month speed flickers sign monthly — the strategy oscillates between 100% and 50% SPY, bleeding transaction-equivalent drag. Also slow to go full risk-on after V-bottoms (stays 50% through the Rebound state for months).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: long-only (paper is long/short); SPY/BIL instead of Mkt-RF/RF; fixed 50/50 transition states (paper walks the blend weight forward on 5y windows). Replication status: verified on the "Simple" adaptation spec. Key parameters from source: 12m/1m speeds, arithmetic (not compounded) 12m mean, >= 0 nonnegative convention.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: exited late, re-entered at 50%
    Cause: flash crash (both speeds flipped together)
    Mechanism: The 1m speed went negative in March alongside the 12m speed — straight to Bear (100% BIL), correct — but the April rebound put it in Rebound (50/50) for months, capturing only half the fastest recovery on record.
    Recovery: Full risk-on once the 12m speed turned positive.
    Lesson: The Rebound state's caution is the price of the Correction state's protection; V-recoveries are the worst case for two-speed systems.
    [inferred from state logic; needs review]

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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MTP MODE REGISTRY
# ============================================================
MTP_MODE_REGISTRY = {
    "mtp_simple": {
        "label": "Momentum Turning Points — Simple (Goulding/Harvey/Mazzoleni, AS long-only)",
        # Per-algorithm ticker roles — the single place to update tickers.
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "slow_months": 12,
        "fast_months": 1,
        "blend_a": 0.5,
        "citation": (
            "Goulding/Harvey/Mazzoleni 2020 (SSRN 3489539): sign(12m arith-avg excess), "
            "sign(1m excess) -> 4 states; MED w=0.5*wS+0.5*wF. AS 'Simple' adaptation: "
            "long-only, SPY universe, Bull=100% SPY, Correction/Rebound=50/50, Bear=100% BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MomentumTurningPoints": ["mtp_simple"]}


# ============================================================
# MOMENTUM TURNING POINTS
# ============================================================
class MomentumTurningPoints(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MomentumTurningPoints":
        key = mode.lower()

        if key not in MTP_MODE_REGISTRY:
            raise ValueError(f"Unknown MomentumTurningPoints registry mode: {mode}")

        cfg = MTP_MODE_REGISTRY[key].copy()

        return MomentumTurningPoints(
            mode=key,
            slow_months=kwargs.pop("slow_months", cfg["slow_months"]),
            fast_months=kwargs.pop("fast_months", cfg["fast_months"]),
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        mode="mtp_simple",
        slow_months=12,
        fast_months=1,
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=slow_months + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.mode = mode
        self.slow_months = slow_months
        self.fast_months = fast_months

        self.investable = sorted({self.equity, self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # MONTHLY EXCESS RETURNS + STATE SIGNALS
    # --------------------------------------------------------
    def _monthly_signals(self, prices_daily: pd.DataFrame):
        """Month-end SPY/BIL closes, monthly excess returns, and the two
        paper signals evaluated at each month-end M using data through M.

        Returns (prices_m, excess, sig_slow, sig_fast, state) where state
        is one of: Bull / Correction / Bear / Rebound / NaN (warmup).
        """
        px = prices_daily[[self.equity, self.cash]]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        rets = prices_m.pct_change(fill_method=None)
        excess = rets[self.equity] - rets[self.cash]

        # CRITICAL paper convention: the multi-month return is the
        # ARITHMETIC average of the individual monthly returns.
        sig_slow = excess.rolling(self.slow_months).mean()
        sig_fast = excess.rolling(self.fast_months).mean()

        slow_up = sig_slow >= 0
        fast_up = sig_fast >= 0

        state = pd.Series(index=prices_m.index, dtype=object)
        valid = sig_slow.notna() & sig_fast.notna()
        state[valid & slow_up & fast_up] = "Bull"
        state[valid & slow_up & ~fast_up] = "Correction"
        state[valid & ~slow_up & ~fast_up] = "Bear"
        state[valid & ~slow_up & fast_up] = "Rebound"

        return prices_m, excess, sig_slow, sig_fast, state

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in (self.equity, self.cash) if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        valid_dates = []
        for asset in (self.equity, self.cash):
            s = prices_daily[asset].dropna()
            if len(s) < 252:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly 252 required.")
            valid_dates.append(s.index[0])

        # First month-end with a fully-computed pair of signals
        _, _, sig_slow, sig_fast, _ = self._monthly_signals(prices_daily)
        first_signal = sig_slow.notna() & sig_fast.notna()
        first_signal = first_signal[first_signal].index
        if len(first_signal) == 0:
            raise ValueError("No valid momentum-turning-point signal in sample.")
        valid_dates.append(first_signal[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (long-only mapping of w_MED, assumption A1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        _, _, _, _, state = self._monthly_signals(prices_daily)

        B = pd.DataFrame(0.0, index=state.index, columns=self.investable)

        for date, st in state.items():
            row = pd.Series(0.0, index=self.investable)
            if pd.isna(st):
                # Warmup: no position.
                B.loc[date] = row
                continue
            if st == "Bull":
                row[self.equity] = 1.0
            elif st == "Bear":
                row[self.cash] = 1.0
            else:  # Correction or Rebound: paper w_MED = 0 -> 50/50 long-only
                row[self.equity] = 0.5
                row[self.cash] = 0.5
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly MTP weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Signal at month-end M applies to month M+1 (no lookahead).
        # Convention A: B_d is decision-aligned; the runner's B.shift(1)
        # moves each month-end decision to the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily MTP weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    tickers = list(MTP_MODE_REGISTRY["mtp_simple"]["tickers"].values())
    print("Downloading SPY+BIL (yfinance, from 1990)...")
    prices = yf.download(tickers, start="1990-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    # ---------------- long-only Simple ----------------
    algo = MomentumTurningPoints.from_registry("mtp_simple")
    res = algo.run(prices)

    # Runner convention: B is decision-aligned; shift(1)
    # for next-day execution (same-day = 1-day lookahead).
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    active = res.B.sum(axis=1).shift(1).fillna(0) > 1e-12
    rets = rets.loc[active]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)

    # ---------------- SPY buy-and-hold (same window) ----------------
    spy_rets = res.X[algo.config["tickers"]["equity"]].loc[rets.index] - 1.0
    spy_eq = (1 + spy_rets).cumprod()
    spy_stats = compute_stats(spy_eq)

    print("\n===== MTP Simple (long-only, SPY/BIL) =====")
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%}"
    )
    print("===== SPY buy-and-hold (same window) =====")
    print(f"CAGR: {spy_stats['CAGR']:.2%} | Sharpe: {spy_stats['Sharpe']:.2f} | MaxDD: {spy_stats['MaxDD']:.2%}")

    # ---------------- state sanity checks ----------------
    _, excess, _, _, state = algo._monthly_signals(prices)
    print("\nState frequencies (month-ends with signal):")
    print(state.value_counts(dropna=False).to_string())
    for probe in ["2008-10-31", "2008-11-30", "2009-02-28", "2020-02-29", "2020-03-31", "2020-04-30", "2022-06-30"]:
        probe = pd.Timestamp(probe)
        if probe in state.index:
            print(f"  {probe.date()}: {state.loc[probe]}")

    # ---------------- paper-exact long/short MED fidelity check ----------------
    # Paper: w_MED(t) = 0.5*sign(sig12) + 0.5*sign(sig1) in {-1,0,+1};
    # strategy month-t+1 return = w_MED(t) * excess(t+1). Sharpe is on the
    # excess-return series (mean/std*sqrt(12)), per the paper's Table D.1/D.2.
    sig = pd.DataFrame(index=state.index)
    sig["w"] = np.nan
    sig.loc[state == "Bull", "w"] = 1.0
    sig.loc[state == "Bear", "w"] = -1.0
    sig.loc[state.isin(["Correction", "Rebound"]), "w"] = 0.0
    w = sig["w"].dropna()
    ls_rets = w.shift(1) * excess.reindex(w.index)  # signal t-1 -> return t
    ls_rets = ls_rets.dropna()
    ls_sharpe = ls_rets.mean() / ls_rets.std() * np.sqrt(12)
    print("\n===== Paper-exact long/short MED fidelity check =====")
    print(
        f"Window: {ls_rets.index[0].date()} -> {ls_rets.index[-1].date()} | "
        f"Sharpe (excess): {ls_sharpe:.2f} | paper MED Sharpe: 0.51 "
        f"(Tables D.1/D.2, 1969-2018, US Mkt-RF, long/short)"
    )


if __name__ == "__main__":
    main()
