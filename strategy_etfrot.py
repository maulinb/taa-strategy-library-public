#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Replication: QuantifiedStrategies.com, "Monthly ETF Rotation
    Strategy" (2026-03-02).
    https://quantifiedstrategies.substack.com/p/monthly-etf-rotation-strategy
  - Status: RULE REPLICATION of the author's stated rules; the page
    published an equity curve (2006 -> early 2026) for two lookback
    choices, not per-trade logs.
  - What we implemented:
    Universe: 3 ETFs - SPY (S&P 500), TLT (long-term US Treasuries),
    EEM (emerging markets). Author's rationale for EEM: most developed
    markets are highly correlated, so EM adds diversification.
    Each month-end: compute each ETF's trailing total-return over the
    lookback (3 calendar months for the headline mode, 1 calendar
    month for the variant); hold 100% of the portfolio in the single
    best performer for the next month. Fully invested at all times -
    no cash gate, no absolute-momentum filter. Next-close (T+1)
    execution; 0.1%/trade.
  - Our deviations:
    (a) D1 lookback definition: calendar-month-end to calendar-month-end
        total return from repo adjusted closes (the author says
        "performance over the previous 3 months" without specifying
        trading-day counts; calendar months are the natural monthly-
        rebalance definition).
    (b) D2 dividends: repo data/taa_prices.csv uses Yahoo adjusted
        closes, so our returns are total returns - matches the author's
        "total return" language.
    (c) D3 execution/costs: T+1 next-close and 0.1%/trade follow repo
        convention; the page does not discuss execution.
    (d) D4 window: the page's curve runs 2006 -> early 2026; our panel
        runs through Oct 2026, and we also report the full window from
        first valid signal (2003-07 for the 3m mode).
  - Validation targets (page, 2006 -> early 2026): 3-month lookback:
    11.5% CAGR, -32% MaxDD. 1-month lookback: 9.5% CAGR, -44% MaxDD.
  - Measured, SANDBOX build (endpoint-matched window 2006-01-01 ->
    2026-02-27, article published 2026-03-02; reproduced exactly on
    the current cache before promotion):
      etfrot_3m: 11.50% CAGR / 0.68 Sharpe / -39.66% MaxDD
      etfrot_1m:  8.34% CAGR / 0.54 Sharpe / -46.71% MaxDD
    Full window from first valid signal (sandbox):
      etfrot_3m: 12.87% / 0.75 / -39.66% (2003-07-31 -> 2026-10-16)
      etfrot_1m:  8.94% / 0.57 / -46.71% (2003-05-30 -> 2026-10-16)
  - Verdict: VALIDATED with one documented caveat. The 3m headline
    CAGR reproduced EXACTLY in the sandbox (11.50% vs 11.5%) and the
    paper's core ordering (3m beats 1m, smoother lookback wins)
    replicates. MaxDD is deeper than published on both modes
    (-39.7% vs -32%; -46.7% vs -44%), concentrated in the 2022
    whipsaw episode. See the PROMOTION note for how the month-end
    fix below qualifies the "exact" CAGR match.
  - PROMOTION (2026-10-22, at Maulin's direction - the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_etfrot.py to this root file.
    Promotion changes are plumbing only - the signal rule (winner =
    argmax trailing calendar-month total return among SPY/TLT/EEM,
    100% single-winner, 0.1%/trade) is unchanged:
    (1) data loads from data/taa_prices.csv via ensure_cache
        (already registered in data/ensure_cache.py, builder
        data/pull_taa_prices.py - the identical file the sandbox
        read); SELF_LOADING + DATA_SOURCES declared; per-mode
        "tickers" dicts added (per-ticker roles);
    (2) from_registry copies the registry dict (.copy(), incl. the
        nested tickers dict); the panel index is normalized to
        datetime64[ns] at load;
    (3) MONTH-END FIX (convention compliance, AGENT_PROCEDURES
        S2.2): the sandbox did NOT use bare calendar labels - it
        mapped each calendar month-end to the last date present in
        the panel index and read the RAW price row on that date
        (px.loc[sel]). That is subtly wrong on this panel: the
        taa_prices.csv index is a union calendar containing US
        holidays as all-NaN rows, and in 6 months the last index
        date of the month IS such a holiday (2004-05-31 and
        2010-05-31 and 2021-05-31 Memorial Day; 2013-03-29,
        2018-03-30 and 2024-03-29 Good Friday), so the raw row was
        all-NaN. Each bad row invalidated its own month's momentum
        AND the month(s) whose lookback referenced it (13 invalid
        months per mode), and the zero-weight monthly rows then
        forward-filled: the book sat in cash ~4.4% of days despite
        the "fully invested" rule (invested 95.6% of days). The
        root file uses trading_calendar.month_end(px, "last") -
        resample("ME").last() VALUES (last non-NaN close per ETF
        within the month) labeled by the last date present in the
        index that month (the sibling strategy_iqrmom.py /
        strategy_commdualmom.py pattern). Isolated effect,
        prototype before/after on the current cache, everything
        else identical:
          valid signal months: 3m 267 -> 280; 1m 269 -> 282
          invested days: 95.6% -> 100.0% (both modes)
          source window 2006-01-01 -> 2026-02-27:
            etfrot_3m: 11.50%/0.68/-39.66% -> 11.90%/0.69/-39.66%
            etfrot_1m:  8.34%/0.54/-46.71% ->  8.42%/0.54/-46.79%
          full window:
            etfrot_3m: 12.92%/0.75/-39.66% -> 13.42%/0.77/-39.66%
            etfrot_1m:  8.99%/0.57/-46.71% ->  9.00%/0.57/-46.79%
            (The sandbox figures on the left here use the current
            cache to 2026-10-22; their small difference from the
            SOURCE pair above (12.87%/8.94% to 2026-10-16) is
            end-date/cache vintage only.)
        Honest consequence: the sandbox's EXACT 11.50% CAGR match
        was partly flattered by the inadvertent cash months (sitting
        out ~1 month in 23 avoided some 2022-era whipsaw); the
        corrected book is +0.40pp above the source on the matched
        window (11.90% vs 11.5%) - still a close replication, and
        the ordering verdict is unchanged. MaxDD caveat unchanged.
    (4) CONVENTION A: the sandbox returned B already shifted by one
        day (executed weights). The root file returns
        decision-date-aligned B via the runner encoding in (5);
        the real per-name decision weights are in res.weights.
    (5) RUNNER ENCODING (both modes): both modes charge
        0.1%/trade (standalone cost drag vs gross on the full
        window: 3m gross 14.26% vs net 13.42% CAGR, +0.84pp; 1m
        gross 10.61% vs net 9.00%, +1.61pp) and the library
        runner recomputes returns from B/X with no per-day cost
        term, so returning the real B/X would print GROSS numbers
        in the runner - hiding a rule component that the
        validation targets are net of. run() therefore returns a
        synthetic single-column B/X (B = 1.0 on "ETFROT",
        X = 1 + net daily return; Schwarz/Darvas/techrot
        precedent): the runner reproduces the standalone net
        equity EXACTLY - B is the constant 1.0, so the runner's
        B.shift(1) is a no-op except on the first row, whose
        standalone return is 0 anyway (no executed position yet).
        The real per-name weights
        are in res.weights; runner tax stats for these modes are
        computed on the synthetic B and are not meaningful -
        disclosed in the spec.
    (6) RUNNER STATS CONVENTION (verified 2026-10-22): the scoped
        runner (data/final_summary_report.strategy_etfrot.csv)
        prints etfrot_3m 13.93% CAGR / 0.75 Sharpe and etfrot_1m
        9.33% / 0.52, vs the standalone net figures above (13.42% /
        0.77 and 9.00% / 0.57), from the IDENTICAL net equity -
        the runner equity curves in
        data/equity_curves.strategy_etfrot.parquet match the
        standalone equity value-for-value (max abs/rel diff 0.0,
        same dates, no offset) and MaxDD is identical (-39.66% /
        -46.79%). The gap is purely the stats convention:
        run_all_strategies.py's compute_stats delegates to
        utils_plotting.compute_stats, which annualizes CAGR over
        calendar years ((last - first).days / 365.25) and sets
        Sharpe = CAGR / vol (vol = std of daily returns x
        sqrt(252), in utils_plotting.annualized_vol_and_sharpe),
        whereas the standalone __main__ / test stats annualize
        CAGR over trading days (n / 252) and set Sharpe =
        mean(daily returns) / std(daily returns) x sqrt(252).
        Recomputing CAGR from the same equity both ways
        reproduces both sets exactly: 3m calendar 13.93% vs
        trading 13.42%; 1m calendar 9.33% vs trading 9.00%.

ALGORITHM INTUITION:
  Pure cross-sectional momentum over three coarse asset classes: the
  strongest recent performer is held at 100% because capital is assumed
  to keep flowing into the leading regime. The author's thesis is that
  you don't need to predict the market - a 1-to-12-month lookback
  mechanically follows rotation between risk-on equities (SPY),
  defensive duration (TLT), and diversifying EM (EEM). Concentration
  is the whole bet: diversification is sacrificed for the idea that
  one regime usually dominates at a time.

WHEN IT WORKS:
  Trending regimes with persistent leadership (post-2008 equity bull
  runs, long-duration rallies): the 3-month lookback rides winners and
  the single-winner concentration compounds.

WHEN IT DOESN'T:
  Regime flips and whipsaw months: with no cash gate, a month-end flip
  into a suddenly-collapsing leader locks in full losses (the author's
  2020s weakness). The 1-month variant is pure whipsaw bait - the page
  itself shows it performing worst (9.5% / -44%).

PAPER-UNIQUE ITEMS:
  - The exact 3-ETF set {SPY, TLT, EEM} with the EM-diversification
    rationale; no cash/alternative assets.
  - Single-winner 100% allocation - no fractional/partial rotation.
  - Fully invested at all times (no absolute-momentum or cash gate),
    unlike most dual-momentum library peers (ADM, EAA, PAA).
  - The explicit 1m-vs-3m lookback sensitivity as the paper's headline
    result (3m smoother wins).
  - Lookback: trailing CALENDAR-month total return (month-end close
    vs the month-end close `lookback_months` rows earlier); matches
    the author's "previous 3 months" wording (deviation D1).
  - Rebalance: monthly, at month-end closes (last-trading-day
    labels, S2.2); execution next close (T+1); cost 0.1%/trade.

DRAWDOWN ANATOMY (root build, measured 2026-10-22; [observed] = from
our backtest, [reported] = from the source):
  - Episode 1 [observed]: 2022 rate-hike bear - both modes' worst.
    3m: -39.66% (peak 2021-11-18 -> trough 2022-09-27; recovered
    2026-01-05; calendar-2022 -30.7%). 1m: -46.79% (peak 2021-07-19
    -> trough 2022-11-03; NOT recovered as of 2026-10-22;
    calendar-2022 -38.7%). Cause: grinding bear / whipsaw. Mechanism:
    the strategy whipsawed between all three falling assets (the 3m
    winner cycled SPY->TLT->SPY->EEM->SPY->EEM->SPY->TLT->SPY over
    2021-11 -> 2022-09) with no cash gate to sit out. Lesson:
    concentration without an absolute filter is maximally exposed
    when no regime works; this is the episode behind our
    deeper-than-published MaxDD (-39.66% vs the page's -32% on the
    3m mode). The page itself flags the 2020s as the weak period.
  - Episode 2 [observed]: Mar 2020 Covid crash (measured Feb-Apr
    2020 window): 3m -18.66% (peak 2020-02-19 -> trough 2020-03-18);
    1m -15.73% (peak 2020-03-09 -> trough 2020-03-18). Fast
    crash-recovery: the monthly signal could not rotate fast
    enough, but the drawdown was a fraction of 2022's.
  - Episode 3 [observed]: GFC 2008: 3m -20.48% (peak 2007-10-31 ->
    trough 2008-07-28, measured over 2007-2009); 1m -25.11% (peak
    2008-12-30 -> trough 2009-03-17). The rotation did find TLT
    during the crisis; drawdowns were modest vs equity-only
    benchmarks - the one environment where the 3-asset set behaves
    as designed.

WHERE TO FIND RESULTS:
  - Code: strategy_etfrot.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_etfrot.py.
  - Spec: docs/specs/strategy_etfrot.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_etfrot.py.
  - Source: QuantifiedStrategies article (URL in SOURCE; equity
    curve only, no per-trade log).
  - Paper map: data/paper_algorithm_map.csv - one row per mode
    (etfrot_3m, etfrot_1m); rendered in docs/PAPER_ALGORITHM_MAP.md.
  - Validation: the __main__ block below; library runner numbers in
    data/final_summary_report.strategy_etfrot.csv (gitignored,
    regenerated by scoped runs).
  - Data: data/taa_prices.csv (Yahoo adjusted closes; SPY from
    1993-01-29, TLT from 2002-07-30, EEM from 2003-04-14 on the
    current cache; builder data/pull_taa_prices.py, already
    registered in data/ensure_cache.py - no new registration was
    needed for this promotion).
  - Measured, ROOT file (Yahoo adjusted closes, 0.1%/trade,
    month-end labels via trading_calendar.month_end):
    Full window from first valid signal:
      etfrot_3m: 13.42% / 0.77 / -39.66% (2003-07-31 -> 2026-10-22,
        n=6061d, 280 valid signal months)
      etfrot_1m:  9.00% / 0.57 / -46.79% (2003-05-30 -> 2026-10-22,
        n=6105d, 282 valid signal months)
    Source window 2006-01-01 -> 2026-02-27 (endpoint-matched):
      etfrot_3m: 11.90% / 0.69 / -39.66% vs source 11.5% / -32%
      etfrot_1m:  8.42% / 0.54 / -46.79% vs source  9.5% / -44%
    Winner-month counts (root): 3m - EEM 116, SPY 88, TLT 76;
    1m - EEM 109, TLT 90, SPY 83.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT

# Explicit data sources (declare-then-use): the strategy self-loads
# the repo adjusted-close panel from data/taa_prices.csv via
# ensure_cache (registered in data/ensure_cache.py -> builder
# data/pull_taa_prices.py). SELF_LOADING (declare-then-use exempt);
# the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters - the single place to update rules.
UNIVERSE = ["SPY", "TLT", "EEM"]
COST = 0.001  # 0.1% per trade


def _load_panel() -> pd.DataFrame:
    """Repo adjusted-close panel (total-return closes), our 3 ETFs."""
    df = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        usecols=["Date"] + UNIVERSE,
        parse_dates=["Date"],
    ).sort_values("Date")
    px = df.set_index("Date")[UNIVERSE]
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    px = px.replace(0, np.nan)
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns].
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    return px


