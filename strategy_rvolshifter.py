#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: u/Wongkok (Reddit) (2024), "A-RVol Shifter (BestFolio card)"
  - URL: https://bestfolio.app/strategies/rvol-shifter
  - Status: labeled reconstruction
  - What we implemented: Daily 3-state vol-regime machine: TQQQ (aggressive) / QLD (moderate) / BIL (defensive, cash-only variant).
  - Our deviations: RVol/VR/credit-tripwire definitions assumed (card doesn't define); MODERATE→AGGRESSIVE re-entry is the mirror image (assumed).
  - Validation: Ours 5.59%/0.2353/-62.61% (2010-11-24→2026-10-09) was PRE-FIX.
    Oct 10 2026 fix (defensive-state trap: dropped VR from DEF→QLD re-entry,
    commit a1aaf97) changed behavior materially. POST-FIX ours (2026-10-12):
    cashonly 18.82%/0.582/-74.53%, vrfix 27.53%/0.641/-78.90%,
    qqqrvol 24.80%/0.708/-52.29%, novr 30.92%/0.663/-77.82%
    (2010-11-26→2026-10-12). Sep2026 ours -0.18% vs Scoreboard 8.70%;
    YTD2026 ours 18.85% vs Scoreboard 2.50% — Sep still differs on re-entry timing

Created on Oct 9 2026

@author: maulin

A-RVol Shifter — u/Wongkok (Reddit, 2024), via BestFolio
-------------------------------------------------------
Daily 3-state volatility-regime machine over Nasdaq leverage:

  State AGGRESSIVE (100% TQQQ)
      -> MODERATE (100% QLD) if RVol > 18% or VR > 1.25
         or SPY < SMA200 - 3%
  State MODERATE (100% QLD)
      -> DEFENSIVE if RVol > 36% or VR > 1.40 or credit < -4%
      -> AGGRESSIVE if RVol < 18% and VR < 1.25
         and SPY > SMA200 - 3%                       (ASSUMPTION)
  State DEFENSIVE (Cash-Only variant: 100% BIL)
      -> MODERATE if RVol < 25% and VR < 1.10
         and SPY > SMA200 - 1.5%

Only one state transition per day. The "Cash-Only" variant holds T-bills
in the defensive state instead of rotating among TLT/GLD/XLU/XLE.

CITATIONS:
  - u/Wongkok (Reddit, 2024); BestFolio strategy card "A-RVol Shifter":
    https://bestfolio.app/strategies/rvol-shifter
  - BestFolio, "TAA Scoreboard September 2026" (row "RVol Shifter
    Cash-Only": Sep +8.7%, YTD +2.5%, 1Y -5.3%):
    https://bestfolio.app/blog/taa-scoreboard-2026-09

ASSUMPTIONS / NOTES (the public card does not define these):
  - RVol = 20-trading-day realized volatility of SPY, annualized, in
    percent. Validated against the scoreboard: with SPY-based RVol the
    replication gives YTD 2026 +3.1% vs the published +2.5% (QQQ-based
    RVol gives +43.8% — decisively rejected; TQQQ-based RVol degenerates
    the TQQQ state). The September 2026 defensive->QLD re-entry timing
    still differs (+0.3% vs +8.7%), a threshold/timing nuance.
  - VR (volatility ratio) = spot VIX / RVol.
  - "credit < -4%" = 60-trading-day total return of HYG below -4%
    (one-way tripwire; no credit condition on re-entry, matching the
    card).
  - SMA = 200-day simple moving average of SPY daily closes (the August
    scoreboard variant is named "Wongkok 200SMA").
  - MODERATE -> AGGRESSIVE re-entry is the mirror image of the
    AGGRESSIVE -> MODERATE downshift (card is silent).
  - Initial state on the first valid date: AGGRESSIVE; the transition
    logic then applies from day one.
  - Daily signals on daily closes; positions applied the NEXT trading day
    (no lookahead).
  - Real fund history only: TQQQ launched 2010-02-11, so the honest
    backtest window starts late 2010 (200-day SMA warmup).

ALGORITHM INTUITION:
  A daily 3-state volatility-regime machine: low vol → aggressive (TQQQ), medium vol → moderate (QLD), high vol → defensive (BIL). Bets volatility regimes persist long enough to ride.

WHEN IT WORKS:
  Persistent vol regimes — long calm stretches where TQQQ compounds, and clean vol spikes where the machine exits to cash early.

WHEN IT DOESN'T:
  Whipsaw vol — rapid regime flips churn between TQQQ/QLD/BIL, and each flip realizes volatility decay; flash spikes that reverse before the machine re-enters.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: RVol/VR/credit-tripwire definitions assumed (card doesn't define); MODERATE→AGGRESSIVE re-entry is the mirror image (assumed). Replication status: assumed.

DRAWDOWN ANATOMY:
  - Episode: 2022: -60% to -80% for 3x equity strategies
    Cause: volatility decay + grinding bear
    Mechanism: Daily-reset leverage in a choppy downtrend: down 2% one day (-6% at 3x), up 2% the next (+6% on the smaller base) = permanent decay. The grinding bear maximized decay while the trend signal whipsawed.
    Recovery: Requires 300-400% gains from the bottom — effectively permanent impairment for buy-and-hold leveraged.
    Lesson: Leveraged strategies are only viable with a timing signal that avoids the worst days AND the chop. In sideways/high-vol regimes, turn OFF — decay will eat the strategy alive.
    [observed 2022; volatility decay is mathematical]
  - Episode: Mar 2020: -50% to -70% in weeks for mistimed 3x exposure
    Cause: flash crash
    Mechanism: Full leveraged exposure into a 35% drawdown = 70%+ loss before any signal can react. Daily leverage has no circuit breaker.
    Recovery: Mathematically near-impossible from buy-and-hold; requires the timing signal to have exited first.
    Lesson: The timing signal is the entire strategy — leverage without a proven crash-avoidance signal is speculation, not investing.
    [observed Mar 2020]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_replication.csv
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
    "yahoo": ["BIL", "HYG", "QLD", "QQQ", "SPY", "TQQQ", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RVOL SHIFTER MODE REGISTRY
# ============================================================
# Each mode carries its own threshold set ("th"). The original
# "rvolshifter_cashonly" keeps the card's thresholds verbatim.
# Variants recalibrate or remove the VR tripwire (see BUG NOTE below).
RVOLSHIFTER_MODE_REGISTRY = {
    "rvolshifter_cashonly": {
        "tickers": {
            "aggressive": "TQQQ",
            "moderate": "QLD",
            "defensive": "BIL",
            "signal_equity": "SPY",
            "signal_vol": "SPY",
            "vix": "^VIX",
            "credit": "HYG",
        },
        "label": "A-RVol Shifter Cash-Only (scoreboard variant)",
        "citation": ("u/Wongkok (2024); 3-state machine TQQQ/QLD/cash on realized-vol, VIX/RVol and credit tripwires"),
        "th": {
            # (rvol, vr, spy_band); vr=None disables the VR tripwire
            "tqqq_to_qld": (18.0, 1.25, 0.97),
            "qld_to_def": (36.0, 1.40, -0.04),  # (rvol, vr, credit)
            "qld_to_aggr": (18.0, 1.25, 0.97),  # re-entry gate
            "def_to_qld": (25.0, 0.985),  # (rvol, spy_band)
        },
    },
    "rvolshifter_vrfix": {
        "tickers": {
            "aggressive": "TQQQ",
            "moderate": "QLD",
            "defensive": "BIL",
            "signal_equity": "SPY",
            "signal_vol": "SPY",
            "vix": "^VIX",
            "credit": "HYG",
        },
        "label": "A-RVol Shifter Cash-Only, VR tripwire recalibrated",
        "citation": (
            "u/Wongkok (2024) structure; VR thresholds recalibrated to the empirical VR distribution (see BUG NOTE)"
        ),
        "th": {
            # VR=1.25/1.40 sat BELOW the VR median (1.35) and fired on
            # 59%/45% of days. Tail levels: p90=1.99, p95=2.24.
            "tqqq_to_qld": (18.0, 2.00, 0.97),
            "qld_to_def": (36.0, 2.25, -0.04),
            "qld_to_aggr": (18.0, 1.50, 0.97),
            "def_to_qld": (25.0, 0.985),
        },
    },
    "rvolshifter_qqqrvol": {
        "tickers": {
            "aggressive": "TQQQ",
            "moderate": "QLD",
            "defensive": "BIL",
            "signal_equity": "SPY",
            "signal_vol": "QQQ",
            "vix": "^VIX",
            "credit": "HYG",
        },
        "label": "A-RVol Shifter Cash-Only, QQQ-based RVol",
        "citation": (
            "u/Wongkok (2024) structure; RVol (and hence VR) computed on QQQ — the index the traded ETFs track"
        ),
        "th": {
            # With QQQ-based RVol, VR median is 1.07, so the card's
            # 1.25/1.40 thresholds sit at ~p65/p80 (tail-ish), not below
            # the median as with SPY-based RVol.
            "tqqq_to_qld": (18.0, 1.25, 0.97),
            "qld_to_def": (36.0, 1.40, -0.04),
            "qld_to_aggr": (18.0, 1.25, 0.97),
            "def_to_qld": (25.0, 0.985),
        },
    },
    "rvolshifter_novr": {
        "tickers": {
            "aggressive": "TQQQ",
            "moderate": "QLD",
            "defensive": "BIL",
            "signal_equity": "SPY",
            "signal_vol": "SPY",
            "vix": "^VIX",
            "credit": "HYG",
        },
        "label": "A-RVol Shifter Cash-Only, no VR tripwire",
        "citation": (
            "u/Wongkok (2024) structure; VR tripwire removed — vol "
            "regime carried by absolute RVol + trend + credit only"
        ),
        "th": {
            "tqqq_to_qld": (18.0, None, 0.97),
            "qld_to_def": (36.0, None, -0.04),
            "qld_to_aggr": (18.0, None, 0.97),
            "def_to_qld": (25.0, 0.985),
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RVolShifter": ["rvolshifter_cashonly", "rvolshifter_vrfix", "rvolshifter_qqqrvol", "rvolshifter_novr"]}

SMA_DAYS = 200
RVOL_DAYS = 20
CREDIT_DAYS = 60

# BUG NOTE (2026-10-10): the card's VR tripwires (1.25/1.40) are
# miscalibrated against the empirical VR distribution. VR = spot VIX /
# 20-day SPY realized vol has median 1.35 — the variance risk premium
# means implied vol structurally exceeds trailing realized vol — so the
# downshift tripwire fired on 59% of days and the defensive tripwire on
# 45%. Measured 2010-11-24->2026-10-09: 138/154 AGGR->MOD downshifts and
# 914/1087 MOD->DEF downshifts were caused by VR alone; the machine
# ping-ponged MOD<->DEF ~933 round trips (137x/yr turnover) and TQQQ was
# constantly interrupted. The 2026-10-10(a) fix dropped VR from the
# DEF->MOD re-entry only; the downshift tripwires are the actual noise
# source. Variants: rvolshifter_vrfix (tail thresholds), qqqrvol
# (QQQ-based RVol, VR median 1.07), novr (VR removed).

STATE_AGGR = 0
STATE_MOD = 1
STATE_DEF = 2


# ============================================================
# A-RVOL SHIFTER
# ============================================================
class RVolShifter(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RVolShifter":
        key = mode.lower()

        if key not in RVOLSHIFTER_MODE_REGISTRY:
            raise ValueError(f"Unknown RVolShifter registry mode: {mode}")

        cfg = RVOLSHIFTER_MODE_REGISTRY[key].copy()
        th = cfg.pop("th")

        return RVolShifter(
            mode=key,
            th=th,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        mode="rvolshifter_cashonly",
        th=None,
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_days=SMA_DAYS + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.aggressive = tickers["aggressive"]
        self.moderate = tickers["moderate"]
        self.defensive = tickers["defensive"]
        self.signal_equity = tickers["signal_equity"]
        self.signal_vol = tickers["signal_vol"]
        self.vix = tickers["vix"]
        self.credit = tickers["credit"]
        self.mode = mode
        # Per-mode threshold set (see registry "th").
        if th is None:
            th = RVOLSHIFTER_MODE_REGISTRY[mode]["th"]
        self.th = dict(th)

        self.investable = [self.aggressive, self.moderate, self.defensive]
        # dedupe: signal_vol may equal signal_equity (both SPY)
        self.required = list(
            dict.fromkeys(self.investable + [self.signal_equity, self.signal_vol, self.vix, self.credit])
        )

    # --------------------------------------------------------
    # DAILY STATE WEIGHTS (signal date t, using data through t)
    # --------------------------------------------------------
    def _compute_daily_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.required].copy()

        spy = px[self.signal_equity]
        sma200 = spy.rolling(SMA_DAYS).mean()

        # RVol: 20-day realized vol of signal_vol, annualized, in percent.
        qqq_ret = px[self.signal_vol].pct_change()
        rvol = qqq_ret.rolling(RVOL_DAYS).std() * np.sqrt(252) * 100.0

        # VR: spot VIX divided by realized vol.
        vr = px[self.vix] / rvol.replace(0.0, np.nan)

        # Credit tripwire: 60-day total return of HYG.
        credit_ret = px[self.credit].pct_change(CREDIT_DAYS)

        valid = sma200.notna() & rvol.notna() & vr.notna() & credit_ret.notna()
        first = valid.idxmax()

        t2q_rvol, t2q_vr, t2q_band = self.th["tqqq_to_qld"]
        q2d_rvol, q2d_vr, q2d_credit = self.th["qld_to_def"]
        q2a_rvol, q2a_vr, q2a_band = self.th["qld_to_aggr"]
        d2q_rvol, d2q_band = self.th["def_to_qld"]

        state = pd.Series(np.nan, index=px.index, dtype=float)
        state.loc[first] = STATE_AGGR
        prev = STATE_AGGR

        for dt in px.index[px.index > first]:
            rv, v, cr = rvol.loc[dt], vr.loc[dt], credit_ret.loc[dt]
            sp, sm = spy.loc[dt], sma200.loc[dt]
            if prev == STATE_AGGR:
                down = (rv > t2q_rvol) or (sp < sm * t2q_band)
                if t2q_vr is not None:
                    down = down or (v > t2q_vr)
                if down:
                    prev = STATE_MOD
            elif prev == STATE_MOD:
                down = (rv > q2d_rvol) or (cr < q2d_credit)
                if q2d_vr is not None:
                    down = down or (v > q2d_vr)
                if down:
                    prev = STATE_DEF
                else:
                    up = (rv < q2a_rvol) and (sp > sm * q2a_band)
                    if q2a_vr is not None:
                        up = up and (v < q2a_vr)
                    if up:
                        prev = STATE_AGGR
            else:  # STATE_DEF
                if rv < d2q_rvol and sp > sm * d2q_band:
                    prev = STATE_MOD
            state.loc[dt] = prev

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B.loc[state == STATE_AGGR, self.aggressive] = 1.0
        B.loc[state == STATE_MOD, self.moderate] = 1.0
        B.loc[state == STATE_DEF, self.defensive] = 1.0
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
        # Convention A (2026-10-15 #143 fix): B[t] = signal DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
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

    for mode in ["rvolshifter_cashonly"]:
        cfg = RVOLSHIFTER_MODE_REGISTRY[mode]
        tickers = list(cfg["tickers"].values())

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = RVolShifter.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(
            f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | $1 -> ${equity.iloc[-1]:.2f}"
        )


if __name__ == "__main__":
    main()
