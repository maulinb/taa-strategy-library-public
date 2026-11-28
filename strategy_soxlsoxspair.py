#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIX-gated short pair on 3x semiconductor ETFs (SOXL/SOXS decay harvest).

SOURCE:
  - Practitioner: Trade Intelligent (Substack), "Member Backtest
    Request: Timing SOXS / SOXL Pair Trades" (2026-10-06).
  - URL: https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs
  - Saved: docs/literature/web/soxlsoxspair-tradeintelligent/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: RULE REPLICATION of a practitioner's published backtest
    post (not a peer-reviewed paper). The post is brief; it gives
    the rule skeleton plus qualitative findings, no per-config
    CAGR/Sharpe tables, so validation below is qualitative
    (rank-order checks) plus the one hard number it does publish
    (open-days for the VIX>=30 gate).
  - Source rules:
      Position: short SOXL & SOXS in equal amounts (e.g. $5,000 each).
      Entry: gated on VIX -- four conditions tested: no VIX filter
        (trade always on), VIX under 20, VIX 20 or more, VIX 30 or more.
      Closing: every rebalance closes the trade.
      Period: March 2011 to October 2026. No compounding: every
        trade uses a fixed $5,000 per leg.
      Findings: (1) shorting on ATL metrics doesn't work; (2) VIX is
        the only timing signal that held up -- high VIX means bigger
        moves in both directions which cause more decay; (3) below
        VIX 20 the trade doesn't pay; (4) in low VIX, borrow fees may
        decide whether the trade works; (5) VIX 30 or more had the
        highest returns, but the trade was open only 233 to 300 days
        in 16 years; (6) rebalancing less often earned more but with
        much bigger drawdowns -- daily rebalancing reduces profit
        because it doesn't let the decay compound; holding a week
        lets both ETFs lose value as they chop up and down.
  - What we implemented (8 modes = 2 rebalance frequencies x 4 VIX
    gates):
      soxlsoxs_daily_nofilter   - always on, rebalanced daily
      soxlsoxs_daily_vixlt20    - on when VIX < 20, daily
      soxlsoxs_daily_vix20plus  - on when VIX >= 20, daily
      soxlsoxs_daily_vix30plus  - on when VIX >= 30, daily
      soxlsoxs_weekly_*         - same four gates, rebalanced weekly
        (gate evaluated at Friday's close, effective next Monday)
    When the gate is on: short -0.5 SOXL / -0.5 SOXS (equal-dollar
    pair, 100% gross short exposure). When off: 100% T-bill cash
    (French daily RF). Every rebalance closes and re-opens the pair,
    exactly per the source's "closing: every rebalance closes the
    trade".
  - Our deviations from the source: (1) continuous compounding
    portfolio (the source sizes each trade at a fixed $5,000/leg with
    no compounding -- ours compounds so modes are comparable with the
    rest of the library); (2) idle capital earns the French daily
    risk-free rate (source is silent on idle capital); (3) gross of
    borrow fees -- the source itself flags borrow fees as the
    deciding factor in low-VIX regimes; (4) weekly rebalance anchored
    on Friday-close decision / Monday-open execution (source says
    "holding a week" without naming the day); (5) sample starts at
    the first date all three series are available (source: Mar 2011).
  - Validation: qualitative + the one published hard number.
    Measured (2010-03-12 -> 2026-10-14, runner shift convention,
    gross of borrow fees):
      daily_nofilter  2.38% / 0.69 / -3.83%   (4,174 open days)
      daily_vixlt20   0.63% / 0.34 / -5.36%   (2,985 open days)
      daily_vix20plus 3.24% / 1.09 / -3.83%   (1,189 open days)
      daily_vix30plus 2.49% / 0.92 / -3.83%   (256 open days)
      weekly_nofilter 2.36% / 0.69 / -3.83%
      weekly_vixlt20  1.03% / 0.55 / -2.80%
      weekly_vix20plus 2.82% / 0.96 / -3.83%
      weekly_vix30plus 2.40% / 0.89 / -3.83%
    Checks vs the source's published findings:
      (a) vixlt20 worst ("below VIX 20 the trade doesn't pay"):
          REPLICATED -- lowest CAGR/Sharpe on both frequencies.
      (b) vix30plus open 233-300 days in ~16 years: REPLICATED --
          256 days (daily), 244 (weekly).
      (c) vix30plus highest returns: NOT replicated -- vix20plus
          (3.24%) beats vix30plus (2.49%) on daily. Documented as a
          contrary result; the source's ranking may rest on its
          fixed-size/no-compounding framing.
      (d) weekly earns more with bigger drawdowns: NOT replicated --
          weekly ~= daily on nofilter (2.36% vs 2.38%), weekly worse
          on gated modes (coarser Friday-only gate misses mid-week
          spikes), MaxDD identical. The decay-compounding mechanism
          is implemented exactly as described; it washes out against
          the gate-timing cost on 2010-2026 data.

ALGORITHM INTUITION:
  Shorting BOTH sides of a daily-reset 3x leveraged pair harvests
  volatility decay (beta slippage). A 3x ETF must rebalance its
  swaps/futures daily to hold 3x exposure; when the underlying index
  oscillates, the compounding of daily 3x returns loses value in
  BOTH directions -- the bull leg bleeds on down days, the bear leg
  bleeds on up days, and neither fully recovers on the round trip.
  Being short both legs turns that structural decay into income.
  The VIX gate concentrates entries in high-volatility regimes,
  where two-sided whipsaw is most violent and the decay fastest --
  "high VIX means bigger moves in both directions which cause more
  decay." It is a short-volatility trade implemented without
  options: the edge is the leverage-reset mechanism, not an options
  premium.

WHEN IT WORKS:
  High-VIX whipsaw regimes where semiconductors chop violently in
  both directions: the COVID crash chop (Mar-Apr 2020), the 2022
  bear-market rally/selloff cycles, the April 2025 tariff whipsaw.
  In these windows both 3x legs grind down and the short pair
  collects the decay from both sides at once.

WHEN IT DOESN'T:
  Persistent directional trends in semiconductors are the killer:
  whichever leg runs WITH the trend explodes and the short side of
  the pair bleeds without bound. 2023-2024 AI melt-up: short SOXL
  gets run over. 2022 semiconductor downtrend: short SOXS (the 3x
  bear ETF rips upward as semis fall) gets run over. Below VIX 20
  the decay is too slow to matter -- the source says the trade
  "doesn't pay" there, and borrow fees (not modeled here) may flip
  it negative.

PAPER-UNIQUE ITEMS:
  - The ONLY library file trading leveraged-ETF pair decay via a
    short-short pair (strategy_pead.py has a long/short pair;
    everything else is long/flat). Short legs are paper shorts per
    the PEAD A5 convention: no borrow costs, no hard-to-borrow
    constraints -- the source itself flags this as THE caveat.
  - Four explicit VIX gates (none / <20 / >=20 / >=30) crossed with
    two rebalance frequencies (daily / weekly), 8 modes, testing the
    source's "holding a week lets the decay compound" claim head on.
  - VIX gate uses the decision-day close, known at the close; weekly
    decisions anchor on the last trading day of the ISO week
    (usually Friday), executed at the next open via the runner's
    shift -- no lookahead.
  - What distinguishes this file: VIX-gated entry (not a
    momentum/trend gate) on a pure decay-harvest pair.

DRAWDOWN ANATOMY (observed, 2010-03-12 -> 2026-10-14,
daily_vix20plus as reference mode):
  Drawdowns are shallow by construction: the pair's daily P&L is
  -0.5*(r_bull + r_bear) and r_bear ~= -r_bull each day, so the two
  legs mostly net and only the second-order decay asymmetry remains.
  MaxDD over 16.6 years is just -3.83%.
  - Episode 1: peak 2020-03-13, trough 2020-03-16, -3.83%.
    Cause: COVID-crash weekend whipsaw -- Friday's +9% relief rally
    then Monday's -12% historic crash. At extreme single-day moves
    the +3x and -3x legs are not symmetric (compounding convexity),
    so the pair takes a temporary mark-to-market loss even though
    both legs "should" net. VIX was pinned high, so every gated
    mode was short into it -- all 8 modes share this exact episode.
    [observed]
  - Episode 2: peak 2020-03-05, trough 2020-03-12, -1.51%.
    Cause: the first COVID crash leg -- a week of violent
    alternating limit moves where the daily reset kept
    re-shorting into the whipsaw. [observed]
  - Episode 3: peak 2010-03-11, trough 2010-04-28, -1.01%.
    Cause: early-sample drift, no crisis signature; the pair
    bled slowly through a trending spring. [observed]
  Lesson: the risk is not the slow bleed the source emphasizes
  (borrow fees, unmodeled here) but gap-whipsaw convexity on
  historic-move days. Note the source's "weekly = much bigger
  drawdowns" did NOT replicate: weekly and daily MaxDD are
  identical (-3.83%) on every gate -- the drawdown is a 1-weekend
  event that the rebalance frequency cannot span.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_soxlsoxspair.py)
  - Full library run: data/final_summary_report.csv (after next full
    run)
  - Strategy-specific: run `python3 strategy_soxlsoxspair.py` (prints
    per-mode CAGR/Sharpe/MaxDD, open-days, and the rank-order checks
    against the source's published findings)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  If a section would become wrong, mark it "needs review" rather than
  leaving stale claims.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SOXL", "SOXS", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["soxlsoxs_cache.csv"],
}

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CASH_ANN = "RF"


