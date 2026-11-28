#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FINANCIAL-FLEXIBILITY SHORTS on S&P 500 point-in-time members.
--------------------------------------------------------------
Academic basis: Fahlenbrach, Rageth & Stulz (2020, NBER w27106),
"How Valuable is Financial Flexibility When Revenue Stops? Evidence
from the COVID-19 Crisis" (published Review of Financial Studies 2021):
firms with HIGH financial flexibility (low leverage, high cash, low
short-term debt) suffered a stock price drop 26% SMALLER (9.7pp) than
low-flexibility firms in the Feb-Mar 2020 "fever period". The 2008 analog is Duchin, Ozbas & Sensoy (2010, JFE):
investment collapsed most at high-leverage / low-cash firms in the
crisis. The trade: SHORT the low-flexibility (fragile) tail — high
leverage + low cash + weak liquidity — when stress hits.

LABEL: RECONSTRUCTION. The paper documents the cross-sectional return
spread; it does NOT propose a tradable short strategy, gate, or
rebalance rule. The monthly bottom-quintile short book, the SPY<200dMA
and VIX>30 regime gates, and all implementation choices are OURS.

Modes:
  flex_short      — unconditional monthly fragile short book
                    (short bottom-flexibility quintile, equal-weight)
  flex_gated_spy  — shorts ON only when SPY < 200d MA at month-end
                    (Maulin's stress thesis); else 100% BIL
  flex_gated_vix  — shorts ON only when VIX > 30 at month-end;
                    else 100% BIL

CITATIONS:
  - Fahlenbrach, Rageth & Stulz (2020, NBER w27106): high-flex firms
    fell 26% less (9.7pp) than low-flex in the Feb 3 - Mar 23, 2020
    "fever period".
  - Duchin, Ozbas & Sensoy (2010, JFE): post-Lehman investment fell
    most at constrained (high-leverage, low-cash) firms — the 2008
    analog for the fragility sort (not directly backtested here:
    our fundamentals panel starts 2016).
  - Gates are our construction (no paper claims them).

ASSUMPTIONS (flagged):
  - A1: Fragility = rank-average of debt/ta (higher worse), -cash/ta
    (lower cash worse), -ca/cl (lower liquidity worse), computed
    cross-sectionally each month. The paper's flexibility measure uses
    short-term debt explicitly; our panel has total debt only, so
    debt/ta + ca/cl jointly proxy the paper's leverage/liquidity legs.
  - A2: Bottom quintile of flexibility (top 20% of the fragility
    composite), equal-weight shorts, monthly rebalance. Quintile cut is
    ours; the paper sorts into terciles/quartiles for the event study.
  - A3: PIT discipline: signal at trading month-end M uses the
    fundamentals panel row labeled with the PREVIOUS calendar
    month-end (backward merge_asof on acceptedDate in the builder
    guarantees availability by that label). One-month staleness is
    conservative and immaterial for balance-sheet ratios.
  - A4: Next-trading-day execution: the book chosen at M's close is
    traded at the NEXT trading day's close (B shifted one day), so no
    same-day lookahead.
  - A5: PAPER SHORT — borrow costs are NOT modeled (borrow_cost_bps=0).
    Shorting distressed names in a crisis is expensive and sometimes
    impossible (hard-to-borrow, buy-ins). Reported returns are
    gross of borrow; see the illustrative borrow-drag sensitivity in
    the validation output. The short book also earns no rebate in
    the model (implicit cash at 0%).
  - A6: No financial-sector exclusion. For banks/insurers debt/ta and
    ca/cl are structurally odd; keeping them is spec-faithful but
    adds noise — a financials-excluded variant would be a reasonable
    follow-up, not a bug fix.
  - A7: Gated modes hold 100% BIL when the gate is OFF (BIL = SPDR
    Bloomberg 1-3 Month T-Bill ETF, total-return, via data/bil_cache.csv).
  - A8: Universe = S&P 500 PIT members via members_on(); candidate
    needs ta>0 and all three components non-null. Minimum 100 names
    or the month holds no position (no zero-filling through warmup).

SOURCE:
  - Paper: Fahlenbrach, Rageth & Stulz (2020), NBER Working Paper 27106,
    "How Valuable is Financial Flexibility When Revenue Stops? Evidence
    from the COVID-19 Crisis" (Review of Financial Studies 34, 2021,
    pp. 5474-5521).
  - URL: https://www.nber.org/papers/w27106
  - Status: LABELED RECONSTRUCTION — the paper is an event study, not
    a strategy. We implement the trade the paper's spread implies:
    short low-flexibility firms in stress. The 2008 analog (Duchin,
    Ozbas & Sensoy 2010, JFE) is cited as paper evidence, not
    backtested (fundamentals panel starts 2016-01-31).
  - What we implemented: monthly cross-sectional fragility sort on
    S&P 500 PIT members; bottom-quintile equal-weight short book;
    SPY<200dMA and VIX>30 regime gates with BIL parking.
  - Our deviations: quintile (paper: terciles/quartiles in event
    study); total debt + ca/cl proxy for the paper's short-term-debt
    leg (panel lacks it); monthly rebalance (paper: buy-and-hold
    through the fever window); no financials exclusion (paper's sample
    includes them but discusses separately).
  - Validation: the thesis test is the gated modes' Feb-Mar 2020
    return (did the short book capture the crash leg?) — see below.

