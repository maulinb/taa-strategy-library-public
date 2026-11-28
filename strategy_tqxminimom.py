#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TradeQuantiX "Momentum Mini-Portfolio" Part 2 (USA Pullback Momentum).

Implements Part 2 of the TradeQuantiX Momentum Mini-Portfolio series:
daily pullback momentum across three US sub-universes (S&P 100 / Nasdaq
100 / Russell 1000, 1/3 capital each), cross-sectional momentum ranking
WITHIN each universe, entry ONLY when a high-momentum stock is >=15%
below its 252-day high (pullback mode) or with no pullback filter
(no-pullback mode), 5 positions per universe (15 total), same-close
execution, weekly rebalance on >10% drift, trailing stop in the baseline.

PROMOTED 2026-10-19 from research/sandbox/sandbox_strategy_tqxminimom.py
(after an independent critical review: no logic bugs, PIT/lookahead PASS,
Part-2 rule fidelity GOOD) with EXACTLY TWO modes:
  - tqxminimom_us_pullback    Part 2 faithful: 3 sleeves x 5, pullback 15%
  - tqxminimom_us_nopullback  Part 2 no-pullback variant (author trades both)
NOT promoted (they stay in the sandbox file):
  - tqxminimom_us_deeppullback (author's 25% variant; rides the pair later)
  - tqxminimom_tsx_dualfactor_usadapt (Part 1 US adaptation; HOLD —
    unresolved F3: the 200-SMA screen also gates MOM-sleeve entries,
    which Part 1 does not specify)
  - tqxminimom_asx_shortroc_usadapt (Part 3 US adaptation; REJECTED —
    structural survivorship bias in the small-cap sleeve: delisted names
    can never appear in the panel; documented negative)

EXECUTION TIMING (F1, corrected 2026-10-19): both modes are DAILY-BAR,
CLOSE-EVALUATED systems with SAME-CLOSE execution (closing-auction
convention per the article). The B.shift(1) in the P&L accounting is
Convention-A bookkeeping (B[t] decided at close t earns over (t, t+1]),
NOT an execution lag: entries are recorded at the same close the signal
is computed on. OPTIMISTIC-BIAS CAVEAT: a signal that requires the
closing price cannot be traded in that same closing auction in reality;
a live implementation would need the next session's price. The article
states "close-based evaluation/execution ... closing auction", so
same-close is faithful to the author's stated methodology, but the
backtest numbers are gross of this implementation shortfall.

DATA FEASIBILITY (checked 2026-10-19):
  - data/membership/ has PIT membership only for sp500, nasdaq100, dow30,
    sp600. There is NO S&P 100 (OEX) and NO Russell 1000 (RUI) membership
    in the repo, so the Part 2 system is built on feasible universes with
    two documented universe substitutions:
      OEX (S&P 100) -> Dow 30 PIT (mega-cap blue-chip sleeve)
      RUI (Russell 1000) -> S&P 500 PIT (broad large/mid-cap sleeve)
    NDX (Nasdaq 100) uses nasdaq100 PIT directly.

SOURCE:
  - Site: TradeQuantiX newsletter, "Systematic Trading with
    TradeQuantiX", Momentum Mini-Portfolio Development series (2026).
    Part 2 - USA Pullback Momentum (2026-08-20):
      https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development-302
    (Parts 1 and 3 — TSX 2026-07-26, ASX 2026-09-16 — are NOT promoted;
    see the sandbox file. Part 4 - ETF Diversifier is already in the
    library as strategy_tqxdiversifier.py.)
  - Replication status: LABELED RECONSTRUCTION of the stated rules.
    Extraction was done from article text (2026-10-19); all performance
    charts in the article are image-only, so NO numeric source targets
    could be read for Part 2 — validation is qualitative (trade-profile
    match) plus mechanics. The author's final system code lives in a
    private GitHub and was not accessible; rules below follow the article
    text, and every gap is labeled DOCUMENTED INFERENCE / DEVIATION /
    EXTENSION.
  - What was implemented (Part 2 faithful core):
    Three independent sub-universe sleeves at 1/3 capital each;
    cross-sectional 252d-total-return ranking WITHIN each sleeve; entry
    requires (a) rank <= 5, (b) pullback >= 15% from 252-day high
    (pullback mode only; 0% in the no-pullback mode), (c) 252d momentum
    factor > 0, (d) uptrend, (e) PIT member at signal date, (f) price
    >= $5; close-based daily evaluation, same-close execution; trailing
    stop; weekly (every 5 trading days) rebalance when a position drifts
    >10% (relative) from its ideal size.
  - Our deviations / inferences (all labeled in code):
    (a) Momentum factor window: the article says only "the factor
        ranking mechanism to be greater than zero" — 252-trading-day
        total return is OUR inference (the 12m standard; matches the
        author's 252-day-high pullback framing). NOTE (F2): factor > 0
        is also a HOLDING condition, not just an entry filter — the exit
        block liquidates any held stock whose 252d momentum turns
        negative, even with its rank intact (DOCUMENTED EXTENSION;
        consistent with our -6.5% avg loss vs the author's ~-10%).
    (b) "Uptrend" is undefined in the article — implemented as close
        above the 200-day SMA (DOCUMENTED INFERENCE). NOTE (F2): it is
        also a HOLDING condition — a held stock is exited on a daily
        close below its 200-day SMA (DOCUMENTED EXTENSION).
    (c) Trailing-stop % is never stated — implemented as 15% from the
        trailing peak (DOCUMENTED INFERENCE; consistent with the author's
        "losing trades tend to be around a 10% loss on average" and the
        15% pullback framing).
    (d) Rotation hold buffer: entry rank <= 5; for the no-pullback
        variant exit when full-universe rank > 7 (DOCUMENTED INFERENCE;
        the article gives no buffer).
    (d2) Entry/exit ranking split (DOCUMENTED INTERPRETATION): the
        article says a stock "must be 15% off the yearly highs TO BE
        CONSIDERED FOR ENTRY" — so the top-5 entry ranking is computed
        WITHIN the pullback-filtered candidate set (a full-universe top-5
        gated by the pullback would almost never fill, contradicting the
        author's "somewhat high exposure"). Exits use the FULL-universe
        momentum rank so winners can run past new highs (the author's avg
        winner runs ~1.5 months past the highs); the pullback filter is
        entry-only. Because pullback-filtered entries sit at full-universe
        rank ~30 (median, measured on NDX), the exit is "rank falls out
        of the top 50% of the universe" (exit_rank_frac=0.5) — a tight
        absolute buffer churned entries out in ~4 days (measured),
        contradicting the author's published 51-day average winning hold.
    (e) OEX->Dow30 PIT and RUI->S&P500 PIT universe substitutions
        (DOCUMENTED DEVIATION; no OEX/RUI PIT membership or panels
        exist). Sleeves trade independently and MAY hold the same stock
        (faithful: the article's nominal system does this; its "unique
        universe" study was a separate robustness test, not the traded
        system). CONCENTRATION CAVEAT (F5): the OEX sleeve trades top-5
        of the 30-stock Dow (16.7% of its universe) vs the article's
        top-5 of the 100-stock S&P 100 (5%) — 3.3x the selectivity, on a
        price-weighted mega-cap index. This weakens the "faithful" claim
        for the OEX sleeve specifically; the NDX sleeve (top-5 of ~100)
        and the S&P 500 sleeve (top-5 of ~500) are much closer to the
        article's selectivity.
    (f) Min price $5 is OUR choice (the article requires "minimum
        liquidity, minimum stock price, common stock" without thresholds;
        index PIT membership inherently satisfies common-stock/liquidity
        for Part 2).
    (i) Price panels start 2015-01-02 (repo data), so effective start is
        ~2016-01 after the 252d warmup, vs the author's multi-decade
        backtests. Idle cash earns 0%.

ALGORITHM INTUITION:
  Pure cross-sectional momentum with a value-flavored entry. Most
  momentum systems buy stocks at all-time highs; this one (pullback mode)
  only buys high-momentum stocks trading >=15% below their 252-day high,
  i.e. it buys the pullback inside an intact uptrend. The bet is that the
  pullback entry gets the system green fast (the author shows winners
  revert to the highs within weeks on average) while the momentum +
  uptrend + trailing stop keep the left tail from behaving like naive
  mean reversion. The three-sleeve structure is "luck-net"
  diversification: ranking is relative to each universe, so NDX/OEX/RUI
  produce different top-5 lists and the system harvests the average
  momentum outcome instead of betting on one universe. The no-pullback
  variant is the same engine without the value filter; the author's
  traded combo covers the "buy the highs" and "buy the dip" views.

WHEN IT WORKS:
  Sustained trending regimes where leadership rotates but doesn't
  collapse: the pullback entries refill quickly (V-shaped sector
  rotations, 2020-2021 and 2023-2026 style AI/mega-cap runs), and the
  three sleeves take turns leading.

WHEN IT DOESN'T:
  Fast, deep, non-recovering drawdowns: pullbacks keep getting deeper,
  the trailing stop fires repeatedly, and the system churns (2008,
  Mar-2020). Choppy range-bound years where pullbacks never reach new
  highs. Momentum crashes (2009-style reversals) hit all three sleeves at
  once because they are the same engine on overlapping large-cap
  universes.

PAPER-UNIQUE ITEMS:
  - Entry requires >=15% pullback from the 252-day high for a stock that
    still ranks top-5 on momentum, has positive 252d momentum and sits
    in an uptrend (value entry inside momentum) — pullback mode only.
  - Three independent sub-universe sleeves (OEX/NDX/RUI) at 1/3 capital
    each, ranked WITHIN universe — overlapping holdings allowed.
  - Weekly rebalance (every 5 trading days) triggered only when a
    position drifts >10% (relative) from its ideal size; rotation
    otherwise.
  - Close-based evaluation with same-close execution (closing-auction
    convention; see the F1 optimistic-bias caveat in the header).

DRAWDOWN ANATOMY:
  (Measured on our 2016-01 -> 2026-10-09 runs, 2026-10-19; the author's
  charts are image-only so no source episodes could be read. All
  episodes observed in OUR runs on the substituted universes; mechanism
  notes are inferred from the rules. Returns are gross of costs — see
  the cost-sensitivity table in WHERE TO FIND RESULTS — and the price
  panels miss 7-41% of PIT ever-members.)
  - tqxminimom_us_pullback (17.17% / 0.78 / -31.2% gross):
    Feb-2020 -> Mar-2020 -> recovered Jul-2020, -31.2% (worst): COVID
    crash — pullback entries kept catching falling knives; trailing stops
    fired across all three sleeves. Jan-2025 -> Apr-2025 (-28.2%,
    recovered Jun-2025): 2025 tariff selloff, same mechanism. Jun-2026 ->
    Jul-2026 (-27.4%, not recovered by Oct-2026): momentum unwind into
    the data end.
  - tqxminimom_us_nopullback (21.04% / 0.82 / -37.5% gross): same
    episodes but deeper (no pullback cushion): -37.5% Mar-2020, -33.9%
    Apr-2025, and a -31.8% grind Feb-2021 -> Mar-2023 (2022 bear,
    recovered Jan-2024). Consistent with the article: the no-pullback
    variant has better standalone return but worse drawdowns.

WHERE TO FIND RESULTS:
  - Source article: URL in SOURCE above; extraction notes in
    docs/literature/web/tradequantix-minimom/source.md + notes.md
    (PDF capture unavailable from this environment; rule text saved).
  - This file (promoted): strategy_tqxminimom.py. Sandbox original
    (all 5 modes incl. the non-promoted ones):
    research/sandbox/sandbox_strategy_tqxminimom.py.
  - Spec: docs/specs/strategy_tqxminimom.md. Paper map:
    data/paper_algorithm_map.csv (rows for both modes).
  - Measured numbers (2026-10-19, ~2016-01 -> 2026-10-09, repo PIT
    panels, GROSS of costs, self-loading run):
      tqxminimom_us_pullback:   17.17% CAGR / 0.78 Sharpe / -31.2% MaxDD
        (568 trades, avg hold 43d, avg win +20.4%, avg loss -6.5%)
      tqxminimom_us_nopullback: 21.04% CAGR / 0.82 Sharpe / -37.5% MaxDD
        (1,926 trades, avg hold 18d, avg win +9.5%, avg loss -3.3%)
    Trade-profile validation vs the article (qualitative; the article
    publishes no numeric targets for Part 2): no-pullback beats pullback
    standalone, as the author claims; pullback trade stats (avg win
    +20.4%, multi-week holds, avg loss -6.5%) match the author's
    described profile (avg win ~30%, 51d winning holds, avg loss ~10%).
  - COST SENSITIVITY (2026-10-19; AlgoResult fee on traded notional;
    gross = 0 bps; shared-runner stats are frictionless, net numbers
    come from res.equity with fee_bps set):
    Measured 2026-10-19 on the promoted pair (window 2016-01-04 ->
    2026-10-09, 2,708 days; fee = bps x traded notional, AlgoResult
    res.fee path; turnover = traded notional / year):

      tqxminimom_us_pullback (turnover 14.2x/yr):
        fee   0 bps (gross): 17.17% CAGR / 0.78 Sharpe / -31.2% MaxDD
        fee   5 bps:         16.33% CAGR / 0.75 Sharpe / -31.4% MaxDD
        fee  10 bps:         15.50% CAGR / 0.72 Sharpe / -31.6% MaxDD
        fee  20 bps:         13.86% CAGR / 0.66 Sharpe / -32.2% MaxDD
      tqxminimom_us_nopullback (turnover 43.7x/yr):
        fee   0 bps (gross): 21.04% CAGR / 0.82 Sharpe / -37.5% MaxDD
        fee   5 bps:         18.42% CAGR / 0.74 Sharpe / -37.8% MaxDD
        fee  10 bps:         15.86% CAGR / 0.66 Sharpe / -38.7% MaxDD
        fee  20 bps:         10.90% CAGR / 0.51 Sharpe / -44.9% MaxDD

    READ THIS BEFORE QUOTING THE HEADLINE: the no-pullback mode's gross
    numbers are MATERIALLY overstated by costs — at 10 bps the drag is
    ~5.2pp/yr (21.04% -> 15.86% CAGR), NOT the ~1.0-1.5pp/yr a
    trades-per-year back-of-envelope suggests (the book re-sizes the
    whole sleeve on every entry/exit, so traded notional is ~43.7x/yr).
    Net of 10 bps the two modes are nearly tied on CAGR and the pullback
    mode has the better Sharpe (0.72 vs 0.66) and MaxDD. The pullback
    mode's own drag at 10 bps is ~1.67pp/yr. Both modes' registry
    default is fee_bps=0 (gross, matching the validated numbers above);
    set fee_bps to re-price.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
"""

import os
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
# This file lives at the REPO ROOT (promoted from research/sandbox/,
# where REPO_ROOT was HERE/../..). DATA resolves under the repo root.
REPO_ROOT = HERE
DATA = os.path.join(REPO_ROOT, "data")
MEMBERSHIP = os.path.join(DATA, "membership")

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "nasdaq100_ohlcv.parquet", "dow30_ohlcv.parquet"],
    "csv": ["membership/sp500.csv", "membership/nasdaq100.csv", "membership/dow30.csv"],
}


# ======================================================================
# MODE REGISTRY
# ======================================================================
TQXMINIMOM_MODE_REGISTRY = {
    "tqxminimom_us_pullback": {
        "label": "TQX US Pullback Momentum (Part 2 faithful, 15% pullback)",
        "tickers": {"universe": ["NDX sleeve", "OEX sleeve", "RUI sleeve"], "cash": None},
        "sleeves": [
            {"panel": "nasdaq100", "capital": 1.0 / 3.0, "name": "NDX"},
            {"panel": "dow30", "capital": 1.0 / 3.0, "name": "OEX~DOW30"},
            {"panel": "sp500", "capital": 1.0 / 3.0, "name": "RUI~SP500"},
        ],
        "factor": "mom252",
        "eval_freq": "daily",
        "top_n": 5,
        "exit_buffer": 2,
        "exit_rank_frac": 0.5,
        "pullback_pct": 0.15,
        "trail_pct": 0.15,  # DOCUMENTED INFERENCE (article: no % given)
        "uptrend_sma": 200,  # DOCUMENTED INFERENCE ("in an uptrend")
        "mom_window": 252,  # DOCUMENTED INFERENCE ("factor ... > 0")
        "min_price": 5.0,  # DOCUMENTED INFERENCE
        "rebalance_every": 5,  # every 5 TRADING days (not calendar-weekly) — F8
        "drift_tol": 0.10,
        "trend_exit": False,
        "fee_bps": 0.0,  # gross by default; see cost table in docstring
    },
    "tqxminimom_us_nopullback": {
        "label": "TQX US Momentum, no pullback filter (Part 2 variant)",
        "tickers": {"universe": ["NDX sleeve", "OEX sleeve", "RUI sleeve"], "cash": None},
        "sleeves": [
            {"panel": "nasdaq100", "capital": 1.0 / 3.0, "name": "NDX"},
            {"panel": "dow30", "capital": 1.0 / 3.0, "name": "OEX~DOW30"},
            {"panel": "sp500", "capital": 1.0 / 3.0, "name": "RUI~SP500"},
        ],
        "factor": "mom252",
        "eval_freq": "daily",
        "top_n": 5,
        "exit_buffer": 2,
        "pullback_pct": 0.0,
        "trail_pct": 0.15,
        "uptrend_sma": 200,
        "mom_window": 252,
        "min_price": 5.0,
        "rebalance_every": 5,  # every 5 TRADING days (not calendar-weekly) — F8
        "drift_tol": 0.10,
        "trend_exit": False,
        "fee_bps": 0.0,  # gross by default; see cost table in docstring
    },
}
MODE_REGISTRY = TQXMINIMOM_MODE_REGISTRY


# ======================================================================
# data loading
# ======================================================================
def _load_panel(which: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """(close, volume) DataFrames for a repo OHLCV panel, weekday-filtered."""
    path = os.path.join(DATA, f"{which}_ohlcv.parquet")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing price panel {path}; cannot build TQXMiniMom sleeve '{which}'. Refusing to degrade silently."
        )
    df = pd.read_parquet(path)
    close = df["Close"].copy()
    vol = df["Volume"].copy()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    vol.index = close.index
    # normalize to datetime64[ns] on both sides (repo datetime convention)
    close.index = close.index.as_unit("ns")
    vol.index = vol.index.as_unit("ns")
    mask = close.index.dayofweek < 5
    close = close.loc[mask].sort_index()
    vol = vol.loc[mask].sort_index()
    close = close[~close.index.duplicated(keep="first")]
    vol = vol.reindex(close.index)
    return close, vol


def _load_members(which: str) -> pd.DataFrame:
    path = os.path.join(MEMBERSHIP, f"{which}.csv")
    m = pd.read_csv(path, parse_dates=["date_added", "date_removed"])
    m["date_added"] = pd.to_datetime(m["date_added"]).dt.as_unit("ns")
    m["date_removed"] = pd.to_datetime(m["date_removed"]).dt.as_unit("ns")
    return m


def _member_matrix(idx: pd.DatetimeIndex, m: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """PIT membership boolean matrix aligned to the price index."""
    mat = pd.DataFrame(False, index=idx, columns=cols)
    for t in cols:
        spells = m[m["ticker"] == t]
        if spells.empty:
            continue  # ticker in price panel but not in membership -> never eligible
        sel = pd.Series(False, index=idx)
        for _, r in spells.iterrows():
            s = idx >= r["date_added"]
            if pd.notna(r["date_removed"]):
                s &= idx < r["date_removed"]
            sel |= s
        mat[t] = sel.values
    return mat


# ======================================================================
# strategy
# ======================================================================
class TQXMiniMom(Algo):
    """TradeQuantiX Momentum Mini-Portfolio Part 2 (promoted library file)."""

    SELF_LOADING = True  # loads its own PIT panels; ignores runner panel

    def __init__(self, name="TQXMiniMom", **kwargs):
        cfg = dict(kwargs)
        super().__init__(min_history_days=cfg.get("mom_window", 252) + 5)
        self.cfg = cfg
        self.name = cfg.get("label", name)
        self.mode = cfg.get("_mode", "")

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "TQXMiniMom":
        key = mode.lower()
        if key not in TQXMINIMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown TQXMiniMom registry mode: {mode}")
        cfg = TQXMINIMOM_MODE_REGISTRY[key].copy()
        label = cfg.get("label", key)
        cfg = {k: v for k, v in cfg.items() if k != "tickers"}
        cfg["_mode"] = key
        cfg.update(kwargs)
        return cls(name=label, **cfg)

    # ----------------------------------------------------------
    # indicator engine (vectorized, no lookahead)
    # ----------------------------------------------------------
    def _sleeve_indicators(self, close: pd.DataFrame, vol: pd.DataFrame, members: pd.DataFrame, factor: str):
        w = int(self.cfg.get("mom_window", 252))
        sma_n = int(self.cfg.get("uptrend_sma", 0) or 0)
        pb = float(self.cfg.get("pullback_pct", 0.0))
        min_price = float(self.cfg.get("min_price", 0.0) or 0.0)
        data_ok = close.notna() & (close > 0)

        if factor == "mom252":
            score = close / close.shift(w) - 1.0
            rank_all = score.rank(axis=1, ascending=False, method="min")
            screen_base = data_ok & members & (score > 0)
            if sma_n:
                sma = close.rolling(sma_n).mean()
                screen_base &= close > sma
                data_ok &= sma.notna()
            screen_entry = screen_base.copy()
            if pb > 0:
                hi = close.rolling(w).max()
                screen_entry &= (close / hi - 1.0) <= -pb
                data_ok &= hi.notna()
            screen_entry &= close >= min_price
            screen_base &= close >= min_price
            # entry ranking is computed WITHIN the pullback-filtered set
            # ("must be 15% off the yearly highs TO BE CONSIDERED FOR ENTRY");
            # exit ranking uses the full-universe rank so winners can run
            # past new highs (the author's avg winner runs 1.5 months past
            # the highs). DOCUMENTED INTERPRETATION of the article text.
            rank_entry = score.where(screen_entry).rank(axis=1, ascending=False, method="min")
            return score, rank_all, rank_entry, screen_base, data_ok

        # Only the mom252 factor is promoted (Part 2 pair modes). The
        # sandbox file retains the lowvol/shortroc factors for the
        # non-promoted Parts 1/3 modes.

        raise ValueError(f"Unknown factor '{factor}'")

    # ----------------------------------------------------------
    # main loop
    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> "AlgoResult":
        """Self-loading run: ignores price_df, loads repo panels per sleeve.

        Library-path convention (Convention A): B[t] holds the weights
        decided at close t and earns returns over (t, t+1]; AlgoResult
        applies the one-row shift. Execution is SAME-CLOSE (closing-auction
        convention per the article) — see the F1 optimistic-bias caveat in
        the module docstring. Costs via res.fee = fee_bps/10000 per unit of
        traded notional; the shared runner computes its summary stats
        frictionless from B/X and ignores res.fee — net-of-cost numbers
        come from res.equity (see the cost-sensitivity table in the module
        docstring). Registry default fee_bps=0 (gross, matching the
        validated headline numbers).
        """
        cfg = self.cfg
        eval_freq = cfg.get("eval_freq", "daily")
        trail = float(cfg.get("trail_pct", 0.0) or 0.0)
        trend_exit = bool(cfg.get("trend_exit", False))
        sma_n = int(cfg.get("uptrend_sma", 0) or 0)
        reb_every = cfg.get("rebalance_every")
        drift_tol = float(cfg.get("drift_tol", 0.10))

        sleeve_books: Dict[str, pd.DataFrame] = {}
        sleeve_closes: Dict[str, pd.DataFrame] = {}

        for s in cfg["sleeves"]:
            panel = s["panel"]
            capital = float(s["capital"])
            top_n = int(s.get("top_n", cfg.get("top_n", 5)))
            buf = int(cfg.get("exit_buffer", 2))
            factor = s.get("factor", cfg.get("factor", "mom252"))

            close, volume = _load_panel(panel)
            members = _load_members(panel)
            cols = [c for c in close.columns if c in set(members["ticker"].unique())]
            if len(cols) < top_n:
                raise ValueError(
                    f"Sleeve '{s['name']}' ({panel}): only {len(cols)} PIT tickers with prices, need >= {top_n}."
                )
            close = close[cols].replace(0, np.nan).ffill()
            volume = volume.reindex(columns=cols)
            mem_mat = _member_matrix(close.index, members, cols)

            # _data_ok is returned for API symmetry; run() does not use it
            # (warmup gating is baked into the screens) — F6 dead code removed.
            score, rank_all, rank_entry, screen, _data_ok = self._sleeve_indicators(close, volume, mem_mat, factor)
            if trend_exit and sma_n:
                sma = close.rolling(sma_n).mean()

            idx = close.index
            rets = close.pct_change(fill_method=None)
            if eval_freq == "monthly":
                se = pd.Series(idx, index=idx)
                me = se.groupby([se.index.year, se.index.month]).max()
                eval_mask = idx.isin(set(me.values))
            else:
                eval_mask = np.ones(len(idx), dtype=bool)

            B = pd.DataFrame(0.0, index=idx, columns=cols)
            held: Dict[str, float] = {}  # ticker -> trailing peak price
            target: Dict[str, float] = {}  # ticker -> target book weight
            w_held = pd.Series(0.0, index=cols)
            tw = capital / top_n  # ideal absolute book weight per position

            for i in range(len(idx)):
                r = rets.iloc[i].fillna(0.0)
                port_r = float((w_held * r).sum())
                w_now = w_held * (1.0 + r) / (1.0 + port_r) if (1.0 + port_r) != 0 else w_held.copy()
                ci = close.iloc[i]
                is_eval = bool(eval_mask[i])

                # update trailing peaks for held positions
                if held:
                    for h in list(held):
                        px = ci.get(h, np.nan)
                        if pd.notna(px):
                            held[h] = max(held[h], float(px))

                # ---- exits ----
                exited = False
                for h in list(held):
                    px = ci.get(h, np.nan)
                    if pd.isna(px):
                        continue
                    if trail and px < held[h] * (1.0 - trail):
                        del held[h]
                        exited = True
                        continue
                    if trend_exit and sma_n:
                        sm = sma.iloc[i].get(h, np.nan)
                        if pd.notna(sm) and px < sm:
                            del held[h]
                            exited = True
                            continue
                    if is_eval:
                        rk = rank_all.iloc[i].get(h, np.nan)
                        ok = bool(screen.iloc[i].get(h, False))
                        if float(cfg.get("pullback_pct", 0.0) or 0.0) > 0:
                            # Pullback modes: entries typically sit at
                            # full-universe rank ~30 (median) because the
                            # pullback filter excludes the very top of the
                            # momentum list. Exit only when momentum truly
                            # decays: rank falls out of the top
                            # exit_rank_frac of the universe. A tight
                            # absolute buffer would churn entries out in
                            # days (measured). DOCUMENTED INFERENCE.
                            n_uni = len(cols)
                            exit_rk = float(cfg.get("exit_rank_frac", 0.5)) * n_uni
                        else:
                            # No pullback filter: entry and exit ranks share
                            # the same basis; classic rotation buffer.
                            exit_rk = top_n + buf
                        if (not ok) or (pd.isna(rk) or rk > exit_rk):
                            del held[h]
                            exited = True

                # ---- entries (evaluation days only) ----
                entered = False
                if is_eval and len(held) < top_n:
                    rk_i = rank_entry.iloc[i]
                    cands = [c for c in cols if c not in held and pd.notna(rk_i.get(c, np.nan)) and rk_i[c] <= top_n]
                    cands.sort(key=lambda c: rk_i[c])
                    for c in cands[: top_n - len(held)]:
                        px = ci.get(c, np.nan)
                        if pd.notna(px):
                            held[c] = float(px)
                            entered = True

                # ---- rebalance / resize ----
                if exited or entered or set(held) != set(target):
                    target = {h: tw for h in held}
                    w_t = pd.Series(0.0, index=cols)
                    for h, wt in target.items():
                        w_t[h] = wt
                    B.iloc[i] = w_t
                elif reb_every and held and i % int(reb_every) == int(reb_every) - 1:
                    tgt = pd.Series(target).reindex(list(held)).fillna(0.0)
                    drift = ((w_now[list(held)] - tgt).abs() / tgt.replace(0, np.nan)).fillna(0.0)
                    if bool((drift > drift_tol).any()):
                        target = {h: tw for h in held}
                        w_t = pd.Series(0.0, index=cols)
                        for h, wt in target.items():
                            w_t[h] = wt
                        B.iloc[i] = w_t
                    else:
                        B.iloc[i] = w_now
                else:
                    B.iloc[i] = w_now
                w_held = B.iloc[i]

            sleeve_books[s["name"]] = B
            sleeve_closes[s["name"]] = close

        # ---- combine sleeves into one book ----
        all_cols: List[str] = []
        for B in sleeve_books.values():
            for c in B.columns:
                if c not in all_cols:
                    all_cols.append(c)
        ref_idx = next(iter(sleeve_books.values())).index
        Bbook = pd.DataFrame(0.0, index=ref_idx, columns=all_cols)
        for B in sleeve_books.values():
            Bbook[B.columns] = Bbook[B.columns].add(B, fill_value=0.0)

        combined_close = pd.concat([df for df in sleeve_closes.values()], axis=1)
        # Sleeve panels can differ by a day around holidays (e.g. Dow30
        # includes 2026-09-07 while SPX/NDX do not); reindex to the
        # reference index so X stays row-aligned with Bbook (sleeve
        # weights are already aligned to ref_idx when combined above).
        combined_close = combined_close.reindex(ref_idx)
        combined_close = combined_close.loc[:, ~combined_close.columns.duplicated()]
        combined_close = combined_close.reindex(columns=all_cols)
        X = combined_close.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # trim leading no-position period (never emit pre-data weights)
        active = Bbook.abs().sum(axis=1) > 1e-12
        if active.any():
            first = active.idxmax()
            Bbook = Bbook.loc[first:]
            X = X.loc[first:]

        port = (Bbook.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        self._gross_equity = equity  # frictionless curve (diagnostic)

        res = AlgoResult(X.astype(np.float64), Bbook.astype(np.float64))
        # fee_bps per unit of traded notional (AlgoResult convention).
        # Registry default 0.0 = gross (validated headline numbers); the
        # shared runner ignores res.fee in its summary stats — net numbers
        # come from res.equity when fee_bps > 0 (cost table in docstring).
        res.fee = float(cfg.get("fee_bps", 0.0) or 0.0) / 10000.0
        res.mode = self.mode
        self._last_result = res
        return res


__all__ = ["TQXMiniMom", "TQXMINIMOM_MODE_REGISTRY", "MODE_REGISTRY"]


def describe_results(res) -> Dict[str, float]:
    """CAGR / Sharpe / MaxDD from a result's equity curve."""
    eq = res.equity.dropna()
    n = len(eq)
    if n < 2:
        return {"cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "start": None, "end": None}
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    dr = eq.pct_change().dropna()
    sharpe = float(dr.mean() / dr.std() * np.sqrt(252.0)) if dr.std() > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "start": str(eq.index[0].date()),
        "end": str(eq.index[-1].date()),
        "final": float(eq.iloc[-1]),
    }


if __name__ == "__main__":
    # Validation entry: the 2 promoted modes. Stats are GROSS of costs
    # (registry fee_bps=0), from res.equity; the shared runner records
    # frictionless stats from B/X as well. Net-of-cost numbers are in the
    # cost-sensitivity table in the module docstring.
    for _mode in TQXMINIMOM_MODE_REGISTRY:
        _algo = TQXMiniMom.from_registry(_mode)
        print(f"== {_mode} ==", flush=True)
        print(f"   {TQXMINIMOM_MODE_REGISTRY[_mode]['label']}", flush=True)
        _res = _algo.run()
        assert isinstance(_res, AlgoResult), "run() must return AlgoResult"
        _st = describe_results(_res)
        print(
            f"   gross: CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"MaxDD={_st['maxdd']:.2%} ({_st['start']} -> {_st['end']})",
            flush=True,
        )
