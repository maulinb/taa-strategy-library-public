#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meb Faber (2007/2009), "The Ivy Portfolio (book)"
  - URL: —
  - Status: verified replication
  - What we implemented: Per-asset 10m SMA; rotation among trend-eligible assets.
  - Our deviations: Code = top-1 rotation; Faber's published GTAA = top-3 of 5 equal-weight.
    Defensive cash = synthetic T-bill total-return series from FRED DTB3
    (Nov 2026 cash-leg fix; was flat 0%-return CASH — cash months now
    earn the 3-month T-bill rate, as in Faber's backtests; BIL the fund
    starts 2007 and would truncate the 1994 start, so the DTB3 series
    is used instead).
  - Validation: Ours 6.62%/0.3643/-38.74% (Ivy rotation, 2008-06-02→2026-10-08,
    Nov-20-2026 panel, runner trial) vs SPY B&H 11.85%/0.60/−50.7%,
    SPY-200D 9.79%/0.78/−24.4% (same window, as previously recorded);
    no paper figure on file. Full window (1994-01-31→2026-11-20):
    ivy 8.16%/0.4646/-38.74%. ivy_sleeves FIRST HONEST measurement
    (after the Nov-20 wiring fix below): 4.98%/0.6918/-11.26% on the
    validation window, 6.93%/1.0361/-11.26% full window — lower return
    than top-1 but far shallower drawdown, as Faber's sleeves design
    intends. NOTE: the previously recorded 6.15%/0.3555/-34.44% was
    never reproduced on the Nov-10 or Nov-20 panels (pre-existing data
    vintage drift, not a code change); the pre-fix ivy_sleeves figures
    identical to ivy (8.16%) were the wiring bug, superseded — see
    CHANGE NOTE (2026-11-20).
  - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
    only, originals unchanged): ivy_sleeves_ext — same-index fund splice
    SPY→VFINX (both S&P 500). Seam: VFINX first valid 1980-01-02; _ext
    window starts 1992-11-02 (VFITX 1991-10-28 + 13 monthly rows;
    runner-verified — 1992-10-31 was a Saturday).
    Measured overlap cost (total-return legs, 1993-01-29→2026-11-23):
    VFINX vs SPY 0.00pp/yr CAGR, daily-return corr 0.985. Cash leg is
    already the synthetic DTB3 T-bill series — no cash work. Runner-
    verified window/figures (paper map): Runner-verified (FILE_FILTER trial
    run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted): ivy_sleeves_ext
    1992-11-02→2026-11-23, 7.10%/1.08/MaxDD-d −11.29% (MaxDD-m −7.97%),
    monthly leg. Overlap vs ivy_sleeves (1994-01-31→2026-11-23) −0.01pp
    CAGR — PASS (reproduces to the digit at 2dp). Note the original starts
    1994-01-31 (SPY Jan 1993 + 13 monthly rows) while the _ext starts
    1992-11-02 on VFINX — the extension buys 15 months.

Ivy Portfolio – Rotation with Faber 10-month SMA filter
Algo-compatible version with .run(...) returning AlgoResult.

Combines:
- Meb Faber's Ivy Portfolio trend filter:
    * 10-month SMA on monthly closes.
    * Asset is "in trend" if Price > SMA_10.
- PortfolioDB-style Ivy Rotation:
    * At each month-end, compute 3-, 6-, 12-month total returns.
    * For each asset, take the average of these three returns.
    * Invest 100% in the asset with the highest average return.

Final combined rules:
---------------------
At each month-end t:

1. For each asset in the Ivy universe:
   - Compute monthly closes.
   - Compute 10-month SMA of monthly closes.
   - Mark asset as ELIGIBLE if Price(t) > SMA_10(t).

2. Compute:
   - R3(t)  = P(t) / P(t-3)  - 1
   - R6(t)  = P(t) / P(t-6)  - 1
   - R12(t) = P(t) / P(t-12) - 1
   - AvgRet(t) = (R3 + R6 + R12) / 3

3. Among ELIGIBLE assets, pick the one with the highest AvgRet.
   - If at least one eligible asset exists:
       * Invest 100% in that asset for the NEXT month.
   - If no eligible assets:
       * Invest 100% in T-bills (TBILL synthetic total-return series
         from FRED DTB3 — Nov 2026 cash-leg fix; was flat 0% CASH).

4. Hold until next month-end; repeat.

