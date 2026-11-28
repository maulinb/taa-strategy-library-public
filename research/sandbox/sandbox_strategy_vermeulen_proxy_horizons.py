#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - This file is SANDBOX RESEARCH ONLY (not a library strategy, not
    promoted, no PR). It re-runs the Vermeulen ACS horizon sweep
    (research/sandbox/sandbox_strategy_vermeulen_horizons.py in the
    attempt-36 tree, 2026-11-22) on the PRE-2008 PROXY panel from
    research/sandbox/vermeulen_proxy_pre2008_trial.py, for Maulin's
    standing follow-up: "re-run the horizon sweep on the proxy panel
    to check whether 150d is also the peak pre-2008".
  - Proxy panel (all from the repo panel data/taa_prices.csv; see the
    trial file for the full definition):
      SPX  = ^GSPC     S&P 500 price index (NO dividends — understates
                            equity ~2pp/yr vs the real-ETF ladder)
      NDX  = ^IXIC     Nasdaq Composite price index (NO dividends) —
                            the QQQ proxy for the full proxy window
                            (real QQQ starts 1999-03-10, too late for
                            a full-window QQQ sensitivity)
      LTT  = VUSTX     Vanguard Long-Term Treasury fund, adjusted
                            close (total return)
      DXY  = DX-Y.NYB  US Dollar Index (UUP tracks this)
      IDXY = synthetic inverse dollar: 100 * DXY[0]/DXY (UDN analogue)
      BIL  = synthetic T-bill accrual from ^IRX (13w yield, %):
                            daily ret = y/100/252 (terminal rung)
    First common date is VUSTX 1986-05-19; first 150d signal
    ~Dec 1986. The panel is a LOWER-BOUND extension, not like-for-like
    with the real-ETF ladder.
  - Control check: the trial's own 150d proxy ladder on the
    2008 -> Aug 2026 overlap returns +479.70% cum / 9.87% CAGR /
    0.76 Sharpe / -20.11% MaxDD (reproduced by the trial run
    2026-11-22) vs the real-ETF ladder's 13.06% / 0.92 / -22.43%.
    This file's p_spx_150d mode must reproduce that overlap figure;
    if it does not, the harness is broken, not the ladder.
  - Real-ETF sweep results being cross-checked (published window
    2008-01-31 -> 2026-08-31): 50d 7.42% / 100d 10.82% / 150d
    13.06% / 200d 9.97% / 10-month 9.51% CAGR — hump-shaped, peak
    at 150d. QQQ 150d 14.05% (higher CAGR, worse Sharpe/MaxDD).
    Asymmetric 20d exit: MaxDD -19.39% at -1.5pp CAGR (trade-off).
  - There is NOTHING published to validate pre-2008 figures against
    (the vendor window starts 2008). This is a robustness check:
    does the hump shape survive the dot-com bear and the 1987
    crash, or is the 150d peak a post-2008 artifact?
  - RULE (Maulin, 2026-11-21): never tune a parameter to
    force-match anything. Every variant is reported honestly even
    when it loses. No proxy figure here justifies any change to
    the promoted strategy_vermeulen.py — proxy evidence alone
    changes nothing.

ALGORITHM INTUITION:
  Same ladder as the promoted rule — walk SPX -> LTT -> DXY -> IDXY
  -> BIL top-down at each month-end and hold the first rung whose
  price is above its RISING moving average — with the moving-average
  horizon as the free parameter (50/100/150/200 trading days, plus
  a 10-month SMA variant on monthly closes, Faber-style, with and
  without the rising condition). The NDX modes swap the equity rung
  to the Nasdaq proxy; the asymmetric-exit mode enters on the 150d
  test but exits the held rung on a faster 20d test. The question
  is whether the 150d's patience — the fewest rung changes, the
  longest equity holds — is what the longer history rewards, or
  whether the pre-2008 regimes (1987 crash, dot-com bear) punish
  a slow test more than the post-2008 regimes did.

WHEN IT WORKS:
  As the root file: long, clean asset-class trends with orderly
  rotation. On the proxy panel the ladder's best decades are the
  1990s equity trend and the 2009-2021 recovery, where it sits in
  SPX for months. The horizon matters most at turning points: the
  slower the test, the longer it stays in SPX through chop and the
  later it exits a genuine top — which is exactly what the 1987
  crash and the dot-com top test.

