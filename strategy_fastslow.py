#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Eddie Cheng, Nazar Kostyuchyk, Wai Lee, Pai Liu & Chenfei Ma
    (Allspring Global Investments, Multi-Asset Solutions), "Trending Fast
    and Slow", The Journal of Portfolio Management, Vol. 48, pp. 103-116
    (Feb 2022 issue; JPM 2021 online), DOI: 10.3905/jpm.2021.1.312.
  - URL: https://jpm.pmresearch.com (paywalled); working PDF verified via
    https://mdickens.me/materials/org/Trending%20Fast%20and%20Slow.pdf,
    Oct 2026.
  - Status: verified rules (signal definitions, regime rule, threshold);
    LABELED RECONSTRUCTION for the classifier (rule-based threshold proxy
    instead of the paper's fitted decision tree — documented below).
  - What we implemented: TSM per the paper's Eq. (1): at month-end t, if the
    trailing N-month return r_{t-N,t} >= 0 go long one unit for the next
    month, else short one unit; N=1 (fast), N=12 (slow). Regime: 21-day
    realized vol of SPY annualized at month-end; > 17% -> fast, else slow.
    Modes: regime-switched, fast-only, slow-only ablations.
  - Our deviations: rule-based 17% threshold instead of the paper's
    max-depth-3 decision tree trained on disagreement periods (the tree's
    effective output on the paper's sample reduces to the 1-month S&P 500
    vol > 17% split — Alpha Architect's summary of the paper); SPY ETF
    instead of the S&P 500 index; long/short one unit exactly as the paper
    (no vol scaling, no cash leg).
  - OOS caveat: the paper's Jan 2006-Dec 2020 window is out-of-sample
    for the fast/slow momentum signals, but the 17% vol threshold itself
    is the paper's IN-SAMPLE-fitted decision-tree output (a max-depth-3
    tree trained on disagreement periods). Our "OOS" replication on the
    paper's window therefore INHERITS the in-sample-fitted threshold —
    the threshold choice is not out-of-sample, so the OOS claim is
    weaker than it reads.
  - CORRECTION vs task spec: the concept-level spec for this build said
    "high-vol regime -> slow momentum, low-vol -> fast". The paper finds
    the OPPOSITE: fast outperforms in HIGH-vol regimes (reacts to turning
    points), slow outperforms in LOW-vol regimes (captures persistent
    trends). We implement the paper's mapping. Do not invert it.
  - Validation: paper OOS Jan 2006-Dec 2020 (20 global equity indices):
    volatility-threshold model beat fast-only, slow-only, and the static
    50/50 mix with less tail risk. Measured SPY-only (this build, yfinance
    daily, Convention A t+1, true last-trading-day monthly signals, Oct
    2026 smoke test):
    fastslow 4.80% / 0.25 / -39.22% (2000-02-29 -> 2026-10-13);
    fast_only -1.09% / -0.06 / -52.84%; slow_only 7.97% / 0.42 / -41.48%.
    On the paper's own OOS window (2006-01-31 -> 2020-12-31, SPY only):
    fastslow 5.40% / 0.27 / -29.63% BEATS fast_only 1.59% / 0.08 / -36.28%
    and slow_only 5.30% / 0.26 / -41.48% on CAGR, Sharpe, AND MaxDD — the
    headline claim replicates on the paper's window. Over the full
    2000-2026 SPY window slow_only wins on CAGR/Sharpe (the 2000-05 and
    2021-26 stretches strongly favor slow); the switch's value shows up
    as tail-risk reduction (-39.2% vs -41.5% MaxDD, and -29.6% vs -41.5%
    on the paper's window).

strategy_fastslow.py

Trending Fast and Slow — monthly EOM signals, daily buy-and-hold between
rebalances. Weights recorded at the signal date; the runner applies them
t+1 (Convention A — no pre-shift inside).

ALGORITHM INTUITION:
  Time-series momentum faces a speed trade-off: the fast (1-month) signal
  reacts to turning points but whipsaws on noise; the slow (12-month) signal
  rides persistent trends but turns too late at reversals. Cheng et al. show
  the relative winner is regime-dependent and predictable from market
  volatility: in calm markets trends persist so the slow signal wins; in
  turbulent markets direction changes fast so the fast signal wins (its
  market-timing alpha dominates). A simple vol-threshold switch harvests
  whichever speed fits the current regime instead of paying both signals'
  failure modes.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: markets with clean volatility regimes — long calm stretches
    (slow compounds) punctuated by sharp turbulence where fast adapts
    (e.g., 2008: fast flips short early; 2020: fast catches the rebound
    while slow stays short).
  - Doesn't: borderline-vol regimes where the 17% threshold flickers
    month to month (alternating fast/slow whipsaws); prolonged
    moderate-vol chop where neither speed has an edge and the threshold
    adds turnover without payoff.

PAPER-UNIQUE ITEMS:
  - The 17% threshold is the paper's decision-tree output (1-month S&P 500
    vol, max-depth-3 tree trained only on periods when fast and slow
    disagreed). We use the threshold directly as a rule-based proxy —
    a labeled reconstruction of the classifier, not a refit.
  - Long/short one unit (w = +/-1) with no position scaling is the paper's
    exact position rule; the paper attributes the fast/slow performance
    gap mainly to market-timing alpha, not vol differences.
  - Robustness claim (20 global equity indices) is the paper's; our build
    covers only SPY.

DRAWDOWN ANATOMY:
  - Episode: Feb-Mar 2020: fastslow +9.64% (-17.45% maxDD in-window)
    vs slow_only -33.72% (2020-02-19 -> 2020-03-23). At the Feb month-end,
    21d vol printed 24.3% (> 17%), so the switch was in FAST regime for
    March; the fast signal flipped short quickly and caught the crash leg,
    while slow rode it down on the 12m trend.
    Cause: fast crash (whipsaw for slow signals)
    Mechanism: vol regime classification worked as designed — high realized
    vol selected the reactive signal exactly when turning-point risk was
    highest.
    Lesson: this is the regime switch earning its keep; expect the mirror
    image (switch adds whipsaw) when vol hovers near the threshold.
    [observed in validation (fastslow, Oct 2026 smoke test)]
  - Episode: 2022 grinding bear: fastslow -32.57% (-36.16% maxDD
    in-window), identical to fast_only — vol stayed above 17% nearly all
    year, so the switch sat in fast regime and the 1m signal whipsawed
    through the choppy decline, while slow_only lost only -10.71%.
    Cause: grinding bear with persistently elevated vol
    Mechanism: the threshold kept selecting fast in a market with no clean
    turning points — fast's Type I error (reacting to noise).
    Lesson: the switch is only as good as the vol regime's informativeness;
    elevated vol without direction is fast momentum's worst environment.
    [observed in validation (fastslow, Oct 2026 smoke test)]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT updated by this build —
    per task instruction; add a row when the map is next edited)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run `python3 strategy_fastslow.py` (downloads via
    yfinance, prints per-mode CAGR/Sharpe/MaxDD)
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
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

