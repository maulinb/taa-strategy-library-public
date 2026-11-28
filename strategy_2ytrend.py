#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2-Year Note FOMC trend (TU1 front-end momentum around Fed policy cycles).

SOURCE:
  - Saved: docs/literature/web/2ytrend-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Practitioner blog: Cyril Dujava, Quantpedia, "2-Year Notes Momentum:
    Extracting Term Structure Anomalies from FOMC Cycles" (2026; sample
    July 1990 - January 2026). Full text read at build time (2026-10-13).
    Thesis: the FOMC moves in long persistent hiking/easing cycles, so
    the front end of the Treasury curve carries exploitable directional
    drift; simple price trend filters on 2-year note futures capture it
    without forecasting the policy cycle.
  - Replication status: RULES VERIFIED from the full article text.
    Instrument: CME 2-Year Treasury Note futures (TU1), continuous
    series via first-of-month roll with backward-ratio adjustment,
    end-of-month (EOM) sampling, execution at closing prices. Signals:
    ROC with lookbacks {1,2,3,6,9,12,24} months (long when cumulative
    window return positive, short when negative); SMA with w in
    {2,3,4,5,6,9,12,24} months (long when price above trailing MA,
    short when below). Each reported as long-only / short-only /
    long-short. Performance annualized, Sharpe at 0% risk-free rate.
  - Reported results (paraphrased): passive long-only benchmark ~0.42%
    CAGR, Sharpe ~0.5, worst drawdown ~5% (2021-2023). Long-short ROC at
    9/12 months ends ~1.27 by 2025 with Sharpe slightly above the
    long-only versions. Long-short SMA at 12/24 months also ends ~1.27
    with Calmar ratios materially above both the benchmark and the
    long-only variants. Short-only variants lose money in most windows
    (secular yield decline = upward futures drift).
  - What we implemented: the article's headline long-short ROC-12M
    rule as the single "full rule" mode -- at each month-end, hold +1
    when the trailing 12-month cumulative return is positive, -1 when
    negative; positions held for the next month.
  - Our deviations: (1) Instrument is the SHY ETF (1-3Y Treasury,
    2002-07-30 ->) as the futures proxy, NOT TU1 futures -- so our
    sample starts 2002 not 1990, uses ETF total returns (includes the
    roll yield mechanically), and has NO embedded futures leverage; the
    post is explicit that leverage is what makes front-end trend
    economically meaningful, so our unlevered figures understate the
    post's return scale. (2) Single 12M ROC long-short mode instead of
    the post's full lookback x implementation battery. (3) The post
    evaluates signals on a backward-ratio-adjusted continuous futures
    series; SHY needs no roll adjustment (ETF handles it).
  - On "cycle-aware": the post has NO FOMC-calendar input -- no meeting
    dates enter the rule. "Cycle-aware" is the mechanism story (trend
    filters adapt to hiking/easing regimes); the rule itself is pure
    price momentum. We implement exactly that and do not invent a
    meeting-date filter.
  - Validation: compare against the post's long-short ROC-12M
    qualitative claims (profitable, terminal wealth above the passive
    benchmark's ~1.16 by 2025, Sharpe above the long-only version) on
    our shorter SHY sample; see data/twoytrend_validation.csv.
    MEASURED (2026-10-13, SHY proxy, 2003-07-31->2026-10-13): +1.94%
    CAGR / 1.51 Sharpe / -3.58% MaxDD -- directionally consistent with
    the article (profitable long-short front-end trend, well above the
    ~0.42% passive benchmark); return scale is unlevered (article used
    futures leverage) and the sample excludes 1990-2002.

ALGORITHM INTUITION:
  The Fed changes rates the way a supertanker turns: multi-year hiking
  or easing campaigns with almost no quick reversals. That policy
  inertia prints directly onto 2-year yields as slow directional drift
  lasting years. A 12-month trend filter on front-end prices is a
  regime detector in disguise: it stays long through easing campaigns
  (yields falling, prices rising) and flips short when a hiking cycle
  takes hold, without ever needing to forecast a single FOMC decision.

WHEN IT WORKS:
  Clean, persistent policy cycles -- the 2002-2003 easing, the
  2004-2006 hiking campaign, the 2022-2023 hiking shock (short side
  pays), the post-2023 easing turn. Works when the Fed's direction is
  unambiguous for a year-plus so the 12M filter stays aligned.
  [mechanism from the article; episodes from our SHY sample]

WHEN IT DOESN'T:
  Policy pivots and pause-and-assess interludes: the filter flips late
  at cycle turns (e.g. late-2018 Powell pivot, 2019 insurance cuts) and
  whipsaws when the Fed holds rates flat for long stretches with
  two-way repricing. The article's own falsification test: short-only
  rules bleed through the secular 1995-2022 yield decline -- the drift
  is asymmetric, and a long-short rule pays a persistent premium to be
  short during easing-dominated decades.
  [article results + mechanism]

PAPER-UNIQUE ITEMS:
  - Only the 2-year point of the curve: the article argues 10Y/30Y
    futures are contaminated by inflation expectations and term premia;
    the front end is where FOMC control is most direct. Do not
    "improve" this by swapping in IEF/TLT.
  - Backward-ratio-adjusted continuous futures in the article; SHY ETF
    proxy here -- different return scale (no futures leverage), same
    sign logic. Documented as the main deviation.
  - EOM sampling is the article's stated convention (mitigates
    microstructure noise); we keep month-end signals, next-trading-day
    execution (Convention A).
  - Sharpe uses a 0% risk-free rate in the article; our compute_stats
    uses the library default -- compare Sharpe levels with care.
  - Mode is long-short ONLY (the "full rule"): long when 12M ROC > 0,
    short when < 0, never flat, never cash. The long-only and
    short-only variants are article context, not implemented modes.

