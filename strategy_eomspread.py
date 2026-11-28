#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
END-OF-MONTH IYR-SPY SPREAD — Quantpedia (Dujava, ~Oct 2025).

Long real estate (IYR), short broad equities (SPY), held ONLY during the
last 3 trading days of each calendar month. Positions are opened at the
close of the 4th-to-last trading day and closed at the close of the last
trading day. The same calendar window is documented for the value-growth
spread (long IVE, short IVW), but only the IYR-SPY leg gets a traded
strategy section in the article. Quarter-ends (Mar/Jun/Sep/Dec) show the
largest spikes; only Feb/Jul/Oct have a negative spread on average.

Published (article performance table, IYR-SPY strategy, longest sample
to Aug 2025, annualised): Performance 3.27%, Volatility 5.43%,
Sharpe 0.60, MaxDD -12.93%, Calmar 0.25 — while invested only
~36 trading days per year.

SOURCE:
  - Blog: Quantpedia, Cyril Dujava, "The End-Of-Month Effect in
    Value-Growth and Real-Estate-Equity Spreads", ~2 Oct 2025.
    https://quantpedia.com/the-end-of-month-effect-in-value-growth-and-real%E2%80%91estate-equity-spreads/
    (read in full 2026-10-27; performance-table image verified
    directly: 3.27% / 5.43% / 0.60 / -12.93% / 0.25.)
  - Replication status: FAITHFUL RECONSTRUCTION of the article's
    stated traded rule (long IYR / short SPY, last 3 trading days,
    open at the 4th-to-last close, close at the last close). The
    IVE-IVW leg uses the identical window, which the article
    documents descriptively but does not trade.
  - What was implemented: dollar-neutral spread (100% long leg /
    100% short leg, no leverage); held days = last 3 trading days
    of each calendar month in the trading-day panel; quarter-end
    mode restricts to Mar/Jun/Sep/Dec closes; IVE-IVW mode swaps
    the pair. Daily spread return = r_long - r_short on held days,
    0 otherwise. Sample starts at the first date both legs of the
    pair have closes (IYR inception Jun 2000 for the headline leg).
  - Deviations: (D1) Data is Yahoo adjusted closes
    (data/taa_prices.csv) vs the article's EODHD prices; adjusted
    closes include dividends, the article's treatment is
    unspecified. (D2) NO borrow cost on the short leg and NO
    transaction costs — the article models neither and states only
    that returns "survive conservative transaction-cost and
    slippage assumptions" without giving numbers; a live short in
    SPY pays borrow (small for SPY, but nonzero) and each month is
    a round trip, so gross figures here are an upper bound.
    (D3) Sample runs through the panel end (2026-10-26) while the
    article ends Aug 2025; validation stats are reported for the
    article window (through 2025-08-29) separately from the full
    window. (D4) A held day on which either leg lacks a close
    contributes 0 that day (counted as n_missed); such days are
    rare (IYR/SPY/IVE/IVW are liquid ETFs with near-complete
    panels).
  - Validation (article window, to Aug 2025 — this build, Yahoo
    adjusted closes, run 2026-10-27): headline eom_iyrspx CAGR
    3.85% / ann. mean 3.95% / vol 5.77% / Sharpe 0.684 / MaxDD
    -12.90% / Calmar 0.30 vs published 3.27% / 5.43% / 0.60 /
    -12.93% / 0.25 — MaxDD reproduced almost exactly; return and
    Sharpe ~0.6pp / 0.08 higher, plausibly from adjusted (dividend-
    inclusive) closes vs the article's EODHD prices. Full window
    (to 2026-10-26): 3.47% / 0.612 / -12.90%. Quarter-end-only:
    1.81% / 0.565 / -6.23% (article window). IVE-IVW leg: 1.39% /
    0.383 / -24.23% — positive but much weaker and far deeper.

