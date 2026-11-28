#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Practitioner synthesis. Predictive power of the yield curve
    for equity returns is documented in Bauer & Mertens (2018), FRBSF Economic
    Letter 2018-07 ("Information in the Yield Curve about Future Recessions"),
    and Nyberg (2012), "Risk-Return Tradeoff in U.S. Stock Returns over the
    Business Cycle" (J. Financial & Quantitative Analysis 47(1)).
  - URL: https://www.frbsf.org/research-and-insights/publications/economic-letter/2018/03/information-in-the-yield-curve-about-future-recessions
  - Status: practitioner synthesis (no single paper owns this rule; the
    defensive-trigger thresholds are our specification, not a replication).
  - What we implemented: month-end 10Y-2Y Treasury spread timing on SPY —
    defensive (BIL or IEF) when the curve is inverted OR flat-and-falling;
    a gradual mode scales equity 100%->0% as the spread goes 1%->0%.
  - Our deviations: threshold choice (0% inversion, 0.5% falling trigger,
    1%->0% gradual ramp) is a practitioner-standard parameterization, not a
    published rule.
  - Validation: binary_bil: Ours 8.76%/0.55/-55.19% (2007-06-01->2026-10-11);
    binary_ief: Ours 7.96%/0.50/-55.19% (2002-08-01->2026-10-11);
    gradual: Ours 8.34%/0.61/-53.78% (2007-06-01->2026-10-11). Crisis years:
    2008: -36.2% (all modes, in equities); 2020: +14.8%/+17.3%/+18.8%;
    2022: -14.4% (bil) / -26.3% (ief) / -5.4% (gradual). SPY buy-and-hold
    2007-> : 9.79%/0.61/-55.19%. Verdict: mixed — timing helps 2022 but the
    10Y-2Y signal failed the GFC (see DRAWDOWN ANATOMY).

ALGORITHM INTUITION:
  Bets that the Treasury term spread is the market's real-time recession
  forecast: an inverted (or flat-and-falling) 10Y-2Y curve means bond
  investors expect the Fed to cut rates — i.e., they expect a downturn.
  Rather than timing on price momentum, this times on the economy's
  forward-looking discount: when the curve says "recession ahead", step
  out of equities into T-bills or intermediate Treasuries; when it is
  comfortably upward-sloping, stay in equities. The gradual mode bets the
  relationship is continuous, not binary — a 20bp spread is riskier than
  a 150bp spread.

WHEN IT WORKS:
  Bear markets preceded by a sustained inversion with no early re-steepening:
  2022 (defensive from Feb 2022; binary_bil -14.4% vs SPY -18.1%; gradual
  -5.4%). Works when the Fed stays tight long enough for the inversion to
  persist through the equity drawdown. The "flat and falling" trigger adds
  early warnings in late-cycle flattening (Feb/Mar/Jun 2022).
  Validated: gradual's 2022 -5.43% is the strategy's best crisis print.

WHEN IT DOESN'T:
  The 10Y-2Y spread's known failure mode: it re-steepens EARLY in the
  recession because the 2Y plunges as the Fed cuts — un-inverting the curve
  before equities bottom. 2007-09: inverted through mid-2007, then
  re-steepened to +1.5-2.5% through 2008, so the rule flipped back to SPY
  mid-2007 and rode the full -55% GFC drawdown (-36.2% in 2008, same as
  buy-and-hold). This is why Bauer & Mertens (2018) prefer the 10Y-3M
  spread. Also whipsaws around the 0.5% line (2024-25 flipped monthly) and
  gives false positives on long inversions with no recession (inverted all
  of 2023; missed most of the +26% 2023 rally). Shocks with no curve
  warning (COVID: curve was +27bp and rising Feb 2020; stayed in equities
  through the -34% crash, 2020 +14.8% vs SPY +18.4%).

PAPER-UNIQUE ITEMS:
  This is a PRACTITIONER SYNTHESIS, not a paper replication: no single
  publication specifies "inverted OR <0.5%-and-falling -> defensive".
  Bauer & Mertens (2018) document the curve's recession-prediction power
  (10Y-3M spread); Nyberg (2012) documents the equity risk-return tradeoff
  over the business cycle. Our choices vs those sources: we use the 10Y-2Y
  spread (the market-watched benchmark, available as FRED DGS10-DGS2 from
  1976) rather than 10Y-3M; the defensive trigger adds the "flat and
  falling" condition to catch late-cycle flattening before outright
  inversion; the gradual mode's 1%->0% ramp is our parameterization.
  Replication status: synthesis (no source result to match).

