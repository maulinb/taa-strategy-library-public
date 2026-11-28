#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

SPY-COMP and BOND-COMP — Paul Novell (Investing for a Living) /
AllocateSmartly replication
----------------------------------------------------------------------------
Monthly hybrid strategy: 6 economic indicators gate a trend-following
overlay. When NO indicator signals recession -> 100% risk-on regardless
of price. When ANY ONE indicator signals -> defer to trend (SPY vs
200-day SMA).

SPY-COMP:
  - Risk-on (no triggers, or triggers + SPY > 200d SMA): 100% SPY
  - Risk-off (triggers + SPY <= 200d SMA): 100% IEF
BOND-COMP (same 6-indicator rules):
  - Risk-on: equal-weight HYG / LQD / BNDX / EMB (credit bonds)
  - Risk-off: equal-weight IEF / TLT / GLD / BIL (treasuries/gold/cash)

The six indicators (monthly, 1-month reporting lag):
  1. Unemployment rate vs 12-month SMA: UNRATE > 12m SMA -> trigger
  2. Yield curve (10Y - 3M): inversion shifted 6 months forward ->
     trigger if spread < 0 six months prior
  3. Leverage / financial stress (KCFSI approximation): KCFSI > 0 -> trigger
  4. Housing permits: YoY % change in 3m SMA of PERMIT < -10% -> trigger
  5. Industrial production (durable consumer goods): YoY % change in
     IPDCONGD < 0 -> trigger
  6. Real retail sales: YoY % change in RRSFS < 0 -> trigger

CITATIONS:
  - AllocateSmartly, "Paul Novell's Flagship Strategy SPY-COMP":
    https://allocatesmartly.com/paul-novells-flagship-strategy-spy-comp/
    (rules black-box on AS; framework public)
  - AllocateSmartly, "Paul Novell's Bond-COMP Tactical Bond Strategy":
    https://allocatesmartly.com/paul-novells-bond-comp-tactical-bond-strategy/
  - Paul Novell, "The top 6 indicators on the state of the economy":
    https://investingforaliving.us/2017/02/10/the-top-6-indicators-on-the-state-of-the-economy/
  - Paul Novell, "Building an investing system with the top economic
    indicators" (SPY-COMP mechanics):
    https://investingforaliving.us/2017/03/26/building-an-investing-system-with-the-top-economic-indicators/
  - Novell monthly indicator updates (thresholds): permits -10%,
    yield-curve 6-month forward shift:
    https://investingforaliving.us/2017/06/16/mapping-the-top-economic-indicators-june-2017/

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 13 months of indicator history plus
    200 trading days of SPY exist.
  - All economic data lagged 1 month for reporting delays.
  - FRED data is revised (latest vintage), not real-time vintages.
  - Novell's original simulations held cash (0%) when defensive; AS
    uses IEF (SPY-COMP) / treasuries-gold-cash (Bond-COMP). We follow AS.

ASSUMPTIONS (flagged):
  - A1: "Leverage in the economy" is not publicly defined by Novell.
    Approximated with the Kansas City Fed Financial Stress Index
    (FRED KCFSI); trigger = KCFSI > 0 (above-average stress). Novell's
    2017 readings (-0.83 to -0.64) are consistent with a z-score-like
    stress index, but the exact construction is undisclosed.
  - A2: IP (durable consumer goods) and real retail sales triggers =
    YoY % change < 0%. Novell confirms the permits -10% threshold
    explicitly; for IP/RRSFS only "not near a recession trigger" at
    +3.2%/+2.5% is stated, so 0% is the natural reading.
  - A3: Yield-curve signal = inversion (10Y-3M < 0) shifted 6 months
    forward per Novell's June 2017 post; combined with the 1-month
    reporting lag this is evaluated as spread[T-7m] < 0 at month-end T.
  - A4: Bond-COMP risk-off basket = equal-weight IEF/TLT/GLD/BIL (AS
    lists the four assets without weights).
  - A5: Bond-COMP trend confirmation uses SPY vs 200d SMA ("same rules
    as SPY-COMP").
  - A6: PERMIT (new private housing units authorized) for "private
    housing permits" (not HOUST starts).
SOURCE:
  - Paper/site: Novell (AllocateSmartly) SPY-COMP composite
    - Status: labeled reconstruction — do NOT attribute the leverage
      piece: Novell's six indicators are public, but the construction is
      undisclosed; leverage≈KCFSI>0 is OUR approximation
    - What we implemented: six economic indicators (1-month reporting
      lags); ANY trigger defers to SPY vs 200d SMA trend; risk-on sleeve
      vs risk-off sleeve; monthly.
    - Our deviations: KCFSI>0 leverage approximation is ours.
    - Validation: 11.27%/0.84/-29.84% 2003->2026 vs SPY B&H
      11.31%/0.61/-55.19% (matched return, ~half the drawdown).

ALGORITHM INTUITION:
  Composite economic dashboard: if any indicator fires, defer to
    the SPY-vs-200d trend for the final call. Bets the dashboard catches
    2022-style inflation/rates episodes that pure price trend misses.

WHEN IT WORKS:
  2022-style shocks where macro data turns before price trend.

WHEN IT DOESN'T:
  Indicator false positives whipsaw; the KCFSI leverage
    approximation is ours, not Novell's.

PAPER-UNIQUE ITEMS:
  - Six indicators, each with a 1-month reporting lag.
    - ANY ONE trigger -> trend check (not majority vote).
    - Bond-COMP sibling: same dashboard applied to the bond sleeve
      (2.97%/0.53/-21.94% 2014->2026).

DRAWDOWN ANATOMY:
  -29.84% max (2003->2026). Episodes: needs review.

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "BNDX", "EMB", "GLD", "HYG", "IEF", "LQD", "SPY", "TLT"],
    "fmp": [],
    "fred": ["GS10", "IPDCONGD", "KCFSI", "PERMIT", "RRSFS", "TB3MS", "UNRATE"],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — the single place to update tickers for