WHEN IT DOESN'T:
  Fast crashes inside a selection interval (Oct 1987, Mar 2020):
  no monthly variant can exit mid-month. The 1987 crash is the
  proxy panel's worst episode for every horizon (the 150d's
  full-window MaxDD, -33.24%, IS the 1987 crash). Slow horizons
  (200d, 10-month) re-enter late after bottoms. Rate-hike regimes
  where stocks AND bonds fall together (2022) defeat every rung
  except cash, whatever the horizon. The proxy panel understates
  equity returns (price-only SPX/NDX), so every CAGR here is a
  lower bound and cross-window comparisons must use the same
  panel — never compare a proxy CAGR to a real-ETF CAGR as if
  they were the same backtest.

PAPER-UNIQUE ITEMS:
  - The five-rung hierarchy and the price-above-RISING-MA test are
    Vermeulen's own public statements; the horizon sweep is OUR
    experiment, not his rule — he states two horizons (20-day for
    timing, 150-day for the long-term stage test) and no other.
  - The 10-month SMA variant is Faber's formulation (monthly
    closes), not Vermeulen's; included because Maulin asked how
    the 150d compares to a 10-month test, and because ~200 trading
    days ~= 10 months the two are near-duplicates in length — any
    difference is the daily-vs-monthly close convention and the
    rising condition, not a different horizon.
  - NDX (^IXIC, price index) is OUR QQQ proxy, chosen because real
    QQQ starts 1999 and cannot cover the 1987 crash or the early
    dot-com run-up. It is a broader index than the Nasdaq-100 and
    price-only, so NDX-vs-SPX gaps on this panel are indicative,
    not exact.
  - BIL is a synthetic T-bill accrual from ^IRX, not a traded fund
    — per the standing cash-leg principle it earns yield, but the
    accrual is a smooth synthetic, not a market price.

DRAWDOWN ANATOMY:
  - Control p_spx_150d, full proxy window — [observed by us,
    2026-11-22, trial run] Worst episode IS the 1987 crash:
    -33.24% (peak 1987-08-25, trough 1987-10-28 area — see the
    run output for exact dates). Mechanism: the ladder held SPX
    into the October crash — the month-end signal could not exit
    mid-month, and the 150d test was still passing at the
    September month-end. Lesson: on the longer history the
    ladder's worst drawdown is pre-2008, not the GFC — any
    horizon comparison that starts in 2008 never sees it.
  - Second episode (trial run): 2015, -15.6% calendar year; the
    150d's Dec-2008 episode (-22.43% on the real-ETF panel) is
    -20.11% on the overlap window here. Full episode table is in
    the run output and the report below.
  - Observed vs inferred: all episodes are observed in our runs;
    no published Vermeulen figures exist pre-2008.

WHERE TO FIND RESULTS:
  - This file: research/sandbox/sandbox_strategy_vermeulen_proxy_horizons.py
    (sandbox only; root strategy_vermeulen.py untouched; the
    trial file vermeulen_proxy_pre2008_trial.py untouched).
  - Report (after the run):
    ~/workspace/goals/shared-github-strategy-repo/hidden_files/vermeulen_proxy_horizon_sweep_2026-11-22.md
  - Data: repo panel data/taa_prices.csv, truncated to LAST_CLOSE
    2026-11-19. Proxy panel first common date 1986-05-19 (VUSTX).
    DXY ends 2026-10-16 and ^IXIC ends 2026-11-10 in the panel —
    both are forward-filled to 2026-11-19 exactly as in the trial.
  - Conventions (identical for every mode): monthly month-end
    selection; next-close execution (Convention A — AlgoResult
    applies B.shift(1)); Sharpe vs zero on daily returns
    (mean/std * sqrt(252)); CAGR on calendar years (days/365.25,
    the trial's convention — NOT the real-ETF sweep's n/252, which
    differs by ~0.01-0.02pp CAGR); gross 0 bps; equities
    price-only (no dividends).
  - Windows: FULL = first selection -> 2026-11-19; PRE-2008 =
    first selection -> 2007-12-31; COMMON PRE-2008 = latest
    first-selection date among the modes -> 2007-12-31 (fair
    comparison, no start-date artifact); OVERLAP = 2008-01-01 ->
    2026-08-31 (cross-check vs the real-ETF sweep and the trial).
  - VERDICT (2026-11-22 run, this file, proxy panel): the 150d peak is
    NOT stable across history — the hump SHIFTS to the slow end
    pre-2008 (10-month 10.46%/0.77, 200d 9.79%/0.73, 150d 4th at
    8.94%/0.69; common window confirms the order), driven by the
    dot-com bear rewarding slow exits (200d +27.37%, 10mo_rising
    +27.95% vs 150d +10.14%) plus smaller slow-horizon edges in
    1991/1995/1996. The overlap window reproduces the real-ETF
    ranking exactly (150d 9.87% peak), so the 150d peak is real
    post-2008 and reverses pre-2008. Over the full 40 years the top
    is flat (10mo 9.19% ≈ 150d 9.17% > 200d 8.97%; 150d best Sharpe
    among the three SPX slow horizons, 0.71). The 1987 crash gives every horizon >=100d the
    identical -33.24% MaxDD; only the 50d dodges it (+4.00% in the
    crash window). NDX mirrors real QQQ at every horizon (higher
    CAGR, worse Sharpe/MaxDD; NDX 10mo is the pre-2008 CAGR leader
    at 11.60% with MaxDD -47.83%). The asymmetric 20d exit never
    beats the plain 150d on CAGR in any window and changes no
    ranking. NO change to the promoted strategy on proxy evidence
    alone. Full tables in the report below.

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

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from vermeulen_proxy_pre2008_trial import build_proxy_panel as _trial_panel  # noqa: E402
from vermeulen_proxy_pre2008_trial import run_proxy as _trial_run_proxy  # noqa: E402
from vermeulen_proxy_pre2008_trial import stats as _trial_stats  # noqa: E402

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

