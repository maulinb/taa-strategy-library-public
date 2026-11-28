#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): breakdown_shortonly_3pct moved to research/sandbox/sandbox_strategy_breakdown.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

200-DAY BREAKDOWN SHORTS with quick profit targets (Maulin's idea, Oct 13 2026).
===============================================================================
Short S&P 500 constituents trading below their 200-day moving average, but
take SMALL quick gains instead of riding the short. Long the constituents
above their 200-day MA. Intuition: breakdowns see follow-through selling,
but V-shaped recoveries squeeze shorts — quick profit targets capture the
follow-through while dodging the squeeze.

Rule (daily signals, monthly re-screen):
  - Universe: S&P 500 point-in-time members via members_on("sp500", date).
  - SHORT basket: close < 200-day MA at month-end -> short at next close.
  - Cover a short when EITHER
      (a) profit target hit: price falls X% from short entry (= X% short gain), OR
      (b) repair: close crosses back above its 20-day MA, OR
      (c) time stop: held N trading days.
    Cover executes at the next close. After ANY cover the name goes neutral
    (cash) until the next month-end re-screen (no immediate re-short; A3).
  - LONG basket: close > 200-day MA at month-end, equal-weight, held until
    the close breaks back below the 200-day MA (checked daily, exit next close).
  - Sizing: dollar-neutral 50% long / 50% short of gross exposure,
    equal-weighted within baskets. Idle cash (incl. short proceeds) earns BIL.

Modes (the experiment grid):
  breakdown_2pct   — 2%  profit target, 20d-MA cross cover, 60d max hold
  breakdown_3pct   — 3%  profit target, 20d-MA cross cover, 60d max hold
  breakdown_5pct   — 5%  profit target, 20d-MA cross cover, 60d max hold
  breakdown_10pct  — 10% profit target, 20d-MA cross cover, 60d max hold
  breakdown_notarget — NO profit target (hold to 20d cross or 60d max);
                       tests whether quick profits beat riding the short
  breakdown_20d_only — 20-trading-day time exit only + 5% target
                       (no 20d-MA cross cover)
  breakdown_gated  — 3% target version, but shorts ONLY while SPY itself is
                     below its 200-day MA (regime gate); longs always on
  breakdown_shortonly_3pct — SHORT-ONLY 3% target (no long leg);
                       100% short book, residual in BIL (vs T-bills test)

Context / motivation:
  - Daniel & Moskowitz (2016, JFE), "Momentum Crashes": shorting losers is
    where momentum strategies die — sharp reversals (Mar-2009, Mar-2020)
    produce violent short squeezes. The quick-profit-target design is an
    explicit defense against that failure mode: bank the follow-through,
    don't ride into the snap-back.
  - No published paper implements this exact rule; the grid is designed so
    the ablation modes (notarget, 20d_only, gated, shortonly) isolate each
    design choice's marginal contribution.

ASSUMPTIONS (flagged):
  - A1: Execution at next CLOSE, not next open: the 1995+ panel
    (data/sp500_prices.parquet) has closes only; OHLCV opens start 2015.
    Signals use close t; trades execute at close t+1. No lookahead.
  - A2: PIT membership is refreshed at each month-end and held constant
    within the month (members_on called once per month-end). To avoid
    lookahead, month k trades the PREVIOUS month-end's roster (index
    changes are usually announced in advance, but we take no credit).
    Intra-month index changes are not modeled.
  - A3: After ANY cover (target / 20d-cross / time-stop), the name is
    barred from new shorts until the next month-end re-screen. Maulin's
    spec mandates this only for profit-target covers; we extend it to all
    covers to avoid churn (a 20d-cross cover followed by an immediate
    re-short below the 200d would contradict the repair signal).
  - A4: Shorts are opened ONLY at month-end re-screens; covers/exits can
    fire any day. Longs are formed at month-end; a long breaking below its
    200d MA is flattened the next close (no mid-month long additions).
  - A5: A short surviving a re-screen keeps its ORIGINAL entry price/day
    (profit target and time stop count from first entry, not the rebalance).
  - A6: Names with no valid price at execution are skipped; a held name
    whose price goes missing (delisting) is frozen at its last close
    (0% further return) rather than modeled as a corporate action.
  - A7: Idle cash and short proceeds earn T-bill total return: BIL from
    data/taa_prices.csv from its 2007-05-30 inception, VFISX (Vanguard
    Short-Term Treasury, 1991+) spliced before that. No transaction costs,
    no borrow fees, no short-sale constraints — real-world shorting costs
    would bite (single-name borrow can be expensive exactly when
    breakdowns cluster).
  - A8: breakdown_gated kills ALL shorts (cover next close) the day SPY
    closes back above its 200d MA, and opens no new shorts until the gate
    re-arms at/below the 200d MA.

