#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Capitalmind Chase — index trend-following (Deepak Shenoy / Capitalmind, India).

Capitalmind Chase is a Nifty-50 trend-following strategy with two components
(per Capitalmind's public write-ups and Podcast #31, "How trend following
can make buy and hold better"):

  * ACTIVE: long/short Nifty futures on a 10-day vs 60-day moving-average
    crossover — "If the 10 day average price is above the 60 day average
    price we go long, if it's the reverse we go short." (Sandeep Rao,
    Capitalmind Podcast #31)
  * PASSIVE: always long a Nifty ETF.
  * CONDITIONAL LEVERAGE: "we chose to keep the 2x leverage only when we
    know we have an edge, i.e. on the upside. The purpose of the short
    trade is to hedge" (Chase 2021 review).

Net exposure: 200% long when the 10d/60d signal is bullish (100% passive +
100% active long), 0% (fully hedged) when bearish (100% passive - 100%
active short). Whipsaws are the documented enemy ("Whacked by whipsaws in
Chase", Apr 2021): choppy markets produce consecutive small losses on the
active leg.

IMPLEMENTATION HERE: the original trades Nifty futures; this reconstruction
uses INDA (iShares MSCI India ETF, inception 2012-02-03) as the India proxy.
2x exposure is represented futures-style in the weights frame: w(INDA)=2.0,
w(BIL)=-1.0 (sums to 1.0; portfolio return = 2*r_INDA - r_BIL, i.e. the
standard synthetic-leverage formula with BIL as the financing rate).
Hedged state: 100% BIL.

EXECUTION: daily close signals, applied the next trading day (single
shift(1)). No weights before 60 trading days of INDA history. No
zero-filling through warmup.

CITATIONS:
  - Capitalmind Podcast #31, "How trend following can make buy and hold
    better" (10d/60d MA rule): https://www.capitalmind.in/podcasts/podcast-31-how-trend-following-can-make-buy-and-hold-better
  - "Capitalmind Chase in 2021: Euphoria to despair and back again"
    (conditional 2x leverage on upside only):
    https://premium.capitalmind.in/2022/01/capitalmind-chase-in-2021-euphoria-to-despair-and-back-again/
  - "Whacked by whipsaws in Chase | Putting March'21 in context":
    https://premium.capitalmind.in/2021/04/trendfollowing-whipsaws-cmchase/

SOURCE:
  - Source: Capitalmind (Deepak Shenoy et al., Mumbai, India), public
    blog/podcast descriptions of the Chase strategy, 2021-2023.
    - Status: LABELED RECONSTRUCTION. The signal rule (10d vs 60d SMA
      crossover), the passive+active structure, and the conditional-2x
      leverage are all public. What is NOT public: exact futures-roll
      mechanics, any volatility sizing, and the options overlay they later
      tested. Every mapping choice below (INDA proxy, futures-margin
      weight representation, BIL financing) is ours and documented.
    - What we implemented: daily 10/60 SMA crossover on INDA; bullish ->
      200% INDA (2.0/-1.0 vs BIL); bearish -> 100% BIL; next-day execution.
    - Our deviations: (1) INDA ETF instead of Nifty futures (no futures
      basis/roll; INDA tracks MSCI India 25/50, not Nifty 50 — close but
      not identical); (2) financing at BIL total return (paper-era Indian
      T-bill/futures implied financing differs); (3) no options overlay;
      (4) chase_1x mode is our unlevered variant, not theirs.
    - Validation: no long-run published CAGR exists to match (Capitalmind
      publishes period reviews, not a full backtest table). Directional
      checks on the INDA proxy (gross): 2021 ours +29.69% vs INDA +21.08%
      — outperformed the index, matching their 2021 review; in-year MaxDD
      -13.87% vs their reported ~-19% (same ballpark). 2023 ours +32.20%
      vs INDA +16.71% — outperformed, matching their Jul-2023 "up 9.2%
      with lower volatility than the Nifty" note. Full window 2012-04-30
      -> 2026-10-09: chase_2x 8.12%/0.294/-59.01%; chase_1x 5.81%/0.420/
      -34.93% vs INDA B&H (see main()). DIRECTIONALLY VERIFIED on the
      published period reviews; long-run risk far worse than their
      marketing suggests — documented in DRAWDOWN ANATOMY.
    - 2026-10-13 audit fix: removed the in-code .ffill().shift(1); B_d[t] now
      carries the signal decided at close t (Convention A) and the runner's
      B.shift(1) applies the one-day execution lag. Previously double-shifted
      (two-day stale signal). Quoted figures pre-date the fix; re-validate
      on the next full run.

ALGORITHM INTUITION:
  A fast/slow moving-average crossover is trend following in its purest
  form: the 10-day average is "where the market is now", the 60-day is
  "where it has been". When now > then, ride it — with leverage, because
  Capitalmind's edge claim is that uptrends pay and the real money is made
  by sizing them. When now < then, the short futures leg exactly cancels
  the passive ETF — you're hedged, not short: the strategy refuses to bet
  against India structurally, it just steps aside. The asymmetry (2x up,
  0x down) is the whole philosophy: "in the long run, it's the uptrends
  that make money."

WHEN IT WORKS:
  Sustained directional trends in Indian equities — 2020-21 post-COVID
  melt-up, 2023-24 grind. The 60-day slow leg keeps it in the trend for
  months while the 2x sizing compounds. Bear markets where the hedge
  cleanly zeroes exposure (Mar 2020: the crossover flipped before the
  worst of it).

WHEN IT DOESN'T:
  Sideways chop — Capitalmind's own word is "whipsaw": 10d/60d flips
  back and forth, each flip paying the full round-trip (their Mar 2021
  post documents consecutive active-leg losses in choppy periods).
  Whipsaw cost is doubled by the 2x sizing. Also sharp V-reversals: the
  60-day leg is slow to re-enter after hedging (Apr 2020 snapback left
  money on the table).

PAPER-UNIQUE ITEMS:
  - The passive+active decomposition (always-long ETF + long/short
    futures) rather than a simple long/cash trend filter — the short leg
    is a hedge, never a net short.
  - Conditional leverage: 2x ONLY on the upside; the downside is hedged
    to zero, never levered short. (Our chase_1x mode drops the leverage
    for comparison.)
  - 10/60-day MA pair — much faster than the classic 50/200; this is a
    trading-timescale trend system, re-evaluated daily.

DRAWDOWN ANATOMY (chase_2x, 2012-04-30 -> 2026-10-09; observed):
  - Episode: 2014-09-25 -> trough 2016-06-27 (-59.01%) -> recovered 2020-08-28
    Cause: grinding sideways market — the whipsaw regime Capitalmind
    itself documents ("Whacked by whipsaws", Apr 2021)
    Mechanism: 10d/60d flipped repeatedly through 2014-16; every flip
    paid a full round-trip at 2x sizing. Six years underwater — the
    strategy made no new high from Sep 2014 to Aug 2020. The 2x-upside
    leverage that juices trending years symmetrically amplifies chop.
    Lesson: conditional leverage without a volatility/chop filter is
    the strategy's existential risk; Capitalmind's live version must be
    doing something undisclosed here (vol sizing or discretionary
    overrides) because the published rule alone does not survive 2014-16
    at 2x. [observed]
  - Episode: 2021-11-26 -> trough 2022-12-23 (-40.67%) -> recovered 2024-06-14
    Cause: 2022 global bear + choppy Indian recovery
    Mechanism: hedge engaged late (60-day leg slow to flip), then
    whipsawed on the 2022-23 range before the 2023 trend finally paid.
    Lesson: the slow leg's lag cuts both ways — late to hedge, late to
    re-lever. [observed]
  - Episode: 2012-10-10 -> trough 2013-09-30 (-40.80%) -> recovered 2014-06-09
    Cause: 2013 taper-tantrum / EM selloff
    Mechanism: trend broke down faster than the 60-day average could
    follow; the hedge arrived after most of the damage. [observed]
  Note: chase_1x (unlevered) halves the pain: worst -34.93% (2014-20),
  Sharpe 0.420 vs 0.294 — most of the 2x mode's long-run return comes
  from leverage, not timing skill, on this proxy.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_capitalmind_chase.py)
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

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "INDA"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv"],
}