LAST_CLOSE = "2026-11-19"  # Nov 20 rows were partial intraday bars.
PRICES_PATH = os.path.join(REPO_ROOT, "data", "taa_prices.csv")

# Trial's published overlap figures (2008-01-01 -> 2026-08-31) for the
# 150d proxy ladder — the control check target.
TRIAL_OVERLAP = (0.0987, 0.76, -0.2011)  # CAGR / Sharpe / MaxDD

# Hierarchies (top-down walk; last rung is the terminal cash rung).
HIERARCHY_SPX = ["SPX", "LTT", "DXY", "IDXY", "BIL"]
HIERARCHY_NDX = ["NDX", "LTT", "DXY", "IDXY", "BIL"]

# Config keys per mode (defaults: ma_days=150, freq="monthly",
# monthly_months=None, rising_required=True, confirm_months=1,
# exit_ma_days=None, equity_confirm_ma=None) — same meaning as in
# sandbox_strategy_vermeulen_horizons.py.
PROXY_MODE_REGISTRY = {
    # --- Horizon sweep on the proxy panel: same ladder, monthly ---
    "p_spx_50d": {
        "label": "Proxy ladder, SPX rung, 50-day MA, monthly",
        "hierarchy": HIERARCHY_SPX,
        "ma_days": 50,
        "citation": "Horizon sweep on the proxy panel: 50-day rising-MA trend test.",
    },
    "p_spx_100d": {
        "label": "Proxy ladder, SPX rung, 100-day MA, monthly",
        "hierarchy": HIERARCHY_SPX,
        "ma_days": 100,
        "citation": "Horizon sweep on the proxy panel: 100-day rising-MA trend test.",
    },
    "p_spx_150d": {
        "label": "Proxy ladder, SPX rung, 150-day MA, monthly (control)",
        "hierarchy": HIERARCHY_SPX,
        "ma_days": 150,
        "citation": (
            "Control: the trial's proxy 150d rule. Must reproduce the trial's "
            "overlap 9.87%/0.76/-20.11% and full-window 9.17%/0.71/-33.24%."
        ),
    },
    "p_spx_200d": {
        "label": "Proxy ladder, SPX rung, 200-day MA, monthly",
        "hierarchy": HIERARCHY_SPX,
        "ma_days": 200,
        "citation": "Horizon sweep on the proxy panel: 200-day rising-MA trend test.",
    },
    "p_spx_10mo": {
        "label": "Proxy ladder, SPX rung, 10-month SMA (Faber, no rising req), monthly",
        "hierarchy": HIERARCHY_SPX,
        "monthly_months": 10,
        "rising_required": False,
        "citation": (
            "10-month SMA on monthly closes, price above SMA only (Faber-style). ~200 trading days in length."
        ),
    },
    "p_spx_10mo_rising": {
        "label": "Proxy ladder, SPX rung, 10-month SMA + rising, monthly",
        "hierarchy": HIERARCHY_SPX,
        "monthly_months": 10,
        "rising_required": True,
        "citation": (
            "10-month SMA on monthly closes, price above a RISING SMA — the monthly analogue of the 150d test."
        ),
    },
    # --- NDX-vs-SPX equity-rung sensitivity (best two horizons) ---
    "p_ndx_150d": {
        "label": "Proxy ladder, NDX rung, 150-day MA, monthly",
        "hierarchy": HIERARCHY_NDX,
        "ma_days": 150,
        "citation": "Equity-rung sensitivity: ^IXIC (Nasdaq Composite, price-only) instead of SPX at 150d.",
    },
    "p_ndx_200d": {
        "label": "Proxy ladder, NDX rung, 200-day MA, monthly",
        "hierarchy": HIERARCHY_NDX,
        "ma_days": 200,
        "citation": "Equity-rung sensitivity: ^IXIC instead of SPX at 200d.",
    },
    "p_ndx_10mo": {
        "label": "Proxy ladder, NDX rung, 10-month SMA (Faber, no rising req), monthly",
        "hierarchy": HIERARCHY_NDX,
        "monthly_months": 10,
        "rising_required": False,
        "citation": (
            "Equity-rung sensitivity at the PRE-2008 best horizon (10-month): "
            "does the NDX edge hold where the slow test wins? Added after the first pass."
        ),
    },
    # --- Asymmetric exit on the 150d (the only MaxDD improvement on the real panel) ---
    "p_spx_150d_asymexit20": {
        "label": "Proxy ladder, 150d entry, 20d exit (fast exit, slow entry)",
        "hierarchy": HIERARCHY_SPX,
        "ma_days": 150,
        "exit_ma_days": 20,
        "citation": ("Enter a rung on the 150d test; exit the HELD rung when price falls below its RISING 20-day MA."),
    },
}