SOURCE:
  - Paper/site: none — ORIGINAL RESEARCH. Idea from Maulin, Oct 13 2026
    (refined in conversation: "take small quick gains, don't ride the short").
  - Status: original research (no paper to verify against). Context:
    Daniel & Moskowitz (2016, JFE) on momentum crashes / short squeezes
    motivates the quick-profit design, but no claim of replication.
  - What we implemented: the 8-mode grid above on S&P 500 PIT members,
    1995+ daily closes, BIL cash.
  - Validation: internal ablations (notarget vs targets, 20d_only vs
    MA-cross, gated vs ungated, short-only vs T-bills) + 2008 and Mar-2020
    subperiods. Measured 1996-02-29 -> 2026-10-09 (dollar-neutral 50/50,
    BIL/VFISX cash): 2pct 2.61%/0.28/-38.58%; 3pct 2.96%/0.32/-25.13%;
    5pct 0.11%/0.01/-52.37%; 10pct 0.45%/0.05/-45.55%;
    notarget -2.64%/-0.23/-71.59%; 20d_only 2.57%/0.36/-34.19%;
    gated 6.17%/0.71/-23.33%; shortonly_3pct -7.65%/-0.38/-94.11%;
  - 2026-10-13 audit fix: weight matrix converted to Convention A
    (B[t] = post-execution weights decided at close t; previously
    beginning-of-day holdings, which made the runner's B.shift(1) official
    returns systematically one day stale). The file's internal equity and
    the runner now agree to machine precision (equity_drift ~5e-14).
    Quoted figures pre-date the fix; re-validate on the next full run.
    BIL buy-and-hold 2.65%/1.71/-2.23% same window.
    Verdicts: (1) sweet spot at 2-3% targets, decay beyond; (2) profit
    target decisively beats riding (notarget); (3) 20d time-exit ~ wash
    vs MA-cross (better Sharpe, worse MaxDD); (4) SPY<200d regime gate
    helps a lot (best mode); (5) short-only FAILS vs T-bills (-7.65% vs
    +2.65%) — the long leg carries the neutral book; (6) gated subperiods:
    2008 -7.62% (maxDD -11.53%), COVID crash leg (2020-02-19->03-31)
    -9.80%. AlgoResult equity matches the simulated book to 6e-14
    (weights are beginning-of-day holdings by construction).

ALGORITHM INTUITION:
  Bets that breakdowns below the 200-day MA see follow-through selling over
  days-to-weeks (capitulation, stop cascades, de-grossing), but that riding
  shorts invites V-recovery squeezes — the Daniel-Moskowitz momentum-crash
  mechanism. The profit target banks the follow-through early; the 20-day MA
  cross cover cuts the trade when the trend repairs; the time stop prevents
  dead-money shorts. The long leg (above-200d names) keeps the book
  dollar-neutral so the P&L isolates the breakdown timing edge rather than
  market direction.

WHEN IT WORKS:
  Grinding, leadership-rotation selloffs where breakdowns keep breaking
  (e.g. 2008 financials, 2022 growth unwind): shorts hit small targets
  repeatedly while longs sit in the resilient names.

WHEN IT DOESN'T:
  V-shaped crashes and recoveries (Mar-2020): shorts get squeezed before
  targets hit, 20d-cross covers fire late, and the long leg falls with the
  market. Also sharp single-day gaps through the target (overnight news)
  help, but intraday whipsaws around the 20d MA cause churn.

