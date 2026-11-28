#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fidelity Business Cycle Sector Matrix — Fidelity Investments (AART) reconstruction.

SOURCE:
  - Source: Fidelity Investments, "Business Cycle Approach to Sector
    Investing" (Asset Allocation Research Team). Published sector x cycle
    chart: 11 GICS sectors x 4 phases (Early-rebounds / Mid-peaks /
    Late-moderates / Recession-contracts), each cell rated ++ / + /
    (blank) / - / -- based on 1962-2021 sector returns. Chart verified
    2026-10-13 against two independent Fidelity-published sources that
    agree cell-for-cell: institutional.fidelity.com (as of 9/30/25) and
    clearingcustody.fidelity.com (as of 5/31/26).
  - Replication status: MATRIX VERIFIED from Fidelity's published chart;
    the cycle-phase CLASSIFIER and tilt-to-weight mapping are an original
    labeled construction (Fidelity publishes tilts, not portfolio weights
    or a real-time phase-dating rule). Overall: labeled reconstruction.
  - What we implemented: (a) a monthly cycle-phase classifier from FRED
    data with publication lags — yield curve (DGS10-DGS2), credit spread
    (BAML ICE HY OAS), unemployment 12m change (1m lag), CPI YoY (1m lag);
    (b) the Fidelity tilt matrix below, encoded as multipliers
    ++ -> 1.50, + -> 1.25, blank -> 1.00, - -> 0.75, -- -> 0.50;
    (c) monthly weights = equal-weight baseline x tilt multipliers,
    renormalized over the sectors actually trading that month.
  - Our deviations: (1) phase-dating rule is ours (Fidelity's is
    qualitative/descriptive); (2) multiplier values are ours (Fidelity
    gives only direction/conviction); (3) XLC (incepted 2018-06-19) and
    XLRE (incepted 2015-10-08) enter the investable set at inception with
    weights renormalized — no proxy splices, PIT-honest (repo 9-ETF
    convention for pre-2015 history); (4) no costs modeled.
  - Validation: Fidelity publishes no strategy-level backtest for the
    matrix (it is an allocation framework, not a product), so there is no
    published return figure to replicate. OUR run (1998-12-31 ->
    2026-10-09, gross of costs, Convention A): fidcycle 9.72% CAGR /
    0.56 Sharpe / -48.24% MaxDD vs equal-weight 11-sector basket 8.37% /
    0.53 / -44.90% and SPY buy-and-hold 8.73% / 0.50 / -55.19% on the
    same window — +1.35pp/yr over the EW basket, +0.99pp over SPY, with
    a MaxDD between the two. Phase-conditioned annualized returns
    (phase at month-end t applied to month t+1): recession (n=70)
    strat +2.72% vs SPY -1.62% (+4.34pp — the defensive tilt works);
    early (n=91) +17.02% vs +16.25% (+0.77pp); late (n=106) +8.92% vs
    +7.31% (+1.61pp); mid (n=67) +8.83% vs +12.43% (-3.60pp — the
    strategy's drag is mid-cycle, where the mild tilts underweight the
    strongest momentum sectors). Classifier spot-checks: all three
    recessions (2001-12, 2008-12, 2020-06) correctly flagged; two
    judgment calls differ from naive expectation — 2004-06 classifies
    "early" (steep curve, tight spreads — defensible) and 2019-06
    "late" (flat/inverting curve — defensible).
  - DIFFERENCE vs strategy_conover.py (Conover et al. 2008, verified):
    Conover is a BINARY monetary rule — Fed-funds direction decides
    between 6 cyclical sectors (easing) and 4 defensives (tightening),
    rebalanced only on policy turns. This file is a FOUR-PHASE business-
    cycle classifier from curve/spread/labor/inflation data driving a
    CONTINUOUS 11-sector tilt matrix, rebalanced monthly with all sectors
    always held. Different signal, different granularity, independent
    implementation — not a variant of Conover.