DRAWDOWN ANATOMY:
  - Episode: 2021-2023 hiking shock -- the article's passive benchmark
    falls ~5% peak-to-trough (1.22 -> 1.16); the long-short rule is
    SHORT through this episode by construction (12M ROC negative), so
    it harvests rather than suffers the drawdown. This is the rule's
    best advertisement: the worst episode for buy-and-hold front-end
    duration is a profit episode for the trend rule.
    [from the article]
  - Episode: cycle-turn whipsaw (observed in our SHY sample: worst
    drawdown peak 2022-10-20 -> trough 2023-03-24, -3.58%).
    Cause: abrupt policy pivot (hiking -> pause -> cuts) compresses
    into months; the 12M filter holds the old direction through the
    turn, then flips after the move is mostly done.
    Mechanism: trend filters are lagging by construction; the cost of
    the lag is paid exactly at FOMC turning points.
    Lesson: the rule monetizes persistence, not turning points -- size
    it for the regime, not the pivot.
    [observed in our sample]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this build;
    add a row via the maintainer's process)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: data/twoytrend_validation.csv (written by __main__)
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
    "yahoo": ["SHY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "twoytrend_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# 2Y-NOTE FOMC TREND MODE REGISTRY
# ============================================================
TWOYTREND_MODE_REGISTRY = {
    "2ytrend": {
        "label": "2Y-note FOMC trend: long-short 12M ROC (SHY proxy for TU1)",
        "tickers": {
            "note": "SHY",  # 1-3Y Treasury ETF as the TU1 futures proxy
        },
        "variant": "roc",
        "implementation": "long-short",
        "lookback_months": 12,
        "citation": (
            "Dujava, Quantpedia (2026), '2-Year Notes Momentum: Extracting "
            "Term Structure Anomalies from FOMC Cycles' -- long-short "
            "ROC-12M on front-end Treasury futures, EOM signals."
        ),
    },
}

MODE_REGISTRY = TWOYTREND_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TwoYTrend": ["2ytrend"]}


class TwoYTrend(Algo):
    """Long/short 12-month ROC trend on front-end Treasuries (SHY proxy).

    Signal +1 (long SHY) when the trailing 12-month cumulative return is
    positive, -1 (short SHY) when negative. Always invested, never flat
    -- the article's long-short implementation. Futures leverage from
    the article is NOT replicated (1x ETF proxy); see module docstring.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TwoYTrend":
        key = mode.lower()
        if key not in TWOYTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown 2Y-trend mode: {mode}")
        cfg = TWOYTREND_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TwoYTrend(
            tickers=tickers,
            mode=key,
            lookback_months=kwargs.pop("lookback_months", cfg.get("lookback_months", 12)),
            **kwargs,
        )

    def __init__(self, tickers, mode="2ytrend", lookback_months=12, **kwargs):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.lookback_months = int(lookback_months)
        self.note = self.tickers["note"]
        self.universe = [self.note]
        self.investable = sorted(set(self.universe))

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        # Month-end closes (article: end-of-month sampling).
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).ffill()
        W = self.lookback_months

        cols = self.investable
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)

        # 12M rate of change; long when positive, short when negative
        # (article's long-short ROC rule). Needs W+1 month-end prices.
        roc = prices_m[self.note] / prices_m[self.note].shift(W) - 1.0
        for i, date in enumerate(prices_m.index):
            if i < W or pd.isna(roc.iloc[i]):
                continue  # warmup: not enough history
            B.loc[date, self.note] = 1.0 if roc.iloc[i] > 0 else -1.0
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        first_sig = monthly_weights.index[monthly_weights.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals -- insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    cfg = TWOYTREND_MODE_REGISTRY["2ytrend"]
    universe = list(cfg["tickers"].values())
    print("Loading TAA prices for", universe, flush=True)
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    prices = px[universe]

    rows = []
    for mode in TWOYTREND_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = TwoYTrend.from_registry(mode)
            res = algo.run(prices)
            # Convention A: B_d[t] holds the month-end-t decision; the
            # 1-day execution lag is applied here via shift(1), exactly
            # as the library runner does.
            port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            equity = (1 + port).cumprod()
            s = compute_stats(equity)
            roll_max = equity.cummax()
            dd = equity / roll_max - 1.0
            trough = dd.idxmin()
            peak = equity.loc[:trough].idxmax()
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            print(f"  worst DD: peak {peak.date()} -> trough {trough.date()} ({dd.min():.2%})")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    "dd_peak": str(peak.date()),
                    "dd_trough": str(trough.date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    print(
        "\nArticle reference (TU1 futures, 1990-2026): passive long-only "
        "benchmark ~0.42% CAGR / ~0.5 Sharpe / ~-5% MaxDD; long-short "
        "ROC-12M terminal wealth ~1.27 by 2025, Sharpe above long-only."
    )
    out_path = os.path.join(DATA, "twoytrend_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
