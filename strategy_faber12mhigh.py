#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DEPRECATION NOTICE (Oct 14, 2026): this file is superseded by
strategy_faber_nearhigh.py, which implements the identical Faber 5%-band
near-high rule from the same SSRN 5271323 paper and additionally carries
an all-time-high variant mode. Differences vs the kept file: cash ticker
BIL here vs SHY there, universe uses AGG where nearhigh uses GLD. This
file is retained for backtest-history continuity and is not deleted per
repo policy; new work should use strategy_faber_nearhigh.py.

FABER'S 12-MONTH HIGH SWITCH — Donchian trend filter per asset
---------------------------------------------------------------
Meb Faber / Cambria concept, distinct from his 10-month SMA rule:
each asset is held only when it is within 5% of its 12-month high
(Donchian channel); otherwise that sleeve moves to cash (BIL).
From Faber's SSRN paper: "we test a simple trend-following rule:
remain invested only when an asset is within 5% of its all-time or
12-month high" — across U.S. stocks, foreign equities, commodities,
REITs, and gold — finding it "reduces drawdowns and volatility while
preserving or even enhancing returns."

Our implementable rule (Faber's 5% band):
  At each month-end M (signal applies to month M+1, no lookahead):
    hold asset i  iff  close_M(i) / max(close of prior 252 trading
    days) >= 0.95   (i.e., within 5% of the trailing 12-month high)
    else that sleeve -> BIL.
  Equal-weight among assets passing the filter; 100% BIL if none pass
  (faber12m_base). Monthly check.

Universe (our diversified choice): SPY (US equity), EFA (intl
equity), AGG (bonds), VNQ (REITs), DBC (commodities); cash = BIL.

Modes:
  faber12m_base   — strict breakout filter; 100% BIL if no asset
                    passes.
  faber12m_nocash — same filter, but if no asset passes hold all five
                    equal-weight: measures the cash-switch contribution.

CITATIONS:
  - Meb Faber, "What is the Safest Investment Asset?" (SSRN, posted
    28 May 2025, written Feb 2024) — abstract: tests "remain invested
    only when an asset is within 5% of its all-time or 12-month high"
    across U.S. stocks, foreign equities, commodities, REITs, gold;
    "reduces drawdowns and volatility while preserving or even
    enhancing returns."
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5271323
  - Meb Faber Research, Ep. 493 discussion (via monidom summary) — the
    all-time-high/breakout system: "you're only invested if the market
    was at an all-time high... it does a lot better if you do a
    12-month lookback", citing Nicholas Darvas's range breakouts.
    https://monidom.com/episode-493-michael-batnick-ben-carlson-whats-your-favourite-diversifier-plus-future-proof-meb-faber-analysis/
  - Meb Faber Research, Ep. 452 (mebfaber.com, Oct 2022) — "variants
    of like instead of all-time highs, like a 12-month breakout";
    the paper is "sneakily... a trend following paper" with the exit
    criteria (the stop-loss) as the essential half.
    https://mebfaber.com/2022/10/26/e452-jerry-parker-salem-abraham/

NOTES:
  - IMPLEMENTATION: Faber's 5% tolerance band — hold iff close >= 0.95 *
    trailing 252-day high (within 5% of the 12-month Donchian high).
  - DEVIATION: Faber's paper universe (US stocks, foreign equities,
    commodities, REITs, gold) has no bonds; our universe adds AGG and
    drops gold — our diversified choice per the spec.
  - The SSRN abstract publishes NO performance numbers, so there is no
    published figure to validate against — ours are reported
    standalone.
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 252 trading days of history exist.

ASSUMPTIONS (flagged):
  - A1: 5% band (close >= 0.95 * trailing high) per Faber's paper — the
    Donchian-channel reading of "within 5% of the 12-month high."
  - A2: universe [SPY, EFA, AGG, VNQ, DBC] + BIL cash — our choice.
  - A3: 252 trading days = "12 months" — standard trading-year
    convention.
  - A4: the trailing high excludes the signal day's own close (pure
    Donchian reading).

