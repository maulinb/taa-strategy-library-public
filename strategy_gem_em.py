#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Gary Antonacci (framework); PortfolioDB practitioner variant (2014), "Dual Momentum Investing; PortfolioDB variant splits EM out"
  - URL: https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum
  - Status: verified replication
  - What we implemented: If SPY 12M <= BIL 12M -> 100% AGG; else 100% strongest of SPY/EFA/EEM by 12M return. Monthly.
  - Our deviations: None material. Absolute check is SPY-vs-BIL only (per card philosophy). Distinct from strategy_gem4.py gem_3way_equity (non-functional EM selection; VEA/VWO tickers; old HAA-style run).
  - Validation: Ours 8.33% CAGR / 0.48 Sharpe / -33.7% MaxDD daily (-22.2% monthly) (2008-07-14 to 2026-11-10; re-measured Nov 19, 2026 after the #222 double-lag fix; 7.36%/0.43 pre-fix on the same path) vs PortfolioDB 13.00% / 0.60 / -22.1% (31y). 1Y(Aug-2026): ours +36.1% vs pub +39.9% (leaderboard #1). YTD +22.7% vs +23.1% (near-exact).
  - EXTENDED MODE 2026-11-24 (defensive-extension audit §2, pushed to the
    honest pre-GFC limit per Maulin's Nov 24 12:54 amendment; NEW mode only,
    original gem_em unchanged): gem_em_ext uses proxies BIL→VFISX (only the
    absolute-momentum benchmark, never held, so nearly free), AGG→VBMFX
    (same Bloomberg Aggregate index; overlap cost dCAGR 0.00pp), and
    EEM→VEIEX (FTSE vs MSCI EM; overlap cost dCAGR -0.64pp, disclosed).
    Window → 2002-10-10 (binder EFA 2001-08-27 + 294 warmup rows).
    Runner-verified: 9.91%/0.64/−38.52% daily (−27.45% monthly). MaxDDs are
    reported on BOTH daily and monthly bases — do not compare across bases
    (attempt-37 figures are monthly-basis). NOTE: the first runner trial
    showed gem_em_ext starting 2008-07-14 — the module DATA_SOURCES still
    lists BIL, which bound the panel; fixed by setting PANEL_UNIVERSE on
    the class (per-mode panel scoping, same opt-in as GEMExact).

Created on Fri Oct  9 2026

@author: maulin

GEM + EMERGING MARKETS DUAL MOMENTUM — PortfolioDB batch
------------------------------------------------------------
A practitioner extension of Gary Antonacci's Global Equities Momentum
(GEM). Standard GEM competes US stocks against a blended international
index; this variant splits developed and emerging markets so EM can
win the full allocation on its own when it is the strongest-trending
equity market.

Rules (PortfolioDB Investment Philosophy + Technical Notes — FULLY
SPECIFIED):
  Signals evaluated monthly on the last trading day using 12-month
  trailing total returns.
  Absolute momentum check: if US stocks (SPY) have NOT outperformed
  Treasury bills (BIL) over the trailing 12 months, hold 100% US
  aggregate bonds (AGG) for the next month.
  Otherwise hold 100% of the single strongest-trending equity market —
  SPY, EFA (developed international) or EEM (emerging) — by 12-month
  total return.

CITATIONS:
  - Gary Antonacci, "Global Equities Momentum" / "Dual Momentum
    Investing" (2014) — the base framework.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum
    (card: 13.00% CAGR, Sharpe 0.60, max DD -22.10% over 31 years;
    trailing 1Y +39.9% — leaderboard #1 through Aug 2026; YTD 23.14%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - This is a DISTINCT implementation from the existing
    strategy_gem4.py `gem_3way_equity` mode: that mode's `equity_mode`
    parameter is non-functional (the Oct 8 attribution audit found all
    GEM modes produce byte-identical curves — EM is never selected),
    it uses VEA/VWO instead of EFA/EEM, and it uses the older HAA-style
    run(). This file implements the PortfolioDB rule faithfully in the
    current Algo style.

ALGORITHM INTUITION:
  Bets that recent winners keep winning (relative momentum picks the stronger market) and that uptrends persist (absolute momentum keeps you invested, downtrends move you to safety). It's two bets in one: cross-sectional (which market) and time-series (in or out).

WHEN IT WORKS:
  Sustained trending markets with clear leadership — e.g., US large-cap dominance 2013-2021, or clean bear markets like 2008 where the absolute filter exits early. Thrives when one asset class leads decisively for 6+ months. Validated: Ours 8.33% CAGR / 0.48 Sharpe / -33.7% MaxDD daily (-22.2% monthly) (2008-07-14 to 2026-11-10; re-measured Nov 19, 2026 after the #222 double-lag fix; 7.36%/0.43 pre-fix on the same path) vs PortfolioDB 13.00% / 0.60 / -22.1% (31y). 1Y(Aug-2026): ours +36.1% vs pub +39.9% (leaderboard #1). YT

WHEN IT DOESN'T:
  Choppy, rotation-heavy markets where leadership flips quarterly — the relative leg whipsaws between markets while the absolute leg lags. 2020 was the classic failure: long into the February crash on 12m momentum, then in cash for the rebound. Also suffers in grinding bears (2022) where the slow signal exits late.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. Absolute check is SPY-vs-BIL only (per card philosophy). Distinct from strategy_gem4.py gem_3way_equity (non-functional EM selection; VEA/VWO tickers; old HAA-style run). Replication status: verified. Key parameters from source: 100%, 100%.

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
"""

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "EEM", "EFA", "SPY", "VBMFX", "VEIEX", "VFISX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GEM + EM MODE REGISTRY
# ============================================================
GEMEM_MODE_REGISTRY = {
    "gem_em": {
        "label": "GEM + Emerging Markets Dual Momentum (SPY/EFA/EEM)",
        "tickers": {
            "us": "SPY",  # absolute-momentum gate reference
            "tbill": "BIL",  # absolute-momentum benchmark
            "defensive": "AGG",  # defensive parking when gate fails
        },
        "equities": ["SPY", "EFA", "EEM"],
        "lookback_months": 12,
        "citation": (
            "PortfolioDB GEM+EM: 12M absolute check SPY vs BIL -> AGG; "
            "else 100% strongest of SPY/EFA/EEM by 12M return; monthly"
        ),
    },
    # Defensive-extension mode (Nov 24, 2026; audit §2, pushed to the
    # honest pre-GFC limit per Maulin's Nov 24 12:54 amendment). NEW mode
    # only; the original gem_em is untouched. Proxy chain, all real funds,
    # all labeled: cash-benchmark BIL→VFISX (BIL is only the
    # absolute-momentum benchmark, never held, so nearly free); defensive
    # AGG→VBMFX (same Bloomberg Aggregate index; overlap cost vs AGG:
    # dCAGR 0.00pp); EM leg EEM→VEIEX (FTSE vs MSCI EM index; monthly-ret
    # corr 0.978, overlap cost vs EEM: dCAGR -0.64pp — disclosed, the
    # honest price of the pre-2003 EM vehicle). Window → 2002-10-10
    # (binder EFA 2001-08-27 + 294 warmup rows).
    "gem_em_ext": {
        "label": "GEM + Emerging Markets Dual Momentum (SPY/EFA/VEIEX) [extended: VEIEX/VFISX/VBMFX proxy]",
        "tickers": {
            "us": "SPY",  # absolute-momentum gate reference
            "tbill": "VFISX",  # absolute-momentum benchmark (was BIL)
            "defensive": "VBMFX",  # defensive parking when gate fails (was AGG)
        },
        "equities": ["SPY", "EFA", "VEIEX"],
        "lookback_months": 12,
        "citation": (
            "PortfolioDB GEM+EM extended: 12M absolute check SPY vs VFISX "
            "-> VBMFX; else 100% strongest of SPY/EFA/VEIEX by 12M return; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GEMEmergingMarkets": ["gem_em", "gem_em_ext"]}


# ============================================================
# GEM + EMERGING MARKETS DUAL MOMENTUM
# ============================================================
class GEMEmergingMarkets(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GEMEmergingMarkets":
        key = mode.lower()

        if key not in GEMEM_MODE_REGISTRY:
            raise ValueError(f"Unknown GEM+EM registry mode: {mode}")

        cfg = GEMEM_MODE_REGISTRY[key].copy()

        return GEMEmergingMarkets(
            equities=kwargs.pop("equities", cfg["equities"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        equities,
        lookback_months=12,
        mode="gem_em",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equities = list(equities)
        self.us = tickers["us"]
        self.tbill = tickers["tbill"]
        self.defensive = tickers["defensive"]
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.all_assets = self.equities + [self.tbill, self.defensive]
        self.investable = sorted(set(self.all_assets))
        # Runner restricts its panel to these columns (per-mode panel
        # scoping, same opt-in as GEMExact): without this, the module's
        # DATA_SOURCES (which still lists BIL for the original mode) would
        # bind the _ext mode's panel to BIL's 2007 inception and void the
        # extension (Nov 24, 2026: trial showed gem_em_ext starting
        # 2008-07-14 instead of its extended 2002-10-10 start before
        # this was set).
        self.PANEL_UNIVERSE = set(self.investable)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.lookback_months + 2
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        mom12 = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            mrow = mom12.loc[date, self.equities].dropna()
            us_mom = mom12.loc[date, self.us]
            tbill_mom = mom12.loc[date, self.tbill]

            if len(mrow) == len(self.equities) and pd.notna(us_mom) and pd.notna(tbill_mom) and us_mom > tbill_mom:
                best = mrow.sort_values(ascending=False).index[0]
                row[best] = 1.0
            else:
                row[self.defensive] = 1.0

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly GEM+EM weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # #222: B must be decision-date aligned (Convention A). The runner
        # applies the single execution lag via B.shift(1); the inner
        # .shift(1) that was here stacked a second day, executing every
        # monthly rebalance at T+2 instead of T+1 (#135 bug class).
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily GEM+EM weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["gem_em"]:
        cfg = GEMEM_MODE_REGISTRY[mode]
        t = cfg["tickers"]
        tickers = sorted(set(cfg["equities"] + [t["us"], t["tbill"], t["defensive"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = GEMEmergingMarkets.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
