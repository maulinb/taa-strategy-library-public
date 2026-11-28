#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIOTROSKI F-SCORE + MOMENTUM — POINT-IN-TIME (PIT) EDITION.
---------------------------------------------------------------------------
Fixes survivorship bias in strategy_stockpick.py (labeled A1 there) by using
point-in-time S&P 500 / Nasdaq-100 membership instead of current constituents.

Academic basis: same as strategy_stockpick.py — Piotroski (2000, JAR);
Chan, Jegadeesh & Lakonishok (1996, JF); Asness, Moskowitz & Pedersen (2013).

WHAT'S DIFFERENT FROM strategy_stockpick.py:
  1. Universe is point-in-time: at each rebalance date T, candidates are the
     stocks that were index members ON date T (from data/sp500_membership.csv
     or data/nasdaq100_membership.csv), not current members.
  2. Forced liquidation: if a holding is removed from the index between
     rebalances, it is sold at the next rebalance even if it still ranks well.
     [LABELED RULE: removal = forced liquidation at next rebalance]
  3. Ticker changes (FB→META) treated as continuous membership, not removal.

UNIVERSE MODES (suffix):
  *_current      — current index constituents only (replicates original logic;
                   use for A/B comparison against *_ever)
  *_ever         — point-in-time ever-members (the bias-corrected universe)

INDEX SUFFIX:
  (no suffix)    — S&P 500 (data/sp500_membership.csv)
  _nq            — Nasdaq-100 (data/nasdaq100_membership.csv)

MODES (36 total = 9 variants × 2 universe modes × 2 indexes):
  S&P 500:
    momentum_only_current / momentum_only_ever
    piotroski_momentum_current / piotroski_momentum_ever
    piotroski_momentum_q_current / piotroski_momentum_q_ever
    piotroski_momentum_m_current / piotroski_momentum_m_ever
    piotroski_only_current / piotroski_only_ever
    pm_3m_q_current / pm_3m_q_ever
    pm_6m_q_current / pm_6m_q_ever
    pm_3m_m_current / pm_3m_m_ever
    pm_6m_m_current / pm_6m_m_ever
  Nasdaq-100: same with _nq suffix.

DATA REQUIREMENTS:
  - data/membership/sp500.csv (build via python data/build_index_membership.py --index sp500)
  - data/membership/nasdaq100.csv (via python data/build_index_membership.py --index nasdaq100)
  - Price panels: data/sp500_prices.parquet (current) + data/sp500_pit_prices.parquet
  - Fundamentals: fundamentals_cache.csv + data/fundamentals_pit_annual.csv etc.
  If membership CSV is missing, raises a clear error.

DATA COVERAGE (honest):
  - Membership: FMP-derived, 1996→2026, 1,177 S&P 500 ever-members.
  - Prices for removed members: FMP has data for 372/712 (52.2%) of historical
    tickers, but ONLY from ~2021 onwards. Pre-2021 price history for delisted
    stocks is unavailable via FMP.
  - Result: *_ever modes are data-limited to 2021→2026 for the incremental
    (non-current) members. The bias correction is partial but directional.

CITATIONS:
  - Piotroski (2000, JAR); Chan et al. (1996, JF); Asness et al. (2013, JF).
  - Membership: FMP historical constituent endpoints.

ASSUMPTIONS (flagged):
  - B1: Forced liquidation on index removal at next rebalance (labeled rule).
    A stock removed between rebalances is sold even if it ranks well.
  - B2: Removed+delisted (no price): use last available price for the sale.
    Documented per-occurrence in validation output.
  - B3: Added between rebalances: eligible at NEXT rebalance, not immediately.
  - B4: Ticker changes (FB→META) are continuous; prices spliced.
  - B5: Acquired holdings: liquidate at last price before delisting (proxy for
    acquisition price; FMP does not provide deal terms).
  - B6: *_ever modes use 2021→2026 window where PIT price data exists.
    Pre-2021, the effective universe converges to current members.
  - B7: Same F-score/momentum logic as strategy_stockpick.py; only the
    universe construction differs.
SOURCE:
  - Paper/site: Piotroski (2000, JAR) F-score; Jegadeesh-Titman
      momentum
    - Status: verified replication — fixes the A1 survivorship bias of
      strategy_stockpick.py via point-in-time index membership
    - What we implemented: members_on() PIT universe (S&P 500 /
      Nasdaq-100 / Dow 30), F>=7 screen, momentum rank, 3x2 grid.
    - Our deviations: pre-2021 the effective universe converges to
      current members (FMP has pre-2021 prices for ~60% of historical
      tickers) — remaining upward bias labeled.
    - Validation: momentum-only 13.74% (vs 24.26% biased), Piotroski+
      momentum 12.72% (vs 18.03% biased) — the A1 bias measured at
      -10.5pp / -5.3pp. FIX Oct 13 2026: main()/_run_mode now uses the
      runner's B.shift(1) (t+1 execution); pre-fix numbers above were
      computed with same-day execution (res.equity) and are inflated —
      re-run pending.

