#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — vol-adaptive retrofit experiment (Oct 10, 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Experiment harness: retrofits vol-adaptive lookbacks (4m/8m/12m) onto GEM, HAA-Simple, FAA, DAA, PAA; compares vs originals.
  - Our deviations: n/a - original research (experiment harness, not a standalone strategy)
  - Validation: Results pending — winners to be promoted to standalone files

VOL-ADAPTIVE RETROFIT — do TAA algorithms benefit from vol-adaptive lookbacks?
-------------------------------------------------------------------------------
ORIGINAL RESEARCH (no paper). Follow-up to strategy_adapmom.py, which found
that a vol-adaptive momentum lookback (4m calm / 8m normal / 12m stressed +
5% hurdle, from 3m realized SPY vol with 15%/25% cutoffs) beat fixed
lookbacks decisively on binary SPY/BIL (11.47%/0.74 vs 7.19%/0.49).

This file retrofits the SAME mechanism onto five representative TAA
strategies to test whether it transfers or was specific to binary SPY/BIL.

VOL-REGIME MECHANISM (identical everywhere, all thresholds OUR SPEC):
  - 3-month (63 trading day) realized annualized vol of the strategy's
    equity-leg ticker, trailing only, evaluated at month-end.
  - calm     vol < 15%  -> 4-month momentum lookback
  - normal   15% - 25%  -> 8-month momentum lookback
  - stressed vol > 25%  -> 12-month momentum lookback + 5% hurdle
    (the hurdle makes it harder to go long / easier to go defensive)
  - Pre-vol-history months fall back to the fixed behavior [A3].