# ============================================================
# ETFROT MODE REGISTRY (2 modes)
# ============================================================
ETFROT_MODE_REGISTRY = {
    "etfrot_3m": {
        "label": "Monthly ETF rotation, 3-month lookback (headline)",
        "tickers": {"us_equity": "SPY", "long_bonds": "TLT", "em_equity": "EEM"},
        "lookback_months": 3,
        "citation": (
            "QuantifiedStrategies 2026-03-02: at each month-end hold 100% "
            "of the best trailing-3m total-return ETF among SPY/TLT/EEM; "
            "fully invested, T+1, 0.1%/trade. Page: 11.5% CAGR / -32% "
            "MaxDD (2006->2026)."
        ),
    },
    "etfrot_1m": {
        "label": "Monthly ETF rotation, 1-month lookback (variant)",
        "tickers": {"us_equity": "SPY", "long_bonds": "TLT", "em_equity": "EEM"},
        "lookback_months": 1,
        "citation": (
            "QuantifiedStrategies 2026-03-02: same as 3m with a 1-month "
            "lookback; the page's weakest variant. Page: 9.5% CAGR / "
            "-44% MaxDD (2006->2026)."
        ),
    },
}

MODE_REGISTRY = ETFROT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Etfrot": ["etfrot_3m", "etfrot_1m"]}