ALGORITHM INTUITION:
  In a sudden stress episode, firms that entered the crisis with thin
  cash, high leverage, and weak liquidity fall further: they face
  rollover risk, covenant pressure, and dilutive emergency raises,
  while flexible firms can fund through the shock. The bet is that
  this cross-sectional spread is tradeable as a short book — but ONLY
  when stress is actually present, hence the regime gate. Unconditional
  shorting bleeds in bull markets (negative equity risk premium on
  the short leg); the gate tries to buy only the crash-leg payoff.

WHEN IT WORKS:
  Fast, credit-flavored drawdowns where balance-sheet fragility is
  repriced — Feb-Mar 2020 is the template (paper: -9.7pp spread
  high-vs-low flexibility). The gated modes are designed to be flat
  (BIL) in calm markets and short only into the stress leg.

WHEN IT DOESN'T:
  - Liquidity-driven rallies where fragility is ignored and distressed
    names squeeze hardest (the short book's pain trade — e.g. the
    post-Mar-2020 rebound; shorts need covering into strength).
  - Slow grinding bears where the fragility spread never opens and
    borrow costs compound against the book.
  - False gate triggers: SPY dipping below its 200d MA on a growth
    scare that resolves (whipsaw — short into a V-bottom).

PAPER-UNIQUE ITEMS:
  - Fragility composite = mean of cross-sectional percentile ranks of
    {debt/ta, -cash/ta, -ca/cl}; higher = more fragile (A1).
  - PIT S&P 500 membership via members_on(); PIT fundamentals via
    data/fundamentals_ttm_pit.parquet with the previous-calendar-
    month-end rule (A3).
  - Gates evaluated at month-end close M, applied to the book held
    from the next trading day: SPY[M] < 200d SMA of SPY daily closes
    (data/spy_daily.parquet), or VIX[M] > 30 (data/vix_cache.csv).
  - Next-trading-day execution (A4); monthly rebalance; equal-weight
    shorts at -1/k each (gross short = 100%).
  - BIL parking leg for gated modes (A7).

