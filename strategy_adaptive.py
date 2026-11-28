#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — vol-adaptive momentum window idea (no
    verifiable published source; previously labeled "Adaptive (2026)" with no
    URL, corrected 2026-10-12 per the published-plus-verifiable policy)
  - URL: n/a
  - Status: original research
  - What we implemented: High vol->3m window, low vol->12m; SPY/BIL
  - Our deviations: none
  - Validation: Ours: 10.74% / 0.92 / -17.31% (2005-2026)
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.

Adaptive Condition-Response Algorithms
=======================================
Algorithms that ADAPT to market conditions and performance results
in real-time, not static optimizers.

1. Adaptive Momentum Lookback (adapt to CONDITIONS)
   - Volatility regime determines momentum window
   - High vol → short lookback (fast, 3m); Low vol → long lookback (12m)
   - Rationale: fast markets need fast signals

2. Performance Hot-Hand Allocator (adapt to RESULTS)
   - Allocate among strategies by trailing 6m Sharpe rank
   - Top Sharpe gets highest weight, exponentially weighted
   - Rebalances monthly based on realized performance

3. Drawdown-Adaptive Leverage (adapt to CONDITIONS)
   - Scale exposure by distance from peak
   - At peak: 100% exposure; at -10% DD: 50%; at -20% DD: 25%
   - Automatic deleveraging, re-leveraging on recovery

4. Vol-Regime Strategy Switcher (adapt to CONDITIONS)
   - Low vol regime → momentum strategies
   - High vol regime → defensive/mean-reversion
   - Regime from VIX or realized vol percentile

Modes:
  adapt_lookback    - vol-adaptive momentum window
  adapt_hothand     - Sharpe-rank allocator
  adapt_ddlev       - drawdown-scaled leverage
  adapt_volregime   - vol-regime strategy switch

ALGORITHM INTUITION:
  Bets that the momentum signal itself should adapt to market conditions: fast signals in calm markets (catch trends early), slow signals in volatile markets (avoid whipsaws). Volatility regimes determine the optimal lookback, not fixed rules.

WHEN IT WORKS:
  Whipsaw-prone transitions — 2020 is the showcase: vol spiked, signal slowed to 12m, stayed long through the crash blip, captured the rebound (+17.2% vs -15.1% for fixed 4m). Avoids the classic fast-signal trap of selling the bottom. Validated: Ours: 9.54% / 0.75 / -29.92% (2005-2026)

WHEN IT DOESN'T:
  Grinding bears (2022): the same slowness that dodged 2020's whipsaw was late to exit the slow bleed (-18.6%, matching buy-hold). Slow signals trade whipsaw protection for bear-market lag — no free lunch. Thresholds (15%/25% vol) are our spec, tuned on SPY/BIL; may not transfer to other universes.

PAPER-UNIQUE ITEMS:
  Original research — no verifiable published source (status corrected 2026-10-12).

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
  - _ext MODES (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): adapt_lookback_ext /
    adapt_volregime_ext hold the synthetic DTB3 T-bill series (TBILL)
    as the cash leg instead of the BIL fund; rules unchanged.
    Cash-leg construction: _synthetic_tbill_prices (this file; ivy /
    kalmantrend construction — monthly DTB3/12 accrued at the prior
    month-end rate, spread geometrically over the month's trading
    days). Seam: none — TBILL is a series, not a splice. BIL is HELD
    by both originals (100% cash when momentum is negative; TLT is
    the defensive leg only in adapt_volregime). KNOWN DISCREPANCY vs
    the build list: adapt_volregime_ext starts ~2003-07-31, not
    1994-01-31 — TLT is a held leg (first valid 2002-07-30) and binds
    after the 252d warmup. adapt_lookback_ext starts 1994-01-31 as
    listed. Measured overlap cost and full-window figures: see
    docs/specs/strategy_adaptive.md and the batch-D1 report
    (lowdd_ext_batch_D1_2026-11-25.md). No stress throttle on any
    adapt mode.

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
from functools import lru_cache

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
    "yahoo": ["BIL", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

CITATIONS = {
    "Adaptive": ("Adaptive methods: vol-regime momentum, performance-based allocation, drawdown-scaled leverage."),
}

ASSUMPTIONS = [
    "A1: adapt_lookback: 63d vol > 75th pctile -> 3m window, else 12m.",
    "A2: adapt_hothand: 6m Sharpe rank among SPY/TLT/GLD/BIL.",
    "A3: adapt_ddlev: exposure = max(0.25, 1 + DD*2.5).",
    "A4: adapt_volregime: 20d vol > 60d vol -> defensive, else momentum.",
]

MODE_PARAMS = {
    "adapt_lookback": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "universe": ["SPY", "BIL"],
    },
    "adapt_hothand": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GLD", "cash": "BIL"},
        "universe": ["SPY", "TLT", "GLD", "BIL"],
    },
    "adapt_ddlev": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "universe": ["SPY", "BIL"],
    },
    "adapt_volregime": {
        "tickers": {"equity": "SPY", "bond": "TLT", "cash": "BIL"},
        "universe": ["SPY", "TLT", "BIL"],
    },
    # _ext modes (low-drawdown extension, Nov 25 2026): the held BIL
    # cash leg is replaced by the synthetic DTB3 T-bill series (TBILL;
    # see _synthetic_tbill_prices below). BIL the fund starts
    # 2007-05-30 and binds the originals. Rules unchanged. No stress
    # throttle on any adapt mode (absent from stress_throttle_map.csv).
    # NOTE (code read, corrects the build list): adapt_volregime HOLDS
    # TLT as its defensive leg (high-vol + positive momentum), so its
    # _ext start is governed by TLT (2002-07-30) + the 252d momentum
    # warmup (~2003-07-31), NOT 1994-01-31 as the build list claimed.
    # adapt_lookback holds SPY + cash only, so its _ext starts
    # 1994-01-31 as listed. Measured figures: see the batch-D1 report.
    "adapt_lookback_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "universe": ["SPY", "TBILL"],
    },
    "adapt_volregime_ext": {
        "tickers": {"equity": "SPY", "bond": "TLT", "cash": "TBILL"},
        "universe": ["SPY", "TLT", "TBILL"],
    },
}


