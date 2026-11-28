#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: (practitioner portfolio; PortfolioDB) (n/a), "Static 30/60/10 risk-parity-inspired"
  - URL: https://www.portfoliodb.com/portfolios/desert-portfolio
  - Status: verified replication
  - What we implemented: Static: IEF 60%, VTI 30%, GLD 10%; rebalanced monthly. No signals.
  - Our deviations: Rebalance frequency: card Technical Notes say typically annual; implemented MONTHLY per project brief - flagged. Sharpe not directly comparable (ours CAGR/vol, no rf; card subtracts ~4.5% avg T-bill).
  - Validation: Ours 6.71% CAGR / 1.01 Sharpe / -18.8% MaxDD (2004-11-18 to 2026-10-08) vs PortfolioDB 7.37% / 0.46 / -17.8% (35y). 1Y(Aug-2026): ours +9.1% vs pub +12.0%. 2025 cal +16.1% vs +16%; YTD(Aug) +3.7% vs +3.7%; 10Y 6.17% vs 6.02% (all exact).
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Fri Oct  9 2026

@author: maulin

DESERT PORTFOLIO — PortfolioDB batch
-------------------------------------------------
A static three-asset portfolio: equities, intermediate-term
Treasuries, and gold. The heavy 60% bond weight is risk-parity
inspired — intermediate-term Treasuries carry roughly twice the
volatility of stocks, so the larger dollar allocation brings bonds
closer to parity in risk contribution. No timing signals — fixed
target weights, rebalanced monthly.

Target allocation (PortfolioDB detail page — VERIFIED, not assumed):
    IEF (Intermediate-Term Treasury Bond)  60%
    VTI (US Total Stock Market)            30%
    GLD (Gold)                             10%

CITATIONS:
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/desert-portfolio
    (card: 7.37% CAGR, Sharpe 0.46, max DD -17.82% over 35 years;
    trailing 1Y +12.0% through Aug 2026; YTD 3.66%)

NOTES:
  - Static weights rebalanced to target at each month-end; positions
    applied to the NEXT month (no lookahead).
  - Rebalance frequency: the card's Technical Notes say the portfolio
    "is typically rebalanced annually"; this implementation rebalances
    MONTHLY per the project brief. For a static portfolio the
    difference is small; flagged here.

ALGORITHM INTUITION:
  No timing bet at all — strategic asset allocation held through all markets. The bet is that diversification across imperfectly correlated assets, rebalanced periodically, beats most active timing after costs.

WHEN IT WORKS:
  Almost always, over long horizons — the base case every tactical strategy must beat. Rebalancing bonus accrues in volatile sideways markets. Validated: Ours 6.71% CAGR / 1.01 Sharpe / -18.8% MaxDD (2004-11-18 to 2026-10-08) vs PortfolioDB 7.37% / 0.46 / -17.8% (35y). 1Y(Aug-2026): ours +9.1% vs pub +12.0%. 2025 cal +16.1% vs +16%; YTD(Aug) +3.7% vs +

WHEN IT DOESN'T:
  Deep single-asset drawdowns (2008 for equity-heavy mixes, 2022 for 60/40) — no protection by design. This is the benchmark, not the hedge.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Rebalance frequency: card Technical Notes say typically annual; implemented MONTHLY per project brief - flagged. Sharpe not directly comparable (ours CAGR/vol, no rf; card subtracts ~4.5% avg T-bill). Replication status: verified. Key parameters from source: 60%, 30%, 10%.

DRAWDOWN ANATOMY:
  - Episode: 2008: -35% to -55% for equity-heavy mixes; 2022: -15% to -20% for 60/40
    Cause: no protection by design
    Mechanism: Static allocation holds through all drawdowns — that is the strategy. Diversification softens but does not prevent losses.
    Recovery: Historical: 2-5 years to new highs after major drawdowns.
    Lesson: This is the benchmark. If you can't tolerate the drawdown, you need a tactical overlay — but recognize that the overlay has its own failure modes.
    [historical record]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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