Vol ticker per strategy [A4, OUR SPEC]: GEM->SPY, HAA->SPY, FAA->VTI,
DAA->VFINX, PAA->VTI (each strategy's primary US-equity leg).

Momentum convention: NO month-skip anywhere (each strategy's original
convention: Antonacci GEM, HAA, FAA, DAA, PAA all use no-skip momentum;
adapmom's 12-1 skip stays in adapmom).

PER-STRATEGY MAPPING (everything else identical within each pair):
  GEM (Antonacci 2014): fixed = 12m SPY vs VEU, AGG if SPY <= BIL momentum.
    Adaptive: lookback L in {4,8,12} by regime; absolute gate additionally
    requires mom_us > 5% when stressed (never binds otherwise, so calm/
    normal reduce EXACTLY to fixed).
  HAA-Simple (Keller & Keuning 2023): fixed = 12m TIP canary + 12m SPY;
    100% SPY when both > 0 else best of IEF/BIL by momentum (held if > 0).
    Adaptive: canary + SPY + defensive lookbacks adapt; >0 tests become
    > hurdle (0.05 stressed, 0.0 otherwise).
  FAA (Keller & van Putten 2012): fixed = paper spec (4m return/vol/corr
    RAVC rank, top-3, negative 4m -> SHY). Adaptive: ranking lookback L in
    {4,8,12}; vol/corr windows scale with L (84/168/252 trading days);
    crash filter becomes mom_L < hurdle -> SHY.
  DAA (Keller 2016): fixed = (12*r1+4*r3+2*r6+r12)/19 weighted momentum,
    2 canaries (bad if <= 0), top-6 risky / top defensive + cash fraction.
    Adaptive: same four legs re-weighted by regime — calm [12,4,2,1]/19
    (IDENTICAL to fixed), normal [1,1,1,1]/4, stressed [1,2,4,12]/19;
    canary bad test becomes <= hurdle.
  PAA (Keller 2016): fixed = 12m momentum, top-3 of 8 aggressive,
    100% VFISX if avg aggressive momentum < 0. Adaptive: lookback L in
    {4,8,12}; protective test becomes avg_mom < hurdle.

NO-LOOKAHEAD: all signals use trailing data only; weights apply from the
next trading day (shift(1)). No weights emitted before 14 month-ends of
complete data (no flat warmup).

HONEST-FRAMING NOTE: the 15%/25% cutoffs and 4/8/12 lookbacks were tuned on
SPY/BIL in adapmom. They are applied here UNCHANGED — no per-strategy
re-tuning (that would be overfitting). If they don't transfer, the verdict
says so.

MODES (13): {gem,haa_simple,faa,daa,paa}_{fixed,voladapt} + {daa,faa,paa}_fixed_ext
(extended-window modes, Nov 24 2026 — see below).

EXTENDED-WINDOW MODES (defensive-extension program, Nov 24, 2026):
  daa_fixed_ext, faa_fixed_ext, paa_fixed_ext — the same fixed-lookback
  rules run on per-mode universe panels (PANEL_UNIVERSE, declared only
  for these three modes). The originals were bound by the module-wide
  shared panel (VEA, Jul 2007) although no fixed mode holds VEA, so all
  three started 2008-08-29 regardless of their own universe. daa/paa
  keep their own universes (zero fidelity cost — post-2008-08-29 signals
  bit-identical to the originals); faa proxies VEA->EFA + BND->AGG.
  Re-verified runner-path (Nov 24 panel, -> 2026-11-23): daa_fixed_ext
  8.02% / 1.02 / -15.66% from 2003-08-29 (original 6.35% / -15.66% from
  2008-08-29, attempt-37); paa_fixed_ext 7.60% / 0.65 / -16.98% from
  2007-03-30 (original 6.87% / -16.98%); faa_fixed_ext 7.10% / 0.84 /
  -11.58% from 2007-03-30 (original 6.36% / -10.36%). All three return
  to the strict GFC set. Base modes deliberately keep no PANEL_UNIVERSE
  — their published windows are unchanged.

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "BIL",
        "BND",
        "DBC",
        "EFA",
        "FDIVX",
        "GLD",
        "IEF",
        "NAESX",
        "PCRIX",
        "SHY",
        "SPY",
        "TIP",
        "TLT",
        "VBMFX",
        "VEA",
        "VEIEX",
        "VEU",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGSIX",
        "VNQ",
        "VTI",
        "VUSTX",
        "VWEHX",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# VOL-REGIME CONSTANTS (OUR SPEC — copied unchanged from adapmom)
# ============================================================
VOL_CALM = 0.15  # annualized 3m realized vol below -> 4m lookback
VOL_STRESS = 0.25  # annualized 3m realized vol above -> 12m + hurdle
STRESS_HURDLE = 0.05  # momentum must clear +5% when vol-stressed
VOL_WINDOW_D = 63  # 3 trading months of daily returns

STRATEGIES = ["gem", "haa_simple", "faa", "daa", "paa"]

# Per-strategy universe + equity-leg vol ticker [A4]
PAIR_CONFIG = {
    "gem": {
        "universe": ["SPY", "VEU", "AGG", "BIL"],
        "vol_ticker": "SPY",
        "citation": "Gary Antonacci, Dual Momentum Investing (2014): 12m "
        "US vs international momentum, T-bill fallback.",
    },
    "haa_simple": {
        "universe": ["SPY", "TIP", "IEF", "BIL"],
        "vol_ticker": "SPY",
        "citation": "Keller & Keuning (2023), HAA-Simple: TIP canary + SPY "
        "12m momentum; 100% SPY when both positive else "
        "IEF-or-cash.",
    },
    "faa": {
        "universe": ["VTI", "VEA", "VWO", "BND", "SHY", "DBC", "VNQ"],
        "vol_ticker": "VTI",
        "citation": "Keller & van Putten (2012): RAVC rank on 4m return/vol/corr, top-3, negative 4m -> SHY.",
    },
    "daa": {
        "universe": ["VFINX", "NAESX", "FDIVX", "VEIEX", "VGSIX", "VUSTX", "VWEHX", "VBMFX", "PCRIX", "VFITX", "VFISX"],
        "vol_ticker": "VFINX",
        "citation": "Keller (2016) DAA: (12*r1+4*r3+2*r6+r12)/19 momentum, "
        "VEIEX/VBMFX canaries, top-6 risky / defensive + cash.",
    },
    "paa": {
        "universe": ["VTI", "EFA", "VEIEX", "VNQ", "DBC", "GLD", "TLT", "IEF", "VFISX"],
        "vol_ticker": "VTI",
        "citation": "Keller (2016) PAA: 12m momentum, top-3 of 8 aggressive, 100% VFISX if avg momentum < 0.",
    },
}

VOLRETRO_MODE_REGISTRY = {}
for _s in STRATEGIES:
    _lbl = PAIR_CONFIG[_s]["citation"]
    VOLRETRO_MODE_REGISTRY[f"{_s}_fixed"] = {
        "label": f"{_s.upper()} fixed lookback (original rules)",
        "citation": _lbl,
    }
    VOLRETRO_MODE_REGISTRY[f"{_s}_voladapt"] = {
        "label": f"{_s.upper()} + vol-adaptive lookback (4m/8m/12m, 5% stress hurdle)",
        "citation": _lbl + " Vol-adaptive overlay: original research, thresholds ours (15%/25%, hurdle 5%).",
    }
del _s, _lbl

# Extended-window proxy modes (defensive-extension program, Nov 24 2026).
# Same fixed-lookback rules on per-mode universe panels (PANEL_UNIVERSE):
# the originals were bound by the module-wide shared panel (VEA, Jul 2007)
# although no fixed mode holds VEA. daa/paa keep their own universes
# (zero fidelity cost); faa proxies VEA->EFA + BND->AGG. Originals untouched.
# Format: ext mode -> (base strat, ticker proxy map).
VOLRETRO_EXT_CONFIG = {
    "daa_fixed_ext": ("daa", {}),
    "paa_fixed_ext": ("paa", {}),
    "faa_fixed_ext": ("faa", {"VEA": "EFA", "BND": "AGG"}),
}
for _m, (_s, _proxy) in VOLRETRO_EXT_CONFIG.items():
    _lbl = PAIR_CONFIG[_s]["citation"]
    _prox = (
        f" Proxy: {', '.join(f'{a}->{b}' for a, b in _proxy.items())}."
        if _proxy
        else " Own-universe panel only (no ticker proxy)."
    )
    VOLRETRO_MODE_REGISTRY[_m] = {
        "label": f"{_s.upper()} fixed lookback (original rules) — extended window",
        "citation": _lbl + " EXTENDED mode (Nov 24, 2026): per-mode PANEL_UNIVERSE panel." + _prox,
    }
del _m, _s, _proxy, _lbl, _prox

# Alias expected by the runner's discovery convention
MODE_REGISTRY = VOLRETRO_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "VolRetro": [
        "gem_fixed",
        "gem_voladapt",
        "haa_simple_fixed",
        "haa_simple_voladapt",
        "faa_fixed",
        "faa_voladapt",
        "daa_fixed",
        "daa_voladapt",
        "paa_fixed",
        "paa_voladapt",
        "daa_fixed_ext",
        "faa_fixed_ext",
        "paa_fixed_ext",
    ],
}


# ============================================================
# SHARED VOL-REGIME HELPERS
# ============================================================
def _vol_m(prices_daily: pd.DataFrame, ticker: str) -> pd.Series:
    """Month-end 3m realized annualized vol of `ticker`, trailing only."""
    r = prices_daily[ticker].astype(float).pct_change()
    vol_d = r.rolling(VOL_WINDOW_D, min_periods=VOL_WINDOW_D).std() * np.sqrt(252)
    return month_end(vol_d.dropna(), "last")


def _regime_lookback(vol_m: pd.Series) -> pd.Series:
    """Per-month momentum lookback: 4 calm / 8 normal / 12 stressed.

    NaN where vol history is insufficient -> caller falls back to the
    strategy's fixed behavior [A3].
    """
    lb = pd.Series(8.0, index=vol_m.index)
    lb = lb.where(~(vol_m < VOL_CALM), 4.0)
    lb = lb.where(~(vol_m > VOL_STRESS), 12.0)
    lb = lb.where(vol_m.notna(), np.nan)
    return lb


def _hurdle(vol_m: pd.Series) -> pd.Series:
    """Per-month hurdle: 5% when stressed, 0.0 otherwise.

    NaN pre-vol-history -> caller fills 0.0 (fixed behavior) [A3].
    """
    h = pd.Series(0.0, index=vol_m.index)
    h = h.where(~(vol_m > VOL_STRESS), STRESS_HURDLE)
    h = h.where(vol_m.notna(), np.nan)
    return h


def _pick_by_regime(s4, s8, s12, reg, fallback):
    """Assemble a per-month object from 4m/8m/12m variants by regime.

    reg == 4 -> s4, reg == 8 -> s8, reg == 12 -> s12,
    reg NaN (pre-vol-history) -> `fallback` (the strategy's fixed behavior).
    Works for Series and DataFrame variants alike.
    """
    reg_a = reg.reindex(fallback.index)
    # Boolean masks (NaN -> False): pre-vol-history months keep `fallback`.
    # (pandas `where` treats a NaN condition as False, which would corrupt
    # the fallback, so the masks are built explicitly.)
    m4 = (reg_a == 4.0).fillna(False)
    m8 = (reg_a == 8.0).fillna(False)
    m12 = (reg_a == 12.0).fillna(False)
    out = fallback.copy()
    out = out.where(~m4, s4)
    out = out.where(~m8, s8)
    out = out.where(~m12, s12)
    return out


def _avg_corr_rank(daily_rets: pd.DataFrame, month_ends: pd.DatetimeIndex, window: int) -> pd.DataFrame:
    """Rank (1 = lowest) of each fund's average pairwise correlation over
    the trailing `window` trading days. Mirrors strategy_faa2.py."""
    min_periods = window * 3 // 4
    cols = list(daily_rets.columns)
    out = pd.DataFrame(index=month_ends, columns=cols, dtype=float)
    for m in month_ends:
        win = daily_rets.loc[:m].tail(window)
        if len(win) < min_periods:
            continue
        cm = win.corr()
        avg_corr = (cm.sum(axis=1) - 1.0) / (len(cols) - 1)
        out.loc[m] = avg_corr.rank(ascending=True)
    return out


# ============================================================
# STRATEGY
# ============================================================
class VolRetro(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VolRetro":
        key = mode.lower()
        if key not in VOLRETRO_MODE_REGISTRY:
            raise ValueError(f"Unknown volretro mode: {mode}")
        ext = False
        if key in VOLRETRO_EXT_CONFIG:
            strat, proxy = VOLRETRO_EXT_CONFIG[key]
            ext = True
            return VolRetro(strat=strat, adaptive=False, proxy=proxy, ext=ext, **kwargs)
        if key.endswith("_voladapt"):
            strat, adaptive = key[: -len("_voladapt")], True
        elif key.endswith("_fixed"):
            strat, adaptive = key[: -len("_fixed")], False
        else:  # pragma: no cover
            raise ValueError(f"Cannot parse volretro mode: {mode}")
        if strat not in STRATEGIES:
            raise ValueError(f"Unknown volretro strategy: {strat}")
        return VolRetro(strat=strat, adaptive=adaptive, **kwargs)

    def __init__(self, strat="gem", adaptive=False, proxy=None, ext=False, **kwargs):
        # 12m leg + vol warmup for every pair (both modes share the window).
        super().__init__(min_history_months=14, **kwargs)
        self.strat = strat
        self.adaptive = adaptive
        self.ext = ext
        self.proxy = dict(proxy or {})
        cfg = PAIR_CONFIG[strat]
        self.universe = [self.proxy.get(t, t) for t in cfg["universe"]]
        self.vol_ticker = self.proxy.get(cfg["vol_ticker"], cfg["vol_ticker"])
        self.mode = f"{strat}_{'voladapt' if adaptive else 'fixed'}" + ("_ext" if ext else "")
        # Extended modes only: per-mode panel scoping (PANEL_UNIVERSE) so
        # the module-wide shared panel (VEA, Jul 2007) cannot truncate a
        # mode that never holds VEA. Base modes deliberately keep no
        # PANEL_UNIVERSE — their published windows are unchanged.
        if ext:
            self.PANEL_UNIVERSE = set(self.universe)

    # --------------------------------------------------------
    # VALID START DATE (shared by both modes of a pair)
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.universe if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = month_end(prices_daily[self.universe], "last")
        need = 14
        valid = []
        for a in self.universe:
            s = prices_m[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a}: only {len(s)} months, need {need}")
            valid.append(s.index[need - 1])
        return max(valid)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS — dispatch
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        fn = {
            "gem": self._w_gem,
            "haa_simple": self._w_haa_simple,
            "faa": self._w_faa,
            "daa": self._w_daa,
            "paa": self._w_paa,
        }[self.strat]
        B = fn(prices_daily)
        # Sanity: every signal row must sum to 1.0
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"VolRetro {self.mode}: weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        # Signal dates: calendar month-ends -> last tradable day of the month
        # (signal dates must be real trading days).
        _td = (
            prices_daily[prices_daily.notna().any(axis=1)]
            .groupby(prices_daily[prices_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
        B.index = pd.DatetimeIndex([_td_by_p.get(p, d) for d, p in zip(B.index, B.index.to_period("M"), strict=True)])
        return B

    # --------------------------------------------------------
    # Shared monthly frame + vol regime for a pair
    # --------------------------------------------------------
    def _frame(self, prices_daily):
        px = prices_daily[self.universe].sort_index()
        prices_m = month_end(px[px.notna().any(axis=1)], "last").ffill()
        vol_m = _vol_m(px, self.vol_ticker).reindex(prices_m.index)
        reg = _regime_lookback(vol_m)
        hurdle = _hurdle(vol_m).fillna(0.0)  # pre-vol -> fixed behavior [A3]
        stressed = (vol_m > VOL_STRESS).fillna(False)
        return prices_m, vol_m, reg, hurdle, stressed

    @staticmethod
    def _momx(prices_m: pd.DataFrame, months: int) -> pd.DataFrame:
        """Simple L-month momentum, no month-skip (each strategy's convention)."""
        return prices_m / prices_m.shift(months) - 1.0

    # --------------------------------------------------------
    # 1. GEM — Antonacci (2014)
    # --------------------------------------------------------
    def _w_gem(self, prices_daily):
        prices_m, vol_m, reg, hurdle, stressed = self._frame(prices_daily)
        cols = ["SPY", "VEU", "AGG"]
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)

        if not self.adaptive:
            mom = self._momx(prices_m, 12)
        else:
            m4 = self._momx(prices_m, 4)
            m8 = self._momx(prices_m, 8)
            m12 = self._momx(prices_m, 12)
            mom = _pick_by_regime(m4, m8, m12, reg, m12)

        mom_us = mom["SPY"]
        mom_dev = mom["VEU"]
        mom_bil = mom["BIL"]

        for date in prices_m.index:
            mu, md, mb = mom_us.loc[date], mom_dev.loc[date], mom_bil.loc[date]
            if pd.isna(mu) or pd.isna(md) or pd.isna(mb):
                continue
            if self.adaptive and bool(stressed.loc[date]) and mu <= STRESS_HURDLE:
                B.loc[date, "AGG"] = 1.0  # stress hurdle: never binds calm/normal
            elif mu <= mb:
                B.loc[date, "AGG"] = 1.0
            elif mu > md:
                B.loc[date, "SPY"] = 1.0
            else:
                B.loc[date, "VEU"] = 1.0
        return B

    # --------------------------------------------------------
    # 2. HAA-SIMPLE — Keller & Keuning (2023)
    # --------------------------------------------------------
    def _w_haa_simple(self, prices_daily):
        prices_m, vol_m, reg, hurdle, stressed = self._frame(prices_daily)
        cols = ["SPY", "IEF", "BIL"]
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)

        if not self.adaptive:
            mom = self._momx(prices_m, 12)
        else:
            m4 = self._momx(prices_m, 4)
            m8 = self._momx(prices_m, 8)
            m12 = self._momx(prices_m, 12)
            mom = _pick_by_regime(m4, m8, m12, reg, m12)

        for date in prices_m.index:
            hd = float(hurdle.loc[date]) if self.adaptive else 0.0
            mtip = mom["TIP"].loc[date]
            mspy = mom["SPY"].loc[date]
            mief = mom["IEF"].loc[date]
            mbil = mom["BIL"].loc[date]
            if any(pd.isna(v) for v in (mtip, mspy, mief, mbil)):
                continue
            if mtip > hd and mspy > hd:
                B.loc[date, "SPY"] = 1.0
            else:
                # Defensive: best of IEF/BIL by momentum, held if > hurdle.
                if mief > mbil and mief > hd:
                    B.loc[date, "IEF"] = 1.0
                elif mbil > hd:
                    B.loc[date, "BIL"] = 1.0
                else:
                    B.loc[date, "BIL"] = 1.0
        return B

    # --------------------------------------------------------
    # 3. FAA — Keller & van Putten (2012), paper spec
    # --------------------------------------------------------
    def _w_faa(self, prices_daily):
        funds = list(self.universe)  # ext modes use the proxied universe (EFA/AGG)
        safe = "SHY"
        px = prices_daily[funds].sort_index()
        monthly = month_end(px[px.notna().any(axis=1)], "last")
        daily_rets = px.pct_change()
        vol_m = _vol_m(px, self.vol_ticker).reindex(monthly.index)
        reg = _regime_lookback(vol_m)
        hurdle = _hurdle(vol_m).fillna(0.0)

        # Per-window components: L months return, L*21d vol, L*21d corr rank
        comp = {}
        for L in (4, 8, 12):
            w = L * 21
            ret_L = monthly.pct_change(L)
            vol_L = month_end(daily_rets.rolling(w, min_periods=w * 3 // 4).std() * np.sqrt(252), "last")
            c_rank = _avg_corr_rank(daily_rets, monthly.index, w)
            r_rank = ret_L.rank(axis=1, ascending=False)
            v_rank = vol_L.rank(axis=1, ascending=True)
            score = 1.0 * r_rank + 0.5 * v_rank + 0.5 * c_rank
            comp[L] = (ret_L, score)

        if not self.adaptive:
            ret_pick, score_pick = comp[4]
        else:
            ret_pick = _pick_by_regime(comp[4][0], comp[8][0], comp[12][0], reg, comp[4][0])
            score_pick = _pick_by_regime(comp[4][1], comp[8][1], comp[12][1], reg, comp[4][1])

        valid = score_pick.notna().all(axis=1) & ret_pick.notna().all(axis=1)
        score_pick = score_pick.loc[valid]
        ret_pick = ret_pick.loc[valid]

        order = score_pick.rank(axis=1, ascending=True, method="first")
        picked = order <= 3
        # Crash filter: negative (fixed) / sub-hurdle (adaptive) -> safe
        h_aligned = hurdle.reindex(score_pick.index)
        bad = picked & (ret_pick.lt(h_aligned, axis=0))
        good = picked & ~bad

        n = 3.0
        w = good.astype(float) / n
        cash_w = bad.sum(axis=1) / n
        w[safe] = w[safe] + cash_w

        B = pd.DataFrame(0.0, index=monthly.index, columns=funds)
        B.loc[w.index, funds] = w.reindex(columns=funds).fillna(0.0).values
        return B

    # --------------------------------------------------------
    # 4. DAA — Keller (2016), mirroring strategy_daa3.py
    # --------------------------------------------------------
    def _w_daa(self, prices_daily):
        _p = self.proxy.get
        risky = [
            _p(t, t) for t in ["VFINX", "NAESX", "FDIVX", "VEIEX", "VGSIX", "VUSTX", "VWEHX", "VBMFX", "PCRIX", "VFITX"]
        ]
        canary = [_p(t, t) for t in ["VEIEX", "VBMFX"]]
        cash = _p("VFISX", "VFISX")
        defensive = [cash]  # mirrors daa3.py default (universe8 has no key)
        prices_m, vol_m, reg, hurdle, stressed = self._frame(prices_daily)

        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)

        # Regime weights on the same four legs [A5]:
        # calm [12,4,2,1]/19 == fixed exactly; normal equal; stressed distant.
        w_fix = np.array([12.0, 4.0, 2.0, 1.0]) / 19.0
        w_nrm = np.array([1.0, 1.0, 1.0, 1.0]) / 4.0
        w_str = np.array([1.0, 2.0, 4.0, 12.0]) / 19.0
        legs = [r1, r3, r6, r12]

        def _wavg(w):
            return sum(wi * leg for wi, leg in zip(w, legs, strict=False))

        if not self.adaptive:
            mom = _wavg(w_fix)
        else:
            mom = _pick_by_regime(_wavg(w_fix), _wavg(w_nrm), _wavg(w_str), reg, _wavg(w_fix))

        cols = sorted(set(risky) | set(canary) | set(defensive) | {cash})
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)
        n_canary = len(canary)

        for date in prices_m.index[12:]:  # r12 needs 13 month-ends
            hd = float(hurdle.loc[date]) if self.adaptive else 0.0
            mrow = mom.loc[date]
            if mrow.isna().any():
                continue
            bad_count = int((mrow[canary] <= hd).sum())
            cash_fraction = bad_count / n_canary
            if bad_count == 0:
                selected = mrow[risky].nlargest(6).index
                B.loc[date, selected] = 1.0 / len(selected)
            else:
                selected_def = mrow[defensive].nlargest(min(3, len(defensive))).index
                B.loc[date, selected_def] = (1 - cash_fraction) / len(selected_def)
            if cash_fraction > 0:
                B.loc[date, cash] += cash_fraction
        return B

    # --------------------------------------------------------
    # 5. PAA — Keller (2016), mirroring strategy_paa2.py
    # --------------------------------------------------------
    def _w_paa(self, prices_daily):
        _p = self.proxy.get
        aggressive = [_p(t, t) for t in ["VTI", "EFA", "VEIEX", "VNQ", "DBC", "GLD", "TLT", "IEF"]]
        safe = _p("VFISX", "VFISX")
        prices_m, vol_m, reg, hurdle, stressed = self._frame(prices_daily)

        if not self.adaptive:
            mom = self._momx(prices_m, 12)
        else:
            m4 = self._momx(prices_m, 4)
            m8 = self._momx(prices_m, 8)
            m12 = self._momx(prices_m, 12)
            mom = _pick_by_regime(m4, m8, m12, reg, m12)

        mom_a = mom[aggressive]
        ranks = mom_a.rank(axis=1, ascending=False, method="first")
        selected = ranks <= 3
        n_selected = selected.sum(axis=1)

        cols = aggressive + [safe]
        weights = pd.DataFrame(0.0, index=prices_m.index, columns=cols)
        agg_w = selected.astype(float).div(n_selected.where(n_selected > 0, 1), axis=0)
        weights.loc[:, aggressive] = agg_w.values

        avg_mom = mom_a.mean(axis=1)
        h = hurdle if self.adaptive else pd.Series(0.0, index=prices_m.index)
        protective = (avg_mom < h) & mom_a.notna().all(axis=1)

        weights.loc[protective, aggressive] = 0.0
        weights.loc[protective, safe] = 1.0

        # Drop pre-history rows (all-NaN momentum -> no signal)
        weights = weights.where(mom_a.notna().all(axis=1), 0.0)
        return weights

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        cols = list(B_m.columns)
        px = prices_daily[cols].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = (B_m.reindex(combined).ffill().reindex(px.index)).fillna(0.0)
        B_d = B_d.reindex(columns=cols)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation: 5 pairs (fixed vs vol-adaptive)
# ============================================================
def _stats(B_d, X_d):
    from utils_plotting import compute_stats

    rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1)
    # Start at first date with a real (nonzero) allocation
    active = B_d.sum(axis=1) > 1e-12
    first = active[active].index[0]
    rets = rets.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return compute_stats(eq), eq


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    tickers = sorted({t for s in STRATEGIES for t in PAIR_CONFIG[s]["universe"]})
    print(f"Loading {len(tickers)} tickers...")
    prices = load_prices_with_fallback(tickers)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    rows = []
    for strat in STRATEGIES:
        # Each pair runs on its OWN full available window (pair's universe
        # only), so fixed vs adaptive share the window but strategies with
        # older tickers get their full history.
        uni = PAIR_CONFIG[strat]["universe"]
        px_pair = prices[uni]
        pair = {}
        for adaptive in (False, True):
            mode = f"{strat}_{'voladapt' if adaptive else 'fixed'}"
            algo = VolRetro.from_registry(mode)
            print(f"\n>>> Running: {mode}")
            try:
                res = algo.run(px_pair)
            except Exception as e:
                print(f"  FAIL: {type(e).__name__}: {e}")
                continue
            s, eq = _stats(res.B.fillna(0.0), res.X)
            pair[adaptive] = (s, eq)
            print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
            print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")
        rows.append((strat, pair))

    # Pair comparison table
    print("\n" + "=" * 88)
    print("PAIR COMPARISON — fixed vs vol-adaptive (same window within each pair)")
    print("=" * 88)
    print(f"  {'strategy':12s} {'mode':14s} {'CAGR':>8s} {'Sharpe':>7s} {'MaxDD':>8s} {'window'}")
    verdicts = {}
    for strat, pair in rows:
        if False not in pair or True not in pair:
            print(f"  {strat:12s} INCOMPLETE — skipped verdict")
            verdicts[strat] = "incomplete"
            continue
        sf, _ = pair[False]
        sa, _ = pair[True]
        win0 = pair[False][1].index[0].date()
        win1 = pair[False][1].index[-1].date()
        print(
            f"  {strat:12s} {'fixed':14s} {sf['CAGR']:>8.2%} {sf['Sharpe']:>7.2f} {sf['MaxDD']:>8.2%} {win0} -> {win1}"
        )
        print(f"  {'':12s} {'voladapt':14s} {sa['CAGR']:>8.2%} {sa['Sharpe']:>7.2f} {sa['MaxDD']:>8.2%}")
        d_sharpe = sa['Sharpe'] - sf['Sharpe']
        d_cagr = sa['CAGR'] - sf['CAGR']
        d_dd = sa['MaxDD'] - sf['MaxDD']  # positive = shallower drawdown
        print(f"  {'':12s} {'delta':14s} {d_cagr:>+8.2%} {d_sharpe:>+7.2f} {d_dd:>+8.2%}")
        # Verdict rule [A6, OUR SPEC]: improved = Sharpe up >= 0.03 with
        # CAGR not down more than 1pp; worse = Sharpe down >= 0.03 or CAGR
        # down > 1pp; else flat.
        if d_sharpe >= 0.03 and d_cagr > -0.01:
            v = "IMPROVED"
        elif d_sharpe <= -0.03 or d_cagr < -0.01:
            v = "WORSE"
        else:
            v = "FLAT"
        verdicts[strat] = v
        print(f"  {'':12s} verdict: {v}")

    print("\n>>> VERDICTS")
    for strat in STRATEGIES:
        print(f"  {strat:12s}: {verdicts.get(strat, 'n/a')}")
    n_imp = sum(1 for v in verdicts.values() if v == "IMPROVED")
    n_worse = sum(1 for v in verdicts.values() if v == "WORSE")
    print(f"\n  {n_imp}/5 improved, {n_worse}/5 worse, {5 - n_imp - n_worse}/5 flat-or-incomplete")


if __name__ == "__main__":
    main()