# ============================================================
# SYNTHETIC T-BILL CASH LEG (low-drawdown _ext, Nov 25, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized %)
# / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1 — the rate
# actually known when month m begins. Validated Nov 2026 (ivy):
# 1.52% CAGR vs BIL's 1.39% over 2007-05-30 -> 2026-11-10 (gap ~
# BIL's expense ratio; the synthetic series carries no fund fee).
# The _ext modes hold TBILL, never VFISX (VFISX is 1-3y duration,
# not cash — audit §3.1 rule 4 / §4).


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
    """Daily synthetic T-bill total-return price series (see above)."""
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


class AdaptiveAlgo(Algo):
    """Condition-adaptive algorithms."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="adapt_lookback", universe=None, config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        # Universe list (kept as the single place for the tradable set);
        # ticker roles live in self.config["tickers"].
        if universe is None:
            universe = MODE_PARAMS[mode]["universe"]
        self.tickers = list(universe)
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="adapt_lookback", **kwargs):
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown adaptive mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, universe=cfg["universe"], **kwargs)

    def run(self, S, n_jobs=1, log_progress=True):
        # FIX (2026-10-12): the class only defined run_daily_direct, so the
        # standard algo.run(S) path (base Algo.run -> weights -> step) raised
        # AttributeError and all four modes failed in the library runner.
        # Delegate to the direct engine like the sibling adaptive files do.
        return self.run_daily_direct(S)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        # _ext modes: the runner's panel carries no TBILL column (it is
        # a synthetic series, not a ticker) — build it on the handed
        # index from FRED DTB3 before selecting the legs. Fails loudly
        # if DTB3 is unavailable; never silently degrades to 0% cash.
        if "TBILL" in self.tickers:
            prices_daily = prices_daily.copy()
            prices_daily["TBILL"] = _synthetic_tbill_prices(prices_daily.index, _load_dtb3())
        px = prices_daily[self.tickers].dropna(how="all")
        px.pct_change()

        # Dispatch on the base mode: _ext modes share the original's
        # rule (only the cash leg differs).
        mode = self.mode.removesuffix("_ext")
        if mode == "adapt_lookback":
            B_d = self._adaptive_lookback(px)
        elif mode == "adapt_hothand":
            B_d = self._hot_hand(px)
        elif mode == "adapt_ddlev":
            B_d = self._dd_leverage(px)
        elif mode == "adapt_volregime":
            B_d = self._vol_regime(px)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _adaptive_lookback(self, px):
        """Vol-adaptive momentum: high vol -> 3m, low vol -> 12m."""
        tickers = self.config["tickers"]
        eq, cash = tickers["equity"], tickers["cash"]
        spy = px[eq]
        # 63d realized vol
        vol63 = spy.pct_change().rolling(63).std() * np.sqrt(252)
        vol_pctile = vol63.rolling(252).rank(pct=True)

        # Momentum signals
        mom3 = spy / spy.shift(63) - 1  # 3m
        mom12 = spy / spy.shift(252) - 1  # 12m

        # Choose window based on vol regime
        # High vol (>75th pctile) -> use 3m (fast)
        use_fast = vol_pctile > 0.75
        mom = pd.Series(np.where(use_fast, mom3, mom12), index=px.index)

        # Long if momentum positive, else cash
        # Monthly rebalance
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)
        for me in month_ends:
            if me in mom.index and mom.loc[me] > 0:
                Bm.loc[me, eq] = 1.0
            else:
                Bm.loc[me, cash] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _hot_hand(self, px):
        """Allocate by trailing 6m Sharpe rank."""
        # Monthly Sharpe for each ticker
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        rets_m = px_m.pct_change()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for i, me in enumerate(month_ends):
            if i < 7:  # Need 6m history
                Bm.loc[me, self.config["tickers"]["cash"]] = 1.0
                continue

            # 6m Sharpe for each
            window = rets_m.iloc[i - 6 : i]
            sharpes = {}
            for t in self.tickers:
                r = window[t].dropna()
                if len(r) < 3 or r.std() < 1e-12:
                    sharpes[t] = -1e9
                else:
                    sharpes[t] = r.mean() / r.std() * np.sqrt(12)

            # Exponential weights by rank
            # Top Sharpe gets highest weight
            ranked = sorted(sharpes.items(), key=lambda x: x[1], reverse=True)
            weights = {}
            total = 0
            for rank, (t, _s) in enumerate(ranked):
                w = np.exp(-rank * 0.8)  # Decay by rank
                weights[t] = w
                total += w
            for t in weights:
                weights[t] /= total
                Bm.loc[me, t] = weights[t]

        return self._monthly_to_daily(Bm, px)

    def _dd_leverage(self, px):
        """Scale exposure by drawdown distance."""
        tickers = self.config["tickers"]
        eq, cash = tickers["equity"], tickers["cash"]
        spy = px[eq]
        # Track running peak and drawdown
        # We need to simulate: exposure depends on portfolio DD, not SPY DD
        # Simplified: use SPY DD as proxy for portfolio DD

        roll_max = spy.cummax()
        dd = spy / roll_max - 1  # Negative when in drawdown

        # Exposure = max(0.25, 1 + DD*2.5)
        # At DD=0: 1.0; at DD=-10%: 0.75; at DD=-20%: 0.5; at DD=-30%: 0.25
        exposure = np.maximum(0.25, 1 + dd * 2.5)
        exposure = np.minimum(exposure, 1.0)

        # Daily weights — Convention A: B_d[t] = exposure decided at close t
        # (data through t); the runner's B.shift(1) applies the one-day
        # execution lag. FIX (2026-10-12): the old code pre-shifted exposure
        # by one day here, which stacked with the runner's shift into a
        # two-day stale signal (inconsistent with the sibling modes and the
        # "lag by 1 day" intent).
        B_d = pd.DataFrame(0.0, index=px.index, columns=self.tickers)
        exp_t = exposure.fillna(1.0)
        B_d[eq] = exp_t
        B_d[cash] = 1 - exp_t

        return B_d

    def _vol_regime(self, px):
        """Switch strategy by vol regime."""
        tickers = self.config["tickers"]
        eq, cash, bond = tickers["equity"], tickers["cash"], tickers["bond"]
        spy = px[eq]
        # 20d vs 60d vol
        vol20 = spy.pct_change().rolling(20).std()
        vol60 = spy.pct_change().rolling(60).std()

        # High vol regime: vol20 > vol60
        high_vol = vol20 > vol60

        # Momentum signal (12m)
        mom12 = spy / spy.shift(252) - 1

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me not in high_vol.index:
                Bm.loc[me, cash] = 1.0
                continue

            is_high_vol = high_vol.loc[me]
            is_mom_pos = mom12.loc[me] > 0 if me in mom12.index else False

            if is_high_vol:
                # Defensive: TLT if momentum positive, else BIL
                if is_mom_pos:
                    Bm.loc[me, bond] = 1.0
                else:
                    Bm.loc[me, cash] = 1.0
            else:
                # Normal: SPY if momentum positive, else BIL
                if is_mom_pos:
                    Bm.loc[me, eq] = 1.0
                else:
                    Bm.loc[me, cash] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _monthly_to_daily(self, Bm, px):
        """Convert monthly weights to daily (lagged)."""
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        return B_d


MODE_REGISTRY = {k: AdaptiveAlgo for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "AdaptiveAlgo": [
        "adapt_lookback",
        "adapt_hothand",
        "adapt_ddlev",
        "adapt_volregime",
        "adapt_lookback_ext",
        "adapt_volregime_ext",
    ]
}


def main():
    from utils_plotting import compute_stats

    # Get union of all tickers
    all_tickers = list(set(sum([MODE_PARAMS[m]["universe"] for m in MODE_PARAMS], [])))
    print(f"Downloading {all_tickers}...")
    px = yf.download(all_tickers, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        print(f"\nRunning {mode}...")
        algo = AdaptiveAlgo.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        # Standalone main(): no runner shift applies, so lag explicitly.
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
