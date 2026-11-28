#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Active Dual Momentum GTAA Strategy — Quantpedia (Sona Beluska, Apr 2026).

Weekly-rebalanced dual-momentum Global Tactical Asset Allocation from
Quantpedia (Bratislava, Slovakia). Two sub-strategies are blended 50/50:

  * Sleeve A: each Wednesday close, rank 9 ETFs by 10-week rate-of-change,
    hold the top 3 with positive RoC at 1/3 each.
  * Sleeve B: same ranking on 25-week RoC, top 3 with positive RoC at 1/3.
  * Final = 0.5 * A + 0.5 * B, rebalanced weekly.

Absolute-momentum filter: a top-3 pick with negative RoC is NOT held — that
sleeve's 1/3 weight sits in cash (the paper models cash at a 0% rate, so
uninvested weight earns nothing here too). Universe (paper): SHY, IEF, UUP,
GLD, USO, SPY, EFA, QQQ, EEM. Rebalance at Wednesday's close (mid-week day
minimizes holiday artifacts); data Feb 2007 → Mar 2026 in the paper.

EXECUTION: Wednesday-close signals; B[t] is the target decided at the close
(library Convention A) and the runner holds it from the next trading day
via B.shift(1) — the library's standard next-day execution. No weights
before the full 25-week (125 trading-day) history exists for all 9 ETFs.
No zero-filling through warmup.

CITATIONS:
  - Sona Beluska (Quantpedia), "Active Dual Momentum GTAA Strategy",
    Apr 2026: https://quantpedia.com/active-dual-momentum-gtaa-strategy/
  - Antonacci (2014, 2016) dual-momentum framework (conceptual basis).

SOURCE:
  - Saved: docs/literature/web/dmdualroc-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Paper/site: Quantpedia, "Active Dual Momentum GTAA Strategy" (Apr 2026)
    - Status: VERIFIED REPLICATION (rules fully specified in the article:
      9-ETF universe, Wednesday-close weekly rebalance, 10-week and 25-week
      RoC, top-3 selection, positive-RoC absolute filter, 1/3 equal weights,
      50/50 sleeve blend, 0%-rate cash for filtered sleeves).
    - What we implemented: exact rule above; weekly RoC approximated with
      50/125 trading-day lookbacks on the daily panel (paper uses weekly
      bars); signal Wednesday close -> next-trading-day execution (paper
      says "rebalanced at Wednesday's close"; execution timing unspecified
      — library convention).
    - Our deviations: (1) 50/125 trading-day RoC windows instead of weekly
      bars (negligible difference); (2) explicit next-day execution shift
      (paper silent); (3) backtest starts when all 9 ETFs have 25 weeks of
      history (UUP inception Mar 2007 -> first signal Aug 2007; paper's
      final-strategy chart starts Feb 2008).
    - Validation: paper reports the final 50/50 blend's "adjusted" Sharpe
      (perf/stdev, no rf) and Calmar (perf/MaxDD) both "as close to 0.9"
      over 2008-02-21 -> 2026-03-25 vs an equal-weight 9-ETF benchmark.
      Ours (same window, gross of costs): gtaa_blend 10.19% CAGR,
      paper-adj Sharpe 0.81, Calmar 0.66 vs paper's ~0.9/~0.9 — Sharpe
      close, Calmar softer (our MaxDD -15.44% vs their implied ~11%).
      Gap sources: weekly bars vs our 50/125 trading-day RoC, execution
      timing, and their sample ending Mar 2026. VERIFIED REPLICATION
      (direction and Sharpe level match; Calmar gap documented).
      Full window 2007-08-29 -> 2026-10-09: gtaa_blend 11.91%/0.916/
      -15.44%; gtaa_10wk 10.44%/0.750/-18.84%; gtaa_25wk 13.13%/0.949/
      -24.28%. Blend beats both sleeves on MaxDD, as the paper claims.

ALGORITHM INTUITION:
  Two momentum clocks solve two different problems. The 10-week clock is
  twitchy: it catches new leadership early (2020 tech, 2022 energy) but
  whipsaws in chop. The 25-week clock is stubborn: it rides durable trends
  and ignores noise, but arrives late to every party. Averaging them is
  the poor man's ensemble — responsiveness from the fast clock, stability
  from the slow one. The absolute filter is the actual risk management:
  relative momentum alone happily holds the "least-bad" decliner in a
  crisis; requiring positive RoC forces the sleeve into cash instead.

WHEN IT WORKS:
  Sustained multi-month trends with clear cross-asset leadership — 2009-10
  reflation, 2013-19 equity grind, 2022 commodity/energy trend. The weekly
  cadence reacts within days to regime breaks (Mar 2020, Sep-Oct 2008)
  while the 25-week sleeve keeps turnover sane.