SOURCE:
  - Paper/site: Meb Faber, "What is the Safest Investment Asset?"
    (SSRN abstract_id=5271323, May 2025); Meb Faber Research Ep. 493
    and Ep. 452 discussions of the 12-month-breakout variant.
  - URLs: see CITATIONS in header.
  - Status: verified rule description from the abstract + Faber's own
    discussion; strict-breakout variant per build spec (deviation A1).
  - What we implemented: monthly month-end check — hold asset iff
    close >= 0.95 * trailing-252-trading-day high (within 5% of the
    12-month Donchian high, Faber's rule); equal-weight holders;
    BIL for failures (base: 100% BIL if none pass; nocash: equal-
    weight all five if none pass).
  - Our deviations: universe adds AGG, drops gold (A2).
  - Validation: no published performance numbers exist in the cited
    sources — our CAGR/Sharpe/MaxDD are reported standalone, and the
    faber12m_base vs faber12m_nocash gap isolates the cash-switch
    contribution.
  - Fix 2026-11-14 (Pattern-B double-lag, cf. #81/PR #83): run_daily_direct
    pre-shifted B_d (.shift(1)); AlgoResult._recalculate and the runner
    each shift B again, so every monthly rebalance applied a trading day
    late (decision first held t+2). B_d is now decision-date aligned
    (Convention A). Runner trial (data asof 2026-11-13): faber12m_base
    6.31% / 0.69 / -16.48% (was 5.29% / 0.58 / -16.89%), faber12m_nocash
    5.96% / 0.57 / -27.66% (was 4.58% / 0.43 / -28.41%). Standalone full
    panel (2007-05-31 -> 2026-11-14): base 7.50% / 0.88 / -16.48%,
    nocash 6.65% / 0.70 / -27.66%. The forensic-audit MAJOR finding is
    resolved by this fix; the audit verdict flips MAJOR -> CLEAN when
    data/library_ranking_prelim.csv (gitignored, not in the repo) is
    updated at the next site-data rebuild.

ALGORITHM INTUITION:
  Assets within 5% of their 12-month high (Donchian channel) are in a
  healthy uptrend; anything further below its high is in chop or
  decline, and chop is where buy-and-hold takes its drawdowns. The
  5% tolerance band keeps the strategy invested through normal
  pullbacks while exiting when the trend truly breaks. The rule is
  long/flat per asset — it never shorts — so the worst case in a
  synchronized bear market is earning T-bill yield while waiting for
  assets to recover toward their highs.

WHEN IT WORKS:
  Sustained trending regimes where leaders keep printing new highs
  (long equity bull markets) — stays invested; and sharp multi-asset
  drawdowns — the filter exits once highs stop printing, cutting the
  drawdown short vs buy-and-hold, but it rides the first leg down
  (2008: -16.5% and 2020: -15.8% before exit) rather than dodging it.

WHEN IT DOESN'T:
  Choppy range-bound markets: assets drift more than 5% below their
  highs, so the portfolio flickers between assets and cash. The 5%
  band is more forgiving than a strict breakout — it stays invested
  through normal pullbacks — but in a grinding sideways market it
  still whipsaws between partial exposure and cash.

PAPER-UNIQUE ITEMS:
  Rule implemented as Faber's 5%-band version: hold iff close >= 0.95 *
  trailing 252-day high (within 5% of the 12-month Donchian high),
  verified from Faber's SSRN abstract and his podcast discussions of
  the 12-month variant. Documented deviation: universe [SPY, EFA, AGG,
  VNQ, DBC] adds bonds and drops gold vs the paper's tested set.
  Replication status: faithful to the paper's rule — no published
  numbers to match (abstract gives none).

DRAWDOWN ANATOMY:
  - Worst (observed, post-fix runner curve, base mode): 2008 — peak
    2008-07-02 -> trough 2008-10-10 (-16.5%), recovered 2009-10-07
    Cause: commodity/bond legs held into the crash
    Mechanism: at the peak the book was 50% DBC / 50% AGG (both still
    within 5% of their 12m highs in July 2008); the filter rode the
    commodity collapse before the highs stopped and it exited to BIL.
    The pre-fix docstring's "dodged the GFC entirely (+1.2% in 2008,
    -2.0% max DD)" claim is contradicted by the measured curve (the
    pre-fix runner MaxDD was already -16.89%) and is removed.
    [observed; holdings verified]
  - Episode: COVID — peak 2020-02-14 -> trough 2020-03-18 (-15.8%),
    recovered 2021-01-06
    Cause: fully invested into the crash (all four risk assets at 25%)
    Mechanism: the filter held everything while highs were still
    printing, then exited to BIL after the break; the exit cut the
    drawdown short vs buy-and-hold. [observed; holdings verified]
  - Episode: 2022-23 — peak 2022-06-09 -> trough 2023-02-24 (-14.5%),
    recovered 2024-11-26
    Cause: 100% DBC at the peak (commodity spike), then the commodity
    unwind
    Mechanism: the June 2022 book was all commodities; the unwind plus
    the slow re-entry cadence stretched recovery to 29 months.
    [observed; holdings verified]
  - Episode: 2011 — peak 2011-04-29 -> trough 2011-08-08 (-13.8%),
    recovered 2012-03-26
    Cause: fully invested (all five at 20%) into the summer selloff
    [observed; holdings verified]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv row 391 — post-fix runner
    numbers recorded there
  - Full library run: data/final_summary_report.csv — Nov 11, 2026 run
    rows are pre-fix; post-fix numbers from the targeted runner trial
    (2026-11-14, data asof 2026-11-13) in the SOURCE fix record above
  - Strategy-specific: run __main__ below for a smoke test
  - Plots: plots/ — none yet
