#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — regime-aware canary TAA (Oct 2026; synthesizes canary forensics, no paper)
  - URL: n/a
  - Status: original research
  - What we implemented: 3 layers: regime classifier (normal/rates shock/credit stress/vol spike) -> regime-specific canaries -> defensive asset mapping; dual-falling guard (SPY 6m<0 & IEF 6m<0 -> BIL); bond guard; 50/50 SPY/QQQ tilt when QQQ le
  - Our deviations: All thresholds OUR SPEC. No TLT sleeve; no VRP/Zweig early-entry overrides. Best risk-adjusted system in library.
  - Validation: Ours 11.54%/1.06/-13.17% (2009-05-29->2026-10-09); 2020: +0.3% vs -33.4% SPY; 2022: -10.0% vs -18.2%

SENTINEL — regime-aware tactical allocation with regime-conditional canaries.
----------------------------------------------------------------------------
Original (Oct 2026). Synthesizes the Oct 2026 canary research:

  1. Canary forensics (8 episodes): TIP 13612 is SLOW (misses fast crashes,
     conceptually broken in 2022 — TIPS fell with bonds); stress >= 60 is
     precise but rare; VIX > median is noise (31 false alarms / 82 blocks);
     2022 broke every canary (rates event, not credit/vol).
  2. Adaptive canary (11.31%/0.85/-20.50%) beats static vote via
     regime-conditional weights.
  3. HAA Gold (16.00%/1.35/-15.69%) is the best standalone; its momentum
     re-entry is already well-calibrated — do not override it.
  4. de Longis T-bill variant: routing defensive to BIL in rate-shock
     regimes cuts MaxDD -29% -> -19%.
  5. Early-entry overlays (VRP, Zweig) HURT — excluded by design.
  6. Never hold duration (TLT) in defensive — 2022 lesson.

