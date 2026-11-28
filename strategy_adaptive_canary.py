#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Our spec (Oct 2026) (2026), "Regime-conditional canary weights"
  - URL: n/a
  - Status: original research
  - What we implemented: Multi-canary vote with regime-adaptive weights: inflation/rates regime down-weights TIP, up-weights stress/HY; high-vol regime down-weights VIX vote; VIX threshold at 75th pct; 50/50 middle state.
  - Our deviations: Complexity earned +1.85pp CAGR vs static multi-canary mainly via fewer VIX-noise false alarms.
  - Nov 2026 (attempt-34 fix): _load_vix now raises on a failed/empty
    ^VIX download instead of degrading the VIX vote (all-NaN on Yahoo 429).
  - Validation: Ours 11.31%/0.85/-20.50% (2009-06->2026-10) vs static 9.46%/0.82/-19.34%

ADAPTIVE CANARY — regime-conditional canary weighting.
--------------------------------------------------------
Original (Oct 2026). Builds on the multi-canary vote but weights each
canary by regime, based on measured hit/miss patterns across 8 episodes
(2008 GFC, 2010 flash, 2011 debt, 2015 China, 2018 Q4, 2020 COVID,
2022 bear, 2025 tariff).

MEASURED PATTERNS (from /tmp/canary_analysis.py):
  - TIP 13612 canary is SLOW: missed 2010/2011/2020, fired 11-357d late
    elsewhere. In 2022 (inflation regime) TIPS fell WITH bonds — the
    canary was not just late but conceptually broken.
  - Stress score >= 60 is PRECISE but RARE: 3 false alarms in 13 blocks,
    but only fired for 2008-scale events. Threshold too high for -15%
    drawdowns.
  - VIX > trailing median is NOISE: 82 blocks, 31 false alarms.
  - Multi-canary vote smooths but inherits TIP's slowness.

REGIME-CONDITIONAL LOGIC (all causal, no lookahead):
  Regime is detected from bond momentum and VIX level:
  1. INFLATION regime: yield curve inverted (GS10 - TB3MS < 0).
     TIP canary weight -> 0 (TIPS unreliable when inflation drives
     the selloff; proven by 2022). Up-weight HY spread + stress.
     (Tested IEF 6m momentum < 0 as an earlier trigger; rejected:
     fires on any bond selloff, worsened MaxDD to -27.4%.)
  2. HIGH-VOL regime: VIX > 25 and NOT inflation regime.
     VIX level is uninformative when already elevated -> down-weight
     VIX vote, up-weight HY spread (credit confirms real stress).
  3. NORMAL regime: roughly equal weights.

  Additionally the stress threshold is regime-aware: in inflation or
  high-vol regimes the stress vote uses >= 45 instead of >= 60, so
  smaller drawdowns (2011/2015/2018-scale) are caught.

Votes (monthly, same as multicanary):
  (a) TIP 13612U momentum > 0
  (b) stress score < regime threshold (60 normal, 45 stressed)
  (c) VIX < trailing 252d 75th percentile (tighter than median: less noise)
  (d) HY spread < trailing 24m median

  Weighted score = sum(w_i * vote_i). >= 0.60 -> 100% SPY;
  <= 0.35 -> 100% BIL; else 50/50.

CITATIONS:
  - TIP canary: Keller & Keuning (2023).
  - Stress ensemble: strategy_stress_ensemble.py.
  - Regime patterns: measured in-repo (Oct 2026), not published.

ASSUMPTIONS (flagged):
  - A1: regime cutoffs (curve < 0, VIX > 25, stress 45/60, VIX 75th pct,
    score 0.60/0.35) are OUR spec, chosen from the episode analysis.
  - A2: HY spread splice and VIX feed as in strategy_multicanary.py.
  - A3: month-end signals, next-month application, no lookahead. FRED monthly
    series (GS10/TB3MS curve, HY spread) carry a one-month publication lag
    (FIX 2026-10-12): the signal at month-end M uses the M-1 observation,
    since FRED publishes M's average after M ends.

Mode:
  adaptive_canary: as described above.