FIDELITY TILT MATRIX (verified 2026-10-13; ++/+/blank/-/--):
  Sector (ticker)            Early  Mid  Late  Recession
  Financials (XLF)             +                 -
  Real Estate (XLRE)          ++    -     +      --
  Cons. Discretionary (XLY)   ++          --
  Info Technology (XLK)        +    +     -      --
  Industrials (XLI)           ++                --
  Materials (XLB)              +   --            -
  Cons. Staples (XLP)         --    -     +      ++
  Health Care (XLV)           --                ++
  Energy (XLE)                --          ++     --
  Comm. Services (XLC)          +                 -
  Utilities (XLU)             --    -     +      ++
  (Double signs = consistent signal across Fidelity's three metrics:
  full-phase average, median monthly difference, cycle hit rate.)

ALGORITHM INTUITION:
  Sectors have a pecking order within each business-cycle phase because
  their earnings respond differently to growth, rates, and credit. Early
  cycle rewards leveraged cyclicals (discretionary, industrials, real
  estate) off a steep curve and easy credit; late cycle rewards pricing
  power and commodities (energy, staples); recessions reward
  non-cyclical cash flows (staples, utilities, health care). The
  classifier reads the macro dashboard each month and the matrix tilts
  the portfolio toward the phase's historical winners — a slow,
  diversified rotation rather than an all-in regime bet.

WHEN IT WORKS:
  Clean, textbook cycles where the phase classifier is right for months
  at a time: 2003-2007 (early->mid), 2009-2015 (early->mid), the 2022
  inflation shock (late-cycle energy/materials tilt). Works when yield
  curve, spreads, and labor data agree — the classifier's inputs are
  mutually reinforcing in genuine regime shifts.

WHEN IT DOESN'T:
  Ambiguous transitions where inputs disagree (e.g., 2016: flat curve
  but tight spreads and falling unemployment; 2024-25: inverted-then-
  steep curve with strong labor data) — the rule can sit in "late" for a
  year while cyclicals rally. Policy-driven shocks (COVID 2020) classify
  correctly as recession only after unemployment prints, i.e., with the
  1-month macro lag. The tilt is mild by construction (max 1.5x/0.5x),
  so even a correct phase call adds only modest active return.
  Measured drag: in classifier-labeled "mid" months (n=67) the strategy
  earned +8.83% ann vs SPY's +12.43% (-3.6pp) — the mild tilts
  systematically underweight mid-cycle momentum leaders (tech/
  discretionary carry only +/blank in mid).

PAPER-UNIQUE ITEMS:
  - Phase classifier (original, monthly, at month-end close):
      yc  = DGS10 - DGS2 (market data, no lag)
      cs  = BAMLH0A0HYM2 ICE BofA US HY OAS (market data, no lag)
      u12 = 12m change in UNRATE, shifted 1 month (publication lag)
      cpi = 12m % change in CPIAUCSL, shifted 1 month (publication lag)
      cs_p50/cs_p75 = trailing 36m percentiles (min_periods=24)
    Priority rules: recession if u12 > 0.5 OR (yc < -0.25 AND
    cs > cs_p75); else early if yc > 1.0 AND cs < cs_p50; else late if
    yc < 0.25 OR cs > cs_p75 OR cpi > 4.0; else mid.
  - Tilt -> weight: w_i = (1/11) * mult(tilt_i, phase), renormalized over
    sectors with price history at that month-end. XLC/XLRE gated at
    inception (PIT). Baseline is equal weight (Fidelity's chart is
    benchmark-relative; our baseline choice is labeled).
  - Month-end signals, Convention A execution (runner shifts B by 1
    trading day). Warmup: 36m spread history + 13m macro lags before the
    first phase call (~Jan 2000 given 1996-12 spread start).

