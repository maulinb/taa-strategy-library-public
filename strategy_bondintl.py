#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
US VS INTERNATIONAL BOND DUAL MOMENTUM — original synthesis
--------------------------------------------------------------
No academic paper publishes a US-vs-international bond rotation rule, so this
is a labeled ORIGINAL SYNTHESIS: it applies Antonacci's dual-momentum
framework (relative momentum picks the stronger leg; absolute momentum gates
to cash) to the two cleanest US/international bond pairs available as ETFs.

Why this gap exists in the literature: sovereign-bond momentum is weak.
Geczy & Samonov ("Two Centuries of Multi-Asset Momentum") find government-
bond momentum generates only 0.23%/month long-short (t-stat 3.8) — "the
lowest returns of all asset classes" — and Asness, Moskowitz & Pedersen
(2013, "Value and Momentum Everywhere," Journal of Finance) find "no
significance in the fixed income momentum factor." Jostova et al. (2013)
find bond momentum only in non-investment-grade corporates. The honest
expectation for a bond-momentum rotation is therefore modest: this strategy
tests whether the dual-momentum structure (especially the cash gate in
rising-rate regimes like 2022) adds value beyond buy-and-hold bonds.

Our implementable rule (Antonacci dual momentum, bond application):
  At each month-end M (signal applies to month M+1, no lookahead):
    compute trailing 12-1 month total return for each leg;
    hold 100% whichever leg has the higher return, but only if that
    return is positive; otherwise hold 100% BIL.

Modes:
  bnd_dualmom — BND (US aggregate) vs BNDX (currency-hedged international
                aggregate). Investment-grade duration rotation.
  em_dualmom  — HYG (US high yield) vs EMB (EM dollar sovereign). Credit
                rotation; Jostova et al. suggest momentum lives in the
                speculative-grade segment, so this leg has the stronger
                academic prior.

CITATIONS (framework + honest priors, not a source paper for the rule):
  - Gary Antonacci, "Risk Premia Harvesting Through Dual Momentum"
    (Journal of Portfolio Management 2013; book 2014) — dual momentum:
    relative momentum selects the stronger asset, absolute momentum
    (positive excess return) gates to T-bills. Our structural template.
  - Clifford Asness, Tobias Moskowitz & Lasse Pedersen, "Value and Momentum
    Everywhere" (Journal of Finance 68(3), 2013) — "Value and momentum
    ubiquitously generate abnormal returns for individual stocks...,
    government bonds, currencies, and commodities," BUT the fixed-income
    momentum factor is not significant on its own.
    https://onlinelibrary.wiley.com/doi/10.1111/jofi.12021
  - Gergana Jostova, Stanislava Nikolova, Alexander Philipov & Christof
    Stahel, "Momentum in Corporate Bond Returns" (Review of Financial
    Studies 26(7), 2013) — momentum profits concentrated in
    non-investment-grade bonds; investment-grade shows no significant
    momentum. Prior for em_dualmom > bnd_dualmom.
  - Geczy & Samonov, "Two Centuries of Multi-Asset Momentum" — government
    bond momentum 0.23%/month long-short, weakest of all asset classes.
  - Vanguard research (via Investopedia 2026): currency-hedged international
    bonds delivered similar returns to US bonds over 25 years with less
    volatility — the strategic case for holding BNDX; our strategy tests
    the tactical overlay.

NOTES:
  - IMPLEMENTATION: original synthesis; dual-momentum rule on two bond
    pairs; BIL cash gate.
  - DEVIATION: n/a — no source paper implements this; the framework is
    Antonacci's and the weak-signal priors are from the bond-momentum
    literature cited above.
  - Month-end signals apply to the following month (no lookahead).
  - BNDX starts 2013-06-04, so bnd_dualmom history begins ~2014; EMB/HYG
    both start 2007, so em_dualmom runs from ~2008.
  - No weights are emitted before 13 months of history exist for both legs.

ASSUMPTIONS (flagged):
  - A1: 12-1 month momentum (skip most recent month) per the standard
    academic momentum definition — our choice; a 12-0 variant is not tested.
  - A2: BNDX (hedged) is the right international comparator — unhedged
    international bonds (e.g., BWX) would add currency noise the rule is not
    designed to time.
  - A3: 100/0 binary allocation — no partial or blended positions.