MODES = {"VermeulenProxyHorizons": list(PROXY_MODE_REGISTRY)}

_PROXY_PANEL_CACHE: dict = {}


def build_proxy_panel_extended() -> pd.DataFrame:
    """The trial's proxy panel plus ^IXIC as the NDX (QQQ-proxy) rung.

    ^IXIC is a price index from 1980, so it does not move the first
    common date (still VUSTX 1986-05-19); its panel tail ends
    2026-11-10 and is forward-filled to LAST_CLOSE, exactly as the
    trial forward-fills DXY (ends 2026-10-16)."""
    key = "extended"
    if key in _PROXY_PANEL_CACHE:
        return _PROXY_PANEL_CACHE[key].copy()
    panel = _trial_panel()
    px = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True).sort_index()
    panel["NDX"] = px["^IXIC"].reindex(panel.index)
    panel = panel.ffill().dropna()
    _PROXY_PANEL_CACHE[key] = panel
    return panel.copy()


def _load_panel(tickers) -> pd.DataFrame:
    """Proxy panel (trial definition + NDX), truncated to the last
    settled close. The panel is already clean (no all-NaN rows, no
    gaps after the trial's ffill), so this is a plain column slice."""
    panel = build_proxy_panel_extended()
    return panel[tickers].loc[:LAST_CLOSE]


def _month_ends(idx: pd.DatetimeIndex) -> list:
    """Last trading day of each calendar month."""
    out = []
    for _, grp in pd.Series(index=idx).groupby([idx.year, idx.month]):
        out.append(grp.index.max())
    return sorted(out)


