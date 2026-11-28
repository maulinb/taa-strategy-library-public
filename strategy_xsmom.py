#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): xsmom_6m_shortonly, xsmom_6m_shortonly_gated moved to research/sandbox/sandbox_strategy_xsmom.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

CROSS-SECTIONAL MOMENTUM LONG-SHORT within the S&P 500 (Maulin's idea).
-----------------------------------------------------------------------
Each month-end, rank S&P 500 point-in-time members by total return over a
lookback window; go LONG the top decile and SHORT the bottom decile,
dollar-neutral, equal-weight, monthly rebalance, next-day execution.

Modes (10):
  xsmom_1m_ls            1-month lookback, long-short, equal-weight
  xsmom_3m_ls            3-month lookback, long-short, equal-weight
  xsmom_6m_ls            6-month lookback, long-short, equal-weight
  xsmom_12m_ls           12-1 lookback (skip most recent month), long-short
  xsmom_6m_gated         6m ranking; LONG winners always, SHORT losers ONLY
                         when SPY < 200-day MA at month-end (else short
                         sleeve sits in BIL). Maulin's opportunistic thesis.
  xsmom_12m_gated        same gating with 12-1 ranking
  xsmom_6m_shortonly     SHORT-ONLY bottom-decile losers (6m), no long leg
  xsmom_6m_shortonly_gated  short losers ONLY when SPY < 200d MA, else 100% BIL
                         -- THE thesis test: does shorting beat cash in
                         downturns?
  xsmom_6m_capw          6m long-short, cap-weighted within legs
  xsmom_6m_stop          6m long-short with a 20% stop-loss on shorts
                         (cover any short that rallies 20% above entry;
                         re-short next rebalance if still bottom-decile)

WEIGHT CONVENTION (sleeve terms): long-short modes are dollar-neutral --
long leg sums to +0.5, short leg to -0.5 (net 0, gross 1.0). Short-only
modes are 100% gross short (weights sum to -1.0). Gated modes park the
inactive short sleeve in BIL so invested capital stays 1.0 throughout.

SOURCE:
  - Idea: Maulin (Oct 13, 2026) -- "within SPY, short the stocks that are
    down and long the ones that are up"; explicitly asked to test the
    regime-gated variant (short losers only when SPY < 200d MA).
  - Jegadeesh & Titman (1993, JF), "Returns to Buying Winners and Selling
    Losers": 6-month formation / 6-month holding long-short momentum earns
    ~1%/month (1965-1989, CRSP all-stocks). The 12-1 convention (skip the
    most recent month) follows Jegadeesh (1990, JF) on short-term reversal.
  - Daniel & Moskowitz (2016, JFE), "Momentum Crashes": momentum's left
    tail -- long-short momentum suffers rare violent crashes when losers
    snap back (e.g. 2009). Motivates the xsmom_6m_stop and gated variants.
  - Status: ORIGINAL RESEARCH (Maulin's construction). The 12-1 ranking is
    a verified J-T convention; decile long-short on PIT S&P 500, the gate,
    and the stop are our construction.
  - Context: the library's existing 52-week-high long-short mode printed
    -7.53% CAGR / -91.73% MaxDD -- naive "short losers" fails; this file
    is the ablation to find what (if anything) works.
  - What we implemented: monthly-rebalanced decile long-short on PIT S&P
    500 members, lookbacks 1/3/6/12-1, equal-weight (capw variant uses
    price x shares outstanding), next-day execution.
  - Deviations from J-T (1993): large-cap PIT universe (paper: CRSP
    all-stocks); 1-month holding/rebalance (paper: 6-month holding with
    overlapping portfolios); no transaction costs.
  - Validation (measured; signals 1996-01-31 -> 2026-09-30, equity to
    2026-10-09, next-day execution, no costs; CAGR / Sharpe / MaxDD;
    re-measured 2026-10-15 after the EXEC_LAG 2->1 fix and the SPY-gate
    ffill fix -- prior numbers were measured with a 3-day execution lag
    and a never-firing gate):
      xsmom_1m_ls              -2.60% / -0.24 / -66.46%
      xsmom_3m_ls              -3.86% / -0.31 / -78.87%
      xsmom_6m_ls              -3.99% / -0.31 / -82.55%
      xsmom_12m_ls             -2.39% / -0.18 / -79.02%
      xsmom_6m_gated           +3.41% / +0.26 / -56.51%
      xsmom_12m_gated          +4.26% / +0.32 / -55.21%
      xsmom_6m_shortonly      -23.89% / -0.79 / -99.98%
      xsmom_6m_shortonly_gated -10.45% / -0.41 / -96.86%
      xsmom_6m_capw (2016-02-28 ->) +3.40% / +0.23 / -21.67%
      xsmom_6m_stop            -2.94% / -0.25 / -76.19%
    BIL buy-and-hold over the same window: 1.28% CAGR (2.19% over the
    2016+ capw window).
    Verdict: unconditional cross-sectional long-short on large-cap PIT is
    a consistent loser -- the short leg is the poison (-23.89% CAGR
    standalone, -99.98% MaxDD, far worse than T-bills). Maulin's gate
    rescues the idea: shorting losers ONLY when SPY < 200d MA turns the
    6m LS from -3.99% into +3.41% CAGR (gate on 23.6% of months) and
    the short-only leg from -23.89% to -10.45%. The 20% stop helps at the
    margin (+1.05pp CAGR, +6.4pp MaxDD vs plain 6m LS).
    Cap-weighting beats equal-weight over 2016+ (+3.40% vs -0.79%
    same-window). Best lookback is 12-1 (-2.39%) among a bad lot; 1m
    (-2.60%) beats 3m/6m. J-T's ~1%/mo does NOT transfer to large-cap
    PIT with monthly rebalancing -- consistent with the library's
    52wkhigh_longshort failure (-7.53% / -91.73%).

ALGORITHM INTUITION:
  Bets that relative strength persists at 1-12 month horizons (slow
  information diffusion / herding / disposition effects) on BOTH tails:
  winners keep drifting up, losers keep drifting down. Dollar-neutrality
  isolates the cross-sectional spread from market beta. Maulin's gated
  thesis: the short leg is opportunistic -- losers' drift is most
  harvestable when the broad market is already weak (SPY < 200d MA), and
  shorting into strength just funds short squeezes. The 20% stop is the
  Daniel-Moskowitz insurance: momentum crashes come from losers snapping
  back, so cut any short that rallies 20% off entry.

WHEN IT WORKS:
  Persistent trends and grinding bears: winners compound, losers bleed,
  and the short leg pays (2008, 2022 for the gated modes). Leadership
  rotations that play out over months rather than days.

WHEN IT DOESN'T:
  V-shaped reversals / momentum crashes (Mar-2009, Mar-Apr 2020): prior
  losers snap back hardest and the short book gets squeezed -- the known
  Daniel-Moskowitz failure mode, which is exactly what the gate and the
  20% stop are designed to dampen. Also choppy range-bound markets where
  1-month ranking whipsaws on short-term reversal.

PAPER-UNIQUE ITEMS:
  - PIT S&P 500 via members_on("sp500", date); candidates need full
    lookback price history (no warmup zero-filling, per standing rule).
  - Decile long-short: top 10% long / bottom 10% short by L-month total
    return; 12m mode uses 12-1 (most recent month skipped).
  - Next-day execution: signal at month-end close, trade at the NEXT
    close (weights shifted 2 trading days).
  - Sleeve weights: LS legs +-0.5 (dollar-neutral); short-only -1.0 gross;
    gated modes park the inactive short sleeve in BIL.
  - Gate: SPY close < 200-day MA at month-end (SPY on its own 1993+
    calendar so the MA is valid from the first signal).
  - Stop: 20% above entry close on shorts; cover at that close, re-short
    next rebalance if still bottom-decile.
  - Cap-weighting: month-end close x shares outstanding from the PIT
    fundamentals panel (history starts 2016-01-31, so xsmom_6m_capw starts
    2016 -- documented, not backfilled).
  - Cash leg "BIL": BIL total return from 2007-05-30; SHY (1-3y Treasury)
    2002-07-30 -> 2007-05-29 as proxy; 0% before 2002 (no T-bill series in
    the repo -- flagged, comparisons vs cash are cleanest post-2007).

DRAWDOWN ANATOMY (measured 1996-01-31 -> 2026-10-09; re-measured
2026-10-15 after the EXEC_LAG 2->1 fix and the SPY-gate ffill fix):
  - xsmom_6m_ls: peak 2000-03-10, trough 2025-03-10, -82.55%, NEVER
    recovered. Cause: 25 years of grinding decay -- shorting losers
    funded every V-recovery of the secular bull market while the long
    winners leg earned nothing extra. Mechanism: dollar-neutral
    large-cap momentum has no edge at monthly rebalance; the short book
    pays full short-squeeze price on each rebound. [observed]
  - xsmom_6m_gated: peak 2008-01-09, trough 2009-05-08, -56.51%,
    recovered 2021-01-12 (13 years). Cause: GFC short-squeeze -- the
    Dec-2008 short book rallied hard into year-end while the gate kept
    the short sleeve live through the snapback; the gated sleeve lost
    -9.04% in Dec-2008 alone (-23.26% for full-year 2008). Mechanism:
    textbook Daniel-Moskowitz momentum crash; the monthly gate cannot
    dodge an intra-month snapback. [observed]
  - xsmom_6m_shortonly_gated: peak 1996-01-31, trough 2025-05-13,
    -96.86%, never recovered. Path: steady bleed across three decades --
    the short book pays full short-squeeze price on every V-recovery
    (2003, 2009, 2020) while BIL parking in the 76% of gate-off months
    cannot offset the left tail. Lesson: even gated, the short leg's
    left tail dominates its mean. [observed]
  Lesson: on large-cap PIT the short-losers leg is uninvestable
  standalone (Q1: no, it does not beat T-bills). Only the gated
  long-short -- long winners always, shorts only when SPY < 200d MA --
  clears cash (+3.41%/+4.26% CAGR), and even it needed 13 years to
  recover from 2008-09.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: validation output below (run: python3 strategy_xsmom.py)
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

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_prices.parquet"],
    "csv": ["taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
TAA_CACHE = os.path.join(DATA, "taa_prices.csv")  # BIL / SHY / SPY
SHARES_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")

EXEC_LAG = 1  # signal at month-end close -> trade at NEXT close (Convention A:
# inner shift(1) + the runner's unconditional B.shift(1) = 2-day
# execution lag, matching the paper's next-close execution)
MIN_CAND = 10  # minimum candidates to form deciles


# ============================================================
# MODE REGISTRY
# ============================================================
XSMOM_MODE_REGISTRY = {
    "xsmom_1m_ls": {
        "label": "1m cross-sectional momentum, dollar-neutral long-short, equal-weight",
        "citation": "Maulin's idea (2026); ranking convention after Jegadeesh & Titman (1993).",
        "tickers": {"cash": "BIL"},
        "lookback": 1,
        "skip": False,
        "sleeve": "ls",
    },
    "xsmom_3m_ls": {
        "label": "3m cross-sectional momentum, dollar-neutral long-short, equal-weight",
        "citation": "Maulin's idea (2026); ranking convention after Jegadeesh & Titman (1993).",
        "tickers": {"cash": "BIL"},
        "lookback": 3,
        "skip": False,
        "sleeve": "ls",
    },
    "xsmom_6m_ls": {
        "label": "6m cross-sectional momentum, dollar-neutral long-short, equal-weight",
        "citation": "Maulin's idea (2026); J-T (1993) 6-month formation.",
        "tickers": {"cash": "BIL"},
        "lookback": 6,
        "skip": False,
        "sleeve": "ls",
    },
    "xsmom_12m_ls": {
        "label": "12-1 cross-sectional momentum, dollar-neutral long-short, equal-weight",
        "citation": "Maulin's idea (2026); 12-1 after Jegadeesh (1990) / J-T (1993).",
        "tickers": {"cash": "BIL"},
        "lookback": 12,
        "skip": True,
        "sleeve": "ls",
    },
    "xsmom_6m_gated": {
        "label": "6m momentum LS; long winners always, short losers only when SPY<200d MA (else BIL)",
        "citation": "Maulin's opportunistic thesis (2026): short losers only in weak markets.",
        "tickers": {"cash": "BIL"},
        "lookback": 6,
        "skip": False,
        "sleeve": "ls_gated",
    },
    "xsmom_12m_gated": {
        "label": "12-1 momentum LS; long winners always, short losers only when SPY<200d MA (else BIL)",
        "citation": "Maulin's opportunistic thesis (2026) with 12-1 ranking.",
        "tickers": {"cash": "BIL"},
        "lookback": 12,
        "skip": True,
        "sleeve": "ls_gated",
    },
    "xsmom_6m_capw": {
        "label": "6m momentum long-short, cap-weighted within legs (2016+ on shares history)",
        "citation": "Weighting ablation vs equal-weight xsmom_6m_ls.",
        "tickers": {"cash": "BIL"},
        "lookback": 6,
        "skip": False,
        "sleeve": "ls_capw",
    },
    "xsmom_6m_stop": {
        "label": "6m momentum long-short with 20% stop-loss on shorts",
        "citation": "Daniel & Moskowitz (2016) momentum-crash insurance: cut squeezing shorts.",
        "tickers": {"cash": "BIL"},
        "lookback": 6,
        "skip": False,
        "sleeve": "ls_stop",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "XSMomAlgo": [
        "xsmom_1m_ls",
        "xsmom_3m_ls",
        "xsmom_6m_ls",
        "xsmom_12m_ls",
        "xsmom_6m_gated",
        "xsmom_12m_gated",
        "xsmom_6m_capw",
        "xsmom_6m_stop",
    ],
}


# ============================================================
# DATA LOADING (shared across modes)
# ============================================================
_panel_cache = {}
_pit_cache = {}


def _load_panels():
    """Constituent closes + BIL panel, monthly closes, momentum panels,
    monthly SPY<200d gate, monthly shares-outstanding (PIT)."""
    if "P" in _panel_cache:
        return _panel_cache["P"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    const = list(px.columns)
    taa = pd.read_csv(TAA_CACHE, parse_dates=["Date"]).set_index("Date").sort_index()
    td = px.index

    # ---- cash leg "BIL": BIL total return, spliced with SHY pre-2007-05-30,
    #      0% before SHY inception (2002-07-30) -- no T-bill series in repo.
    bil = taa["BIL"].reindex(td).ffill()
    shy = taa["SHY"].reindex(td).ffill()
    cash_ret = bil.pct_change(fill_method=None)
    cash_ret = cash_ret.where(cash_ret.notna(), shy.pct_change(fill_method=None)).fillna(0.0)
    cash_px = (1.0 + cash_ret).cumprod()

    panel = px.copy()
    panel["BIL"] = cash_px.values
    panel = panel[["BIL"] + const]

    # ---- month-end trading days; drop the incomplete trailing month only
    # (note: do NOT filter on is_month_end -- the last *trading* day of a
    # month is often not the calendar month-end, e.g. Apr 1995 ended Fri 4/28)
    me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
    if not me[-1].is_month_end:
        me = me[:-1]  # partial final month: no signal
    px_m = px.loc[me]

    # ---- momentum panels on month-end closes
    moms = {
        (1, False): px_m / px_m.shift(1) - 1.0,
        (3, False): px_m / px_m.shift(3) - 1.0,
        (6, False): px_m / px_m.shift(6) - 1.0,
        (12, True): px_m.shift(1) / px_m.shift(13) - 1.0,  # 12-1: skip newest
    }

    # ---- SPY 200-day gate on SPY's own daily calendar (valid from late 1993)
    # ffill first: the TAA panel is a union calendar, so SPY is NaN on market
    # holidays; without ffill, min_periods=200 makes the MA NaN almost always
    # and the gate never fires (found 2026-10-15: gate was 0/381 months).
    spy = taa["SPY"].sort_index().ffill()
    ma200 = spy.rolling(200, min_periods=200).mean()
    gate = (spy < ma200).reindex(me).fillna(False)

    # ---- shares outstanding, monthly PIT (history starts 2016-01-31)
    sh = pd.read_parquet(ensure_cache("fundamentals_ttm_pit.parquet"))["shares"]
    sh.columns = [c.replace(".", "-") for c in sh.columns]
    sh_m = sh.reindex(me).ffill()

    P = {"panel": panel, "px": px, "px_m": px_m, "me": me, "moms": moms, "gate": gate, "sh_m": sh_m, "const": const}
    _panel_cache["P"] = P
    return P


def _pit(d):
    key = d.isoformat()[:10] if hasattr(d, "isoformat") else str(d)[:10]
    if key not in _pit_cache:
        _pit_cache[key] = set(members_on("sp500", key))
    return _pit_cache[key]


# ============================================================
# STRATEGY
# ============================================================
class XSMomAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "XSMomAlgo":
        key = mode.lower()
        if key not in XSMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown XSMom mode: {mode}")
        cfg = XSMOM_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return XSMomAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="xsmom_6m_ls", tickers=None, lookback=6, skip=False, sleeve="ls", index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.cash_col = self.tickers.get("cash", "BIL")
        self.lookback = int(lookback)
        self.skip = bool(skip)
        self.sleeve = sleeve
        self.index = index
        self.investable = []
        self._B_m = None
        self._diag = {}

    # --------------------------------------------------------
    def _compute_monthly_weights(self):
        P = _load_panels()
        px_m, me = P["px_m"], P["me"]
        mom = P["moms"][(self.lookback, self.skip)]
        gate = P["gate"]
        sh_m = P["sh_m"]
        const = P["const"]
        cols = [self.cash_col] + const
        B = pd.DataFrame(0.0, index=me, columns=cols)
        n_sig = 0
        n_gate_on = 0
        first_sig = None
        for M in me:
            mrow = mom.loc[M].dropna()
            if mrow.empty:
                continue
            pit = _pit(M.date())
            cand = mrow.index[mrow.index.isin(pit)]
            if len(cand) == 0:
                continue
            mcap = None
            if self.sleeve == "ls_capw":
                srow = sh_m.loc[M].reindex(cand).dropna()
                srow = srow[srow > 0]
                if srow.empty:
                    continue
                mcap = (px_m.loc[M].reindex(srow.index) * srow).dropna()
                mcap = mcap[mcap > 0]
                cand = mcap.index
            if len(cand) < MIN_CAND:
                continue
            ranked = mrow.loc[cand].sort_values(ascending=False)
            d = max(1, len(cand) // 10)
            longs = ranked.index[:d].tolist()
            shorts = ranked.index[-d:].tolist()
            gate_on = bool(gate.loc[M])
            n_sig += 1
            n_gate_on += int(gate_on)
            if first_sig is None:
                first_sig = M
            if self.sleeve in ("ls", "ls_stop"):
                B.loc[M, longs] = 0.5 / d
                B.loc[M, shorts] = -0.5 / d
            elif self.sleeve == "ls_capw":
                wl = mcap.loc[longs]
                ws = mcap.loc[shorts]
                B.loc[M, longs] = (0.5 * wl / wl.sum()).values
                B.loc[M, shorts] = (-0.5 * ws / ws.sum()).values
            elif self.sleeve == "ls_gated":
                B.loc[M, longs] = 0.5 / d
                if gate_on:
                    B.loc[M, shorts] = -0.5 / d
                else:
                    B.loc[M, self.cash_col] = 0.5
            elif self.sleeve == "short":
                B.loc[M, shorts] = -1.0 / d
            elif self.sleeve == "short_gated":
                if gate_on:
                    B.loc[M, shorts] = -1.0 / d
                else:
                    B.loc[M, self.cash_col] = 1.0
            else:
                raise ValueError(f"Unknown sleeve: {self.sleeve}")
        self._diag = {
            "n_signals": n_sig,
            "gate_on_frac": (n_gate_on / n_sig) if n_sig else float("nan"),
            "first_signal": first_sig,
            "last_signal": None,  # filled below
        }
        self._diag["last_signal"] = (
            B.loc[(B.abs().sum(axis=1) > 1e-12)].index.max() if (B.abs().sum(axis=1) > 1e-12).any() else None
        )
        self.investable = cols
        self._B_m = B
        return B

    def compute_valid_start_date(self, B_m):
        nz = B_m.abs().sum(axis=1) > 1e-12
        return nz[nz].index[0] if nz.any() else B_m.index[0]

    # --------------------------------------------------------
    def _apply_stop_loss(self, B_d, B_m, panel):
        """Cover any short that rallies 20% above its entry (execution)
        close; the cover holds until the next rebalance."""
        td = B_d.index
        px = panel
        sig_months = B_m.index[(B_m < 0).any(axis=1)]
        for i, M in enumerate(sig_months):
            after_M = td[td > M]
            if len(after_M) == 0:
                continue
            E = after_M[0]  # execution close: next trading day after signal
            if i + 1 < len(sig_months):
                E_next = td[td > sig_months[i + 1]][0]
            else:
                E_next = td[-1]
            shorts = B_m.columns[B_m.loc[M] < 0].tolist()
            if not shorts:
                continue
            entry = px.loc[E, shorts]
            win = td[(td > E) & (td <= E_next)]
            if len(win) == 0:
                continue
            ratio = px.loc[win, shorts].div(entry)
            trig = ratio >= 1.20
            for s in shorts:
                col = trig[s].fillna(False)
                if col.any():
                    t_star = col[col].index[0]
                    # Cover holds until the next rebalance: E_next is the
                    # first live day of the next rebalance's book, so a
                    # still-bottom-decile name re-shorted there keeps its
                    # first day (the old mask zeroed it too). Only the
                    # final cohort has no next book, so it covers through
                    # the end of the panel.
                    if i + 1 < len(sig_months):
                        mask = (B_d.index > t_star) & (B_d.index < E_next)
                    else:
                        mask = (B_d.index > t_star) & (B_d.index <= E_next)
                    B_d.loc[mask, s] = 0.0
        return B_d

    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights()
        start = self.compute_valid_start_date(B_m)
        P = _load_panels()
        panel = prices_daily if prices_daily is not None else P["panel"]
        px = panel.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Next-day execution: signal at month-end close M trades at the next
        # close. EXEC_LAG=1 puts weights at M+1; the runner's unconditional
        # B.shift(1) applies them from M+2 -- a 2-day total execution lag,
        # matching the paper's next-close execution (Convention A).
        B_d = B_m.reindex(px.index).ffill().shift(EXEC_LAG).fillna(0.0).reindex(columns=panel.columns).fillna(0.0)
        if self.sleeve == "ls_stop":
            B_d = self._apply_stop_loss(B_d, B_m, panel.loc[start:])
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        P = _load_panels()
        return self.run_daily_direct(P["panel"])


def _subperiod_ret(eq, start, end):
    e = eq.loc[start:end]
    if len(e) < 2:
        return float("nan")
    return e.iloc[-1] / e.iloc[0] - 1.0


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("CROSS-SECTIONAL MOMENTUM LONG-SHORT (S&P 500 PIT) — validation")
    print("=" * 72)
    P = _load_panels()
    cash_px = P["panel"]["BIL"]
    results = {}
    for mode in XSMOM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = XSMomAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        results[mode] = (eq, stats, algo._diag)
        d = algo._diag
        # BIL buy-and-hold over the same window (answers Q1 cleanly)
        cb = cash_px.loc[eq.index]
        bil_cagr = (cb.iloc[-1] / cb.iloc[0]) ** (252 / max(len(cb) - 1, 1)) - 1.0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  | BIL B&H CAGR {bil_cagr:.2%}  "
            f"| signals {d['n_signals']} gate-on {d['gate_on_frac']:.1%}",
            flush=True,
        )

    print("\n" + "=" * 72)
    print("ANSWERS")
    print("=" * 72)
    # Q1–Q3 use the quarantined short-only modes (Oct 31, 2026); the
    # sandbox copy still runs them. Skip here when they are absent.
    if "xsmom_6m_shortonly" in results and "xsmom_6m_shortonly_gated" in results:
        # Q1: short-only vs T-bills
        eq_so, s_so, _ = results["xsmom_6m_shortonly"]
        cb = cash_px.loc[eq_so.index]
        bil_cagr = (cb.iloc[-1] / cb.iloc[0]) ** (252 / max(len(cb) - 1, 1)) - 1.0
        print(
            f"Q1 short-only vs T-bills: short-only CAGR {s_so['CAGR']:.2%} "
            f"(Sharpe {s_so['Sharpe']:.2f}, MaxDD {s_so['MaxDD']:.2%}) vs "
            f"BIL B&H {bil_cagr:.2%} over {eq_so.index[0].date()}->"
            f"{eq_so.index[-1].date()}"
        )
        # Q2: gated vs unconditional shorting
        _, s_gso, d_gso = results["xsmom_6m_shortonly_gated"]
        print(
            f"Q2 gated short-only vs unconditional: gated CAGR {s_gso['CAGR']:.2%} "
            f"(Sharpe {s_gso['Sharpe']:.2f}, MaxDD {s_gso['MaxDD']:.2%}) vs "
            f"unconditional {s_so['CAGR']:.2%} (Sharpe {s_so['Sharpe']:.2f}, "
            f"MaxDD {s_so['MaxDD']:.2%}); gate-on {d_gso['gate_on_frac']:.1%} "
            f"of months"
        )
        # Q3: 2008 and Mar-2020 for gated short-only
        eq_gso = results["xsmom_6m_shortonly_gated"][0]
        r2008 = _subperiod_ret(eq_gso, "2008-01-01", "2008-12-31")
        rcovid = _subperiod_ret(eq_gso, "2020-02-19", "2020-03-31")
        rmar20 = _subperiod_ret(eq_gso, "2020-03-01", "2020-03-31")
        print(
            f"Q3 gated short-only: 2008 = {r2008:.2%}; 2020-02-19->2020-03-31 = {rcovid:.2%}; Mar-2020 month = {rmar20:.2%}"
        )
    else:
        print("  (Q1–Q3 short-only answers live in the quarantined sandbox copy)")
    # Q4: stop vs plain LS
    _, s_stop, _ = results["xsmom_6m_stop"]
    _, s_ls, _ = results["xsmom_6m_ls"]
    print(
        f"Q4 stop-loss vs plain 6m LS: stop CAGR {s_stop['CAGR']:.2%} "
        f"(Sharpe {s_stop['Sharpe']:.2f}, MaxDD {s_stop['MaxDD']:.2%}) vs "
        f"plain {s_ls['CAGR']:.2%} (Sharpe {s_ls['Sharpe']:.2f}, "
        f"MaxDD {s_ls['MaxDD']:.2%})"
    )
    # Q5: best lookback
    print("Q5 lookback ranking (long-short, equal-weight):")
    for m in ["xsmom_1m_ls", "xsmom_3m_ls", "xsmom_6m_ls", "xsmom_12m_ls"]:
        s = results[m][1]
        print(f"    {m}: CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
    # capw vs ew over the capw window
    eq_capw, s_capw, _ = results["xsmom_6m_capw"]
    eq_ls6 = results["xsmom_6m_ls"][0].loc[eq_capw.index]
    s_ls6 = compute_stats(eq_ls6)
    print(
        f"capw vs equal-weight (common {eq_capw.index[0].date()}->"
        f"{eq_capw.index[-1].date()} window): capw CAGR {s_capw['CAGR']:.2%} "
        f"(Sharpe {s_capw['Sharpe']:.2f}, MaxDD {s_capw['MaxDD']:.2%}) vs "
        f"EW {s_ls6['CAGR']:.2%} (Sharpe {s_ls6['Sharpe']:.2f}, "
        f"MaxDD {s_ls6['MaxDD']:.2%})"
    )


if __name__ == "__main__":
    main()
