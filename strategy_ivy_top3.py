#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Mebane T. Faber & Eric W. Richardson, The Ivy Portfolio
    (Wiley, 2009) — the published GTAA (Global Tactical Asset Allocation)
    rule from the book.
  - URL: —
  - Status: verified replication (rule set as published in the book)
  - What we implemented: five assets (US stocks SPY, foreign stocks EFA,
    bonds AGG, REITs VNQ, commodities DBC); at each month-end rank by
    composite momentum (average of trailing 3/6/12m total returns); hold
    the top 3 equal-weight; any holding with negative composite momentum
    goes to T-bills (BIL) instead of that asset. Monthly rebalance.
  - Our deviations: ETF proxies per library convention (Faber 2009 used
    VTI/VEU/BND/VNQ/DBC index series; SPY/EFA/AGG are the tradable
    equivalents); no per-asset 10m SMA gate — the book's GTAA does not
    use one (that gate belongs to the "QTAA" variant). T-bills modeled by
    BIL (live since 2007), which binds the backtest start.
  - EXTENDED MODE 2026-11-24 (defensive-extension audit §2, pushed to the
    honest pre-GFC limit per Maulin's Nov 24 12:54 amendment; NEW mode only,
    original ivy_top3_base unchanged): ivy_top3_base_ext swaps the bills
    leg BIL→VFISX and the commodity leg DBC→PCRIX (PIMCO CommodityRealReturn,
    2002; different commodity index + TIPS collateral — monthly-ret corr
    0.907 vs DBC, overlap cost dCAGR -0.65pp, disclosed). CAVEAT: BIL is
    HELD here (failed-gate slots park in bills), so VFISX changes what
    defensive means — VFISX is 1–5y Treasuries (~2y duration) vs BIL 1–3mo
    bills; 2022: VFISX −4.7% vs BIL +1.4%; VFISX worst drawdown −6.87% vs
    BIL −0.78%. Window → 2005-09-30 (binder VNQ 2004-09-29 + 13 month-end
    closes). Runner-verified: 7.54%/0.67/−19.56% daily (−17.71% monthly).
    MaxDDs are reported on BOTH daily and monthly bases — do not compare
    across bases (attempt-37 figures are monthly-basis). NOTE: the first
    runner trial showed ivy_top3_base_ext starting 2008-05-30 — the module
    DATA_SOURCES still lists BIL, which bound the panel; fixed by setting
    PANEL_UNIVERSE on the class (per-mode panel scoping, same opt-in as
    GEMExact).
  - Validation: measured in main() on first clean run; figures to be
    recorded here (see WHERE TO FIND RESULTS).

Ivy Portfolio — Faithful Top-3 GTAA (Faber & Richardson 2009)
=============================================================
The published GTAA rule from The Ivy Portfolio: rank five broad asset
classes by composite momentum, hold the top 3, and park any top-3 pick
with negative composite momentum in T-bills.

Rules (per the book):
  At each month-end t, for each of the five assets:
    R3(t)   = P(t)/P(t-3) - 1
    R6(t)   = P(t)/P(t-6) - 1
    R12(t)  = P(t)/P(t-12) - 1
    COMP(t) = (R3 + R6 + R12) / 3
  Rank the five by COMP(t); take the top 3.
  Each top-3 slot: if COMP(t) > 0, hold the asset for the next month;
  if COMP(t) <= 0, that slot goes to T-bills (BIL).
  Equal weight 1/3 per slot. Rebalance monthly.

NOTE: strategy_ivy.py in this repo implements a TOP-1 rotation with an
extra 10m-SMA eligibility gate (documented there as a deviation from the
published spec). This file is the faithful published top-3 spec and must
not be confused with — or merged into — strategy_ivy.py, which is left
untouched.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N
  captures persistent leadership while diversifying across imperfectly
  correlated winners. Cross-sectional comparison is inherently
  whipsaw-resistant — you're always holding something, just rotating
  which. The T-bill gate is the crash brake: when a leader's composite
  turns negative, that slot exits to cash instead of riding the drawdown.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities
  in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without
  binary in/out timing risk. Lower drawdowns than single-asset timing
  because the 3-sleeve basket diversifies; the bill gate cuts the worst
  of correlated slides.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (late 2008, Mar
  2020) — ranking can't help when all candidates are negative; relies on
  the bill gate, which triggers with a lag (composite uses a 12m leg).
  Also underperforms concentrated bets in strong single-asset trends
  (2013-2019 US equity melt-up: always one-third in laggards).