ARCHITECTURE (3 layers, all monthly, causal, no lookahead):

  Layer 1 — Regime classifier (priority order):
    RATES_SHOCK:   curve (GS10-TB3MS) < 0
                   OR [TIP 6m mom < IEF 6m mom AND IEF 6m mom < 0]
                   (TIPS underperforming falling nominals = real yields
                   spiking = rates shock, catches 2022 before inversion)
    CREDIT_STRESS: HY spread > trailing 24m (504d) 75th percentile
    VOL_SPIKE:     VIX > trailing 252d 75th percentile
    NORMAL:        none of the above

  Layer 2 — Regime-conditional canary set (the key innovation: different
  canaries for different regimes, because no single canary works everywhere):
    NORMAL:        (a) TIP 13612U momentum > 0   [HAA's canary, works here]
                   (b) SPY > 10-month SMA        [trend]
    RATES_SHOCK:   (a) IEF 3m mom > BIL 3m mom   [bonds beating bills =
                                                  rates stabilizing]
                   (b) curve 3m change > 0       [steepening = normalizing]
                   NO TIP (broken here), NO duration in defense.
    CREDIT_STRESS: (a) HY spread 63d change < 0  [spreads tightening]
                   (b) stress ensemble score < 45 [ensemble calming]
                   NO TIP.
    VOL_SPIKE:     (a) VIX/VIX3M < 1.0           [backwardation ended]
                   (b) VIX 21d change < 0        [spike abating]
                   75th pct threshold, not median (less noise).

  Layer 3 — Allocation:
    Both canaries pass          -> 100% equity: 50/50 SPY/QQQ if QQQ 12m
                                   momentum > SPY 12m momentum (growth tilt
                                   in tech-led markets [A8]), else 100% SPY
    Mixed (exactly one passes)  -> 50% SPY / 50% BIL (uncertain: half risk)
    Neither passes              -> defensive by regime:
      RATES_SHOCK   -> 100% BIL
      CREDIT_STRESS ->  50% BIL / 50% IEF   (short duration only)
      VOL_SPIKE     -> 100% BIL
      NORMAL        -> 100% IEF
    BOND GUARD [A6]: in ANY regime, if IEF 6m momentum < 0 (bonds in
      drawdown), defensive allocations holding IEF switch to 100% BIL.
      (2022 lesson: never defend with falling bonds.)
    DUAL-FALLING GUARD [A7]: if SPY 6m momentum < 0 AND IEF 6m momentum
      < 0 (stocks AND bonds falling together = diversification broken),
      go 100% BIL regardless of regime/canaries. Catches 2022-style
      episodes where no single canary fires early enough.

CITATIONS:
  - TIP canary / 13612U: Keller & Keuning (2023), Hybrid Asset Allocation.
  - Stress ensemble: strategy_stress_ensemble.py (VIX term structure,
    HY spread, dollar, yield curve).
  - VIX term structure as timing: MDPI JRFM "VIX Futures as a Market
    Timing Indicator" (practitioner-cited in stress ensemble docs).
  - Regime patterns: measured in-repo Oct 2026 (canary forensics,
    8 episodes), not published.

ASSUMPTIONS (all OUR SPEC, flagged):
  - A1: regime cutoffs (curve < 0, TIP<IEF 6m, HY 75th/504d, VIX 75th/252d)
    chosen from the episode analysis, not published.
  - A2: canary lookbacks (3m for rates/credit/vol abatement signals,
    13612U + 10m SMA for normal) are our design.
  - A3: 70/30 SPY/QQQ middle state and regime defensive mappings are
    our construction.
  - A4: HY spread = BAMLH0A0HYM2 spliced with BAA-GS10 proxy (FRED
    restricts HY OAS to ~3y history); 1-month reporting lag on FRED.
  - A5: month-end signals apply to the following month (shift(1)).
  - A7: Nov 2026 (attempt-34 fix): _load_vix / _load_vix_term raise on a
    failed/empty ^VIX or ^VIX3M download instead of degrading the votes
    (all-NaN on Yahoo 429). (A6 is the BOND GUARD, above.)

Mode:
  sentinel: as described above.

ALGORITHM INTUITION:
  Three-layer regime-aware TAA (original Oct 2026 research): (1) classifies the regime — rates shock, credit stress, vol spike, or normal; (2) applies regime-conditional canaries (different early-warning signals per regime, since no single canary works everywhere — TIP is dropped in rates shocks after 2022 broke it); (3) maps to defensive assets with a bond guard and a dual-falling guard (stocks AND bonds down -> BIL).

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress. Validated: Ours 11.54%/1.06/-13.17% (2009-05-29->2026-10-09); 2020: +0.3% vs -33.4% SPY; 2022: -10.0% vs -18.2%

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: All thresholds OUR SPEC. No TLT sleeve; no VRP/Zweig early-entry overrides. Best risk-adjusted system in library. Replication status: n/a.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/spy200_comparison.csv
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# --- Regime cutoffs [A1] ---
CURVE_INV = 0.0  # GS10 - TB3MS < 0 -> inverted
HY_Q = 0.75  # 75th percentile
HY_LOOKBACK_D = 504  # 24 months of trading days
VIX_Q = 0.75  # 75th percentile (not median: less noise)
VIX_LOOKBACK_D = 252

# --- Canary thresholds [A2] ---
STRESS_THR = 45.0  # stress < 45 = calming (lowered from 60: catches
# 2011/2015/2018-scale events, per forensics)
TERM_THR = 1.0  # VIX/VIX3M < 1.0 = backwardation ended


SENTINEL_MODE_REGISTRY = {
    "sentinel": {
        "tickers": {"equity": "SPY", "tech": "QQQ", "cash": "BIL", "bond": "IEF", "canary": "TIP"},
        "label": "Sentinel (regime-aware canary TAA)",
        "funds": ["SPY", "QQQ", "BIL", "IEF", "TIP"],
        "non_investable": ["TIP"],
        "citation": (
            "Original (Oct 2026): 3-layer regime-aware TAA — regime "
            "classifier -> regime-conditional canaries -> regime defensive "
            "mapping. Synthesizes Oct 2026 canary forensics."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Sentinel": ["sentinel"]}


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. BAMLH0A0HYM2/BAA/GS10/TB3MS are FRED series (loaded via
# data_loader), not Yahoo tickers. ^VIX/^VIX3M are index names the
# strategy downloads itself via yfinance — NOT declared here.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "QQQ", "SPY", "TIP"],
    "fmp": [],
    "fred": ["BAA", "BAMLH0A0HYM2", "GS10", "TB3MS"],
    "parquet": [],
    "csv": [],
}


from taa_common.signals import _month_end
from taa_common.signals import mom_13612u as _mom_13612U_m


def _offline_or_snapshot():
    """Mirror data_loader._offline_or_snapshot: TAA_OFFLINE set decides;
    unset + TAA_DATA_DIR set means offline."""
    v = os.environ.get("TAA_OFFLINE")
    if v is not None:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(os.environ.get("TAA_DATA_DIR"))


def _download_close(ticker, start):
    """Download one Yahoo close series, failing loudly (Nov 2026,
    attempt-34 fix): a failed download used to surface as an opaque
    KeyError, or — on a Yahoo 429 that returns all-NaN closes without
    raising — as a silent all-NaN series whose votes then abstained.
    There is no local ^VIX/^VIX3M cache read here (data/vix_cache.csv
    ends Oct 30 and vix3m_cache.csv ends Oct 9, 2026 — stale vs a Nov-20
    panel), so under TAA_OFFLINE=1 the download is still attempted
    (yfinance bypasses the socket block taa_testdata installs) and any
    failure raises instead of degrading."""
    try:
        raw = yf.download(ticker, start=start, auto_adjust=True, progress=False)["Close"]
    except Exception as e:
        raise RuntimeError(
            f"[sentinel] Yahoo download failed for {ticker} "
            f"(start {start}, TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); "
            f"aborting instead of degrading the votes: {e}"
        ) from e
    if isinstance(raw, pd.DataFrame):
        raw = raw.iloc[:, 0]
    if raw is None or len(raw) == 0 or raw.notna().sum() == 0:
        raise RuntimeError(
            f"[sentinel] Yahoo download for {ticker} returned no usable "
            f"data (start {start}); aborting instead of degrading the votes."
        )
    raw.index = pd.to_datetime(raw.index)
    return raw


def _load_vix(index) -> pd.Series:
    start = (index[0] - pd.offsets.BDay(400)).date().isoformat()
    vix = _download_close("^VIX", start)
    return vix.reindex(index).ffill()


def _load_vix_term(index) -> pd.Series:
    """VIX / VIX3M ratio, daily. >1 = backwardation (stress)."""
    start = (index[0] - pd.offsets.BDay(400)).date().isoformat()
    vix = _download_close("^VIX", start)
    vix3m = _download_close("^VIX3M", start)
    ratio = (vix / vix3m).reindex(index).ffill()
    return ratio


def _load_hy_spread(index) -> pd.Series:
    """HY OAS spliced with BAA-GS10 proxy (FRED limits HY OAS to ~3y)."""
    from data_loader import load_fred_with_fallback

    try:
        hy = load_fred_with_fallback("BAMLH0A0HYM2")
        hy = pd.Series(hy).reindex(index).ffill() if hy is not None else None
    except Exception:
        hy = None
    try:
        baa = load_fred_with_fallback("BAA")
        gs10 = load_fred_with_fallback("GS10")
        proxy = (
            (pd.Series(baa) - pd.Series(gs10)).reindex(index).ffill() if baa is not None and gs10 is not None else None
        )
    except Exception:
        proxy = None
    if hy is not None and hy.notna().sum() > 100:
        c = proxy.copy() if proxy is not None else pd.Series(np.nan, index=index)
        c.loc[hy.dropna().index] = hy.dropna()
        return c
    return proxy if proxy is not None else pd.Series(np.nan, index=index)


def _load_curve(index) -> pd.Series:
    """GS10 - TB3MS, monthly FRED ffilled to daily."""
    from data_loader import load_fred_with_fallback

    try:
        gs10 = pd.Series(load_fred_with_fallback("GS10")).reindex(index).ffill()
        tb3m = pd.Series(load_fred_with_fallback("TB3MS")).reindex(index).ffill()
        return gs10 - tb3m
    except Exception:
        return pd.Series(np.nan, index=index)


class Sentinel(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Sentinel":
        key = mode.lower()
        if key not in SENTINEL_MODE_REGISTRY:
            raise ValueError(f"Unknown Sentinel registry mode: {mode}")
        cfg = SENTINEL_MODE_REGISTRY[key].copy()
        return Sentinel(
            funds=cfg["funds"],
            non_investable=cfg.get("non_investable", []),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, non_investable=None, mode="sentinel", config=None, **kwargs):
        super().__init__(min_history_months=25, **kwargs)
        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.non_investable = list(non_investable or [])
        self.mode = mode
        self.investable = sorted(set(self.funds) - set(self.non_investable))

    # ----------------------------------------------------------
    # Layer 1 + 2 + 3: monthly weights
    # ----------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        from strategy_stress_ensemble import StressEnsemble

        tickers = self.config["tickers"]
        px = prices_daily[self.funds].sort_index()
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        midx = prices_m.index

        # --- investable price signals (monthly) ---
        tip_mom = _mom_13612U_m(prices_m[tickers["canary"]])
        spy_sma10 = prices_m[tickers["equity"]].rolling(10).mean()
        spy_12m = prices_m[tickers["equity"]].pct_change(12)
        ief_3m = prices_m[tickers["bond"]].pct_change(3)
        bil_3m = prices_m[tickers["cash"]].pct_change(3)
        tip_6m = prices_m[tickers["canary"]].pct_change(6)
        ief_6m = prices_m[tickers["bond"]].pct_change(6)

        # --- external series (daily -> monthly) ---
        curve_d = _load_curve(px.index)
        curve_m = _month_end(curve_d)
        curve_chg_3m = curve_m.diff(3)

        hy_d = _load_hy_spread(px.index)
        hy_q75_d = hy_d.rolling(HY_LOOKBACK_D, min_periods=HY_LOOKBACK_D).quantile(HY_Q)
        hy_chg_63d = hy_d.diff(63)
        hy_m = _month_end(hy_d)
        hy_q75_m = _month_end(hy_q75_d)
        hy_chg_m = _month_end(hy_chg_63d)

        vix_d = _load_vix(px.index)
        vix_q75_d = vix_d.rolling(VIX_LOOKBACK_D, min_periods=VIX_LOOKBACK_D).quantile(VIX_Q)
        # 63d (not 21d): less twitchy during bear-market rallies [A2]
        vix_chg_63d = vix_d.diff(63)
        vix_m = _month_end(vix_d)
        vix_q75_m = _month_end(vix_q75_d)
        vix_chg_m = _month_end(vix_chg_63d)

        term_d = _load_vix_term(px.index)
        term_m = _month_end(term_d)

        # stress ensemble score (computed once, resampled monthly)
        se = StressEnsemble()
        stress_d = se.stress_score(prices=px[[tickers["equity"]]].dropna())
        stress_m = _month_end(stress_d)

        # --- regime defensive map [A3] ---
        DEFENSIVE = {
            "RATES_SHOCK": {tickers["cash"]: 1.0},
            "CREDIT_STRESS": {tickers["cash"]: 0.5, tickers["bond"]: 0.5},
            "VOL_SPIKE": {tickers["cash"]: 1.0},
            "NORMAL": {tickers["bond"]: 1.0},
        }

        B = pd.DataFrame(0.0, index=midx, columns=self.investable)
        regimes = {}
        for date in midx:
            # ============ Layer 1: regime classifier ============
            # RATES_SHOCK: curve inverted OR (TIPS underperforming FALLING
            # nominals = real yields spiking). The OR catches 2022-style
            # episodes before the curve inverts. [A1]
            cv = curve_m.get(date)
            t6 = tip_6m.get(date)
            i6 = ief_6m.get(date)
            hyv = hy_m.get(date)
            hyq = hy_q75_m.get(date)
            vxv = vix_m.get(date)
            vxq = vix_q75_m.get(date)

            curve_inv = pd.notna(cv) and cv < CURVE_INV
            real_yield_spike = pd.notna(t6) and pd.notna(i6) and t6 < i6 and i6 < 0
            is_rates = curve_inv or real_yield_spike
            is_credit = pd.notna(hyv) and pd.notna(hyq) and hyv > hyq
            is_vol = pd.notna(vxv) and pd.notna(vxq) and vxv > vxq

            if is_rates:
                regime = "RATES_SHOCK"
            elif is_credit:
                regime = "CREDIT_STRESS"
            elif is_vol:
                regime = "VOL_SPIKE"
            else:
                regime = "NORMAL"
            regimes[date] = regime

            # ============ Layer 2: regime-conditional canaries ============
            c1 = c2 = None  # None = no data -> treated as fail
            if regime == "NORMAL":
                tm = tip_mom.get(date)
                sp = prices_m[tickers["equity"]].get(date)
                sma = spy_sma10.get(date)
                c1 = (tm > 0) if pd.notna(tm) else False
                c2 = (sp > sma) if pd.notna(sp) and pd.notna(sma) else False
            elif regime == "RATES_SHOCK":
                i3 = ief_3m.get(date)
                b3 = bil_3m.get(date)
                cc = curve_chg_3m.get(date)
                c1 = (i3 > b3) if pd.notna(i3) and pd.notna(b3) else False
                c2 = (cc > 0) if pd.notna(cc) else False
            elif regime == "CREDIT_STRESS":
                hc = hy_chg_m.get(date)
                st = stress_m.get(date)
                c1 = (hc < 0) if pd.notna(hc) else False
                c2 = (st < STRESS_THR) if pd.notna(st) else False
            else:  # VOL_SPIKE
                tm_r = term_m.get(date)
                vc = vix_chg_m.get(date)
                c1 = (tm_r < TERM_THR) if pd.notna(tm_r) else False
                c2 = (vc < 0) if pd.notna(vc) else False  # 63d change [A2]

            # ============ Layer 3: allocation ============
            # DUAL-FALLING GUARD [A7]: stocks AND bonds falling together
            # = diversification broken (2022). Overrides everything.
            s6 = prices_m[tickers["equity"]].pct_change(6).get(date)
            dual_falling = pd.notna(s6) and pd.notna(i6) and s6 < 0 and i6 < 0

            # QQQ momentum tilt [A8]: in tech-led markets, split equity
            q12 = prices_m[tickers["tech"]].pct_change(12).get(date)
            s12 = spy_12m.get(date)
            qqq_leads = pd.notna(q12) and pd.notna(s12) and q12 > s12

            row = pd.Series(0.0, index=self.investable)
            n_pass = (1 if c1 else 0) + (1 if c2 else 0)
            if dual_falling:
                row[tickers["cash"]] = 1.0
            elif n_pass == 2:
                if qqq_leads:
                    row[tickers["equity"]] = 0.50
                    row[tickers["tech"]] = 0.50
                else:
                    row[tickers["equity"]] = 1.0
            elif n_pass == 1:
                # Mixed: uncertain regime, half risk
                row[tickers["equity"]] = 0.50
                row[tickers["cash"]] = 0.50
            else:
                # BOND GUARD [A6]: never defend with falling bonds
                bonds_falling = pd.notna(i6) and i6 < 0
                if bonds_falling:
                    row[tickers["cash"]] = 1.0
                else:
                    for k, w in DEFENSIVE[regime].items():
                        row[k] = w
            B.loc[date] = row

        self._regimes = regimes
        # weight-sum sanity
        sums = B.sum(axis=1)
        bad = (sums > 1e-12) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Sentinel weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        # need 504 trading days (HY percentile) + 13 months momentum/SMA
        px = prices_daily[self.funds].dropna()
        idx_by_days = px.index[HY_LOOKBACK_D] if len(px) > HY_LOOKBACK_D else px.index[-1]
        # 13 months of monthly bars (tail(1) keeps DatetimeIndex)
        pm = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        t_mo = pm.index[13] if len(pm) > 13 else pm.index[-1]
        return max(idx_by_days, t_mo)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        tickers = self.config["tickers"]
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, tickers["cash"]] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    for mode in SENTINEL_MODE_REGISTRY:
        algo = Sentinel.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = load_prices_with_fallback(algo.funds)
        px = prices[algo.funds].dropna()
        res = algo.run(px)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        # regime frequency
        if hasattr(algo, "_regimes"):
            from collections import Counter

            print("Regime freq:", dict(Counter(algo._regimes.values())))


if __name__ == "__main__":
    main()
