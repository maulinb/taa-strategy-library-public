#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: White & Haghani 2025 (2025), "Elm Market Navigator whitepaper"
  - URL: https://elmwealth.com/
  - Status: labeled reconstruction
  - What we implemented: 75/25 baseline equity/bond split; valuation leg =
    5yr SPY total return with hardcoded thresholds (+1/3 baseline if 5yr
    return < 30%, -1/3 if > 100%); momentum leg = sign of 12m SPY return
    (+1/3 / -1/3 baseline); total adjustment clipped at +/-0.5 of
    baseline; equity weight clipped to [25%, 100%]; remainder in bonds.
    Elm JPM: 50% value + 50% momentum on 3 assets (SPY/VEA/AGG), value =
    -(3yr return), momentum = 12m return, top-2 equal-weight, else cash.
  - Our deviations: (D1) Paper's ERP signal is risk premium = 1/PCAPE -
    10yr TIPS real yield, with the target weight moving from baseline in
    the SAME PROPORTION as the risk premium moves from the 4% reference
    (max +/-2/3 of baseline). The code does NOT implement this: no
    PCAPE, no TIPS yield, no 4% reference — it substitutes a 5yr SPY
    return with arbitrary 30%/100% thresholds. (D2) Paper's momentum
    risk level is price above/below the 1-YEAR MOVING AVERAGE; the code
    uses the SIGN of the 12m return instead. (D3) Paper rebalances
    weekly; code rebalances monthly. (D4) Elm JPM paper value leg uses
    the EEY (excess earnings yield) apparatus vs TIPS; code uses
    inverse 3yr return. PCAPE/TIPS are NOT proxied anywhere in the code.
  - Validation: Ours: 9.68% / 0.63 / -33.19% (2010-2026) — previously
    measured under the old main() convention. Audit 2026-10-12: main()
    demo now applies the runner's one-day execution shift
    (B.shift(1)), matching run_all_strategies.py; previously it
    credited the signal month-end's own return (1-day lookahead in the
    demo only — the runner path was always honest).

Elm Market Navigator (White & Haghani, 2025) + Elm JPM
=======================================================
The paper's SPEC (what the whitepaper describes):
  - Baseline: 75% global equities / 25% fixed income
  - Risk premium = 1/PCAPE - 10yr TIPS real yield
  - Target weight varies from baseline by same proportion as
    risk premium varies from 4%, max ±2/3 baseline weight
  - Market risk level via 1yr momentum:
    above 1yr MA = low-risk (+1/3 baseline)
    below = high-risk (-1/3 baseline)
  - Weekly rebalance; live $500M ETF
What the CODE actually does: a labeled reconstruction of the above —
see SOURCE deviations D1-D4 (5yr-return valuation proxy instead of the
ERP-vs-4% signal; 12m-return sign instead of the 1yr-MA cross; monthly
rebalance). Do NOT treat this file as the paper's rule.

Elm JPM (Value + Momentum at Asset Class Level):
  - 50% value + 50% momentum (academic version)
  - Value = expected return vs TIPS (EEY apparatus)
  - Momentum = 12m trend
  - Reported: +2.5%/yr vs static since 1975

Modes:
  elm_navigator   - Elm Market Navigator
  elm_jpm         - Elm JPM value+momentum

ALGORITHM INTUITION:
  Bets that the allocation itself should adapt to conditions — shifting between aggressive and defensive sleeves based on volatility, momentum, or other regime signals. A meta-strategy: the allocation rule changes with the environment.

WHEN IT WORKS:
  Volatile regime-switching markets where static allocation would suffer — the adaptation moves to defense before deep drawdowns and re-risks for recoveries. Validated: Ours: 9.68% / 0.63 / -33.19% (2010-2026)

WHEN IT DOESN'T:
  Whipsaw regimes where the adaptation triggers too often, generating turnover without benefit. Adaptation rules add parameters that can overfit to historical regime patterns that don't repeat.

PAPER-UNIQUE ITEMS:
  Labeled reconstruction — see SOURCE deviations D1-D4. Key parameters
  from the paper that the code does NOT implement: the 4% risk-premium
  reference, the 1/PCAPE - TIPS ERP signal, and the 1yr moving-average
  cross. The code's 30%/100% 5yr-return thresholds and 12m-return-sign
  momentum gate are our own proxies, not paper parameters.