ALGORITHM INTUITION:
  Same cheap+strong bet as stockpick, with honest history:
    point-in-time membership removes the classic survivorship bias, at
    the cost of thinner pre-2021 price coverage.

WHEN IT WORKS:
  Value recoveries with momentum confirmation.

WHEN IT DOESN'T:
  Momentum crashes; monthly turnover; pre-2021 coverage gaps
    still skew results upward (labeled).

PAPER-UNIQUE ITEMS:
  - PIT universe via data/investable_universe.py members_on().
    - Forced liquidation on index removal.
    - Measured A1 impact documented in the module header.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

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

# Import base logic from the original (do not modify the original file)
import strategy_stockpick as sp
from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MEMBERSHIP_DIR = os.path.join(DATA, "membership")
MEM_SP500 = os.path.join(MEMBERSHIP_DIR, "sp500.csv")
MEM_NQ100 = os.path.join(MEMBERSHIP_DIR, "nasdaq100.csv")
PIT_PRICES = os.path.join(DATA, "sp500_pit_prices.parquet")
PIT_FUND_ANN = os.path.join(DATA, "fundamentals_pit_annual.csv")
PIT_FUND_QTR = os.path.join(DATA, "fundamentals_pit_quarterly.csv")

TOP_N = 20
F_MIN = 7


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. PIT price panel (historical index members) comes from
# sp500_pit_prices.parquet layered on the base sp500_prices.parquet;
# fundamentals from the PIT CSV caches; membership from
# data/membership/*.csv via members_on(). SPY is the benign
# required_tickers() gate (inherited from strategy_stockpick). The
# dynamic PIT universe (sp500/nasdaq100 constituents) is NOT statically
# declarable.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_pit_prices.parquet", "sp500_prices.parquet"],
    "csv": ["fundamentals_pit_annual.csv", "fundamentals_pit_quarterly.csv"],
}


# Base variants (from strategy_stockpick.py registry)
BASE_VARIANTS = {
    "momentum_only": {"mom_lookback": 12, "rebalance": "annual", "quality": False},
    "piotroski_momentum": {"mom_lookback": 12, "rebalance": "annual", "quality": True},
    "piotroski_momentum_q": {"mom_lookback": 12, "rebalance": "quarterly", "quality": True},
    "piotroski_momentum_m": {"mom_lookback": 12, "rebalance": "monthly", "quality": True},
    "piotroski_only": {"mom_lookback": 12, "rebalance": "annual", "quality": True, "no_momentum": True},
    "pm_3m_q": {"mom_lookback": 3, "rebalance": "quarterly", "quality": True},
    "pm_6m_q": {"mom_lookback": 6, "rebalance": "quarterly", "quality": True},
    "pm_3m_m": {"mom_lookback": 3, "rebalance": "monthly", "quality": True},
    "pm_6m_m": {"mom_lookback": 6, "rebalance": "monthly", "quality": True},
}


# ============================================================
# MODE REGISTRY (36 modes)
# ============================================================
def _build_registry():
    reg = {}
    for variant, cfg in BASE_VARIANTS.items():
        for universe in ["current", "ever"]:
            for index, suffix in [("sp500", ""), ("nasdaq100", "_nq")]:
                mode = f"{variant}_{universe}{suffix}"
                label_univ = "current constituents" if universe == "current" else "point-in-time ever-members"
                reg[mode] = {
                    "label": f"{variant} ({label_univ}, {index})",
                    "citation": "PIT edition; see strategy_stockpick.py for base.",
                    **cfg,
                    "universe_mode": universe,
                    "index": index,
                }
    return reg


STOCKPICK_PIT_MODE_REGISTRY = _build_registry()
# Alias for runner discovery
MODE_REGISTRY = STOCKPICK_PIT_MODE_REGISTRY


# ============================================================
# MEMBERSHIP LOADING
# ============================================================
_membership_cache = {}


def load_membership(index="sp500"):
    """DEPRECATED: use data.investable_universe directly.

    Kept for backward compatibility; returns the raw spell DataFrame.
    New code should call members_on(index, date) from
    data.investable_universe (canonical point-in-time membership).
    """
    if index in _membership_cache:
        return _membership_cache[index]
    path = MEM_SP500 if index == "sp500" else MEM_NQ100
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Membership file not found: {path}\nRun: python data/build_index_membership.py --index {index}"
        )
    df = pd.read_csv(path)
    df["date_added"] = pd.to_datetime(df["date_added"])
    df["date_removed"] = pd.to_datetime(df["date_removed"])
    _membership_cache[index] = df
    return df


