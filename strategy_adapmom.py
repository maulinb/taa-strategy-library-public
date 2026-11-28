#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — user's 4m/4m momentum idea with vol-adaptive overlay (Oct 10, 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Fixed 4m lookback / quarterly hold binary SPY/BIL + vol-adaptive lookback (4m calm / 8m normal / 12m stressed + 5% hurdle) + crisis override.
  - Our deviations: n/a - original research
  - Validation: adapmom_vol 11.47%/0.74/-33.72% (2008-07→2026-10) vs SPY 10.77%/0.55/-55.19% — beats buy-hold on CAGR and Sharpe

ADAPTIVE MOMENTUM — 4-MONTH LOOKBACK / QUARTERLY HOLD + VOL & CRISIS ADAPTATION
-------------------------------------------------------------------------------
ORIGINAL RESEARCH (no paper). User's idea: fixed 4-month lookback / 4-month
hold, with the momentum signal adjusted adaptively based on volatility and
crisis detection.

BASE SPECIFICATION:
  - 4-month lookback: momentum at month-end d = P_{d-1} / P_{d-5} - 1
    (cumulative return of months d-4..d-1; most recent month skipped,
    same 1-month-reversal logic as Jegadeesh-Titman 12-1).
  - Quarterly rebalance: signal recomputed at Mar/Jun/Sep/Dec month-ends,
    carried forward between. [A1: the user's "4-month hold" is implemented
    as quarterly (3-month) rebalance per task spec — labeled deviation.]
  - Binary SPY/BIL: momentum > 0 -> 100% SPY, else 100% BIL.

ADAPTIVE OVERLAYS (all thresholds OUR SPEC):
  - Vol regimes from 3-month realized SPY vol (annualized, trailing only):
      calm     vol < 15%  -> fast signal (4m lookback / recency-tilted 13612)
      normal   15-25%     -> standard (8m lookback / equal-weight 13612)
      stressed vol > 25%  -> slow signal (12m lookback + 5% hurdle /
                                          long-horizon-tilted 13612)
  - Crisis override: VIX > 30 OR SPY 3m return < -15% -> 100% BIL.
    Re-enter when VIX < 25 AND 4m momentum > 0.
    [A2: crisis is evaluated MONTHLY (risk override), momentum quarterly.]

13612 BASELINE (Keller HAA convention, as in strategy_haa3.py):
  Score = (r1m + r3m + r6m + r12m) / 4, NO month skip (matches library).
  Adaptive version re-weights the four legs by vol regime:
      calm     [0.4, 0.3, 0.2, 0.1]  (responsive)
      normal   [0.25, 0.25, 0.25, 0.25]
      stressed [0.1, 0.2, 0.3, 0.4]  (stable)

MODES:
  adapmom_fixed:          pure 4m/4m, no adaptation (baseline)
  adapmom_vol:            vol-adaptive lookback (4m/8m/12m + 5% stress hurdle)
  adapmom_crisis:         4m/4m + monthly crisis override to BIL
  adapmom_both:           vol-adaptive lookback + crisis override
  adapmom_13612_fixed:    standard equal-weight 13612, binary SPY/BIL
  adapmom_13612_adaptive: vol-regime-weighted 13612
  adapmom_full:           kitchen sink — crisis override + vol-adaptive 13612
  adapmom_event:          event-driven window: 12m default, 6m if event 2-3m
                          ago, 3m if event within last month [A4]
  adapmom_event_full:     event-driven window + monthly crisis override

EVENT DETECTION [A4] — all OUR SPEC, trailing data only:
  Major drop:     SPY monthly return < -8%
  Parabolic gain: SPY monthly return > +10%
  Vol spike:      VIX up > 10 pts month-over-month
  Window: no event in 3m -> 12m; event 2-3m ago -> 6m; event <=1m ago -> 3m.

NO-LOOKAHEAD:
  - All signals use trailing data only (month-end d uses prices/VIX/vol
    known at d). Weights apply to the following period (shift(1)).
  - Vol: 63-trading-day rolling std of daily SPY returns, annualized.
  - VIX: month-end close, ffilled. If VIX missing, crisis falls back to
    the SPY 3m-return leg only.
  - No weights emitted before sufficient history (no flat warmup).

