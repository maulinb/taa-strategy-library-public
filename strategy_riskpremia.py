#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Damodaran (2024), "Implied Equity Risk Premium (NYU Stern, updated monthly)"
  - URL: https://pages.stern.nyu.edu/~adamodar/
  - Status: labeled reconstruction
  - What we implemented: Equity% = 30% + 10% x ERP(pp), clamped [30%,80%]; ERP = 1/CAPE - 10Y real yield (DFII10, else GS10 - CPI YoY); rest BIL.
  - Our deviations: Formula and clamp are OUR SPEC, not Damodaran's (he publishes ERP, not a timing rule). 1-month publication lag. Current ERP -0.48% (stocks expensive vs bonds).
  - Validation: Ours 8.01%/0.66/-36.19% (2007->2026, 156 trades) vs 60/40 8.43%/0.75/-31.39%; adding bond yield does NOT beat CAPE-only timing (kitces 8.57%/0.80)

RISK PREMIA TIMING — hold risk when compensation for risk is high.
------------------------------------------------------------------
NOT binary switches: graduated exposure driven by three premia.

Premia:
  1. Equity Risk Premium (Damodaran-style simplified):
       ERP = Earnings Yield - 10Y real yield
     Earnings Yield = 1/CAPE (data/cape_monthly.csv, 1871->2026).
     10Y real yield = DFII10 (FRED 10Y TIPS, 2003+) where available,
     else GS10 minus trailing-12m CPI YoY.
     Damodaran's long-run implied ERP ~4-5% (his published work).
     OUR SPEC thresholds: ERP > 4% -> overweight; ERP < 2% -> underweight;
     3% = bullish/bearish vote boundary.

  2. Credit Excess Spread:
       Excess = HY OAS (BAMLH0A0HYM2) - expected default loss.
     Expected default loss ~2% (Moody's long-run HY default ~3.5% x 60% LGD;
     OUR SPEC constant). OUR SPEC: excess > 4% -> credit cheap; < 2% ->
     expensive; 3% = vote boundary.

  3. Term Premium (simple spread version):
       TermPrem = GS10 - TB3MS. OUR SPEC: > 1% -> duration compensated;
       inverted (<0) -> avoid duration.

Mode 1 — riskpremia_equity:
    Equity % = 30% + 10% x ERP(pp), clamped [30%, 80%].
    ERP 2% -> 50%, ERP 4% -> 70%, ERP 5% -> 80%. Remainder in BIL.
    Academic basis: Damodaran implied-ERP framework; Campbell & Thompson
    (2008) sensible-restriction logic (bounded, sign-restricted timing).

Mode 2 — riskpremia_multi:
    One bullish vote per premium (boundaries above). Allocation:
      3 bullish -> 80% SPY / 20% HYG
      2 bullish -> 60% SPY / 40% BIL
      1 bullish -> 40% SPY / 60% BIL
      0 bullish -> 100% BIL

ASSUMPTIONS (flagged):
  - A1: 1-month publication lag on ALL macro series (CAPE, GS10, CPI,
    DFII10, HY OAS, TB3MS). Signal at end of month m uses data dated m-1.
    Conservative; covers FRED monthly-average timing and CPI release lag.
  - A2: expected HY default loss fixed at 2.0% (OUR SPEC).
  - A3: vote boundaries (ERP 3%, excess 3%, term 1%) and the equity-mode
    formula (30% + 10%xERP, clamp [30,80]) are OUR SPEC, not Damodaran's.
  - A4: multi-mode "60/40" for 2 votes = 60% SPY / 40% BIL (OUR SPEC).
  - A5: pre-signal months park in BIL (never emit premia weights before
    all three series exist).
  - A6: DFII10-vs-proxy splice for real yield is a measurement splice,
    not a return splice; labeled, no lookahead (each month uses only
    data available with the 1m lag).

ALGORITHM INTUITION:
  Bets that valuation is destiny over multi-year horizons: buy when cheap (high earnings yield / low CAPE), reduce when expensive. Mean reversion of valuations is one of the most documented effects in finance, but it operates on 5-10 year cycles.

WHEN IT WORKS:
  Major valuation extremes — buying after crashes (2009, 2020) when CAPE is low, reducing into bubbles (1999-2000). Adds value as a contrarian anchor over full cycles. Best as a slow strategic tilt, not a tactical timer. Validated: Ours 8.01%/0.66/-36.19% (2007->2026, 156 trades) vs 60/40 8.43%/0.75/-31.39%; adding bond yield does NOT beat CAPE-only timing (kitces 8.57%/0.80)