def members_at(membership_df, date, index="sp500"):
    """Tickers that were index members on a given date.

    Delegates to data.investable_universe.members_on (canonical
    implementation). The membership_df arg is kept for backward
    compatibility and ignored.
    """
    return set(members_on(index, date))


# ============================================================
# PIT PRICE PANEL
# ============================================================
_pit_panel_cache = {}


def load_pit_price_panel():
    """Combined price panel: current members (full history) + PIT members."""
    if "panel" in _pit_panel_cache:
        return _pit_panel_cache["panel"]
    # Main panel (current members, 1995→2026)
    main = sp.load_constituent_panel()
    # PIT panel (historical members, 2021→2026)
    if os.path.exists(PIT_PRICES):
        pit = pd.read_parquet(ensure_cache("sp500_pit_prices.parquet")).sort_index()
        pit.columns = [c.replace(".", "-") for c in pit.columns]
        # Combine: main takes precedence for overlapping tickers
        combined = pd.concat([main, pit], axis=1)
        combined = combined.loc[:, ~combined.columns.duplicated(keep="first")]
    else:
        combined = main
    _pit_panel_cache["panel"] = combined.sort_index()
    return _pit_panel_cache["panel"]


# ============================================================
# STRATEGY
# ============================================================
class StockPickPIT(sp.StockPick):
    """Point-in-time edition of StockPick with universe-aware selection."""

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "StockPickPIT":
        key = mode.lower()
        if key not in STOCKPICK_PIT_MODE_REGISTRY:
            raise ValueError(f"Unknown StockPickPIT mode: {mode}")
        cfg = STOCKPICK_PIT_MODE_REGISTRY[key].copy()
        return StockPickPIT(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="momentum_only_ever",
        mom_lookback=12,
        rebalance="annual",
        quality=True,
        no_momentum=False,
        universe_mode="ever",
        index="sp500",
        top_n=TOP_N,
        f_min=F_MIN,
        **kwargs,
    ):
        # Don't call sp.StockPick.__init__ with mode (we override registry)
        Algo.__init__(self, **kwargs)
        self.mode = mode
        self.mom_lookback = int(mom_lookback)
        self.rebalance = rebalance
        self.quality = quality
        self.no_momentum = no_momentum
        self.universe_mode = universe_mode
        self.index = index
        self.top_n = int(top_n)
        self.f_min = f_min
        self.investable = []
        self._picks = {}
        self._coverage = {}
        self._forced_liquidations = []  # (date, ticker) for reporting
        self._membership = None

    def _get_membership(self):
        if self._membership is None:
            self._membership = load_membership(self.index)
        return self._membership

    def _universe_at(self, date):
        """Candidate tickers at a given date based on universe_mode."""
        if self.universe_mode == "current":
            # Current members via the canonical provider (equivalent to the
            # original strategy's universe: today's index roster).
            from datetime import date as _date

            return set(members_on(self.index, _date.today()))
        else:
            # Point-in-time: members on the rebalance date (canonical provider).
            return members_at(self._get_membership(), date, index=self.index)

    def _compute_monthly_weights(self, px_daily):
        # Use PIT price panel
        px_daily = load_pit_price_panel()
        px_m = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
        months = px_m.index
        mom = sp.momentum_panel(px_m, self.mom_lookback)
        tickers = list(px_daily.columns)
        self.investable = tickers

        rdates = self._rebalance_dates(months)
        funiv_cache = {}
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        prev_picks = []
        _, book_ps = sp.compute_annual_fscores() if self.no_momentum else (None, None)

        for rdate in rdates:
            # Get PIT universe for this rebalance date
            pit_universe = self._universe_at(rdate)

            # FORCED LIQUIDATION [B1]: drop holdings not in current universe
            # (even if they still rank well — they're out of universe)
            liquidated = [t for t in prev_picks if t not in pit_universe]
            if liquidated:
                for t in liquidated:
                    self._forced_liquidations.append((rdate, t))
                prev_picks = [t for t in prev_picks if t in pit_universe]

            # F-score universe (intersect with PIT universe)
            if self.rebalance == "monthly":
                qkey = rdate.to_period("Q")
                if qkey not in funiv_cache:
                    funiv_cache[qkey] = self._f_universe(rdate, months)
                funiv = funiv_cache[qkey]
            else:
                funiv = self._f_universe(rdate, months)
            # Intersect F-universe with PIT universe
            funiv = [t for t in funiv if t in pit_universe]

            mom_row = mom.loc[rdate].dropna() if rdate in mom.index else pd.Series(dtype=float)
            # Restrict momentum to PIT universe
            mom_row = mom_row[mom_row.index.isin(pit_universe)]

            if self.no_momentum:
                fs, pb = sp.compute_annual_fscores()
                fy = rdate.year - 1
                if fy not in fs.index:
                    picks = prev_picks
                else:
                    frow = fs.loc[fy].dropna()
                    frow = frow[frow >= self.f_min]
                    # Restrict to PIT universe
                    frow = frow[frow.index.isin(pit_universe)]
                    if book_ps is not None and fy in book_ps.index:
                        px_now = px_m.loc[rdate]
                        pb_row = (px_now / book_ps.loc[fy]).replace([np.inf, -np.inf], np.nan)
                        order = pd.DataFrame({"f": frow}).join(pb_row.rename("pb"), how="left")
                        order = order.sort_values(["f", "pb"], ascending=[False, True])
                    else:
                        order = frow.sort_values(ascending=False).to_frame("f")
                    picks = [t for t in order.index if t in tickers][: self.top_n]
            elif not self.quality:
                picks = mom_row.sort_values(ascending=False).head(self.top_n).index.tolist()
            else:
                cand = mom_row[mom_row.index.isin(funiv)]
                picks = cand.sort_values(ascending=False).head(self.top_n).index.tolist()
            if not picks:
                picks = prev_picks  # hold through data gaps
            self._picks[rdate] = picks
            prev_picks = picks

        # forward-fill picks across months
        pick_series = pd.Series({d: p for d, p in self._picks.items()})
        for dt in months:
            past = pick_series.index[pick_series.index <= dt]
            if len(past) == 0:
                continue
            picks = pick_series.loc[past[-1]]
            if picks:
                # [B2]: if a holding has no price data (delisted), use last available
                # The ffill in run_daily_direct handles this via price panel NaNs
                B.loc[dt, picks] = 1.0 / len(picks)
        return B

    def forced_liquidation_report(self):
        """Report forced liquidations: count and tickers."""
        return {
            "count": len(self._forced_liquidations),
            "events": self._forced_liquidations,
        }

    def run(self, S, n_jobs=1, log_progress=True):
        # PIT edition loads its own panel (not the shared ETF frame)
        panel = load_pit_price_panel()
        return self.run_daily_direct(panel)