ALGORITHM INTUITION:
  Multi-canary vote (TIP + stress + VIX + HY spread) with regime-conditional weights: inflation regime zeroes the TIP canary (TIPS fell with bonds in 2022 — conceptually broken there) and up-weights credit; high-vol regime down-weights the noisy VIX vote. Beat the static vote by +1.85pp CAGR mainly via fewer VIX false alarms.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 11.31%/0.85/-20.50% (2009-06->2026-10) vs static 9.46%/0.82/-19.34%

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Complexity earned +1.85pp CAGR vs static multi-canary mainly via fewer VIX-noise false alarms. Replication status: n/a.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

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

import os

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY", "TIP", "^VIX"],
    "fmp": [],
    "fred": ["BAA", "BAMLH0A0HYM2", "GS10", "TB3MS"],
    "parquet": [],
    "csv": [],
}

# Regime cutoffs
VIX_HIGH = 25.0  # VIX > 25 -> high-vol regime
STRESS_THR_NORMAL = 60.0
STRESS_THR_STRESSED = 45.0
VIX_Q = 0.75  # 75th percentile (tighter than median)
SCORE_ON = 0.60
SCORE_OFF = 0.35

# Regime-conditional weights: (tip, stress, vix, hy)
W_NORMAL = (0.25, 0.25, 0.25, 0.25)
W_INFLATION = (0.00, 0.35, 0.25, 0.40)  # TIP broken; credit + stress lead
W_HIGHVOL = (0.20, 0.30, 0.10, 0.40)  # VIX uninformative; credit confirms