PAPER-UNIQUE ITEMS:
  - No paper — this section records OUR spec choices vs the generic idea:
    profit targets {2,3,5,10}% / none; 20d-MA repair cover; 60d max hold
    (20d in 20d_only); month-end re-screen with mid-month covers only;
    post-cover neutral until next re-screen (A3); dollar-neutral 50/50
    with BIL cash (A7); SPY<200d regime gate (A8).

DRAWDOWN ANATOMY (breakdown_gated, measured 1996-02-29 -> 2026-10-09):
  - Episode 1: peak 2008-11-13, trough 2009-07-08, -23.33%, recovered
    2013-07-11. Cause: GFC aftermath + March-2009 V-recovery — the snap-back
    squeezed/expelled the short book (SPY reclaimed its 200d MA, gate
    killed shorts) while the long leg was thin.
    Mechanism: the strategy's known failure mode — V-recovery after the
    shorts have been harvested. [observed]
  - Episode 2: peak 2000-12-29, trough 2002-09-11, -19.01%, recovered
    2003-06-04. Cause: dot-com bust grind — breakdowns kept coming but
    bear-market rallies repeatedly tripped the 20d-MA repair cover.
    Mechanism: whipsaw covers in a grinding bear (repair-cover churn). [observed]
  - Episode 3: peak 1998-07-17, trough 1998-10-26, -16.43%, recovered
    2000-01-14. Cause: LTCM/Russia crisis + sharp V-recovery into 1999.
    Mechanism: same V-squeeze as Episode 1 on a smaller scale. [observed]
  Lesson: the worst episodes are all V-recoveries squeezing the short
  book — the exact Daniel-Moskowitz mechanism the profit targets defend
  against, but the 20d-MA repair cover still lags the turn.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_breakdown.py)
  - Full library run: data/final_summary_report.csv
  - Validation output: printed by main() below (per-mode CAGR/Sharpe/MaxDD
    + subperiods); committed with the build.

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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "VFISX"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
TAA_CSV = os.path.join(DATA, "taa_prices.csv")  # BIL + SPY

MA_LONG = 200  # breakdown / long-short regime MA
MA_REPAIR = 20  # trend-repair cover MA


