#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Volatility-of-volatility regime timing -- ORIGINAL SYNTHESIS (not a paper replication)
=======================================================================================

Each month-end, compute vol-of-vol = trailing 63-trading-day standard
deviation of daily log changes of the VIX. Rank the current vol-of-vol
against its trailing 2-year history: when vol-of-vol sits in the top
quartile (75th percentile or above) of that history, the regime is
classified "unstable" and the portfolio rotates defensive; otherwise it
holds equities.

MODES
-----
  vov_defensive_bil   Binary: unstable regime -> 100% BIL, else 100% SPY.
  vov_defensive_ief   Binary: unstable regime -> 100% IEF, else 100% SPY.
  vov_scaled          Continuous: SPY weight = 1 - percentile(vol-of-vol),
                      remainder in BIL. High (unstable) vol-of-vol shrinks
                      the equity allocation; calm vol-of-vol raises it.

TIMING (repo convention)
------------------------
Monthly signals are computed from VIX data through the month-end close t
and earn returns from t+1. run_daily_direct() returns signal-date daily
weights in B (X = daily price relatives for the investable assets only);
the repo runner's B.shift(1) turns them into holdings. Standalone equity
must likewise shift B by 1 first. Trades execute on the next trading
day's open price (standard repo convention).

SOURCE:
  - Paper/site: NONE. This is an ORIGINAL SYNTHESIS authored for this
    library (Oct 2026); it replicates no published strategy. The
    vol-of-vol concept (instability of implied vol as a stress marker)
    is standard options-market lore, but no single paper prescribes
    "63-day std of daily VIX log-changes, top-quartile of trailing
    2-year history" as an equity-timing gate.
  - Replication status: not applicable (original research). There are no
    published figures to validate against; validation here means
    end-to-end tests (no lookahead, weights sum to 1, no NaN emissions
    in warmup) plus comparison against SPY buy-and-hold on the same
    sample.
  - What we implemented: 63-day vol-of-vol from VIX daily log changes,
    2-year (504-trading-day) trailing percentile rank, 75th-percentile
    top-quartile gate, three modes (binary BIL, binary IEF, scaled
    SPY/BIL). Monthly month-end signals, next-trading-day open execution.
  - Validation: run __main__ for per-mode CAGR/Sharpe/MaxDD and
    2008/2020 calendar-year returns vs SPY.

ALGORITHM INTUITION:
  Level of volatility is not the same as instability of volatility.
  Elevated VIX can persist benignly in a trending bull market (vol is
  high but stable because the path is smooth). What marks regime
  transitions and panics is vol-of-vol: when implied vol itself starts
  swinging day to day, the market is disagreeing violently about the
  distribution of future returns — that disagreement is what precedes
  crashes and whipsaws. The bet: rotate defensive when the vol-of-vol
  regime is in its top quartile of recent history, because unstable vol
  is where drawdowns cluster; stay in equities when vol-of-vol is
  normal, even if VIX itself is somewhat elevated.

WHEN IT WORKS:
  Episodes where implied-vol instability precedes equity damage: the
  weeks before Lehman (VIX whipsawed Aug-Sep 2008), Feb-Mar 2020 (VIX
  log-changes swung violently before the fastest equity leg), Aug 2011
  downgrade. Works when the transition from calm to panic passes through
  a detectable unstable-vol-of-vol phase rather than a gap move.

WHEN IT DOESN'T:
  Gap crashes with no vol-of-vol preamble (flash crash 2010, overnight
  event shocks) — vol-of-vol is a backward-looking 63-day statistic and
  reacts after the first leg. Prolonged grind-downs with low vol-of-vol
  (2000-02 tech bust: realized vol was modest early on, VIX whipsaws
  were not the dominant feature). False positives during vol-suppressed
  regime changes where VIX jumps once then stabilizes: the 63-day std
  stays elevated for weeks after a single-day spike, keeping the
  strategy defensive through rebounds (2020 April-May rebound risk).
  The scaled mode avoids binary whipsaw but pays for it: in a sustained
  bull market with mid-range vol-of-vol, it holds a permanent ~50% BIL
  drag.

