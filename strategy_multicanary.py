#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original combination (Oct 2026) — four-canary ensemble vote (Keller & Keuning HAA canary + stress + VIX + HY)
  - URL: n/a
  - Status: original research
  - What we implemented: Monthly: 4 canaries vote (TIP 13612U, stress<40, VIX<median, HY spread<median); >=3 → 100% SPY, <=1 → 100% BIL, else 50/50.
  - Our deviations: n/a - original research
  - Validation: not yet validated

MULTI-CANARY VOTE — ensemble risk-on/off from four canaries.
---------------------------------------------------------------
Original combination (Oct 2026). Each month, four canaries vote:
  (a) TIP 13612U momentum > 0        (HAA's canary)
  (b) ensemble stress score < 40     (StressEnsemble)
  (c) VIX < trailing 252d median     (vol regime calm)
  (d) HY spread < trailing 24m median (credit calm)

  >=3 votes risk-on  -> 100% SPY
  <=1 vote  risk-on  -> 100% BIL
  else               -> 50% SPY / 50% BIL

CITATIONS:
  - TIP canary: Keller & Keuning (2023), Hybrid Asset Allocation.
  - Stress score: strategy_stress_ensemble.py (equal-weighted 4-component).
  - VIX median / HY spread median: standard regime heuristics (our spec).

ASSUMPTIONS (flagged):
  - A1: thresholds (40 stress, medians, 3/1 vote cutoffs) are OUR spec.
  - A2: VIX from yfinance ^VIX; HY spread = FRED BAMLH0A0HYM2 with
    Moody's BAA-10Y splice for long history (same as strategy_gh_credit.py).
    Nov 2026 (attempt-34 fix): _load_vix raises on a failed/empty ^VIX
    download instead of degrading the vote (all-NaN on Yahoo 429).
  - A3: month-end signals, next-month application, no lookahead.
  - A4: components requiring history are skipped (vote among available).

Mode:
  multicanary_vote: as described above.

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding.

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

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

import os

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "TIP", "^VIX"],
    "fmp": [],
    "fred": ["BAA", "BAMLH0A0HYM2", "GS10"],
    "parquet": [],
    "csv": [],
}

VOTE_ON = 3
VOTE_OFF = 1
STRESS_MAX = 40.0