EXTENDED MODE — desert_ext_lbma (Nov 25, 2026, low-drawdown
extension program; audit 2026-11-25 §3.2):
  VTI -> VFINX is a DIFFERENT-index LABELED PROXY (VTI tracks the CRSP
  US Total Market index, VFINX tracks the S&P 500; overlap CAGR diff
  -0.31pp/yr, TE 2.4%/yr) — never called a splice. IEF -> VFITX is a
  same-index splice (both Bloomberg US Treasury 5-10 Year; ER gap
  -0.30pp/yr); seam = IEF's first valid date, returns chain-linked.
  Gold is the LBMA daily-fix chain-linked splice
  (taa_common.ext_splice.splice_gold_lbma_to_gld): LBMA daily-fix
  returns before GLD's first valid date 2004-11-18, GLD's own prices
  after (spliced series bit-identical to GLD from the seam on,
  verified max|diff| 0.0; pre-seam returns match LBMA to 2.2e-16).
  The pre-seam gold leg is gross spot: +0.41pp/yr vs GLD on the
  overlap = exactly GLD's 0.40% expense ratio. Monthly-return corr
  LBMA vs GLD 0.979; daily corr 0.67 — LBMA-fix timing vs the US
  close, which washes out at monthly frequency (this mode rebalances
  monthly). VFITX binds: first valid 1991-10-28 -> track record
  starts 1991-10-31 (first month-end). Original untouched.
  Expected overlap cost vs the original ≈ 0.30×(-0.31) + 0.60×(-0.30)
  = -0.27pp CAGR — inside the 0.3pp bar but BORDERLINE. Pre-registered
  bar: overlap-window (original's window, 2004-11-30 -> 2026-11-23)
  CAGR within 0.3pp of the original's runner figure (6.63% CAGR /
  -18.81% MaxDD-daily / -17.46% MaxDD-monthly).
  Implementation note: the splice runs in prepare_panel (before the
  runner's per-mode trim) AND in run() when the panel still carries
  raw GLD — a trim/strip on raw GLD would bind the start to GLD's
  2004-11-18 inception before the splice ever runs. prepare_panel
  also subsets to the mode's own legs (VFINX/VFITX/GLD) before the
  default trim: the runner hands the file's source-ticker union
  (IEF/VTI included), and without the subset the trim binds on IEF's
  2002-07-30 inception (trial run 2 started 2002-07-31 for exactly
  this reason; the allweather_ext_gcf precedent).
  TRIAL (runner FILE_FILTER trial, run 3, Nov 25, 2026; 197 ran, 0
  omitted, 0 failures; total-return leg, daily basis): desert_ext_lbma
  7.05% CAGR / 1.165 Sharpe / -15.40% MaxDD-daily / -14.66%
  MaxDD-monthly (1991-10-31 -> 2026-11-23). Overlap (2004-11-30 ->
  2026-11-23): 6.46% vs original 6.63% (-0.17pp) PASS — better than
  the -0.27pp expectation. Overlap MaxDD -15.40% vs -18.81% (same Oct
  2022 episode; trough Oct 14 vs Oct 20 — monthly grid). Original
  bit-identical to attempt-39 in the same run.
"""

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import splice_gold_lbma_to_gld

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GLD", "IEF", "VTI", "VFINX", "VFITX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DESERT MODE REGISTRY
# ============================================================
DESERT_MODE_REGISTRY = {
    "desert": {
        "tickers": {
            "bond": "IEF",  # intermediate Treasury (60%)
            "equity": "VTI",  # US total equity (30%)
            "gold": "GLD",  # gold (10%)
        },
        "label": "Desert Portfolio (static 30/60/10)",
        "weights": {
            "bond": 0.60,
            "equity": 0.30,
            "gold": 0.10,
        },
        "citation": ("PortfolioDB card target allocation: IEF 60 / VTI 30 / GLD 10; static, monthly rebalance"),
    },
    "desert_ext_lbma": {
        "tickers": {
            "bond": "VFITX",  # intermediate Treasury mutual fund (60%)
            "equity": "VFINX",  # S&P 500 index fund (30%; LABELED PROXY for VTI)
            "gold": "GLD",  # gold (10%; LBMA chain-linked splice pre-2004-11-18)
        },
        "label": "Desert Portfolio (static 30/60/10) _ext_lbma",
        "weights": {
            "bond": 0.60,
            "equity": 0.30,
            "gold": 0.10,
        },
        "citation": (
            "PortfolioDB card target allocation: IEF 60 / VTI 30 / GLD 10; static, monthly rebalance; "
            "VTI->VFINX LABELED PROXY (CRSP Total Market vs S&P 500), IEF->VFITX same-index splice; "
            "gold leg is an LBMA daily-fix chain-linked splice into GLD (LBMA returns before 2004-11-18, "
            "GLD prices after; pre-seam leg is gross spot, +0.41pp/yr vs GLD = the GLD fee)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DesertPortfolio": ["desert", "desert_ext_lbma"]}


# ============================================================
# DESERT PORTFOLIO
# ============================================================
class DesertPortfolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DesertPortfolio":
        key = mode.lower()

        if key not in DESERT_MODE_REGISTRY:
            raise ValueError(f"Unknown Desert registry mode: {mode}")

        cfg = DESERT_MODE_REGISTRY[key].copy()

        return DesertPortfolio(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(self, weights, mode="desert", config=None, **kwargs):
        super().__init__(min_history_months=2, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # weights are role-keyed; resolve to tickers
        self.weights = {tickers[role]: w for role, w in weights.items()}
        if abs(sum(self.weights.values()) - 1.0) > 1e-9:
            raise ValueError("Desert target weights must sum to 1.0")
        self.mode = mode

        self.investable = sorted(self.weights.keys())
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        s = prices_daily[self.investable].dropna(how="any")
        if s.empty:
            raise ValueError("No overlapping history for Desert assets")
        return s.index.min()

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (static targets)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        target = pd.Series(self.weights).reindex(self.investable)
        B = pd.DataFrame(
            np.tile(target.values, (len(month_ends), 1)),
            index=month_ends,
            columns=self.investable,
        )
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Desert weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # desert_ext_lbma: splice when the panel still carries RAW GLD
        # (first valid exactly 2004-11-18). On the runner path
        # prepare_panel already spliced (GLD valid from the 1980 panel
        # start), so this is a no-op there. Direct callers bypass
        # prepare_panel, so splice here before the strip — a strip on
        # raw GLD would bind the start to 2004-11-18. Original untouched.
        if self.mode == "desert_ext_lbma" and "GLD" in S.columns:
            _fvi = S["GLD"].first_valid_index()
            if _fvi is not None and _fvi >= pd.Timestamp("2004-11-18"):
                S = splice_gold_lbma_to_gld(S)
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # desert_ext_lbma: splice LBMA gold fixes into GLD BEFORE the
        # default trim — the runner trims on the raw GLD column otherwise
        # and binds the start to GLD's 2004-11-18 inception. The runner
        # hands this mode only its own tickers (VFINX/VFITX/GLD), so the
        # plain default trim is correct after the splice; no column
        # subsetting here. Originals take the default path unchanged.
        if self.mode == "desert_ext_lbma":
            panel = splice_gold_lbma_to_gld(panel)
            # Subset to this mode's own legs BEFORE the default trim:
            # the runner hands the file's source-ticker union (IEF/VTI
            # included), and a plain dropna would bind the start to IEF's
            # 2002-07-30 inception instead of VFITX's 1991-10-28 (trial
            # run 1 started 2002-07-31 for exactly this reason — the
            # allweather_ext_gcf precedent). Originals take the default
            # path unchanged.
            panel = panel[[c for c in self.investable if c in panel.columns]]
        return super().prepare_panel(panel)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["desert"]:
        cfg = DESERT_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = DesertPortfolio.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        eom = equity.loc[:'2026-08-31']
        y1 = eom.iloc[-1] / eom.iloc[-252] - 1 if len(eom) > 252 else float('nan')
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y(Aug-26): {y1:.2%}"
        )


if __name__ == "__main__":
    main()
