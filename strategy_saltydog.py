#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Saltydog Investor — tiered weekly momentum (Richard Webb, UK).

Saltydog Investor (saltydoginvestor.com, UK) runs demonstration portfolios
(Tugboat, Ocean Liner) on a public weekly methodology: Investment
Association sectors are grouped by historic volatility into proprietary
risk tiers — Safe Haven (money-market sectors), Slow Ahead (low-vol:
GBP High Yield, Mixed Investment 40-85%, GBP Strategic Bond), Steady as
She Goes (e.g. UK All Companies), Full Steam Ahead – Developed (e.g. North
America, Europe, UK smaller companies), Full Steam Ahead – Emerging
(e.g. India). Every week they publish 4-, 12- and 26-week sector returns.

The public decision rule (their Zendesk methodology note + newsletters):

  * "You look at the four-week performance of the sectors in the various
    groups... Are the returns from the sectors in the Steady As She Goes
    and Full Steam Ahead groups significantly better than those from the
    Slow Ahead group? If the answer is No, then you should simply stick
    with sectors in the Slow Ahead group."
  * "One of our investment strategies is to only invest in funds from the
    more volatile groups when they are giving higher returns" — than the
    Safe Haven money-market sectors, over four or twelve weeks; otherwise
    the portfolio sits in money-market funds.

IMPLEMENTATION HERE (labeled reconstruction): the IA-sector tier mapping
is proprietary, so tiers are proxied with US ETFs (mapping ours, documented
below). Weekly signal on Friday close; ladder:

  1. risky_best = best 4-week return among Steady (SPY), FSA-Dev (QQQ),
     FSA-EM (EEM). If risky_best > Slow Ahead (IEF) 4-week return -> hold
     that tier's ETF at 100%.
  2. Elif Slow Ahead 4-week return > Safe Haven (BIL) 4-week return ->
     hold IEF.
  3. Else -> hold BIL (Safe Haven).

"Significantly better" is not quantified publicly; we use strict >
(documented choice). Within a winning tier Saltydog buys the leading
funds; we hold the tier ETF.

EXECUTION: Friday-close signals; B[t] is the target decided at the close
(library Convention A) and the runner holds it from the next trading day
via B.shift(1). No weights before 60 trading days of history. No
zero-filling.

CITATIONS:
  - Saltydog Investor methodology note:
    https://saltydog.zendesk.com/hc/en-gb/articles/360008905437-The-two-indicators-for-moving-your-money-a-significant-trend-and-out-performance
  - DIY Investor interviews documenting the groups/weekly numbers:
    https://www.diyinvestor.net/more-is-usually-less-thoughts-of-saltydog-investor/
  - MoneyWeek, "The Tugboat portfolio: an update":
    https://moneyweek.com/256207/the-tugboat-portfolio-an-update-64430

SOURCE:
  - Source: Saltydog Investor (Richard Webb, UK), public methodology
    articles and weekly newsletters, 2024-2026.
    - Status: LABELED RECONSTRUCTION. The tier concept, the 4-week
      comparison rule, and the Safe-Haven fallback are all public. What
      is NOT public: the exact IA-sector-to-tier mapping, the
      "significantly better" threshold, position sizing/averaging-in, and
      fund selection within a tier. Every mapping choice below is ours.
    - What we implemented: 5-tier ETF ladder (BIL / IEF / SPY / QQQ /
      EEM), weekly Friday 4-week-return comparison per the rule above,
      100% in the winning tier.
    - Our deviations: (1) US-ETF tier proxies instead of IA sectors
      (their Steady ~= UK All Companies -> SPY; FSA-Dev ~= North America/
      Europe/smaller-cos -> QQQ as the high-beta developed proxy; FSA-EM
      ~= India/EM -> EEM; Slow Ahead ~= GBP HY/Strategic Bond/Mixed
      40-85% -> IEF); (2) strict > instead of an unspecified
      "significantly better" margin; (3) full-tier switches instead of
      their gradual averaging-in; (4) saltydog_4wk_12wk agreement mode is
      our robustness variant, not theirs.
    - Validation: Saltydog publishes portfolio levels, not a rules-based
      backtest table — no published number to match. Directional check:
      the rule must keep the portfolio in BIL/IEF through 2008 and 2020
      crashes and participate in 2009/2019-21 rallies; see main() output
      for episode behavior.