TAA_PRICES = "data/taa_prices.csv"

EQUITY = "INDA"  # India proxy (original: Nifty futures + Nifty ETF)
CASH = "BIL"  # financing / hedge leg
FAST = 10  # fast MA (paper)
SLOW = 60  # slow MA (paper)


CAPITALMIND_CHASE_MODE_REGISTRY = {
    "chase_2x": {
        "tickers": {"equity": EQUITY, "cash": CASH},
        "label": "Capitalmind Chase — 10/60d MA crossover, 2x long / hedged (faithful)",
        "leverage": 2.0,
        "citation": (
            "Capitalmind Podcast #31 (10d/60d MA long/short rule) + Chase 2021 "
            "review (2x leverage only on the upside; short leg is a hedge): "
            "bullish -> 200% INDA, bearish -> 100% BIL. INDA proxies Nifty."
        ),
    },
    "chase_1x": {
        "tickers": {"equity": EQUITY, "cash": CASH},
        "label": "Capitalmind Chase — 10/60d MA crossover, 1x long / cash (unlevered variant)",
        "leverage": 1.0,
        "citation": (
            "Our unlevered variant of Capitalmind Chase: bullish -> 100% INDA, "
            "bearish -> 100% BIL. Not theirs; for leverage-attribution."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CapitalmindChase": ["chase_2x", "chase_1x"]}


class CapitalmindChase(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str = "chase_2x", **kwargs) -> "CapitalmindChase":
        key = mode.lower()
        if key not in CAPITALMIND_CHASE_MODE_REGISTRY:
            raise ValueError(f"Unknown Capitalmind Chase mode: {mode}")
        cfg = CAPITALMIND_CHASE_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return CapitalmindChase(mode=key, leverage=cfg["leverage"], config=cfg, **kwargs)

    def __init__(self, mode="chase_2x", leverage=2.0, config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.leverage = float(leverage)
        self.config = config if config is not None else {}
        t = self.config.get("tickers", {"equity": EQUITY, "cash": CASH})
        self.equity_t = t["equity"]
        self.cash_t = t["cash"]

    # ---- signal machinery -------------------------------------------
    def _panel(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        cols = [self.equity_t, self.cash_t]
        px = prices_daily[cols].astype(float).sort_index()
        return px.dropna(how="any")  # full-history panel; no zero-filling

    def _compute_daily_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = self._panel(prices_daily)
        e = px[self.equity_t]
        ma_fast = e.rolling(FAST, min_periods=FAST).mean()
        ma_slow = e.rolling(SLOW, min_periods=SLOW).mean()
        bullish = (ma_fast > ma_slow).fillna(False)
        cols = [self.equity_t, self.cash_t]
        B = pd.DataFrame(0.0, index=px.index, columns=cols)
        k = self.leverage
        # Bullish: k x equity financed at cash (futures-margin representation).
        B.loc[bullish, self.equity_t] = k
        B.loc[bullish, self.cash_t] = 1.0 - k
        # Bearish: fully hedged -> cash.
        B.loc[~bullish, self.cash_t] = 1.0
        # No signal before the slow MA exists.
        B.loc[ma_slow.isna()] = 0.0
        return B

    # ---- Algo plumbing (daily signals -> next-day execution)
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        signals = self._compute_daily_signals(prices_daily)
        active = signals.index[signals.abs().sum(axis=1) > 1e-12]
        if len(active) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = active[0]
        px = self._panel(prices_daily).loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = signals.index.union(px.index).sort_values()
        cols = [self.equity_t, self.cash_t]
        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t
        # (signals use data through t); the runner's B.shift(1) applies the
        # one-day execution lag. The old .ffill().shift(1) here stacked with
        # the runner's shift into a two-day stale signal.
        B_d = signals.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=cols)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        need = [EQUITY, CASH]
        missing = [t for t in need if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing {missing}")
        return px[need]

    def run(self, S=None, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    px = CapitalmindChase._load_prices()
    inda_bh = px["INDA"] / px["INDA"].dropna().iloc[0]
    for mode in CAPITALMIND_CHASE_MODE_REGISTRY:
        algo = CapitalmindChase.from_registry(mode)
        res = algo.run(px)
        # Standalone main(): no runner shift applies — lag explicitly.
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        s = compute_stats(eq)
        print(f"\n{mode}: {s['Start']} -> {s['End']}")
        print(f"  CAGR {s['CAGR']:.2%} Sharpe {s['Sharpe']:.3f} MaxDD {s['MaxDD']:.2%}")
        # directional checks vs Capitalmind's published period reviews
        for yr, label in (
            (2021, "2021 (review: outperformed index, YE DD <5%)"),
            (2023, "2023 (review: YTD +9.2% thru Jul, lower vol than Nifty)"),
        ):
            sub = eq.loc[str(yr)]
            if len(sub) > 1:
                ret = sub.iloc[-1] / sub.iloc[0] - 1
                bh = inda_bh.loc[str(yr)].dropna()
                bh_ret = bh.iloc[-1] / bh.iloc[0] - 1
                dd = (sub / sub.cummax() - 1).min()
                print(f"  {label}: ours {ret:.2%} vs INDA B&H {bh_ret:.2%}, yr MaxDD {dd:.2%}")
        print(f"  weight-change days: {res.count_weight_change_days()}%")


if __name__ == "__main__":
    main()