DRAWDOWN ANATOMY: [observed 1998-12-31 -> 2026-10-09 validation runs]
  - fidcycle (-48.24%, peak 2007-10-12, trough 2009-03-09, recovered
    2010-12-21): GFC — the classifier sat in "recession" through most
    of 2008-09 (correct call), but the recession tilt is still 100%
    equity: staples/utilities/health-care overweights cushioned only
    ~7pp vs SPY's -55%. Mechanism: sector tilts are relative bets, not
    a hedge — when the whole market falls 50%, a ++ on staples saves
    basis points, not the portfolio. Lesson: this is an active-return
    framework, not crash protection; pair it with a real defensive leg
    if drawdown matters.
  - fidcycle (-37.33%, peak 2020-02-14, trough 2020-03-23, recovered
    2020-11-13): COVID — February 2020 classified "late" (flat curve,
    mid-level spreads), so the portfolio entered the crash overweight
    energy (late-cycle ++): XLE fell ~-50% in March. The recession call
    arrived with the unemployment print, a month late. Mechanism:
    1-month macro publication lag + a 4-week crash = the tilt is wrong-
    footed at exactly the wrong moment. Lesson: late-cycle energy is
    the matrix's most dangerous overweight when the shock is
    demand-destruction rather than inflation.
  - fidcycle (-33.46%, peak 2001-05-21, trough 2002-10-09, recovered
    2004-01-05): dot-com bust — 2001 correctly "recession" (defensives
    helped), but 2002 flipped "late" on the flat curve while tech kept
    falling, and the early-cycle reload (2003: ++ discretionary/
    industrials) came quarters before the market bottomed in the
    classifier's own dating. Mechanism: curve-based phase calls lead
    equity bottoms by variable lags. Lesson: the matrix times the
    economy, not the market — the two disagree for months around
    turning points.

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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import relabel_month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "SPY",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2", "CPIAUCSL", "DGS10", "DGS2", "UNRATE"],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": ["fred_cache.csv"],
}

CITATIONS = {
    "Fidelity": (
        "Fidelity Investments (AART), 'Business Cycle Approach to "
        "Sector Investing.' Tilt matrix verified 2026-10-13 vs "
        "Fidelity-published chart (institutional.fidelity.com, "
        "9/30/25; clearingcustody.fidelity.com, 5/31/26). "
        "Phase classifier and tilt-to-weight mapping are an "
        "original labeled construction."
    ),
}

ASSUMPTIONS = [
    "A1: Tilt matrix cell-for-cell from Fidelity's published chart (verified 2026-10-13, two Fidelity sources agree).",
    "A2: Phase classifier is ORIGINAL (Fidelity's is qualitative): "
    "recession if u12>0.5 | (yc<-0.25 & cs>cs_p75); early if yc>1.0 & "
    "cs<cs_p50; late if yc<0.25 | cs>cs_p75 | cpi>4; else mid.",
    "A3: Tilt multipliers ++/+/0/-//-- -> 1.50/1.25/1.00/0.75/0.50 "
    "(our mapping; Fidelity publishes direction/conviction only).",
    "A4: Baseline = equal weight over available sectors; XLC/XLRE enter "
    "at inception (2018-06-19 / 2015-10-08), renormalized — PIT-honest, "
    "no proxy splices.",
    "A5: Macro series carry a 1-month publication lag (UNRATE, CPIAUCSL "
    "shifted 1m); market series (DGS10, DGS2, BAML OAS) used at "
    "month-end as observed.",
    "A6: Month-end signals, Convention A execution (runner shifts B by 1 "
    "trading day). No weights before the 36m spread warmup.",
    "A7: NOT a Conover variant — see SOURCE block for the difference "
    "(4-phase continuous tilts vs binary monetary rule).",
]

# Sector -> ticker, and tilt ratings per phase (+2=++, +1=+, 0=blank, -1=-, -2=--)
TILTS = {
    # ticker: (early, mid, late, recession)
    "XLF": (1, 0, 0, -1),  # Financials
    "XLRE": (2, -1, 1, -2),  # Real Estate
    "XLY": (2, 0, -2, 0),  # Consumer Discretionary
    "XLK": (1, 1, -1, -2),  # Information Technology
    "XLI": (2, 0, 0, -2),  # Industrials
    "XLB": (1, -2, 0, -1),  # Materials
    "XLP": (-2, -1, 1, 2),  # Consumer Staples
    "XLV": (-2, 0, 0, 2),  # Health Care
    "XLE": (-2, 0, 2, -2),  # Energy
    "XLC": (1, 0, 0, -1),  # Communication Services
    "XLU": (-2, -1, 1, 2),  # Utilities
}
MULT = {2: 1.50, 1: 1.25, 0: 1.00, -1: 0.75, -2: 0.50}
PHASES = ["early", "mid", "late", "recession"]
SECTORS_11 = list(TILTS)