ALGORITHM INTUITION:
  Institutional flows cluster at reporting dates: window-dressing,
  benchmark alignment, month-end rebalancing and creation/
  redemption imbalances push money into or out of interest-rate-
  sensitive ETFs (value, REITs) in the last days of the month.
  REITs (IYR) are duration- and mortgage-sensitive, so transient
  month-end pressure on term yields and mortgage liquidity moves
  IYR relative to the broad market (SPY) in a repeatable,
  short-lived dislocation. The trade is a pure calendar spread:
  it holds the dislocation for exactly 3 days a month and is flat
  the other ~86% of the time, so its return is a sequence of
  small, mostly independent monthly bets rather than a market
  exposure.

WHEN IT WORKS:
  Month-ends and especially quarter-ends (Mar/Jun/Sep/Dec), when
  reporting-window flows are largest — the article's histograms
  show the biggest IYR-SPY spikes on quarter-end closes.
  Flight-to-safety episodes that favour defensive, income-producing
  assets (REITs) over broad equities. As a diversifier: the
  strategy is invested ~14% of days, so its return stream is
  nearly uncorrelated with buy-and-hold by construction.

WHEN IT DOESN'T:
  Feb/Jul/Oct, the only three calendar months with a negative
  average spread in the article's decomposition — the edge is
  seasonal within the seasonal. Months where month-end flows
  reverse (e.g. sharp risk-off moves that hit rate-sensitive
  REITs harder than the broad market). Any regime in which
  institutional month-end flows attenuate (the anomaly is a
  flow artefact, not a risk premium, so it can decay without a
  compensating return). Short-leg borrow or financing stress:
  the backtest assumes frictionless shorting.

PAPER-UNIQUE ITEMS:
  - Universe: IYR (long) vs SPY (short); IVE (long) vs IVW
    (short) for the value-growth leg.
  - Window: last 3 trading days of each calendar month (D-3 to
    D-1); entry at the close of the 4th-to-last trading day
    (D-4), exit at the close of the last trading day (D-1).
  - Quarter-end concentration: Mar/Jun/Sep/Dec closes show the
    largest spikes; Jan/Apr/Jul/Oct (month-ends at the start of
    a quarter) the smallest.
  - Calendar-month decomposition: only Feb, Jul, Oct negative
    on average for the spread.
  - Sizing: dollar-neutral spread, no leverage stated; invested
    ~36 days/year (~14% of trading days).
  - Article sample: longest available per ETF to Aug 2025.

DRAWDOWN ANATOMY (this build — observed; article window to Aug 2025
  unless noted):
  - Worst (headline eom_iyrspx, OBSERVED): peak 28 Jan 2009 ->
    trough 30 Mar 2009, -12.90% (published -12.93%). Grinding-bear
    episode: the Feb 2009 window alone lost -3.64% and Mar 2009
    kept falling — at the GFC trough, REITs (the long leg) fell
    harder than the broad market into month-end, exactly inverting
    the spread's premise. Mechanism: the strategy's edge assumes
    month-end flows favour rate-sensitive REITs; in a real-estate-led
    crisis the flow reverses and the long leg is the weak one.
    Recovered by 28 Sep 2009 (~6 months).
  - Worst single window (OBSERVED): Feb 2020, -4.14% — the COVID
    crash leg: IYR collapsed into the Feb month-end while SPY fell
    less, a one-window flash-crash-type loss. Next worst: Feb 2009
    -3.64%, May 2003 -3.02%. Single-window losses are capped by
    the 3-day hold, but a -4% month is ~1.3x the average annual
    return, so a bad quarter can erase a year.
  - Value-growth leg (eom_iveivw, OBSERVED): far more fragile —
    MaxDD -24.23%, peak 30 Dec 2016 -> trough 29 Jul 2022, NOT
    recovered within the article window. A slow grind, not a crash:
    years of growth beating value at month-ends compounded into a
    5.5-year drawdown. Lesson: the IVE-IVW leg carries the same
    calendar window but a structurally weaker, slower-decaying
    edge; it is a diversifier at best, not a headline.
  - Quarter-end mode (OBSERVED): MaxDD only -6.23% — the
    quarter-end filter halves the drawdown while keeping 69.8%
    win rate, because it skips the weaker non-quarter windows
    (notably Feb) that generate most of the losing months.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row proposed in the
    2026-10-31 promotion package; the shared file itself is updated
    by the coordinator, not by this promotion).
  - Strategy-specific: run
    `python3 strategy_eomspread.py`
    (per-mode CAGR / annualised mean / Sharpe / MaxDD / Calmar
    for the article window to Aug 2025 and the full window, plus
    invested-day ratio, window win rate, trade count).
  - Full-library run context: Oct 31, 2026 post-split run
    (data_as_of 2026-10-30, data/final_summary_report.csv,
    RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined).
    NOTE: eomspread was still sandbox-only when that run executed,
    so its modes are not in that CSV; the standalone validation
    numbers in SOURCE above are authoritative until the next full
    run includes this strategy.
  - Spec: docs/specs/eomspread.md.
  - Literature: docs/literature/web/eom-iyr-spy-spread/
    (source.md + article text capture + performance-table and
    equity-curve PNGs; no full-page PDF — see the gap note in the
    spec's Literature section).
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes;
    registered builder pull_taa_prices.py).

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

_HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: the repo root is this file's own directory (the sandbox copy
# used two dirname() levels because it lived in research/sandbox/).
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.11): the runner downloads only yahoo +
# fmp names; fred series come from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IYR", "SPY", "IVE", "IVW"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

TICKERS = ["IYR", "SPY", "IVE", "IVW"]
# Article sample ends Aug 2025 (last trading day of the month).
ARTICLE_END = "2025-08-29"
QTR_MONTHS = {3, 6, 9, 12}

MODE_REGISTRY = {
    "eom_iyrspx": {
        "label": "Long IYR / short SPY, last 3 trading days, all months (headline)",
        "long": "IYR",
        "short": "SPY",
        "quarter_only": False,
    },
    "eom_iyrspx_qtr": {
        "label": "Long IYR / short SPY, last 3 trading days, quarter-ends only",
        "long": "IYR",
        "short": "SPY",
        "quarter_only": True,
    },
    "eom_iveivw": {
        "label": "Long IVE / short IVW, last 3 trading days, all months (value-growth leg)",
        "long": "IVE",
        "short": "IVW",
        "quarter_only": False,
    },
}

_CACHE = {}


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    # Registered cache (data/ensure_cache.py: "taa_prices.csv" ->
    # pull_taa_prices.py); no-op returning data/taa_prices.csv while the
    # file exists and is non-empty, loud failure otherwise.
    path = ensure_cache("taa_prices.csv")
    if path is None or not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[eomspread] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date"] + TICKERS, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[df.notna().any(axis=1)]  # drop all-NaN rows (weekends)
    _CACHE["px"] = df
    return df