DRAWDOWN ANATOMY:
  - Episode: 2007-2009 (GFC): -55.19% MaxDD, identical to SPY buy-and-hold
    Cause: 10Y-2Y re-steepened early in the recession (the spread's classic
    failure mode)
    Mechanism: The curve was inverted through mid-2007 (defensive, missing
    late-cycle gains), but as the Fed cut, the 2Y plunged and the spread
    re-steepened to +1.5-2.5% through 2008. The rule flipped back to 100%
    SPY by mid-2007 and rode the entire crash. The "and falling" qualifier
    cannot fire when the spread is rising. This is exactly why Bauer &
    Mertens (2018) prefer the 10Y-3M spread, which stayed inverted far
    longer into 2008.
    Recovery: with the market; full-window Sharpe 0.55 vs SPY 0.61.
    Lesson: 10Y-2Y is a PEAK-timing signal, not a trough-timing one — it
    tells you when to get out, then lies about when it's safe. Do not rely
    on it alone for GFC-style credit crises. A 10Y-3M variant would be the
    natural fix (spread data already supports it).
    [observed 2007-2009]
  - Episode: 2023: missed the +26% rally (opportunity cost, no loss)
    Cause: false-positive inversion (curve inverted all of 2023, no recession)
    Mechanism: 10Y-2Y stayed -20 to -106bp through 2023, so binary modes
    sat in BIL/IEF while SPY gained +26%. The gradual mode scaled back in
    only partially.
    Recovery: re-entered Aug 2024 on un-inversion.
    Lesson: inversions can persist 12+ months without a recession; a pure
    curve timer pays heavy opportunity cost in soft landings. Consider a
    maximum-defensive-duration cap or a confirming equity-momentum filter.
    [observed 2023]
  - Episode: 2022: binary_ief -26.3% (bonds fell with stocks)
    Cause: regime change (inflation shock broke stock/bond diversification)
    Mechanism: binary_ief's defensive asset is IEF, which fell -14.6% in
    2022 as the Fed hiked. binary_bil (-14.4%) and gradual (-5.4%) show the
    defensive ASSET choice matters as much as the timing signal.
    Recovery: curve re-steepened; back in equities by late 2024.
    Lesson: in a rate-shock regime, T-bills beat intermediate bonds as the
    defensive asset. binary_bil is the default mode.
    [observed 2022]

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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

REPO = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(REPO, "data"))
from data.ensure_cache import ensure_cache  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "yieldcurve_spread.csv"],
}

# ---------------------------------------------------------------------------
# Ticker roles (per-algorithm). Logic reads tickers from self.config,
# never from literals.
# ---------------------------------------------------------------------------
_TICKERS = {
    "equity": "SPY",  # risk asset
    "cash": "BIL",  # T-bill defensive leg
    "bond": "IEF",  # intermediate-Treasury defensive leg
}

YIELDCURVE_MODE_REGISTRY = {
    "binary_bil": {
        "label": "Yield-curve binary, defensive=BIL",
        "tickers": _TICKERS,
        "defensive": "cash",
        "style": "binary",
        "citation": (
            "Practitioner synthesis: Bauer & Mertens (2018) FRBSF on curve "
            "recession-prediction power; Nyberg (2012) on equity risk-return "
            "over the business cycle. Thresholds are our specification."
        ),
    },
    "binary_ief": {
        "label": "Yield-curve binary, defensive=IEF",
        "tickers": _TICKERS,
        "defensive": "bond",
        "style": "binary",
        "citation": (
            "Practitioner synthesis: Bauer & Mertens (2018) FRBSF; Nyberg (2012). Thresholds are our specification."
        ),
    },
    "gradual": {
        "label": "Yield-curve gradual (equity scaled 100%->0% as spread 1%->0%)",
        "tickers": _TICKERS,
        "defensive": "cash",
        "style": "gradual",
        "citation": (
            "Practitioner synthesis: Bauer & Mertens (2018) FRBSF; "
            "Nyberg (2012). Gradual 1%-to-0% ramp is our specification."
        ),
    },
}