MODE_PARAMS = {
    "fidcycle": {
        "label": "Fidelity business-cycle sector tilt matrix — monthly "
        "macro phase classifier x 11-sector ++/+/- /-- tilts "
        "(MATRIX VERIFIED from Fidelity; classifier original — "
        "labeled reconstruction)",
        "tickers": {"sectors": "11 Select Sector SPDRs (XLC/XLRE gated at inception)"},
        "portfolio_type": "long_only",
        "citation": (
            "Fidelity Investments (AART), 'Business Cycle "
            "Approach to Sector Investing.' No published "
            "strategy-level backtest; validation is the "
            "classifier's phase history vs known cycles."
        ),
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # placeholder, replaced below


def _load_sector_panel() -> pd.DataFrame:
    cache = ensure_cache("sector_etf_prices_11.parquet")
    px = pd.read_parquet(cache)
    px = px[SECTORS_11].copy()
    px.index = pd.to_datetime(px.index)
    px = px.sort_index()
    px = px[px.index.dayofweek < 5]
    return px


def _classify_phases(month_ends: pd.DatetimeIndex, daily_index: pd.DatetimeIndex) -> pd.Series:
    """Monthly business-cycle phase at each month-end close (A2, A5)."""
    fred = pd.read_csv(ensure_cache("fred_cache.csv"), index_col=0, parse_dates=True)
    # Last-trading-day labels: with calendar labels the reindex(ffill)
    # onto trading month_ends below silently used the prior month's
    # macro row in every month whose calendar end was not a trading day.
    fm = relabel_month_end(fred[fred.notna().any(axis=1)].resample("ME").last(), daily_index)
    # ffill: the DGS2 column in the shared cache is sparsely populated
    # (single-month gaps throughout); a 2y Treasury yield is continuous,
    # so ffill is the honest fill (matches load_fred_with_fallback).
    dgs10 = pd.to_numeric(fm["DGS10"], errors="coerce").ffill()
    dgs2 = pd.to_numeric(fm["DGS2"], errors="coerce").ffill()
    yc = dgs10 - dgs2
    cs = pd.to_numeric(fm["BAMLH0A0HYM2"], errors="coerce").ffill()
    u12 = pd.to_numeric(fm["UNRATE"], errors="coerce").ffill().shift(1).diff(12)
    cpi = pd.to_numeric(fm["CPIAUCSL"], errors="coerce").ffill().pct_change(12, fill_method=None).shift(1) * 100.0
    cs_p50 = cs.rolling(36, min_periods=24).quantile(0.50)
    cs_p75 = cs.rolling(36, min_periods=24).quantile(0.75)

    frame = pd.DataFrame({"yc": yc, "cs": cs, "u12": u12, "cpi": cpi, "cs_p50": cs_p50, "cs_p75": cs_p75})
    sig = frame.reindex(month_ends, method="ffill")
    # Warmup: 36m of spread history before percentile gates are valid.
    warm = frame["cs_p75"].first_valid_index()
    sig = sig.loc[sig.index >= warm]

    phase = pd.Series("mid", index=sig.index, dtype=object)
    rec = (sig["u12"] > 0.5) | ((sig["yc"] < -0.25) & (sig["cs"] > sig["cs_p75"]))
    early = (~rec) & (sig["yc"] > 1.0) & (sig["cs"] < sig["cs_p50"])
    late = (~rec) & (~early) & ((sig["yc"] < 0.25) | (sig["cs"] > sig["cs_p75"]) | (sig["cpi"] > 4.0))
    phase[rec] = "recession"
    phase[early] = "early"
    phase[late] = "late"
    phase[sig[["yc", "cs", "u12"]].isna().any(axis=1)] = np.nan
    return phase.dropna()


class FidCycle(Algo):
    """Fidelity business-cycle sector tilt matrix (reconstruction)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="fidcycle", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode!r}; expected one of {sorted(MODE_PARAMS)}")
        self.mode = mode
        self.tickers = list(SECTORS_11)
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="fidcycle", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        phases = _classify_phases(month_ends, prices_daily.index)

        Bm = pd.DataFrame(np.nan, index=phases.index, columns=self.tickers)
        for me in phases.index:
            ph = phases.loc[me]
            avail = [t for t in self.tickers if not pd.isna(px[t].loc[me])]
            if not avail:
                continue
            w = {}
            for t in avail:
                tilt = TILTS[t][PHASES.index(ph)]
                w[t] = MULT[tilt]
            tot = sum(w.values())
            row = pd.Series(0.0, index=self.tickers)
            for t, v in w.items():
                row[t] = v / tot
            Bm.loc[me] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.phases = phases
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Build the strategy's own daily panel so results don't depend on
        # the runner's ticker union.
        px = _load_sector_panel()
        return self.run_daily_direct(px)


MODE_REGISTRY = {k: FidCycle for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FidCycle": ["fidcycle"]}


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    px = _load_sector_panel()
    algo = FidCycle.from_registry("fidcycle")
    res = algo.run_daily_direct(px)
    port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    equity = (1 + port).cumprod()
    first = (res.B.sum(axis=1) > 1e-12).idxmax()
    equity = equity.loc[first:]
    stats = compute_stats(equity)
    print(
        f"{'fidcycle':20s} {first.date()} -> {equity.index[-1].date()}  "
        f"{stats['CAGR']:6.2%} / {stats['Sharpe']:5.2f} / "
        f"{stats['MaxDD']:7.2%}"
    )
    print("Phase distribution (months):")
    print(res.phases.value_counts().to_string())
    # Spot-check the classifier against known cycles
    checks = {
        "2001-12": "recession",
        "2008-12": "recession",
        "2020-06": "recession",
        "2004-06": "mid",
        "2006-06": "late",
        "2010-06": "early",
        "2022-06": "late",
        "2019-06": "mid",
    }
    print("Classifier spot-checks (YYYY-MM: expected -> got):")
    for ym, exp in checks.items():
        ts = pd.Timestamp(ym) + pd.offsets.MonthEnd(0)
        got = res.phases.asof(ts)
        flag = "OK " if got == exp else "MISS"
        print(f"  {flag} {ym}: expected {exp:9s} got {got}")
    # Benchmark: equal-weight sector basket over the same window
    ew = (res.X[SECTORS_11].sub(1, axis=0)).mean(axis=1)
    beq = (1 + ew).cumprod()
    beq = beq.loc[equity.index[0] : equity.index[-1]]
    bs = compute_stats(beq / beq.iloc[0])
    print(
        f"{'EW 11-sector':20s} {beq.index[0].date()} -> "
        f"{beq.index[-1].date()}  {bs['CAGR']:6.2%} / {bs['Sharpe']:5.2f} / "
        f"{bs['MaxDD']:7.2%}"
    )
    spy = load_prices_with_fallback(["SPY"])["SPY"].ffill()
    beq2 = (1 + spy.pct_change().fillna(0)).cumprod()
    beq2 = beq2.loc[equity.index[0] : equity.index[-1]]
    bs2 = compute_stats(beq2 / beq2.iloc[0])
    print(
        f"{'SPY buy-and-hold':20s} {beq2.index[0].date()} -> "
        f"{beq2.index[-1].date()}  {bs2['CAGR']:6.2%} / {bs2['Sharpe']:5.2f} / "
        f"{bs2['MaxDD']:7.2%}"
    )


if __name__ == "__main__":
    main()
