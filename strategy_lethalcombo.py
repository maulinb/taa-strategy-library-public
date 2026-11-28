#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FAMA "LETHAL COMBINATION" + DHS (2020) FIN ISSUANCE SHORTS, CREDIT-GATED.
=======================================================================
Academic basis (two legs):

1. Fama & French (2015, JFE), "A five-factor asset pricing model" +
   Fama (2016), "Choosing Factors" (DFA talk notes:
   https://faculty.chicagobooth.edu/-/media/faculty/eugene-fama/teaching/private/readings/choosing-factors.pdf).
   The "lethal combination": small firms that invest aggressively
   DESPITE low profitability earn deeply negative average returns. Fama
   (2016) shows the short leg of the RMW (profitability) factor — short
   weak-profitability small stocks — had the largest marginal factor
   contribution when added to the market + HML + CMA model.

2. Daniel, Hirshleifer & Sun (2020, RFS), "Short- and Long-Horizon
   Behavioral Factors": the FIN factor shorts heavy NET SHARE ISSUERS
   (long low-issuance). Works in LARGE caps (borrowable), unlike most
   microcap anomalies.

Regime gate (Maulin's thesis, our construction — not in either paper):
short books are ON only when credit stress is elevated = BAML HY OAS
(FRED BAMLH0A0HYM2) above its trailing 12-month MA at month-end;
otherwise 100% BIL. The thesis: anomaly shorts are crash-convexity
trades — cheap in calm markets, paid in distressed ones.

Modes:
  lethal_short  — unconditional annual lethal-combo short book
  lethal_gated  — lethal shorts only in credit stress, else BIL
  fin_short     — unconditional annual high-issuance short book (large-cap)
  fin_gated     — issuance shorts only in credit stress, else BIL

CITATIONS:
  - Fama & French (2015, JFE): five-factor model; small/low-profit/
    high-investment portfolio is the worst corner of the 2x2x2x2 sorts.
  - Fama (2016) "Choosing Factors": "lethal combination" phrasing; the
    weak-profitability small-stock short had the largest marginal
    factor contribution.
  - Daniel, Hirshleifer & Sun (2020, RFS): FIN = short top-decile net
    share issuers (1y change in shares outstanding); long low-issuance.
  - Cooper, Gulen & Schill (2008, JF): asset-growth anomaly (the
    "invest aggressively" leg).

ASSUMPTIONS (flagged):
  - A1: Universe = S&P 500 PIT members via members_on(). The papers use
    CRSP small caps for the lethal combination — we document that
    S&P 500 is large-cap, so "small" is RELATIVE: below-median market
    cap WITHIN the S&P 500. This is a large-cap-tilted proxy of the
    paper's corner and should UNDERSTATE the paper's effect.
  - A2: Operating profitability = gp_ttm/ta (gross profitability over
    assets), with fallback to ni_ttm/equity (ROE) where gp_ttm is
    missing. Both are standard paper proxies (FF 2015 uses OP =
    (revenue - COGS - SG&A - interest)/book equity; Novy-Marx uses
    GP/assets). Requiring BOTH would halve coverage; fallback is ours.
  - A3: Asset growth = ta[T]/ta[T-12] - 1 on PIT quarterly balance
    sheets (acceptedDate <= T). DHS FIN issuance = shares[T]/
    shares[T-12] - 1.
  - A4: Annual formation at end of JUNE (Fama-French/DHS June timing),
    held 12 months; next-day execution (signal at T earns from T+1) —
    the elder_triple_ls lesson (same-day capture fabricated an 80%
    CAGR) is enforced here via B_d.shift(1).
  - A5: Equal-weight shorts, -1/N each (100% gross short exposure);
    cash leg of the short financed at 0% (rf_rate=0 in AlgoResult).
    NO BORROW COSTS modeled — flagged A9.
  - A6: Credit gate checked MONTHLY at month-end (spread > trailing
    12m MA) even though selection is annual; gated modes go 100% BIL
    when the gate is off. The annual cohort rides through
    intra-year gate flips (selection is annual, timing is monthly).
  - A7: Gated modes' valid start = first June formation (June 2017;
    fundamentals panel starts 2016-01 so 12m lags need 2017). Pre-
    formation months are emitted as 0 weight, never zero-filled with
    backtest returns (plotting/data-availability rule).
  - A8: PIT discipline: members_on("sp500", T) AND the fundamentals
    panel (acceptedDate <= T PIT build). Market cap = shares[T] x
    month-end close.
  - A9 (BORROW COSTS — FLAG): shorts are modeled at zero borrow cost,
    100% availability, no recalls. Real-world short of distressed-ish
    names (lethal combo) runs 0.3-2%+ annualized, with hard-to-borrow
    spikes; large-cap FIN shorts are mostly general-collateral
    (~25-50bp). Treat reported CAGRs as PRE-BORROW-COST; the lethal
    leg is the more borrow-sensitive of the two.

SOURCE:
  - Paper/site: Fama & French (2015, JFE); Fama (2016) "Choosing
    Factors"; Daniel, Hirshleifer & Sun (2020, RFS).
  - URL: choosing-factors.pdf (given); DHS via journal.
  - Status: LABELED RECONSTRUCTION. The lethal-combination is a paper
    prose finding (no standalone published rule to clone); the FIN
    factor's June net-issuance sort is implemented from DHS's
    described construction. Our thresholds (bottom/top 30% instead of
    deciles) are OUR choice for S&P 500 sample size (~150-500 names —
    deciles would be <20 stocks per corner).
  - What we implemented: annual June sort on S&P 500 PIT: lethal =
    below-median mcap AND bottom-30% gp_ttm/ta AND top-30% 1y asset
    growth; FIN = top-30% 1y net share issuance; equal-weight shorts;
    monthly BAML HY OAS > 12m MA credit gate (our addition).
  - Our deviations: (1) S&P 500 large-cap PIT vs CRSP all-stocks (the
    paper's lethal corner lives in small caps; ours is below-median
    within large caps — dilutes the effect, honest direction);
    (2) 30% cutoffs vs paper decile/2x3 sorts (sample-size choice);
    (3) gp_ttm/ta with ni_ttm/equity fallback vs FF's exact OP
    definition; (4) credit gate is Maulin's thesis, no paper claims
    it; (5) window 2017-07 -> 2026-10 (fundamentals coverage) vs
    papers' 1963+/1972+ long histories.
  - Validation: measured 2017-08-01 -> 2026-10-09 (first June formation
    2017; fundamentals panel starts 2016-01). Pre-borrow-cost, no paper
    level benchmark exists (papers are long-short factor returns on
    CRSP, 1963+/1972+; ours are short-ONLY books on S&P 500 PIT in a
    9-year bull market — the sign is expected, the TEST is the
    selection's marginal value vs a naive short):
      lethal_short  -13.39% CAGR / -0.56 Sharpe / -83.28% MaxDD
      lethal_gated   -3.43% CAGR / -0.18 Sharpe / -47.68% MaxDD
      fin_short     -14.94% CAGR / -0.79 Sharpe / -78.70% MaxDD
      fin_gated      -5.87% CAGR / -0.38 Sharpe / -47.50% MaxDD
    Gate on 37/112 months (33%). Avg book: lethal 16.6 names, fin 128.7.
    Marginal-value check: terminal wealth of the short books vs a naive
    -SPY short over the same window: lethal +32.9%, fin +12.7% AHEAD of
    -SPY — the selection carries real anomaly alpha (corr(short,SPY)
    = -0.77 lethal / -0.93 fin), but bull-market beta swamps it in a
    short-only book. Thesis test (credit gate): 2020 lethal_gated +0.9%,
    fin_gated -8.1% — shorts fired in the crash (lethal book +74%
    Feb-19->Mar-18 2020) but the slow-decaying 12m-MA gate held them
    through the V-recovery (-37% by Apr-30); 2008 unavailable (window
    starts 2017). 2022 bear: gated +5.6%/+6.2% (thesis worked). 2019
    melt-up: gated -22.1%/-23.4% — the carry pain the gate is meant
    to avoid, whipsawing at the threshold (4 gate flips in 2019).
    Verdict: half-confirmed — crash-convexity is real, but a 12m-MA
    HY OAS gate is too slow to harvest it cleanly. [observed]

ALGORITHM INTUITION:
  Bets that the market underprices the joint signal of (a) weak
  operating profitability AND (b) aggressive asset growth in smaller
  firms — the combination Fama calls "lethal" because such firms keep
  destroying capital the market hasn't repriced yet; and (c) heavy
  net share issuance, which Daniel-Hirshleifer-Sun show predicts
  poor returns even in borrowable large caps (issuance as a
  mispricing/overvaluation tell). The credit gate adds a timing bet:
  these shorts are funded lottery tickets in calm markets and pay in
  distress, so hold cash (BIL) until credit spreads say distress is
  on.

WHEN IT WORKS:
  Credit-stress and deleveraging regimes where weak issuers get
  repriced: 2008-09 (out of our window), Mar-2020, 2022 bear, Q1-2025
  tariff selloff. FIN shorts harvest the steady drip of over-issuance
  mispricing; the gate avoids paying the carry in melt-ups.

WHEN IT DOESN'T:
  Melt-ups and issuance-fueled rallies (2020-21 SPAC/meme issuance
  boom, 2023-24 AI capex): high-growth/high-issuance names lead, the
  short book bleeds. The gate mitigates but does not eliminate this —
  spreads can stay calm while speculative issuance runs. Long-only
  holders of the same names outperform the short in any sustained
  bull market.

PAPER-UNIQUE ITEMS:
  - June formation timing (FF/DHS convention) on PIT S&P 500 members;
    lethal triple-intersection: below-median mcap x bottom-30%
    gp_ttm/ta x top-30% 1y asset growth.
  - FIN: top-30% 1y net share issuance, no size filter (DHS: works in
    large caps).
  - Monthly credit gate: BAML HY OAS > trailing 12m MA at month-end;
    annual cohort rides through monthly gate flips.
  - Equal-weight -1/N shorts; BIL (100%) when gate off.

DRAWDOWN ANATOMY (measured 2017-08-01 -> 2026-10-09, pre-borrow-cost;
all episodes [observed]):
  - lethal_short, episode 1: peak 2020-03-18, trough 2026-07-28,
    -83.28%, NOT recovered by 2026-10-09. Cause: the COVID V-recovery
    and the 2021/2023-24 melt-ups — the short book made +74% into the
    Mar-2020 crash then gave it back and bled through every subsequent
    rally. Mechanism: short-only book in a 9-year bull market; the
    anomaly alpha (selection) cannot overcome the beta. Lesson: the
    lethal short is a crash-convexity trade, not a carry trade.
  - lethal_short, episode 2: peak 2018-12-24, trough 2020-02-19,
    -29.57%, recovered 2020-03-12. Cause: 2019 melt-up carry bleed
    (shorts of growth names in a liquidity rally), then the crash
    itself repaired it. Mechanism: whipsaw of anomaly shorts in
    speculative rallies. [observed]
  - lethal_gated, episode 1: peak 2020-03-18, trough 2023-11-30,
    -47.68%, NOT recovered. Cause: gate stayed ON Apr-Jun 2020 (HY OAS
    8.77->6.44 vs 12m MA), holding shorts through the fastest recovery
    on record (-37% by Apr-30), then the 2022 bear briefly helped
    before 2023's rally bled it again. Mechanism: gate decay is slower
    than the V-recovery — the core failure of the 12m-MA rule.
    [observed]
  - fin_gated, episode 1: peak 2020-03-23, trough 2026-10-09,
    -47.50%, NOT recovered. Same mechanism as lethal_gated (issuance
    shorts also lead in melt-ups; FIN book is 128 names, more
    market-like, corr -0.93 with SPY). [observed]
  Lesson: the selection has real alpha vs a naive short (lethal +32.9%
  vs -SPY terminal), but the 12m-MA credit gate harvests the crash and
  eats the recovery. A faster-decaying or asymmetric gate (fast on,
  fast off) is the open research question.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_lethalcombo.py")
  - Strategy-specific: data/lethalcombo_validation_20261013.csv
    (per-mode CAGR/Sharpe/MaxDD + gated-mode calendar-year returns)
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
from trading_calendar import month_end, relabel_month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2"],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_prices.parquet"],
    "csv": ["fred_cache.csv", "lethalcombo_validation_20261013.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PX_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")
BIL_CACHE = os.path.join(DATA, "taa_prices.csv")
FRED_CACHE = os.path.join(DATA, "fred_cache.csv")
HY_SID = "BAMLH0A0HYM2"

# ============================================================
# MODE REGISTRY
# ============================================================
LETHALCOMBO_MODE_REGISTRY = {
    "lethal_short": {
        "label": "Lethal-combo short book, unconditional (annual June)",
        "citation": ("Fama & French (2015); Fama (2016) 'Choosing Factors' — lethal combination."),
        "tickers": {"cash": "BIL"},  # cash role; book is short-only
        "signal": "lethal",
        "gated": False,
    },
    "lethal_gated": {
        "label": "Lethal-combo shorts only in credit stress, else BIL",
        "citation": ("Fama lethal combo + Maulin's credit-gate thesis (our construction)."),
        "tickers": {"cash": "BIL"},
        "signal": "lethal",
        "gated": True,
    },
    "fin_short": {
        "label": "DHS FIN issuance short book, unconditional (annual June)",
        "citation": "Daniel, Hirshleifer & Sun (2020) FIN factor.",
        "tickers": {"cash": "BIL"},
        "signal": "fin",
        "gated": False,
    },
    "fin_gated": {
        "label": "FIN issuance shorts only in credit stress, else BIL",
        "citation": ("DHS (2020) FIN + Maulin's credit-gate thesis (our construction)."),
        "tickers": {"cash": "BIL"},
        "signal": "fin",
        "gated": True,
    },
}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_data():
    if "data" in _panel_cache:
        return _panel_cache["data"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    fund = pd.read_parquet(FUND_CACHE).sort_index()
    fund.columns = pd.MultiIndex.from_tuples(
        [(m, t.replace(".", "-")) for m, t in fund.columns], names=fund.columns.names
    )
    fund_d = {m: fund[m] for m in fund.columns.levels[0]}
    # Label the monthly fundamental panels on last trading days (px
    # index) so every downstream join/lookup uses one convention;
    # values are unchanged, only the month labels move.
    fund_d = {m: relabel_month_end(fund_d[m], px.index) for m in fund_d}
    bil = pd.read_csv(BIL_CACHE, index_col=0, parse_dates=True)["BIL"].dropna()
    bil = bil[~bil.index.duplicated(keep="last")].sort_index().astype(float)
    fred = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
    spread = fred[HY_SID].dropna()
    _panel_cache["data"] = (px, fund_d, bil, spread)
    return _panel_cache["data"]


# ============================================================
# STRATEGY
# ============================================================
class LethalCombo(Algo):
    """Fama lethal-combination + DHS FIN issuance shorts, credit-gated."""

    PRICE_TYPE = "absolute"
    MIN_NAMES = 3  # need at least this many shorts to form a book

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "LethalCombo":
        key = mode.lower()
        if key not in LETHALCOMBO_MODE_REGISTRY:
            raise ValueError(f"Unknown LethalCombo mode: {mode}")
        cfg = LETHALCOMBO_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return LethalCombo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="lethal_short", tickers=None, signal="lethal", gated=False, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.signal = signal
        self.gated = bool(gated)
        self.index = index
        self.investable = []
        self._coverage = {}  # June -> (members, lethal_cand, lethal_n, fin_n)
        self._gate_state = {}  # month -> on/off (gated modes, diagnostic)

    # --------------------------------------------------------
    def _cohorts(self, px_m, fund):
        """Annual June short cohorts. Returns {June_T: {'lethal': [...],
        'fin': [...]}}."""
        ta, shares = fund["ta"], fund["shares"]
        gp, ni, eq = fund["gp_ttm"], fund["ni_ttm"], fund["equity"]
        months = ta.index
        rebals = [T for T in months if T.month == 6 and T.year >= 2017]
        cohorts = {}
        fticks = set(ta.columns)
        for T in rebals:
            tstr = T.date().isoformat()
            members = [t for t in members_on(self.index, tstr) if t in px_m.columns and t in fticks]
            if len(members) < 20:
                continue
            # T-12m by position: labels are last trading days, so
            # calendar DateOffset arithmetic would miss the label.
            pos = months.get_loc(T)
            if pos < 12:
                continue
            T12 = months[pos - 12]
            if T12 not in ta.index or T12 not in shares.index:
                continue
            sh0 = shares.loc[T].reindex(members)
            valid = (sh0 > 0) & np.isfinite(sh0)
            mcap = sh0 * px_m.loc[T].reindex(members)
            valid &= np.isfinite(mcap) & (mcap > 0)
            # asset growth (A3)
            ta0, ta1 = ta.loc[T].reindex(members), ta.loc[T12].reindex(members)
            growth = ta0 / ta1 - 1.0
            gvalid = valid & np.isfinite(growth) & (ta0 > 0) & (ta1 > 0)
            # profitability: gp_ttm/ta, fallback ni_ttm/equity (A2)
            gp_ratio = gp.loc[T].reindex(members) / ta0
            eqv = eq.loc[T].reindex(members)
            alt_ratio = ni.loc[T].reindex(members) / eqv
            prof = pd.Series(np.nan, index=pd.Index(members))
            gp_ok = valid & np.isfinite(gp_ratio) & (ta0 > 0)
            prof = prof.where(~gp_ok, gp_ratio)
            need_alt = valid & ~gp_ok & np.isfinite(alt_ratio) & (eqv > 0)
            prof = prof.where(~need_alt, alt_ratio)
            pvalid = gp_ok | need_alt
            # issuance (DHS FIN)
            sh1 = shares.loc[T12].reindex(members)
            iss = sh0 / sh1 - 1.0
            ivalid = valid & np.isfinite(iss) & (sh1 > 0)
            # --- lethal: below-median mcap + bottom-30% prof + top-30% growth
            lethal, fin = [], []
            cand = [t for t in members if gvalid.get(t, False) and pvalid.get(t, False)]
            if len(cand) >= 20:
                mc = mcap[cand]
                small = mc[mc < mc.median()].index
                pr = prof[small]
                gr = growth[small]
                pr = pr[np.isfinite(pr)]
                gr = gr[np.isfinite(gr)]
                both = pr.index.intersection(gr.index)
                if len(both) >= 20:
                    lo = pr.loc[both].quantile(0.30)
                    hi = gr.loc[both].quantile(0.70)
                    lethal = [t for t in both if pr[t] <= lo and gr[t] >= hi]
            # --- fin: top-30% net share issuance, no size filter
            fcand = [t for t in members if ivalid.get(t, False)]
            if len(fcand) >= 20:
                iq = iss[fcand]
                iq = iq[np.isfinite(iq)]
                if len(iq) >= 20:
                    hi = iq.quantile(0.70)
                    fin = iq[iq >= hi].index.tolist()
            self._coverage[T] = (len(members), len(cand), len(lethal), len(fcand), len(fin))
            cohorts[T] = {"lethal": lethal, "fin": fin}
        return cohorts

    # --------------------------------------------------------
    def _gate_series(self, months):
        """Monthly credit-stress gate: HY OAS > trailing 12m MA (A6)."""
        px, _, _, spread = _load_data()
        sm = relabel_month_end(spread.dropna().resample("ME").last(), px.index).reindex(months).ffill()
        ma12 = sm.rolling(12, min_periods=12).mean()
        gate = (sm > ma12) & sm.notna() & ma12.notna()
        return gate

    # --------------------------------------------------------
    def _monthly_weights(self, px_daily):
        px, fund, _, _ = _load_data()
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        cohorts = self._cohorts(px_m, fund)
        if not cohorts:
            return pd.DataFrame()
        first_june = min(cohorts)
        months = [T for T in fund["ta"].index if T >= first_june - pd.DateOffset(months=0)]
        gate = self._gate_series(pd.DatetimeIndex(months)) if self.gated else None
        tickers = list(px.columns) + ["BIL"]
        B = pd.DataFrame(0.0, index=pd.DatetimeIndex(months), columns=tickers)
        junes = sorted(cohorts)
        for M in B.index:
            # annual cohort: most recent June <= M (A6)
            T = max([J for J in junes if J <= M], default=None)
            if T is None:
                continue
            picks = cohorts[T][self.signal]
            if self.gated:
                on = bool(gate.loc[M]) if M in gate.index else False
                self._gate_state[M] = on
                if on:
                    if len(picks) >= self.MIN_NAMES:
                        B.loc[M, picks] = -1.0 / len(picks)
                    # gate on but too few names -> stay in BIL (no naked book)
                    else:
                        B.loc[M, "BIL"] = 1.0
                else:
                    B.loc[M, "BIL"] = 1.0
            else:
                if len(picks) >= self.MIN_NAMES:
                    B.loc[M, picks] = -1.0 / len(picks)
        return B

    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily):
        _, _, _, _ = _load_data()
        return pd.Timestamp("2017-07-31")

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._monthly_weights(prices_daily)
        px, _, bil, _ = _load_data()
        start = self.compute_valid_start_date(prices_daily)
        px = px.loc[start:].sort_index()
        bil_d = bil.reindex(px.index).ffill()
        close = px.copy()
        close["BIL"] = bil_d
        X_d = close.pct_change(fill_method=None).add(1.0).fillna(1.0)
        self.investable = list(close.columns)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable).fillna(0.0)
        # Repo Convention A: B[t] = weights decided at close t; the runner
        # applies the single execution shift B.shift(1) ("signal at T earns
        # from T+1"). No shift here — the old internal shift(1) delayed each
        # monthly signal by a day. Fixed Oct 2026.
        # trim leading flat period (no signal yet) for clean CAGR dating
        gross = B_d.abs().sum(axis=1)
        first = gross.ne(0).idxmax() if gross.ne(0).any() else px.index[0]
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        # Standalone path (no runner shift): lag explicitly for honest stats.
        res.equity_net = (1 + (B_d.shift(1) * (X_d - 1)).sum(axis=1)).cumprod()
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        px, _, _, _ = _load_data()
        return self.run_daily_direct(px)