def _load_spread():
    """Monthly 10Y-2Y spread (FRED DGS10-DGS2, last obs of month).

    Data source: data/yieldcurve_spread.csv, built by
    data/pull_yieldcurve_spread.py from FRED daily yields (fredgraph.csv,
    no API key). FRED yields are rarely revised, so the series is
    effectively point-in-time. Regenerates on demand via ensure_cache.
    """
    path = ensure_cache("yieldcurve_spread.csv")
    df = pd.read_csv(path, index_col="date", parse_dates=True)
    return df["spread_10y2y"].sort_index()


class YieldCurveTiming(Algo):
    """10Y-2Y Treasury spread equity timing.

    Month-end signal; open-price execution (weights shifted one trading day).
    Defensive trigger (binary modes): spread < 0 (inverted) OR
    (spread < 0.5% AND spread falling month-over-month).
    Gradual mode: equity weight = clip(spread / 1.0, 0, 1), rest in BIL.
    """

    PRICE_TYPE = "absolute"

    # Defensive-trigger parameters (percentage points of spread).
    INVERTED_LEVEL = 0.0
    FLAT_LEVEL = 0.5
    GRADUAL_FULL = 1.0  # spread >= this -> 100% equity

    def __init__(self, mode="binary_bil", **kwargs):
        super().__init__(**kwargs)
        if mode not in YIELDCURVE_MODE_REGISTRY:
            raise ValueError(f"Unknown yieldcurve mode: {mode}")
        self.mode = mode
        self.config = YIELDCURVE_MODE_REGISTRY[mode].copy()
        tk = self.config["tickers"]
        self.equity = tk["equity"]
        self.defensive_ticker = tk[self.config["defensive"]]
        self.investable = [self.equity, self.defensive_ticker]
        self.all_assets = list(self.investable)

    @classmethod
    def from_registry(cls, mode="binary_bil", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.investable].dropna(how="all")
        spread_m = _load_spread()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(np.nan, index=month_ends, columns=self.investable)

        s_idx = spread_m.index
        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # Most recent published monthly spread known at month-end close.
            pos = s_idx.searchsorted(me_ts, side="right") - 1
            if pos < 1:
                continue  # not enough spread history -> no allocation (warmup)
            curr = float(spread_m.iloc[pos])
            prev = float(spread_m.iloc[pos - 1])
            if np.isnan(curr) or np.isnan(prev):
                continue

            row = pd.Series(0.0, index=self.investable)
            if self.config["style"] == "binary":
                defensive = (curr < self.INVERTED_LEVEL) or (curr < self.FLAT_LEVEL and curr < prev)
                if defensive:
                    row[self.defensive_ticker] = 1.0
                else:
                    row[self.equity] = 1.0
            else:  # gradual
                eq_w = float(np.clip(curr / self.GRADUAL_FULL, 0.0, 1.0))
                row[self.equity] = eq_w
                row[self.defensive_ticker] = 1.0 - eq_w
            Bm.loc[me] = row

        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Per-mode warmup: strip until every mode ticker has valid data.
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: YieldCurveTiming for k in YIELDCURVE_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"YieldCurveTiming": ["binary_bil", "binary_ief", "gradual"]}


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        index_col="Date",
        parse_dates=True,
    )

    for mode in YIELDCURVE_MODE_REGISTRY:
        algo = YieldCurveTiming.from_registry(mode)
        res = algo.run(px[algo.investable].ffill())
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:12s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
        # Crisis years: calendar-year returns.
        for yr in (2008, 2020, 2022):
            y = equity[equity.index.year == yr]
            if len(y) > 5:
                print(f"    {yr}: {(y.iloc[-1] / y.iloc[0] - 1):+7.2%}")
        # Defensive share of months.
        bsum = res.B.sum(axis=1)
        active = res.B.loc[bsum > 1e-12, algo.defensive_ticker]
        print(f"    defensive months: {(active > 0.5).mean():.1%} of active months")


if __name__ == "__main__":
    main()
