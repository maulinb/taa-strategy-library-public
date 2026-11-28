#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DMS LT GAIN+ / LT GAIN++ (Dual Momentum Systems)
------------------------------------------------
Randy Harris / Dual Momentum Systems. Single-asset U.S. momentum
(IWB vs cash) with a Treasury Duration Limiter for defense and a
Smart Leverage overlay that substitutes leveraged S&P 500 ETFs
during post-drawdown recoveries.

Base (all modes): monthly month-end signals apply to the following
month. Weighted momentum = 25% * 1m + 25% * 3m + 50% * 6m of total
return. Risk On (100% IWB) iff WM(IWB) > WM(BIL); else Risk Off
(Treasuries via the Treasury Duration Limiter). Always 100% in a
single ETF.

Smart Leverage state machine (per DMS):
  DORMANT -> ARMED when IWB closes a month >= trigger below its
    highest prior month-end close.
  ARMED -> DEPLOYED in the first LATER month where the strategy is
    Risk On (momentum has turned back up); the equity leg is then
    held via SSO (2x, "+"/200) or UPRO (3x, "++"/300) instead of IWB.
    Arm and deploy can never happen in the same month.
  DEPLOYED ends on (a) momentum turning (WM(BIL) >= WM(IWB), i.e.
    any Risk Off month -> defensive), or (b) the deploy cap
    (12m older / 13m current -> revert to unleveraged IWB). The
    module then resets and the arming drawdown is SPENT: only a
    fresh trigger-sized drawdown from a NEW peak can re-arm.

VERSIONS (never blended):
  *_15pct  -- older DMS decks: 15% drawdown trigger, 12-month deploy
    cap, defensive = TLT, or VGSH once the (momentum) TDL fires.
  *_10pct  -- current docs (LT Gain 200 / LT Gain 300): 10% drawdown
    trigger, 13-month deploy cap, momentum TDL, defensive = EDV
    first month -> TLT -> short leg (TMF first month for the 300
    variant), short leg locked for the rest of the episode.