PAPER-UNIQUE ITEMS:
  - Composite momentum = average of 3m, 6m, 12m total returns (book spec;
    the 3m/6m legs make it more responsive than pure 12m momentum).
  - Top-3 of 5, equal weight (1/3 per slot) — NOT top-1, NOT a trend
    filter; slots with negative composite go to T-bills.
  - Defensive leg is T-bills (BIL), not aggregate bonds.
  - Replication status: verified (rule set as published).
  Key parameters from source: top-3, 3/6/12m composite.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: correlation breakdown
    Cause: all five asset classes fell together.
    Mechanism: ranking is powerless when every candidate is negative;
    the bill gate fired only as composites turned negative near the
    bottom, so the strategy participated in most of the drawdown.
    Recovery: rotation resumes once dispersion returns; typically
    recovers with the market.
    Lesson: in correlated panics this behaves like its bill gate, not
    like a diversified portfolio. Check the absolute-momentum leg, not
    the ranking, for protection.
    [inferred from strategy type; observed Mar 2020 across rotation
    strategies]
  - Episode: 2022: bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification).
    Mechanism: the bond sleeve — normally a top-3 anchor — fell
    alongside equities; rotation among losers; the bill gate eventually
    moved slots to cash but late.
    Recovery: dependent on regime normalization.
    Lesson: in a rate-driven bear, expect the strategy to participate in
    most of the drawdown; its defensive sleeve is duration, not cash.
    [inferred from strategy type; observed 2022]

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
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "DBC", "EFA", "PCRIX", "SPY", "VFISX", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "ivy_top3_base": {
        "tickers": {
            "us_stocks": "SPY",  # US stocks (book: VTI)
            "foreign": "EFA",  # foreign developed stocks (book: VEU)
            "bonds": "AGG",  # US aggregate bonds (book: BND)
            "reits": "VNQ",  # US REITs
            "commodities": "DBC",  # commodities
            "bills": "BIL",  # T-bills: failed-gate destination
        },
        "top_n": 3,
        "label": "Ivy Portfolio GTAA — faithful top-3 (Faber & Richardson 2009)",
    },
    # Defensive-extension mode (Nov 24, 2026; audit §2, pushed to the
    # honest pre-GFC limit per Maulin's Nov 24 12:54 amendment). NEW mode
    # only; the original ivy_top3_base is untouched. Proxy chain, all real
    # funds, all labeled: bills BIL→VFISX (see CAVEAT below) and
    # commodities DBC→PCRIX (PIMCO CommodityRealReturn, 2002; different
    # commodity index + TIPS collateral vs DBC — monthly-ret corr 0.907,
    # overlap cost vs DBC: dCAGR -0.65pp, disclosed). Window → 2005-09-30
    # (binder: VNQ 2004-09-29 + 13 month-end closes). Further extension
    # would need a pre-2004 REIT proxy for VNQ — not attempted.
    "ivy_top3_base_ext": {
        "tickers": {
            "us_stocks": "SPY",  # US stocks (book: VTI)
            "foreign": "EFA",  # foreign developed stocks (book: VEU)
            "bonds": "AGG",  # US aggregate bonds (book: BND)
            "reits": "VNQ",  # US REITs
            "commodities": "PCRIX",  # commodities proxy (was DBC)
            "bills": "VFISX",  # T-bills proxy: failed-gate destination (was BIL)
        },
        "top_n": 3,
        "label": "Ivy Portfolio GTAA — faithful top-3 (Faber & Richardson 2009) [extended: PCRIX/VFISX proxy]",
    },
}