DRAWDOWN ANATOMY (observed, Oct 13, 2026 validation;
window 2016-02-29 -> 2026-10-09):
  - NOTE: these are SHORT books — "drawdowns" are sharp equity rallies
    (short squeezes), not market crashes. Market crashes are the profit
    episodes (Feb-Mar 2020: see validation output).
  - Episode 1 (flex_short): peak 2016-02-29, trough 2026-08-14,
    -80.31%, NEVER recovered. Cause: one decade-long structural bleed —
    shorting the fragile tail through a 10-year bull market. The 2020
    fever gain (+49.9% in the fever window) was a brief interruption,
    fully reversed by the stimulus rebound.
    Mechanism: negative equity risk premium on the short leg, month
    after month; no gate to stop the bleeding. [observed]
  - Episode 2 (flex_gated_spy): peak 2020-03-23, trough 2023-11-30,
    -43.67%, NOT recovered by 2026-10-09. Cause: the gate captured the
    crash leg (peak equity AT the market bottom) then stayed short into
    the Apr-2020 V-rebound (SPY still < 200d MA at Mar-31 signal), and
    2022's bear-market rallies whipsawed the book repeatedly.
    Mechanism: month-end gate lags the turn by construction — it exits
    the short only after the recovery is a month old. [observed]
  - Episode 3 (flex_gated_vix): peak 2020-03-23, trough 2022-10-28,
    -51.42%, NOT recovered. Cause: VIX stayed > 30 through mid-2020,
    keeping the book short through the fastest 100-day rally in
    history; 2022 re-triggers added fresh whipsaw losses.
    Mechanism: VIX is a slower mean-reverter than price — the VIX gate
    holds shorts longer into recoveries than the SPY gate. [observed]
  Lesson: the fragility sort genuinely captures the crash leg
  (fever-window gains of +33% to +50%), but the exit is the whole
  game — both gates give back the gains shorting the rebound. The
  unconditional mode is uninvestable (-80% MaxDD); the gated modes are
  still negative full-period. Borrow costs (A5) deepen every episode.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_flexshort.py" —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: validation printed by `python3 strategy_flexshort.py`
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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [
        "fundamentals_ttm_pit.parquet",
        "sp500_prices.parquet",
        "spy_daily.parquet",
    ],
    "csv": ["bil_cache.csv", "vix_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")
