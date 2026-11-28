#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Systematic Tactical Allocation in Emerging Markets vs. U.S. — Quantpedia (2026).

Momentum-based tactical allocation on the EM-vs-US equity spread, from
Quantpedia's 2026 research ("Systematic Tactical Allocation in Emerging
Markets vs. U.S.: A Momentum-Based Approach"; data Feb 1997 -> Feb 2026,
MSCI EM index vs SPY). Hypothesis: the EM-USA relative-performance spread
shows persistent intermediate-term trends (capital-flow / macro-diffusion
regimes) that time-series momentum can capture.

RULES (paper):
  * Monthly signals. Spread S_t = total-return difference EM - US over the
    lookback window.
  * ROC variant: signal = ROC_n(spread) = (EEM_t/EEM_{t-n}-1) - (SPY_t/SPY_{t-n}-1).
    Long the spread (+100% EM / -100% US, dollar-neutral) when > 0, short when < 0.
    Lookbacks tested: 1, 2, 3, 6, 9, 12, 24 months.
  * SMA variant: spread LEVEL (cumulative EM-minus-US return) vs its own
    n-month simple moving average; long when level > SMA, short when below.
    Lookbacks tested: 2, 3, 4, 5, 6, 9, 12, 24 months.
  * Composite: average ACROSS lookback windows, EXCLUDING the longest (24m),
    to reduce parameter sensitivity.
  * Configurations: long spread, short spread, long-short spread.

EXECUTION: month-end-close signals, applied the next trading day
(weights shifted by 1 on the daily panel). No weights before the
lookback history exists. No zero-filling through warmup.

CITATIONS:
  - Quantpedia, "Systematic Tactical Allocation in Emerging Markets vs.
    U.S.: A Momentum-Based Approach" (2026):
    https://quantpedia.com/systematic-tactical-allocation-in-emerging-markets-vs-u-s-a-momentum-based-approach/
  - Builds on their earlier EAFE-USA spread work (SSRN).

SOURCE:
  - Paper/site: Quantpedia research article, 2026.
    - Status: VERIFIED REPLICATION (rules fully specified in the article:
      monthly, EM vs SPY spread, ROC/SMA variants with exact lookback sets,
      long/short/long-short configs, composite = average across windows
      excluding 24m).
    - What we implemented: exact rule above, with EEM as the EM proxy
      (paper uses the MSCI EM index, Feb 1997 -> Feb 2026). Spread level
      for the SMA variant = cumulative monthly (R_EEM - R_SPY), rebased to
      0 at start (the article defines S_t as the return-difference spread;
      its SMA is computed on that spread series). Composite averages the
      per-lookback spread returns over ACTIVE legs only (a leg contributes
      once its own lookback history exists), so the early composite is not
      diluted by not-yet-started clocks.
    - Our deviations: (1) EEM ETF (inception Apr 2003) instead of the MSCI
      EM index -> backtest starts when the 12m composite history exists
      (Apr 2004), not Feb 1997; (2) explicit next-trading-day execution
      shift (paper silent on execution); (3) composite divides by active
      legs (paper says "averaging across multiple lookback windows"
      without pinning down warmup handling).
    - Validation: paper (1997-02 -> 2026-02, MSCI EM index):
      SMA long-short composite: 7.13% CAR / 0.564 Sharpe / -20.31% MaxDD.
      ROC long-short composite: 5.69% CAR / 0.497 Sharpe / -19.73% MaxDD.
      Best single lookbacks: SMA(6) long-short 7.84% / 0.523 / -23.86%;
      ROC(12) long-short 6.44% / 0.438 / -44.13%.
      Ours (2004-04 -> 2026-10-12, EEM ETF, gross of costs, next-day
      execution): sma_ls_comp 4.23% CAGR / 0.298 Sharpe / -28.66% MaxDD;
      roc_ls_comp 3.83% / 0.299 / -34.01%; sma6_ls 3.36% / 0.205 / -32.09%;
      roc12_ls 5.13% / 0.312 / -54.05%. Direction matches the paper (all
      long-short spreads positive; composites beat singles on MaxDD), but
      levels are softer.

