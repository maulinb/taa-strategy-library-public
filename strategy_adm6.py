#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Steve Hanley / Engineered Portfolio (2018), "Accelerating Dual Momentum"
  - URL: —
  - Local PDF: docs/literature/priority/allocatesmartly-accelerating-dual-momentum.pdf
  - Status: verified replication
  - What we implemented: 1/3/6m momentum; SPY vs VINEX; both negative → VUSTX (classic) or 6m-momentum-selected bond fund (dynamic_bond mode).
  - Our deviations: Verified (Antonacci publicly criticized it as data-mined). dynamic_bond mode (2026-10-11, at user's request): defensive sleeve picks best 6m momentum among VFISX/SHY/IEF/VUSTX instead of fixed VUSTX — avoids long-bond drawdowns like 2022.
  - Validation: Ours 12.01%/0.7833/-33.11% (ADM, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file. dynamic_bond mode: 15.83%/1.17/-21.19% vs classic 16.43%/1.15/-33.13% (2003-02-04→2026-10-09, same window) — gives up 0.6pp CAGR for 12pp less drawdown.
  - _ext mode (Nov 25, 2026; low-drawdown audit §3): dynamic_bond_ext — same
    rules; SHY leg chain-linked from VFISX and IEF leg from VFITX, both at
    the ETFs' first valid date 2002-07-30 (SPLICE, same Treasury buckets).
    Measured overlap costs (audit §3.2): VFISX vs SHY +0.18pp/yr,
    VFITX vs IEF −0.30pp/yr (2002–2026). Earliest start 1997-05-30 (VINEX
    1996-11-04 binds at +6m); trial track starts 1997-06-02. Trial (Nov 25,
    2026): overlap window reproduces the original to the digit; full
    window 1997-06-02→2026-11-23, 16.24%/1.19/−30.94%/−21.22%
    (CAGR/Sharpe/MaxDD-d/MaxDD-m).

Accelerated Dual Momentum (ADM)
Faithful to your original logic:
- Monthly 1m + 3m + 6m momentum
- VINEX / VUSTX only (strict mode, no substitutions)
- strip_until_all_tickers_valid (like HAA)
- Daily expansion of monthly weights
- Minimal fixes only (no behavioral changes)

ALGORITHM INTUITION:
  Bets that recent winners keep winning (relative momentum picks the stronger market) and that uptrends persist (absolute momentum keeps you invested, downtrends move you to safety). It's two bets in one: cross-sectional (which market) and time-series (in or out).

WHEN IT WORKS:
  Sustained trending markets with clear leadership — e.g., US large-cap dominance 2013-2021, or clean bear markets like 2008 where the absolute filter exits early. Thrives when one asset class leads decisively for 6+ months.

WHEN IT DOESN'T:
  Choppy, rotation-heavy markets where leadership flips quarterly — the relative leg whipsaws between markets while the absolute leg lags. 2020 was the classic failure: long into the February crash on 12m momentum, then in cash for the rebound. Also suffers in grinding bears (2022) where the slow signal exits late.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Verified (Antonacci publicly criticized it as data-mined). Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Feb-Mar 2020: strategy-dependent, typically -10% to -20% vs SPY -33.7%
    Cause: V-shaped recovery (whipsaw)
    Mechanism: 12m momentum stayed positive into the February crash (pre-crash trend dominated), keeping the strategy long; the signal flipped negative near the March bottom, moving to cash exactly for the rebound. Classic fast-crash/slow-signal mismatch.
    Recovery: Typically 3-6 months behind buy-hold; missed the fastest rebound months.
    Lesson: Turn OFF or expect underperformance when a V-shaped recovery is underway after the signal has already flipped defensive. The 12m lookback cannot distinguish a crash from a buying opportunity.
    [observed in validation (adapmom_fixed -15.1% in 2020)]
  - Episode: 2022: approximately -18% to -25%, tracking equity drawdown late
    Cause: grinding bear
    Mechanism: Slow signal exits months into the bleed as 12m momentum gradually turns negative; no single crash event for the absolute filter to catch cleanly. Stays invested through the first 10-15% of the decline.
    Recovery: Re-enters late; recovery lags the bottom by 2-4 months.
    Lesson: In slow, grinding bears with no capitulation event, expect the strategy to participate in most of the drawdown. It protects against crashes, not bleeds.
    [observed in validation (2022 ≈ buy-hold for slow momentum)]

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
  CHANGE NOTE (2026-11-16, pandas 3 migration): resample offset aliases
  updated for pandas 3.0.6 — "M" -> "ME" (monthly prices, 2 sites) and
  'Y' -> 'YE' (annual-returns helper, 2 sites). Semantics-preserving
  (month-end / year-end .last()); strategy logic and results unchanged.
  Also in _select_defensive_bond: pandas 3 idxmax(axis=1) raises on
  all-NaN rows (pandas 2 returned NaN), so the idxmax is now computed
  only on rows with a valid 6m momentum; all-NaN rows stay NaN and the
  caller falls back to the safe asset exactly as under pandas 2.
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IEF", "SHY", "SPY", "VFISX", "VFITX", "VINEX", "VUSTX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ── Mode registry: alternate defensive-sleeve configurations ──────────────
MODE_REGISTRY = {
    "classic": {
        "us_equity": "SPY",
        "international": "VINEX",
        "safe_asset": "VUSTX",
        "dynamic_bond": False,
        "label": "Classic (VUSTX defensive)",
    },
    "dynamic_bond": {
        "us_equity": "SPY",
        "international": "VINEX",
        "safe_asset": "VUSTX",  # fallback if dynamic selection unavailable
        "dynamic_bond": True,
        "bond_universe": ["VFISX", "SHY", "IEF", "VUSTX"],
        "label": "Dynamic bond sleeve (6m momentum picks VFISX/SHY/IEF/VUSTX)",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AcceleratedDualMomentum": ["classic", "dynamic_bond", "dynamic_bond_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# dynamic_bond_ext: same rules; the SHY/IEF bond legs are chain-linked from
# VFISX/VFITX at 2002-07-30 (SPLICE, same Treasury buckets). Overlap window
# reproduces the original to the digit. Earliest honest start 1997-05-30.
_ADM_EXT = dict(MODE_REGISTRY["dynamic_bond"])
_ADM_EXT["label"] = (
    "Dynamic bond sleeve (6m momentum picks VFISX/SHY/IEF/VUSTX) [extended: SHY<-VFISX, IEF<-VFITX splice]"
)
_ADM_EXT["_ext_splice"] = {"SHY": "VFISX", "IEF": "VFITX"}
MODE_REGISTRY["dynamic_bond_ext"] = _ADM_EXT
del _ADM_EXT


class AcceleratedDualMomentum(Algo):
    PRICE_TYPE = "absolute"

    def __init__(
        self,
        tickers=None,
        us_equity="SPY",
        international="VINEX",
        safe_asset="VUSTX",
        dynamic_bond=False,
        bond_universe=None,
        **kwargs,
    ):
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        # Popped before super().__init__ so it never lands in self.kwargs.
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        # ADM uses monthly momentum, so require at least 6 months of history
        super().__init__(min_history_months=6, **kwargs)

        self.us_equity = us_equity
        self.international = international
        self.safe_asset = safe_asset
        self.dynamic_bond = dynamic_bond
        self.bond_universe = bond_universe or ["VFISX", "SHY", "IEF", "VUSTX"]

        if tickers is None:
            tickers = [us_equity, international, safe_asset] + (self.bond_universe if dynamic_bond else [])

        self.tickers = list(dict.fromkeys(tickers))

        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the SHY/IEF
        legs from VFISX/VFITX, then restrict to the mode's tickers and trim
        to the common valid period (run() blanket-strips, so the panel must
        be column-scoped or the module trim re-binds the mode). Originals
        keep the runner's exact panel: rows trimmed on the mode's tickers
        list, all columns kept (no column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.tickers)
        return scope_like_runner(panel, self.tickers, column_scope=False)

    @classmethod
    def from_registry(cls, mode="classic", **kwargs):
        """Instantiate from MODE_REGISTRY (used by run_all_strategies.py)."""
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown ADM mode {mode}; choose from {list(MODE_REGISTRY)}")
        cfg = {k: v for k, v in MODE_REGISTRY[mode].items() if k != "label"}
        cfg.update(kwargs)
        return cls(**cfg)

    def _select_defensive_bond(self, prices_m: pd.DataFrame) -> pd.Series:
        """Pick the best 6m-momentum bond fund each month (dynamic sleeve)."""
        avail = [t for t in self.bond_universe if t in prices_m.columns]
        if not avail:
            return pd.Series(self.safe_asset, index=prices_m.index)
        mom6 = prices_m[avail].pct_change(6)
        # pandas 3: idxmax(axis=1) raises on all-NaN rows (warmup months)
        # instead of returning NaN as pandas 2 did. Compute only on rows
        # with at least one valid momentum; leave NaN elsewhere (the
        # caller falls back to the safe asset on NaN, as before).
        best = pd.Series(np.nan, index=prices_m.index, dtype=object)
        valid = mom6.notna().any(axis=1)
        best.loc[valid] = mom6.loc[valid].idxmax(axis=1)
        return best

    # ----------------------------------------------------------------------
    # MOMENTUM SCORE: 1m + 3m + 6m (monthly)
    # ----------------------------------------------------------------------
    def _compute_momentum(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        mom = r1 + r3 + r6
        return mom

    # ----------------------------------------------------------------------
    # MONTHLY ENGINE (true ADM logic)
    # ----------------------------------------------------------------------
    def run_monthly(self, S: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        # Clean data like HAA
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        if S_clean.empty:
            print("ADM Error: No valid data after cleaning.")
            return AlgoResult(pd.DataFrame(), pd.DataFrame(), initial_wealth)

        # Convert to month-end prices
        prices_m = S_clean[S_clean.notna().any(axis=1)].resample("ME").last()

        # Ensure required tickers exist (strict mode)
        for t in [self.us_equity, self.international, self.safe_asset]:
            if t not in prices_m.columns:
                print(f"ADM Error: Required ticker {t} missing from data. Strict mode abort.")
                return AlgoResult(pd.DataFrame(), pd.DataFrame(), initial_wealth)

        # Compute momentum
        mom = self._compute_momentum(prices_m)

        # Extract series
        m_us = mom[self.us_equity]
        m_int = mom[self.international]

        # Decision rules
        both_negative = (m_us < 0) & (m_int < 0)
        choose_us = (m_us >= m_int) & ~both_negative
        choose_int = (m_int > m_us) & ~both_negative

        # Build monthly weights
        universe = [self.us_equity, self.international, self.safe_asset]
        if self.dynamic_bond:
            universe = universe + [t for t in self.bond_universe if t not in universe]
        B_m = pd.DataFrame(0.0, index=prices_m.index, columns=universe)

        B_m.loc[choose_us, self.us_equity] = 1.0
        B_m.loc[choose_int, self.international] = 1.0
        if self.dynamic_bond:
            best_bond = self._select_defensive_bond(prices_m)
            for dt in prices_m.index[both_negative]:
                b = best_bond.loc[dt]
                if pd.notna(b):
                    B_m.loc[dt, b] = 1.0
                else:
                    B_m.loc[dt, self.safe_asset] = 1.0
        else:
            B_m.loc[both_negative, self.safe_asset] = 1.0

        # Compute monthly returns
        X_m = prices_m.pct_change().add(1.0).fillna(1.0)

        res = AlgoResult(X_m, B_m, initial_wealth)
        res.mode = "ADM_monthly"
        res.start_date = first_valid
        return res

    # ----------------------------------------------------------------------
    # DAILY ENGINE (HAA-style expansion of monthly weights)
    # ----------------------------------------------------------------------
    def run_daily_direct(self, S: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        # Clean data
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        if S_clean.empty:
            print("ADM Error: No valid data after cleaning.")
            return AlgoResult(pd.DataFrame(), pd.DataFrame(), initial_wealth)

        # Ensure required tickers exist (strict mode)
        for t in [self.us_equity, self.international, self.safe_asset]:
            if t not in S_clean.columns:
                print(f"ADM Error: Required ticker {t} missing from data. Strict mode abort.")
                return AlgoResult(pd.DataFrame(), pd.DataFrame(), initial_wealth)

        # Monthly prices + monthly weights
        prices_m = S_clean[S_clean.notna().any(axis=1)].resample("ME").last()
        mom = self._compute_momentum(prices_m)

        m_us = mom[self.us_equity]
        m_int = mom[self.international]

        both_negative = (m_us < 0) & (m_int < 0)
        choose_us = (m_us >= m_int) & ~both_negative
        choose_int = (m_int > m_us) & ~both_negative

        universe = [self.us_equity, self.international, self.safe_asset]
        if self.dynamic_bond:
            universe = universe + [t for t in self.bond_universe if t not in universe]
        B_m = pd.DataFrame(0.0, index=prices_m.index, columns=universe)

        B_m.loc[choose_us, self.us_equity] = 1.0
        B_m.loc[choose_int, self.international] = 1.0
        if self.dynamic_bond:
            best_bond = self._select_defensive_bond(prices_m)
            for dt in prices_m.index[both_negative]:
                b = best_bond.loc[dt]
                if pd.notna(b):
                    B_m.loc[dt, b] = 1.0
                else:
                    B_m.loc[dt, self.safe_asset] = 1.0
        else:
            B_m.loc[both_negative, self.safe_asset] = 1.0

        # Expand monthly weights to daily
        B_d = B_m.reindex(S_clean.index, method="ffill")

        # Daily returns
        X_d = S_clean / S_clean.shift(1)
        X_d = X_d.fillna(1.0)

        res = AlgoResult(X_d, B_d, initial_wealth)
        res.mode = "ADM_daily"
        res.start_date = first_valid
        return res

    # ----------------------------------------------------------------------
    # Unified run() method (like HAA)
    # ----------------------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res

    def get_start_date(self):
        return self._start_date


def calculate_drawdown(s):
    peak = s.cummax()
    return (s - peak) / peak


def main():
    tickers = ["SPY", "VINEX", "VUSTX"]
    start_date = "1999-01-01"  # Desired evaluation start
    end_date = "2004-12-31"

    # Large buffer for safe momentum calculation
    buffer_years = 3
    buffer_start = (pd.to_datetime(start_date) - pd.Timedelta(days=365 * buffer_years + 100)).strftime('%Y-%m-%d')

    print("Downloading data...")
    print(f"Fetch period (with buffer): {buffer_start} → {end_date}")
    data = yf.download(tickers, start=buffer_start, end=end_date, auto_adjust=True, progress=True)
    prices = data['Close']

    if prices.empty:
        print("No price data downloaded at all.")
        return

    print("\nAvailable data range after download:", prices.index.min().date(), "→", prices.index.max().date())
    print("Tickers with data:", prices.columns[prices.notna().any()].tolist())

    # Removed n1/n2/n3 per your instruction
    adm = AcceleratedDualMomentum()

    print("\nRunning strategy on full history (warm-up period)...")
    result = adm.run(prices)

    # Slice only the period we care about
    display_start = pd.to_datetime(start_date)
    equity = result.equity[result.equity.index >= display_start]

    if equity.empty or len(equity) < 2:
        print(f"\nERROR: No valid equity data after {start_date}")
        print("Most likely cause: insufficient data for VINEX in this period.")
        return

    # Early exit if no meaningful momentum signals
    reporting_weights = result.B[result.B.index >= display_start]
    ever_in_equity = (reporting_weights["SPY"] > 0.01) | (reporting_weights["VINEX"] > 0.01)

    if not ever_in_equity.any():
        print("\n" + "=" * 70)
        print("EXITING EARLY: No meaningful momentum signals detected")
        print("Strategy remained 100% in VUSTX throughout the entire reporting period")
        print("Suggestion: Try starting from 2004-01-01 or later")
        print("=" * 70)
        return

    # Normalize
    equity = equity / equity.iloc[0] * result.initial_wealth

    # Benchmarks (buy & hold normalized to same start)
    bh = prices.loc[equity.index] / prices.loc[equity.index[0]]

    # Drawdowns
    strategy_dd = calculate_drawdown(equity)
    bh_dd = bh.apply(calculate_drawdown)

    # Annual returns
    equity_annual = equity.resample('YE').last().pct_change().dropna()
    bh_annual = bh.resample('YE').last().pct_change().dropna()

    years = equity_annual.index.year
    adm_ann = equity_annual.values
    spy_ann = bh_annual['SPY'].values
    vinex_ann = bh_annual.get('VINEX', pd.Series(np.nan, index=years)).values
    vustx_ann = bh_annual['VUSTX'].values

    # ──────────────────────────────────────────────────────────────────────────────
    #                           Improved Multi-Panel Plot
    # ──────────────────────────────────────────────────────────────────────────────
    fig = plt.figure(figsize=(14, 13))
    gs = fig.add_gridspec(3, 1, height_ratios=[3.5, 1.6, 2])

    # 1. Cumulative Return (log scale)
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity, color='#1f77b4', lw=2.5, label='ADM Strategy')
    ax1.plot(bh['SPY'], color='#2ca02c', ls='--', lw=1.6, label='100% SPY')
    ax1.plot(bh.get('VINEX', pd.Series()), color='#ff7f0e', ls='--', lw=1.6, label='100% VINEX')
    ax1.plot(bh['VUSTX'], color='#d62728', ls='--', lw=1.6, label='100% VUSTX')

    ax1.set_title('Cumulative Return — ADM Strategy vs Buy & Hold Benchmarks', fontsize=14, pad=12)
    ax1.set_ylabel('Growth of $1 (log scale)', fontsize=11)
    ax1.set_yscale('log')
    ax1.grid(True, alpha=0.3, linestyle='--')
    ax1.legend(loc='upper left', framealpha=0.92, ncol=2)
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, p: f'{x:.1f}x'))

    # 2. Drawdown Comparison
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.plot(strategy_dd * 100, color='#1f77b4', lw=1.8, label='ADM Strategy')
    ax2.plot(bh_dd['SPY'] * 100, color='#2ca02c', ls='--', lw=1.3, label='SPY')
    ax2.plot(bh_dd.get('VINEX', pd.Series()) * 100, color='#ff7f0e', ls='--', lw=1.3, label='VINEX')
    ax2.plot(bh_dd['VUSTX'] * 100, color='#d62728', ls='--', lw=1.3, label='VUSTX')

    ax2.set_title('Drawdown from Peak (%)', fontsize=12)
    ax2.set_ylabel('Drawdown %', fontsize=11)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.grid(True, alpha=0.3, linestyle='--')
    ax2.legend(loc='lower left', ncol=2, framealpha=0.92)

    # 3. Annual Returns Bar Chart
    ax3 = fig.add_subplot(gs[2])

    bar_width = 0.2
    x = np.arange(len(years))

    ax3.bar(x - 1.5 * bar_width, adm_ann * 100, bar_width, label='ADM Strategy', color='#1f77b4', alpha=0.9)
    ax3.bar(x - 0.5 * bar_width, spy_ann * 100, bar_width, label='SPY', color='#2ca02c', alpha=0.75)
    ax3.bar(x + 0.5 * bar_width, vinex_ann * 100, bar_width, label='VINEX', color='#ff7f0e', alpha=0.75)
    ax3.bar(x + 1.5 * bar_width, vustx_ann * 100, bar_width, label='VUSTX', color='#d62728', alpha=0.75)

    ax3.set_title('Annual Returns by Calendar Year (%)', fontsize=12)
    ax3.set_xlabel('Year', fontsize=11)
    ax3.set_ylabel('Return %', fontsize=11)
    ax3.set_xticks(x)
    ax3.set_xticklabels(years, rotation=45, ha='right')
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax3.axhline(0, color='gray', lw=0.8, alpha=0.6)
    ax3.grid(axis='y', alpha=0.25, linestyle='--')
    ax3.legend(loc='upper center', ncol=4, bbox_to_anchor=(0.5, -0.22), framealpha=0.92)

    plt.tight_layout()
    plt.subplots_adjust(bottom=0.14)
    plt.show()

    # ── Text summary ────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"Performance evaluation starts from: {equity.index[0].date()}")
    print(f"(Warm-up period used: {prices.index.min().date()} – {equity.index[0].date() - pd.Timedelta(days=1)})")
    print("=" * 60)
    print(f"Final Value: ${equity.iloc[-1]:,.2f}")
    print(f"Max Drawdown: {strategy_dd.min():.2%}")
    print(f"Reporting Period: {equity.index[0].date()} → {equity.index[-1].date()}")


if __name__ == "__main__":
    main()