ALGORITHM INTUITION:
  Don't pay for risk you aren't being compensated for. The tiers are a
  risk ladder, and the 4-week return comparison is a compensation test:
  only climb to a riskier tier when its recent return actually beats the
  tier below. In calm markets the ladder usually says "Slow Ahead" (bonds
  beat cash, equities don't beat bonds by enough to justify the vol), so
  the portfolio idles in IEF; in real bull markets the risky tiers earn
  their keep and it climbs. It's momentum applied to the risk decision
  itself rather than to asset selection — the question isn't "what's
  hot", it's "is the heat worth it".

WHEN IT WORKS:
  Clean risk-on/risk-off regimes with multi-week persistence — 2008
  (ladder collapses to BIL within weeks), 2009-10 recovery (climbs back
  up as risky tiers beat Slow Ahead), 2022 (hides in BIL while both
  stocks and bonds fall). The weekly cadence reacts faster than monthly
  TAA to crash onsets.

WHEN IT DOESN'T:
  Whipsaw ladders: when the risky-vs-Slow-Ahead spread oscillates around
  zero (2011, 2015-16, 2018-Q4), the portfolio flips tiers weekly and
  pays the whipsaw on every flip. Also bond-bull regimes where IEF beats
  everything: the ladder parks in Slow Ahead for years and lags a simple
  equity hold (2012-19). The strict-> threshold (no "significance"
  margin) maximizes flip frequency — a margin would calm it but is not
  public.

PAPER-UNIQUE ITEMS:
  - Momentum on the RISK decision, not the asset decision: tiers are
    ordered by volatility and you only ascend when compensated.
  - The Safe-Haven money-market tier as an explicit, first-class rung —
    most TAA treats cash as a residual; here "hold cash" is a deliberate
    weekly decision driven by the same 4-week comparison.
  - Friday-close weekly cadence driven by a newsletter publishing
    schedule — the rare strategy whose rebalance day comes from media,
    not markets.
  - saltydog_4wk_12wk (our variant): 4-week and 12-week ladders must
    agree; disagreement resolves to the more defensive tier.

DRAWDOWN ANATOMY (2007-08-24 -> 2026-10-09; observed):
  - Episode (4wk): 2021-12-14 -> trough 2022-11-03 (-39.66%) -> recovered
    2026-10-09 (still the MaxDD; ~4 years underwater)
    Cause: 2022 bear — stocks AND bonds fell together
    Mechanism: the ladder never cleanly reached Safe Haven: on down weeks
    Slow Ahead (IEF) fell too, so risky tiers kept "beating" it on the
    4-week comparison and the portfolio stayed in QQQ/SPY deep into the
    decline. The compensation test fails when every rung is falling —
    relative outperformance ≠ absolute safety. Lesson: the ladder needs
    an absolute filter (or the 12wk confirmation) for correlated bears.
    [observed]
  - Episode (4wk): 2007-11-09 -> trough 2008-11-12 (-31.56%) -> recovered
    2011-08-18
    Cause: GFC — ladder descended too slowly
    Mechanism: weekly 4-week comparisons kept finding "compensated" risk
    in early 2008 (bear-market rallies reset the 4-week clock); the
    portfolio didn't reach BIL until mid-2008. Finished 2008 at -8.76%
    vs SPY -36.24% — the protection worked, just late. [observed]
  - Episode (4wk_12wk): 2022-01-07 -> trough 2022-12-23 (-35.24%) ->
    recovered 2026-10-09
    Cause: same 2022 correlated bear; the 12-week confirmation slowed the
    descent further (disagreements resolved defensively, but both ladders
    were long risk into January). [observed]
  - Bright spot (4wk_12wk): 2008 returned +14.04% (MaxDD -7.77%) — the
    12-week ladder never let the portfolio climb into risky tiers during
    2007-08, so it sat in BIL/IEF through the entire GFC. The confirmation
    variant is the better crash vehicle; the 4wk variant is the better
    rally participant. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_saltydog.py)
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
    "yahoo": ["BIL", "EEM", "IEF", "QQQ", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv"],
}

TAA_PRICES = "data/taa_prices.csv"

# Tier proxies (our mapping — see SOURCE deviations).
TIERS = [
    ("safe_haven", "BIL"),  # Safe Haven: money-market sectors
    ("slow_ahead", "IEF"),  # Slow Ahead: GBP HY / Mixed 40-85% / Strat Bond
    ("steady", "SPY"),  # Steady as She Goes: UK All Companies
    ("fsa_dev", "QQQ"),  # Full Steam Ahead Developed: N.America/Europe/smaller-cos
    ("fsa_em", "EEM"),  # Full Steam Ahead Emerging: India/EM
]
RISK_ORDER = ["safe_haven", "slow_ahead", "steady", "fsa_dev", "fsa_em"]
RISKY = ["steady", "fsa_dev", "fsa_em"]
W_4WK = 20
W_12WK = 60
FRIDAY = 4