# SPY-COMP / Bond-COMP. Each registry entry references this via "tickers".
# risk_on / risk_off stay as lists (equal-weighted buckets, symmetric
# members — never merged into the tickers dict).
_TICKERS = {
    "trend": "SPY",  # trend benchmark for the 200d SMA check
}

# ============================================================
# SPY-COMP / BOND-COMP MODE REGISTRY
# ============================================================
SPYCOMP_MODE_REGISTRY = {
    "spycomp_standard": {
        "tickers": _TICKERS,
        "label": "SPY-COMP (Novell, standard)",
        "risk_on": ["SPY"],
        "risk_off": ["IEF"],
        "citation": (
            "Paul Novell via AllocateSmartly: 6-indicator COMP; no "
            "trigger -> 100% SPY; any trigger -> SPY>200d ? SPY : IEF"
        ),
    },
    "bondcomp_standard": {
        "tickers": _TICKERS,
        "label": "Bond-COMP (Novell, standard)",
        "risk_on": ["HYG", "LQD", "BNDX", "EMB"],
        "risk_off": ["IEF", "TLT", "GLD", "BIL"],
        "citation": (
            "Paul Novell via AllocateSmartly: same 6-indicator COMP; "
            "risk-on = eq-wt HYG/LQD/BNDX/EMB; risk-off = eq-wt "
            "IEF/TLT/GLD/BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SpyComp": ["spycomp_standard", "bondcomp_standard"]}


# ============================================================
# SPY-COMP / BOND-COMP
# ============================================================
class SpyComp(Algo):
    PRICE_TYPE = "absolute"

    INDICATOR_SERIES = ["UNRATE", "GS10", "TB3MS", "KCFSI", "PERMIT", "IPDCONGD", "RRSFS"]

    @staticmethod
    def from_registry(mode: str, econ=None, **kwargs) -> "SpyComp":
        key = mode.lower()

        if key not in SPYCOMP_MODE_REGISTRY:
            raise ValueError(f"Unknown SpyComp registry mode: {mode}")

        cfg = SPYCOMP_MODE_REGISTRY[key].copy()

        if econ is None:
            try:
                from data_loader import load_fred_with_fallback

                econ = {}
                for sid in SpyComp.INDICATOR_SERIES:
                    s = load_fred_with_fallback(sid)
                    if s is None or s.dropna().empty:
                        raise ValueError(f"FRED {sid} unavailable")
                    econ[sid] = s
            except Exception as e:
                raise ValueError(f"SpyComp needs FRED data: {e}") from e

        return SpyComp(
            risk_on=cfg["risk_on"],
            risk_off=cfg["risk_off"],
            mode=key,
            config=cfg,
            econ=econ,
            **kwargs,
        )

    def __init__(self, risk_on, risk_off, mode="spycomp_standard", econ=None, config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.risk_on = list(risk_on)
        self.risk_off = list(risk_off)
        self.mode = mode
        self.econ = econ or {}

        self.all_assets = sorted(set(self.risk_on + self.risk_off + [tickers["trend"]]))
        self.investable = sorted(set(self.risk_on + self.risk_off))
        self._start_date = None

    # --------------------------------------------------------
    # INDICATOR SIGNALS
    # --------------------------------------------------------
    def _indicator_frame(self):
        """Monthly indicator frame, 1-month reporting lag applied."""
        e = self.econ
        idx = None
        out = {}
        for sid in self.INDICATOR_SERIES:
            s = e[sid].sort_index().resample("ME").last().ffill()
            out[sid] = s.shift(1)  # 1-month reporting lag
            idx = s.index if idx is None else idx.union(s.index)
        frame = pd.DataFrame({k: v.reindex(idx) for k, v in out.items()})
        return frame.sort_index()

    def _compute_triggers(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Boolean trigger per indicator per month-end."""
        trig = pd.DataFrame(
            False, index=frame.index, columns=["unrate", "yieldcurve", "leverage", "permits", "ip", "retailsales"]
        )

        # 1. Unemployment rate vs 12m SMA
        unrate = frame["UNRATE"]
        trig["unrate"] = unrate > unrate.rolling(12).mean()

        # 2. Yield curve: inversion shifted 6 months forward (A3)
        spread = frame["GS10"] - frame["TB3MS"]
        trig["yieldcurve"] = (spread < 0).shift(6).fillna(False).astype(bool)

        # 3. Leverage ~= KCFSI > 0 (A1 approximation)
        trig["leverage"] = frame["KCFSI"] > 0

        # 4. Permits: YoY % change in 3m SMA < -10%
        permit_3m = frame["PERMIT"].rolling(3).mean()
        trig["permits"] = (permit_3m / permit_3m.shift(12) - 1) < -0.10

        # 5. IP durable consumer goods: YoY < 0 (A2)
        ip = frame["IPDCONGD"]
        trig["ip"] = (ip / ip.shift(12) - 1) < 0

        # 6. Real retail sales: YoY < 0 (A2)
        rrs = frame["RRSFS"]
        trig["retailsales"] = (rrs / rrs.shift(12) - 1) < 0

        return trig

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        tickers = self.config["tickers"]
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        for k in self.INDICATOR_SERIES:
            if k not in self.econ or self.econ[k] is None:
                raise ValueError(f"SpyComp missing FRED: {k}")

        spy = prices_daily[tickers["trend"]].dropna()
        if len(spy) < 210:
            raise ValueError("SPY needs 210+ daily obs.")

        frame = self._indicator_frame()
        trig = self._compute_triggers(frame).dropna()
        if len(trig) < 14:
            raise ValueError("Insufficient indicator history.")

        first_spy = spy.index[209]
        first_trig = trig.index[13]
        # also need all investable assets
        first_px = first_spy
        for a in self.investable:
            s = prices_daily[a].dropna()
            if len(s) == 0:
                raise ValueError(f"{a} has no data")
            first_px = max(first_px, s.index[0])
        return max(first_spy, first_trig, first_px)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        prices_m = prices_daily[tickers["trend"]].groupby(prices_daily.index.to_period("M")).tail(1)

        spy_d = prices_daily[tickers["trend"]].dropna()
        sma200 = spy_d.rolling(200).mean()

        frame = self._indicator_frame()
        trig = self._compute_triggers(frame)
        comp = trig.any(axis=1)  # ANY ONE indicator -> defer to trend

        n_on, n_off = len(self.risk_on), len(self.risk_off)
        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            ts = pd.Timestamp(date)
            mkey = ts + pd.offsets.MonthEnd(0)
            if mkey not in comp.index:
                continue
            hist = comp.loc[:mkey]
            if hist.empty or pd.isna(hist.iloc[-1]):
                continue
            triggered = bool(hist.iloc[-1])

            # trend: SPY vs 200-day SMA
            try:
                p = spy_d.loc[:ts].iloc[-1]
                s200 = sma200.loc[:ts].iloc[-1]
                if pd.isna(s200):
                    continue
                trend_up = bool(p > s200)
            except (KeyError, IndexError):
                continue

            row = pd.Series(0.0, index=self.investable)
            if not triggered or trend_up:
                # risk-on
                for a in self.risk_on:
                    row[a] = 1.0 / n_on
            else:
                # risk-off
                for a in self.risk_off:
                    row[a] = 1.0 / n_off
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly SpyComp weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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

        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily SpyComp weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ("spycomp_standard", "bondcomp_standard"):
        cfg = SPYCOMP_MODE_REGISTRY[mode]
        universe = sorted(set(cfg["risk_on"] + cfg["risk_off"] + [cfg["tickers"]["trend"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="1990-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = SpyComp.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )
        # diagnostics: trigger frequency
        frame = algo._indicator_frame()
        trig = algo._compute_triggers(frame)
        comp = trig.any(axis=1).loc["1991":]
        print(
            f"COMP triggered: {comp.mean():.1%} of months; "
            f"by indicator: " + ", ".join(f"{c}={(trig[c].loc['1991':]).mean():.1%}" for c in trig.columns)
        )


if __name__ == "__main__":
    main()