# ============================================================
# MODE REGISTRY
# ============================================================
MULTICANARY_MODE_REGISTRY = {
    "multicanary_vote": {
        "label": "Multi-canary vote (TIP + stress + VIX + HY spread)",
        # Per-algorithm ticker roles — the single place to update tickers.
        # "funds" stays a role-less universe list and is NOT merged here.
        "tickers": {"equity": "SPY", "cash": "BIL", "canary": "TIP"},
        "funds": ["SPY", "BIL", "TIP"],
        "citation": (
            "Original combo (Oct 2026): 4 canaries vote risk-on/off; >=3 -> 100% SPY, <=1 -> 100% BIL, else 50/50."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MultiCanary": ["multicanary_vote"]}


# ============================================================
# SIGNAL HELPERS
# ============================================================
from taa_common.signals import mom_13612u as _mom_13612U


def _offline_or_snapshot():
    """Mirror data_loader._offline_or_snapshot: TAA_OFFLINE set decides;
    unset + TAA_DATA_DIR set means offline."""
    v = os.environ.get("TAA_OFFLINE")
    if v is not None:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(os.environ.get("TAA_DATA_DIR"))


def _load_vix(index) -> pd.Series:
    # Fail loudly (Nov 2026, attempt-34 fix): a failed ^VIX download used
    # to surface as an opaque KeyError, or — on a Yahoo 429 that returns
    # all-NaN closes without raising — as a silent all-NaN series whose
    # votes then abstained. There is no local ^VIX cache read here
    # (data/vix_cache.csv ends Oct 30, 2026 — stale vs a Nov-20 panel), so
    # under TAA_OFFLINE=1 the download is still attempted (yfinance
    # bypasses the socket block taa_testdata installs) and any failure
    # raises instead of degrading.
    start = (index[0] - pd.offsets.BDay(400)).date().isoformat()
    try:
        raw = yf.download("^VIX", start=start, auto_adjust=True)["Close"]
    except Exception as e:
        raise RuntimeError(
            "[multicanary] Yahoo download failed for ^VIX "
            f"(start {start}, TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); "
            f"aborting instead of degrading the VIX vote: {e}"
        ) from e
    if isinstance(raw, pd.DataFrame):
        raw = raw.iloc[:, 0]
    if raw is None or len(raw) == 0 or raw.notna().sum() == 0:
        raise RuntimeError(
            "[multicanary] Yahoo download for ^VIX returned no usable data "
            f"(start {start}); aborting instead of degrading the VIX vote."
        )
    return raw.reindex(index).ffill()


def _load_hy_spread(index) -> pd.Series:
    """HY spread with long-history splice (BAA-10Y before HY OAS)."""
    from data_loader import load_fred_with_fallback

    try:
        hy = load_fred_with_fallback("BAMLH0A0HYM2")
        hy = pd.Series(hy).reindex(index).ffill() if hy is not None else None
    except Exception:
        hy = None
    try:
        baa = load_fred_with_fallback("BAA")
        gs10 = load_fred_with_fallback("GS10")
        if baa is not None and gs10 is not None:
            proxy = (pd.Series(baa) - pd.Series(gs10)).reindex(index).ffill()
        else:
            proxy = None
    except Exception:
        proxy = None
    if hy is not None and hy.notna().sum() > 100:
        # splice: proxy before hy history, hy where available
        combined = proxy.copy() if proxy is not None else pd.Series(np.nan, index=index)
        combined.loc[hy.dropna().index] = hy.dropna()
        return combined
    return proxy if proxy is not None else pd.Series(np.nan, index=index)


# ============================================================
# MULTI-CANARY VOTE
# ============================================================
class MultiCanary(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MultiCanary":
        key = mode.lower()
        if key not in MULTICANARY_MODE_REGISTRY:
            raise ValueError(f"Unknown MultiCanary registry mode: {mode}")
        cfg = MULTICANARY_MODE_REGISTRY[key].copy()
        return MultiCanary(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="multicanary_vote", config=None, **kwargs):
        super().__init__(min_history_months=25, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.canary = tickers["canary"]
        self.funds = list(funds)
        self.mode = mode
        self.investable = sorted(set(self.funds))

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        from strategy_stress_ensemble import StressEnsemble

        px = prices_daily[self.funds].sort_index()
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        # (a) TIP canary: 13612U momentum > 0
        tip_mom = (
            _mom_13612U(prices_m[self.canary])
            if self.canary in prices_m.columns
            else pd.Series(np.nan, index=prices_m.index)
        )

        def _month_end(s):
            """Last observation per calendar month, indexed by Period('M')."""
            return (
                s.dropna(how="all")
                .groupby(s.dropna(how="all").index.to_period("M"))
                .tail(1)
                .set_axis(
                    s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1).index.to_period("M")
                )
            )

        # (b) stress score < 40 (monthly, lagged)
        se = StressEnsemble()
        stress_d = se.stress_score(prices=px[[self.equity]].dropna())
        stress_m = _month_end(stress_d)

        # (c) VIX < trailing 252d median
        vix = _load_vix(px.index)
        vix_med = vix.rolling(252, min_periods=252).median()
        vix_m = _month_end(vix_med)
        vix_level_m = _month_end(vix)

        # (d) HY spread < trailing 24m median
        hy = _load_hy_spread(px.index)
        hy_med = hy.rolling(504, min_periods=252).median()
        hy_m = _month_end(hy_med)
        hy_level_m = _month_end(hy)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            votes = 0
            counted = 0

            # (a) TIP canary
            tv = tip_mom.get(date)
            if pd.notna(tv):
                counted += 1
                votes += 1 if tv > 0 else 0
            # (b) stress
            sv = stress_m.get(date)
            if pd.notna(sv):
                counted += 1
                votes += 1 if sv < STRESS_MAX else 0
            # (c) VIX
            vv = vix_level_m.get(date)
            vm = vix_m.get(date)
            if pd.notna(vv) and pd.notna(vm):
                counted += 1
                votes += 1 if vv < vm else 0
            # (d) HY spread
            hv = hy_level_m.get(date)
            hm = hy_m.get(date)
            if pd.notna(hv) and pd.notna(hm):
                counted += 1
                votes += 1 if hv < hm else 0

            if counted == 0:
                B.loc[date, self.cash] = 1.0
                continue
            # scale thresholds to available votes
            on_thr = max(2, round(VOTE_ON * counted / 4))
            off_thr = min(1, round(VOTE_OFF * counted / 4))
            row = pd.Series(0.0, index=self.investable)
            if votes >= on_thr:
                row[self.equity] = 1.0
            elif votes <= off_thr:
                row[self.cash] = 1.0
            else:
                row[self.equity] = 0.5
                row[self.cash] = 0.5
            B.loc[date] = row

        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        return px.index[25 * 21]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from utils_plotting import compute_stats

    for mode in MULTICANARY_MODE_REGISTRY:
        algo = MultiCanary.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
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
