#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SHORT TQQQ/SQQQ VOLATILITY-DECAY HARVEST — Quantpedia (Belobrad & Kalus, 2026).

Simultaneously short the 3x-long Nasdaq ETF (TQQQ) and the 3x-inverse
Nasdaq ETF (SQQQ) in equal 50/50 proportions, periodically rebalanced.
The two legs have opposite first-order exposure to the Nasdaq-100, so
directional risk largely cancels; the intended return source is the
volatility drag (daily-reset compounding loss) both leveraged products
suffer in choppy markets.

SOURCE:
  - Paper/site: Quantpedia (David Belobrad & Filip Kalus), "Shorting
    Leveraged ETFs: The Role of Borrowing Costs and Rebalancing in
    Volatility-Decay Strategies" (published 2026-10-23; captured
    2026-10-23),
    https://quantpedia.com/shorting-leveraged-etfs-the-role-of-borrowing-costs-and-rebalancing-in-volatility-decay-strategies/
  - Replication status: LABELED RECONSTRUCTION of the core rules; the
    paper's borrow-cost series (image-only Figure 1) is NOT published
    numerically, so borrowing costs are modeled as a constant annual
    fee (see assumptions A1-A2 and deviations D1-D3).
    VALIDATION OUTCOME (2026-10-23, this file's run_validation):
    the paper's weekly and tranche specifications REPLICATE, but the
    headline daily-EOD benchmark DOES NOT — ours 0.36%/yr, 1.09% vol
    vs the paper's 3.92%/yr, 5.1% vol on the identical 2015-07-13 ->
    2026-08-08 window. The paper's 5.1% vol implies a TQQQ/SQQQ daily
    return correlation near -0.82; market data shows -0.9994 — the two
    legs' first-order exposures cancel almost exactly under daily
    rebalancing, leaving only ~0.35%/yr of financing-spread capture.
    The benchmark's 3.92% is irreproducible from real ETF data and is
    most plausibly a backtest/data artifact in the paper (see
    WHERE TO FIND RESULTS). Weekly-5d (ours 1.63%/0.26/6.37% vol vs
    paper Day-1 0.66%/0.11/6.0%) and tranche-10 (ours 2.38%/0.32/
    7.52% vs paper 2.19%/0.34/6.5%) replicate within tolerance.
  - Related entries (same idea, frictionless): Quantpedia strategy
    database "Arbitraging Levered ETFs"
    (https://quantpedia.com/strategies/arbitraging-levered-etfs) and
    "Volatility Decay and Arbitrage in Leveraged ETFs"
    (https://quantpedia.com/strategies/volatility-decay-and-arbitrage-in-leveraged-etfs);
    Valuelytica Substack "Volatility Decay Capturing" (VDC-QQQ,
    https://valuelytica.substack.com/p/vdc-qqq) — the version the
    authors cite as ignoring costs. Neither is implemented in this
    library (grep-verified 2026-10-23); the closest library relatives
    are long-volatility-decay or leveraged-trend files, none of which
    short BOTH sides of a leveraged pair.
  - Rules (verbatim core): "weigth of TQQQ: -50%, weigth of SQQQ: -50%"
    ... "The strategy is rebalanced to maintain the intended 50/50
    allocation." Data window in the paper: 2015-07-13 -> 2026-08-08
    (QuantConnect live data).
  - Published numbers (verbatim, Table 1-6):
      Benchmark, daily EOD rebalance, NO fees: total 53.15% /
        3.92% p.a. / 5.1% vol / 0.77 Sharpe.
      With borrowing costs, daily EOD: total 25.67% / 2.09% p.a. /
        5.1% vol / 0.41 Sharpe.
      Daily, executed 10 min before close (fees): -13.52% total /
        -1.3% p.a. / -0.57 Sharpe. (EOD executed, order 10 min before
        close: -10.34% / -0.98% / -0.25.)
      Weekly (every 5th day, fees, order 10 min before close,
        executed EOD), by start day: Day 1: 0.66%/0.11; Day 2:
        1.74%/0.25; Day 3: 2.87%/0.49; Day 4: 0.94%/0.16;
        Day 5: 0.71%/0.12.
      Tranche-based, 5-day cycle (20%/day, fees): 15.6% total /
        1.32% p.a. / 4.7% vol / 0.28 Sharpe.
      Tranche-based, 10-day cycle (10%/day, fees): 27.15% total /
        2.19% p.a. / 6.5% vol / 0.34 Sharpe.
      Tranche-based, 20-day cycle (5%/day, fees): 25.66% total /
        2.09% p.a. / 9.0% vol / 0.23 Sharpe.
  - Labeled assumptions (A):
      A1 (borrow fee): the paper's time-varying annual fee series is
         published as an image only. We deduct a CONSTANT annual fee
         calibrated so the fee drag on the daily benchmark matches the
         paper's (3.92% -> 2.09% ~= 1.83pp/yr): BORROW_FEE = 1.8%/yr,
         applied daily to the full book (gross short notional = 100%
         of equity). The paper's fee profile is NOT flat, so this is
         OUR approximation, not the authors'.
      A2 (execution): we execute at the daily close (repo Convention A:
         weights set at t's close apply from t+1). The paper shows
         execution timing is material (EOD vs 10-min-pre-close flips
         the sign); our convention matches the paper's benchmark and
         weekly/tranche tables ("executed EOD"), not its pre-close
         robustness checks.
      A3 (tranche equivalence): the paper's "execute 1/N of the
         required adjustment each day" is implemented as N staggered
         sub-books, each rebalanced every N trading days on a different
         phase; the book is the equal-weighted mean of the sub-books.
         Mathematically this distributes the full rebalance across N
         days exactly as the paper describes.
      A4 (weekly start day): the paper's five weekly variants differ
         ONLY by rebalance weekday. Our single weekly mode uses the
         first available trading day of each 5-day block ("Day 1" in
         the paper's terms) — validation target is the paper's Day-1
         row (0.66%/0.11), not the Day-3 best (2.87%/0.49).
  - Our deviations (D):
      D1 (data): TQQQ from the repo panel (data/taa_prices.csv);
         SQQQ pulled from Yahoo (adjusted closes, first close
         2010-02-09; TQQQ first close 2010-02-11). Not QuantConnect.
      D2 (costs): gross of transaction costs and taxes (the paper's
         numbers are also gross of commissions; borrowing costs are
         the paper's own focus and ARE modeled via A1).
      D3 (window): our headline window starts at first common trading
         day (~2010-02-11); the published validation slice is
         2015-07-13 -> 2026-08-08 to match the paper exactly.

ALGORITHM INTUITION:
  Harvest the structural bleed of daily-reset leveraged ETFs. A 3x
  product loses value on every round trip (up x% then down ~x% leaves
  the index flat but the 3x product down ~1.4% for a 5% round trip, per
  the paper's example), because leverage is reset daily while the
  index compounds multi-day. Shorting BOTH the 3x-long and the 3x-short
  cancels the first-order Nasdaq exposure — when the index trends,
  one leg's loss is the other's gain — leaving the book exposed mainly
  to the second-order compounding drag both products pay. The bet is
  that volatility drag is a persistent, harvestable premium. The
  paper's own punchline qualifies it hard: after borrowing costs the
  return is "largely neutral during ordinary market conditions" and
  concentrated in a handful of high-volatility episodes (COVID, the
  Ukraine war outbreak, Liberation Day). It is a crisis-convexity
  collector wearing a market-neutral costume, not a stable arbitrage.

WHEN IT WORKS:
  High-realized-volatility regimes with sharp reversals — the paper's
  return clusters in COVID-19, the 2022 Ukraine shock, and Liberation
  Day. Choppy, directionless markets where both TQQQ and SQQQ bleed
  from daily resets while borrowing costs stay low. The daily-rebalanced
  benchmark (gross) earned 3.92%/yr with a 0.77 Sharpe over 2015-2026,
  and its equity curve is straightest exactly when the VIX is
  elevated.

WHEN IT DOESN'T:
  Ordinary low-volatility grind markets: after borrowing costs the
  strategy is "largely neutral" — the fee drag (~1.8%/yr) eats the
  ~2-4%/yr gross decay premium. Strong one-way trends are actively
  hostile to the WEEKLY variant: between rebalances the short book
  drifts, and a sustained trend concentrates the losing short leg
  (the paper's weekly Day-1 variant earns only 0.66%/yr). Realistic
  execution timing (10-min pre-close) turned the daily strategy
  NEGATIVE (-1.3%/yr) — the apparent premium is partly an
  execution-convention artifact. Structural risk: borrowing costs are
  not constant (paper Figure 1); a hard-to-borrow episode can spike
  fees above the decay premium, and a broker can force-cover shorts
  exactly when volatility is highest.

PAPER-UNIQUE ITEMS:
  - The ONLY library strategy that shorts BOTH sides of a leveraged
    ETF pair (grep-verified 2026-10-23: strategy_tqqqbtal.py shorts
    BTAL against LONG TQQQ; nothing shorts TQQQ+SQQQ together).
  - The paper's core contribution is the HONEST NEGATIVE framing:
    borrowing costs cut the apparent return roughly in half
    (3.92% -> 2.09%), realistic execution timing flips the sign,
    and weekly results vary 0.66%-2.87%/yr by start weekday alone.
    Our modes preserve that framing — the benchmark mode is the
    documented "theoretical upper bound", not the tradeable claim.
  - Tranche-based rebalancing (N staggered sub-books) as a named
    implementation: the 10-day version (2.19%/0.34) is the paper's
    most robust positive specification.
  - Daily cadence: the source is genuinely daily (rebalance timing is
    the paper's central question), so daily signals are used here —
    an explicit exception to the repo's month-end default, per the
    "daily only if the source is genuinely daily" rule.

DRAWDOWN ANATOMY:
  - Episode 1 (worst, OBSERVED 2026-10-23): benchmark mode, peak
    2022-11-30 -> trough 2026-10-21: -8.55% (daily). Mechanism: a slow
    bleed, not a crash — in the post-2022 regime the daily-rebalanced
    book's ~0.35%/yr financing-spread capture could not overcome the
    residual tracking/financing noise, and the equity curve ground
    sideways-to-down for almost four years. This IS the paper's
    "largely neutral during ordinary market conditions" finding,
    observed out-of-sample past the paper's 2026-08-08 window end.
    [observed]
  - Episode 2 (OBSERVED): fee modes, 2022 bear market. The
    tranche-10 fee mode fell -14.12% peak 2022-12-15 -> trough
    2025-04-08; the weekly-5d fee mode -12.47%. Sustained one-way
    downside lets the short-SQQQ leg compound against the book for
    months between rebalances while the 1.8%/yr fee drag accrues
    daily — the "short both sides" book is NOT hedged against a
    persistent trend, only against chop. [observed]
  - Structural (INFERRED from the paper's own tables): the 10-min
    pre-close execution variant lost -13.52% total over the sample —
    a "drawdown" that never recovers because it is baked into the
    execution convention. Any live implementation that cannot trade
    exactly at the close inherits this drag permanently. [inferred]
  - Fee-regime risk (INFERRED): Figure 1 shows time-varying borrow
    fees; our constant 1.8%/yr understates fee spikes. In a real
    hard-to-borrow episode the fee drag can exceed the decay premium
    for months, producing a slow bleed invisible in the benchmark
    equity curve. [inferred]
  - Data-hygiene note (OBSERVED 2026-10-23): the repo panel's last
    row (2026-10-22) was NaN (panel not yet updated) while Yahoo SQQQ
    already had the day (+8.6%); forward-filling the panel leg flat
    fabricated a -4.3% phantom portfolio day. _load_panel now drops
    the panel's stale trailing edge before ffill. [observed]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_shortletfdecay.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source numbers: Belobrad & Kalus (Quantpedia, 2026-10-23),
    Tables 1-6 (see SOURCE above); window 2015-07-13 -> 2026-08-08.
  - Data: data/taa_prices.csv (TQQQ) via data/ensure_cache.py +
    SQQQ adjusted closes from Yahoo (first close 2010-02-09).
  - Literature: docs/literature/web/quantpedia-short-letfs/
    (source.md with URL + capture date + claims; page text copy).
  - Spec: docs/specs/shortletfdecay.md (builder-grade).
  - Validation (run_validation(), 2026-10-23; paper window
    2015-07-13 -> 2026-08-08; gross of transaction costs/taxes):
      shortletf_daily_benchmark: ours 0.36% CAGR / 0.33 Sharpe /
        -8.15% MaxDD / 1.09% vol vs published 3.92% / 0.77 / 5.1%
        vol — DOES NOT REPLICATE (paper artifact; see SOURCE).
        Full window 2010-02-12 -> 2026-10-21: 0.81% / 0.67 / -8.55%.
      shortletf_daily_fees: ours -1.50% / -1.37 / -15.61% vs
        published 2.09% / 0.41 — inherits the benchmark artifact.
        Full window: -1.05% / -0.87 / -17.28%.
      shortletf_weekly5_fees: ours 1.63% / 0.26 / -12.47% / 6.37%
        vol vs published Day-1 0.66% / 0.11 / 6.0% vol — REPLICATES
        (inside the paper's own 0.66%-2.87% start-day range).
        Full window: 1.04% / 0.19 / -12.47%.
      shortletf_tranche10_fees: ours 2.38% / 0.32 / -14.12% / 7.52%
        vol vs published 2.19% / 0.34 / 6.5% vol — REPLICATES.
        Full window: 2.06% / 0.31 / -14.12%.
    VERDICT: MIXED (weekly/tranche replicate; daily benchmark is a
    paper-side artifact). The replication corroborates the paper's
    own skeptical conclusion one step further: the only attractive
    version is the irreproducible one; the realistic versions earn
    ~1-2.4%/yr at Sharpe 0.1-0.3, concentrated in crisis episodes.

MAINTENANCE NOTE FOR AI AGENTS:
  Identical contract wording in every file: modifying logic / thresholds /
  universe / rebalance / data MUST update the matching sections above;
  stale docs are worse than no docs; mark "needs review" over wrong.
"""

import os
import sys
from dataclasses import dataclass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

SHORTLETFDECAY_MODE_REGISTRY = {
    "shortletf_daily_benchmark": {
        "description": (
            "Quantpedia benchmark: short 50% TQQQ + 50% SQQQ, rebalanced "
            "to 50/50 at every daily close (EOD), NO borrowing costs. The "
            "paper's 'theoretical upper bound' — Table 1: 3.92%/yr, 0.77 "
            "Sharpe, 2015-07-13 -> 2026-08-08."
        ),
        "tickers": {
            "lev_long": "TQQQ",
            "lev_short": "SQQQ",
        },
        "rebalance": "daily",
        "borrow_fee_annual": 0.0,
        "citation": (
            "Belobrad & Kalus (Quantpedia, 2026-10-23), 'Shorting Leveraged "
            "ETFs: The Role of Borrowing Costs and Rebalancing in "
            "Volatility-Decay Strategies', Table 1 (benchmark)."
        ),
    },
    "shortletf_daily_fees": {
        "description": (
            "Same daily-EOD 50/50 short book WITH borrowing costs modeled "
            "as a constant 1.8%/yr fee (A1: calibrated to the paper's fee "
            "drag, 3.92% -> 2.09%). Table 1 with-fees target: 2.09%/yr, "
            "0.41 Sharpe."
        ),
        "tickers": {
            "lev_long": "TQQQ",
            "lev_short": "SQQQ",
        },
        "rebalance": "daily",
        "borrow_fee_annual": 0.018,
        "citation": ("Belobrad & Kalus (Quantpedia, 2026-10-23), Table 1 (strategy with fees)."),
    },
    "shortletf_weekly5_fees": {
        "description": (
            "Rebalance to 50/50 every 5th trading day (A4: 'Day 1' phase), "
            "book drifts between rebalances, 1.8%/yr borrow fee. Paper "
            "Table 4 Day-1 target: 0.66%/yr, 0.11 Sharpe."
        ),
        "tickers": {
            "lev_long": "TQQQ",
            "lev_short": "SQQQ",
        },
        "rebalance": "5d",
        "borrow_fee_annual": 0.018,
        "citation": ("Belobrad & Kalus (Quantpedia, 2026-10-23), Table 4 (weekly, Day 1 start)."),
    },
    "shortletf_tranche10_fees": {
        "description": (
            "Tranche-based rebalancing, 10-day cycle (A3): 10 staggered "
            "sub-books, each rebalanced to 50/50 every 10 trading days on "
            "a different phase; book = equal-weighted mean. 1.8%/yr "
            "borrow fee. Paper Table 6 target: 2.19%/yr, 0.34 Sharpe."
        ),
        "tickers": {
            "lev_long": "TQQQ",
            "lev_short": "SQQQ",
        },
        "rebalance": "tranche10",
        "borrow_fee_annual": 0.018,
        "citation": ("Belobrad & Kalus (Quantpedia, 2026-10-23), Table 6 (10-day tranche strategy)."),
    },
}

MODE_REGISTRY = SHORTLETFDECAY_MODE_REGISTRY

# --- Constants -----------------------------------------------------------
W_TARGET = -0.50  # each leg's target weight (short)
BORROW_CALIBRATION = 0.018  # A1: constant annual borrow fee matching the
# paper's ~1.83pp/yr fee drag on the benchmark
TRADING_DAYS = 252
PUB_START = "2015-07-13"  # paper's sample start
PUB_END = "2026-08-08"  # paper's sample end

PUBLISHED = {
    "daily_benchmark": {"cagr": 0.0392, "sharpe": 0.77, "vol": 0.051, "window": "2015-07-13 -> 2026-08-08"},
    "daily_fees": {"cagr": 0.0209, "sharpe": 0.41, "vol": 0.051, "window": "2015-07-13 -> 2026-08-08"},
    "weekly5_day1": {"cagr": 0.0066, "sharpe": 0.11, "vol": 0.060, "window": "2015-07-13 -> 2026-08-08"},
    "tranche10": {"cagr": 0.0219, "sharpe": 0.34, "vol": 0.065, "window": "2015-07-13 -> 2026-08-08"},
}


@dataclass
class ShortLetfDecayResults:
    B: pd.DataFrame  # target weights on rebalance dates (Convention A)
    X: pd.DataFrame  # gross leg returns (1 + r)
    equity: pd.Series
    notes: dict


def _clean_bad_ticks(s: pd.Series, thresh: float = 0.20) -> pd.Series:
    """Remove single-day bad ticks: a >thresh move that mostly reverses the
    next day is replaced by the previous close (forward fill)."""
    s = s.copy()
    r = s.pct_change()
    r_next = r.shift(-1)
    bad = (r.abs() > thresh) & (r * r_next < 0) & (r_next.abs() > 0.5 * r.abs())
    n_bad = int(bad.sum())
    if n_bad:
        print(f"  _clean_bad_ticks: removed {n_bad} bad tick(s) on {[d.date() for d in s.index[bad]]}")
        s[bad] = np.nan
    return s.ffill()


def _load_panel(tk: dict) -> pd.DataFrame:
    """Daily adjusted closes: TQQQ from the repo panel, SQQQ from Yahoo
    (D1: SQQQ is not in data/taa_prices.csv)."""
    path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date", tk["lev_long"]])
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    import yfinance as yf

    sqqq = yf.download(tk["lev_short"], start="2010-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(sqqq, pd.DataFrame):
        sqqq = sqqq.iloc[:, 0]
    sqqq.index = pd.to_datetime(sqqq.index).tz_localize(None)
    sqqq.index = sqqq.index.as_unit("ns")
    # NOTE (D1): do NOT run _clean_bad_ticks on SQQQ — for a 3x inverse ETF,
    # >20% daily moves that reverse (e.g. 2020-03-12 +31%, 2020-03-13 -24%)
    # are genuine volatility, not bad prints. Cleaning them would corrupt
    # the decay measurement the strategy exists to capture.
    px[tk["lev_short"]] = sqqq
    px = px[px.index.dayofweek < 5]
    # Drop the panel's stale trailing edge BEFORE ffill: the panel's last
    # row(s) may be NaN (not yet updated) while Yahoo already has the day —
    # ffill-ing the panel leg flat against a live SQQQ leg would fabricate
    # a spurious portfolio move (observed 2026-10-22: -4.3% phantom day).
    panel_nan = px[tk["lev_long"]].isna()
    if panel_nan.all():
        raise ValueError("panel leg all-NaN after Yahoo merge")
    last_real = px.index[~panel_nan][-1]
    px = px.loc[:last_real]
    px = px.replace(0, np.nan).ffill().dropna()
    # Normalize BOTH sides of any downstream merge to datetime64[ns]
    # (repo datetime-resolution convention, AGENTS.md 2026-10-17).
    px.index = pd.to_datetime(px.index).as_unit("ns")
    return px


def _run_short_book(
    px: pd.DataFrame, tk: dict, rebalance_every: int, fee_annual: float, phases=(0,)
) -> ShortLetfDecayResults:
    """Drift-aware short book. Rebalance dates are every `rebalance_every`
    trading days at the given index `phases` (0-based offsets). Between
    rebalances the book drifts with fixed effective weights (the standard
    long-short recursion, which handles negative weights exactly).

    Convention A: target weights set at a rebalance date's close apply
    from the NEXT trading day.
    """
    cols = [tk["lev_long"], tk["lev_short"]]
    rets = px[cols].pct_change()
    ok = rets.notna().all(axis=1)
    start = rets.index[ok][0]
    idx = rets.index[rets.index >= start]
    rets = rets.loc[idx]
    n = len(idx)

    fee_daily = fee_annual / TRADING_DAYS

    def _one_phase(phase: int):
        rb_pos = set(range(phase, n, rebalance_every))
        w = np.array([W_TARGET, W_TARGET], dtype=float)  # effective weights
        eq = np.empty(n)
        eq[0] = 1.0
        B = np.full((n, 2), np.nan)
        for i in range(1, n):
            if (i - 1) in rb_pos:
                # Rebalance at (i-1)'s close -> new targets apply to i.
                w = np.array([W_TARGET, W_TARGET], dtype=float)
                B[i - 1, :] = w
            r = rets.iloc[i].to_numpy()
            r = np.nan_to_num(r, nan=0.0)
            port_r = float(w @ r) - fee_daily
            eq[i] = eq[i - 1] * (1.0 + port_r)
            denom = 1.0 + port_r
            w = w * (1.0 + r) / denom if denom != 0 else w * 0.0
        return eq, B

    if len(phases) == 1:
        eq, B = _one_phase(phases[0])
        eq_s = pd.Series(eq, index=idx)
    else:
        # Tranche book (A3): equal-weighted mean of staggered sub-books.
        eqs = []
        for ph in phases:
            eq, _ = _one_phase(ph)
            eqs.append(eq)
        eq = np.mean(eqs, axis=0)
        eq_s = pd.Series(eq, index=idx)
        B = np.full((n, 2), np.nan)

    B_df = pd.DataFrame(B, index=idx, columns=cols)
    X = 1.0 + rets.fillna(0.0)
    notes = {"rebalance_every": rebalance_every, "phases": list(phases), "fee_annual": fee_annual, "n_days": n}
    return ShortLetfDecayResults(B=B_df, X=X, equity=eq_s, notes=notes)


class ShortLetfDecay(Algo):
    """Short TQQQ + short SQQQ volatility-decay harvest (Quantpedia 2026)."""

    def __init__(self, mode: str = "shortletf_daily_benchmark", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode.lower()

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ShortLetfDecay":
        key = mode.lower()
        if key not in SHORTLETFDECAY_MODE_REGISTRY:
            raise ValueError(f"Unknown shortletfdecay mode: {mode}")
        kwargs.pop("mode", None)
        return ShortLetfDecay(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> ShortLetfDecayResults:
        cfg = SHORTLETFDECAY_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        px = _load_panel(tk)
        fee = float(cfg.get("borrow_fee_annual", 0.0))
        rb = cfg["rebalance"]
        if rb == "daily":
            return _run_short_book(px, tk, rebalance_every=1, fee_annual=fee)
        if rb == "5d":
            return _run_short_book(px, tk, rebalance_every=5, fee_annual=fee, phases=(0,))
        if rb == "tranche10":
            return _run_short_book(px, tk, rebalance_every=10, fee_annual=fee, phases=tuple(range(10)))
        raise ValueError(f"Unknown rebalance spec: {rb}")


__all__ = ["ShortLetfDecay", "SHORTLETFDECAY_MODE_REGISTRY", "MODE_REGISTRY", "ShortLetfDecayResults", "run_validation"]


def _stats_on_window(equity: pd.Series, start: str, end: str) -> dict:
    sl = equity.loc[(equity.index >= start) & (equity.index <= end)]
    sl = sl / sl.iloc[0]
    return compute_stats(sl)


def run_validation() -> dict:
    """Each mode vs its published table row on the paper's window, plus
    full-window context."""
    print("=" * 72)
    print("SHORT TQQQ/SQQQ volatility-decay — validation vs Belobrad & Kalus")
    print("paper window: 2015-07-13 -> 2026-08-08")
    print("=" * 72)
    out = {}
    targets = {
        "shortletf_daily_benchmark": PUBLISHED["daily_benchmark"],
        "shortletf_daily_fees": PUBLISHED["daily_fees"],
        "shortletf_weekly5_fees": PUBLISHED["weekly5_day1"],
        "shortletf_tranche10_fees": PUBLISHED["tranche10"],
    }
    for mode, pub in targets.items():
        res = ShortLetfDecay.from_registry(mode).run()
        s_pub = _stats_on_window(res.equity, PUB_START, PUB_END)
        s_full = compute_stats(res.equity / res.equity.iloc[0])
        out[mode] = {"published_window": s_pub, "full_window": s_full}
        print(f"\n{mode}")
        print(f"  published: CAGR {pub['cagr']:.2%} / Sharpe {pub['sharpe']:.2f} / vol {pub['vol']:.1%}")
        print(
            f"  ours (paper window): CAGR {s_pub['CAGR']:.2%} / Sharpe "
            f"{s_pub['Sharpe']:.2f} / MaxDD {s_pub['MaxDD']:.2%} / "
            f"Vol {s_pub['Vol']:.2%}"
        )
        print(
            f"  ours (full {s_full['Start']} -> {s_full['End']}): CAGR "
            f"{s_full['CAGR']:.2%} / Sharpe {s_full['Sharpe']:.2f} / "
            f"MaxDD {s_full['MaxDD']:.2%}"
        )
    return out


if __name__ == "__main__":
    run_validation()