# ============================================================
# MODE REGISTRY
# ============================================================
BREAKDOWN_MODE_REGISTRY = {
    "breakdown_2pct": {
        "label": "2% profit target, 20d-MA cross cover, 60d max hold",
        "citation": "Maulin's idea (Oct 13 2026) — original research.",
        "tickers": {"cash": "BIL"},
        "profit_target": 0.02,
        "ma_cross_cover": True,
        "max_hold": 60,
        "regime_gate": False,
        "short_only": False,
    },
    "breakdown_3pct": {
        "label": "3% profit target, 20d-MA cross cover, 60d max hold",
        "citation": "Maulin's idea (Oct 13 2026) — original research.",
        "tickers": {"cash": "BIL"},
        "profit_target": 0.03,
        "ma_cross_cover": True,
        "max_hold": 60,
        "regime_gate": False,
        "short_only": False,
    },
    "breakdown_5pct": {
        "label": "5% profit target, 20d-MA cross cover, 60d max hold",
        "citation": "Maulin's idea (Oct 13 2026) — original research.",
        "tickers": {"cash": "BIL"},
        "profit_target": 0.05,
        "ma_cross_cover": True,
        "max_hold": 60,
        "regime_gate": False,
        "short_only": False,
    },
    "breakdown_10pct": {
        "label": "10% profit target, 20d-MA cross cover, 60d max hold",
        "citation": "Maulin's idea (Oct 13 2026) — original research.",
        "tickers": {"cash": "BIL"},
        "profit_target": 0.10,
        "ma_cross_cover": True,
        "max_hold": 60,
        "regime_gate": False,
        "short_only": False,
    },
    "breakdown_notarget": {
        "label": "NO profit target — hold to 20d-MA cross or 60d max (ride test)",
        "citation": "Ablation: does the quick-profit target actually help?",
        "tickers": {"cash": "BIL"},
        "profit_target": None,
        "ma_cross_cover": True,
        "max_hold": 60,
        "regime_gate": False,
        "short_only": False,
    },
    "breakdown_20d_only": {
        "label": "20-trading-day time exit only + 5% target (no MA-cross cover)",
        "citation": "Ablation: time exit vs MA-cross exit.",
        "tickers": {"cash": "BIL"},
        "profit_target": 0.05,
        "ma_cross_cover": False,
        "max_hold": 20,
        "regime_gate": False,
        "short_only": False,
    },
    "breakdown_gated": {
        "label": "3% target, shorts only while SPY < 200d MA; longs always on",
        "citation": "Ablation: does the SPY regime gate help?",
        "tickers": {"cash": "BIL"},
        "profit_target": 0.03,
        "ma_cross_cover": True,
        "max_hold": 60,
        "regime_gate": True,
        "short_only": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "BreakdownAlgo": [
        "breakdown_2pct",
        "breakdown_3pct",
        "breakdown_5pct",
        "breakdown_10pct",
        "breakdown_notarget",
        "breakdown_20d_only",
        "breakdown_gated",
    ],
}

LONG_GROSS = 0.5  # long/short modes: 50% gross long ...
SHORT_GROSS = 0.5  # ... 50% gross short (dollar-neutral)
SHORT_ONLY_GROSS = 1.0  # short-only mode: 100% gross short book


# ============================================================
# DATA LOADING (shared across modes; cached)
# ============================================================
_panel_cache = {}


def _load_cash_spy(px_index):
    # Cash: BIL from inception (2007-05-30); VFISX (short-term Treasury,
    # 1991+) spliced before that — both T-bill total return (A7).
    taa = pd.read_csv(TAA_CSV, parse_dates=["Date"]).set_index("Date").sort_index()
    bil = taa["BIL"].reindex(px_index).ffill()
    spy = taa["SPY"].reindex(px_index).ffill()
    vfisx = taa["VFISX"].reindex(px_index).ffill()
    bil_rel = bil / bil.shift(1)
    v_rel = vfisx / vfisx.shift(1)
    cash_rel = bil_rel.where(bil_rel.notna(), v_rel).fillna(1.0)
    return cash_rel, spy


def _load_panels(prices_daily=None):
    if prices_daily is not None:
        px = prices_daily.copy()
        px.columns = [c.replace(".", "-") for c in px.columns]
        cash_rel, spy = _load_cash_spy(px.index)
        return (px, cash_rel, spy)
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    cash_rel, spy = _load_cash_spy(px.index)
    _panel_cache["panels"] = (px, cash_rel, spy)
    return _panel_cache["panels"]


def _build_signals(prices_daily=None):
    """Precompute everything the daily loop needs (mode-independent)."""
    if prices_daily is None and "signals" in _panel_cache:
        return _panel_cache["signals"]
    px, cash_rel, spy = _load_panels(prices_daily)
    cols = list(px.columns)
    col_idx = {c: j for j, c in enumerate(cols)}
    P = px.values
    Pf = px.ffill().values  # execution prices; frozen at last close if delisted (A6)
    Pfn = np.nan_to_num(Pf, nan=0.0)  # NaN-safe twin for dot products; a name
    # with no price always has q=0 (trade_ok guard), so 0.0 is exact there
    ma200 = px.rolling(MA_LONG).mean().values
    ma20 = px.rolling(MA_REPAIR).mean().values
    valid = ~np.isnan(P)
    above200 = valid & ~np.isnan(ma200) & (Pf > ma200)
    below200 = valid & ~np.isnan(ma200) & (Pf < ma200)
    above20 = valid & ~np.isnan(ma20) & (Pf > ma20)

    # Month-end re-screen dates (last trading day of each month)
    me_dates = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
    me_pos = set(px.index.get_indexer(me_dates))
    # PIT membership per month (A2): members at month-end apply to the month
    T, N = P.shape
    pit_mask = np.zeros((T, N), dtype=bool)
    prev = 0
    prev_members = None
    for _k, d in enumerate(me_dates):
        members = members_on("sp500", d.date())
        idx = [col_idx[m.replace(".", "-")] for m in members if m.replace(".", "-") in col_idx]
        e = px.index.get_loc(d)  # integer position of this month-end
        # No lookahead: month k trades on the PREVIOUS month-end's roster
        # (k=0 covers only days <= t0, which is itself a month-end).
        use = idx if prev_members is None else prev_members
        pit_mask[prev : e + 1, use] = True
        prev = e + 1
        prev_members = idx

    # SPY regime gate series (A8)
    spy_ma = spy.rolling(MA_LONG).mean()
    gate_on = ((spy < spy_ma) & spy_ma.notna()).values

    # cash daily relatives (BIL spliced with VFISX pre-2007) on panel calendar
    cash_rel = cash_rel.values

    # valid start: first month-end with PIT members AND 200d of price history
    me_with_members = [t for t in sorted(me_pos) if t >= MA_LONG - 1 and pit_mask[t].sum() > 0]
    if not me_with_members:
        raise RuntimeError("no month-end with PIT members found")
    t0 = me_with_members[0]

    sig = dict(
        px=px,
        cols=cols,
        P=P,
        Pf=Pf,
        Pfn=Pfn,
        above200=above200,
        below200=below200,
        above20=above20,
        me_pos=me_pos,
        pit_mask=pit_mask,
        gate_on=gate_on,
        cash_rel=cash_rel,
        t0=t0,
    )
    if prices_daily is None:
        _panel_cache["signals"] = sig
    return sig


# ============================================================
# STRATEGY
# ============================================================
class BreakdownAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BreakdownAlgo":
        key = mode.lower()
        if key not in BREAKDOWN_MODE_REGISTRY:
            raise ValueError(f"Unknown Breakdown mode: {mode}")
        cfg = BREAKDOWN_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return BreakdownAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(
        self,
        mode="breakdown_3pct",
        tickers=None,
        profit_target=0.03,
        ma_cross_cover=True,
        max_hold=60,
        regime_gate=False,
        short_only=False,
        index="sp500",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.profit_target = profit_target  # None = no target (ride)
        self.ma_cross_cover = bool(ma_cross_cover)
        self.max_hold = int(max_hold)
        self.regime_gate = bool(regime_gate)
        self.short_only = bool(short_only)
        self.index = index
        self.investable = []
        self.diag = {}

    # --------------------------------------------------------
    def _simulate(self, prices_daily=None):
        """Daily position simulation with entry-price/day bookkeeping.

        Signals use close t; all trades execute at close t+1 (A1).
        Weight matrix B follows Convention A: B[t] = post-execution dollar
        weights decided at close t, so the shared runner's B.shift(1) earns
        day t+1's return with day t's weights, reproducing V exactly.
        (Fixed 2026-10-13: the old beginning-of-day layout matched
        AlgoResult's unshifted equity but made the runner's official returns
        systematically one day stale.)
        Returns (V, W, X) — equity, dollar-weight matrix, price relatives.
        """
        sig = _build_signals(prices_daily)
        px, cols = sig["px"], sig["cols"]  # noqa: F841 -- tuple/annotated/multi-target assign; left as-is
        P, Pf, Pfn = sig["P"], sig["Pf"], sig["Pfn"]
        above200, below200, above20 = sig["above200"], sig["below200"], sig["above20"]
        me_pos, pit_mask = sig["me_pos"], sig["pit_mask"]
        gate_on, cash_rel = sig["gate_on"], sig["cash_rel"]
        T, N = P.shape
        t0 = sig["t0"]  # first month-end with PIT members + 200d history

        q = np.zeros(N)  # post-execution positions (as of close t-1 at loop top)
        C = 1.0  # cash as of close t-1 (loop-top invariant)
        cur_long = np.zeros(N, dtype=bool)  # sets matching q (post-execution)
        cur_short = np.zeros(N, dtype=bool)
        entry_px = np.full(N, np.nan)
        entry_day = np.full(N, -1, dtype=np.int64)
        cool = np.zeros(N, dtype=bool)  # post-cover neutral flag (A3)

        V = np.full(T, np.nan)
        W = np.zeros((T, N + 1))  # last column = CASH
        trade_ok = ~np.isnan(P)  # executable only with a real print (A6)

        pending = None  # (d_long, d_short, is_me) decided at t-1, executes at t

        n_exec = 0
        n_opened = 0
        cov_target = cov_cross = cov_time = cov_gate = 0

        for t in range(t0, T):
            C0 = C  # cash as of close t-1 (for W[t])
            q_pre = q  # holdings during day t
            if pending is not None:
                # ---- execute (at close t) orders decided at t-1 ----
                d_long, d_short, was_me = pending
                pending = None
                d_long = d_long & trade_ok[t]
                d_short = d_short & trade_ok[t]
                C = C0 * cash_rel[t]
                Vpre = C + q_pre @ Pfn[t]
                pvx = Pfn[t]
                qn = np.zeros(N)
                if not self.short_only:
                    nl = int(d_long.sum())
                    if nl:
                        qn[d_long] = (LONG_GROSS * Vpre / nl) / pvx[d_long]
                    ns = int(d_short.sum())
                    if ns:
                        qn[d_short] = (-SHORT_GROSS * Vpre / ns) / pvx[d_short]
                else:
                    ns = int(d_short.sum())
                    if ns:
                        qn[d_short] = (-SHORT_ONLY_GROSS * Vpre / ns) / pvx[d_short]
                new_s = d_short & ~cur_short
                entry_px[new_s] = pvx[new_s]
                entry_day[new_s] = t
                n_opened += int(new_s.sum())
                if not was_me:
                    # mid-month covers -> neutral until next re-screen (A3)
                    cool[cur_short & ~d_short] = True
                q = qn
                C = Vpre - q @ pvx
                cur_long, cur_short = d_long, d_short
                n_exec += 1
            else:
                C = C0 * cash_rel[t]

            Vt = C + q @ Pfn[t]
            if not np.isfinite(Vt) or Vt <= 0:
                break
            V[t] = Vt
            # Convention A: end-of-day-t post-execution weights (decided at
            # close t). q/C here are post-execution as of close t, so the
            # runner's B.shift(1) earns day t+1 with these weights.
            W[t, :N] = q * Pfn[t] / Vt
            W[t, N] = C / Vt
            if t == T - 1:
                break

            # ---- signals at close t -> desired state, executes at t+1 ----
            pv = Pf[t]
            if t in me_pos:
                cool[:] = False  # neutral ends at the re-screen (A3)
                d_long = pit_mask[t] & above200[t]
                if self.regime_gate and not gate_on[t]:
                    d_short = np.zeros(N, dtype=bool)
                else:
                    d_short = pit_mask[t] & below200[t]
                is_me = True
            else:
                d_long = cur_long & ~below200[t]  # longs exit on 200d break (A4)
                d_short = cur_short.copy()
                if self.regime_gate and not gate_on[t]:
                    cov_gate += int(d_short.sum())  # gate kills the book (A8)
                    d_short[:] = False
                else:
                    s_idx = np.flatnonzero(d_short)
                    if s_idx.size:
                        px_s = pv[s_idx]
                        hit_t = (
                            (px_s <= entry_px[s_idx] * (1.0 - self.profit_target))
                            if self.profit_target is not None
                            else np.zeros(s_idx.size, dtype=bool)
                        )
                        hit_c = above20[t, s_idx] if self.ma_cross_cover else np.zeros(s_idx.size, dtype=bool)
                        hit_m = (t - entry_day[s_idx]) >= self.max_hold
                        cover = hit_t | hit_c | hit_m
                        cov_target += int((hit_t & cover).sum())
                        cov_cross += int(((~hit_t) & hit_c & cover).sum())
                        cov_time += int((cover & ~(hit_t | hit_c)).sum())
                        d_short[s_idx[cover]] = False
                is_me = False
                if self.short_only:
                    d_long = np.zeros(N, dtype=bool)

            if not (np.array_equal(d_long, cur_long) and np.array_equal(d_short, cur_short)):
                pending = (d_long, d_short, is_me)

        # price relatives incl. CASH column; NaN -> 1.0
        X = np.ones((T, N + 1))
        with np.errstate(divide="ignore", invalid="ignore"):
            X[1:, :N] = Pfn[1:] / Pfn[:-1]
        X[1:, N] = cash_rel[1:]
        X[~np.isfinite(X)] = 1.0

        self.diag = dict(
            n_exec=n_exec,
            n_shorts_opened=n_opened,
            cov_target=cov_target,
            cov_cross=cov_cross,
            cov_time=cov_time,
            cov_gate=cov_gate,
            final_shorts=int(cur_short.sum()),
            final_longs=int(cur_long.sum()),
        )
        return V, W, X, cols

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            V, W, X, cols = self._simulate(None)
            sig0 = _build_signals(None)
        else:
            V, W, X, cols = self._simulate(prices_daily)
            sig0 = _build_signals(prices_daily)
        t0 = sig0["t0"]
        idx = sig0["px"].index[t0:]
        V = V[t0:] * initial_wealth
        W = W[t0:]
        X = X[t0:]
        Xd = pd.DataFrame(X, index=idx, columns=cols + ["CASH"])
        Bd = pd.DataFrame(W, index=idx, columns=cols + ["CASH"])
        self.investable = cols
        res = AlgoResult(Xd, Bd, initial_wealth=initial_wealth)
        res.mode = self.mode
        # sanity: runner-convention equity (B.shift(1): one-day execution lag)
        # must match the simulated V exactly. (Fixed 2026-10-13: Bd follows
        # Convention A; the old beginning-of-day layout matched AlgoResult's
        # unshifted equity instead and left the runner one day stale. Also
        # fixed a double initial_wealth multiply on sim_eq.)
        sim_eq = pd.Series(V, index=idx)
        check_port = (Bd.shift(1) * (Xd - 1.0)).sum(axis=1).fillna(0.0)
        check_eq = (1.0 + check_port).cumprod() * initial_wealth
        # rebase: day-t0's own cash_rel makes sim start at cash_rel[t0], not 1
        check_eq = check_eq / check_eq.iloc[0] * sim_eq.iloc[0]
        self.diag["equity_drift"] = float((check_eq / sim_eq - 1).abs().max())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        return self.run_daily_direct(None)


def _window_stats(eq, start, end, label):
    from utils_plotting import compute_stats

    w = eq.loc[start:end]
    if len(w) < 2:
        return f"{label}: n/a"
    compute_stats(w / w.iloc[0])
    dd = (w / w.cummax() - 1).min()
    return f"{label}: ret {(w.iloc[-1] / w.iloc[0] - 1):+.2%}, maxDD {dd:.2%}"


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("200-DAY BREAKDOWN SHORTS — validation (Maulin's idea, Oct 13 2026)")
    print("=" * 72)
    results = {}
    for mode in BREAKDOWN_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = BreakdownAlgo.from_registry(mode)
        res = algo.run(None)
        # runner convention (Convention A): one-day execution lag via B.shift(1)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).fillna(0.0)
        eq = (1.0 + port).cumprod()
        stats = compute_stats(eq)
        results[mode] = (eq, stats)
        d = algo.diag
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}",
            flush=True,
        )
        print(
            f"  execs={d['n_exec']} shorts_opened={d['n_shorts_opened']} "
            f"covers: target={d['cov_target']} cross={d['cov_cross']} "
            f"time={d['cov_time']} gate={d['cov_gate']} "
            f"final L/S={d['final_longs']}/{d['final_shorts']}",
            flush=True,
        )

    # subperiods for the best mode (by Sharpe)
    best = max(results, key=lambda m: results[m][1]["Sharpe"])
    eq = results[best][0]
    print(f"\n--- subperiods for best mode: {best} ---")
    print("  " + _window_stats(eq, "2008-01-01", "2008-12-31", "2008"))
    print("  " + _window_stats(eq, "2020-02-19", "2020-12-31", "COVID crash+rebound"))
    print("  " + _window_stats(eq, "2020-02-19", "2020-03-31", "COVID crash leg"))
    # T-bill baseline over the same window for the short-only thesis test
    _, cash_rel, _ = _load_panels()
    tb = cash_rel.loc[eq.index].cumprod()
    from utils_plotting import compute_stats as cs

    s = cs(tb / tb.iloc[0])
    print(f"\n  BIL buy-and-hold same window: CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