ALGORITHM INTUITION:
  EM and US equities take turns leading for years at a time — the 2003-07
  EM supercycle, the 2013-21 US mega-cap dominance. These leadership
  regimes persist because capital flows are sticky: index inclusion,
  fund mandates, and macro narratives diffuse slowly. The spread's own
  momentum is the regime detector: when EM has been beating the US for
  the last 6-12 months, the flow regime is usually still in force. The
  composite across lookbacks is humility about which clock is right —
  1-month ROC catches turns fast but whipsaws; 12-month is stable but
  late; averaging them buys robustness at the cost of sharpness. The
  long-short construction is the honest version of the bet (it profits
  from US outperformance too, which is most of the sample); the long-only
  rotation mode is the practical ETF adaptation.

WHEN IT WORKS:
  Sustained leadership regimes with clear direction — 2003-07 EM
  supercycle (long spread prints), 2013-21 US dominance (short spread
  prints). The SMA variant's smoothing helps in grinding trends; the
  composite's diversification shows up when leadership hands off between
  clocks (e.g., 2008-09, 2020).

WHEN IT DOESN'T:
  Leadership whipsaws where the spread mean-reverts faster than the
  lookbacks adapt (2011 Euro-crisis chop, 2015-16 EM scare, 2018): the
  strategy flips sides into each reversal and pays both ways. The ROC
  variant is the twitchier loser here; slow clocks lag turns by a year.
  Also structural: the full 1997-2026 sample is dominated by US
  outperformance, so the long-spread leg is a persistent drag — the
  paper's "short" config beats "long" at every lookback, and our
  EEM-starting-2003 window inherits the same headwind.

PAPER-UNIQUE ITEMS:
  - The tradable object is the SPREAD (EM minus US), not either market —
    a dollar-neutral relative bet, unusual vs the library's usual
    absolute-momentum "in or out" TAA.
  - Composite = average across lookback windows EXCLUDING the longest,
    presented as the flagship (not a parameter-sweep winner).
  - Explicit three-way config split (long / short / long-short) with
    full tables, making the US-dominance asymmetry visible instead of
    hiding it.

DRAWDOWN ANATOMY (sma_ls_comp, 2004-04 -> 2026-10; observed):
  - Episode: 2008-10-24 -> trough 2008-12-19 (-28.7%) -> recovered 2013-06-11
    (4.6 years underwater)
    Cause: GFC — EM collapsed far harder than the US.
    Mechanism: pre-crisis the spread trend was strongly pro-EM (2003-07
    supercycle, avg sign +1.00 at Oct-2007), so every lookback was long the
    spread into the crash — the classic momentum-crash: the regime flipped
    faster than any 2-12m clock, and the 2009 EM snapback came while legs
    were still short. [observed]
  - Episode: 2016-01-15 -> trough 2018-04-25 (-27.1%) -> recovered 2021-12-29
    Cause: leadership chop — 2015-16 EM scare, then US mega-cap dominance.
    Mechanism: the spread mean-reverted faster than the lookbacks adapted;
    the composite flipped sides into each reversal and paid both ways.
    [observed]
  - Episode: 2021-12-29 -> trough 2023-03-01 (-19.4%) -> recovered 2026-10-12
    Cause: 2022 grinding bear on dollar strength.
    Mechanism: slow bleed rather than a crash — the spread drifted against
    long-spread months while short-spread months only partly offset.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_emus_spread.py)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific validation: this file's main() output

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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EEM", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv"],
}

TAA_PRICES = "data/taa_prices.csv"

EM_TICKER = "EEM"  # paper: MSCI EM index (starts Feb 1997); EEM ETF starts Apr 2003
US_TICKER = "SPY"