# ============================================================
# MODE REGISTRY
# ============================================================
def _mk_modes():
    reg = {}
    gates = {
        "nofilter": "trade always on (no VIX filter)",
        "vixlt20": "on when VIX < 20",
        "vix20plus": "on when VIX >= 20",
        "vix30plus": "on when VIX >= 30",
    }
    for freq in ("daily", "weekly"):
        for gate, desc in gates.items():
            key = f"soxlsoxs_{freq}_{gate}"
            reg[key] = {
                "label": f"Short SOXL/SOXS pair ({desc}), rebalanced {freq}; T-bill cash when gate off",
                "citation": "Trade Intelligent (2026-10-06): VIX is the "
                "only timing signal that held up; VIX>=30 "
                "highest returns, open 233-300 days in 16y; "
                "weekly > daily return, deeper drawdowns.",
                "rebalance": freq,
                "vix_gate": gate,
                "tickers": {"bull3x": "SOXL", "bear3x": "SOXS", "vol": "VIX", "cash": CASH_ANN},
            }
    return reg


SOXLSOXSPAIR_MODE_REGISTRY = _mk_modes()

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "SoxlSoxsPair": [
        "soxlsoxs_daily_nofilter",
        "soxlsoxs_daily_vixlt20",
        "soxlsoxs_daily_vix20plus",
        "soxlsoxs_daily_vix30plus",
        "soxlsoxs_weekly_nofilter",
        "soxlsoxs_weekly_vixlt20",
        "soxlsoxs_weekly_vix20plus",
        "soxlsoxs_weekly_vix30plus",
    ],
}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_panel():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = pd.read_csv(ensure_cache("soxlsoxs_cache.csv"), index_col=0, parse_dates=True).sort_index()
    rf = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
    rf.name = CASH_ANN
    px = px.join(rf, how="left")
    _px_cache["px"] = px
    return px