ADAPTIVE_MODE_REGISTRY = {
    "adaptive_canary": {
        "tickers": {"equity": "SPY", "cash": "BIL", "canary": "TIP", "vix": "^VIX"},
        "label": "Adaptive canary (regime-conditional weights)",
        "funds": ["SPY", "BIL", "TIP", "IEF"],
        "non_investable": ["TIP", "IEF"],
        "citation": (
            "Original (Oct 2026): 4 canaries weighted by regime "
            "(inflation/high-vol/normal) from measured hit/miss patterns."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AdaptiveCanary": ["adaptive_canary"]}


from taa_common.signals import _month_end
from taa_common.signals import mom_13612u as _mom_13612U_m


def _offline_or_snapshot():
    """Mirror data_loader._offline_or_snapshot: TAA_OFFLINE set decides;
    unset + TAA_DATA_DIR set means offline."""
    v = os.environ.get("TAA_OFFLINE")
    if v is not None:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(os.environ.get("TAA_DATA_DIR"))


def _load_vix(index, vix_ticker) -> pd.Series:
    # Fail loudly (Nov 2026, attempt-34 fix): a failed ^VIX download used
    # to surface as an opaque KeyError, or — on a Yahoo 429 that returns
    # all-NaN closes without raising — as a silent all-NaN series whose
    # votes then abstained. There is no local ^VIX cache read here
    # (data/vix_cache.csv ends Oct 30, 2026 — stale vs a Nov-20 panel), so
    # under TAA_OFFLINE=1 the download is still attempted (yfinance
    # bypasses the socket block taa_testdata installs) and any failure
    # raises instead of degrading.
    start = (index[0] - pd.offsets.BDay(400)).date().isoformat()
    try:
        raw = yf.download(vix_ticker, start=start, auto_adjust=True)["Close"]
    except Exception as e:
        raise RuntimeError(
            f"[adaptive_canary] Yahoo download failed for {vix_ticker} "
            f"(start {start}, TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); "
            f"aborting instead of degrading the VIX vote: {e}"
        ) from e
    if isinstance(raw, pd.DataFrame):
        raw = raw.iloc[:, 0]
    if raw is None or len(raw) == 0 or raw.notna().sum() == 0:
        raise RuntimeError(
            f"[adaptive_canary] Yahoo download for {vix_ticker} returned no "
            f"usable data (start {start}); aborting instead of degrading "
            "the VIX vote."
        )
    return raw.reindex(index).ffill()


def _load_hy_spread(index) -> pd.Series:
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


class AdaptiveCanary(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AdaptiveCanary":
        key = mode.lower()
        if key not in ADAPTIVE_MODE_REGISTRY:
            raise ValueError(f"Unknown AdaptiveCanary registry mode: {mode}")
        cfg = ADAPTIVE_MODE_REGISTRY[key].copy()
        return AdaptiveCanary(
            funds=kwargs.pop("funds", cfg["funds"]),
            non_investable=kwargs.pop("non_investable", cfg.get("non_investable", [])),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, non_investable=None, mode="adaptive_canary", config=None, **kwargs):
        super().__init__(min_history_months=25, **kwargs)
        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.non_investable = list(non_investable or [])
        self.mode = mode
        self.investable = sorted(set(self.funds) - set(self.non_investable))

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        from strategy_stress_ensemble import StressEnsemble

        tickers = self.config["tickers"]
        eq, cash, canary = tickers["equity"], tickers["cash"], tickers["canary"]
        px = prices_daily[self.funds].sort_index()
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        midx = prices_m.index

        # --- votes (monthly) ---
        tip_mom = (
            _mom_13612U_m(month_end(px[canary], "last")) if canary in px.columns else pd.Series(np.nan, index=midx)
        )
        tip_mom.index = tip_mom.index.to_period("M")

        se = StressEnsemble()
        stress_d = se.stress_score(prices=px[[eq]].dropna())
        stress_m = _month_end(stress_d)

        vix = _load_vix(px.index, tickers["vix"])
        vix_q75 = vix.rolling(252, min_periods=252).quantile(VIX_Q)
        vix_m = _month_end(vix)
        vix_q_m = _month_end(vix_q75)
        vix_level_m = vix_m  # for regime

        hy = _load_hy_spread(px.index)
        hy_med = hy.rolling(504, min_periods=252).median()
        # FRED publication lag (FIX 2026-10-12): FRED monthly series are
        # released after month-end, so the M-month observation is not known
        # at M's close. Lag one month: the signal at month-end M uses the
        # M-1 observation. (The old code used M's own average at M's close,
        # 2-3 days before FRED publishes it.)
        hy_m = _month_end(hy).shift(1)
        hy_med_m = _month_end(hy_med).shift(1)

        # --- regime (monthly, causal) ---
        # INFLATION: yield curve inverted (GS10 - TB3MS < 0).
        # Tested IEF-momentum as an earlier trigger but it fires too
        # often (any bond selloff) and worsened MaxDD (-27.4%). Curve
        # inversion is late (Nov 2022) but precise. 2022 remains a
        # known weakness: no canary catches stocks+bonds falling
        # together early.
        curve = _load_curve(px.index)
        # Same one-month FRED publication lag as the HY series above.
        curve_m = _month_end(curve).shift(1)

        B = pd.DataFrame(0.0, index=midx, columns=self.investable)
        for date in midx:
            # regime detection
            cv = curve_m.get(date)
            vv = vix_level_m.get(date)
            if pd.notna(cv) and cv < 0.0:
                w = W_INFLATION
                stress_thr = STRESS_THR_STRESSED
            elif pd.notna(vv) and vv > VIX_HIGH:
                w = W_HIGHVOL
                stress_thr = STRESS_THR_STRESSED
            else:
                w = W_NORMAL
                stress_thr = STRESS_THR_NORMAL

            # votes
            v_tip = tip_mom.get(date)
            v_stress = stress_m.get(date)
            v_vix = vix_m.get(date)
            v_vixq = vix_q_m.get(date)
            v_hy = hy_m.get(date)
            v_hymed = hy_med_m.get(date)

            score = 0.0
            wsum = 0.0
            if pd.notna(v_tip):
                score += w[0] * (1.0 if v_tip > 0 else 0.0)
                wsum += w[0]
            if pd.notna(v_stress):
                score += w[1] * (1.0 if v_stress < stress_thr else 0.0)
                wsum += w[1]
            if pd.notna(v_vix) and pd.notna(v_vixq):
                score += w[2] * (1.0 if v_vix < v_vixq else 0.0)
                wsum += w[2]
            if pd.notna(v_hy) and pd.notna(v_hymed):
                score += w[3] * (1.0 if v_hy < v_hymed else 0.0)
                wsum += w[3]

            row = pd.Series(0.0, index=self.investable)
            if wsum < 1e-9:
                row[cash] = 1.0
            else:
                s = score / wsum  # normalize to available votes
                if s >= SCORE_ON:
                    row[eq] = 1.0
                elif s <= SCORE_OFF:
                    row[cash] = 1.0
                else:
                    row[eq] = 0.5
                    row[cash] = 0.5
            B.loc[date] = row

        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        return px.index[25 * 21]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.config["tickers"]["cash"]] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    for mode in ADAPTIVE_MODE_REGISTRY:
        algo = AdaptiveCanary.from_registry(mode)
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


if __name__ == "__main__":
    main()
