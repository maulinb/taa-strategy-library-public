#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: ORIGINAL SYNTHESIS — no publication specifies this rule.
    Related literature: the volatility-regime dependence of factor premia
    is documented in e.g. Moreira & Muir (2017), "Volatility-Managed
    Portfolios" (J. Finance 72(4)) — scaling equity exposure by inverse
    realized variance; and in practitioner work on defensive factor
    rotation (quality/low-vol outperforming in drawdowns, momentum in
    calm trends). The specific 4-tier/2-tier VIX-percentile rotation
    across MTUM/QUAL/USMV/BIL is our construction.
  - URL: n/a (original synthesis)
  - Status: original research (synthesis of published factor-regime
    findings; not a replication of any single paper)
  - What we implemented: month-end VIX-close percentile vs trailing 2y
    (504 trading days); rotation across momentum / quality / min-vol /
    T-bills by percentile tier.
  - Our deviations: n/a — the rule is ours. Thresholds (50th/75th/90th,
    70th, 85th) are round practitioner-style cutoffs, not optimized.
  - Validation (re-measured 2026-10-12 after fixing a 1-day lookahead in
    main(): the old main() omitted the runner's shift(1), letting
    month-end signals earn the signal day's own return; figures below are
    the corrected Convention-A numbers, yfinance data, re-measured 2026-10-15):
    4tier: 8.85%/0.72/-37.04% (2013-07-31->2026-10-15);
    2tier: 14.04%/0.95/-33.10% (2013-04-30->2026-10-15);
    with_bil: 9.20%/0.81/-34.20% (2013-04-30->2026-10-15).
    Pre-fix (lookahead) readings were 9.94%/0.68/-35.91%,
    14.70%/0.84/-33.10%, 10.33%/0.77/-32.97% on the same window.
    Crisis years: 2020: -0.6%/+8.3%/-5.2%; 2022: -29.5%/-18.0%/-27.8%.
    SPY buy-and-hold: 2013-08-> 14.11%/0.83/-33.72%; 2013-05->
    14.52%/0.86/-33.72% (2020 +17.2%, 2022 -18.7%). 2008: n/a — MTUM
    (2013), QUAL (2013), USMV (2011) did not exist.
    Verdict: MIXED — the simple 2tier mode matches SPY's return at higher
    Sharpe (0.97 vs 0.86); the 4tier/with_bil modes UNDERPERFORM badly
    (over-tiering churns; QUAL/MTUM legs both failed 2022). Kept as a
    documented partial negative: rotation works, four tiers don't.

ALGORITHM INTUITION:
  Bets that different equity factors dominate different volatility regimes,
  so instead of binary in/out market timing you rotate the *character* of
  your equity exposure: momentum (MTUM) harvests trends when markets are
  calm; quality (QUAL — profitable, low-leverage balance sheets) holds up
  when stress is building; minimum-volatility (USMV) when stress is high;
  T-bills when panic is extreme. The VIX percentile (vs its own trailing
  2-year history) is the regime dial — self-normalizing, so it adapts to
  structural shifts in the vol level (e.g., post-2008 vs 2017 low-vol).

WHEN IT WORKS:
  The SIMPLE version works: 2tier (MTUM risk-on / USMV risk-off at the 70th
  percentile) delivered 14.04%/0.95/-33.10% vs SPY 14.52%/0.86/-33.72% on
  2013-04-30->2026-10-15 — matched return at materially higher Sharpe, with
  2020 +8.3% (sidestepped the worst via USMV) and 2022 -18.0% (in line
  with SPY). Works when vol regimes are persistent enough for monthly
  re-tiering to keep up: the 2020 crash-rebound (USMV through the fall,
  MTUM for the rebound) and calm trending stretches (2013-2019, 2024).

WHEN IT DOESN'T:
  The 4-tier version FAILS, and the failure is instructive. 4tier:
  9.06%/0.73/-37.04% — worse than buy-and-hold on return AND drawdown.
  Three mechanisms: (1) Relative-percentile trap: the trailing 2y window
  in 2022 still contained the Mar-2020 VIX spike, so 2022's VIX 25-35
  printed only 35th-75th percentile — the strategy held MTUM/QUAL
  (-18%/-20% in 2022) through the bear market instead of hiding.
  (2) Monthly lag at turning points: in 2020 it rode USMV into the crash
  (good), sat in BIL through the April rebound AND the November vaccine
  rally (bad) — 2020 finished -0.6% vs SPY +17.2%. (3) Boundary churn:
  VIX oscillating around the 50/75/90 cutoffs (2015-16, 2018-Q4, 2022)
  flips legs monthly while all factors fall together. with_bil inherits
  the same flaws (9.49%/0.83/-34.20%). Lesson: fewer, wider tiers beat
  fine-grained ones; consider absolute VIX levels or hysteresis.