DRAWDOWN ANATOMY:
  - Episode: Whipsaw regimes: repeated -3% to -8% adaptation losses
    Cause: whipsaw
    Mechanism: The adaptation rule triggers defensive shifts on noise, then re-risks into continued chop. Each adaptation cycle costs turnover and timing slippage without capturing a real regime change.
    Recovery: Quick per-episode, but cumulative drag compounds in trendless markets.
    Lesson: Adaptive allocation needs a real regime to adapt to. In trendless chop, the adaptation IS the cost — consider whether the adaptation rule has a deadband or confirmation requirement.
    [inferred from strategy type]
  - Episode: 2020: adaptation lag in V-recovery
    Cause: V-shaped recovery
    Mechanism: Defensive adaptation triggered correctly into the crash, but the re-risking rule (requiring sustained calm or momentum recovery) lagged the violent rebound by weeks to months.
    Recovery: Re-risked late; missed the fastest gains.
    Lesson: Adaptive strategies are asymmetric: fast to defend, slow to re-risk. This is by design, but in V-recoveries it's expensive. Don't override mid-episode, but size knowing this failure mode.
    [observed 2020 across adaptive strategies]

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
    "yahoo": ["AGG", "BIL", "SPY", "TIP", "VEA", "VWO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "Elm": (
        "White & Haghani (2025) Elm Market Navigator whitepaper. / "
        "White & Haghani JPM: Value and Momentum at Asset Class Level."
    ),
}

ASSUMPTIONS = [
    "A1: PCAPE and TIPS yield are NOT implemented or proxied — the "
    "valuation leg uses a 5yr SPY return with hardcoded 30%/100% "
    "thresholds (documented deviation D1).",
    "A2: Elm JPM: value=inverse 3yr return; momentum=12m return.",
]

MODE_PARAMS = {
    "elm_navigator": {
        "tickers": {
            "us": "SPY",
            "dev": "VEA",
            "em": "VWO",
            "bond": "AGG",
            "cash": "BIL",
            "tips": "TIP",
        }
    },
    "elm_jpm": {
        "tickers": {
            "us": "SPY",
            "dev": "VEA",
            "bond": "AGG",
            "cash": "BIL",
            "tips": "TIP",
        }
    },
}


class ElmNavigator(Algo):
    """Elm Market Navigator and Elm JPM."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="elm_navigator", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        self.tickers = list(MODE_PARAMS[mode]["tickers"].values())
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="elm_navigator", **kwargs):
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")

        if self.mode == "elm_navigator":
            B_d = self._navigator(px)
        else:
            B_d = self._jpm(px)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        Added 2026-10-12 (CRITICAL): the class defined run_daily_direct()
        but no run(), so the base Algo.run() -> weights() -> init_step path
        raised AttributeError in the standard runner.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res

    def _navigator(self, px):
        tickers = self.config["tickers"]
        _US, _DEV, _EM = tickers["us"], tickers["dev"], tickers["em"]
        _BOND, _CASH = tickers["bond"], tickers["cash"]
        spy = px[_US]
        mom12 = spy / spy.shift(252) - 1
        val5 = spy / spy.shift(1260) - 1

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me not in mom12.index or pd.isna(mom12.loc[me]):
                Bm.loc[me, _US] = 0.45
                Bm.loc[me, _DEV] = 0.15
                Bm.loc[me, _EM] = 0.15
                Bm.loc[me, _BOND] = 0.25
                continue

            m = mom12.loc[me]
            v = val5.loc[me] if me in val5.index and not pd.isna(val5.loc[me]) else 0.5

            mom_adj = 0.33 if m > 0 else -0.33
            val_adj = -0.33 if v > 1.0 else (0.33 if v < 0.3 else 0)

            total_adj = np.clip(mom_adj + val_adj, -0.5, 0.5)
            eq_w = 0.75 * (1 + total_adj)
            eq_w = np.clip(eq_w, 0.25, 1.0)
            bond_w = 1.0 - eq_w

            Bm.loc[me, _US] = eq_w * 0.6
            Bm.loc[me, _DEV] = eq_w * 0.2
            Bm.loc[me, _EM] = eq_w * 0.2
            if _BOND in self.tickers:
                Bm.loc[me, _BOND] = bond_w
            else:
                Bm.loc[me, _CASH] = bond_w

        return self._monthly_to_daily(Bm, px)

    def _jpm(self, px):
        tickers = self.config["tickers"]
        _US, _DEV, _BOND = tickers["us"], tickers["dev"], tickers["bond"]
        _CASH = tickers["cash"]
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        assets = [_US, _DEV, _BOND]
        assets = [a for a in assets if a in px.columns]

        for me in month_ends:
            scores = {}
            for a in assets:
                if a not in px.columns:
                    continue
                if me in px.index:
                    idx = px.index.get_loc(me)
                    mom = px[a].iloc[idx] / px[a].iloc[idx - 252] - 1 if idx >= 252 else 0
                    val = -(px[a].iloc[idx] / px[a].iloc[idx - 756] - 1) if idx >= 756 else 0
                    scores[a] = 0.5 * val + 0.5 * mom
                else:
                    scores[a] = 0

            ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            if ranked and ranked[0][1] > 0:
                top2 = [r[0] for r in ranked[:2]]
                for a in top2:
                    Bm.loc[me, a] = 0.5
            else:
                Bm.loc[me, _CASH] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _monthly_to_daily(self, Bm, px):
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        return B_d


MODE_REGISTRY = {k: ElmNavigator for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ElmNavigator": ["elm_navigator", "elm_jpm"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = list(MODE_PARAMS[mode]["tickers"].values())
        print(f"\nDownloading for {mode}...")
        px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill().dropna()
        algo = ElmNavigator.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"{mode:15s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
