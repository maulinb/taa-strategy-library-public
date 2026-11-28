#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Randy Harris / Dual Momentum Systems (2026), "Global Navigator: Dual Momentum ETF Strategy"
  - URL: https://dualmomentumsystems.com/strategies/global-navigator
  - Saved: docs/literature/web/dmsglobalnav-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication
  - What we implemented: Monthly 25/25/50 1m/3m/6m momentum. Risk On if max(IWB,VXUS) > BIL; then IWB 100% or VXUS/DBEF 50-50 (drift). Risk Off: TDL - EDV first month then TLT if TLT momentum positive, else short duration LOCKED per episode.
  - Our deviations: Short-duration leg = BIL (BOXX only since 2023; same T-bill economics). Real-ETF window from VXUS/DBEF 2011; DMS 1980 start uses proxies. Base unleveraged only.
  - Validation: Ours 12.28%/0.89/-19.47% (2012-01-03->2026-10-09) vs DMS 13.9%/-23.1% (Jan 1980->Oct 2026): window-driven (ours misses 1980-2011); 42 intl months, 25 risk-off months, TDL to short duration in most episodes
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Oct 9 2026

@author: maulin

DMS GLOBAL NAVIGATOR — Randy Harris / Dual Momentum Systems
-------------------------------------------------------------
Dual momentum, always 100% in a single ETF (or the VXUS/DBEF pair).
Two questions each month-end, holding applies to the following month:

  Momentum measure (all decisions): weighted average of trailing
    1m / 3m / 6m total returns, weighted 25% / 25% / 50%.

  Step 1 - In or out: stronger of IWB / VXUS vs BIL (cash).
    Better equity beating cash -> Risk On; else Risk Off.
  Step 2 - Which equities (Risk On): stronger of IWB vs VXUS ->
    IWB 100%, or VXUS/DBEF 50/50 (set on entry, left to drift).
    Ties go to the U.S.
  Step 3 - Which safety (Risk Off): Treasury Duration Limiter,
    decided ONCE per defensive episode:
      long-Treasury momentum positive -> EDV first month, TLT after
      long-Treasury momentum negative -> short duration, LOCKED
        for the rest of the run (lock clears on first Risk On month).

CITATIONS:
  - Dual Momentum Systems, "Global Navigator: Dual Momentum ETF Strategy":
    https://dualmomentumsystems.com/strategies/global-navigator
  - DMS reports (Jan 1980 -> Oct 2026, net of friction):
    Global Navigator 13.9% CAGR / -23.1% MaxDD / MAR 0.60

ASSUMPTIONS / NOTES:
  - A1: long-Treasury momentum for the TDL sign test is measured on
    TLT with the same 25/25/50 measure.
  - A2: short-duration leg = BIL for the whole history. DMS specifies
    BOXX, but BOXX only exists since Sep 2023; both are ~T-bill
    economics, so BIL is the faithful real-ticker stand-in.
  - A3: real-ETF window only (VXUS/DBEF 2011 constrain start);
    DMS's 1980 start uses reconstructed proxies.
  - A4: base unleveraged variant only (GN200/GN300 Smart Leverage
    not implemented here).