def _held_days(px, quarter_only):
    """Boolean mask: True on the last 3 trading days of each month.

    Trading days are the panel index itself, so a month whose last
    trading day is e.g. the 29th still counts that day as 'last'.
    The position is opened at the close of the 4th-to-last trading
    day, so the returns earned are those of D-3, D-2, D-1 — exactly
    the last three index entries of each month. Calendar-known ex
    ante, so no lookahead.
    """
    held = pd.Series(False, index=px.index)
    groups = px.index.to_series().groupby([px.index.year, px.index.month])
    for (_y, m), idx in groups:
        if quarter_only and m not in QTR_MONTHS:
            continue
        held.loc[idx.index[-3:]] = True
    return held


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series).

    Dollar-neutral spread: r_long - r_short on held days, 0 on flat
    days. Returns are computed per leg on its valid closes only and
    reindexed to the panel; a held day missing either leg contributes
    0 (counted in attrs['n_missed']).
    """
    cfg = MODE_REGISTRY[mode]
    px = _load()
    long, short = cfg["long"], cfg["short"]
    pair = px[[long, short]]
    # Sample starts at the first date both legs have closes.
    start = pair.dropna().index.min()
    held = _held_days(px, cfg["quarter_only"])
    rets = pd.DataFrame({t: px[t].dropna().pct_change(fill_method=None) for t in (long, short)})
    spread = (rets[long] - rets[short]).reindex(px.index)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = spread[held].fillna(0.0)
    daily = daily.loc[start:]
    held = held.loc[start:]
    # Missed held days counted only inside the traded sample (pre-start
    # NaNs are not missed trades — the pair did not exist yet).
    missed = held & spread.loc[start:].isna()
    # Per-window (per-month) stats.
    win_rets = daily[held].groupby([daily[held].index.year, daily[held].index.month]).sum()
    daily.attrs["start"] = str(start.date())
    daily.attrs["invested_ratio"] = float(held.mean())
    daily.attrs["n_windows"] = int(len(win_rets))
    daily.attrs["win_rate"] = float((win_rets > 0).mean()) if len(win_rets) else np.nan
    daily.attrs["n_missed"] = int(missed.sum())
    daily.attrs["avg_window_ret"] = float(win_rets.mean()) if len(win_rets) else np.nan
    return daily


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    ann_mean = r.mean() * 252
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = ann_mean / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
    }


class EomspreadAlgo(Algo):
    """Algo-subclass wrapper (root strategy; SELF_LOADING — it loads its
    own panel from data/taa_prices.csv, so the runner's panel is bypassed
    via Algo.prepare_panel)."""

    SELF_LOADING = True

    def __init__(self, mode="eom_iyrspx", _cfg=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown eomspread mode: {mode}")
        self.mode = mode
        # Copy, never alias, the registry config so per-instance use
        # cannot mutate the shared registry.
        self.cfg = _cfg if _cfg is not None else MODE_REGISTRY[mode].copy()

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown eomspread mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        return EomspreadAlgo(mode=mode, _cfg=cfg, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("EomspreadResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (Nov 1 run: all 3 modes skipped
        # with AttributeError). These modes have no weights panel in the
        # runner's sense, so B/X carry the mode's own return series on a
        # single synthetic sleeve: runner returns then equal rets (its
        # day-0 row drops via shift, as for every strategy). SYNTH is a
        # representation, not a holding: turnover/tax stats derived from
        # constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        out.invested_ratio = rets.attrs.get("invested_ratio", np.nan)
        out.n_windows = rets.attrs.get("n_windows", 0)
        out.win_rate = rets.attrs.get("win_rate", np.nan)
        out.n_missed = rets.attrs.get("n_missed", 0)
        out.avg_window_ret = rets.attrs.get("avg_window_ret", np.nan)
        out.start = rets.attrs.get("start", "")
        return out


def run_mode(mode):
    return EomspreadAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("END-OF-MONTH IYR-SPY SPREAD — Quantpedia (Dujava, Oct 2025)")
    print("Published (IYR-SPY, to Aug 2025, annualised): Perf 3.27%  vol 5.43%")
    print("  Sharpe 0.60  MaxDD -12.93%  Calmar 0.25  (invested ~36 d/yr)")
    print("  Gross of borrow cost on the short leg and transaction costs.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        art = res.returns.loc[:ARTICLE_END]
        st_art = _stats(art)
        st_full = _stats(res.returns)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  start {res.start}  invested {res.invested_ratio * 100:4.1f}%  "
            f"windows {res.n_windows}  win rate {res.win_rate * 100:5.1f}%  "
            f"avg window {res.avg_window_ret * 100:+.3f}%  missed days {res.n_missed}"
        )
        print(f"  ARTICLE window (to {ARTICLE_END}): N={st_art['n']:5d}d  " + _fmt(st_art))
        print(f"  FULL window (to panel end):      N={st_full['n']:5d}d  " + _fmt(st_full))
    print("\nDone.")


if __name__ == "__main__":
    main()