@dataclass
class EtfrotResults:
    B: pd.DataFrame  # runner-facing synthetic encoding (see run())
    X: pd.DataFrame  # runner-facing synthetic encoding (see run())
    equity: pd.Series
    # Real per-name decision weights (decision-date aligned,
    # Convention A). B/X above are the synthetic single-column
    # encoding of the NET return series, so the real weights live here.
    weights: pd.DataFrame = None


class Etfrot(Algo):
    """QuantifiedStrategies monthly ETF rotation over SPY/TLT/EEM."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache (data/taa_prices.csv).
    SELF_LOADING = True

    def __init__(self, lookback_months=3, mode="etfrot_3m", **kwargs):
        super().__init__(min_history_days=lookback_months * 22 + 10, **kwargs)
        self.lookback_months = lookback_months
        self.mode = mode
        self.config = ETFROT_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = self.config["tickers"].copy()

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Etfrot":
        key = mode if mode in ETFROT_MODE_REGISTRY else mode.lower()
        if key not in ETFROT_MODE_REGISTRY:
            raise ValueError(f"Unknown Etfrot mode: {mode}")
        cfg = ETFROT_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return Etfrot(lookback_months=cfg["lookback_months"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> EtfrotResults:
        px = _load_panel()
        idx = px.index

        # Month-end closes on last-trading-day labels (S2.2):
        # trading_calendar.month_end returns resample("ME").last()
        # VALUES (last non-NaN close per ETF in the month) labeled by
        # the last date present in the index that month. The sandbox
        # instead read the raw row on that label date, which is
        # all-NaN in the 6 months whose last index date is a US
        # holiday - see the PROMOTION note in the module docstring.
        mc = month_end(px, "last")
        mom = mc / mc.shift(self.lookback_months) - 1.0  # trailing total ret
        valid = mom.notna().all(axis=1)  # need all 3 ETFs' history
        # Winner among valid rows only (ties resolve to the first maximum in column order (SPY, TLT, EEM), deterministic).
        winner = pd.Series(index=mc.index, dtype=object)
        winner.loc[valid] = mom.loc[valid].idxmax(axis=1)

        monthly_w = pd.DataFrame(0.0, index=mc.index, columns=UNIVERSE)
        for t in mc.index[valid]:
            monthly_w.loc[t, winner.loc[t]] = 1.0

        # Decision-date-aligned daily weights (Convention A: NO inner
        # shift on the returned weights; the accounting below and the
        # runner each apply the single shift(1)).
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        # NOTE: explicit ffill before pct_change is intentional (matches
        # library convention, e.g. clenow): isolated NaN days are treated
        # as no-price-change and the gap return lands on the resumption
        # day. Computing pct_change with fill_method=None would silently
        # DROP gap returns and cost ~0.9pp CAGR (verified) on assets
        # with sparse early history.
        Xg = px.ffill().pct_change(fill_method=None).add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        # Next-close execution: weights decided at t apply from t+1.
        Be = B.shift(1).fillna(0.0)
        turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST
        equity = (1.0 + port.fillna(0.0)).cumprod()

        # Runner-facing synthetic encoding (techrot precedent; see the
        # PROMOTION note (5) in the module docstring): the runner
        # recomputes returns as (B.shift(1) * (X - 1)).sum(axis=1) and
        # has no per-day cost term, so with the real B/X both modes
        # would print their GROSS numbers in the runner. Encode the
        # exact NET daily return series as a single synthetic column
        # with B = 1.0: the runner reproduces the standalone net
        # equity EXACTLY (B is constant, so its shift(1) is a no-op
        # except the first row, whose standalone return is 0). The
        # real per-name decision weights are
        # returned in .weights; runner tax stats for these modes are
        # therefore not meaningful (constant synthetic B).
        X_r = (1.0 + port).to_frame("ETFROT")
        B_r = pd.DataFrame(1.0, index=port.index, columns=["ETFROT"])
        return EtfrotResults(B=B_r, X=X_r, equity=equity, weights=B)


__all__ = ["Etfrot", "ETFROT_MODE_REGISTRY", "EtfrotResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return (cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date())

    def _report(eq: pd.Series, tag: str):
        _c, _s, _d, _a, _b = _stats(eq)
        print(f"  {tag}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")

    print("Source (2006 -> early 2026): etfrot_3m 11.5% CAGR / -32% MaxDD; etfrot_1m 9.5% / -44%")
    for _smoke_mode in ETFROT_MODE_REGISTRY:
        _smoke_algo = Etfrot.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        print(f"{_smoke_mode}:")
        _report(_res.equity, "full window")
        _w = _res.equity.loc["2006-01-01":"2026-02-27"]
        _report(_w / _w.iloc[0], "2006-01-01 -> 2026-02-27 (source window)")