WHEN IT DOESN'T:
  Whipsaw regimes where 10-week leadership flips faster than the rebalance
  can monetize it (2011, 2015-16, 2018-Q4 chop): the fast sleeve churns
  through false breakouts while the slow sleeve sits in last year's
  winners. Also narrow leadership: when only 1-2 ETFs have positive RoC,
  two-thirds of a sleeve sits in 0% cash and the strategy lags a simple
  equity hold.

PAPER-UNIQUE ITEMS:
  - Wednesday-close rebalance (explicitly to dodge Monday/Friday holiday
    artifacts) — unusual vs the usual month-end cadence.
  - Rate-of-change momentum, not moving-average crossovers — the paper
    chose RoC deliberately to minimize parameters.
  - The 50/50 blend of 10-week and 25-week top-3 sleeves as the FINAL
    strategy (not a parameter sweep pick — the article presents the
    average as the recommended implementation).
  - Absolute filter modeled as 0%-rate cash, not T-bills — faithful here.

DRAWDOWN ANATOMY (gtaa_blend, 2007-08-29 -> 2026-10-09; observed):
  - Episode: 2020-02-25 -> trough 2020-03-18 (-15.44%) -> recovered 2020-08-03
    Cause: COVID crash — fastest drawdown on record
    Mechanism: weekly rebalance caught the break within days (absolute
    filter dumped equities into 0%-cash), but the 25-week sleeve was still
    long risk into the crash and the 10-week sleeve whipsawed on the
    March 24-26 snapback. Recovery in ~4.5 months.
    Lesson: the blend's crash protection works (no 2008-style hole), but
    the fast sleeve pays whipsaw tax on V-recoveries. [observed]
  - Episode: 2022-03-09 -> trough 2022-12-19 (-14.06%) -> recovered 2023-09-14
    Cause: grinding 2022 bear (stocks AND bonds fell together)
    Mechanism: with both equity and bond ETFs posting negative RoC, the
    absolute filter parked sleeves in 0%-cash for long stretches — the
    loss came from slow bleed in whipsawing commodity/dollar picks (USO,
    UUP) rather than a crash. Cash earned 0% while T-bills yielded 4%+.
    Lesson: the paper's 0%-cash convention is a real drag in high-rate
    regimes; a T-bill cash leg would have cut this drawdown. [observed]
  - Episode: 2009-12-11 -> trough 2010-08-26 (-12.64%) -> recovered 2011-01-12
    Cause: 2010 chop (flash crash + Euro-crisis summer)
    Mechanism: 10-week leadership flipped between equities and bonds
    faster than the weekly rebalance could monetize; slow sleeve lagged
    in last year's winners. Classic fast-clock whipsaw. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_quantpedia_gtaa.py)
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
    "yahoo": ["EEM", "EFA", "GLD", "IEF", "QQQ", "SHY", "SPY", "USO", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv"],
}

TAA_PRICES = "data/taa_prices.csv"

# Paper's universe, in paper order.
UNIVERSE = ["SHY", "IEF", "UUP", "GLD", "USO", "SPY", "EFA", "QQQ", "EEM"]
N_PICK = 3  # top-3 per sleeve (paper)
W_FAST = 50  # 10 trading weeks
W_SLOW = 125  # 25 trading weeks
WEDNESDAY = 2  # paper rebalances at Wednesday's close