ALGORITHM INTUITION:
  Bets that bond returns are forecastable from carry (term/credit spreads), trend (bond momentum), or equity-gated regimes (flight-to-safety). Duration is the lever: long duration when conditions favor bonds, short when they don't.

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress. Validated: Ours 12.28%/0.89/-19.47% (2012-01-03->2026-10-09) vs DMS 13.9%/-23.1% (Jan 1980->Oct 2026): window-driven (ours misses 1980-2011); 42 intl months, 25 risk-off months, TDL to short duration in most epi

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Short-duration leg = BIL (BOXX only since 2023; same T-bill economics). Real-ETF window from VXUS/DBEF 2011; DMS 1980 start uses proxies. Base unleveraged only. Replication status: verified. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
    [observed 2022]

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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBEF", "EDV", "IWB", "TLT", "VXUS"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DMS GLOBAL NAVIGATOR MODE REGISTRY
# ============================================================
GLOBALNAV_MODE_REGISTRY = {
    "globalnav_base": {
        "label": "DMS Global Navigator (base, unleveraged)",
        "tickers": {
            "us": "IWB",  # US equity (risk-on candidate)
            "intl": "VXUS",  # international equity (risk-on candidate)
            "intl_hedged": "DBEF",  # hedged intl pair with VXUS
            "cash": "BIL",  # short-duration defense + absolute gate
            "defense_long": "EDV",  # long-duration defense (episode start)
            "defense_mid": "TLT",  # mid defense (episode tail) + TDL test
        },
        "w1": 0.25,
        "w3": 0.25,
        "w6": 0.50,
        "citation": (
            "Dual Momentum Systems; 25/25/50 1m/3m/6m momentum; "
            "IWB vs VXUS vs BIL absolute, IWB vs VXUS relative "
            "(VXUS/DBEF 50/50 on intl); TDL defense EDV->TLT or "
            "short-duration locked per episode"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMSGlobalNav": ["globalnav_base"]}


# ============================================================
# DMS GLOBAL NAVIGATOR
# ============================================================
class DMSGlobalNav(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSGlobalNav":
        key = mode.lower()
        if key not in GLOBALNAV_MODE_REGISTRY:
            raise ValueError(f"Unknown DMSGlobalNav registry mode: {mode}")
        cfg = GLOBALNAV_MODE_REGISTRY[key].copy()
        return DMSGlobalNav(
            w1=kwargs.pop("w1", cfg["w1"]),
            w3=kwargs.pop("w3", cfg["w3"]),
            w6=kwargs.pop("w6", cfg["w6"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, w1=0.25, w3=0.25, w6=0.50, mode="globalnav_base", config=None, **kwargs):
        super().__init__(**kwargs)
        self.w1, self.w3, self.w6 = float(w1), float(w3), float(w6)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.investable = [
            tickers["us"],
            tickers["intl"],
            tickers["intl_hedged"],
            tickers["cash"],
            tickers["defense_long"],
            tickers["defense_mid"],
        ]
        self.all_assets = list(self.investable)

    # --------------------------------------------------------
    # Momentum measure: 25/25/50 of 1m/3m/6m total returns
    # --------------------------------------------------------
    def _momentum(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        return self.w1 * r1 + self.w3 * r3 + self.w6 * r6

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (state machine)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        mret = prices_m.pct_change().fillna(0.0)
        mom = self._momentum(prices_m)

        tickers = self.config["tickers"]
        _US, _INTL, _INTL_H = tickers["us"], tickers["intl"], tickers["intl_hedged"]
        _CASH = tickers["cash"]
        _DEF_LONG, _DEF_MID = tickers["defense_long"], tickers["defense_mid"]

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        holdings = None
        prev_risk_on = None
        tdl_short = False  # locked short-duration for this defensive run
        in_run = False

        for date in prices_m.index:
            m = mom.loc[date]
            if m.isna().any():
                B.loc[date] = 0.0  # warmup
                continue

            risk_on = max(m[_US], m[_INTL]) > m[_CASH]

            target = pd.Series(0.0, index=self.investable)
            if risk_on:
                tdl_short = False
                in_run = False
                if m[_US] >= m[_INTL]:
                    target[_US] = 1.0
                else:
                    # International pair: 50/50 on entry, drift after.
                    if holdings is None or prev_risk_on is not True or not (holdings[[_INTL, _INTL_H]].sum() > 0.99):
                        target[_INTL] = 0.5
                        target[_INTL_H] = 0.5
                    else:
                        # keep drifting pair as-is
                        pair = holdings[[_INTL, _INTL_H]]
                        target[[_INTL, _INTL_H]] = pair / pair.sum()
            else:
                # Risk Off: TDL decided once per defensive episode.
                first_month = not in_run
                in_run = True
                if first_month:
                    tdl_short = m[_DEF_MID] < 0  # long-Treasury sign test
                if tdl_short:
                    target[_CASH] = 1.0
                else:
                    target[_DEF_LONG if first_month else _DEF_MID] = 1.0

            if holdings is None:
                holdings = target.copy()
            else:
                # Drift single-ticker states trivially; drift the pair.
                if target[[_INTL, _INTL_H]].sum() > 0.99 and holdings[[_INTL, _INTL_H]].sum() > 0.99:
                    holdings = holdings * (1.0 + mret.loc[date])
                    s = holdings.sum()
                    holdings = holdings / s if s > 0 else target.copy()
                else:
                    holdings = target.copy()

            B.loc[date] = holdings
            prev_risk_on = risk_on

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        first_active = (monthly_weights.sum(axis=1) > 1e-12).idxmax()
        px = prices_daily[self.investable].loc[first_active:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = (
            monthly_weights.reindex(combined_index)
            .ffill()
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )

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

    mode = "globalnav_base"
    cfg = GLOBALNAV_MODE_REGISTRY[mode]
    tickers = list(cfg["tickers"].values())

    print(f"\n>>> Running: {mode}")
    prices = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = DMSGlobalNav.from_registry(mode)
    res = algo.run(prices)

    # Runner convention: B_d[t] = weights decided at close t, so the
    # one-day execution lag applies via shift(1). (Fixed 2026-10-13;
    # the pre-fix main() relied on run_daily_direct's inner shift.)
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + rets).cumprod()
    first = (res.B.sum(axis=1) > 1e-12).idxmax()
    equity = equity.loc[first:]
    stats = compute_stats(equity)
    print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
    print(
        f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
        f"$1 -> ${equity.iloc[-1]:.2f}"
    )
    Bm = res.B.groupby(res.B.index.to_period("M")).tail(1)
    print("  holdings (months):", Bm.idxmax(axis=1).value_counts().to_dict())
    off = int(
        (
            Bm[[cfg["tickers"]["defense_long"], cfg["tickers"]["defense_mid"], cfg["tickers"]["cash"]]].sum(axis=1)
            > 0.5
        ).sum()
    )
    print(f"  risk-off months: {off} / {len(Bm)}")


if __name__ == "__main__":
    main()