TDL NOTE: the older page text describes the TDL as yield-curve
dependent (30Y-5Y < 1%), but that construction had a documented
2-month lifespan (Mar-May 2022). DMS replaced it with the
momentum sign test in May 2022 ("The reporting deck for May will
be complete with the updated TDL"), and the 04/30/2024 validation
deck was computed with the momentum-TDL engine -- which also
validates materially closer on 5Y/3Y/MaxDD. All four modes therefore
use the momentum TDL; only the trigger, deploy cap, and defensive
legs differ between the 15% and 10% versions.

CITATIONS:
  - DMS, "LT Gain 200" (current 10%-trigger 2x spec):
    https://dualmomentumsystems.com/strategies/lt-gain-200
  - DMS, "LT Gain 300" (current 10%-trigger 3x spec):
    https://dualmomentumsystems.com/strategies/lt-gain-300
  - DMS, "LT Gain" (base rules + TDL ladder):
    https://dualmomentumsystems.com/strategies/lt-gain
  - DMS strategies index:
    https://www.dualmomentumsystems.com/strategies/
  - DMS, "Triad 135" (Smart Leverage state-machine spec):
    https://dualmomentumsystems.com/strategies/triad-135
  - DMS, "TDL and the Triad Trio" (momentum-based TDL):
    https://dualmomentumsystems.com/?post=tdl-and-the-triad-trio
  - DMS reporting archive, March 2022 (yield-curve TDL):
    https://www.dualmomentumsystems.com/reporting/files/archive-march-2022.html
  - DMS archived deck, March 2022 (with TDL):
    http://dualmomentumsystems.com/resources/DMS-Strategies-2022-March-with-TDL.pdf

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 8 monthly observations exist.
  - Yahoo's VGSH history starts 2009-11-23, so the 15% modes'
    real-ticker backtest begins 2010-07-01.
  - DMS's published figures are computed from MONTHLY total returns;
    MaxDD comparisons below use month-end equity (daily MaxDD is
    deeper, esp. for the 300 variant's TMF first-defensive-month in
    Mar 2020: -43.8% intra-month vs +11.9% for the month).
  - Older-deck validation anchors (results through 04/30/2024):
    LT Gain+  10Y 11.98% / 5Y 15.45% / 3Y 2.58%, MaxDD -26.32%,
    avg leverage 123%; LT Gain++ 10Y 14.78% / 5Y 21.11% /
    3Y 1.22%, MaxDD -31.24%, avg leverage 145%.
  - Current-docs anchors (Jan 1980 -> Oct 2026, net of friction,
    synthetic proxy data pre-inception): LT Gain 200 CAGR 16.0% /
    MaxDD -24.1%; LT Gain 300 CAGR 20.3% / MaxDD -31.9%.

ASSUMPTIONS (flagged):
  - A1: older decks say only "positive momentum" for the equity
    test; implemented as the current standardized weighted measure
    (25/25/50 over 1/3/6m) vs BIL for all four modes.
  - A2: older deploy cap = 12 months ("up to 1 full year"); current
    = 13 months (documented LTCG-boundary refinement).
  - A3: TDL pairing -- all four modes use the momentum sign-test
    TDL (see TDL NOTE above). The older page text describes a
    yield-curve TDL, but that construction is documented as a
    2-month interim (Mar-May 2022); the validation deck
    (04/30/2024) was computed with the momentum-TDL engine.
  - A4: 15% "++" defensive long leg = TLT (strategy-card components
    are explicit; the description text says "extended duration",
    which could mean EDV).
  - A5: 10% short leg = BIL (current docs say BOXX; BIL is the live
    T-bill equivalent -- BOXX only exists from Dec 2022).
  - A6: momentum-TDL sign test evaluated on TLT's weighted momentum.
  - A7: arm/deploy same-month prohibition applied to all four modes
    (explicit only in the current docs).
  - A8: "highest prior month-end close" = expanding max excluding
    the current month.

SOURCE:
  - Saved: docs/literature/web/dmsltgain-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Paper/site: Dual Momentum Systems (Randy Harris) — "LT Gain 200",
    "LT Gain 300", "LT Gain", "Triad 135" (Smart Leverage spec) pages,
    dualmomentumsystems.com; 2022-03 and 2024-04 reporting decks.
  - Status: labeled reconstruction from public pages/decks (no published
    paper; DMS withholds some construction detail).
  - What we implemented: 4 modes (15% trigger/12m cap older spec;
    10% trigger/13m cap current spec); 25/25/50 1m/3m/6m weighted
    momentum IWB vs BIL; momentum-TDL defensive ladder; Smart Leverage
    state machine (arm on trigger drawdown, deploy on defensive->equity
    transition, spent-peak reset, deploy cap).
  - Deviations: momentum TDL for ALL modes (the yield-curve TDL was a
    documented 2-month interim, Mar-May 2022); BIL stands in for BOXX
    (Dec 2022 inception); TDL sign test on TLT weighted momentum (A6).
  - Validation (older decks, thru 04/30/2024, monthly): 15% modes within
    0.1-1.0pp of DMS deck figures (10Y 11.60% vs 11.98%, MaxDD -25.64%
    vs -26.32%); LT Gain 300 18.56%/0.70/-43.82% daily (2010->2026-10-12)
    vs DMS 20.3%/-31.9% (Jan 1980->Oct 2026, synthetic pre-inception —
    window-driven; daily MaxDD is the Mar-2020 TMF intra-month spike).
    (The "16.82%/-18.20% vs 17.7%/-17.8%" figures previously here were
    Triad++'s validation pasted in by mistake — corrected 2026-10-12.)
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.
  - 2026-10-12 fix: the momentum-TDL one-way lock is now enforced
    (defensive_pick returns the short leg whenever tdl_fired; the flag
    previously existed with lock-clearing semantics but was never read,
    so the TDL was re-evaluated monthly instead of locking per
    episode). Before -> after on 2008/2010->2026-10-12, yfinance:
    15pct 14.57%->14.45%, ++15pct 16.94%->16.83%, 10pct 16.81%->16.69%,
    ++10pct 18.69%->18.56% (Sharpe/MaxDD essentially unchanged;
    short-leg months 20->23). Small cost, correct spec.

ALGORITHM INTUITION:
  Single-asset dual momentum (IWB vs BIL) with a Treasury Duration
  Limiter for defense. Smart Leverage is a convexity bet: 2x/3x equity
  exposure is held ONLY after a deep drawdown AND a momentum recovery,
  so leverage rides the rebound leg, never the crash leg. The deploy
  cap and spent-peak reset keep it episodic, not permanent leverage.

WHEN IT WORKS:
  Deep V-shaped drawdowns followed by sharp recoveries (the Smart
  Leverage deployment window); prolonged equity uptrends where it
  simply holds IWB.

WHEN IT DOESN'T:
  Grinding bears with repeated momentum whipsaws (deploy cap forces
  de-leverage mid-recovery); 2022-style regimes where the defensive
  leg (TLT/EDV) falls alongside equities — the TDL locks short
  duration but duration still bleeds.

PAPER-UNIQUE ITEMS:
  25/25/50 1m/3m/6m momentum weighting (not 12-1); arm and deploy can
  never occur in the same month (A7); the arming drawdown is SPENT
  after a deploy — only a fresh trigger-sized drawdown from a NEW peak
  re-arms; TDL defensive-leg choice locks one-way per defensive
  episode; 13-month deploy cap (current) vs 12-month (older decks).

DRAWDOWN ANATOMY:
  - Episode: 2022 rising-rate bear [needs review — no measured episode
    on file for this implementation]
    Mechanism (expected): defensive TLT/EDV leg drew down with
    equities; momentum TDL would lock short duration, muting but not
    erasing the bond loss.
  - Episode: Mar 2020 COVID crash [needs review]
    Mechanism (expected): fast exit to defense on momentum turn; Smart
    Leverage arming on the trigger drawdown, deployment on recovery.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: batch-4 validation notes (Oct 9 2026 session)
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
    "yahoo": ["BIL", "EDV", "IWB", "SSO", "TLT", "TMF", "UPRO", "VGSH"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DMS LT GAIN MODE REGISTRY
# ============================================================
DMS_LTGAIN_MODE_REGISTRY = {
    # ---- Older DMS decks: 15% drawdown trigger ----------------
    "lt_gain_plus_15pct": {
        "label": "DMS LT Gain+ (older decks: 15% trigger)",
        "tickers": {
            "equity": "IWB",  # equity leg (drawdown trigger + risk-on)
            "cash": "BIL",  # absolute-momentum benchmark
            "leveraged": "SSO",  # 2x deployment on Smart Leverage
            "def_first": "TLT",  # defensive leg, episode start
            "def_long": "TLT",  # defensive leg, episode tail
            "def_short": "VGSH",  # short-duration TDL fallback
        },
        "trigger": 0.15,
        "deploy_cap": 12,
        "tdl": "momentum",
        "yield_long": None,
        "yield_short": None,
        "citation": (
            "DMS LT Gain+ deck (results through 04/30/2024): 15%+ "
            "month-end Russell 1000 drawdown -> 2x S&P 500 (SSO) for "
            "up to 1 year; TLT, or VGSH with Treasury Duration Limiter"
        ),
    },
    "lt_gain_plusplus_15pct": {
        "label": "DMS LT Gain++ (older decks: 15% trigger)",
        "tickers": {
            "equity": "IWB",  # equity leg (drawdown trigger + risk-on)
            "cash": "BIL",  # absolute-momentum benchmark
            "leveraged": "UPRO",  # 3x deployment on Smart Leverage
            "def_first": "TLT",  # defensive leg, episode start
            "def_long": "TLT",  # defensive leg, episode tail
            "def_short": "VGSH",  # short-duration TDL fallback
        },
        "trigger": 0.15,
        "deploy_cap": 12,
        "tdl": "momentum",
        "yield_long": None,
        "yield_short": None,
        "citation": (
            "DMS LT Gain++ deck (results through 04/30/2024): 15%+ "
            "month-end Russell 1000 drawdown -> 3x S&P 500 (UPRO) for "
            "up to 1 year; TLT, or VGSH with Treasury Duration Limiter"
        ),
    },
    # ---- Current docs: 10% drawdown trigger -------------------
    "lt_gain_plus_10pct": {
        "label": "DMS LT Gain 200 (current docs: 10% trigger)",
        "tickers": {
            "equity": "IWB",  # equity leg (drawdown trigger + risk-on)
            "cash": "BIL",  # absolute-momentum benchmark
            "leveraged": "SSO",  # 2x deployment on Smart Leverage
            "def_first": "EDV",  # defensive leg, episode start
            "def_long": "TLT",  # defensive leg, episode tail
            "def_short": "BIL",  # short-duration TDL fallback
        },
        "trigger": 0.10,
        "deploy_cap": 13,
        "tdl": "momentum",
        "yield_long": None,
        "yield_short": None,
        "citation": (
            "DMS LT Gain 200 page: 10%+ month-end drawdown arms Smart "
            "Leverage; deploys SSO on Risk On; exits on momentum turn "
            "/ Risk Off / 13-month cap; TDL: EDV -> TLT -> short, locked"
        ),
    },
    "lt_gain_plusplus_10pct": {
        "label": "DMS LT Gain 300 (current docs: 10% trigger)",
        "tickers": {
            "equity": "IWB",  # equity leg (drawdown trigger + risk-on)
            "cash": "BIL",  # absolute-momentum benchmark
            "leveraged": "UPRO",  # 3x deployment on Smart Leverage
            "def_first": "TMF",  # defensive leg, episode start
            "def_long": "TLT",  # defensive leg, episode tail
            "def_short": "BIL",  # short-duration TDL fallback
        },
        "trigger": 0.10,
        "deploy_cap": 13,
        "tdl": "momentum",
        "yield_long": None,
        "yield_short": None,
        "citation": (
            "DMS LT Gain 300 page: 10%+ month-end drawdown arms Smart "
            "Leverage; deploys UPRO on Risk On; exits on momentum turn "
            "/ Risk Off / 13-month cap; TDL: TMF -> TLT -> short, locked"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "DMSLTGain": ["lt_gain_plus_15pct", "lt_gain_plusplus_15pct", "lt_gain_plus_10pct", "lt_gain_plusplus_10pct"],
}


# ============================================================
# DMS LT GAIN
# ============================================================
class DMSLTGain(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSLTGain":
        key = mode.lower()

        if key not in DMS_LTGAIN_MODE_REGISTRY:
            raise ValueError(f"Unknown DMS LT Gain registry mode: {mode}")

        cfg = DMS_LTGAIN_MODE_REGISTRY[key].copy()

        return DMSLTGain(
            trigger=kwargs.pop("trigger", cfg["trigger"]),
            deploy_cap=kwargs.pop("deploy_cap", cfg["deploy_cap"]),
            tdl=kwargs.pop("tdl", cfg["tdl"]),
            yield_long=kwargs.pop("yield_long", cfg["yield_long"]),
            yield_short=kwargs.pop("yield_short", cfg["yield_short"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        trigger=0.10,
        deploy_cap=13,
        tdl="momentum",
        yield_long=None,
        yield_short=None,
        mode="lt_gain_plus_10pct",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=8, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.leveraged = tickers["leveraged"]
        self.def_first = tickers["def_first"]
        self.def_long = tickers["def_long"]
        self.def_short = tickers["def_short"]

        self.trigger = float(trigger)
        self.deploy_cap = int(deploy_cap)
        self.tdl = tdl
        self.yield_long = yield_long
        self.yield_short = yield_short
        self.mode = mode

        hold = [self.equity, self.cash, self.leveraged, self.def_first, self.def_long, self.def_short]
        self.investable = sorted(set(hold))
        extra = [t for t in (self.yield_long, self.yield_short) if t]
        self.all_assets = sorted(set(self.investable + extra))
        self._start_date = None
        self._monthly_holdings = None  # diagnostic: ticker per signal month

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need_months = 8  # 7 closes for 6m momentum + signal at the 8th
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            monthly = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(monthly) < need_months:
                raise ValueError(f"{asset} has only {len(monthly)} monthly observations; {need_months} required.")
            valid_dates.append(monthly.index[need_months - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1).sort_index()
        dates = prices_m.index
        n = len(dates)

        r1 = prices_m.pct_change()
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)

        def wm(tkr):
            return (0.25 * r1[tkr] + 0.25 * r3[tkr] + 0.50 * r6[tkr]).to_numpy()

        wm_eq = wm(self.equity)
        wm_cash = wm(self.cash)
        wm_lt = wm(self.def_long)

        eq_close = prices_m[self.equity].to_numpy()

        B = pd.DataFrame(np.nan, index=dates, columns=self.investable)
        holdings = {}  # signal month -> ticker held next month

        # Smart Leverage state machine.
        DORMANT, ARMED, DEPLOYED = 0, 1, 2
        state = DORMANT
        armed_idx = -1
        trigger_peak = np.nan
        spent_peak = -np.inf
        deployed_n = 0
        tdl_fired = False
        prev_risk_on = True

        col = {t: B.columns.get_loc(t) for t in self.investable}

        for i in range(n):
            if i < 7:
                continue  # warmup: need 7 closes for 6m momentum
            if np.isnan(wm_eq[i]) or np.isnan(wm_cash[i]):
                continue

            risk_on = bool(wm_eq[i] > wm_cash[i])

            # Drawdown vs highest PRIOR month-end close (A8).
            peak = np.nanmax(eq_close[:i])
            dd = eq_close[i] / peak - 1.0

            # ---- defensive-leg picker (base rule) ----
            def defensive_pick(tdl_fired=tdl_fired, i=i, prev_risk_on=prev_risk_on):
                # Momentum TDL: sign test on long Treasuries; ONE-WAY LOCK
                # per defensive episode — once the TDL fires short, the
                # short leg is held for the rest of the episode (the lock
                # clears on Risk On). (The tdl_fired flag existed with
                # lock-clearing semantics but was never read to enforce
                # the lock; fixed 2026-10-12.)
                if tdl_fired:
                    return self.def_short, True
                if wm_lt[i] < 0:
                    return self.def_short, True
                first = prev_risk_on
                return (self.def_first if first else self.def_long), False

            holding = None
            if state == DORMANT:
                if dd <= -self.trigger and peak > spent_peak:
                    state = ARMED
                    armed_idx = i
                    trigger_peak = peak
                if risk_on:
                    holding = self.equity
                else:
                    holding, fired = defensive_pick()
                    tdl_fired = tdl_fired or fired
            elif state == ARMED:
                if i > armed_idx and risk_on:
                    # Deploy: substitute leveraged ETF for the equity leg.
                    state = DEPLOYED
                    deployed_n = 1
                    holding = self.leveraged
                elif risk_on:
                    holding = self.equity
                else:
                    holding, fired = defensive_pick()
                    tdl_fired = tdl_fired or fired
            else:  # DEPLOYED
                if not risk_on:
                    # Momentum turned / Risk Off: exit with the sleeve.
                    state = DORMANT
                    spent_peak = trigger_peak
                    deployed_n = 0
                    holding, fired = defensive_pick()
                    tdl_fired = tdl_fired or fired
                else:
                    deployed_n += 1  # counts the upcoming holding month
                    if deployed_n > self.deploy_cap:
                        # Cap reached: sell, lock in gains, revert to IWB.
                        state = DORMANT
                        spent_peak = trigger_peak
                        deployed_n = 0
                        holding = self.equity
                    else:
                        holding = self.leveraged

            B.iloc[i, col[holding]] = 1.0
            holdings[dates[i]] = holding

            if risk_on:
                tdl_fired = False  # lock clears on Risk On
            prev_risk_on = risk_on

        self._monthly_holdings = pd.Series(holdings)

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly DMS LT Gain weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
        # A decided month holds 0 in every unlisted column; otherwise the
        # ffill below carries last month's weights into it (sum > 1).
        _decided = monthly_weights.notna().any(axis=1)
        monthly_weights = monthly_weights.copy()
        monthly_weights.loc[_decided] = monthly_weights.loc[_decided].fillna(0.0)

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily DMS LT Gain weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def _mode_universe(mode: str):
    cfg = DMS_LTGAIN_MODE_REGISTRY[mode]
    t = cfg["tickers"]
    tickers = [t["equity"], t["cash"], t["leveraged"], t["def_first"], t["def_long"], t["def_short"]]
    if cfg["yield_long"]:
        tickers += [cfg["yield_long"], cfg["yield_short"]]
    return sorted(set(tickers))


def main():
    from utils_plotting import compute_stats

    for mode in ("lt_gain_plus_15pct", "lt_gain_plusplus_15pct", "lt_gain_plus_10pct", "lt_gain_plusplus_10pct"):
        cfg = DMS_LTGAIN_MODE_REGISTRY[mode]
        universe = _mode_universe(mode)

        print(f"\n>>> Running: {mode}  ({cfg['label']})")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = DMSLTGain.from_registry(mode)
        res = algo.run(prices)

        # ---- structural checks ----
        active = res.B.sum(axis=1) > 1e-12
        assert active.any(), "no active weights produced"
        first_active = active[active].index[0]
        first_w = res.B.loc[first_active]
        assert abs(first_w.sum() - 1.0) < 1e-9, "first active weights != 1.0"
        assert (res.B.loc[active].sum(axis=1).sub(1.0).abs() < 1e-6).all()

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        # Monthly MaxDD (DMS's decks are computed from monthly returns).
        eq_m = equity.dropna(how="all").groupby(equity.dropna(how="all").index.to_period("M")).tail(1)
        mdd_m = (eq_m / eq_m.cummax() - 1).min()
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} (monthly: {mdd_m:.2%}) | "
            f"Vol: {stats['Vol']:.2%}"
        )

        # ---- diagnostics: deployments + avg leverage ----
        hold = algo._monthly_holdings
        lev = cfg["tickers"]["leveraged"]
        is_lev = hold == lev
        episodes = int(((is_lev) & (~is_lev.shift(1, fill_value=False))).sum())
        lev_share = is_lev.mean()
        lev_factor = {"SSO": 2.0, "UPRO": 3.0}[lev]
        avg_lev = 1.0 + (lev_factor - 1.0) * lev_share
        print(
            f"Leveraged months: {lev_share:.1%} over {len(hold)} signal "
            f"months; deployment episodes: {episodes}; "
            f"avg notional leverage: {avg_lev:.0%}"
        )

        # ---- deck-window comparison (older-deck modes) ----
        if mode.endswith("_15pct"):
            cut = equity.loc[:"2024-04-30"]
            for yrs, tag in ((10, "10Y"), (5, "5Y"), (3, "3Y"), (1, "1Y")):
                sub = cut.loc[cut.index >= cut.index[-1] - pd.DateOffset(years=yrs)]
                s = compute_stats(sub)
                print(f"  through 2024-04-30 {tag}: CAGR {s['CAGR']:.2%} | MaxDD {s['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