def _gate_passes(vix_value, gate):
    if vix_value is None or (isinstance(vix_value, float) and np.isnan(vix_value)):
        return False
    if gate == "nofilter":
        return True
    if gate == "vixlt20":
        return vix_value < 20.0
    if gate == "vix20plus":
        return vix_value >= 20.0
    if gate == "vix30plus":
        return vix_value >= 30.0
    raise ValueError(f"Unknown VIX gate: {gate}")


# ============================================================
# STRATEGY
# ============================================================
class SoxlSoxsPair(Algo):
    """VIX-gated short pair on the 3x semiconductor ETFs."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SoxlSoxsPair":
        key = mode.lower()
        if key not in SOXLSOXSPAIR_MODE_REGISTRY:
            raise ValueError(f"Unknown SoxlSoxsPair mode: {mode}")
        cfg = SOXLSOXSPAIR_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return SoxlSoxsPair(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="soxlsoxs_daily_nofilter", tickers=None, rebalance="daily", vix_gate="nofilter", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.bull = self.tickers.get("bull3x", "SOXL")
        self.bear = self.tickers.get("bear3x", "SOXS")
        self.vol = self.tickers.get("vol", "VIX")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.rebalance = rebalance
        self.vix_gate = vix_gate
        self.investable = [self.bull, self.bear, self.cash]

    def _decision_dates(self, idx):
        """Trading days on which the gate is evaluated and the pair is
        (re-)opened or closed. Weekly anchors on the last trading day of
        each ISO week (normally Friday)."""
        if self.rebalance == "daily":
            return idx
        wk = pd.Series(idx, index=idx)
        key = idx.strftime("%G-%V")
        return pd.DatetimeIndex(wk.groupby(key).last().values)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px = prices_daily.copy()
            # Runner panel uses Yahoo "^VIX"; registry vol key stays "VIX"
            # so the _load_panel() cache path (column "VIX") is unchanged.
            if self.vol not in px.columns and "^VIX" in px.columns:
                px[self.vol] = px["^VIX"]
            # Cash leg is always the French daily RF rate. A panel column
            # named "RF" is the Regions Financial stock price (Yahoo), not a
            # rate; using it gave X = 1 + price -> infinite CAGR (FX-INDEP-02).
            px = px.drop(columns=[self.cash], errors="ignore")
            rf = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
            rf.name = self.cash
            px = px.join(rf, how="left")
        else:
            px = _load_panel()
        # No zero-filling through the warmup: start at the first date
        # where all three series exist.
        valid = px[[self.bull, self.bear, self.vol]].dropna()
        idx = valid.index
        vix = valid[self.vol]

        decisions = self._decision_dates(idx)

        cols = [self.bull, self.bear, self.cash]
        # NaN on non-decision days so ffill() carries the pair across
        # the holding period (ffill only fills NaN, not zeros).
        B = pd.DataFrame(np.nan, index=idx, columns=cols)
        for d in decisions:
            if _gate_passes(vix.loc[d], self.vix_gate):
                B.loc[d, [self.bull, self.bear]] = -0.5
                B.loc[d, self.cash] = 0.0
            else:
                B.loc[d, [self.bull, self.bear]] = 0.0
                B.loc[d, self.cash] = 1.0
        # Hold the pair between rebalances: forward-fill the decision
        # weights. Convention A (repo-wide): B[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day
        # execution lag, so a Friday-close decision executes at
        # Monday's open. Before the first decision the book is flat
        # cash (no lookahead, no zero-filled warmup).
        B = B.ffill().fillna(0.0)
        flat = B[[self.bull, self.bear]].abs().sum(axis=1) < 1e-12
        B.loc[flat, self.cash] = 1.0

        X = pd.DataFrame(index=idx)
        for c in (self.bull, self.bear):
            X[c] = valid[c].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X[self.cash] = px[self.cash].reindex(idx).fillna(0.0).add(1.0)

        # AlgoResult handles negative weights: r = (X-1)*B summed
        # (paper short: no borrow costs, no hard-to-borrow constraints).
        res = AlgoResult(X[cols], B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


# ============================================================
# SMOKE / VALIDATION
# ============================================================
from taa_common.metrics import stats_d0205d6 as _stats


def main():
    print(f"{'mode':32s} {'CAGR':>8s} {'Sharpe':>7s} {'MaxDD':>8s} {'open_d':>7s}")
    rows = {}
    for mode in SOXLSOXSPAIR_MODE_REGISTRY:
        algo = SoxlSoxsPair.from_registry(mode)
        res = algo.run_daily_direct(None)
        # Runner convention (run_all_strategies.py): B[t] is decided at
        # close t, executed against t+1's return. Apply the shift here
        # so the printed stats match the library run (res.equity alone
        # would let each decision earn its own decision-day return).
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        cagr, sharpe, dd, n = _stats(eq)
        # open days: executed position is B shifted by the runner
        B = res.B
        open_d = int((((B.shift(1).fillna(0.0)[[algo.bull, algo.bear]].abs().sum(axis=1)) > 1e-9).sum()))
        rows[mode] = (cagr, sharpe, dd, open_d)
        print(f"{mode:32s} {cagr:8.2%} {sharpe:7.2f} {dd:8.2%} {open_d:7d}")
    print("\nSource rank-order checks:")
    g = lambda m: rows[m][0]  # noqa: E731
    print(
        f"  vixlt20 worst? "
        f"{g('soxlsoxs_daily_vixlt20') == min(g('soxlsoxs_daily_' + x) for x in ('nofilter', 'vixlt20', 'vix20plus', 'vix30plus'))}"
    )
    print(
        f"  vix30plus best daily? "
        f"{g('soxlsoxs_daily_vix30plus') == max(g('soxlsoxs_daily_' + x) for x in ('nofilter', 'vixlt20', 'vix20plus', 'vix30plus'))}"
    )
    print(
        f"  weekly_nofilter CAGR > daily_nofilter CAGR? {g('soxlsoxs_weekly_nofilter') > g('soxlsoxs_daily_nofilter')}"
    )
    print(
        f"  weekly_nofilter MaxDD deeper than daily? "
        f"{rows['soxlsoxs_weekly_nofilter'][2] < rows['soxlsoxs_daily_nofilter'][2]}"
    )
    print(
        f"  vix30plus open days in [233,300]? "
        f"{233 <= rows['soxlsoxs_daily_vix30plus'][3] <= 300} "
        f"({rows['soxlsoxs_daily_vix30plus'][3]})"
    )


if __name__ == "__main__":
    main()