MAINTENANCE NOTE FOR AI AGENTS:
  DEPRECATED (Oct 14, 2026): superseded by strategy_faber_nearhigh.py.
  Do not build new modes here — add them to the nearhigh file instead.
  This file is kept only for backtest-history continuity.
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "DBC", "EFA", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv", "taa_prices.csv"],
}


# ============================================================
# FABER 12M-HIGH MODE REGISTRY
# ============================================================
FABER12MHIGH_MODE_REGISTRY = {
    "faber12m_base": {
        "label": "Faber 12m-high switch (to BIL)",
        "citation": (
            "Faber SSRN 'What is the Safest Investment Asset?' (5%-band "
            "rule): hold asset iff month-end close >= 0.95 * trailing "
            "252-trading-day high (within 5% of 12m high, Donchian), "
            "else BIL; equal-weight holders; 100% BIL if none pass; monthly"
        ),
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "lookback_days": 252,
        "cash_when_none": True,
    },
    "faber12m_nocash": {
        "label": "Faber 12m-high switch (no cash fallback)",
        "citation": (
            "Same strict breakout filter; if no asset passes, hold all "
            "five equal-weight — isolates the cash-switch contribution"
        ),
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "lookback_days": 252,
        "cash_when_none": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Faber12mHigh": ["faber12m_base", "faber12m_nocash"]}


# ============================================================
# FABER 12M-HIGH SWITCH
# ============================================================
class Faber12mHigh(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Faber12mHigh":
        key = mode.lower()

        if key not in FABER12MHIGH_MODE_REGISTRY:
            raise ValueError(f"Unknown Faber12mHigh registry mode: {mode}")

        cfg = FABER12MHIGH_MODE_REGISTRY[key].copy()

        return Faber12mHigh(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="faber12m_base", config=None, **kwargs):
        # 252 trading-day lookback + month-end alignment.
        super().__init__(min_history_months=13, **kwargs)

        if config is None:
            raise ValueError("Faber12mHigh requires a registry config.")
        self.config = config
        self.mode = mode

        # Ticker roles come from config — never ticker literals in logic.
        self.tickers = config["tickers"]
        self.universe = [
            self.tickers["us_equity"],
            self.tickers["intl_equity"],
            self.tickers["bonds"],
            self.tickers["reits"],
            self.tickers["commodities"],
        ]
        self.cash = self.tickers["cash"]
        self.investable = self.universe + [self.cash]

        self.lookback_days = int(config.get("lookback_days", 252))
        self.cash_when_none = bool(config.get("cash_when_none", True))
        self._start_date = None

    # --------------------------------------------------------
    # BREAKOUT SIGNAL (monthly)
    # --------------------------------------------------------
    def _monthly_hold_signal(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Boolean month-end frame: True = asset within 5% of its trailing
        12-month high (Faber rule: close / max(12m) >= 0.95); False = to
        cash. NaN rows = insufficient history (warmup)."""
        px = prices_daily[self.universe].sort_index()

        # Trailing 12-month high (Donchian upper band, 252 trading days).
        # Faber's rule: hold iff close >= 0.95 * trailing_high
        # (i.e., within 5% of the 12-month high).
        trailing_high = px.rolling(self.lookback_days, min_periods=self.lookback_days).max().shift(1)

        monthends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        closes_m = px.reindex(monthends)
        high_m = trailing_high.reindex(monthends)

        # Faber's 5% band: within 5% of the 12-month high
        sig = (closes_m / high_m) >= 0.95
        # NaN comparisons yield False; restore NaN where the trailing
        # high is not computable so warmup months emit no position.
        return sig.mask(high_m.isna())

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        signal = self._monthly_hold_signal(prices_daily)

        B = pd.DataFrame(0.0, index=signal.index, columns=self.investable)
        n = len(self.universe)
        for date in signal.index:
            row = signal.loc[date]
            if row.isna().any():
                continue  # warmup: no position
            holders = [a for a in self.universe if bool(row[a])]
            out = pd.Series(0.0, index=self.investable)
            if holders:
                out[holders] = 1.0 / len(holders)
            elif self.cash_when_none:
                out[self.cash] = 1.0
            else:
                out[self.universe] = 1.0 / n
            B.loc[date] = out

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Faber12mHigh weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        # prices_daily is the FULL frame (pre-strip): the 252-trading-day
        # trailing high needs universe history that predates the cash
        # leg's start (BIL 2007-05-30). The daily execution frame is
        # stripped to all-tickers-valid separately in run_daily_direct.
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        for asset in self.investable:
            s = prices_daily[asset].dropna()
            if len(s) < 252:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly 252 required.")

        # First month-end with a computable (non-warmup) signal
        signal = self._monthly_hold_signal(prices_daily)
        ok = signal.index[~signal.isna().any(axis=1)]
        if len(ok) == 0:
            raise ValueError("No valid 12-month-high signal in sample.")
        # A position also needs the cash leg to exist.
        first_cash = prices_daily[self.cash].dropna().index[0]
        return max(ok[0], first_cash)

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        # Monthly signals are computed on the FULL frame so the 252-day
        # lookback is not cut off by the strip below; daily execution
        # uses the stripped frame.
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        S_clean, _ = self.strip_until_all_tickers_valid(prices_daily[self.investable])
        px = S_clean.loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (fix 2026-11-14, Pattern-B double-lag, cf. #81/PR #83):
        # B_d holds the weights DECIDED at each month-end close. Do NOT
        # shift here — AlgoResult._recalculate and the runner each apply
        # B.shift(1) once, supplying the one-day execution lag. The
        # pre-#102 inner .shift(1) double-lagged every monthly rebalance
        # by a trading day (decision first held t+2, not t+1).
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Faber12mHigh weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # run_daily_direct handles the strip internally (after computing
        # signals on the full frame) — see strategy_tlh_stock.py for the
        # same delegation pattern.
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)

    results = {}
    for mode in FABER12MHIGH_MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = Faber12mHigh.from_registry(mode)
        res = algo.run(px[algo.investable].ffill())

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        results[mode] = (equity, stats)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )

    if "faber12m_base" in results and "faber12m_nocash" in results:
        b, n = results["faber12m_base"][1], results["faber12m_nocash"][1]
        print(
            f"\nCash-switch marginal contribution: "
            f"CAGR {b['CAGR'] - n['CAGR']:+.2%} | "
            f"Sharpe {b['Sharpe'] - n['Sharpe']:+.2f} | "
            f"MaxDD {b['MaxDD'] - n['MaxDD']:+.2%}"
        )


if __name__ == "__main__":
    main()