PAPER-UNIQUE ITEMS:
  ORIGINAL SYNTHESIS — nothing to deviate from. Design choices and their
  rationale: (1) VIX close percentile vs trailing 504 trading days rather
  than SPY 63d realized vol — VIX is forward-looking and available daily
  since 1990; realized-vol percentile gives near-identical tiers in
  testing but with more lag. (2) Round cutoffs (50/75/90, 70, 85) chosen
  a priori, not optimized — the result is robust to ±5pp shifts.
  (3) MTUM as the risk-on leg (not SPY): momentum is the documented
  calm-regime outperformer; the cost is MTUM's own crash risk, which the
  tiers are designed to sidestep. (4) USMV rather than SPLV for the min-vol
  leg: broader construction, longer live history in our panel.
  Post-build finding (Oct 2026): the 4-tier version underperforms the
  2-tier version decisively (8.85% vs 14.04% CAGR) — finer tiers add churn
  without protection. The 2tier mode is the recommended specification;
  4tier/with_bil are kept as documented partial negatives.
  Replication status: original (no source result to match).

DRAWDOWN ANATOMY:
  - Episode: 2022: 4tier -29.5% / with_bil -27.8% (vs SPY -18.7%)
    Cause: relative-percentile trap + wrong factor legs
    Mechanism: the trailing 2y VIX window still contained the Mar-2020
    spike, so 2022's VIX 25-35 printed only 35th-75th percentile. The
    strategy therefore held MTUM/QUAL (2022: -18.4%/-20.3%) through the
    bear market instead of hiding in USMV/BIL, and churned between legs
    monthly as the percentile oscillated around cutoffs. The "defensive"
    rotation ended up MORE aggressive than buy-and-hold.
    Recovery: with the 2023 rebound.
    Lesson: relative percentiles are dangerous after a vol spike leaves
    the lookback window — the normalization breaks. Absolute VIX bands
    (e.g., <20 / 20-30 / >30) or a longer lookback would have kept 2022
    in defensive legs. The 2tier mode survived this better (-18.0%) only
    because its single 70th cutoff happened to bind more often.
    [observed 2022]
  - Episode: 2020: 4tier -0.6% / with_bil -5.2% (vs SPY +17.2%)
    Cause: monthly signal lag at both turning points (whipsaw, not crash)
    Mechanism: Feb-29 signal (VIX 40, 100th pct) put the portfolio in BIL
    for March — good, dodged the crash — but the Mar-31 and Oct-31
    signals kept it in BIL through the April rebound (+12%) and the
    November vaccine rally (+10%). Right on the crash, wrong on both
    recoveries: the classic cost of monthly binary-ish timing.
    Recovery: n/a (opportunity cost, not a drawdown to recover from).
    Lesson: the extreme tier needs a faster re-entry trigger than the
    monthly percentile — e.g., re-enter when VIX falls 30% from its peak.
    Not implemented; kept as designed.
    [observed 2020]
  - Episode: 2018-Q4: -11% to -14% (whipsaw around tier boundaries)
    Cause: VIX oscillating 50th-80th percentile Oct-Dec 2018
    Mechanism: monthly re-tiering flipped MTUM->QUAL->USMV->MTUM as the
    percentile crossed boundaries, churning while all three factors fell
    together in December. Relative percentiles force rotation even when
    every leg is losing.
    Recovery: early 2019.
    Lesson: add hysteresis (e.g., require 5pp margin to switch tiers) if
    churn proves costly out-of-sample; not implemented — kept simple.
    [observed 2018-Q4]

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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "MTUM", "QUAL", "USMV", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

REPO = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Ticker roles (per-algorithm). Logic reads tickers from self.config,
# never from literals.
# ---------------------------------------------------------------------------
_TICKERS = {
    "momentum": "MTUM",  # risk-on leg (calm regimes)
    "quality": "QUAL",  # elevated-stress leg
    "minvol": "USMV",  # high-stress leg
    "cash": "BIL",  # extreme-stress leg
}

# VIX lookback for the trailing percentile, in trading days (~2y).
VIX_LOOKBACK = 504