MODE_REGISTRY = {k: LethalCombo for k in LETHALCOMBO_MODE_REGISTRY}


# ============================================================
# VALIDATION
# ============================================================
def _metrics(eq):
    from utils_plotting import compute_stats

    s = compute_stats(eq)
    return s["CAGR"], s["Sharpe"], s["MaxDD"]


def _episodes(eq, n=3):
    """Worst n drawdown episodes: (peak, trough, recovery, depth)."""
    roll_max = eq.cummax()
    dd = eq / roll_max - 1.0
    eps = []
    d = dd.copy()
    for _ in range(n):
        trough = d.idxmin()
        if d.loc[trough] >= -1e-9:
            break
        peak = eq.loc[:trough].idxmax()
        rec = d.loc[trough:][d.loc[trough:] >= -1e-9]
        recovery = rec.index[0] if len(rec) else None
        eps.append(
            (peak.date(), trough.date(), recovery.date() if recovery is not None else None, float(d.loc[trough]))
        )
        mask = (d.index >= peak) & (d.index <= (recovery or d.index[-1]))
        d = d.mask(mask, 0.0)
    return eps


def main():
    print("=" * 72)
    print("FAMA LETHAL-COMBO + DHS FIN SHORTS (credit-gated) — validation")
    print("=" * 72)
    rows = []
    eqs = {}
    for mode in LETHALCOMBO_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = LethalCombo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        eqs[mode] = eq
        cagr, sharpe, maxdd = _metrics(eq)
        cov = algo._coverage
        avg = (
            (np.mean([c[2] for c in cov.values()]), np.mean([c[4] for c in cov.values()])) if cov else (np.nan, np.nan)
        )
        gate_on = np.mean(list(algo._gate_state.values())) if algo._gate_state else np.nan
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}",
            flush=True,
        )
        print(
            f"  avg shorts/book: lethal {avg[0]:.1f} / fin {avg[1]:.1f}  gate-on share: {gate_on:.1%}"
            if algo.gated
            else f"  avg shorts/book: lethal {avg[0]:.1f} / fin {avg[1]:.1f}",
            flush=True,
        )
        print("  worst drawdown episodes:", flush=True)
        for p, t, r, d in _episodes(eq):
            print(f"    peak {p} -> trough {t} -> rec {r}: {d:.2%}", flush=True)
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr": round(float(cagr), 4),
                "sharpe": round(float(sharpe), 3),
                "maxdd": round(float(maxdd), 4),
            }
        )
    print("\n--- subperiod calendar-year returns (gated modes: thesis test) ---")
    for mode in ("lethal_gated", "fin_gated"):
        eq = eqs[mode]
        yrs = {}
        for y, g in eq.groupby(eq.index.year):
            yrs[y] = g.iloc[-1] / g.iloc[0] - 1
        print(f"  {mode}: " + "  ".join(f"{y}: {r:+.1%}" for y, r in sorted(yrs.items())), flush=True)
        rows.append(
            {
                "mode": f"{mode}_years",
                "start": "",
                "end": "",
                "cagr": "",
                "sharpe": "",
                "maxdd": "; ".join(f"{y}:{r:+.3f}" for y, r in sorted(yrs.items())),
            }
        )
    out = os.path.join(DATA, "lethalcombo_validation_20261013.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "\nBORROW-COST FLAG (A9): all short figures are PRE-borrow-cost, "
        "100% availability assumed. Lethal leg (distressed-ish names) is "
        "the more borrow-sensitive; FIN leg mostly general collateral."
    )


if __name__ == "__main__":
    main()