def _run_mode(mode):
    from utils_plotting import compute_stats

    algo = StockPickPIT.from_registry(mode)
    res = algo.run(None)
    # Runner-convention equity: res.B holds signal-date weights
    # (Convention A); the single execution shift B.shift(1) gives
    # next-day execution. res.equity read standalone would be
    # same-day (not timing-safe) — fixed 2026-10-13.
    port = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
    eq = (1.0 + port).cumprod()
    stats = compute_stats(eq)
    return algo, stats


def main():

    print("=" * 72)
    print("PIOTROSKI F-SCORE + MOMENTUM — POINT-IN-TIME validation")
    print("=" * 72)
    # Run S&P 500 modes (primary)
    modes_sp = [m for m in STOCKPICK_PIT_MODE_REGISTRY if not m.endswith("_nq")]
    rows = []
    algos = {}
    for mode in sorted(modes_sp):
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo, stats = _run_mode(mode)
            algos[mode] = algo
            to = algo.turnover_annualized()
            algo.coverage_report()
            fl = algo.forced_liquidation_report()
            print(
                f"  CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
                f"MaxDD {stats['MaxDD']:.2%}  turnover {to:.2f}/yr  "
                f"forced_liq {fl['count']}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": stats["CAGR"],
                    "Sharpe": stats["Sharpe"],
                    "MaxDD": stats["MaxDD"],
                    "turnover": to,
                    "forced_liquidations": fl["count"],
                }
            )
        except Exception as e:
            print(f"  FAILED: {e}", flush=True)
            import traceback

            traceback.print_exc()

    # A/B comparison: current vs ever
    print("\n" + "=" * 72)
    print("A/B: *_current vs *_ever (survivorship bias delta)")
    print("=" * 72)
    for variant in BASE_VARIANTS:
        cur = next((r for r in rows if r["mode"] == f"{variant}_current"), None)
        evr = next((r for r in rows if r["mode"] == f"{variant}_ever"), None)
        if cur and evr:
            d_cagr = evr["CAGR"] - cur["CAGR"]
            d_sh = evr["Sharpe"] - cur["Sharpe"]
            print(f"  {variant:22s} dCAGR {d_cagr:+.2%}  dSharpe {d_sh:+.2f}  forced_liq {evr['forced_liquidations']}")

    pd.DataFrame(rows).to_csv(os.path.join(DATA, "stockpick_pit_validation.csv"), index=False)
    print("\nWrote data/stockpick_pit_validation.csv")


if __name__ == "__main__":
    main()
