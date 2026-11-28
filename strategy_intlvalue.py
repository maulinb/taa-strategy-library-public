#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Global Value country rotation — Meb Faber "Global Value" (Faber 2012 SSRN;
Cambria GVAL ETF). Labeled: valuation-data APPROXIMATION, not a replication.

FABER'S IDEA: rank countries by valuation (Faber used the 10-year CAPE
across ~40 countries) and own the cheapest. Cheap countries subsequently
outperform — the global value premium. Cambria's GVAL ETF implements a
version of this (deep-value stocks in the cheapest countries).

WHAT WE IMPLEMENT: each quarter-end, rank 8 country ETFs by trailing-12m
dividend yield (HIGH yield = cheap = value proxy) and hold the cheapest
1-2 (or top-3 for the divyield mode), equal-weighted, rebalanced quarterly.

UNIVERSE NOTE (deviation from the assignment spec): the spec suggested
SPY/EFA/VWO/EWJ/EWG. EFA and VWO have NO trailing-dividend-yield history
in data/carry_divyields.csv, and they are composites of the single-country
ETFs anyway. Faber ranks ~40 individual countries, so the 8 single-country
ETFs we rank (SPY, EWA, EWC, EWG, EWJ, EWP, EWU, EEM) are a closer match
to the paper's country-level spirit. EEM joins the ranking in Q2 2003
(inception); before that the ranking uses the 7 available ETFs
(documented, not backfilled).

HONEST DATA LIMITATIONS (read before citing this as "Faber"):
  1. NO country CAPE in this repo. Faber's signal is the 10-year CAPE;
     ours is the trailing-12m cash dividend yield (data/carry_divyields.csv,
     monthly, 2000-12-31 -> present, built by data/pull_divyields.py from
     yfinance dividends). Dividend yield is a noisy value proxy: yields
     rise when prices fall (good — that IS cheapness), but also when
     payout ratios are structurally high (not cheapness). The two are
     confounded here. The repo's CAPE proxy preference order
     (CAPE > yield > inverse 5y return) collapses to yield-only because
     no country-level CAPE feed exists (data/cape_monthly.csv and
     data/shiller_cape_monthly.csv are US-only).
  2. UNIVERSE OF 8, not ~40 countries. Faber ranked ~40; we rank 8.
     Single-country concentration is high — the cheapest-1 mode is
     routinely 100% in one small market.
  3. Yields are cash dividends only (TTM sum / month-end close); special
     distributions and buybacks are invisible, which systematically
     understates US "cheapness" vs high-payout markets.
  4. GVAL holds deep-value STOCKS within cheap countries; we hold the
     cap-weighted country ETF. Country-level value != stock-level value.

MODES:
  - cheapest1: 100% in the single highest-yield country ETF
  - cheapest2: 50/50 in the two highest-yield country ETFs
  - divyield:  equal-weight in the TOP-3 by yield (rank by yield only —
               no rank-weighting, no momentum filter)

EXECUTION: quarter-end (Mar/Jun/Sep/Dec) signals, applied the next trading
day (no lookahead). Yields are known at the rebalance date (TTM dividends
through the quarter-end close). No weights before the first valid
quarter-end (Dec 2000).

CITATIONS:
  - Meb Faber, "Global Value: Building Trading Models with the 10 Year
    CAPE" (2012), SSRN: https://papers.ssrn.com/abstract=2129474
  - Cambria Global Value ETF (GVAL) — practitioner implementation of
    country-level value.

NOTES:
  - Quarterly cadence matches Faber's slow-moving valuation signal and
    keeps turnover (and the tax bite) low vs monthly momentum.
  - No currency hedging; ETF prices are USD total-return.

SOURCE:
  - Paper/site: Meb Faber (2012) "Global Value" SSRN + Cambria GVAL
    - Status: labeled approximation — do NOT attribute our numbers to
      Faber. Valuation input (CAPE) replaced by TTM dividend yield;
      universe 8 vs ~40 countries; country ETF vs deep-value stocks.
    - What we implemented: quarterly rank of 8 country ETFs by TTM
      dividend yield, long cheapest 1-2 (or top-3 EW), next-day execution.
    - Our deviations: everything in HONEST DATA LIMITATIONS 1-4 plus the
      UNIVERSE NOTE above.
    - Validation: see WHERE TO FIND RESULTS / __main__ output. Faber
      reports a significant global value premium; our 8-ETF yield proxy
      is a much noisier instrument — compare with humility.

ALGORITHM INTUITION:
  Countries, like stocks, mean-revert in valuation: the markets everyone
  hates (high yield = prices beaten down relative to payouts) tend to
  outperform the beloved ones (low yield = priced for perfection) over
  subsequent years. Quarterly rotation into the highest-yield countries
  harvests the global value premium with a handful of trades a year.

