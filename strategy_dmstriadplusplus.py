#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DMS TRIAD / TRIAD 135 / TRIAD++ (Dual Momentum Systems)
---------------------------------------------------------
Randy Harris / Dual Momentum Systems. Current Triad specification
(dualmomentumsystems.com/strategies/triad/, retrieved Oct 2026) plus the
Smart Leverage overlay documented in the 2022-05-07 "TDL and the Triad
Trio" blog post.

BASE TRIAD (mode "triad") — three sleeves, each with its own momentum
signal and its own exit to safety:
  Sleeve 1 — Real Assets (nominal 30%): stronger of gold (SGOL) vs broad
      commodities (PDBC) on trailing 6-month return; the winner must also
      clear its own 8-month trend line, else the sleeve goes to IEF.
  Sleeve 2 — U.S. Large Cap (nominal 35%): IWB while above its 8-month
      trend line; when the trend test fails the sleeve goes to EDV for
      the first defensive month, then IEF from the second month on.
  Sleeve 3 — Secondary Growth & Diversifiers (nominal 35%): strongest of
      VXUS / IWS / DBMF / CLSE on trailing 6-month return; the winner must
      clear its 8-month trend line, else IEF.
The 30/35/35 split is NOMINAL: sleeves compound independently ("winners
are allowed to run") and the whole portfolio resets to 30/35/35 only when
a sleeve drifts more than 5 percentage points from its nominal weight.

SMART LEVERAGE (modes "triad_135" and "triad_plusplus"):
  Track IWB month-end drawdown from its running high. A month-end
  drawdown of 15% or larger ARMS Smart Leverage. It DEPLOYS only when the
  U.S. large-cap sleeve's momentum genuinely turns back up
  (defensive -> equities transition): the sleeve then buys SSO (2X,
  triad_135) or UPRO (3X, triad_plusplus) instead of IWB — up to 135% /
  170% total notional exposure. The leveraged position is held until a
  natural change (sleeve goes defensive again) or a hard 12-month time
  limit, at which point it de-leverages into IWB. Sleeves 1 and 3 are
  never leveraged.
  Naming history: the 2022 blog called these Triad+ (2X) and Triad++
  (3X); the current site names are Triad 135 and Triad 170 — the
  "triad_plusplus" mode here IS the current Triad 170.

CITATIONS:
  - Dual Momentum Systems, "Triad: Momentum Alternative to 60/40":
    https://dualmomentumsystems.com/strategies/triad/
    (Jan 1980-Oct 2026, net of trading friction: Triad +15.3% CAGR /
    -13.8% MaxDD / 1.11 MAR; Triad 135 +16.3% / -14.8% / 1.10;
    Triad 170 +17.7% / -17.8% / 0.99; S&P 500 +12.0% / -51.0%.
    Smart Leverage "deployed in about a quarter of all months, in 19
    separate episodes averaging around eight months each.")
  - Dual Momentum Systems blog, "TDL and the Triad Trio" (2022-05-07):
    https://dualmomentumsystems.com/blog/2022-05-07-tdl-and-the-triad-trio
    (documents the 15% Russell 1000 drawdown trigger, deploy-on-re-entry
    into 2X/3X S&P 500, hold-until-natural-change up to 1 year then
    de-leverage into the Russell 1000; Triad++ = 3X on the equity sleeve,
    "166% max leverage" under the old 2/6 sleeve sizing.)

NOTES:
  - Month-end signals apply to the following month (no lookahead); the
    daily frame is built with the library-standard ffill() (Convention A:
    B_d[t] = weights decided at close t, unshifted — the runner applies
    the one-day execution lag).
  - No weights are emitted before 8 monthly observations exist for every
    core ticker (IWB, IWS, SGOL, IEF, EDV); the runner trims the warmup.
  - Sleeve 1 runs gold-only before PDBC inception (Nov 2014) — mirrors
    DMS's own history (Triad launched gold-only; commodities added 2022).
    Sleeve 3 candidates are gated on 8 months of data each.
  - The Smart Leverage state machine (IWB running high / armed /
    deployed) runs from the first date IWB has 8 month-ends, so 2008-09
    transitions are observed even though weight emission starts later.
  - Defensive ffill (2026-10-15, audit ticket #234): _compute_monthly_weights
    forward-fills the daily price frame so a NaN month-end price cannot
    NaN-poison the sleeve-drift update (sticky: every later month stays
    NaN); the monthly weight-sum guard is NaN-aware. No-op on clean data.
  - The older BestFolio-spec Triad (7m SMA, 4 fixed sleeves) lives in
    strategy_dms_triad.py and is a different, superseded specification.

ASSUMPTIONS (flagged):
  - A1: "eight-month trend line" = 8-month simple moving average of
    month-end closes; strictly above (close > SMA8) counts as passing.
  - A2: "trailing six-month return" = P(t)/P(t-6) - 1 on month-end closes.
  - A3: 15% trigger = month-end drawdown <= -15.0% ("15% or larger").
  - A4: "deploys only if momentum has genuinely turned back up" = the
    equity sleeve's own defensive->equities signal transition while armed.
  - A5: 12-month cap = 12 monthly holding periods, then de-leverage to IWB
    even if the sleeve stays in equities; no redeploy without a fresh
    defensive->equities transition.
  - A6: VXUS's "currency-hedged sibling" is not modeled (pairing rule
    unspecified); VXUS alone.
  - A7: guardrail = strict > 5pp absolute drift of any sleeve vs nominal.
  - A8: the leveraged ticker must print a valid month-end close to
    deploy; otherwise the sleeve holds IWB and stays armed.

SOURCE:
  - Saved: docs/literature/web/dmstriadplusplus-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Paper/site: Dual Momentum Systems (Randy Harris) — "Triad" page
    (dualmomentumsystems.com/strategies/triad/, retrieved Oct 2026) and
    2022-05-07 blog "TDL and the Triad Trio" (Smart Leverage spec).
  - Status: labeled reconstruction from public pages (no published
    paper; some construction detail withheld by DMS).
  - What we implemented: base Triad (30/35/35 sleeves; 6m selection;
    8m trend; IEF fallback; 5pp guardrail reset) + Smart Leverage on
    the equity sleeve (triad_135 = 2x SSO, triad_plusplus = 3x UPRO =
    current "Triad 170").
  - Deviations: VXUS currency-hedged sibling not modeled (A6); sleeve
    1 gold-only before PDBC inception (Nov 2014).
  - Validation: Smart Leverage deployment matches DMS stats (~25% of
    months, 19 episodes, ~8mo avg); ++ mode 16.82% CAGR / -18.20%
    MaxDD vs DMS 17.7% / -17.8%. DMS cards (Jan 1980-Oct 2026): Triad
    +15.3% / -13.8% / 1.11 MAR; Triad 135 +16.3% / -14.8% / 1.10;
    Triad 170 +17.7% / -17.8% / 0.99.

ALGORITHM INTUITION:
  Three specialized sleeves (real assets, US large cap, secondary
  growth) each run their own momentum/trend timing, so the portfolio
  is always positioned in whatever sleeve's regime is working. Sleeves
  compound independently ("winners run"); the 5pp guardrail only
  rebalances when drift gets extreme. Smart Leverage adds convexity:
  2x/3x on the equity sleeve only after a 15% drawdown arms it and
  momentum turns back up.

WHEN IT WORKS:
  Dispersed regimes where sleeves take turns (commodities 2021-22,
  equities 2019-21); V-shaped equity recoveries where Smart Leverage
  deploys into the rebound.

WHEN IT DOESN'T:
  Correlated crashes where all three sleeves fail their trend tests
  at once (sleeves pile into IEF together — concentration, not
  diversification); 2022-style bond failures (IEF fallback bleeds).

PAPER-UNIQUE ITEMS:
  30/35/35 NOMINAL sleeve split with buy-and-hold drift between
  guardrail resets (not monthly rebalancing); EDV-first-month then IEF
  equity-sleeve defense ladder; deploy requires a defensive->equity
  transition (not just any risk-on month); 12-month hard time limit
  on leverage, then de-leverage into IWB; naming: this file's
  "triad_plusplus" = current site "Triad 170".

DRAWDOWN ANATOMY:
  - Episode: 2022 [needs review — no measured episode on file]
    Mechanism (expected): bond sleeve (IEF fallback) failed as
    diversifier; equity sleeve whipsawed around its 8m trend.
  - Episode: Mar 2020 [needs review]
    Mechanism (expected): sleeves exited to IEF on trend breaks;
    Smart Leverage armed on the IWB drawdown, deployed on re-entry.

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
    "yahoo": [
        "CLSE",
        "DBMF",
        "EDV",
        "IEF",
        "IWB",
        "IWS",
        "PDBC",
        "SGOL",
        "SPY",
        "SSO",
        "UPRO",
        "VXUS",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "triad": {
        "label": "DMS Triad (base, current spec)",
        "tickers": {
            "equity": "IWB",  # equity anchor: drawdown trigger + trend + risk-on
            "def_first": "EDV",  # defensive leg, first risk-off month
            "def_safe": "IEF",  # defensive fallback
            "lev": None,  # no Smart Leverage in base mode
        },
        "leverage_multiple": 0,
        "citation": "dualmomentumsystems.com/strategies/triad/",
    },
    "triad_135": {
        "label": "DMS Triad 135 (Smart Leverage 2X SSO)",
        "tickers": {
            "equity": "IWB",  # equity anchor: drawdown trigger + trend + risk-on
            "def_first": "EDV",  # defensive leg, first risk-off month
            "def_safe": "IEF",  # defensive fallback
            "lev": "SSO",  # 2x Smart Leverage deployment
        },
        "leverage_multiple": 2,
        "citation": ("dualmomentumsystems.com/strategies/triad/ + 2022-05-07 blog (15% trigger)"),
    },
    "triad_plusplus": {
        "label": "DMS Triad++ = Triad 170 (Smart Leverage 3X UPRO)",
        "tickers": {
            "equity": "IWB",  # equity anchor: drawdown trigger + trend + risk-on
            "def_first": "EDV",  # defensive leg, first risk-off month
            "def_safe": "IEF",  # defensive fallback
            "lev": "UPRO",  # 3x Smart Leverage deployment
        },
        "leverage_multiple": 3,
        "citation": ("dualmomentumsystems.com/strategies/triad/ + 2022-05-07 blog (15% trigger)"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMSTriadPlusPlus": ["triad", "triad_135", "triad_plusplus"]}


# ============================================================
# DMS TRIAD++
# ============================================================
class DMSTriadPlusPlus(Algo):
    """DMS Triad (current spec) with optional Smart Leverage overlay."""

    PRICE_TYPE = "absolute"

    # Ticker literals as class attributes so the central runner's
    # tickers_from_source() discovers them.
    CORE = ["IWB", "IWS", "SGOL", "IEF", "EDV"]
    S1_CANDS = ["SGOL", "PDBC"]
    S3_CANDS = ["VXUS", "IWS", "DBMF", "CLSE"]
    LEV_TICKERS = ["SSO", "UPRO"]

    NOMINAL = [0.30, 0.35, 0.35]  # sleeves 1 / 2 / 3
    GUARDRAIL_PP = 0.05
    TREND_MONTHS = 8
    SELECT_MONTHS = 6
    DD_TRIGGER = 0.15
    MAX_LEV_MONTHS = 12

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSTriadPlusPlus":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown DMS Triad++ registry mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return DMSTriadPlusPlus(
            leverage_multiple=kwargs.pop("leverage_multiple", cfg["leverage_multiple"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, leverage_multiple=0, mode="triad", config=None, **kwargs):
        super().__init__(min_history_months=8, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.def_first = tickers["def_first"]
        self.def_safe = tickers["def_safe"]
        self.lev_ticker = tickers["lev"]
        self.leverage_multiple = int(leverage_multiple)
        self.mode = mode

        self.core = list(self.CORE)
        self.s1_cands = list(self.S1_CANDS)
        self.s3_cands = list(self.S3_CANDS)
        self.nominal = list(self.NOMINAL)
        self.guardrail_pp = float(self.GUARDRAIL_PP)
        self.dd_trigger = float(self.DD_TRIGGER)
        self.max_lev_months = int(self.MAX_LEV_MONTHS)

        self.investable = sorted(set(self.core + self.s1_cands + self.s3_cands + self.LEV_TICKERS))
        self._start_date = None
        self._diag = {}

    # --------------------------------------------------------
    # VALID START DATE (first signal date)
    # --------------------------------------------------------
    def _first_signal_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        need = self.TREND_MONTHS
        dates = []
        for a in self.core:
            s = prices_daily[a].dropna()
            if s.empty:
                raise ValueError(f"{a}: no price data")
            m = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(m) < need:
                raise ValueError(f"{a} has only {len(m)} monthly observations; {need} required.")
            dates.append(m.index[need - 1])
        return max(dates)

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        return self._first_signal_date(prices_daily)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signals at month-end t apply to month t+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily.reindex(columns=self.investable)
        # Defensive ffill (mirrors the runner loader, which forward-fills NaN
        # prices before the strategy sees them). Without this, a NaN
        # month-end price NaN-poisons the sleeve-drift update below
        # (sleeve_vals *= NaN ratio -> all wts NaN -> NaN cells in B),
        # and the poison is sticky: every later month stays NaN. On clean
        # data this is a no-op. Leading (pre-inception) NaNs are untouched,
        # so inception gating is unaffected.
        px = px.ffill()
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1).sort_index()

        sma8 = prices_m.rolling(self.TREND_MONTHS).mean()
        ret6 = prices_m / prices_m.shift(self.SELECT_MONTHS) - 1.0

        t0 = self._first_signal_date(prices_daily)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        # --- Smart Leverage state (runs from first IWB signal date) ---
        run_high = -np.inf
        armed = False
        deployed = False
        months_held = 0
        eq_prev = None
        def_streak = 0

        # --- sleeve drift state (from first emission date t0) ---
        sleeve_vals = None
        prev_hold = None
        prev_t = None

        n_guardrail = 0
        n_episodes = 0
        dep_months = 0
        lev = self.lev_ticker

        for t in prices_m.index:
            s8 = sma8.loc[t]
            if pd.isna(s8[self.equity]):
                prev_t = t
                continue
            iwb = prices_m[self.equity].loc[t]

            # drawdown vs running high -> arm / disarm
            if iwb > run_high:
                run_high = iwb
            dd = iwb / run_high - 1.0
            if dd <= -self.dd_trigger:  # A3
                armed = True
            elif dd == 0.0:  # new high ends the episode
                armed = False

            eq_now = bool(iwb > s8[self.equity])  # A1
            def_streak = def_streak + 1 if not eq_now else 0

            # equity sleeve holding (with Smart Leverage overlay)
            if eq_now:
                if self.leverage_multiple and eq_prev is False and armed:  # A4
                    if lev in prices_m.columns and not pd.isna(prices_m[lev].loc[t]):
                        deployed = True
                        months_held = 0
                        armed = False
                        n_episodes += 1
                        eq_hold = lev
                    else:
                        eq_hold = self.equity  # A8: stay armed
                elif deployed:
                    months_held += 1
                    if months_held >= self.max_lev_months:  # A5: time-limit exit
                        deployed = False
                        eq_hold = self.equity
                    else:
                        eq_hold = lev
                else:
                    eq_hold = self.equity
            else:
                deployed = False
                months_held = 0
                eq_hold = self.def_first if def_streak == 1 else self.def_safe
            eq_prev = eq_now

            if t < t0:
                prev_t = t
                continue

            # --- sleeve 1: best of SGOL/PDBC on 6m return, 8m trend ---
            s1c = [c for c in self.s1_cands if not pd.isna(s8[c])]
            w1 = max(s1c, key=lambda c: ret6[c].loc[t])  # A2
            h1 = w1 if prices_m[w1].loc[t] > s8[w1] else self.def_safe

            # --- sleeve 3: best of VXUS/IWS/DBMF/CLSE, 8m trend ---
            s3c = [c for c in self.s3_cands if not pd.isna(s8[c])]
            w3 = max(s3c, key=lambda c: ret6[c].loc[t])  # A2
            h3 = w3 if prices_m[w3].loc[t] > s8[w3] else self.def_safe  # A6

            holds = (h1, eq_hold, h3)

            # --- nominal-weight drift + 5pp guardrail reset (A7) ---
            if sleeve_vals is None:
                wts = list(self.nominal)
                sleeve_vals = list(self.nominal)
            else:
                for i, h in enumerate(prev_hold):
                    sleeve_vals[i] *= prices_m[h].loc[t] / prices_m[h].loc[prev_t]
                tot = sum(sleeve_vals)
                wts = [v / tot for v in sleeve_vals]
                if any(abs(w - n) > self.guardrail_pp for w, n in zip(wts, self.nominal, strict=False)):
                    n_guardrail += 1
                    sleeve_vals = [tot * n for n in self.nominal]
                    wts = list(self.nominal)

            for i, h in enumerate(holds):
                B.loc[t, h] += wts[i]

            if deployed and eq_hold == lev:
                dep_months += 1

            prev_hold = holds
            prev_t = t

        self._diag = {"guardrail": n_guardrail, "episodes": n_episodes, "dep_months": dep_months, "t0": t0}

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        # NaN-aware: B.sum skips NaN, so a NaN-poisoned row sums to 0.0 and
        # would silently pass the check above. Any NaN cell in B is a bug
        # (B starts at 0.0 and every emitted row must be complete).
        bad = bad | B.isna().any(axis=1)
        if bad.any():
            raise RuntimeError(f"Monthly DMS Triad++ weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily DMS Triad++ weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Strip only on IWB: its full history is needed for the Smart
        # Leverage running-high drawdown. Other tickers are gated per-date.
        if self.equity not in S.columns:
            raise ValueError("DMSTriadPlusPlus requires IWB in the price frame")
        S_clean, _ = self.strip_until_all_tickers_valid(S[[self.equity]])
        sub = S.loc[S_clean.index].reindex(columns=self.investable)
        return self.run_daily_direct(sub)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    universe = sorted(
        set(
            DMSTriadPlusPlus.CORE
            + DMSTriadPlusPlus.S1_CANDS
            + DMSTriadPlusPlus.S3_CANDS
            + ["IEF", "EDV"]
            + DMSTriadPlusPlus.LEV_TICKERS
        )
    )
    print("Downloading:", ", ".join(universe), flush=True)
    prices = yf.download(universe, start="2000-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()
    prices = prices[prices.index.dayofweek < 5]  # weekday calendar (runner conv.)

    for mode in ["triad", "triad_135", "triad_plusplus"]:
        print(f"\n>>> Running: {mode}", flush=True)
        algo = DMSTriadPlusPlus.from_registry(mode)
        res = algo.run(prices)

        # library-standard return computation (extra shift(1) = runner conv.)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna().loc[first_active:]

        # verify weights sum to 1.0 on every active day
        sums = res.B.sum(axis=1).loc[active]
        assert np.allclose(sums.values, 1.0, atol=1e-6), "weight sums != 1.0"

        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        d = algo._diag
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}",
            flush=True,
        )
        print(
            f"  first signal: {d['t0'].date()} | guardrail resets: {d['guardrail']} | "
            f"smart-lev episodes: {d['episodes']} | lev months: {d['dep_months']}",
            flush=True,
        )

    # SPY buy-and-hold on the same window, for context
    spy = yf.download("SPY", start="2000-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(spy.columns, pd.MultiIndex):
        spy = spy.iloc[:, 0]
    spy = spy.ffill()
    spy = spy[spy.index.dayofweek < 5]
    eq_spy = spy / spy.loc[equity.index[0]]
    eq_spy = eq_spy.loc[equity.index[0] :]
    st = compute_stats(eq_spy)
    print(
        f"\nSPY B&H same window: CAGR: {st['CAGR']:.2%} | Sharpe: {st['Sharpe']:.2f} | MaxDD: {st['MaxDD']:.2%}",
        flush=True,
    )


if __name__ == "__main__":
    main()