class IvyTop3(Algo):
    """Faithful Faber & Richardson (2009) Ivy GTAA: top-3 by 3/6/12m composite."""

    PRICE_TYPE = "absolute"

    ASSET_ROLES = ("us_stocks", "foreign", "bonds", "reits", "commodities")

    def __init__(self, mode="ivy_top3_base", config=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.assets = [tickers[r] for r in self.ASSET_ROLES]
        self.bills = tickers["bills"]
        self.top_n = int(self.config.get("top_n", 3))
        self.investable = sorted(set(self.assets) | {self.bills})
        self.tickers = list(self.investable)
        self.all_assets = list(self.investable)
        # Runner restricts its panel to these columns (per-mode panel
        # scoping, same opt-in as GEMExact): without this, the module's
        # DATA_SOURCES (which still lists BIL for the original mode) would
        # bind the _ext mode's panel to BIL's 2007 inception and void the
        # extension (Nov 24, 2026: trial showed ivy_top3_base_ext starting
        # 2008-05-30 instead of its extended 2005-09-30 start before this
        # was set).
        self.PANEL_UNIVERSE = set(self.investable)

    @classmethod
    def from_registry(cls, mode="ivy_top3_base", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown IvyTop3 mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_close(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        # Trading-days-only: drop any weekend rows on the tickers we use,
        # then take the last trading close of each month.
        px = prices_daily[self.investable].copy()
        px = px[px.index.dayofweek < 5]
        return month_end(px, "last").ffill().sort_index()

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
        px_m = self._monthly_close(prices_daily)
        # Composite momentum on the 5 book assets ONLY — BIL must not be
        # ranked (it would displace the 3rd-place asset when it lands top-3).
        px_a = px_m[self.assets]
        r3 = px_a.pct_change(3)
        r6 = px_a.pct_change(6)
        r12 = px_a.pct_change(12)
        comp = (r3 + r6 + r12) / 3.0

        # First month where every asset has a full 12m composite (needs
        # 13 closes). BIL only needs to exist as a price series — its own
        # history is irrelevant to the gate (gate is COMP <= 0, not vs
        # bills), so require it valid too for a clean common frame.
        need = 13
        ok = px_m[self.assets].notna().all(axis=1).cumsum() >= need
        ok = ok & px_m[self.bills].notna()
        if not ok.any():
            raise ValueError("Insufficient history for 12m composite.")
        start_month = px_m.index[ok][0]

        slot = 1.0 / self.top_n
        B = pd.DataFrame(0.0, index=px_m.loc[start_month:].index, columns=self.investable)
        for date in B.index:
            crow = comp.loc[date].dropna()
            top = crow.nlargest(self.top_n).index
            row = pd.Series(0.0, index=self.investable)
            for asset in top:
                if asset not in self.assets:
                    continue
                if crow[asset] > 0:
                    row[asset] += slot
                else:
                    row[self.bills] += slot
            # Ties / missing months: if fewer than top_n rows filled,
            # park the remainder in bills (documented fallback).
            filled = row.sum()
            if filled < 1.0 - 1e-12:
                row[self.bills] += 1.0 - filled
            B.loc[date] = row
        return B, start_month

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights, start_month = self._compute_monthly_weights(prices_daily)
        px = prices_daily[self.investable].loc[prices_daily.index >= start_month.replace(day=1)].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("IvyTop3 weights do not sum to 1.0")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: IvyTop3 for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IvyTop3": ["ivy_top3_base", "ivy_top3_base_ext"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        cfg = MODE_PARAMS[mode]
        tickers = sorted(set(cfg["tickers"].values()))
        print(f"\n>>> Running: {mode}")
        print("Downloading tickers...")
        px = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()

        algo = IvyTop3.from_registry(mode)
        res = algo.run(px)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1).abs() > 1e-12).idxmax()
        equity = equity.loc[first : res.B.index[-1]]
        stats = compute_stats(equity)
        print(
            f"  {equity.index[0].date()} -> {equity.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%} / Sharpe {stats['Sharpe']:.2f} / "
            f"MaxDD {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