class VermeulenProxyHorizons(Algo):
    """Vermeulen ACS ladder: horizon sweep on the pre-2008 proxy panel (sandbox).

    Same logic as VermeulenHorizons in
    sandbox_strategy_vermeulen_horizons.py (attempt-36 tree), with the
    panel loader swapped to the proxy panel. Monthly month-end
    selection, next-close execution via AlgoResult (Convention A).
    """

    SELF_LOADING = True

    def __init__(self, mode="p_spx_150d", config=None, **kwargs):
        if mode not in PROXY_MODE_REGISTRY and config is None:
            raise ValueError(f"Unknown VermeulenProxyHorizons mode: {mode}")
        if config is None:
            config = PROXY_MODE_REGISTRY[mode]
        self.mode = mode
        self.config = dict(config)
        self.hierarchy = list(self.config["hierarchy"])
        self.ma_days = int(self.config.get("ma_days", 150))
        self.freq = self.config.get("freq", "monthly")
        self.monthly_months = self.config.get("monthly_months")
        self.rising_required = bool(self.config.get("rising_required", True))
        self.confirm_months = int(self.config.get("confirm_months", 1))
        self.exit_ma_days = self.config.get("exit_ma_days")
        self.equity_confirm_ma = self.config.get("equity_confirm_ma")
        min_hist = self.ma_days + 5
        if self.monthly_months is not None:
            min_hist = 260  # ~12 monthly closes of warmup headroom
        super().__init__(min_history_days=min_hist, **kwargs)
        self._last_rung = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VermeulenProxyHorizons":
        if mode not in PROXY_MODE_REGISTRY:
            raise ValueError(f"Unknown VermeulenProxyHorizons mode: {mode}")
        cfg = PROXY_MODE_REGISTRY[mode].copy()
        kwargs.pop("mode", None)
        return VermeulenProxyHorizons(mode=mode, config=cfg, **kwargs)

    def run(self, S=None) -> AlgoResult:
        # S is accepted and ignored: SELF_LOADING — the strategy
        # self-loads the proxy panel and never touches S.
        prices = _load_panel(self.hierarchy).replace(0, np.nan)
        # Start only once the whole hierarchy exists — no zero-filling
        # through warmup.
        prices = prices.dropna()
        idx = prices.index

        if self.monthly_months is not None:
            # Faber-style: N-month SMA on monthly closes.
            monthly = prices.resample("ME").last()
            sma_m = monthly.rolling(self.monthly_months).mean()
            if self.rising_required:
                rising_m = sma_m > sma_m.shift(1)
                in_trend = (monthly > sma_m) & rising_m
            else:
                in_trend = monthly > sma_m
            # First selection needs a full N-month window (rolling
            # mean first valid at position N-1, 0-based).
            sel_dates = [t for t in monthly.index if monthly.index.get_loc(t) >= self.monthly_months - 1]
        else:
            # Daily-MA test: Close > rising SMA(ma_days).
            sma = prices.rolling(self.ma_days).mean()
            rising = sma > sma.shift(1)
            in_trend = (prices > sma) & rising
            if self.freq == "daily":
                sel_dates = [t for t in idx if idx.get_loc(t) >= self.ma_days]
            else:
                sel_dates = [t for t in _month_ends(idx) if idx.get_loc(t) >= self.ma_days]

        # Optional extra trend frames (improvement variants).
        exit_trend = None
        if self.exit_ma_days is not None:
            sma_e = prices.rolling(self.exit_ma_days).mean()
            exit_trend = (prices > sma_e) & (sma_e > sma_e.shift(1))
        eq_trend = None
        if self.equity_confirm_ma is not None:
            sma_q = prices.rolling(self.equity_confirm_ma).mean()
            eq_trend = (prices > sma_q) & (sma_q > sma_q.shift(1))

        equity_ticker = self.hierarchy[0]
        terminal = self.hierarchy[-1]
        sel_w = pd.DataFrame(0.0, index=sel_dates, columns=self.hierarchy)
        rung = pd.Series(index=sel_dates, dtype=object)
        held = None
        prev_raw = None
        for t in sel_dates:
            # Walk the hierarchy top-down; hold the first rung whose
            # test passes. BIL is the terminal rung.
            pick = terminal
            for r in self.hierarchy[:-1]:
                ok = bool(in_trend.at[t, r])
                if self.equity_confirm_ma is not None and r == equity_ticker:
                    ok = ok and bool(eq_trend.at[t, r])
                if self.exit_ma_days is not None and held is not None and r == held:
                    # Held rung: exit test is the fast MA, not the
                    # slow entry test.
                    ok = bool(exit_trend.at[t, r])
                if ok:
                    pick = r
                    break
            raw = pick
            if self.confirm_months > 1:
                if held is None:
                    pick = raw
                elif raw != held and prev_raw != raw:
                    # New pick not yet confirmed at a second
                    # month-end: hold the current rung.
                    pick = held
            sel_w.at[t, pick] = 1.0
            rung.at[t] = pick
            prev_raw = raw
            held = pick
        self._last_rung = rung

        # B holds the weights DECIDED at close t (Convention A, #102):
        # AlgoResult applies B.shift(1) for next-close execution.
        # Returning pre-shifted weights would double-lag.
        B = sel_w.reindex(idx, method="ffill").fillna(0.0)
        first = sel_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        return AlgoResult(X=Xg, B=B)