WHEN IT WORKS:
  Valuation-driven regime changes — e.g. 2003-2007 (EM/commodity-country
  value run), 2009-2010 rebound in beaten-down markets, 2022-2023 (US
  mega-cap expensive, UK/EU/Japan value bid). Long stretches where the
  cheapest markets stay cheap-and-getting-cheaper are avoided by the
  quarterly refresh.

WHEN IT DOESN'T:
  Value traps: a market can stay "cheap" for a decade (Japan 1990s-2000s,
  Spain/Italy post-2010) while the expensive market (US) compounds — the
  cheapest-1 mode concentrates fully in the trap. Momentum-driven US-led
  bull markets (2013-2021) punish systematic anti-US rotation; the yield
  proxy structurally underweights the US (buybacks invisible), so this
  strategy is structurally short US mega-cap growth.

PAPER-UNIQUE ITEMS:
  Faber's: 10-year CAPE, ~40 countries, cheapest decile, annual rebalance,
  deep-value stock selection within countries (GVAL). Ours: TTM dividend
  yield, 8 ETFs, cheapest 1-2 / top-3, quarterly rebalance, cap-weighted
  country ETFs. The gap between these two lists is the approximation error —
  stated plainly so nobody mistakes our backtest for Faber's result.

DRAWDOWN ANATOMY (observed 2000-12-29 -> 2026-10-09):
  - Episode: 2008 GFC. Calendar-2008 returns: cheapest1 -17.75%,
    cheapest2 -21.23%, divyield -24.41% (SPY ~-37%). Cheap
    financial-heavy markets (UK, Spain) were the epicenter, so the
    value rotation lost money — but the non-US tilt cushioned vs SPY
    rather than compounding the loss as feared. Full-window MaxDDs:
    -37.8% / -37.2% / -38.5%.
  - Episode: 2013-2021 US exceptionalism. 9y CAGRs: cheapest1 4.42%,
    cheapest2 7.75%, divyield 6.75% vs SPY ~13.4% over the same window.
    Persistent structural underweight of the US (buybacks invisible to
    the yield proxy) is the mechanism — the yield proxy is structurally
    short US mega-cap growth, and 2013-2021 was the decade that trade
    punished most.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row pending — add on next map update)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/intlvalue_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EEM", "EWA", "EWC", "EWG", "EWJ", "EWP", "EWU", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["carry_divyields.csv", "intlvalue_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers for the
# Global Value family. Each registry entry references this via "tickers".
# Country ETF -> market mapping is informational (roles are the tickers).
_TICKERS = {
    "us": "SPY",  # United States
    "au": "EWA",  # Australia
    "ca": "EWC",  # Canada
    "de": "EWG",  # Germany
    "jp": "EWJ",  # Japan
    "es": "EWP",  # Spain
    "uk": "EWU",  # United Kingdom
    "em": "EEM",  # Emerging markets
}