PAPER-UNIQUE ITEMS:
  Not a paper strategy. Spec choices made here (documented as such):
  - Vol-of-vol = std of daily log changes of VIX over trailing 63
    trading days (log changes make it scale-free across VIX regimes).
  - History window = trailing 504 trading days (~2 years) of vol-of-vol.
  - Trigger = current value at or above the 75th percentile of that
    history (top quartile). Comparison uses >= on the quantile cut.
  - Binary modes hold 100% defensive (BIL or IEF) when triggered.
  - Scaled mode: equity weight = 1 - percentile (percentile in [0,1]);
    the rest in BIL. No leverage, no defensive equity exposure.
  - VIX is a signal asset only (never held); investable columns are
    SPY/BIL/IEF.
  - VIX source: the repo's data/vix_cache.csv (adapmom convention), then
    any ^VIX column already in the daily price frame, then yfinance
    fallback. Cache is never overwritten by this file (unlike adapmom).

DRAWDOWN ANATOMY (expected behavior, to be confirmed by __main__ run):
  - 2008 GFC: VIX began whipsawing in Aug-Sep 2008; vol-of-vol should
    have hit the top quartile before the October collapse, rotating
    defensive. Expected: substantially shallower drawdown than SPY's
    -55%. [expected from logic; check run output]
  - 2020 COVID: VIX log-changes were extreme from late Feb; the gate
    should trigger at the Feb month-end and hold through March.
    Re-entry risk: the 63-day std stays high into April, so the rebound
    may be partially missed. Expected: avoided most of -34%. [expected
    from logic; check run output]
  - 2010 flash crash / 2011 downgrade: single-day vol spikes with less
    preamble. Expected: partial or late protection. [expected from
    logic; check run output]

WHERE TO FIND RESULTS:
  - This file: strategy_volofvol.py; run `python3 strategy_volofvol.py`
    for per-mode CAGR/Sharpe/MaxDD and 2008/2020 returns.
  - Full library run: data/final_summary_report.csv (via
    run_all_strategies.py, auto-discovers MODE_REGISTRY).

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - vov_scaled_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 6.39%/0.6860/-36.52% (1993-01-29->2026-11-23). Overlap vs original: +0.05pp CAGR. No discrepancy.
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

MAINTENANCE NOTE FOR AI AGENTS:
  This file uses the standard 7-section docstring format. Modifying logic/
  thresholds/universe/rebalance/data MUST update the matching sections.
  Stale docs are worse than no docs. If any section is wrong, mark it
  "needs review" rather than leaving it incorrect.
