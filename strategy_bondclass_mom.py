#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BOND CLASS MOMENTUM ROTATION — Original Synthesis
-------------------------------------------------
Tactical rotation between bond CLASSES (not single bonds) using
relative + absolute momentum. Three sleeves:

  credit_mom:    HYG (high yield) vs LQD (investment grade) vs TLT
                 (long Treasury) — which credit class leads?
  duration_mom:   TLT (long) vs IEF (intermediate) vs SHY (short) —
                 which duration bucket leads?
  tips_mom:       TIP (TIPS) vs IEF (nominal) — inflation protection
                 vs nominal duration.

Rules (all modes): at month-end, rank the sleeve's ETFs by trailing
6-month total return. Hold the top-1. If the top-1's 6m return is
negative, move to BIL (absolute momentum gate, Antonacci-style).
Monthly rebalance; signal applies to the following month (no lookahead).

Modes:
  credit_mom    — HYG/LQD/TLT + BIL gate
  duration_mom  — TLT/IEF/SHY + BIL gate
  tips_mom      — TIP/IEF + BIL gate

CITATIONS:
  - Jostova, Nikolova, Philipov & Stahel (2013), "Momentum in Corporate
    Bond Returns," Review of Financial Studies 26(7):1649-1693.
    Documents momentum in single corporate bonds, driven EXCLUSIVELY
    by non-investment-grade (NIG) names: 59bps/month overall, 192bps
    in NIG. IG bonds show no significant momentum. Our credit_mom
    sleeve is inspired by this NIG concentration but operates at the
    ETF class level (HYG vs LQD), which is a different — and weaker —
    implementation. Labeled as synthesis, not replication.
  - Ilmanen (2011), "Expected Returns" (Wiley), Ch. 9 (bond risk
    premium, duration timing) and Ch. 10 (credit risk premium, tactical
    forecasting of corporate bond outperformance). Provides the
    conceptual framework for duration and credit timing but no
    specific implementable rules. Our duration_mom and credit_mom
    are original implementations of his framework.
  - Antonacci (2014), "Dual Momentum Investing" — the absolute momentum
    gate (if top pick's trailing return < 0, go to cash) follows his
    dual-momentum logic.
  - Asness, Moskowitz & Pedersen (2013), "Value and Momentum Everywhere,"
    Journal of Finance — found NO significance in the fixed-income
    momentum factor. This is a caution: our ETF-level momentum may be
    weaker than the single-bond literature suggests.

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights emitted before 7 months of price history (6m lookback + 1m).
  - ETF-level bond momentum is weaker than single-bond momentum per the
    literature. Results should be interpreted as a class-rotation
    overlay, not a high-conviction alpha.

SOURCE:
  - Paper/site: Original synthesis (no single paper publishes ETF-level
    bond class rotation rules)
  - Status: labeled original synthesis — building blocks from Jostova
    et al. (2013), Ilmanen (2011), Antonacci (2014)
  - What we implemented: 6m relative momentum + absolute gate across
    bond classes, monthly, ETF-implementable
  - Deviations: N/A (no source strategy to deviate from)
  - Validation: see backtest results below; no published figures to
    validate against (synthesis, not replication)
  - 2026-10-13 audit fix: removed the in-code .ffill().shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (one extra stale day at each month start).

ALGORITHM INTUITION:
  Bets that bond CLASS leadership persists: when high-yield is beating
  investment-grade, it tends to keep beating it for months (credit
  cycle); when long duration is beating short, the rate trend persists.
  The 6-month lookback captures these medium-term class rotations
  without whipsawing on monthly noise. The BIL gate ensures we don't
  hold a "winner" that's still losing money in absolute terms.

WHEN IT WORKS:
  Clean credit cycles (2009-2019): HYG leads for years during
  risk-on, TLT leads during flight-to-safety. Sustained rate trends
  (falling rates 2008, 2019-2020) where duration_mom rides TLT.

WHEN IT DOESN'T:
  Rate shocks where ALL bond classes fall together (2022): the
  relative winner is still down, and the BIL gate triggers late.
  Choppy range-bound rates where leadership flips monthly.

PAPER-UNIQUE ITEMS:
  No paper to distinguish from — this is an original synthesis.
  Key design choices: 6m lookback (not 12m) because bond trends are
  shorter-lived than equity trends; top-1 concentration (not top-2)
  because bond classes are fewer and more correlated than equities;
  BIL gate (not SHY) for a true zero-duration safe haven.

DRAWDOWN ANATOMY:
  - credit_mom: -20.58% (peak 2008-12-30 -> trough 2009-07-07,
    recovered 2010-04-14). Cause: GFC aftermath — the 6m momentum
    held Treasuries (TLT) through the late-2008 flight-to-safety,
    then was slow to rotate into the sharp 2009 credit rebound.
    Mechanism: momentum lag in a V-shaped recovery.
    [observed 2008-2010]
  - duration_mom: -25.70% (peak 2008-12-30 -> trough 2009-12-28,
    recovered 2011-10-03). Cause: choppy rate environment 2009-2010
    where duration leadership flipped repeatedly. Mechanism:
    whipsaw between TLT/IEF/SHY as the Fed's policy path was
    uncertain. [observed 2008-2011]
  - tips_mom: -12.42% (peak 2021-11-09 -> trough 2024-04-25, not yet
    recovered as of 2026-09). Cause: 2022-2024 rate shock — both TIP
    and IEF fell together as real yields surged. Mechanism: no
    diversification benefit when inflation and nominal rates rise
    in tandem; the relative trade offers no shelter. [observed
    2021-2024]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run __main__ below for smoke test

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

import pandas as pd

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "HYG", "IEF", "LQD", "SHY", "TIP", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# BOND CLASS MOMENTUM MODE REGISTRY
# ============================================================
BONDCLASS_MOM_MODE_REGISTRY = {
    "credit_mom": {
        "label": "Credit Class Momentum (HYG/LQD/TLT)",
        "tickers": {
            "hy": "HYG",
            "ig": "LQD",
            "treasury": "TLT",
            "cash": "BIL",
        },
        "lookback_months": 6,
        "citation": (
            "Original synthesis: 6m relative momentum across credit "
            "classes (HYG/LQD/TLT), BIL gate if top-1 negative. "
            "Inspired by Jostova et al. (2013) NIG momentum."
        ),
    },
    "duration_mom": {
        "label": "Duration Momentum (TLT/IEF/SHY)",
        "tickers": {
            "long": "TLT",
            "intermediate": "IEF",
            "short": "SHY",
            "cash": "BIL",
        },
        "lookback_months": 6,
        "citation": (
            "Original synthesis: 6m relative momentum across duration "
            "buckets (TLT/IEF/SHY), BIL gate if top-1 negative. "
            "Inspired by Ilmanen (2011) duration timing framework."
        ),
    },
    "tips_mom": {
        "label": "TIPS vs Nominal Momentum (TIP/IEF)",
        "tickers": {
            "tips": "TIP",
            "nominal": "IEF",
            "cash": "BIL",
        },
        "lookback_months": 6,
        "citation": (
            "Original synthesis: 6m relative momentum TIP vs IEF, "
            "BIL gate if top-1 negative. Inflation-protection timing."
        ),
    },
}

MODE_REGISTRY = BONDCLASS_MOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BondClassMom": ["credit_mom", "duration_mom", "tips_mom"]}


# ============================================================
# BOND CLASS MOMENTUM
# ============================================================
class BondClassMom(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BondClassMom":
        key = mode.lower()
        if key not in BONDCLASS_MOM_MODE_REGISTRY:
            raise ValueError(f"Unknown BondClassMom registry mode: {mode}")
        cfg = BONDCLASS_MOM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        lookback = kwargs.pop("lookback_months", cfg["lookback_months"])
        return BondClassMom(
            tickers=tickers,
            lookback_months=lookback,
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, tickers, lookback_months=6, mode="credit_mom", config=None, **kwargs):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)
        self.tickers = dict(tickers)
        self.lookback_months = lookback_months
        self.mode = mode
        self.config = config or {}
        # Risky sleeve = all except cash
        self.risky = [t for k, t in self.tickers.items() if k != "cash"]
        self.cash = self.tickers["cash"]
        self.investable = sorted(set(self.risky + [self.cash]))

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
        return max(valid_dates)

    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ):
        from result import AlgoResult

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t;
        # the runner's B.shift(1) applies the one-day execution lag. The old
        # .ffill().shift(1) here stacked with the runner's shift into a
        # two-day stale signal.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        # Month-end prices: group by month period, take last
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        # Ensure DatetimeIndex (groupby.tail may return PeriodIndex in some versions)
        if isinstance(prices_m.index, pd.PeriodIndex):
            prices_m.index = prices_m.index.to_timestamp("M")

        lb = self.lookback_months
        # 6-month total return for each risky asset
        mom = prices_m[self.risky] / prices_m[self.risky].shift(lb) - 1.0

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            m = mom.loc[date].dropna()
            if len(m) == 0:
                continue
            # Top-1 by momentum
            top = m.idxmax()
            if m[top] > 0:
                B.loc[date, top] = 1.0
            else:
                B.loc[date, self.cash] = 1.0

        return B


if __name__ == "__main__":
    import sys

    print("BondClassMom smoke test — verifying all modes construct...")
    for mode in BONDCLASS_MOM_MODE_REGISTRY:
        try:
            algo = BondClassMom.from_registry(mode)
            print(f"  OK: {mode} -> {algo.investable}")
        except Exception as e:
            print(f"  FAIL: {mode}: {e}")
            sys.exit(1)
    print("All modes construct successfully.")