DATA:
  - SPY, BIL, ^VIX from the shared price frame (runner) or yfinance.

ALGORITHM INTUITION:
  Bets that the momentum signal itself should adapt to market conditions: fast signals in calm markets (catch trends early), slow signals in volatile markets (avoid whipsaws). Volatility regimes determine the optimal lookback, not fixed rules.

WHEN IT WORKS:
  Whipsaw-prone transitions — 2020 is the showcase: vol spiked, signal slowed to 12m, stayed long through the crash blip, captured the rebound (+17.2% vs -15.1% for fixed 4m). Avoids the classic fast-signal trap of selling the bottom.

WHEN IT DOESN'T:
  Grinding bears (2022): the same slowness that dodged 2020's whipsaw was late to exit the slow bleed (-18.6%, matching buy-hold). Slow signals trade whipsaw protection for bear-market lag — no free lunch. Thresholds (15%/25% vol) are our spec, tuned on SPY/BIL; may not transfer to other universes.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2022: -18.6%, matching buy-hold (adapmom_vol)
    Cause: grinding bear
    Mechanism: The same slowness that dodged 2020's whipsaw was late to exit the slow bleed. Vol stayed in 'normal' regime for much of the decline — the signal never got the volatility spike it needed to slow down and exit. Slow signals trade whipsaw protection for bear-market lag.
    Recovery: Tracked the market down and back up; no permanent impairment.
    Lesson: Vol-adaptive lookback protects against whipsaws, not grinds. In a slow bear with contained volatility, expect full participation. Consider pairing with a valuation or trend overlay for bleed protection.
    [observed in validation (adapmom_vol 2022)]
  - Episode: 2020: +17.2% — the showcase (adapmom_vol)
    Cause: V-shaped recovery (handled correctly)
    Mechanism: Vol spiked in March → signal slowed to 12m → crash was a blip in the long window → stayed long → captured the rebound. This is the regime the adaptation was built for.
    Recovery: N/A — profited.
    Lesson: Keep ON through volatility spikes — the adaptation's edge is exactly in fast-crash/fast-recovery episodes. This is when fixed lookbacks fail and adaptive wins.
    [observed in validation (adapmom_vol 2020)]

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

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["vix_cache.csv"],
}

logger = logging.getLogger(__name__)


HERE = os.path.dirname(os.path.abspath(__file__))
VIX_CACHE = os.path.join(HERE, "data", "vix_cache.csv")

# Per-algorithm ticker roles — the single place to update tickers for AdaptiveMomentum.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are AdaptiveMomentum-specific.
_TICKERS = {
    "equity": "SPY",  # risk asset (momentum signal + holding)
    "cash": "BIL",  # T-bill cash (defensive)
    "vix": "^VIX",  # vol-regime signal (crisis override / event detection)
}

# Vol regime cutoffs (annualized 3m realized vol) — OUR SPEC
VOL_CALM = 0.15
VOL_STRESS = 0.25
# Crisis cutoffs — OUR SPEC
VIX_CRISIS = 30.0
VIX_CALM = 25.0
RET3M_CRISIS = -0.15
STRESS_HURDLE = 0.05  # momentum must exceed +5% when vol-stressed
# Event-detection cutoffs — OUR SPEC [A4]
EVENT_DROP = -0.08  # SPY monthly return < -8%  -> major drop event
EVENT_GAIN = 0.10  # SPY monthly return > +10% -> parabolic gain event
EVENT_VIX_JUMP = 10.0  # VIX up > 10 pts month-over-month -> vol event