FULL_END = "2026-11-19"
PRE2008_END = "2007-12-31"
OVERLAP_START = "2008-01-01"
OVERLAP_END = "2026-08-31"


def _window_stats(eq: pd.Series, start: str, end: str):
    """(CAGR, Sharpe, MaxDD, start, end) on the equity slice
    [start, end] — the trial's stats convention (calendar years)."""
    w = eq.loc[start:end]
    if len(w) < 2:
        return None
    return _trial_stats(w / w.iloc[0])


def _drawdown_episodes(eq: pd.Series, n: int = 3):
    """Top-n non-overlapping drawdown episodes: (peak, trough,
    recovery, depth). Recovery is None if the peak is never regained
    inside the series."""
    work = eq.copy()
    out = []
    for _ in range(n):
        if len(work) < 2:
            break
        dd = work / work.cummax() - 1.0
        trough = dd.idxmin()
        depth = float(dd.loc[trough])
        if depth >= -0.001:
            break
        peak = work.loc[:trough].idxmax()
        after = work.loc[trough:]
        rec = after[after >= work.loc[peak]]
        recovery = rec.index.min() if len(rec) else None
        out.append((peak.date(), trough.date(), recovery.date() if recovery is not None else None, depth))
        # Mask the episode out and repeat for the next-worst.
        end = recovery if recovery is not None else work.index.max()
        work = work.loc[:peak].iloc[:-1].combine_first(work.loc[end:].iloc[1:])
        work = work[~work.index.duplicated(keep="first")]
    return out


def _fmt(s):
    return f"{s[0]:+.2%}/{s[1]:.2f}/{s[2]:.2%}" if s is not None else "n/a"