WHEN IT DOESN'T:
  Extended momentum-driven markets where 'expensive gets more expensive' — valuation timing underperformed through most of 2013-2021 as CAPE stayed elevated. Can sit underweight equities for years waiting for mean reversion that keeps not coming. Does not protect against fast crashes (valuation changes slowly).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Formula and clamp are OUR SPEC, not Damodaran's (he publishes ERP, not a timing rule). 1-month publication lag. Current ERP -0.48% (stocks expensive vs bonds). Replication status: assumed. Key parameters from source: 30%, 10%, 30%, 80%.

DRAWDOWN ANATOMY:
  - Episode: 1998-2000: multi-year underperformance, -20% to -40% relative
    Cause: regime change (bubble: expensive kept getting more expensive)
    Mechanism: Valuation signals reduce equity exposure as CAPE rises, but momentum-driven bubbles can persist for years. The strategy sits underweight through the strongest rally phase.
    Recovery: Vindicated eventually (2000-2002), but the tracking-error pain lasts years.
    Lesson: Valuation timing requires multi-year patience. Turn OFF if you cannot tolerate 3+ years of underperformance — the signal is right on 10-year horizons, wrong on 2-year ones.
    [well-documented; CAPE timing 1998-2000]
  - Episode: Fast crashes (1987, 2020 Mar): no protection
    Cause: flash crash
    Mechanism: Valuation changes slowly — CAPE barely moves in a 30% monthly crash. The strategy stays fully invested through the event.
    Recovery: N/A — no defensive action taken.
    Lesson: Valuation is not a crash hedge. Pair with a faster signal if drawdown protection is needed.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/cape_monthly.csv (CAPE source data)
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
import time
import warnings

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from strategy_equity_pct import load_cape  # CAPE loader (multpl cache)

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "HYG", "IEF", "SPY"],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2", "CPIAUCSL", "DFII10", "GS10", "TB3MS"],
    "parquet": [],
    "csv": ["bamlh0a0hym2_full.csv", "fred_cache.csv"],
}

HERE = os.path.dirname(__file__)
FRED_CSV = os.path.join(HERE, "data", "fred_cache.csv")
HY_CSV = ensure_cache("bamlh0a0hym2_full.csv")

# ---- OUR SPEC thresholds (percentage points) ----
ERP_BULL = 3.0  # vote boundary; overweight >4, underweight <2
CREDIT_BULL = 3.0  # excess spread vote boundary; cheap >4, rich <2
TERM_BULL = 1.0  # 10Y-3M vote boundary
DEFAULT_LOSS = 2.0  # assumed HY expected default loss (pp)