SALTYDOG_MODE_REGISTRY = {
    "saltydog_4wk": {
        "tickers": {name: t for name, t in TIERS},
        "label": "Saltydog tiered momentum — 4-week risk-ladder, weekly Friday signals",
        "confirm": False,
        "citation": (
            "Saltydog Investor (UK) public methodology: weekly 4-week sector "
            "returns by risk tier; hold riskier tiers only when beating Slow "
            "Ahead; Slow Ahead only when beating Safe Haven; else money "
            "market. Tier ETFs are our proxies."
        ),
    },
    "saltydog_4wk_12wk": {
        "tickers": {name: t for name, t in TIERS},
        "label": "Saltydog tiered momentum — 4wk/12wk agreement, defensive tie-break",
        "confirm": True,
        "citation": (
            "Our robustness variant of Saltydog: 4-week and 12-week ladders "
            "must agree; disagreement resolves to the more defensive tier."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Saltydog": ["saltydog_4wk", "saltydog_4wk_12wk"]}


def _fridays(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return idx[idx.weekday == FRIDAY]


class Saltydog(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str = "saltydog_4wk", **kwargs) -> "Saltydog":
        key = mode.lower()
        if key not in SALTYDOG_MODE_REGISTRY:
            raise ValueError(f"Unknown Saltydog mode: {mode}")
        cfg = SALTYDOG_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return Saltydog(mode=key, confirm=cfg["confirm"], config=cfg, **kwargs)

    def __init__(self, mode="saltydog_4wk", confirm=False, config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.confirm = bool(confirm)
        self.config = config if config is not None else {}
        t = self.config.get("tickers") or {}
        self.tmap = dict(t) if t else dict(TIERS)
        self.tickers = [v for _, v in self.tmap.items()]

    # ---- signal machinery -------------------------------------------
    def _panel(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily[self.tickers].astype(float).sort_index()
        return px.dropna(how="any")  # full-history panel; no zero-filling

    def _ladder_pick(self, rets: pd.Series) -> str:
        """Saltydog tier rule on a vector of lookback returns (by tier)."""
        risky_best = max(RISKY, key=lambda k: rets[k])
        if rets[risky_best] > rets["slow_ahead"]:
            return risky_best
        if rets["slow_ahead"] > rets["safe_haven"]:
            return "slow_ahead"
        return "safe_haven"

    def _compute_weekly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = self._panel(prices_daily)
        by_tier = pd.DataFrame({name: px[t] for name, t in self.tmap.items()})
        r4 = by_tier / by_tier.shift(W_4WK) - 1.0
        r12 = by_tier / by_tier.shift(W_12WK) - 1.0
        fris = _fridays(px.index)
        B = pd.DataFrame(0.0, index=fris, columns=self.tickers)
        for date in fris:
            if date < px.index[W_12WK]:
                continue
            if r4.loc[date].isna().any():
                continue
            pick = self._ladder_pick(r4.loc[date])
            if self.confirm:
                if r12.loc[date].isna().any():
                    continue
                pick12 = self._ladder_pick(r12.loc[date])
                if pick12 != pick:
                    # defensive tie-break: lower rung on the risk ladder
                    pick = min(pick, pick12, key=RISK_ORDER.index)
            B.loc[date, self.tmap[pick]] = 1.0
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
        # Friday's close t; the runner holds it from t+1 via B.shift(1)
        # (next-trading-day execution). ffill carries the latest signal
        # forward as the unchanged target — no extra shift here.
        B_d = signals.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _load_prices(self) -> pd.DataFrame:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        need = list(self.tickers)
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

    px = Saltydog.from_registry(next(iter(SALTYDOG_MODE_REGISTRY)))._load_prices()
    for mode in SALTYDOG_MODE_REGISTRY:
        algo = Saltydog.from_registry(mode)
        res = algo.run(px)
        # Runner-convention equity (B[t] = decision at close t, held from
        # t+1) — matches the documented next-trading-day execution.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(f"\n{mode}: {s['Start']} -> {s['End']}")
        print(f"  CAGR {s['CAGR']:.2%} Sharpe {s['Sharpe']:.3f} MaxDD {s['MaxDD']:.2%}")
        # episode behavior: 2008 crash, 2020 crash, 2009/2019 rallies
        for label, a, b in (
            ("2008", "2008-01-01", "2008-12-31"),
            ("2020", "2020-01-01", "2020-12-31"),
            ("2009", "2009-01-01", "2009-12-31"),
            ("2019-21", "2019-01-01", "2021-12-31"),
        ):
            sub = eq.loc[a:b]
            if len(sub) > 1:
                ret = sub.iloc[-1] / sub.iloc[0] - 1
                dd = (sub / sub.cummax() - 1).min()
                spy = px["SPY"].loc[a:b].dropna()
                spy_ret = spy.iloc[-1] / spy.iloc[0] - 1
                print(f"  {label}: ours {ret:.2%} (MaxDD {dd:.2%}) vs SPY {spy_ret:.2%}")
        # current positioning
        last_w = res.B.iloc[-1]
        held = last_w[last_w > 1e-9]
        print(f"  current: {dict(held.round(3))}")
        print(f"  weight-change days: {res.count_weight_change_days()}%")


if __name__ == "__main__":
    main()