ROC_LOOKBACKS = [1, 2, 3, 6, 9, 12, 24]  # paper's ROC set
SMA_LOOKBACKS = [2, 3, 4, 5, 6, 9, 12, 24]  # paper's SMA set
COMPOSITE_EXCLUDE = 24  # paper excludes the longest


EMUS_SPREAD_MODE_REGISTRY = {
    "sma_ls_comp": {
        "tickers": {"em": EM_TICKER, "us": US_TICKER},
        "label": "Quantpedia EM-vs-US spread — SMA long-short composite (excl 24m)",
        "variant": "sma",
        "config": "longshort",
        "composite": True,
        "citation": (
            "Quantpedia 'Systematic Tactical Allocation in EM vs US' (2026): "
            "spread level vs n-month SMA, long-short, composite avg across "
            "2/3/4/5/6/9/12m. Paper: 7.13% CAR / 0.564 Sharpe / -20.31% MaxDD."
        ),
    },
    "roc_ls_comp": {
        "tickers": {"em": EM_TICKER, "us": US_TICKER},
        "label": "Quantpedia EM-vs-US spread — ROC long-short composite (excl 24m)",
        "variant": "roc",
        "config": "longshort",
        "composite": True,
        "citation": (
            "Quantpedia 'Systematic Tactical Allocation in EM vs US' (2026): "
            "ROC_n(EM)-ROC_n(US) sign, long-short, composite avg across "
            "1/2/3/6/9/12m. Paper: 5.69% CAR / 0.497 Sharpe / -19.73% MaxDD."
        ),
    },
    "sma6_ls": {
        "tickers": {"em": EM_TICKER, "us": US_TICKER},
        "label": "Quantpedia EM-vs-US spread — SMA(6) long-short (paper's best single lookback)",
        "variant": "sma",
        "config": "longshort",
        "composite": False,
        "lookback": 6,
        "citation": (
            "Quantpedia 'Systematic Tactical Allocation in EM vs US' (2026): "
            "SMA(6) long-short. Paper: 7.84% CAR / 0.523 Sharpe / -23.86% MaxDD."
        ),
    },
    "roc12_ls": {
        "tickers": {"em": EM_TICKER, "us": US_TICKER},
        "label": "Quantpedia EM-vs-US spread — ROC(12) long-short (paper's best single ROC)",
        "variant": "roc",
        "config": "longshort",
        "composite": False,
        "lookback": 12,
        "citation": (
            "Quantpedia 'Systematic Tactical Allocation in EM vs US' (2026): "
            "ROC(12) long-short. Paper: 6.44% CAR / 0.438 Sharpe / -44.13% MaxDD."
        ),
    },
    "roc_comp_rotate": {
        "tickers": {"em": EM_TICKER, "us": US_TICKER},
        "label": "EM-vs-US spread — practical long-only rotation (LIBRARY ADAPTATION, not the paper)",
        "variant": "roc",
        "config": "rotate",
        "composite": True,
        "citation": (
            "Library adaptation of Quantpedia 'Systematic Tactical Allocation "
            "in EM vs US' (2026): composite ROC sign -> 100% EEM if positive "
            "else 100% SPY. The paper's configs are spread long/short/long-short "
            "(dollar-neutral); this mode is the long-only ETF rotation."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EMUSSpread": ["sma_ls_comp", "roc_ls_comp", "sma6_ls", "roc12_ls", "roc_comp_rotate"]}


class EMUSSpread(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str = "sma_ls_comp", **kwargs) -> "EMUSSpread":
        key = mode.lower()
        if key not in EMUS_SPREAD_MODE_REGISTRY:
            raise ValueError(f"Unknown EM-US spread mode: {mode}")
        cfg = EMUS_SPREAD_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return EMUSSpread(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="sma_ls_comp", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        self.variant = self.config.get("variant", "sma")
        self.cfg_kind = self.config.get("config", "longshort")
        self.composite = bool(self.config.get("composite", True))
        self.lookback = self.config.get("lookback")
        t = self.config.get("tickers") or {}
        self.em = t.get("em", EM_TICKER)
        self.us = t.get("us", US_TICKER)
        self.tickers = [self.em, self.us]

    # ---- signal machinery (monthly) ---------------------------------
    def _monthly(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily[self.tickers].astype(float).sort_index()
        px = px.dropna(how="any")  # full-history panel; no zero-filling
        # Last TRADING day of each month (resample('ME') drops weekend month-ends)
        _v = px[px.notna().any(axis=1)]
        return _v.loc[_v.groupby(_v.index.to_period("M")).tail(1).index]

    def _leg_signs(self, m: pd.DataFrame) -> dict:
        """Per-lookback position signs in {-1, 0, 1}; NaN where inactive."""
        if self.variant == "roc":
            lbs = [self.lookback] if not self.composite else [n for n in ROC_LOOKBACKS if n != COMPOSITE_EXCLUDE]
            return {
                n: np.sign((m[self.em] / m[self.em].shift(n) - 1.0) - (m[self.us] / m[self.us].shift(n) - 1.0))
                for n in lbs
            }
        lbs = [self.lookback] if not self.composite else [n for n in SMA_LOOKBACKS if n != COMPOSITE_EXCLUDE]
        spread_level = (m[self.em].pct_change() - m[self.us].pct_change()).cumsum()
        return {n: np.sign(spread_level - spread_level.rolling(n).mean()) for n in lbs}

    def _monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        m = self._monthly(prices_daily)
        signs = self._leg_signs(m)
        active = sum(s.notna().astype(float) for s in signs.values())
        avg = sum(s.fillna(0.0) for s in signs.values()) / active.replace(0.0, np.nan)
        w = pd.DataFrame(0.0, index=m.index, columns=self.tickers)
        live = active > 0
        if self.cfg_kind == "longshort":
            # dollar-neutral spread: +avg on EM, -avg on US
            w.loc[live, self.em] = avg[live]
            w.loc[live, self.us] = -avg[live]
        elif self.cfg_kind == "rotate":
            in_em = (avg > 0) & live
            in_us = (avg <= 0) & live
            w.loc[in_em, self.em] = 1.0
            w.loc[in_us, self.us] = 1.0
        else:
            raise ValueError(f"Unknown config {self.cfg_kind}")
        return w

    # ---- Algo plumbing (monthly signals -> daily weights, next-day exec)
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        w = self._monthly_weights(prices_daily)
        px = prices_daily[self.tickers].astype(float).sort_index()
        px = px.dropna(how="any")
        sig = w.index[w.index.isin(px.index)]
        live = w.loc[sig].abs().sum(axis=1) > 1e-12
        if live.sum() == 0:
            raise ValueError("No valid signals — insufficient history")
        start = live.index[live][0]
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A (2026-10-15 #142 fix): B[t] = weights DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = w.reindex(px.index, method="ffill").fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _load_prices(self) -> pd.DataFrame:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        missing = [t for t in (self.em, self.us) if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing {missing}")
        return px[[self.em, self.us]]

    def run(self, S=None, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    px = EMUSSpread.from_registry(next(iter(EMUS_SPREAD_MODE_REGISTRY)))._load_prices()
    print(f"panel: {px.index[0].date()} -> {px.index[-1].date()}")
    for mode in EMUS_SPREAD_MODE_REGISTRY:
        algo = EMUSSpread.from_registry(mode)
        res = algo.run(px)
        eq = res.equity.dropna()
        s = compute_stats(eq)
        print(f"\n{mode}: {s['Start']} -> {s['End']}")
        print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}")
        # paper (1997-2026, MSCI EM): sma_ls_comp 7.13%/0.564/-20.31%;
        # roc_ls_comp 5.69%/0.497/-19.73%; sma6_ls 7.84%/0.523/-23.86%;
        # roc12_ls 6.44%/0.438/-44.13%


if __name__ == "__main__":
    main()