try:
    from utils_plotting import plot_standard_dashboard
except ImportError:  # pragma: no cover
    plot_standard_dashboard = None


# =============================================================================
# Mode registry
# =============================================================================

# Paper's regime threshold: 1-month S&P 500 realized vol (annualized).
VOL_THRESHOLD = 0.17
VOL_WINDOW_DAYS = 21

FAST_SLOW_MODE_REGISTRY = {
    "fastslow": {
        "tickers": {"market": "SPY"},
        "label": "Trending Fast and Slow (vol-regime switched)",
        "mode": "regime",
        "vol_threshold": VOL_THRESHOLD,
    },
    "fast_only": {
        "tickers": {"market": "SPY"},
        "label": "Fast TSM only (1-month signal)",
        "mode": "fast",
        "vol_threshold": VOL_THRESHOLD,
    },
    "slow_only": {
        "tickers": {"market": "SPY"},
        "label": "Slow TSM only (12-month signal)",
        "mode": "slow",
        "vol_threshold": VOL_THRESHOLD,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FastSlow": ["fastslow", "fast_only", "slow_only"]}

UNIVERSE = ["SPY"]


class FastSlow(Algo):
    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        if mode not in FAST_SLOW_MODE_REGISTRY:
            raise ValueError(f"Unknown FastSlow mode: {mode}")
        cfg = FAST_SLOW_MODE_REGISTRY[mode].copy()
        return cls(config=cfg, **cfg, **kwargs)

    def __init__(self, config=None, **kwargs):
        # 12m slow formation needs 13 monthly closes.
        super().__init__(min_history_months=13)
        self.config = config if config is not None else {}
        tickers = self.config.get("tickers", {})
        self.universe = [tickers.get("market", "SPY")]
        self.mkt = self.universe[0]
        self.switch_mode = kwargs.get("mode", "regime")
        self.vol_threshold = float(kwargs.get("vol_threshold", VOL_THRESHOLD))
        self.label = kwargs.get("label", "FastSlow")

    def init_weights(self):
        """Required by Algo base class (unused — run() is overridden)."""
        return None

    def run(self, S: pd.DataFrame) -> AlgoResult:
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid_start = S.dropna(how="any").index.min()
        if pd.isna(valid_start):
            raise ValueError("No overlapping history for all required tickers")
        S = S.loc[valid_start:]

        # True last trading day of each calendar month (every month gets a
        # signal — NOT the calendar-month-end ∩ trading-day intersection,
        # which silently skips ~30% of months when month-end falls on a
        # weekend/holiday).
        monthly_dates = pd.DatetimeIndex(month_end(S.index.to_series(), "max").values)
        M = S.loc[monthly_dates][self.mkt]

        # Paper's signals: r_{t-N,t} >= 0 -> +1 else -1, N = 1 (fast), 12 (slow)
        fast_sig = np.sign(M / M.shift(1) - 1.0)
        slow_sig = np.sign(M / M.shift(12) - 1.0)

        # Regime classifier: 21d realized vol of the market, annualized.
        daily_ret = S[self.mkt].pct_change()
        vol_ann = daily_ret.rolling(VOL_WINDOW_DAYS).std() * np.sqrt(252)
        vol_at_eom = vol_ann.reindex(monthly_dates).ffill()
        use_fast = vol_at_eom > self.vol_threshold  # paper's mapping: high vol -> fast

        B_monthly = pd.DataFrame(0.0, index=monthly_dates, columns=self.universe)
        for t in monthly_dates:
            if self.switch_mode == "fast":
                w = fast_sig.loc[t]
            elif self.switch_mode == "slow":
                w = slow_sig.loc[t]
            else:  # regime-switched
                w = fast_sig.loc[t] if use_fast.loc[t] else slow_sig.loc[t]
            if pd.isna(w) or w == 0:
                continue  # not enough history / flat -> stay uninvested
            B_monthly.loc[t, self.mkt] = float(w)

        # Daily: buy-and-hold between month-end rebalances (forward-fill).
        X_daily = S.pct_change().add(1.0).fillna(1.0)
        B_daily = B_monthly.reindex(S.index).ffill().fillna(0.0)
        return AlgoResult(X_daily, B_daily)


# =============================================================================
# Smoke test / validation
# =============================================================================

from taa_common.metrics import compute_perf_summary


def main():
    import yfinance as yf

    print(f"Downloading data for {len(UNIVERSE)} tickers...")
    prices = yf.download(sorted(UNIVERSE), start="2000-01-01", auto_adjust=True, progress=False)["Close"].ffill()
    benchmark = prices["SPY"]

    for mode in FAST_SLOW_MODE_REGISTRY:
        print(f"\n{'=' * 60}")
        print(f"Running {mode}: {FAST_SLOW_MODE_REGISTRY[mode]['label']}")
        print(f"{'=' * 60}")
        strat = FastSlow.from_registry(mode)
        res = strat.run(prices)
        daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        # Trim the pre-signal uninvested tail so the window starts at the
        # first active allocation (flat zero-weight days would dilute CAGR).
        active = res.B.abs().sum(axis=1)
        first_active = active[active > 1e-9].index.min()
        if pd.notna(first_active):
            daily_rets = daily_rets.loc[first_active:]
        equity = (1 + daily_rets).cumprod()
        cagr, max_dd, vol, sharpe = compute_perf_summary(equity, daily_rets)
        print(f"Period:       {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(f"CAGR:         {cagr:8.2%}")
        print(f"Max Drawdown: {max_dd:8.2%}")
        print(f"Sharpe:       {sharpe:8.2f}")
        if plot_standard_dashboard is not None:
            bench = benchmark.reindex(equity.index).ffill()
            bench = bench / bench.iloc[0]
            plot_standard_dashboard(equity, bench, daily_rets, res.B, strat.label)


if __name__ == "__main__":
    main()