SOURCE:
  - Paper/site: none — original synthesis (labeled). Framework: Antonacci
    dual momentum (2013/2014). Priors: Asness-Moskowitz-Pedersen (2013),
    Jostova et al. (2013), Geczy & Samonov.
  - Status: original research — do not attribute to any paper.
  - What we implemented: monthly month-end dual momentum — higher 12-1m
    return leg wins iff positive, else BIL; 100% to the winner.
  - Validation: no published figure exists; our CAGR/Sharpe/MaxDD are
    reported standalone against BND / HYG buy-and-hold baselines.
  - 2026-10-13 audit fix: removed the in-code .ffill().shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (one extra stale day at each month start).

ALGORITHM INTUITION:
  Bond leadership rotates with the rate cycle: when the Fed hikes faster than
  the ECB/BoJ, hedged international bonds (BNDX) outperform US bonds on a
  relative basis; when US credit stress hits, high-yield (HYG) collapses while
  EM sovereigns (EMB) sometimes decouple. The relative leg picks whichever
  regime is currently paying; the absolute gate (positive 12-1m return)
  enforces the first rule of bond momentum — in a rising-rate bear market
  like 2022, both legs fail the gate and the strategy sits in T-bills instead
  of riding a 13% drawdown in "safe" bonds.

WHEN IT WORKS:
  Divergent rate cycles (US hiking while others hold, or vice versa) where
  one leg clearly outperforms for 6+ months; and synchronized bond bears
  (2022) where the cash gate earns 4%+ while bond indexes fall double digits.
  The EM/HYG pair should work better than BND/BNDX per Jostova — credit
  momentum is where the premium lives.

WHEN IT DOESN'T:
  Synchronized global easing/tightening where both legs move together — the
  relative pick is noise and the strategy churns between near-identical
  returns. Also in steady falling-rate regimes, the gate never triggers and
  the strategy is just an expensive way to hold whichever bond ETF lagged.

PAPER-UNIQUE ITEMS:
  The only US-vs-international bond rotation in the library; the only
  strategy built on the explicit (honest) prior that sovereign-bond momentum
  is weak and the value must come from the cash gate + credit leg.
  Distinguishes this from strategy_bondui1.py (multi-sleeve bond universe,
  not a US/intl pair), strategy_trendbonds.py (single-asset trend, no
  relative leg), and strategy_novelltacticalbond.py (proprietary composite).

DRAWDOWN ANATOMY:
  - Headline (observed): bnd_dualmom 2.57% CAGR / 0.78 Sharpe / -8.67%
    MaxDD (2014-07-02 → 2026-10-11); em_dualmom 4.15% / 0.63 / -26.55%
    (2009-01-05 → 2026-10-11).
  - 2022 bond bear (observed): the cash gate is the whole story — with both
    legs deeply negative on a 12-1m basis, the rule sat in BIL earning ~4%
    while BND fell ~13%. The -8.67% MaxDD on bnd_dualmom vs -13%+ for
    buy-and-hold confirms the gate works as designed, consistent with the
    weak-momentum/strong-gate prior.
  - em_dualmom stress (inferred): -26.55% MaxDD reflects credit selloffs
    (2015-16 EM stress, 2020Q1) where both HYG and EMB failed together and
    the gate triggered late on the 12-1m window.
  - Lesson: as the literature predicts, the relative-momentum leg adds
    little; the absolute gate is the value driver. [depth/dates observed;
    2022 mechanism observed; EM episodes inferred — needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — not yet added (this file is
    uncommitted work; add a row when committing)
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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "BND", "BNDX", "EMB", "HYG"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv", "taa_prices.csv"],
}


# ============================================================
# BOND INTERNATIONAL MODE REGISTRY
# ============================================================
BONDINTL_MODE_REGISTRY = {
    "bnd_dualmom": {
        "label": "US vs hedged-intl aggregate dual momentum (BND/BNDX)",
        "citation": (
            "Original synthesis — Antonacci dual-momentum framework "
            "applied to BND vs BNDX: hold higher 12-1m return leg iff "
            "positive, else BIL; monthly. No source paper; weak-signal "
            "priors from Asness-Moskowitz-Pedersen (2013), Jostova et al. "
            "(2013), Geczy-Samonov."
        ),
        "tickers": {
            "us": "BND",  # US aggregate bonds
            "intl": "BNDX",  # hedged international aggregate bonds
            "cash": "BIL",  # gate leg
        },
        "lookback_months": 12,
        "skip_months": 1,
    },
    "em_dualmom": {
        "label": "US high-yield vs EM sovereign dual momentum (HYG/EMB)",
        "citation": (
            "Original synthesis — same dual-momentum rule on HYG vs EMB; "
            "credit pair where Jostova et al. (2013) locate bond momentum "
            "(non-investment-grade); monthly"
        ),
        "tickers": {
            "us": "HYG",  # US high yield
            "intl": "EMB",  # EM dollar sovereign
            "cash": "BIL",
        },
        "lookback_months": 12,
        "skip_months": 1,
    },
}