if __name__ == "__main__":
    panel = build_proxy_panel_extended()
    print(
        f"proxy panel: {panel.index[0].date()} -> {panel.index[-1].date()}, "
        + ", ".join(f"{c}={panel[c].dropna().index[0].date()}" for c in panel.columns)
    )

    # --- Control check 1: the trial's own code path (Vermeulen + trial panel) ---
    trial_res, _ = _trial_run_proxy(150)
    # Recompute exactly as the trial does (slice then normalise by first value).
    t_win = trial_res.equity.loc[OVERLAP_START:OVERLAP_END]
    t_over = _trial_stats(t_win / t_win.iloc[0])
    print(
        f"CONTROL trial-path 150d overlap: {_fmt(t_over)} "
        f"(target {TRIAL_OVERLAP[0]:+.2%}/{TRIAL_OVERLAP[1]:.2f}/{TRIAL_OVERLAP[2]:.2%})"
    )
    assert abs(t_over[0] - TRIAL_OVERLAP[0]) < 0.0005, "trial-path control CAGR drifted"
    assert abs(t_over[1] - TRIAL_OVERLAP[1]) < 0.02, "trial-path control Sharpe drifted"
    assert abs(t_over[2] - TRIAL_OVERLAP[2]) < 0.0005, "trial-path control MaxDD drifted"
    print("CONTROL trial-path: PASS")

    # --- Run all proxy horizon modes ---
    results = {}
    for mode in PROXY_MODE_REGISTRY:
        algo = VermeulenProxyHorizons.from_registry(mode)
        res = algo.run()
        eq = res.equity
        full = _window_stats(eq, eq.index.min(), FULL_END)
        pre = _window_stats(eq, eq.index.min(), PRE2008_END)
        over = _window_stats(eq, OVERLAP_START, OVERLAP_END)
        rung = algo._last_rung
        occ = (rung.value_counts(normalize=True) * 100).round(1).to_dict()
        chg = int((rung != rung.shift(1)).sum())
        nyrs = (rung.index.max() - rung.index.min()).days / 365.25
        cpy = chg / nyrs if nyrs > 0 else float("nan")
        results[mode] = (eq, rung, full, pre, over)
        print(
            f"{mode:24s} | {eq.index.min().date()} | full {_fmt(full)} | "
            f"pre-2008 {_fmt(pre)} | overlap {_fmt(over)} | {occ} | {chg} ({cpy:.1f}/yr)"
        )

    # --- Control check 2: this file's p_spx_150d must match the trial path ---
    ctrl_eq = results["p_spx_150d"][0]
    c_win = ctrl_eq.loc[OVERLAP_START:OVERLAP_END]
    c_over = _trial_stats(c_win / c_win.iloc[0])
    print(f"CONTROL class-path 150d overlap: {_fmt(c_over)} (trial-path {_fmt(t_over)})")
    assert abs(c_over[0] - t_over[0]) < 0.0005, "class-path control CAGR != trial-path"
    assert abs(c_over[2] - t_over[2]) < 0.0005, "class-path control MaxDD != trial-path"
    print("CONTROL class-path: PASS (matches trial path)")

    # --- Common pre-2008 window: latest first-selection date across modes ---
    common_start = max(eq.index.min() for eq, _, _, _, _ in results.values())
    common_start_s = common_start.strftime("%Y-%m-%d")
    print(f"\nCommon pre-2008 window: {common_start_s} -> {PRE2008_END}")
    print("mode | common pre-2008 (CAGR / Sharpe / MaxDD) | pre-2008 rank by CAGR")
    pre_rank = sorted(
        PROXY_MODE_REGISTRY,
        key=lambda m: results[m][3][0] if results[m][3] else -9,
        reverse=True,
    )
    for mode in PROXY_MODE_REGISTRY:
        eq = results[mode][0]
        cpre = _window_stats(eq, common_start_s, PRE2008_END)
        rank = pre_rank.index(mode) + 1
        print(f"{mode:24s} | {_fmt(cpre)} | pre-2008 rank #{rank}")

    # --- Best pre-2008 horizon (by CAGR, then Sharpe) among SPX horizons ---
    spx_modes = [m for m in PROXY_MODE_REGISTRY if m.startswith("p_spx_") and "asym" not in m]
    best_pre = max(spx_modes, key=lambda m: (results[m][3][0], results[m][3][1]))
    print(f"\nBest SPX horizon pre-2008 (CAGR, then Sharpe): {best_pre}")
    best_full = max(spx_modes, key=lambda m: (results[m][2][0], results[m][2][1]))
    print(f"Best SPX horizon full window (CAGR, then Sharpe): {best_full}")

    # --- Drawdown anatomy: control + best pre-2008 mode (full window) ---
    for mode in ["p_spx_150d", best_pre]:
        eq, rung, _, _, _ = results[mode]
        print(f"\n--- drawdown episodes: {mode} (full window) ---")
        for peak, trough, rec, depth in _drawdown_episodes(eq, 3):
            r_peak = rung.asof(pd.Timestamp(peak))
            r_trough = rung.asof(pd.Timestamp(trough))
            print(
                f"  peak {peak} -> trough {trough} -> recovered {rec}: "
                f"{depth:.2%} | rung at peak: {r_peak}, at trough: {r_trough}"
            )
        yr = eq.loc[:PRE2008_END].resample("YE").last().pct_change()
        yr.index = yr.index.year
        print("  yearly pre-2008: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))

    # --- Episode windows per SPX horizon (return + in-window MaxDD) ---
    print("\nEpisode windows per mode (return / in-window MaxDD):")
    for lo, hi, lbl in [
        ("1987-08-01", "1987-12-31", "1987 crash"),
        ("2000-03-01", "2002-10-31", "dot-com bear"),
        ("2007-10-01", "2009-03-31", "GFC"),
        ("2020-02-01", "2020-03-31", "COVID"),
        ("2022-01-01", "2022-12-31", "2022"),
    ]:
        print(f"  {lbl} ({lo} -> {hi}):")
        for mode in spx_modes + ["p_spx_150d_asymexit20"]:
            eq = results[mode][0]
            sl = eq.loc[lo:hi]
            if len(sl) > 2:
                print(f"    {mode:24s} {sl.iloc[-1] / sl.iloc[0] - 1:+.2%} (MaxDD {(sl / sl.cummax() - 1).min():.2%})")

    # --- Buy-and-hold references on the proxy panel ---
    for t in ("SPX", "NDX", "LTT"):
        s = panel[t] / panel[t].iloc[0]
        c, sh, d, a, b = _trial_stats(s)
        print(f"BUY-HOLD {t} (proxy window): CAGR={c:.2%} Sharpe={sh:.2f} MaxDD={d:.2%}")