Execution:
- Weights set at month-end close t are applied from the next trading day onward.
- Daily prices drive the equity curve. The cash leg is a synthetic
  T-bill total-return series from FRED DTB3 (same PIT-fixed construction
  as strategy_shu_jump.py); BIL (the fund) starts 2007 and would
  truncate the 1994 start.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Code = top-1 rotation; Faber's published GTAA = top-3 of 5 equal-weight. Defensive cash = synthetic T-bill total-return series from FRED DTB3 (Nov 2026 cash-leg fix; previously flat 0%-return CASH — cash months earned 0% here vs ~T-bill yield in Faber's backtests, documented Oct 12 2026 and fixed Nov 2026). The ivy_sleeves mode implements Faber's ORIGINAL 5x20% sleeves (20% per asset above its 10M SMA, ineligible sleeves to T-bills) — live since the Nov 20 2026 wiring fix; before that the sleeves engine branch was dead code and the mode misreported top-1 figures. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]
  - Episode (observed, current panel): top-1 MaxDD trough 2009-07-08,
    -38.74% from the 2008-07-03 peak (GFC). The ranking kept rotating
    into the least-bad asset while every class fell; the SMA cash
    filter triggered late and only after the worst months.
  - Episode (observed, ivy_sleeves): worst drawdown -11.26%, trough
    2011-08-08 (US debt-ceiling selloff; next troughs 2010-05-25
    -9.51% flash-crash/Greek crisis, 2023-03-15 -8.97% SVB banking
    stress). Sleeves exit each asset individually, so the 2011
    drawdown — not 2008 or 2020 — is the worst: no single-asset
    concentration, and the 30% mean T-bill weight cushions the fall.
    Lesson: sleeves trade return (6.93% vs 8.16% top-1) for a much
    shallower drawdown (-11.26% vs -38.74%).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
    (fixed Oct 2026: previously listed data/carry_divyields.csv, which is
    unrelated to this strategy)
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
  CHANGE NOTE (2026-11-16, pandas 3 migration): resample offset alias
  updated for pandas 3.0.6 — "M" -> "ME" (monthly prices, 1 site).
  Semantics-preserving (month-end .last()); strategy logic and results
  unchanged.
  CHANGE NOTE (2026-11-20, cash-leg fix): cash leg is now a synthetic
  T-bill total-return series from FRED DTB3 (was flat 0%-return CASH).
  Cash months now earn the 3-month T-bill rate, as in Faber's backtests.
  Signals unchanged (ranking uses the 5-asset universe only); only cash
  days' returns move. Full-window runner trial (1994-01-31→2026-11-20):
  8.16%/0.4647/-38.77% -> 8.19%/0.4663/-38.74%. Start date unchanged.
  CHANGE NOTE (2026-11-20, ivy_sleeves wiring fix + refresh): the
  registry "mode": "sleeves" was never forwarded to the engine, so
  ivy_sleeves ran top-1 and duplicated ivy's figures. from_registry
  now passes mode=cfg.get("mode", "top1") and __init__ forwards it to
  IvyRotationFaberCore. Runner trials on the Nov-20 panel (3 runs,
  0 omitted; --strategy strategy_ivy), full window 1994-01-31→2026-11-20:
  ivy unchanged 8.16%/0.4646/-38.74% (bit-identical before/after, top-1
  path untouched); ivy_sleeves 8.16%/0.4646/-38.74% (mislabeled top-1)
  -> 6.93%/1.0361/-11.26% (true sleeves; sleeve weights verified
  exactly {0.0, 0.2}, mean T-bill weight 30.0%). Validation window
  2008-06-02→2026-10-08: ivy 6.62%/0.3643/-38.74% (reproduces PR #242),
  ivy_sleeves 4.98%/0.6918/-11.26%. The previously recorded
  6.15%/0.3555/-34.44% is superseded as unreproduced vintage drift.
  Note: ivy reads 8.16% (not PR #242's 8.19%) on this panel because
  the Nov 11-19 sessions were down for the holdings (runner equity
  13.64→13.23 over Nov 10→19); no code change to the top-1 path.
  strategy_ivy_top3.py and strategy_ivytiming.py checked clean (both
  forward mode in from_registry; live trial 0 omitted, tests pass).
"""

import os
from functools import lru_cache

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["FRESX", "SPY", "VFITX", "VFINX", "^FTSE", "^SPGSCI"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv", "taa_prices.csv"],
}

IVY_UNIVERSE = [
    "SPY",  # US total stock market
    "^FTSE",  # Foreign stocks
    "FRESX",  # US REITs
    "^SPGSCI",  # Commodities
    "VFITX",  # Intermediate Treasuries
]

# Cash leg (Nov 2026 fix): TBILL is a synthetic T-bill total-return
# series built from FRED DTB3 (see _synthetic_tbill_prices below — same
# PIT-fixed construction as strategy_shu_jump.py /
# strategy_carlsonvanguard.py). It earns the 3-month Treasury rate.
# BIL (the fund) starts 2007-05-30 and would truncate this strategy's
# 1994 start, so the synthetic series preserves the full window.
# Previously this was a flat price = 1.0 ("CASH", 0% return).
CASH_SYMBOL = "TBILL"
BENCHMARK = "SPY"


# ============================================================
# IVY MODE REGISTRY
# ============================================================
IVY_MODE_REGISTRY = {
    "ivy": {
        "label": "Ivy Portfolio Rotation + Faber SMA filter",
        "universe": IVY_UNIVERSE,
        "tickers": {"cash": "TBILL"},
        "citation": (
            "Mebane Faber (2007), 'A Quantitative Approach to Tactical Asset "
            "Allocation'; Ivy Portfolio 5-asset rotation with 10-month SMA filter."
        ),
    },
    "ivy_sleeves": {
        "label": "Ivy Portfolio 5x20% Sleeves (Faber's original)",
        "universe": IVY_UNIVERSE,
        "tickers": {"cash": "TBILL"},
        "mode": "sleeves",
        "citation": (
            "Mebane Faber, 'The Ivy Portfolio' (book); 5 equal 20% positions, "
            "each with 10-month SMA timing, T-bill cash for defensive sleeves."
        ),
    },
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Same-index fund splice: SPY→VFINX (both track the S&P
# 500; mutual fund vs ETF). Seam: VFINX first valid 1980-01-02; the _ext
# window starts 1992-11-02 (next binder VFITX 1991-10-28 + 13 monthly
# rows for the 10M SMA / 12m returns; runner-verified). Measured overlap cost
# (total-return legs, 1993-01-29→2026-11-23): VFINX vs SPY 0.00pp/yr
# CAGR (ER 0.14% vs 0.09%), daily-return corr 0.985. Cash leg is already
# the synthetic DTB3 T-bill series — no cash work needed. Original modes
# untouched. No PANEL_UNIVERSE needed: self.universe already declares
# the mode's tickers (column scope via _mode_panel_universe).
IVY_MODE_REGISTRY["ivy_sleeves_ext"] = {
    "label": "Ivy Portfolio 5x20% Sleeves (Faber's original) [extended: SPY→VFINX splice]",
    "universe": ["VFINX" if t == "SPY" else t for t in IVY_UNIVERSE],
    "tickers": {"cash": "TBILL"},
    "mode": "sleeves",
    "citation": (
        "Mebane Faber, 'The Ivy Portfolio' (book); 5 equal 20% positions, "
        "each with 10-month SMA timing, T-bill cash for defensive sleeves."
    ),
}

MODE_REGISTRY = IVY_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IvyRotationFaberAlgo": ["ivy", "ivy_sleeves", "ivy_sleeves_ext"]}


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
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py (which matches
    strategy_carlsonvanguard.py): monthly simple return = (DTB3
    annualized %) / 12, spread evenly (geometric) across the month's
    trading days, accruing at the rate observed at the end of month m-1
    — the rate actually known when month m begins. Validated Nov 2026:
    1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10 (gap ≈ BIL's
    expense ratio; the synthetic series carries no fund fee).
    """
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


class IvyRotationFaberCore:
    """
    Core Ivy Rotation + Faber SMA engine (no Algo coupling).

    Two modes:
    - "top1": Top-1 rotation among SMA-eligible assets (original code)
    - "sleeves": Faber's Ivy Portfolio - 5 equal 20% sleeves, each asset
      held at 20% if above its 10-month SMA, else that sleeve goes to cash
    """

    def __init__(self, universe=None, cash_symbol: str = CASH_SYMBOL, mode: str = "top1"):
        self.universe = list(universe) if universe is not None else IVY_UNIVERSE.copy()
        self.cash_symbol = cash_symbol
        self.mode = mode

    def compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """
        Compute monthly weights according to combined Faber + rotation rules.

        Returns
        -------
        weights_m : DataFrame
            Index = month-end dates, columns = universe + [cash_symbol].
        """
        px = prices_daily[self.universe].copy().ffill().dropna(how="all")
        px = px.sort_index()

        px_m = px[px.notna().any(axis=1)].resample("ME").last().dropna(how="all")
        assets = self.universe + [self.cash_symbol]
        weights_m = pd.DataFrame(0.0, index=px_m.index, columns=assets)

        sma_10 = px_m.rolling(window=10, min_periods=10).mean()

        if len(px_m) < 13:
            return weights_m

        for i in range(12, len(px_m)):
            date = px_m.index[i]

            idx_3 = i - 3
            idx_6 = i - 6
            idx_12 = i - 12
            if idx_3 < 0 or idx_6 < 0 or idx_12 < 0:
                continue

            p_t = px_m.iloc[i]
            p_3 = px_m.iloc[idx_3]
            p_6 = px_m.iloc[idx_6]
            p_12 = px_m.iloc[idx_12]

            r3 = p_t / p_3 - 1.0
            r6 = p_t / p_6 - 1.0
            r12 = p_t / p_12 - 1.0

            r3 = r3.reindex(self.universe)
            r6 = r6.reindex(self.universe)
            r12 = r12.reindex(self.universe)

            avg_ret = (r3 + r6 + r12) / 3.0

            sma_row = sma_10.iloc[i].reindex(self.universe)
            price_row = p_t.reindex(self.universe)
            eligible = (price_row > sma_row) & price_row.notna() & sma_row.notna()
            eligible_assets = [a for a in self.universe if eligible.get(a, False)]

            w = pd.Series(0.0, index=assets)
            if self.mode == "sleeves":
                # Faber's Ivy Portfolio: 5 equal 20% sleeves
                # Each asset above its 10M SMA gets 20%; otherwise cash
                sleeve_w = 1.0 / len(self.universe)
                for a in self.universe:
                    if eligible.get(a, False):
                        w[a] = sleeve_w
                    else:
                        w[self.cash_symbol] += sleeve_w
            elif len(eligible_assets) == 0:
                w[self.cash_symbol] = 1.0
            else:
                avg_ret_eligible = avg_ret[eligible_assets].dropna()
                if avg_ret_eligible.empty:
                    w[self.cash_symbol] = 1.0
                else:
                    best_asset = avg_ret_eligible.idxmax()
                    w[best_asset] = 1.0

            weights_m.loc[date] = w

        return weights_m

    def backtest(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0):
        """
        Backtest the strategy on daily prices.

        Returns
        -------
        weights_d : DataFrame  (daily portfolio weights)
        equity    : Series     (daily equity curve)
        port_rets : Series     (daily portfolio returns)
        """
        # Keep the full frame (universe + TBILL cash leg): the monthly
        # weights use the universe only, but the return math below needs
        # the cash column too. (Nov 2026 fix: the old code re-selected
        # the universe here, silently dropping the cash series.)
        px = prices_daily.copy().ffill().dropna(how="all")
        px = px.sort_index()

        if self.cash_symbol not in px.columns:
            # Never silently fall back to a flat 0%-return series: the
            # cash leg must earn the 3-month T-bill rate (Nov 2026 fix).
            # The Algo wrapper always supplies the synthetic series.
            raise ValueError(f"Ivy backtest needs {self.cash_symbol} prices (synthetic T-bill series)")

        weights_m = self.compute_monthly_weights(px)

        w_d = weights_m.reindex(px.index, method="ffill").fillna(0.0)
        w_d = w_d.shift(1).fillna(0.0)

        rets = px.pct_change().fillna(0.0)
        port_rets = (w_d * rets).sum(axis=1)

        equity = (1.0 + port_rets).cumprod() * initial_wealth

        return w_d, equity, port_rets


class IvyRotationFaberAlgo(Algo):
    """
    Algo wrapper for Ivy Rotation + Faber 10-month SMA filter.
    Produces AlgoResult compatible with your framework.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IvyRotationFaberAlgo":
        key = mode.lower()
        if key not in IVY_MODE_REGISTRY:
            raise ValueError(f"Unknown Ivy registry mode: {mode}")
        cfg = IVY_MODE_REGISTRY[key].copy()
        # Nov 2026 sleeves-wiring fix: forward the registry's "mode"
        # ("sleeves" for ivy_sleeves, default "top1" for ivy) to the
        # engine. Previously this was never passed, so both modes ran
        # top-1 and reported identical figures.
        return IvyRotationFaberAlgo(
            universe=kwargs.pop("universe", cfg.get("universe")),
            mode=kwargs.pop("mode", cfg.get("mode", "top1")),
            config=cfg,
            **kwargs,
        )

    def __init__(self, universe=None, mode=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        # Resolve the engine mode: explicit arg wins, else the registry
        # config's "mode" (from_registry passes it), else top-1.
        cfg = kwargs.get("config") or {}
        if mode is None:
            mode = cfg.get("mode", "top1")
        self.mode = mode
        self.universe = list(universe) if universe is not None else IVY_UNIVERSE.copy()
        self.cash_symbol = CASH_SYMBOL
        self.engine = IvyRotationFaberCore(universe=self.universe, cash_symbol=self.cash_symbol, mode=self.mode)
        self.label = "Ivy Rotation + Faber SMA"

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        """
        Run the strategy on daily prices and return an AlgoResult.
        """
        # Ensure daily prices for universe
        px = prices_daily[self.universe].copy().ffill().dropna(how="all")
        px = px.sort_index()

        # Cash leg (Nov 2026 fix): synthetic T-bill total-return series
        # from FRED DTB3 — earns the 3-month Treasury rate. BIL (the fund)
        # starts 2007 and would truncate the 1994 start, so the synthetic
        # series is used instead (same construction as shu_jump).
        # Previously: flat price = 1.0, cash months earned 0%.
        px[self.cash_symbol] = _synthetic_tbill_prices(px.index, _load_dtb3())

        # Compute monthly → daily weights
        weights_d, equity, _ = self.engine.backtest(px, initial_wealth=initial_wealth)
        # The engine's weights_d is "held during day t" (it pre-shifts for its
        # internal port_rets). Repo Convention A needs B[t] = weights decided
        # at close t; shift back one day so the runner's B.shift(1) reproduces
        # the engine's timing exactly. Fixed Oct 2026.
        weights_d = weights_d.shift(-1).fillna(0.0)

        # Build X_d (gross returns) — includes the TBILL cash leg, whose
        # returns are the synthetic T-bill series built above.
        X_d = px.pct_change().add(1.0).fillna(1.0)

        # Align X_d to weights index
        X_d = X_d.reindex(weights_d.index).fillna(1.0)

        # 🔥 Remove duplicate columns (fixes AlgoResult crash)
        X_d = X_d.loc[:, ~X_d.columns.duplicated()]
        weights_d = weights_d.loc[:, ~weights_d.columns.duplicated()]

        # Construct AlgoResult
        res = AlgoResult(X_d, weights_d, initial_wealth)
        res._equity = equity
        return res

    def run(self, S: pd.DataFrame, n_jobs: int = 1, log_progress: bool = True) -> AlgoResult:
        """
        Standard Algo.run(S) interface.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    print("=== Ivy Rotation + Faber 10-month SMA Filter (Algo) ===\n")
    universe = IVY_UNIVERSE
    print("Universe:", ", ".join(universe))

    print("Downloading daily prices from Yahoo Finance...")
    data = yf.download(universe + [BENCHMARK], start="1990-01-01", auto_adjust=True)["Close"].ffill()

    algo = IvyRotationFaberAlgo(universe=universe)
    res = algo.run(data)

    # Portfolio daily returns from AlgoResult
    port_rets = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
    equity = (1.0 + port_rets).cumprod()

    # Benchmark equity curve (SPY)
    benchmark_px = data[BENCHMARK].reindex(equity.index).ffill()
    benchmark = benchmark_px.pct_change().add(1.0).cumprod()

    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark,
        port_rets=port_rets,
        weights=res.B,
        title="Ivy Portfolio – Rotation + Faber 10-month SMA Filter",
    )

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0
    mdd = (equity / equity.cummax() - 1).min()

    print("\n" + "=" * 70)
    print("IVY ROTATION + FABER FILTER – PERFORMANCE SUMMARY")
    print("=" * 70)
    print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value:     {equity.iloc[-1]:.2f}x")
    print(f"CAGR:            {cagr:6.2%}")
    print(f"Max Drawdown:    {mdd:6.2%}")
    print("=" * 70)


if __name__ == "__main__":
    main()
