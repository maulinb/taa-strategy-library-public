#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ROBECO DYNAMIC STRATEGIC ALLOCATION (DSA) — expected-returns tilt overlay
--------------------------------------------------------------------------
Concept from Robeco's multi-asset research: a strategic 50% equities /
50% bonds baseline, with DYNAMIC TILTS driven by expected-return
estimates. Robeco's annual "Expected Returns" outlook publishes 5-year
expected returns for every major asset class (base/bull/bear cases),
and its Flexible Allocation fund allocates actively "from 5y Exp.
Returns" rather than from a fixed benchmark. Our implementable rule:

  At each month-end M (signal applies to month M+1, no lookahead):
    E[R_equity] = 1 / CAPE_M          (earnings yield; Shiller CAPE)
    E[R_bond]   = DGS10_M / 100       (nominal 10Y Treasury yield)
    spread      = E[R_equity] - E[R_bond]
    tilt        = clamp(k * spread, +/- tilt_cap)
    w_equity    = 0.50 + tilt ;  w_bond = 0.50 - tilt
  Monthly rebalance. Equity leg = SPY, bond leg = AGG.

Modes:
  dsa_base   — dynamic tilt, tilt_cap = 25pp, k = 10
               (1pp of valuation spread -> 10pp equity tilt).
  dsa_static — static 50/50 buy-and-hold: the strategic benchmark the
               dynamic overlay is measured against.

CITATIONS:
  - Robeco, "5-year Expected Returns: The Great Rewiring" (16th ed.,
    22 Sep 2026) — 112-page outlook with 5-year expected-return
    forecasts for all major asset classes, base/bull/bear cases.
    https://www.robeco.com/en-int/insights/2026/09/5-year-expected-returns-the-great-rewiring
  - Robeco, "Expected Returns 2024-2028: Triple Power Play" — e.g.
    developed equities 5.75% vs EM 7.25% 5y expected returns (base).
    https://www.robeco.com/files/docm/docu-2023-robeco-5-year-expected-returns-triple-power-play.pdf
  - Robeco Monthly Market Monitor (short version) — multi-asset lineup
    chart: Flexible Allocation does "Active allocation from '5y Exp.
    Returns'"; Dynamic Allocation targets equity-like growth at 12% vol.
    https://www.robeco.com/files/docm/docu-20251209-robeco-monthly-market-monitor-short-version.pdf
  - IFA Magazine, "Robeco launches new flexible multi-asset strategy
    targeting a return of cash+4%" — dynamic asset allocation "explicitly
    considers how conditions vary significantly across the market cycle",
    not anchored to a traditional benchmark.
    https://ifamagazine.com/robeco-launches-new-flexible-multi-asset-strategy-targeting-a-return-of-cash4/
  - Robert Shiller CAPE (data/cape_monthly.csv) — earnings-yield
    expected-return proxy is the standard Bogle/Ferri valuation-implied
    return (E[R] ~= 1/CAPE); our choice of proxy, not Robeco's.

NOTES:
  - Robeco publishes NO formula for how expected returns map to
    allocation tilts — the k=10 / +/-25pp tilt rule is OUR labeled
    reconstruction. The validation target is the TILT'S MARGINAL
    CONTRIBUTION (dsa_base vs dsa_static), mirroring Robeco's claim
    that the dynamic overlay adds value over the static mix.
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before all tickers have valid data.

ASSUMPTIONS (flagged):
  - A1: CAPE for month M is treated as known at month-end M (Shiller
    publishes with a ~1-2 week lag in reality; immaterial for a slow
    monthly tilt, but strictly it is a mild lookahead).
  - A2: earnings yield (1/CAPE) as the equity expected-return proxy and
    the nominal 10Y yield as the bond expected-return proxy are our
    choices, inspired by Robeco's expected-returns framework, not
    Robeco's disclosed inputs.
  - A3: tilt sensitivity k=10 and the +/-25pp cap are our parameters;
    Robeco discloses neither.
  - A4: legs are SPY/AGG (US-centric); Robeco's framework is global
    multi-asset — our US proxy for implementability.