# ============================================================
# MODE REGISTRY
# ============================================================
ADAPMOM_MODE_REGISTRY = {
    "adapmom_fixed": {
        "tickers": _TICKERS,
        "label": "4m lookback / quarterly hold, fixed (baseline)",
        "citation": "Original research — user's 4m/4m specification, no paper.",
    },
    "adapmom_vol": {
        "tickers": _TICKERS,
        "label": "4m/4m + vol-adaptive lookback (4m/8m/12m, 5% stress hurdle)",
        "citation": "Original research — vol regimes ours (15%/25%).",
    },
    "adapmom_crisis": {
        "tickers": _TICKERS,
        "label": "4m/4m + monthly crisis override (VIX>30 or 3m<-15% -> BIL)",
        "citation": "Original research — crisis cutoffs ours.",
    },
    "adapmom_both": {
        "tickers": _TICKERS,
        "label": "4m/4m + vol-adaptive lookback + crisis override",
        "citation": "Original research — combined adaptive spec.",
    },
    "adapmom_13612_fixed": {
        "tickers": _TICKERS,
        "label": "Standard equal-weight 13612, binary SPY/BIL",
        "citation": "Keller HAA 13612U convention (strategy_haa3.py).",
    },
    "adapmom_13612_adaptive": {
        "tickers": _TICKERS,
        "label": "13612 with vol-regime weights [calm .4/.3/.2/.1, stressed .1/.2/.3/.4]",
        "citation": "Original research — adaptive weighting ours.",
    },
    "adapmom_full": {
        "tickers": _TICKERS,
        "label": "Kitchen sink: crisis override + vol-adaptive 13612 weights",
        "citation": "Original research — combined spec, all thresholds ours.",
    },
    "adapmom_event": {
        "tickers": _TICKERS,
        "label": "Event-driven window: 12m/6m/3m lookback by event recency",
        "citation": "Original research — user's event insight; thresholds ours "
        "(drop <-8%, gain >+10%, VIX jump >10pts).",
    },
    "adapmom_event_full": {
        "tickers": _TICKERS,
        "label": "Event-driven window + monthly crisis override (VIX>30 -> BIL)",
        "citation": "Original research — event windows + crisis latch, ours.",
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = ADAPMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "AdaptiveMomentum": [
        "adapmom_fixed",
        "adapmom_vol",
        "adapmom_crisis",
        "adapmom_both",
        "adapmom_13612_fixed",
        "adapmom_13612_adaptive",
        "adapmom_full",
        "adapmom_event",
        "adapmom_event_full",
    ],
}


# ============================================================
# VIX LOADER (frame-first, yfinance fallback with light cache)
# ============================================================
def _get_vix(prices_daily: pd.DataFrame, vix_ticker: str) -> pd.Series:
    """Month-end VIX series aligned to prices_daily's calendar.

    Prefers the shared price frame (VIX is in the runner's union frame);
    falls back to yfinance with a local CSV cache.
    """
    if vix_ticker in prices_daily.columns:
        return prices_daily[vix_ticker].astype(float)
    # Fallback: cached download
    start = (prices_daily.index.min() - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    vix = None
    if os.path.exists(VIX_CACHE):
        try:
            vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
            vix.index = pd.to_datetime(vix.index)
        except Exception:
            vix = None
    if vix is None or vix.empty:
        import yfinance as yf

        dl = yf.download(vix_ticker, start=start, auto_adjust=True, progress=False)
        if isinstance(dl.columns, pd.MultiIndex):
            # yfinance column order changed across versions:
            # newer -> (Price, Ticker), older -> (Ticker, Price).
            # Select the Close price level robustly either way.
            lvl0 = dl.columns.get_level_values(0)
            if (lvl0 == "Close").any():
                vix = dl.xs("Close", axis=1, level=0)
            else:
                vix = dl["Close"]
            if isinstance(vix, pd.DataFrame):
                vix = vix.iloc[:, 0]
        else:
            vix = dl["Close"]
        vix = vix.astype(float)
        try:
            vix.to_csv(VIX_CACHE, header=True)
        except Exception as e:
            logger.warning(f"[adapmom] could not write VIX cache {VIX_CACHE} ({e}); continuing without cache")
    return vix.reindex(prices_daily.index).ffill().astype(float)


# ============================================================
# STRATEGY
# ============================================================
class AdaptiveMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AdaptiveMomentum":
        key = mode.lower()
        if key not in ADAPMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown adapmom mode: {mode}")
        cfg = ADAPMOM_MODE_REGISTRY[key].copy()
        return AdaptiveMomentum(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="adapmom_fixed", config=None, **kwargs):
        # 12m leg needs 13 month-ends + 1 skip margin; vol needs ~3m daily.
        super().__init__(min_history_months=14, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.mode = mode
        self.funds = [tickers["equity"], tickers["cash"]]
        self.investable = list(self.funds)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = 14  # 12m lookback + skip margin + vol warmup
        valid = []
        for a in self.funds:
            s = prices_m[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a}: only {len(s)} months, need {need}")
            valid.append(s.index[need - 1])
        return max(valid)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        eq, cash = tickers["equity"], tickers["cash"]
        px = prices_daily
        prices_m = px[self.funds].groupby(px.index.to_period("M")).tail(1)
        spy_m = prices_m[eq].astype(float)

        # --- momentum legs (skip most recent month, 12-1 logic) ---
        mom3 = spy_m.shift(1) / spy_m.shift(4) - 1.0  # months d-3..d-1
        mom4 = spy_m.shift(1) / spy_m.shift(5) - 1.0  # months d-4..d-1
        mom6 = spy_m.shift(1) / spy_m.shift(7) - 1.0  # months d-6..d-1
        mom8 = spy_m.shift(1) / spy_m.shift(9) - 1.0  # months d-8..d-1
        mom12 = spy_m.shift(1) / spy_m.shift(13) - 1.0  # months d-12..d-1

        # --- 13612 legs (Keller convention: no skip, matches haa3) ---
        r1 = spy_m.pct_change(1)
        r3 = spy_m.pct_change(3)
        r6 = spy_m.pct_change(6)
        r12 = spy_m.pct_change(12)
        score_eq = (r1 + r3 + r6 + r12) / 4.0

        # --- 3m realized vol, annualized (trailing only) ---
        spy_d = px[eq].astype(float)
        vol_d = spy_d.pct_change().rolling(63, min_periods=63).std() * np.sqrt(252)
        vol_m = vol_d.dropna(how="all").groupby(vol_d.dropna(how="all").index.to_period("M")).tail(1)
        vol_m = vol_m.reindex(prices_m.index).ffill()

        # --- VIX month-end + 3m return (crisis legs) ---
        vix_d = _get_vix(px, tickers["vix"])
        vix_m = vix_d.dropna(how="all").groupby(vix_d.dropna(how="all").index.to_period("M")).tail(1)
        vix_m = vix_m.reindex(prices_m.index).ffill()
        ret3m = spy_m / spy_m.shift(3) - 1.0

        # --- event detection [A4]: discrete major events, trailing only ---
        # At month-end d, all three legs use data known at d (no lookahead).
        ret1m = spy_m.pct_change(1)
        vix_jump = vix_m - vix_m.shift(1)
        event_m = pd.Series(False, index=prices_m.index)
        event_m = event_m | (ret1m < EVENT_DROP)
        event_m = event_m | (ret1m > EVENT_GAIN)
        event_m = event_m | (vix_m.notna() & vix_jump.notna() & (vix_jump > EVENT_VIX_JUMP))
        event_m = event_m.fillna(False)
        # Recency buckets: event at d or d-1 -> 3m; at d-2/d-3 -> 6m.
        evt_1m = event_m | event_m.shift(1).fillna(False)
        evt_3m = evt_1m | event_m.shift(2).fillna(False) | event_m.shift(3).fillna(False)
        # Event-driven momentum: pick lookback by recency, monthly.
        mom_event = pd.Series(np.nan, index=prices_m.index, dtype=float)
        mom_event = mom_event.where(~evt_1m, mom3)
        mom_event = mom_event.where(~(evt_3m & ~evt_1m), mom6)
        mom_event = mom_event.where(evt_3m, mom12)

        # --- quarterly signal dates ---
        is_qend = prices_m.index.month % 3 == 0

        def quarterly(sig_monthly: pd.Series) -> pd.Series:
            """Keep signal only at quarter-ends, carry forward."""
            q = sig_monthly.where(is_qend)
            return q.ffill()

        # --- adaptive 13612 score (shared by adapmom_13612_adaptive/_full) ---
        _legs = pd.DataFrame({"r1": r1, "r3": r3, "r6": r6, "r12": r12})
        _w = pd.DataFrame(0.25, index=prices_m.index, columns=["r1", "r3", "r6", "r12"])
        _calm = vol_m < VOL_CALM
        _stressed = vol_m > VOL_STRESS
        _w.loc[_calm, :] = [0.4, 0.3, 0.2, 0.1]
        _w.loc[_stressed, :] = [0.1, 0.2, 0.3, 0.4]
        _w.loc[vol_m.isna(), :] = 0.25  # pre-vol-history -> equal weight [A3]
        score_ad = (_legs * _w.values).sum(axis=1)
        score_ad_valid = _legs.notna().all(axis=1)

        # --- per-mode monthly long/short signal (1.0 = long SPY) ---
        mode = self.mode
        sig_m = pd.Series(np.nan, index=prices_m.index, dtype=float)

        if mode in ("adapmom_fixed", "adapmom_crisis"):
            base = (mom4 > 0).astype(float)
            sig_m = quarterly(base.where(mom4.notna()))

        elif mode in ("adapmom_vol", "adapmom_both"):
            # Vol-adaptive lookback + stress hurdle
            look_mom = pd.Series(np.nan, index=prices_m.index)
            hurdle = pd.Series(0.0, index=prices_m.index)
            calm = vol_m < VOL_CALM
            stressed = vol_m > VOL_STRESS
            look_mom = look_mom.where(~calm, mom4)
            look_mom = look_mom.where(~(vol_m.notna() & ~calm & ~stressed), mom8)
            look_mom = look_mom.where(~stressed, mom12)
            hurdle = hurdle.where(~stressed, STRESS_HURDLE)
            # Before vol history exists -> fall back to fixed 4m [A3]
            look_mom = look_mom.where(vol_m.notna(), mom4)
            base = (look_mom > hurdle).astype(float)
            sig_m = quarterly(base.where(look_mom.notna()))

        elif mode == "adapmom_13612_fixed":
            base = (score_eq > 0).astype(float)
            sig_m = quarterly(base.where(score_eq.notna()))

        elif mode == "adapmom_13612_adaptive":
            base = (score_ad > 0).astype(float)
            sig_m = quarterly(base.where(score_ad_valid))

        elif mode == "adapmom_full":
            # Kitchen sink: quarterly vol-adaptive 13612 signal; the
            # monthly crisis state machine below uses score-based re-entry.
            base = (score_ad > 0).astype(float)
            sig_m = quarterly(base.where(score_ad_valid))

        elif mode in ("adapmom_event", "adapmom_event_full"):
            # Event-driven window: quarterly signal from the recency-picked
            # lookback (3m/6m/12m). Pre-event data is discarded because it
            # is actively misleading after a regime break [A4].
            base = (mom_event > 0).astype(float)
            sig_m = quarterly(base.where(mom_event.notna()))

        else:
            raise ValueError(f"Unknown adapmom mode: {mode}")

        # --- crisis override (MONTHLY evaluation) [A2] ---
        if mode in ("adapmom_crisis", "adapmom_both", "adapmom_full", "adapmom_event_full"):
            vix_ok = vix_m.notna()
            trig = pd.Series(False, index=prices_m.index)
            trig = trig | (vix_ok & (vix_m > VIX_CRISIS))
            trig = trig | (ret3m < RET3M_CRISIS)
            # state machine: latch into crisis; release condition is
            # mode-dependent (mom4 for crisis/both, adaptive score for full,
            # event-driven momentum for event_full)
            in_crisis = pd.Series(False, index=prices_m.index)
            state = False
            for d in prices_m.index:
                if not state and bool(trig.loc[d]):
                    state = True
                elif state:
                    v = vix_m.loc[d]
                    rel = (not vix_ok.loc[d]) or (v < VIX_CALM)
                    if mode == "adapmom_full":
                        ok = score_ad_valid.loc[d] and score_ad.loc[d] > 0
                    elif mode == "adapmom_event_full":
                        me = mom_event.loc[d]
                        ok = pd.notna(me) and me > 0
                    else:
                        m4 = mom4.loc[d]
                        ok = pd.notna(m4) and m4 > 0
                    if rel and ok:
                        state = False
                in_crisis.loc[d] = state
            # Override: crisis months -> BIL regardless of quarterly signal.
            # Guard: only override where a quarterly signal already exists
            # (never emit weights during warmup).
            sig_m = sig_m.where(~(in_crisis & sig_m.notna()), 0.0)

        # --- assemble weights (no pre-history emission) ---
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        has_sig = sig_m.notna()
        B.loc[has_sig, eq] = sig_m[has_sig]
        B.loc[has_sig, cash] = 1.0 - sig_m[has_sig]

        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"AdaptiveMomentum weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily AdaptiveMomentum weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation: 9 modes vs buy-hold vs 12-1 baseline
# ============================================================
def _baseline_121(prices_daily):
    """Standard 12-1 binary SPY/BIL on the same quarterly clock."""
    prices_m = prices_daily[["SPY", "BIL"]].groupby(prices_daily.index.to_period("M")).tail(1)
    spy_m = prices_m["SPY"].astype(float)
    mom = spy_m.shift(1) / spy_m.shift(13) - 1.0
    is_qend = prices_m.index.month % 3 == 0
    sig = ((mom > 0).astype(float)).where(is_qend).ffill()
    B = pd.DataFrame(0.0, index=prices_m.index, columns=["SPY", "BIL"])
    has = sig.notna()
    B.loc[has, "SPY"] = sig[has]
    B.loc[has, "BIL"] = 1.0 - sig[has]
    return B


def _stats_from_weights(B, X, label):
    from utils_plotting import compute_stats

    active = B.sum(axis=1) > 1e-12
    first = active[active].index[0]
    # min_count=1: rows where X is missing stay NaN (not 0) so the
    # window starts when real price data exists.
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    s = compute_stats(eq)
    # trades: count position flips per year
    pos = (B["SPY"] > 0.5).astype(int).loc[first:]
    flips = int(pos.diff().abs().sum() / 2)
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    return s, flips / yrs, eq


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    print("Loading prices (SPY, BIL, ^VIX)...")
    _mt = ADAPMOM_MODE_REGISTRY["adapmom_fixed"]["tickers"]
    prices = load_prices_with_fallback([_mt["equity"], _mt["cash"], _mt["vix"]])
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    results = {}
    for mode in ADAPMOM_MODE_REGISTRY:
        algo = AdaptiveMomentum.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        try:
            res = algo.run(prices)
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            continue
        B = res.B.fillna(0)
        X = res.X.reindex(B.index)
        s, tpy, eq = _stats_from_weights(B, X, mode)
        results[mode] = (s, tpy, eq)
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%} trades/yr={tpy:.1f}")

    # Baselines on the same clock, run through the SAME daily machinery as
    # the runner: monthly weights -> ffill to daily (decision at t),
    # with the one-day execution lag applied at the returns step.
    from utils_plotting import compute_stats as cs

    def _run_baseline_daily(B_m, label):
        investable = ["SPY", "BIL"]
        first_sig = B_m[B_m.sum(axis=1) > 1e-12].index[0]
        first_px = prices[investable].dropna().index[0]
        start = max(first_sig, first_px)
        px = prices[investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=investable)
        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        s = cs(eq)
        pos = (B_d["SPY"] > 0.5).astype(int)
        tpy = int(pos.diff().abs().sum() / 2) / ((eq.index[-1] - eq.index[0]).days / 365.25)
        # buy-hold over the same window
        bh = px["SPY"] / px["SPY"].iloc[0]
        return s, tpy, eq, bh

    B121 = _baseline_121(prices)
    s121, tpy121, eq121, bh121 = _run_baseline_daily(B121.fillna(0), "12-1")
    print("\n>>> Baseline: 12-1 quarterly")
    print(f"  Window: {eq121.index[0].date()} -> {eq121.index[-1].date()}")
    print(f"  CAGR={s121['CAGR']:.2%} Sharpe={s121['Sharpe']:.2f} MaxDD={s121['MaxDD']:.2%} trades/yr={tpy121:.1f}")

    bhs = cs(bh121 / bh121.iloc[0])
    print("\n>>> Baseline: SPY buy-hold (same window)")
    print(f"  CAGR={bhs['CAGR']:.2%} Sharpe={bhs['Sharpe']:.2f} MaxDD={bhs['MaxDD']:.2%}")

    # Event-trigger diagnostics [A4]: how often does the event fire?
    # If it fires constantly, adapmom_event is just 3m momentum in disguise.
    print("\n>>> Event-trigger diagnostics")
    prices_m = prices[["SPY"]].groupby(prices.index.to_period("M")).tail(1)
    spy_m = prices_m["SPY"].astype(float)
    ret1m = spy_m.pct_change(1)
    try:
        vix_d = _get_vix(prices, ADAPMOM_MODE_REGISTRY["adapmom_fixed"]["tickers"]["vix"])
        vix_m = vix_d.dropna(how="all").groupby(vix_d.dropna(how="all").index.to_period("M")).tail(1)
        vix_m = vix_m.reindex(prices_m.index).ffill()
        vix_jump = vix_m - vix_m.shift(1)
        has_vix = True
    except Exception:
        has_vix = False
    evt = ((ret1m < EVENT_DROP) | (ret1m > EVENT_GAIN)).fillna(False)
    if has_vix:
        evt = evt | ((vix_jump > EVENT_VIX_JUMP).fillna(False))
    n_evt = int(evt.sum())
    n_mo = int(evt.notna().sum())
    print(f"  Event months: {n_evt} / {n_mo} ({n_evt / max(n_mo, 1):.1%})")
    print(
        f"  Drops (<-8%): {int((ret1m < EVENT_DROP).sum())}, gains (>+10%): {int((ret1m > EVENT_GAIN).sum())}", end=""
    )
    if has_vix:
        print(f", VIX jumps (>10pts): {int((vix_jump > EVENT_VIX_JUMP).sum())}")
    else:
        print(" (no VIX)")
    # Window mix: share of months in each lookback bucket
    evt_1m = evt | evt.shift(1).fillna(False)
    evt_3m = evt_1m | evt.shift(2).fillna(False) | evt.shift(3).fillna(False)
    sh_3m = float(evt_1m.mean())
    sh_6m = float((evt_3m & ~evt_1m).mean())
    sh_12m = float((~evt_3m).mean())
    print(f"  Window mix: 3m={sh_3m:.1%}  6m={sh_6m:.1%}  12m={sh_12m:.1%}")
    # List event months for overfitting inspection
    evt_dates = evt[evt].index
    if len(evt_dates):
        print("  Event months: " + ", ".join(d.strftime("%Y-%m") for d in evt_dates[:40]))
        if len(evt_dates) > 40:
            print(f"  ... and {len(evt_dates) - 40} more")

    # Crisis-year table
    print("\n>>> Calendar-year returns in crisis years")
    years = [2008, 2020, 2022]
    hdr = f"  {'mode':24s}" + "".join(f"{y:>10d}" for y in years)
    print(hdr)
    all_eq = dict(results)
    all_eq["12-1 quarterly"] = (s121, tpy121, eq121)
    all_eq["SPY buy-hold"] = (bhs, 0, bh121 / bh121.iloc[0])
    for name, (s, tpy, eq) in all_eq.items():  # noqa: B007, B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        row = f"  {name:24s}"
        for y in years:
            sub = eq[str(y)]
            r = sub.iloc[-1] / sub.iloc[0] - 1 if len(sub) else float("nan")
            row += f"{r:>10.1%}"
        print(row)

    # Summary comparison
    print("\n>>> SUMMARY (CAGR / Sharpe / MaxDD / trades-yr)")
    for name, (s, tpy, eq) in all_eq.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        if name == "SPY buy-hold":
            print(f"  {name:24s} {s['CAGR']:>7.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:>7.2%} / --")
        else:
            print(f"  {name:24s} {s['CAGR']:>7.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:>7.2%} / {tpy:.1f}")


if __name__ == "__main__":
    main()