"""

import os
import sys
from functools import lru_cache

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY", "^VIX"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["vix_cache.csv"],
}


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


HERE = os.path.dirname(os.path.abspath(__file__))
VIX_CACHE = os.path.join(HERE, "data", "vix_cache.csv")

CITATIONS = {
    # Instrument facts only (no strategy replication).
    "VIX_facts": (
        "CBOE Volatility Index (VIX), computed from S&P 500 options, "
        "daily history from 1990 (CBOE data; repo cache data/vix_cache.csv "
        "starts 1990-01-02). ^VIX is a signal asset here and is never held."
    ),
}

ASSUMPTIONS = [
    "A1 (vol-of-vol definition): std of daily log changes of VIX over "
    "the trailing 63 trading days (~3 calendar months), computed at each "
    "month-end close. Our spec; log changes make it scale-free.",
    "A2 (history window): current vol-of-vol is ranked against its "
    "trailing 504-trading-day (~2-year) history. Percentile is the "
    "fraction of history values strictly less than current (so a series "
    "at an all-time high scores 1.0).",
    "A3 (trigger): defensive when current vol-of-vol >= 75th percentile "
    "of the 504-day history (top quartile). Binary modes go 100% "
    "defensive; no hysteresis band.",
    "A4 (scaled mode): SPY weight = 1 - percentile, remainder in BIL; "
    "weights clipped to [0, 1]. Linear mapping is our spec.",
    "A5 (missing data): no signal until 63 + 504 trading days of VIX "
    "history exist (~2.25 years). Warmup rows carry zero weights, never "
    "NaN.",
    "A6 (VIX source): the repo data/vix_cache.csv (deep history, 1990+) "
    "is the base; a ^VIX column already in the daily price frame "
    "overlays it on overlapping dates (freshest prints win). The cache "
    "is never overwritten by this file (unlike adapmom). This keeps the "
    "full ~2.25-year signal warmup even when the price frame starts "
    "later (runner strips pre-investable rows).",
    "A7 (signal calendars): month-end signals from data through the "
    "month-end close, held from the next trading day's open (repo "
    "convention via B.shift(1)).",
]

# Vol-of-vol universes. ^VIX is signal-only; SPY/BIL/IEF investable.
ALL_TICKERS = ["SPY", "BIL", "IEF", "^VIX"]
SIGNAL_TICKERS = ["^VIX"]
INVESTABLE = ["SPY", "BIL", "IEF"]

VOL_WINDOW = 63  # trailing days for the vol-of-vol std
HIST_WINDOW = 504  # trailing days of vol-of-vol history
TRIGGER_Q = 0.75  # top-quartile trigger percentile

# Per-algorithm ticker roles. Algo logic reads these from
# self.config["tickers"], never from ticker literals.
_TICKERS = {
    "equity": "SPY",  # risk asset held in calm regimes
    "cash": "BIL",  # defensive holding (bil/ief modes) / blend leg
    "bond": "IEF",  # defensive holding for the ief mode
    "vix": "^VIX",  # vol-of-vol signal (never held)
}

VOLOFVOL_MODE_REGISTRY = {
    "vov_defensive_bil": {
        "tickers": _TICKERS,
        "label": "Vol-of-vol timing: unstable -> BIL, else SPY",
        "style": "binary",
        "defensive": "cash",
        "citation": "Original synthesis — vol-of-vol gate ours.",
    },
    "vov_defensive_ief": {
        "tickers": _TICKERS,
        "label": "Vol-of-vol timing: unstable -> IEF, else SPY",
        "style": "binary",
        "defensive": "bond",
        "citation": "Original synthesis — vol-of-vol gate ours.",
    },
    "vov_scaled": {
        "tickers": _TICKERS,
        "label": "Vol-of-vol timing: SPY weight = 1 - percentile, rest BIL",
        "style": "scaled",
        "defensive": "cash",
        "citation": "Original synthesis — scaled sizing ours.",
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL blend leg (SPY weight = 1 - percentile, rest cash) is the
    # synthetic DTB3-accrued T-bill series ("TBILL", built in run() from
    # FRED DTB3 — same construction as strategy_shu_jump.py), so the
    # track record extends to SPY inception (1993-01-29; first signal
    # month-end Jan 1993, VIX cache supplies the 2.25y warmup) with no
    # duration change. The vol-of-vol gate, percentile mapping, and
    # monthly cadence are identical to the original; only the cash leg's
    # return series changes (DTB3 ≈ BIL + ~0.13pp/yr, the fund's expense
    # ratio — measured overlap cost in the docstring). NOTE: the scaled
    # mode never holds IEF, so its _ext universe is {SPY, TBILL, ^VIX}
    # via PANEL_UNIVERSE (see __init__) — without it the runner's
    # module-wide trim would bind the mode to IEF 2002-07-30, a ticker
    # it never holds (Nov 24 panel-scoping fix).
    "vov_scaled_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL", "bond": "IEF", "vix": "^VIX"},
        "label": "Vol-of-vol timing, extended: SPY weight = 1 - percentile, rest TBILL",
        "style": "scaled",
        "defensive": "cash",
        "fred": ["DTB3"],
        "citation": "Original synthesis — scaled sizing ours. _ext: held cash is the DTB3-accrued synthetic T-bill series, not the BIL fund.",
    },
}

MODE_PARAMS = {k: {"tickers": list(ALL_TICKERS)} for k in VOLOFVOL_MODE_REGISTRY}


def _load_cache_vix() -> pd.Series | None:
    """Read the repo's daily VIX cache (adapmom convention)."""
    if not os.path.exists(VIX_CACHE):
        return None
    try:
        vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
        vix.index = pd.to_datetime(vix.index)
        vix = vix.astype(float).sort_index()
        return vix[~vix.index.duplicated(keep="last")]
    except Exception as e:
        print(f"  [volofvol] corrupt VIX cache ignored ({e}); will try yfinance")
        return None