try:
    SPY_CACHE = ensure_cache("spy_daily.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    SPY_CACHE = os.path.join(DATA, "spy_daily.parquet")
try:
    VIX_CACHE = ensure_cache("vix_cache.csv")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    VIX_CACHE = os.path.join(DATA, "vix_cache.csv")
BIL_CACHE = ensure_cache("bil_cache.csv")

MIN_NAMES = 100  # (A8) minimum complete-data names or no position
VIX_GATE = 30.0  # VIX > 30 at month-end -> stress ON
SMA_WINDOW = 200  # SPY < 200d MA at month-end -> stress ON
BORROW_ILLUSTRATIVE = 0.03  # 3%/yr on short notional: sensitivity only (A5)


# ============================================================
# MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Algo logic reads tickers from config, never ticker literals.
_TICKERS = {
    "cash": "BIL",  # parking leg when the stress gate is OFF (A7)
    "signal": "SPY",  # stress-gate signal asset (200d MA)
    "vix": "^VIX",  # stress-gate vol signal
}

FLEXSHORT_MODE_REGISTRY = {
    "flex_short": {
        "label": "Unconditional monthly fragile short book (bottom flexibility quintile, equal-weight)",
        "citation": "Fahlenbrach, Rageth & Stulz (2020, NBER w27106) — "
        "LABELED RECONSTRUCTION (event study, not a strategy).",
        "tickers": _TICKERS,
        "gate": None,
    },
    "flex_gated_spy": {
        "label": "Fragile short book gated on SPY < 200d MA at month-end; else 100% BIL",
        "citation": "Gate is our construction (Maulin's stress thesis); fragility sort from Fahlenbrach et al. (2020).",
        "tickers": _TICKERS,
        "gate": "spy",
    },
    "flex_gated_vix": {
        "label": "Fragile short book gated on VIX > 30 at month-end; else 100% BIL",
        "citation": "Gate is our construction; fragility sort from Fahlenbrach et al. (2020).",
        "tickers": _TICKERS,
        "gate": "vix",
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = FLEXSHORT_MODE_REGISTRY


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    panel = pd.read_parquet(FUND_CACHE)
    fund = {f: panel[f] for f in panel.columns.levels[0]}
    spy = pd.read_parquet(SPY_CACHE).sort_index()["close"].astype(float)
    spy.index = pd.to_datetime(spy.index)
    vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
    vix.index = pd.to_datetime(vix.index)
    vix = vix.astype(float)
    bil = pd.read_csv(BIL_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
    bil.index = pd.to_datetime(bil.index)
    bil = bil.astype(float)
    _panel_cache["panels"] = (px, fund, spy, vix, bil)
    return _panel_cache["panels"]


# ============================================================
# STRATEGY
# ============================================================
class FlexShortAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FlexShortAlgo":
        key = mode.lower()
        if key not in FLEXSHORT_MODE_REGISTRY:
            raise ValueError(f"Unknown FlexShort mode: {mode}")
        cfg = FLEXSHORT_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return FlexShortAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="flex_short", tickers=None, gate=None, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.gate = gate
        self.index = index
        self.investable = []
        self._gate_on_frac = {}  # month -> gate state (diagnostic)

    # --------------------------------------------------------
    def _fragility(self, fund, label):
        """Cross-sectional fragility composite at panel label (A1)."""
        ta = fund["ta"].loc[label]
        debt = fund["debt"].loc[label]
        cash = fund["cash"].loc[label]
        ca = fund["ca"].loc[label]
        cl = fund["cl"].loc[label]
        df = pd.DataFrame({"ta": ta, "debt": debt, "cash": cash, "ca": ca, "cl": cl})
        df = df[(df["ta"] > 0) & df.notna().all(axis=1)]
        if len(df) == 0:
            return pd.Series(dtype=float)
        lev = df["debt"] / df["ta"]
        cashr = df["cash"] / df["ta"]
        curr = df["ca"] / df["cl"].replace(0.0, np.nan)
        comp = pd.DataFrame({"lev": lev, "cashr": cashr, "curr": curr})
        comp = comp[np.isfinite(comp).all(axis=1)]
        if len(comp) == 0:
            return pd.Series(dtype=float)
        score = (comp["lev"].rank(pct=True) + (-comp["cashr"]).rank(pct=True) + (-comp["curr"]).rank(pct=True)) / 3.0
        return score  # higher = more fragile

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px, fund, spy, vix, bil = _load_panels()
        cash_ticker = self.tickers.get("cash", "BIL")
        # last-tradable-day labels (signal dates must be trading days)
        td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        fund_labels = fund["ta"].index.sort_values()
        # gate series on the strategy calendar (ffill once; scalar .loc[M]
        # lookups below can then never hit a calendar-mismatch NaN)
        cal = px.index
        spy_c = spy.reindex(cal).ffill()
        spy_ma = spy_c.rolling(SMA_WINDOW).mean()
        vix_c = vix.reindex(cal).ffill()
        tickers = list(px.columns) + [cash_ticker]
        self.investable = tickers
        B = pd.DataFrame(0.0, index=td, columns=tickers)

        for M in td:
            # (A3) PIT-safe: latest fundamentals label strictly before
            # the signal date's calendar month-end -> previous calendar
            # month-end row.
            month_end = M + pd.offsets.MonthEnd(0)
            prev = fund_labels[fund_labels < month_end.normalize()]
            if len(prev) == 0:
                continue
            label = prev[-1]
            pit = set(members_on(self.index, M.date()))
            score = self._fragility(fund, label)
            cand = score.index[score.index.isin(pit) & score.index.isin(px.columns)]
            if len(cand) < MIN_NAMES:  # (A8) no position without coverage
                continue
            score = score.loc[cand]
            k = max(1, int(round(len(score) * 0.20)))
            shorts = score.nlargest(k).index.tolist()

            on = True
            if self.gate == "spy":
                s, ma = spy_c.loc[M], spy_ma.loc[M]
                on = bool(np.isfinite(s) and np.isfinite(ma) and s < ma)
            elif self.gate == "vix":
                v = vix_c.loc[M]
                on = bool(np.isfinite(v) and v > VIX_GATE)
            self._gate_on_frac[M] = on

            if on and shorts:
                B.loc[M, shorts] = -1.0 / len(shorts)  # (A5) paper short
            elif not on:
                B.loc[M, cash_ticker] = 1.0  # (A7) park in BIL
            # else: no position (empty month)
        return B

    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: first trading month-end with >= MIN_NAMES
        # complete fragility candidates (fundamentals panel starts
        # 2016-01-31, used with the previous-month rule (A3)).
        px, fund, _, _, _ = _load_panels()
        td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        fund_labels = fund["ta"].index.sort_values()
        for M in td:
            month_end = M + pd.offsets.MonthEnd(0)
            prev = fund_labels[fund_labels < month_end.normalize()]
            if len(prev) == 0:
                continue
            pit = set(members_on(self.index, M.date()))
            score = self._fragility(fund, prev[-1])
            cand = score.index[score.index.isin(pit) & score.index.isin(px.columns)]
            if len(cand) >= MIN_NAMES:
                return M
        return prices_daily.index[0]

    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px, _, _, _, bil = _load_panels()
        if prices_daily is not None:
            px = prices_daily
        cash_ticker = self.tickers.get("cash", "BIL")
        B_m = self._compute_monthly_weights(px)
        start = self.compute_valid_start_date(px)
        px = px.loc[start:].sort_index()
        # attach the BIL parking leg (A7)
        frame = px.copy()
        frame[cash_ticker] = bil.reindex(frame.index).ffill()
        X_d = frame.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A (2026-10-15 #137 fix): B[t] = book DECIDED at M's
        # close. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = B_m.reindex(frame.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        return self.run_daily_direct(None)


def _window_return(eq, start, end):
    s = eq.loc[eq.index >= start]
    if len(s) == 0:
        return np.nan
    e = s.loc[s.index <= end]
    if len(e) == 0:
        return np.nan
    return float(e.iloc[-1] / e.iloc[0] - 1.0)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("FINANCIAL-FLEXIBILITY SHORTS — validation (LABELED RECONSTRUCTION)")
    print("=" * 72)
    for mode in FLEXSHORT_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = FlexShortAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        on_frac = np.mean(list(algo._gate_on_frac.values())) if algo._gate_on_frac else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  gate-ON frac: {on_frac:.1%}",
            flush=True,
        )
        # Thesis test: did the short book capture the crash leg?
        r_febmar = _window_return(eq, "2020-02-01", "2020-03-31")
        r_fever = _window_return(eq, "2020-02-19", "2020-03-23")  # paper window
        print(f"  Feb-Mar 2020: {r_febmar:+.2%}   fever window (2020-02-19 -> 2020-03-23): {r_fever:+.2%}", flush=True)
        # Borrow-cost sensitivity (A5): illustrative, NOT modeled.
        if mode == "flex_short":
            gross_frac = 1.0
        else:
            gross_frac = on_frac if np.isfinite(on_frac) else 0.0
        drag = BORROW_ILLUSTRATIVE * gross_frac
        print(
            f"  BORROW FLAG (A5): costs NOT modeled. Illustrative drag at "
            f"3%/yr on short notional x {gross_frac:.0%} exposure "
            f"= ~{drag:.2%}/yr off reported CAGR. Real crisis borrow on "
            f"distressed names runs higher and hard-to-borrows occur.",
            flush=True,
        )
    print(
        "\n2008: NOT testable — fundamentals panel starts 2016-01-31. "
        "The 2008 analog rests on Duchin, Ozbas & Sensoy (2010) paper "
        "evidence, not on our backtest."
    )
    print(
        "Thesis test = gated modes' Feb-Mar 2020 return (paper: high-flex "
        "fell 9.7pp less than low-flex in the fever window)."
    )


if __name__ == "__main__":
    main()