MODE_REGISTRY = BONDINTL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BondIntlDualMom": ["bnd_dualmom", "em_dualmom"]}


# ============================================================
# US VS INTERNATIONAL BOND DUAL MOMENTUM
# ============================================================
class BondIntlDualMom(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BondIntlDualMom":
        key = mode.lower()
        if key not in BONDINTL_MODE_REGISTRY:
            raise ValueError(f"Unknown BondIntlDualMom registry mode: {mode}")
        cfg = BONDINTL_MODE_REGISTRY[key].copy()
        return BondIntlDualMom(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="bnd_dualmom", config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        if config is None:
            raise ValueError("BondIntlDualMom requires a registry config.")
        self.config = config
        self.mode = mode

        # Ticker roles come from config — never ticker literals in logic.
        self.tickers = config["tickers"]
        self.us = self.tickers["us"]
        self.intl = self.tickers["intl"]
        self.cash = self.tickers["cash"]
        self.legs = [self.us, self.intl]
        self.investable = self.legs + [self.cash]

        self.lookback_months = int(config.get("lookback_months", 12))
        self.skip_months = int(config.get("skip_months", 1))
        self._start_date = None

    # --------------------------------------------------------
    # DUAL-MOMENTUM SIGNAL (monthly)
    # --------------------------------------------------------
    def _monthly_pick(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Month-end series of the chosen ticker ('us' / 'intl' / 'cash').

        12-1m trailing return per leg; winner held iff its return > 0,
        else cash. NaN = insufficient history (warmup)."""
        px = prices_daily[self.legs].sort_index()
        monthends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        closes_m = px.reindex(monthends)

        n = self.lookback_months
        k = self.skip_months
        # 12-1: trailing n-month return ending k months before the signal.
        trail_ret = closes_m.shift(k).pct_change(n - k)

        def pick(row):
            if row.isna().any():
                return np.nan
            best = row.idxmax()
            return best if row[best] > 0.0 else "cash"

        return trail_ret.apply(pick, axis=1)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        picks = self._monthly_pick(prices_daily)

        B = pd.DataFrame(0.0, index=picks.index, columns=self.investable)
        for date in picks.index:
            p = picks.loc[date]
            if pd.isna(p):
                continue  # warmup: no position
            out = pd.Series(0.0, index=self.investable)
            if p == "cash":
                out[self.cash] = 1.0
            elif p == self.us:
                out[self.us] = 1.0
            else:
                out[self.intl] = 1.0
            B.loc[date] = out

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly BondIntlDualMom weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        picks = self._monthly_pick(prices_daily)
        ok = picks.index[~picks.isna()]
        if len(ok) == 0:
            raise ValueError("No valid dual-momentum signal in sample.")
        first_cash = prices_daily[self.cash].dropna().index[0]
        return max(ok[0], first_cash)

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

        S_clean, _ = self.strip_until_all_tickers_valid(prices_daily[self.investable])
        px = S_clean.loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t;
        # the runner's B.shift(1) applies the one-day execution lag. The old
        # .ffill().shift(1) here stacked with the runner's shift into a
        # two-day stale signal.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily BondIntlDualMom weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)

    results = {}
    for mode in BONDINTL_MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = BondIntlDualMom.from_registry(mode)
        res = algo.run(px[algo.investable].ffill())

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()

        stats = compute_stats(equity)
        results[mode] = stats
        print(f"  CAGR: {stats.get('CAGR', float('nan')):.2%}")
        print(f"  Sharpe: {stats.get('Sharpe', float('nan')):.2f}")
        print(f"  MaxDD: {stats.get('MaxDD', float('nan')):.2%}")
        print(f"  Period: {equity.index[0].date()} -> {equity.index[-1].date()}")

    return results


if __name__ == "__main__":
    main()