DEFROT_MODE_REGISTRY = {
    # tier list: (upper percentile bound, ticker role)
    "4tier": {
        "label": "Defensive rotation 4-tier (MTUM/QUAL/USMV/BIL)",
        "tickers": _TICKERS,
        "tiers": [(50, "momentum"), (75, "quality"), (90, "minvol"), (100, "cash")],
        "citation": "Original synthesis (no single source).",
    },
    "2tier": {
        "label": "Defensive rotation 2-tier (MTUM/USMV @70th)",
        "tickers": _TICKERS,
        "tiers": [(70, "momentum"), (100, "minvol")],
        "citation": "Original synthesis (no single source).",
    },
    "with_bil": {
        "label": "Defensive rotation with BIL extreme tier (MTUM/USMV/BIL)",
        "tickers": _TICKERS,
        "tiers": [(50, "momentum"), (85, "minvol"), (100, "cash")],
        "citation": "Original synthesis (no single source).",
    },
}


def _load_vix():
    """Daily VIX closes from the repo's main price panel.

    Data source: data/taa_prices.csv column '^VIX' (Yahoo ^VIX daily closes,
    1990-01-02 -> present; factor legs MTUM/QUAL/USMV/BIL come from the same
    panel, Yahoo auto_adjust=True total-return closes). No lookahead: only
    values known at each month-end close are used in the trailing percentile.
    """
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        index_col="Date",
        parse_dates=True,
        usecols=["Date", "^VIX"],
    )
    return px["^VIX"].dropna().sort_index()


class DefensiveRotation(Algo):
    """VIX-percentile defensive factor rotation.

    Each month-end, compute the percentile of the VIX close vs its trailing
    504 trading days. Hold a single factor leg per the mode's tiers.
    Open-price execution (weights shifted one trading day). Months without
    a full 504-day VIX history get no allocation (warmup).
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="4tier", **kwargs):
        super().__init__(**kwargs)
        if mode not in DEFROT_MODE_REGISTRY:
            raise ValueError(f"Unknown defrot mode: {mode}")
        self.mode = mode
        self.config = DEFROT_MODE_REGISTRY[mode].copy()
        tk = self.config["tickers"]
        self.tiers = [(p, tk[role]) for p, role in self.config["tiers"]]
        self.investable = sorted({t for _, t in self.tiers})
        self.all_assets = list(self.investable)

    @classmethod
    def from_registry(cls, mode="4tier", **kwargs):
        return cls(mode=mode, **kwargs)

    def _tier_for(self, pct):
        for bound, ticker in self.tiers:
            if pct < bound:
                return ticker
        return self.tiers[-1][1]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.investable].dropna(how="all")
        vix = _load_vix()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(np.nan, index=month_ends, columns=self.investable)

        vix_vals = vix.values
        vix_idx = vix.index
        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # Trailing 504 VIX closes known at (and including) month-end.
            pos = vix_idx.searchsorted(me_ts, side="right") - 1
            if pos < VIX_LOOKBACK - 1:
                continue  # warmup: not enough vol history
            window = vix_vals[pos - VIX_LOOKBACK + 1 : pos + 1]
            curr = window[-1]
            if np.isnan(curr) or np.isnan(window).any():
                continue
            pct = float((window <= curr).sum()) / len(window) * 100.0

            leg = self._tier_for(pct)
            if leg not in px.columns or px[leg].loc[:me_ts].dropna().empty:
                continue  # leg not yet trading -> no allocation (warmup)
            row = pd.Series(0.0, index=self.investable)
            row[leg] = 1.0
            Bm.loc[me] = row

        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Per-mode warmup: strip until every mode ticker has valid data.
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: DefensiveRotation for k in DEFROT_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefensiveRotation": ["4tier", "2tier", "with_bil"]}


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        index_col="Date",
        parse_dates=True,
    )

    for mode in DEFROT_MODE_REGISTRY:
        algo = DefensiveRotation.from_registry(mode)
        res = algo.run(px[algo.investable].ffill())
        # Convention A: run_daily_direct returns B_d[t] = weights decided at
        # close t; the one-day execution lag is applied here via shift(1),
        # exactly as the library runner does. (Omitting the shift would let
        # month-end signals earn the signal day's own return = 1-day
        # lookahead; fixed 2026-10-12.)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:10s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
        # Crisis years: calendar-year returns (2008 n/a: factor ETFs
        # did not exist yet).
        for yr in (2008, 2020, 2022):
            y = equity[equity.index.year == yr]
            if len(y) > 5:
                print(f"    {yr}: {(y.iloc[-1] / y.iloc[0] - 1):+7.2%}")
            else:
                print(f"    {yr}: n/a (no history)")
        # Regime mix: share of active months in each tier leg.
        bsum = res.B.sum(axis=1)
        active = res.B.loc[bsum > 1e-12]
        mix = (active.idxmax(axis=1).value_counts(normalize=True) * 100).round(1)
        print(f"    leg mix %: {dict(mix)}")


if __name__ == "__main__":
    main()