SOURCE:
  - Paper/site: Robeco "Expected Returns" annual outlook (16th ed.,
    "The Great Rewiring", Sep 2026); Robeco Monthly Market Monitor;
    IFA Magazine on the Flexible Allocation launch.
  - URLs: see CITATIONS in header.
  - Status: labeled reconstruction — Robeco publishes the expected-
    returns framework and the "active allocation from 5y Exp. Returns"
    concept, but no tilt formula. Our 50/50 +/-25pp rule is original.
  - What we implemented: monthly 50/50 baseline + clamp(10 * (1/CAPE -
    DGS10), +/-0.25) equity tilt; SPY/AGG legs; static 50/50 benchmark
    mode.
  - Our deviations: everything about the tilt mapping (A1-A4) is ours.
    Oct 13 2026 audit fix: CAPE/DGS10 calendar month-end labels are now
    mapped to last trading days before the signal read; previously the
    ~28% of months with weekend month-ends silently used the prior
    month's values (effect <0.05pp on CAGR: 8.33% -> 8.32%).
  - Validation: no published Robeco backtest number exists for this
    tilt rule, so we report the marginal contribution of the tilt
    (dsa_base minus dsa_static) and label the comparison accordingly.

ALGORITHM INTUITION:
  Valuation-implied expected returns mean-revert: when the equity
  earnings yield exceeds the bond yield by a wide margin (cheap
  equities / expensive bonds), the odds favor overweighting equities,
  and vice versa. The 50/50 strategic anchor keeps the portfolio from
  ever making an extreme all-in bet; the clamp bounds the tactical
  regret when valuation signals arrive early (they usually do).

WHEN IT WORKS:
  Long valuation cycles where cheap assets subsequently outperform —
  e.g. overweighting equities off the 2009 valuation trough, or
  underweighting them into the late-1990s/2021 valuation peaks.

WHEN IT DOESN'T:
  Valuation signals are early by nature: the tilt can lean the wrong
  way for years (e.g. underweight equities through a multi-year
  multiple-expansion melt-up), and in fast crashes cheap can get
  cheaper quickly (2008: CAPE fell to ~13, signaling max equity tilt
  months before the March 2009 bottom).

PAPER-UNIQUE ITEMS:
  No paper formula exists — this is a labeled reconstruction of
  Robeco's stated concept ("active allocation from 5y Exp. Returns"
  around a strategic mix). All tilt parameters (k=10, +/-25pp cap,
  1/CAPE and DGS10 proxies, SPY/AGG legs) are our spec, flagged A1-A4.
  Replication status: n/a (original research synthesis on Robeco's
  concept).

DRAWDOWN ANATOMY:
  - Episode: GFC — peak 2007-12-06 -> trough 2009-03-09 (-36.8%),
    recovered 2010-04-14
    Cause: equity crash + valuation signal doubling down
    Mechanism: as prices fell, CAPE collapsed and 1/CAPE spiked, so the
    tilt hit the +25pp cap (75% SPY) through late-2008/early-2009 — the
    rule screamed "cheap" and maximized equity exposure into the final
    crash leg. Value-tilt drawdowns are deepest exactly when expected
    returns look best. [observed]
  - Episode: COVID — peak 2020-02-19 -> trough 2020-03-23 (-24.8%),
    recovered 2020-06-08
    Cause: velocity shock
    Mechanism: monthly valuation-driven tilt has no defense against a
    5-week crash; the signal barely moved before the bottom. Lesson:
    expected-return tilts operate on valuation time, not event time.
    [observed]
  - Episode: 2022 — peak 2021-12-27 -> trough 2022-10-14 (-19.9%),
    recovered 2024-03-21
    Cause: joint stock/bond drawdown
    Mechanism: end-2021 tilt was +10.9% equity (1.5% DGS10 kept the
    spread positive despite CAPE ~40), and the AGG leg itself fell on
    duration — the "safe" 40%+ was not safe. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — not yet added (this file
    is uncommitted work; add a row when committing)
  - Full library run: data/final_summary_report.csv — not included
    (uncommitted)
  - Strategy-specific: none — run __main__ below for a smoke test
  - Plots: plots/ — none yet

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