# ============================================================
# GLOBAL VALUE MODE REGISTRY
# ============================================================
INTLVALUE_MODE_REGISTRY = {
    "intlvalue_cheapest1": {
        "tickers": _TICKERS,
        "label": "Global Value cheapest-1 (top yield)",
        "rule": "cheapest1",
        "citation": (
            "Faber (2012) Global Value approximation: quarterly, 100% in highest TTM-dividend-yield country ETF"
        ),
    },
    "intlvalue_cheapest2": {
        "tickers": _TICKERS,
        "label": "Global Value cheapest-2 (top-2 yield, EW)",
        "rule": "cheapest2",
        "citation": ("Faber (2012) Global Value approximation: quarterly, 50/50 in two highest-yield country ETFs"),
    },
    "intlvalue_divyield": {
        "tickers": _TICKERS,
        "label": "Global Value divyield (top-3 by yield, EW)",
        "rule": "divyield",
        "citation": ("Faber (2012) Global Value approximation: quarterly, rank by yield only, equal-weight top-3"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IntlValue": ["intlvalue_cheapest1", "intlvalue_cheapest2", "intlvalue_divyield"]}

QUARTER_ENDS = {3, 6, 9, 12}
TOP_N = {"cheapest1": 1, "cheapest2": 2, "divyield": 3}


class IntlValue(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IntlValue":
        key = mode.lower()
        if key not in INTLVALUE_MODE_REGISTRY:
            raise ValueError(f"Unknown IntlValue registry mode: {mode}")
        cfg = INTLVALUE_MODE_REGISTRY[key].copy()
        return IntlValue(mode=key, rule=cfg["rule"], config=cfg, **kwargs)

    def __init__(self, mode="intlvalue_cheapest2", rule="cheapest2", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.rule = rule
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)
        self.universe = list(self.tickers.values())
        self.top_n = TOP_N[rule]

    # ----------------------------------------------------------
    # Signal construction
    # ----------------------------------------------------------
    def _compute_quarterly_signals(self, prices_daily: pd.DataFrame, yields_m: pd.DataFrame) -> pd.DataFrame:
        """Quarter-end signals -> target weights. Signal date is the LAST
        trading day of Mar/Jun/Sep/Dec; weights apply from the NEXT
        trading day. Only ETFs with valid price AND yield rank each quarter
        (EEM joins in Q2 2003 — documented, not backfilled)."""
        # Last VALID trading day of each month (the price panel carries NaN
        # weekend/holiday rows; a literal tail(1) would grab those and the
        # quarter would be silently skipped).
        px_valid = prices_daily[self.universe].dropna(how="all")
        px_m = (
            px_valid[px_valid.notna().any(axis=1)]
            .groupby(px_valid[px_valid.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
        )
        px_m = px_m[~px_m.index.duplicated(keep="last")]

        # Yields are calendar month-ends; prices are trading-day month-ends.
        # Align by month period so every quarter-end finds its yield row.
        y_by_period = {}
        for per, grp in yields_m.groupby(yields_m.index.to_period("M")):
            y_by_period[per] = grp.iloc[-1]

        # quarter-end dates present in both panels
        q_dates = [d for d in px_m.index if d.month in QUARTER_ENDS and d.to_period("M") in y_by_period]

        B = pd.DataFrame(0.0, index=px_m.index, columns=self.universe)
        for date in q_dates:
            yld = y_by_period[date.to_period("M")]
            avail = [t for t in self.universe if pd.notna(px_m.loc[date, t]) and t in yld.index and pd.notna(yld[t])]
            if len(avail) < self.top_n:
                continue  # not enough rankable ETFs — no weights
            ranked = sorted(avail, key=lambda t: yld[t], reverse=True)  # high yield = cheap
            picks = ranked[: self.top_n]
            w = 1.0 / len(picks)
            for t in picks:
                B.loc[date, t] = w
        # rows before the first valid quarter-end stay 0 -> excluded
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, yields_m: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        quarterly = self._compute_quarterly_signals(prices_daily, yields_m)
        first_sig = quarterly.index[quarterly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.universe].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = quarterly.index.union(px.index).sort_values()
        B_d = quarterly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.universe)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_yields():
        """Dividend-yield panel from the cached CSV (separate from prices)."""
        from data.ensure_cache import ensure_cache

        dy = pd.read_csv(ensure_cache("carry_divyields.csv"), index_col=0, parse_dates=True).sort_index()
        return dy

    @staticmethod
    def _load_data():
        from data.ensure_cache import ensure_cache

        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
        dy = pd.read_csv(ensure_cache("carry_divyields.csv"), index_col=0, parse_dates=True).sort_index()
        return px, dy

    def run(self, S, n_jobs=1, log_progress=True):
        # FIX (2026-10-12, CRITICAL): run() unpacked `prices, yields = S`,
        # but the standard runner passes a price-only DataFrame -> ValueError.
        # Yields are now optional: pass a (prices, yields) tuple for the old
        # behavior, a price DataFrame (or None) to load yields from cache.
        if S is None:
            prices, yields = self._load_data()
        elif isinstance(S, tuple) and len(S) == 2:
            prices, yields = S
        else:
            prices = S
            yields = self._load_yields()
        return self.run_daily_direct(prices, yields)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices, yields = IntlValue._load_data()
    rows = []
    for mode in INTLVALUE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = IntlValue.from_registry(mode)
            res = algo.run((prices, yields))
            s = compute_stats(res.equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            # turnover: fraction of quarters with a changed allocation
            Bq = res.B[res.B.abs().sum(axis=1) > 1e-12]
            changed = (Bq.diff().abs().sum(axis=1) > 1e-9).sum()
            print(f"  quarters held: {len(Bq)}, allocation changes: {int(changed)}")
            # drawdown-anatomy episode stats: 2008 calendar year, 2013-2021
            eq = res.equity
            try:
                r2008 = eq.loc["2008-12-31"] / eq.loc["2007-12-31"] - 1
                r1319 = (eq.loc["2021-12-31"] / eq.loc["2012-12-31"]) ** (1 / 9) - 1
                print(f"  2008 return: {r2008:.2%}, 2013-2021 CAGR: {r1319:.2%}")
            except Exception:
                r2008 = r1319 = None
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    "ret_2008": r2008,
                    "CAGR_2013_2021": r1319,
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    # reference: SPY buy-and-hold over the same window
    spy = prices["SPY"].loc["2000-12-29":]
    s = compute_stats(spy.pct_change().add(1).fillna(1).cumprod())
    print(
        f"\nSPY B&H reference: CAGR {s['CAGR']:.2%} Sharpe {s['Sharpe']:.2f} "
        f"MaxDD {s['MaxDD']:.2%} ({s['Start']} -> {s['End']})"
    )
    out_path = os.path.join(DATA, "intlvalue_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