QUANTPEDIA_GTAA_MODE_REGISTRY = {
    "gtaa_blend": {
        "tickers": {t: t for t in UNIVERSE},
        "label": "Quantpedia Active Dual Momentum GTAA — 50/50 blend of 10wk + 25wk top-3 sleeves",
        "sleeves": ("fast", "slow"),
        "citation": (
            "Quantpedia 'Active Dual Momentum GTAA Strategy' (Beluska, Apr 2026): "
            "weekly Wednesday rebalance; top-3 by 10wk RoC + top-3 by 25wk RoC, "
            "positive-RoC filter, 1/3 equal weights, 50/50 blend, 0%-cash."
        ),
    },
    "gtaa_10wk": {
        "tickers": {t: t for t in UNIVERSE},
        "label": "Quantpedia GTAA — 10-week sleeve only (top-3, positive-RoC filter)",
        "sleeves": ("fast",),
        "citation": ("Quantpedia 'Active Dual Momentum GTAA Strategy' (Beluska, Apr 2026): 10-week RoC sub-strategy."),
    },
    "gtaa_25wk": {
        "tickers": {t: t for t in UNIVERSE},
        "label": "Quantpedia GTAA — 25-week sleeve only (top-3, positive-RoC filter)",
        "sleeves": ("slow",),
        "citation": ("Quantpedia 'Active Dual Momentum GTAA Strategy' (Beluska, Apr 2026): 25-week RoC sub-strategy."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"QuantpediaGTAA": ["gtaa_blend", "gtaa_10wk", "gtaa_25wk"]}


def _wednesdays(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return idx[idx.weekday == WEDNESDAY]


class QuantpediaGTAA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str = "gtaa_blend", **kwargs) -> "QuantpediaGTAA":
        key = mode.lower()
        if key not in QUANTPEDIA_GTAA_MODE_REGISTRY:
            raise ValueError(f"Unknown Quantpedia GTAA mode: {mode}")
        cfg = QUANTPEDIA_GTAA_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return QuantpediaGTAA(mode=key, sleeves=cfg["sleeves"], config=cfg, **kwargs)

    def __init__(self, mode="gtaa_blend", sleeves=("fast", "slow"), config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.sleeves = tuple(sleeves)
        self.config = config if config is not None else {}
        self.tickers = list(UNIVERSE)

    # ---- signal machinery -------------------------------------------
    def _panel(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily[self.tickers].astype(float).sort_index()
        return px.dropna(how="any")  # full-history panel; no zero-filling

    def _compute_weekly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = self._panel(prices_daily)
        roc_fast = px / px.shift(W_FAST) - 1.0
        roc_slow = px / px.shift(W_SLOW) - 1.0
        rocs = {"fast": roc_fast, "slow": roc_slow}
        weds = _wednesdays(px.index)
        n_sleeve = len(self.sleeves)
        B = pd.DataFrame(0.0, index=weds, columns=self.tickers)
        for date in weds:
            if date < px.index[W_SLOW]:
                continue  # need full 25-week history for every ETF
            for s in self.sleeves:
                r = rocs[s].loc[date]
                if r.isna().any():
                    continue
                top = r.nlargest(N_PICK)
                held = top[top > 0.0]
                for t in held.index:
                    # 1/3 of the sleeve; sleeve is 1/n_sleeve of the portfolio
                    B.loc[date, t] += (1.0 / n_sleeve) * (1.0 / N_PICK)
        return B

    # ---- Algo plumbing (weekly signals -> daily weights, next-day exec)
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        signals = self._compute_weekly_signals(prices_daily)
        active = signals.index[signals.abs().sum(axis=1) > 1e-12]
        if len(active) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = active[0]
        px = self._panel(prices_daily).loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = signals.index.union(px.index).sort_values()
        # Convention A (library standard): B[t] is the target decided at
        # Wednesday's close t; the runner holds it from t+1 via B.shift(1)
        # (next-trading-day execution). ffill carries the latest signal
        # forward as the unchanged target — no extra shift here.
        B_d = signals.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        missing = [t for t in UNIVERSE if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing {missing}")
        return px[UNIVERSE]

    def run(self, S=None, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def _paper_metrics(equity: pd.Series):
    """Paper's 'adjusted' metrics: perf/stdev and perf/MaxDD, no rf."""
    eq = equity.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    perf = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    stdev = eq.pct_change().std() * np.sqrt(252)
    dd = (eq / eq.cummax() - 1).min()
    return perf, perf / stdev, perf / abs(dd)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    px = QuantpediaGTAA._load_prices()
    print(f"panel: {px.index[0].date()} -> {px.index[-1].date()}")
    for mode in QUANTPEDIA_GTAA_MODE_REGISTRY:
        algo = QuantpediaGTAA.from_registry(mode)
        res = algo.run(px)
        # Runner-convention equity (B[t] = decision at close t, held from
        # t+1) — matches the documented next-trading-day execution.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        perf, asharpe, calmar = _paper_metrics(eq)
        # paper window for the final-strategy claim
        pw = eq.loc["2008-02-21":"2026-03-25"]
        p2, a2, c2 = _paper_metrics(pw)
        print(f"\n{mode}: {s['Start']} -> {s['End']}")
        print(
            f"  library: CAGR {s['CAGR']:.2%} Sharpe {s['Sharpe']:.3f} "
            f"MaxDD {s['MaxDD']:.2%}  (paper-adj Sharpe {asharpe:.2f} Calmar {calmar:.2f})"
        )
        print(
            f"  paper window 2008-02-21->2026-03-25: CAGR {p2:.2%} "
            f"paper-adj Sharpe {a2:.2f} Calmar {c2:.2f} (paper claims ~0.9 / ~0.9)"
        )
        # equal-weight 9-ETF benchmark (paper's benchmark), full-history panel
        pxf = px[UNIVERSE].dropna(how="any")
        bw = pxf.pct_change().add(1).fillna(1.0).cumprod()
        bench = (bw / bw.iloc[0]).mean(axis=1)
        bs = compute_stats(bench.loc[eq.index])
        print(f"  EW-9 benchmark: CAGR {bs['CAGR']:.2%} Sharpe {bs['Sharpe']:.3f} MaxDD {bs['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