def get_vix(prices_daily: pd.DataFrame, vix_ticker: str) -> pd.Series:
    """Daily VIX series aligned to prices_daily's index.

    The cache (deep history, back to 1990) is the base; a ^VIX column
    already in the frame (e.g. the runner's union frame or a yfinance
    pull) overlays it on overlapping dates so the freshest prints win.
    This keeps the full ~2.25-year signal warmup even when the price
    frame itself starts later (e.g. the runner strips rows before the
    first date all investable tickers trade).
    """
    base = _load_cache_vix()
    frame_vix = None
    if vix_ticker in prices_daily.columns:
        frame_vix = prices_daily[vix_ticker].astype(float).dropna()
        frame_vix = frame_vix[~frame_vix.index.duplicated(keep="last")]

    if base is None and frame_vix is None:
        import yfinance as yf

        start = (prices_daily.index.min() - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
        dl = yf.download(vix_ticker, start=start, auto_adjust=True, progress=False)
        if isinstance(dl.columns, pd.MultiIndex):
            lvl0 = dl.columns.get_level_values(0)
            if (lvl0 == "Close").any():
                base = dl.xs("Close", axis=1, level=0).iloc[:, 0]
            else:
                base = dl["Close"]
        else:
            base = dl["Close"]
        if isinstance(base, pd.DataFrame):
            base = base.iloc[:, 0]
        base = base.astype(float).sort_index()

    vix = base if base is not None else pd.Series(dtype=float)
    if frame_vix is not None and not frame_vix.empty:
        # Overlay: frame data wins on overlap, cache supplies deep history.
        vix = pd.concat([vix, frame_vix])
        vix = vix[~vix.index.duplicated(keep="last")].sort_index()
    # NOTE: do NOT reindex to prices_daily.index here. The caller computes
    # trailing-window signals on this full-history series first; alignment
    # to the price calendar happens afterwards in _monthly_weights.
    return vix.astype(float).ffill()


def volofvol_signals(vix_daily: pd.Series):
    """Month-end vol-of-vol, percentile vs 2y history, and trigger.

    Returns (pct_m, trig_m) on a month-end index: percentile in [0, 1]
    of current 63-day vol-of-vol within its trailing 504-day history,
    and the top-quartile trigger. NaN until VOL_WINDOW + HIST_WINDOW
    trading days of VIX exist.
    """
    logchg = np.log(vix_daily / vix_daily.shift(1))
    # Replace inf/-inf from zero/negative VIX prints (never observed, but
    # protects the rolling std from blowing up on bad ticks).
    logchg = logchg.replace([np.inf, -np.inf], np.nan)
    vov = logchg.rolling(VOL_WINDOW).std(ddof=1)

    # Rank current vol-of-vol within trailing HIST_WINDOW history.
    pct = vov.rolling(HIST_WINDOW).apply(
        lambda w: (w.iloc[:-1] < w.iloc[-1]).mean() if w.notna().all() else np.nan,
        raw=False,
    )

    month_ends = vix_daily.groupby(vix_daily.index.to_period("M")).tail(1).index
    pct_m = pct.reindex(month_ends)
    trig_m = pct_m >= TRIGGER_Q
    return pct_m, trig_m


class VolOfVol(Algo):
    """Volatility-of-volatility regime timing, three modes. Original synthesis."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="vov_defensive_bil", config=None, **kwargs):
        # ~27 calendar months cover VOL_WINDOW + HIST_WINDOW trading days.
        super().__init__(min_history_months=27, **kwargs)
        if mode not in VOLOFVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown vol-of-vol mode: {mode}")
        cfg = VOLOFVOL_MODE_REGISTRY[mode]
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.bond = tickers["bond"]
        self.vix_ticker = tickers["vix"]
        self.style = cfg["style"]
        self.defensive = tickers[cfg["defensive"]]
        if mode.endswith("_ext"):
            # _ext: derive the mode's holdings from its config roles
            # (the module literals ALL_TICKERS/INVESTABLE hardcode BIL
            # and drag in IEF, which the scaled mode never holds).
            # PANEL_UNIVERSE (gem4/haa3 pattern) scopes the runner's
            # panel to {SPY, TBILL, ^VIX} so the trim binds on SPY
            # 1993-01-29, not on IEF 2002-07-30 or BIL 2007-05-30.
            self.tickers = [self.equity, self.cash, self.bond, self.vix_ticker]
            self.investable = [self.equity, self.cash]
            self.PANEL_UNIVERSE = {self.equity, self.cash, self.vix_ticker}
        else:
            # Originals: literals unchanged, bit-identical by construction.
            self.tickers = list(ALL_TICKERS)
            self.investable = list(INVESTABLE)
        self.full_universe = list(self.tickers)
        self.non_investable_assets = list(SIGNAL_TICKERS)

    @classmethod
    def from_registry(cls, mode="vov_defensive_bil", **kwargs):
        if mode not in VOLOFVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown vol-of-vol mode: {mode}. Available: {list(VOLOFVOL_MODE_REGISTRY)}")
        cfg = VOLOFVOL_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    # ----------------------------------------------------------
    # Monthly signal weights (signal-date, month-end index)
    # ----------------------------------------------------------
    def _monthly_weights(self, px: pd.DataFrame, vix_daily: pd.Series):
        pct_m, trig_m = volofvol_signals(vix_daily)
        # Align to the investable price calendar's month-ends.
        month_ends = px[self.investable].groupby(px.index.to_period("M")).tail(1).index
        pct_m = pct_m.reindex(month_ends)
        trig_m = trig_m.reindex(month_ends)

        B_m = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        for date in month_ends:
            p = pct_m.loc[date]
            if pd.isna(p):
                continue  # A5: no signal until history exists
            if self.style == "binary":
                if bool(trig_m.loc[date]):
                    B_m.loc[date, self.defensive] = 1.0
                else:
                    B_m.loc[date, self.equity] = 1.0
            else:  # scaled: equity weight = 1 - percentile, rest in cash
                w_eq = float(np.clip(1.0 - p, 0.0, 1.0))
                B_m.loc[date, self.equity] = w_eq
                B_m.loc[date, self.cash] = 1.0 - w_eq
        return B_m, pct_m

    # ----------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        required = [t for t in self.investable if t not in prices_daily.columns]
        if required:
            raise ValueError(f"Missing required assets: {required}")

        px = prices_daily.sort_index().ffill()
        vix_daily = get_vix(px, self.vix_ticker)
        B_m, pct_m = self._monthly_weights(px, vix_daily)

        active = B_m.sum(axis=1) > 1e-12
        if not active.any():
            raise ValueError("No valid monthly signals (history?)")
        first_sig = active.idxmax()

        # Daily signal frame: each day carries the most recent
        # month-end signal (decided at that month-end close).
        B = B_m.reindex(px.index, method="ffill").fillna(0.0)
        B = B.loc[first_sig:, self.investable]

        X = px.loc[B.index, self.investable].pct_change().add(1.0)
        X = X.fillna(1.0)

        if not (np.isfinite(X.values).all() and np.isfinite(B.values).all()):
            raise RuntimeError("Non-finite X or B produced.")
        sums = B.sum(axis=1)
        live = sums > 1e-12
        if live.any() and not np.allclose(sums[live].values, 1.0, atol=1e-10):
            raise RuntimeError("Daily weights do not sum to 1.0.")

        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.monthly_weights = B_m
        res.monthly_percentile = pct_m
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Repo runner pattern: algo.run(Close frame) delegates to
        # run_daily_direct; the runner applies B.shift(1).
        if self.cash == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select equity+vix first, so run()'s strip below cannot
            # re-bind the mode to the BIL fund's 2007 inception (or to
            # IEF, which the scaled mode never holds). Originals
            # (cash == "BIL") are untouched.
            S = S[[self.equity, self.vix_ticker]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: VolOfVol for k in VOLOFVOL_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VolOfVol": ["vov_defensive_bil", "vov_defensive_ief", "vov_scaled", "vov_scaled_ext"]}


from taa_common.metrics import stats_550c74a as _stats


def main():
    import yfinance as yf

    px = yf.download(ALL_TICKERS, start="1990-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()

    spy_rets = None
    for mode in VOLOFVOL_MODE_REGISTRY:
        algo = VolOfVol.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        # Drop the pre-SPY era: signals need ~2.25y of VIX history but
        # SPY only trades from 1993, so trim the portfolio window to
        # fully-investable dates (repo runner does this via
        # strip_until_all_tickers_valid in run()).
        first_valid = px[["SPY", "BIL", "IEF"]].dropna().index[0]
        port = port.loc[first_valid:]
        equity = (1 + port).cumprod()
        cagr, sharpe, maxdd = _stats(port)
        r2008 = (1 + port["2008"]).prod() - 1
        r2020 = (1 + port["2020"]).prod() - 1
        n_def = int((res.monthly_weights[algo.defensive] > 0).sum())
        print(
            f"{mode:18s} CAGR {cagr:6.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  | 2008 {r2008:6.2%}  2020 {r2020:6.2%}  | "
            f"{equity.index[0].date()}->{equity.index[-1].date()}  "
            f"defensive months: {n_def}"
        )

        if spy_rets is None:
            spy_rets = px["SPY"].pct_change()
    spy_rets = spy_rets.reindex(port.index).fillna(0.0)
    sc, ss, sd = _stats(spy_rets)
    s2008 = (1 + spy_rets["2008"]).prod() - 1
    s2020 = (1 + spy_rets["2020"]).prod() - 1
    print(
        f"{'SPY buy-hold':18s} CAGR {sc:6.2%}  Sharpe {ss:5.2f}  "
        f"MaxDD {sd:7.2%}  | 2008 {s2008:6.2%}  2020 {s2020:6.2%}  "
        f"(aligned to strategy window)"
    )


if __name__ == "__main__":
    main()