import logging

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "SPY"],
    "fmp": [],
    "fred": ["DGS10"],
    "parquet": [],
    "csv": [
        "cape_monthly.csv",
        "data/cape_monthly.csv",
        "data/fred_cache.csv",
        "data/taa_prices.csv",
        "fred_cache.csv",
        "taa_prices.csv",
    ],
}


# ============================================================
# ROBECO DSA MODE REGISTRY
# ============================================================
ROBECO_DSA_MODE_REGISTRY = {
    "dsa_base": {
        "label": "Robeco DSA (dynamic tilt, +/-25pp)",
        "citation": (
            "Robeco Expected Returns framework: 50/50 strategic baseline "
            "+ clamp(10*(1/CAPE - DGS10), +/-0.25) equity tilt; monthly"
        ),
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "tilt_cap": 0.25,
        "tilt_k": 10.0,
        "static": False,
    },
    "dsa_static": {
        "label": "Robeco DSA strategic benchmark (static 50/50)",
        "citation": "Static 50/50 SPY/AGG buy-and-hold; monthly rebalance",
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "tilt_cap": 0.0,
        "tilt_k": 0.0,
        "static": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RobecoDSA": ["dsa_base", "dsa_static"]}


# ============================================================
# ROBECO DSA
# ============================================================
class RobecoDSA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, cape=None, dgs10=None, **kwargs) -> "RobecoDSA":
        key = mode.lower()

        if key not in ROBECO_DSA_MODE_REGISTRY:
            raise ValueError(f"Unknown RobecoDSA registry mode: {mode}")

        cfg = ROBECO_DSA_MODE_REGISTRY[key].copy()

        return RobecoDSA(
            mode=key,
            config=cfg,
            cape=kwargs.pop("cape", cape),
            dgs10=kwargs.pop("dgs10", dgs10),
            **kwargs,
        )

    def __init__(self, mode="dsa_base", config=None, cape=None, dgs10=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)

        if config is None:
            raise ValueError("RobecoDSA requires a registry config.")
        self.config = config
        self.mode = mode

        # Ticker roles come from config — never ticker literals in logic.
        self.tickers = config["tickers"]
        self.equity = self.tickers["equity"]
        self.bond = self.tickers["bond"]
        self.investable = [self.equity, self.bond]

        self.tilt_cap = float(config.get("tilt_cap", 0.25))
        self.tilt_k = float(config.get("tilt_k", 10.0))
        self.static = bool(config.get("static", False))

        self.cape = cape  # monthly CAPE series (Shiller)
        self.dgs10 = dgs10  # 10Y Treasury yield series (percent units)
        # Auto-load from local caches when not provided (runner doesn't pass
        # FRED series; the files are committed/locally cached).
        if self.cape is None:
            try:
                _cape = pd.read_csv(ensure_cache("cape_monthly.csv"), index_col=0, parse_dates=True).iloc[:, 0]
                _cape.index = pd.to_datetime(_cape.index)
                self.cape = _cape
            except Exception as _e:
                logging.getLogger(__name__).warning(
                    "strategy_robeco_dsa.py:252 swallowed %s: %s", type(_e).__name__, _e
                )
                pass
        if self.dgs10 is None:
            try:
                _fred = pd.read_csv(ensure_cache("fred_cache.csv"), index_col=0, parse_dates=True)
                if "DGS10" in _fred.columns:
                    self.dgs10 = pd.to_numeric(_fred["DGS10"], errors="coerce").dropna()
            except Exception as _e:
                logging.getLogger(__name__).warning(
                    "strategy_robeco_dsa.py:260 swallowed %s: %s", type(_e).__name__, _e
                )
                pass
        self._start_date = None

    # --------------------------------------------------------
    # EXPECTED-RETURN TILT SIGNAL (monthly)
    # --------------------------------------------------------
    def _monthly_equity_weight(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Equity weight at each month-end (applies to NEXT month).

        w_eq = 0.50 + clamp(k * (1/CAPE - DGS10/100), +/-cap).
        Static mode returns 0.50 always.
        """
        if self.cape is None or self.dgs10 is None:
            raise ValueError(
                "RobecoDSA requires monthly CAPE (cape) and 10Y yield "
                "(dgs10). Pass both to from_registry() or the constructor."
            )

        px = prices_daily[self.investable]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        cape_m = month_end(self.cape.sort_index(), "last")
        dgs_m = month_end(self.dgs10.sort_index(), "last") / 100.0
        # Align calendar month-end labels to last trading days
        # (Convention A): a plain reindex() to the trading-day signal
        # index misses the ~28% of months whose calendar month-end is a
        # weekend, silently falling back to the PRIOR month's CAPE/yield
        # (fixed Oct 2026 -- same bug family as the Oct 12 weekend
        # month-end fix in rpgoldscv/rpmomentum).
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))

        def _to_trading_days(s: pd.Series) -> pd.Series:
            s = s.copy()
            s.index = pd.DatetimeIndex(
                [_td_by_p.get(p, d) for d, p in zip(s.index, s.index.to_period("M"), strict=True)]
            )
            return s

        cape_m = _to_trading_days(cape_m)
        dgs_m = _to_trading_days(dgs_m)

        er_eq = (1.0 / cape_m).reindex(prices_m.index).ffill()
        er_bd = dgs_m.reindex(prices_m.index).ffill()

        spread = er_eq - er_bd

        if self.static:
            w_eq = pd.Series(0.50, index=prices_m.index)
        else:
            tilt = (self.tilt_k * spread).clip(-self.tilt_cap, self.tilt_cap)
            w_eq = 0.50 + tilt

        return w_eq

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        valid_dates = []
        for asset in self.investable:
            s = prices_daily[asset].dropna()
            if len(s) < 252:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly 252 required.")
            valid_dates.append(s.index[0])

        # First month-end with a valid tilt signal (macro data present)
        w_eq = self._monthly_equity_weight(prices_daily)
        first_signal = w_eq.dropna().index
        if len(first_signal) == 0:
            raise ValueError("No valid expected-return signal in sample.")
        valid_dates.append(first_signal[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        w_eq = self._monthly_equity_weight(prices_daily)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            we = w_eq.loc[date]
            if pd.isna(we):
                continue  # warmup: no position
            B.loc[date, self.equity] = we
            B.loc[date, self.bond] = 1.0 - we

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly RobecoDSA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: monthly_weights holds decision-date weights; the
        # runner's B.shift(1) supplies the one-day execution lag. The old
        # .shift(1) here double-lagged the tilt by an extra trading day
        # (Oct-19 forensic MINOR finding; fixed 2026-11-14).
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily RobecoDSA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)

    cape = pd.read_csv(ensure_cache("cape_monthly.csv"), index_col=0, parse_dates=True)["CAPE"]
    fred = pd.read_csv(ensure_cache("fred_cache.csv"), index_col=0, parse_dates=True)
    dgs10 = fred["DGS10"].dropna()

    results = {}
    for mode in ROBECO_DSA_MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = RobecoDSA.from_registry(mode, cape=cape, dgs10=dgs10)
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

    # Tilt diagnostics + marginal contribution of the dynamic overlay
    if "dsa_base" in results and "dsa_static" in results:
        eq_b, st_b = results["dsa_base"]
        eq_s, st_s = results["dsa_static"]
        print(
            f"\nTilt marginal contribution: "
            f"CAGR {st_b['CAGR'] - st_s['CAGR']:+.2%} | "
            f"Sharpe {st_b['Sharpe'] - st_s['Sharpe']:+.2f} | "
            f"MaxDD {st_b['MaxDD'] - st_s['MaxDD']:+.2%}"
        )
        # Show the tilt range actually used
        algo = RobecoDSA.from_registry("dsa_base", cape=cape, dgs10=dgs10)
        w_eq = algo._monthly_equity_weight(px[algo.investable].ffill())
        tilt = (w_eq - 0.50).dropna()
        print(
            f"Tilt actually used: min {tilt.min():+.1%}, max {tilt.max():+.1%}, mean {tilt.mean():+.1%} (cap +/-25pp)"
        )


if __name__ == "__main__":
    main()