# ============================================================
# MODE REGISTRY
# ============================================================
RISKPREMIA_MODE_REGISTRY = {
    "riskpremia_equity": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "RiskPremia equity: 30%+10%xERP, clamp [30,80], rest BIL",
        "funds": ["SPY", "BIL"],
        "citation": (
            "Damodaran implied-ERP framework (ERP = 1/CAPE - 10Y real); thresholds and 30%+10%xERP formula OUR SPEC."
        ),
    },
    "riskpremia_multi": {
        "tickers": {"equity": "SPY", "credit": "HYG", "cash": "BIL"},
        "label": "RiskPremia multi: 3-premium vote -> SPY/HYG/BIL",
        "funds": ["SPY", "HYG", "BIL"],
        "citation": ("ERP + credit excess spread + term premium votes; allocation ladder OUR SPEC."),
    },
    "riskpremia_ct": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "RiskPremia CT: ERP truncated at 0 (Campbell-Thompson), 30%+10%x max(0,ERP), clamp [30,80]",
        "funds": ["SPY", "BIL"],
        "citation": (
            "Campbell & Thompson (2008, RFS): impose (a) sign restriction "
            "(higher ERP -> higher equity) and (b) positivity (forecast ERP "
            "truncated at 0, never negative). Same formula as riskpremia_"
            "equity but ERP floored at 0 before scaling."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RiskPremia": ["riskpremia_equity", "riskpremia_multi", "riskpremia_ct"]}


# ============================================================
# PREMIA LOADERS
# ============================================================
def _load_fred_monthly() -> pd.DataFrame:
    f = pd.read_csv(FRED_CSV, index_col=0, parse_dates=True).sort_index()
    out = pd.DataFrame(index=f.index)
    for c in ["GS10", "TB3MS", "CPIAUCSL", "DFII10"]:
        out[c] = f[c]
    return out


def _load_hy_oas() -> pd.Series:
    h = pd.read_csv(HY_CSV, index_col=0, parse_dates=True)["BAMLH0A0HYM2"]
    return h[~h.index.duplicated(keep="last")].sort_index()


def compute_premia() -> pd.DataFrame:
    """Monthly premia series, month-end indexed, 1-month publication lag
    applied by the caller via shift(1). No lookahead."""
    cape = load_cape().sort_index()
    cape_me = cape.copy()
    cape_me.index = cape_me.index + pd.offsets.MonthEnd(0)
    cape_me = cape_me[~cape_me.index.duplicated(keep="last")].sort_index()
    ey = 100.0 / cape_me  # earnings yield, %

    fred = _load_fred_monthly()
    fred_me = fred[fred.notna().any(axis=1)].resample("ME").last()

    cpi_yoy = 100.0 * fred_me["CPIAUCSL"].pct_change(12)
    real_proxy = fred_me["GS10"] - cpi_yoy  # pre-2003 fallback
    dfi = fred_me["DFII10"]  # 10Y TIPS, 2003+
    real10y = dfi.where(dfi.notna(), real_proxy)

    erp = ey.reindex(real10y.index).ffill() - real10y

    term = fred_me["GS10"] - fred_me["TB3MS"]

    hy = _load_hy_oas().resample("ME").last()
    excess = hy - DEFAULT_LOSS

    prem = pd.DataFrame({"erp": erp, "credit_excess": excess, "term": term}).sort_index()
    return prem


# ============================================================
# STRATEGY
# ============================================================
class RiskPremia(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RiskPremia":
        key = mode.lower()
        if key not in RISKPREMIA_MODE_REGISTRY:
            raise ValueError(f"Unknown RiskPremia registry mode: {key}")
        cfg = RISKPREMIA_MODE_REGISTRY[key].copy()
        return RiskPremia(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="riskpremia_equity", config=None, **kwargs):
        super().__init__(min_history_months=0, **kwargs)
        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.mode = mode
        self.investable = list(self.funds)
        self._prem = None

    # --------------------------------------------------------
    def _premia_signals(self, month_ends: pd.DatetimeIndex) -> pd.DataFrame:
        if self._prem is None:
            self._prem = compute_premia()
        # 1-month publication lag: end-of-m signal uses data dated m-1
        sig = self._prem.reindex(month_ends).ffill().shift(1)
        return sig

    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        month_ends = prices_m.index
        sig = self._premia_signals(month_ends)
        t = self.config["tickers"]

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        have = sig.notna().all(axis=1)

        if self.mode == "riskpremia_equity":
            eq_t, cash_t = t["equity"], t["cash"]
            eq = (0.30 + 0.10 * sig["erp"]).clip(0.30, 0.80)
            eq[~have] = np.nan
            B[eq_t] = eq.fillna(0.0)
            B[cash_t] = 1.0 - B[eq_t]
            B.loc[~have, cash_t] = 1.0
            B.loc[~have, eq_t] = 0.0
        elif self.mode == "riskpremia_ct":
            # Campbell-Thompson (2008): truncate forecasted ERP at 0.
            # Never predict negative excess returns; never go below the
            # 30% floor on valuation grounds alone.
            eq_t, cash_t = t["equity"], t["cash"]
            erp_pos = sig["erp"].clip(lower=0.0)
            eq = (0.30 + 0.10 * erp_pos).clip(0.30, 0.80)
            eq[~have] = np.nan
            B[eq_t] = eq.fillna(0.0)
            B[cash_t] = 1.0 - B[eq_t]
            B.loc[~have, cash_t] = 1.0
            B.loc[~have, eq_t] = 0.0
        elif self.mode == "riskpremia_multi":
            eq_t, hy_t, cash_t = t["equity"], t["credit"], t["cash"]
            votes = (
                (sig["erp"] > ERP_BULL).astype(float)
                + (sig["credit_excess"] > CREDIT_BULL).astype(float)
                + (sig["term"] > TERM_BULL).astype(float)
            )
            B[eq_t] = np.select(
                [votes == 3, votes == 2, votes == 1, votes == 0],
                [0.80, 0.60, 0.40, 0.00],
                default=0.0,
            )
            B[hy_t] = np.where(votes == 3, 0.20, 0.0)
            B[cash_t] = 1.0 - B[eq_t] - B[hy_t]
            B.loc[~have, cash_t] = 1.0
            B.loc[~have, [eq_t, hy_t]] = 0.0
        else:
            raise ValueError(f"Unknown mode: {self.mode}")
        return B

    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        price_start = px.index[0]
        prem = compute_premia().dropna()
        prem_start = prem.index[0] + pd.DateOffset(months=2)
        return max(price_start, prem_start)

    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        # pre-signal default: park in the last fund (BIL)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.config["tickers"]["cash"]] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# VALIDATION HARNESS (synthetic T-bill splice lives ONLY here)
# ============================================================
def _spliced_bil(px_daily: pd.DataFrame, cash_ticker: str) -> pd.DataFrame:
    """HARNESS ONLY: pre-2007 BIL proxied by TB3MS-implied T-bill returns.
    Never in the strategy file (real tickers only)."""
    fred = pd.read_csv(FRED_CSV, index_col=0, parse_dates=True).sort_index()
    tb3 = fred["TB3MS"].dropna() / 100.0
    mret = (1 + tb3) ** (1 / 12) - 1
    mret.index = mret.index + pd.offsets.MonthEnd(0)
    dret = mret.reindex(px_daily.index, method="ffill") / 21.0
    pd.Series(1.0, index=px_daily.index)
    if cash_ticker in px_daily.columns and px_daily[cash_ticker].notna().any():
        real = px_daily[cash_ticker].pct_change().add(1.0)
        first = real.first_valid_index()
        # real is gross (1+r); dret holds net daily r -> subtract 1
        dret.loc[first:] = real.loc[first:].fillna(1.0) - 1.0
    px = px_daily.copy()
    px[cash_ticker] = (1 + dret.fillna(0.0)).cumprod()
    return px


def _run_case(funds, start, label, extra_modes=None):
    import yfinance as yf

    from utils_plotting import compute_stats

    warnings.filterwarnings("ignore")
    dl = yf.download(funds + ["IEF"], start=start, auto_adjust=True, progress=False)["Close"]
    if isinstance(dl.columns, pd.MultiIndex):
        dl.columns = dl.columns.get_level_values(-1)
    dl = dl.ffill()
    cash_ticker = funds[-1]
    px = _spliced_bil(dl, cash_ticker).dropna(subset=[c for c in funds if c != cash_ticker])

    print(f"\n=== {label} ({'/'.join(funds)}, {px.index[0].date()} -> {px.index[-1].date()}) ===")
    for mode in RISKPREMIA_MODE_REGISTRY:
        mf = RISKPREMIA_MODE_REGISTRY[mode]["funds"]
        if any(f not in px.columns for f in mf):
            print(f"  {mode:20s} skipped (missing {mf})")
            continue
        t0 = time.time()
        algo = RiskPremia.from_registry(mode, funds=mf)
        res = algo.run(px[mf])
        B, X = res.B, res.X
        rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        rets = rets.loc[rets.index >= algo.compute_valid_start_date(px[mf])]
        equity = (1 + rets).cumprod()
        st = compute_stats(equity)
        n_trades = int((B[mf[0]].diff().abs() > 1e-9).sum())
        print(
            f"  {mode:20s} {st['CAGR']:.2%} / {st['Sharpe']:.2f} / "
            f"{st['MaxDD']:.2%}  (trades: {n_trades}, {time.time() - t0:.0f}s)"
        )

    # baselines on the multi-mode window
    w0 = px.index[0]
    X = px.pct_change().add(1.0).fillna(1.0)
    for name, w in [("60/40 SPY/IEF", (0.6, 0.4, 0.0)), ("SPY buy-hold", (1.0, 0.0, 0.0))]:
        r = (w[0] * (X["SPY"] - 1) + w[1] * (X["IEF"] - 1) + w[2] * (X["BIL"] - 1)).loc[w0:]
        st = compute_stats((1 + r).cumprod())
        print(f"  {name:20s} {st['CAGR']:.2%} / {st['Sharpe']:.2f} / {st['MaxDD']:.2%}")

    # ERP timing vs CAPE timing head-to-head (same window, SPY/BIL pair)
    if extra_modes:
        from strategy_equity_pct import EquityPct

        for mode in extra_modes:
            algo = EquityPct.from_registry(mode, funds=["SPY", "IEF"])
            res = algo.run(px[["SPY", "IEF"]])
            B, X2 = res.B, res.X
            rets = (B.shift(1) * (X2 - 1)).sum(axis=1).dropna()
            rets = rets.loc[rets.index >= algo.compute_valid_start_date(px[["SPY", "IEF"]])]
            st = compute_stats((1 + rets).cumprod())
            print(f"  {mode:20s} {st['CAGR']:.2%} / {st['Sharpe']:.2f} / {st['MaxDD']:.2%}  (CAPE-timing reference)")


def main():
    # Clean window: real ETF data (BIL/HYG inception 2007)
    _run_case(
        list(RISKPREMIA_MODE_REGISTRY["riskpremia_multi"]["funds"]),
        "2007-01-01",
        "CLEAN (real ETF)",
        extra_modes=["kitces_cape", "kingham_continuous", "graham_2575"],
    )
    # Extended window: equity mode only, harness-spliced pre-2007 BIL
    _run_case(
        list(RISKPREMIA_MODE_REGISTRY["riskpremia_equity"]["funds"]),
        "1993-01-01",
        "EXTENDED (spliced BIL, equity mode)",
    )


if __name__ == "__main__":
    main()
