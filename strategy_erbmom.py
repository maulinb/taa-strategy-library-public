#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ERB-HARVEY TACTICAL COMMODITY MOMENTUM — time-series momentum on broad commodities
----------------------------------------------------------------------------------
Implements the time-series (absolute) momentum leg of Erb & Harvey's tactical
commodity-futures strategies: at each month-end, go long the broad commodity
index for the next month if its prior N-month excess return was positive;
otherwise sit in T-bills. Erb & Harvey (2006) test four tactical approaches and
find the momentum and term-structure overlays "provide higher average returns
and lower risk than a long-only commodity futures exposure."

Our implementable rule (paper Strategy 2, long-only ETF adaptation):
  At each month-end M (signal applies to month M+1, no lookahead):
    if trailing-N-month total return of DBC > 0: hold 100% DBC next month
    else: hold 100% BIL next month.

The paper's original is long/short on the GSCI (long if prior 12m excess
return positive, short if negative, Dec 1982–May 2004 test window). We implement
the long/flat adaptation because (a) the library's ETF framework does not short,
and (b) DBC is the closest liquid ETF proxy for the GSCI-style broad commodity
basket available over our full sample.

Modes:
  erb_ts12 — 12-month trailing return sign (the paper's specification).
  erb_ts6  — 6-month trailing return sign (robustness check; faster regime
             response at the cost of more whipsaw).

CITATIONS:
  - Claude B. Erb & Campbell R. Harvey, "The Tactical and Strategic Value of
    Commodity Futures" (NBER Working Paper w11222, March 2005; Financial
    Analysts Journal 62(2), 2006) — Section on tactical strategies: "We
    examine three trading strategies that use both momentum and the term
    structure of futures prices. We find that the tactical strategies provide
    higher average returns and lower risk than a long-only commodity futures
    exposure." Strategy 2: "Go long the GSCI for one month if the previous
    one year excess return has been positive or go short the GSCI if the
    previous one year excess return has been negative."
    https://ssrn.com/abstract=693083
    https://people.duke.edu/~charvey/Research/Working_Papers/W77_The_tactical_and.pdf
  - The paper's companion result (Erb & Harvey 2006, cited in Miffre & Rallis
    2007): a 12-month ranking / 1-month holding cross-sectional momentum
    portfolio "longs commodity futures with the highest prior 12-month returns
    and shorts the worst-performing," returning "more than 10% per annum."

NOTES:
  - IMPLEMENTATION: long/flat time-series momentum on DBC (broad commodity
    ETF); BIL is the flat leg.
  - DEVIATION: paper is long/short on GSCI futures; ours is long/flat on the
    DBC ETF (no shorting in this framework). Term-structure strategies from
    the same paper are NOT implemented — they require futures-curve
    (backwardation/contango) data unavailable at the ETF level.
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before N months of DBC history exist.

ASSUMPTIONS (flagged):
  - A1: DBC proxies the GSCI-style broad commodity index — reasonable (both
    production-weighted energy-tilted baskets) but DBC's exact composition
    differs from the GSCI.
  - A2: total-return sign on DBC approximates the paper's excess-return sign —
    over monthly horizons the T-bill leg's return is small, so the sign rarely
    differs.
  - A3: N-month trailing return measured on month-end closes (paper uses
    monthly futures settlement prices — equivalent cadence).

SOURCE:
  - Paper: Erb & Harvey, "The Tactical and Strategic Value of Commodity
    Futures" (NBER w11222, 2005; FAJ 2006).
  - URLs: https://ssrn.com/abstract=693083
  - Status: verified rule description from the paper's tactical-strategy
    section (Strategy 2: 12-month momentum sign on the broad index).
  - What we implemented: monthly month-end check — 100% DBC iff trailing
    N-month DBC total return > 0, else 100% BIL; position held for the next
    full month.
  - Our deviations: long/flat instead of long/short (A-framework); DBC for
    GSCI (A1); total instead of excess return (A2).
  - Validation: the paper publishes no single-number backtest for Strategy 2
    alone (it reports the tactical family beats long-only on return and risk);
    our CAGR/Sharpe/MaxDD are reported standalone.
  - Fix 2026-11-14 (Pattern-B double-lag, cf. #81/PR #83): run_daily_direct
    pre-shifted B_d (.shift(1)); AlgoResult._recalculate and the runner
    each shift B again, so every monthly rebalance applied a trading day
    late (decision first held t+2). B_d is now decision-date aligned
    (Convention A). Runner trial (data asof 2026-11-13): erb_ts12 1.26% /
    0.09 / -52.76% (was 0.81% / 0.06 / -56.64%), erb_ts6 4.35% / 0.31 /
    -48.80% (was 3.98% / 0.28 / -52.93%). Standalone full panel
    (2007-05-31 -> 2026-11-14): ts12 3.77% / 0.30 / -52.76% (was 3.78% /
    0.30 / -55.34%), ts6 5.16% / 0.41 / -48.80% (was 5.18% / 0.41 /
    -52.24%). The forensic-audit MAJOR finding is resolved by this fix;
    the audit verdict flips MAJOR -> CLEAN when data/
    library_ranking_prelim.csv (gitignored, not in the repo) is updated
    at the next site-data rebuild.

ALGORITHM INTUITION:
  Commodity trends persist because supply cannot adjust quickly — when oil or
  metals start running, producers need months to respond, so the price move
  extends. The 12-month sign is a slow regime filter: it keeps you in during
  multi-year commodity bull markets (2002-2008, 2020-2022) and parks you in
  T-bills through the long grinding bear markets (2008-2020) where buy-and-
  hold commodities bleed. It is time-series momentum in its simplest form —
  one asset, one sign, no ranking.

WHEN IT WORKS:
  Sustained commodity regimes in either direction — long bull markets where it
  rides DBC, and long bears where it sits in BIL while long-only commodity
  holders lose 50-70%. The 2008-2020 commodity bear is the showcase: the rule
  spends most of it in T-bills.

WHEN IT DOESN'T:
  Choppy, directionless commodity markets where the 12-month return flickers
  around zero — the rule whipsaws between DBC and BIL, paying the switching
  cost without capturing a trend. The 6-month variant whipsaws more. Also lags
  at regime turns: it needs the trailing window to flip sign, so it misses the
  first months of every new trend.

PAPER-UNIQUE ITEMS:
  Pure time-series (absolute) momentum on a single broad commodity index with
  a binary long/flat output — no cross-sectional ranking, no term-structure
  input. The 12-month lookback is the paper's specification; the 6-month mode
  is our robustness check. Distinguishes this from strategy_commsat.py (cross-
  sectional satellite with reversal + skewness) and strategy_carry.py (yield-
  based, not momentum-based).

DRAWDOWN ANATOMY:
  - Headline (post-fix, standalone full panel 2007-05-31 -> 2026-11-14):
    erb_ts12 3.77% CAGR / 0.30 Sharpe / -52.76% MaxDD; erb_ts6 5.16% /
    0.41 / -48.80%. Pre-fix figures were 3.78% / 0.30 / -55.34% and
    5.18% / 0.41 / -52.24% (double-lagged books held the crash leg a
    day longer at every switch). Both beat DBC buy-and-hold (deeply
    negative over the window) via the cash leg, but the 12-month
    detection lag lets a large portion of the 2008 commodity collapse
    through before the sign flips — the -52.76% MaxDD (peak 2008-07-02
    -> trough 2010-05-20, recovered 2026-03-11) is the cost of the
    slow filter.
  - Mechanism (inferred): 2008 — DBC peaked July 2008; trailing-12m return
    stayed positive for months into the crash (the window still contained
    the run-up), so the rule held DBC deep into the selloff. The 6-month
    variant exits faster, hence its better CAGR/Sharpe.
  - Lesson: time-series momentum on commodities is a regime filter with a
    slow trigger; the cash leg helps vs buy-and-hold but cannot dodge the
    first leg of a crash. [depth/dates observed; 2008 mechanism inferred — needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv rows 773-774 (erb_ts12,
    erb_ts6) — post-fix runner numbers recorded there
  - Full library run: data/final_summary_report.csv — Nov 11, 2026 run
    rows are pre-fix; post-fix numbers from the targeted runner trial
    (2026-11-14, data asof 2026-11-13) in the SOURCE fix record above
  - Strategy-specific: run __main__ below for a smoke test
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
    "yahoo": ["BIL", "DBC"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv", "taa_prices.csv"],
}


# ============================================================
# ERB-HARVEY MOMENTUM MODE REGISTRY
# ============================================================
ERBMOM_MODE_REGISTRY = {
    "erb_ts12": {
        "label": "Erb-Harvey commodity time-series momentum (12m sign)",
        "citation": (
            "Erb & Harvey (2006) tactical Strategy 2: long GSCI if prior "
            "12m excess return positive (short if negative); long/flat ETF "
            "adaptation — 100% DBC iff trailing 12m DBC return > 0 else "
            "100% BIL; monthly"
        ),
        "tickers": {
            "commodity": "DBC",  # broad commodity basket (GSCI proxy)
            "cash": "BIL",  # flat leg
        },
        "lookback_months": 12,
    },
    "erb_ts6": {
        "label": "Erb-Harvey commodity time-series momentum (6m sign)",
        "citation": (
            "Same rule with 6-month trailing return — faster regime "
            "response, more whipsaw; robustness check on the 12m spec"
        ),
        "tickers": {
            "commodity": "DBC",
            "cash": "BIL",
        },
        "lookback_months": 6,
    },
}

MODE_REGISTRY = ERBMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ErbHarveyMom": ["erb_ts12", "erb_ts6"]}


# ============================================================
# ERB-HARVEY TACTICAL COMMODITY MOMENTUM
# ============================================================
class ErbHarveyMom(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ErbHarveyMom":
        key = mode.lower()
        if key not in ERBMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown ErbHarveyMom registry mode: {mode}")
        cfg = ERBMOM_MODE_REGISTRY[key].copy()
        return ErbHarveyMom(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="erb_ts12", config=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        if config is None:
            raise ValueError("ErbHarveyMom requires a registry config.")
        self.config = config
        self.mode = mode

        # Ticker roles come from config — never ticker literals in logic.
        self.tickers = config["tickers"]
        self.commodity = self.tickers["commodity"]
        self.cash = self.tickers["cash"]
        self.investable = [self.commodity, self.cash]

        self.lookback_months = int(config.get("lookback_months", 12))
        self._start_date = None

    # --------------------------------------------------------
    # MOMENTUM SIGNAL (monthly)
    # --------------------------------------------------------
    def _monthly_signal(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Boolean month-end series: True = hold commodity next month.

        Trailing-N-month total return of DBC > 0 (Erb-Harvey Strategy 2
        sign rule). NaN = insufficient history (warmup)."""
        px = prices_daily[[self.commodity]].sort_index()
        monthends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        closes_m = px[self.commodity].reindex(monthends)

        # N-month trailing total return, shifted so the signal month's
        # own return is included but the position starts next month
        # (no lookahead: the decision-date book is shifted once, at
        # execution, by AlgoResult._recalculate / the runner).
        trail_ret = closes_m.pct_change(self.lookback_months)
        sig = trail_ret > 0.0
        return sig.mask(trail_ret.isna())

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        signal = self._monthly_signal(prices_daily)

        B = pd.DataFrame(0.0, index=signal.index, columns=self.investable)
        for date in signal.index:
            s = signal.loc[date]
            if pd.isna(s):
                continue  # warmup: no position
            out = pd.Series(0.0, index=self.investable)
            if bool(s):
                out[self.commodity] = 1.0
            else:
                out[self.cash] = 1.0
            B.loc[date] = out

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly ErbHarveyMom weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        signal = self._monthly_signal(prices_daily)
        ok = signal.index[~signal.isna()]
        if len(ok) == 0:
            raise ValueError("No valid momentum signal in sample.")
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
                raise RuntimeError(f"Daily ErbHarveyMom weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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
    for mode in ERBMOM_MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = ErbHarveyMom.from_registry(mode)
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
