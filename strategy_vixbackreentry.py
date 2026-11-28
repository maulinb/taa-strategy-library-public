#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIX Backwardation-as-Reentry — Maulin's conditional interpretation of
Fassas & Hourvouliades (2019), "VIX Futures as a Market Timing Indicator,"
Journal of Risk and Financial Management 12(3), 113.
DOI: 10.3390/jrfm12030113 (open access).

The paper finds VIX futures backwardation predicts POSITIVE forward S&P 500
returns. A naive reading turns this into an unconditional buy signal — but
Maulin's hypothesis (tested here) is that the edge is CONDITIONAL: backwardation
is a REENTRY signal that only makes sense when a vol-based strategy is ALREADY
defensive after a drop. Backwardation during calm markets means something
different than backwardation after a crash.

This file therefore tests four modes:
  - base:          plain VIX-percentile defense (VIX > 80th pct -> SHY,
                   re-enter only when VIX normalizes). The control.
  - reentry:       same defense, but while defensive re-enter SPY on EITHER
                   VIX normalization OR backwardation (VIX/VIX3M > 1.0).
                   The hypothesis test: peak-fear pricing as the all-clear.
  - reentry_sahm:  same as reentry, but the backwardation override is
                   BLOCKED when the Sahm Rule (labor-market recession
                   indicator) is triggered — panic without economic damage
                   is a buyable washout; a real recession is not. Maulin's
                   refinement: 2008's backwardation fired at peak fear but
                   the bear ground on for five more months; COVID's did not.
  - unconditional: backwardation -> SPY else SHY, ignoring the VIX regime.
                   Expected to fail (sits in cash ~90% of the time).

This file was built at Maulin's direct request ("try create a new strategy
with that concept and see what results you get") AFTER the reentry paper
hunter built strategy_vixbackward.py. The two files share data and the
80th-percentile defensive trigger, but differ in design intent:
  - vixbackward.py tests the paper's finding as published (backwardation as
    a contrarian signal, incl. a combined reentry state machine).
  - THIS file isolates Maulin's conditional interpretation with an explicit
    no-backwardation control (base) so the marginal value of the
    backwardation reentry override is measured cleanly, plus an
    unconditional mode to show why the naive reading fails.
  - NOTE (verified 2026-10-11): this file's `reentry` rule is algebraically
    IDENTICAL to vixbackward.py's `vixback_reentry` (VIX/VIX3M > 1.0 <=>
    VIX3M - VIX < 0); both print 10.84%/0.73/-35.47% on the same window.
    The new contribution here is the `base` control (no override:
    9.83%/0.73/-27.07%), the per-episode reentry-lag analysis, and the
    whipsaw accounting — i.e. the marginal value of the override, which
    vixbackward.py does not isolate.

Do NOT modify strategy_vixterm.py (practitioner synthesis, backwardation ->
defensive) or strategy_vixbackward.py. This is a standalone test.

EXECUTION: month-end signal, applied the next trading day (no lookahead).
Primary backtest uses close-to-close returns with weights shifted one
trading day (same convention as strategy_vixbackward.py, for comparability).
__main__ also runs a full-window true next-open execution check (Yahoo
SPY/SHY opens, 2bp half-turnover cost).

SOURCE:
  - Paper: Fassas, A.P. & Hourvouliades, N.L. (2019). "VIX Futures as a
    Market Timing Indicator." J. Risk Financial Manag. 12(3), 113.
    DOI: 10.3390/jrfm12030113
    - Status: labeled reconstruction of an interpretation, NOT a paper
      replication. The paper itself was read and verified (see
      strategy_vixbackward.py); what is new here is Maulin's CONDITIONAL
      interpretation, which the paper does not state explicitly.
    - What we implemented: month-end VIX/VIX3M ratio > 1.0 as backwardation;
      80th-percentile (expanding, min 252 trading days) VIX defensive
      trigger; state machine with backwardation as the early-reentry
      override; explicit base control and unconditional comparison modes.
    - Deviations from the paper: (1) ratio proxy VIX/VIX3M instead of the
      paper's 7-futures OLS slope beta (no futures history in repo);
      sign-equivalent: ratio > 1.0 <=> VIX3M - VIX < 0; (2) monthly timing
      vs the paper's daily/weekly/quarterly forward-return regressions;
      (3) the defensive 80th-pct trigger is borrowed from Bansal & Stivers
      (2023) as the conventional leg; (4) the conditional framing is
      Maulin's, not the authors'.
    - Validation (2007-07-31 -> 2026-10-09, month-end signal, next-day
      application, SHY defensive leg):
        base          9.83% CAGR / 0.73 Sharpe / -27.07% MaxDD (control)
        reentry      10.84% CAGR / 0.73 Sharpe / -35.47% MaxDD (hypothesis)
        unconditional 1.77% CAGR / 0.13 Sharpe / -38.71% MaxDD (naive reading;
                      2006-07-31 start; only 12.4% time in SPY — confirms the
                      paper's edge is conditional, not a timing system)
      Marginal value of the backwardation override: +1.01pp CAGR for
      -8.4pp MaxDD; Sharpe unchanged at 0.73. Reentry-lag analysis over 15
      base-defined defensive episodes: override fired early in 5 (median
      179 trading days early; median +5.66% SPY captured between exits),
      whipsawed (re-defended within 3 months) 7 times.
      Next-open execution check (Yahoo SPY/SHY opens, 2bp half-turnover,
      full 2006-2026 window): base 9.40%/0.61/-27.64%, reentry
      10.25%/0.61/-39.27%, unconditional 2.34%/0.16/-37.47% — mode ranking
      preserved under honest execution.

    - Sahm Rule: Sahm, C. (2019). "Direct Stimulus Payments to Individuals."
      Brookings Institution. Recession indicator: 3-month average
      unemployment rate 0.5pp above its trailing 12-month low
      (FRED series SAHMREALTIME methodology; we implement from monthly
      UNRATE in data/fred_cache.csv with a one-month release lag so the
      state used at each month-end signal reflects only published data).
      Added 2026-10-11 at Maulin's direction ("what about using also
      Sahm's rule... differentiate major recession from a fast crash?").
    - What was implemented: reentry_sahm mode — identical to reentry
      except the backwardation override fires only when the Sahm Rule is
      NOT triggered; during Sahm recessions the mode stays defensive
      until VIX normalizes.
    - Validation (same window, verified 2026-10-11):
        reentry_sahm  11.37% CAGR / 0.81 Sharpe / -23.26% MaxDD
      vs base 9.83%/0.73/-27.07% and reentry 10.84%/0.73/-35.47%.
      The filter is a genuine improvement on BOTH legs: +1.54pp CAGR and
      +0.08 Sharpe vs base, with MaxDD 3.8pp BETTER than base (and 12.2pp
      better than reentry). Episode analysis: the 2008-10-31 whipsaw is
      fully blocked (Sahm triggered since Mar 2008; exits with base on
      2009-04-30); the COVID 2020-03-31 early reentry is preserved (Sahm
      not triggered as of end-March 2020 — the labor collapse printed in
      April data); 2022 episodes unchanged (Sahm never triggered).
      4/15 episodes fired early (median 136 trading days; median +8.32%
      SPY captured); whipsaws 6 vs reentry's 7.
      Next-open check: reentry_sahm 10.97%/0.69/-25.05% — best of all
      modes under honest execution.

ALGORITHM INTUITION:
  A plain vol filter is right to go defensive but wrong to STAY defensive:
  VIX stays elevated through V-recoveries, so waiting for normalization
  misses the rebound. Backwardation (near-term fear priced above
  medium-term expectations) marks the moment fear PEAKS — historically the
  washout point. The reentry mode uses that peak-fear print as the
  all-clear instead of waiting for VIX to calm down. The bet: fear
  extremes are better reentry timers than fear normalization.
  The reentry_sahm refinement (Maulin's idea) splits fear into two kinds:
  panic WITHOUT labor-market damage is a buyable washout (COVID, 2018),
  but panic WITH a Sahm Rule trigger means the real economy is breaking —
  and in recessions, fear can print "peak" readings months before the
  market bottoms (Oct 2008). The Sahm gate lets the override fire in the
  first case and blocks it in the second.

WHEN IT WORKS:
  V-shaped panic/recoveries where backwardation coincides with the washout:
  Aug 2011, Dec 2018, Mar-Apr 2020. In these episodes the reentry mode
  gets back into SPY weeks-to-months before the base mode's VIX
  normalization trigger. The reentry_sahm mode additionally requires that
  the labor market not be in Sahm-recession — satisfied in all three of
  these episodes (verified: Sahm not triggered as of the signal dates).
  [observed in run]

WHEN IT DOESN'T:
  Grinding bears where backwardation appears early and fear persists:
  Sep-Oct 2008 backwardation preceded five more months of decline — the
  reentry override buys back in too early and gets whipsawed back to
  defensive. The reentry_sahm mode explicitly blocks this case (Sahm was
  triggered since Mar 2008; verified the Oct 2008 override is suppressed
  and the mode exits with base in Apr 2009). False backwardations from
  vol-of-vol spikes (e.g. Feb 2018 XIV event) can trigger premature
  reentry into a choppy tape. Slow-bleed bears (2022) produce intermittent
  backwardation without panic — churn, no edge; Sahm never triggered in
  2022 so the filter does not help there either.
  Caveat: the Sahm Rule is itself lagging — it triggers on published
  unemployment, so a recession that has not yet hit payrolls (early 2008
  is fine; a hypothetical 1987-style crash with no recession is the
  intended pass-through, but a fast labor collapse could in principle
  trigger Sahm only after the washout already printed).
  [observed in run]

PAPER-UNIQUE ITEMS:
  - Paper's backwardation = OLS beta over spot + 7 VIX futures < 0;
    ours = month-end VIX/VIX3M ratio > 1.0 (algebraically equivalent to
    VIX3M - VIX < 0, the proxy used in strategy_vixbackward.py).
  - Paper sample 2010-2017; ours runs 2006-07-31 -> 2026-10-09 (VIX3M
    availability), so 2008 — the paper's blind spot — is in sample.
  - The paper proposes NO trading strategy; all three modes are our
    construction. The conditional (reentry) framing is Maulin's
    interpretation, tested here against both a no-override control and
    the naive unconditional reading.
  - The Sahm gate (reentry_sahm) is Maulin's refinement, not from any
    paper: standard 0.5pp threshold on the 3m-avg-minus-12m-low of
    monthly UNRATE (FRED), with a one-month release lag so each
    month-end signal uses only published unemployment data. The Sahm
    state is a monthly step function forward-filled to signal dates —
    it changes only when new UNRATE prints arrive. Not vintage-aware
    (uses revised FRED values); documented.
  - Execution matches strategy_vixbackward.py (1-day-shifted
    close-to-close) for direct comparability; full-window open-execution
    robustness check included in __main__.

DRAWDOWN ANATOMY (all observed in the 2007-2026 validation run):
  - Episode: 2008 GFC (the override's worst case). Base went defensive
    2008-09-30 and stayed out until 2009-04-30. Reentry fired on
    backwardation 2008-10-31 — peak fear — then SPY fell a further -8.1%
    before the base exit, and the mode whipsawed back to defensive
    (-14.3% SPY over the whipsaw window; the mode itself was partly
    shielded by re-defending). Mechanism: backwardation marked the first
    fear extreme, not the last; a grinding 17-month bear keeps printing
    fear extremes. Lesson: the override buys fear, and fear can persist.
    The reentry_sahm mode avoids this entirely: Sahm triggered Mar 2008
    (verified), so the Oct 2008 backwardation is ignored and the mode
    exits with base on 2009-04-30 — no whipsaw, no -14.3% round trip.
  - Episode: Mar 2020 COVID (the override's best case). Base defensive
    2020-02-28 -> 2020-11-30 (VIX stayed > 80th pct for 8 months).
    Reentry exited 2020-03-31 on backwardation — 244 trading days early —
    capturing the V-recovery: SPY +50.0% between the two exits. This single
    episode drives most of the +1.01pp CAGR edge over base. Lesson: when
    the washout IS the bottom, peak-fear pricing is the best reentry timer.
    Reentry_sahm preserves this: Sahm was NOT triggered as of end-Mar
    2020 (verified; the April labor collapse was not yet published), so
    the override fires identically. Note both reentry modes re-defended
    briefly in Apr 2020 (VIX still elevated) before the summer — the
    whipsaw window returned +26.7% SPY, i.e. a missed-rally whipsaw, not
    a loss.
  - Episode: 2022 rate bear (death by a thousand cuts). Intermittent
    backwardation during a grinding decline produced two whipsaws
    (Feb 2022: -4.5%; mid-2022: -6.0% SPY over the round-trip windows)
    plus a +5.7% captured rebound on the Feb exit. Net: the override
    churned without edge in a non-panic bear. Lesson: backwardation needs
    panic; in slow bleeds it is noise. Sahm never triggered in 2022, so
    reentry_sahm behaves identically to reentry here — the filter is
    neutral, not harmful.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (rows: vixbackreentry
    base / reentry / reentry_sahm / unconditional)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/vixbackreentry_validation.csv (per-mode stats),
    data/vixbackreentry_reentry_lag.csv (reentry episode timing),
    data/vixbackreentry_reentry_sahm_lag.csv (Sahm-gated episode timing)
  - Plots: plots/ (dashboard PNGs)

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

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SHY", "SPY", "^VIX"],
    "fmp": [],
    "fred": ["UNRATE"],
    "parquet": [],
    "csv": [
        "_lag.csv",
        "fred_cache.csv",
        "taa_prices.csv",
        "vix3m_cache.csv",
        "vix_cache.csv",
        "vixbackreentry_validation.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # risk-on asset
    "cash": "SHY",  # defensive asset (dashboard convention: 3m T-bill proxy)
    "spot": "^VIX",  # VIX spot index
    "mid": "VIX3M",  # CBOE 3-month VIX (term-structure back point)
}

WARMUP_DAYS = 252  # minimum VIX history for the expanding 80th percentile
VIX_PCT = 0.80  # defensive trigger: VIX above its 80th trailing percentile
BACKWARDATION_RATIO = 1.0  # VIX / VIX3M > 1.0  <=>  backwardation
SAHM_THRESHOLD = 0.5  # Sahm Rule: 3m avg UNRATE 0.5pp above its 12m low = recession

# ============================================================
# VIX BACKWARDATION-AS-REENTRY MODE REGISTRY
# ============================================================
VIXBACKREENTRY_MODE_REGISTRY = {
    "base": {
        "tickers": _TICKERS,
        "label": "VIX-percentile defense only (no backwardation override)",
        "rule": "base",
        "citation": ("Control: VIX > 80th pct (expanding) -> SHY; re-enter SPY only when VIX <= 80th pct."),
    },
    "reentry": {
        "tickers": _TICKERS,
        "label": "VIX defense + backwardation early-reentry override",
        "rule": "reentry",
        "citation": (
            "Maulin's hypothesis: while defensive, re-enter SPY "
            "when VIX <= 80th pct OR VIX/VIX3M > 1.0 "
            "(backwardation = peak fear = all-clear)."
        ),
    },
    "reentry_sahm": {
        "tickers": _TICKERS,
        "label": "VIX defense + backwardation reentry, blocked during Sahm recessions",
        "rule": "reentry_sahm",
        "citation": (
            "Maulin's idea: backwardation marks peak fear in panics, "
            "not in labor-market recessions. Sahm Rule gates the "
            "override: backwardation re-enters only when Sahm NOT "
            "triggered; during Sahm recessions stay defensive until "
            "VIX normalizes."
        ),
    },
    "unconditional": {
        "tickers": _TICKERS,
        "label": "Backwardation as standalone signal (naive reading)",
        "rule": "unconditional",
        "citation": ("Comparison: VIX/VIX3M > 1.0 -> SPY else SHY, ignoring the VIX regime. Expected to fail."),
    },
}


class VIXBackReentry(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VIXBackReentry":
        key = mode.lower()
        if key not in VIXBACKREENTRY_MODE_REGISTRY:
            raise ValueError(f"Unknown VIXBackReentry registry mode: {mode}")
        cfg = VIXBACKREENTRY_MODE_REGISTRY[key].copy()
        return VIXBackReentry(mode=key, rule=cfg["rule"], config=cfg, **kwargs)

    def __init__(self, mode="reentry", rule="reentry", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.rule = rule
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)

    # ----------------------------------------------------------
    # Signal construction (all inputs trailing/expanding — no lookahead)
    # ----------------------------------------------------------
    @staticmethod
    def _month_end(sr: pd.Series) -> pd.Series:
        """Last valid observation of each calendar month."""
        m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
        return m[~m.index.duplicated(keep="last")]

    @staticmethod
    def _sahm_triggered_monthly(unrate_monthly: pd.Series) -> pd.Series:
        """Sahm Rule recession state, indexed at each month's stamp
        (the first trading day of the month in the FRED cache).

        Sahm = 3m avg UNRATE - min(3m avg over trailing 12m); a value
        >= 0.5 signals recession (Sahm 2019; FRED SAHMREALTIME method).

        RELEASE LAG (no lookahead): UNRATE for month m is released in
        month m+1, so the Sahm value computed through month m is first
        usable for signals at the END of month m. The series is shifted
        by one month: the value indexed at month M's stamp is the Sahm
        state through month M-1, i.e. what was known as of end of M.
        Returns boolean (True = recession). NaN until 14 months of
        UNRATE history exist.
        """
        u = unrate_monthly.dropna().sort_index()
        u3 = u.rolling(3, min_periods=3).mean()
        low12 = u3.rolling(12, min_periods=12).min()
        sahm = (u3 - low12).shift(1)  # availability lag: through m-1
        return sahm >= SAHM_THRESHOLD

    @staticmethod
    def _load_unrate_monthly() -> pd.Series:
        """Monthly UNRATE from the shared FRED cache (one stamp per
        month, on the month's first trading day)."""
        from data.ensure_cache import ensure_cache

        df = pd.read_csv(ensure_cache("fred_cache.csv"), index_col=0, parse_dates=True).sort_index()
        return df["UNRATE"].dropna()

    def _sahm_at_signals(self, signal_index: pd.DatetimeIndex) -> pd.Series:
        """Sahm recession state (bool) for each month-end signal date.

        For a signal at month-end T in calendar month M, use the Sahm
        state through month M-1 (the latest released as of T). Missing
        values default to False (override permitted) — documented, and
        unreachable in practice (UNRATE starts 1948, VIX starts 1990).
        """
        trig = self._sahm_triggered_monthly(self._load_unrate_monthly())
        out = pd.Series(False, index=signal_index, dtype=bool)
        for T in signal_index:
            # Month-END bound, not month-start (2026-11-17): fred_cache
            # stamps monthly observations on the first trading day of
            # the month (trading-day grid), which can fall a few days
            # after the 1st — a month-start bound would miss the signal
            # month's own stamp and read the Sahm state one month stale.
            # The month-end bound selects exactly the stamps of months
            # <= M under both stamp conventions (the trig value at month
            # M's stamp is the state through M-1, per the shift in
            # _sahm_triggered_monthly). Same fix as data/sahm_gate.py.
            m_end = T.to_period("M").to_timestamp("M")  # month-end of T's month
            past = trig.loc[:m_end]
            if len(past):
                v = past.iloc[-1]
                out.loc[T] = bool(v) if pd.notna(v) else False
        return out

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Month-end signals -> target weights. Weights apply next trading day."""
        eq = self.tickers["equity"]
        cash = self.tickers["cash"]

        # Runner strips VIX3M as a junk ticker; fall back to our own
        # cache-backed panel when it's absent (#26 pattern).
        needed = {self.tickers["spot"], self.tickers["mid"]}
        if not needed.issubset(set(prices_daily.columns)):
            prices_daily = self._load_prices()

        vix = prices_daily[self.tickers["spot"]].astype(float)
        vix3m = prices_daily[self.tickers["mid"]].astype(float)

        # Expanding 80th percentile of daily VIX (min 252 obs) — no lookahead.
        pct80 = vix.expanding(min_periods=WARMUP_DAYS).quantile(VIX_PCT)

        # Month-end snapshots.
        vix_m = self._month_end(vix)
        vix3m_m = self._month_end(vix3m)
        pct80_m = self._month_end(pct80).reindex(vix_m.index)
        ratio_m = (vix_m / vix3m_m).reindex(vix_m.index)  # > 1.0 = backwardation
        sahm_m = self._sahm_at_signals(vix_m.index)  # recession gate

        cols = sorted({eq, cash})
        B = pd.DataFrame(0.0, index=vix_m.index, columns=cols)

        if self.rule == "unconditional":
            for date in vix_m.index:
                r = ratio_m.loc[date]
                if pd.isna(r):
                    continue
                row = {eq: 1.0, cash: 0.0} if r > BACKWARDATION_RATIO else {eq: 0.0, cash: 1.0}
                for t, w in row.items():
                    B.loc[date, t] = w
        elif self.rule in ("base", "reentry", "reentry_sahm"):
            defensive = False
            for date in vix_m.index:
                vx, th, r = vix_m.loc[date], pct80_m.loc[date], ratio_m.loc[date]
                sahm = bool(sahm_m.loc[date]) if date in sahm_m.index else False
                if pd.isna(vx) or pd.isna(th) or pd.isna(r):
                    continue  # warming up — emit no weights
                if not defensive:
                    if vx > th:
                        defensive = True
                else:
                    # Defensive: re-enter on VIX normalization. The reentry
                    # modes ALSO re-enter on backwardation (peak-fear print),
                    # but reentry_sahm ignores backwardation during Sahm
                    # recessions — panic without labor damage is a buyable
                    # washout; a recession is not.
                    reenter = vx <= th
                    if r > BACKWARDATION_RATIO:
                        if self.rule == "reentry":
                            reenter = True
                        elif self.rule == "reentry_sahm" and not sahm:
                            reenter = True
                    if reenter:
                        defensive = False
                row = {eq: 0.0, cash: 1.0} if defensive else {eq: 1.0, cash: 0.0}
                for t, w in row.items():
                    B.loc[date, t] = w
        else:
            raise ValueError(f"Unknown rule: {self.rule}")
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        monthly = self._compute_monthly_signals(prices_daily)
        first_sig = monthly.index[monthly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[monthly.columns].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly.index.union(px.index).sort_values()
        # Next-trading-day application: signal at month-end T earns from T+1.
        B_d = monthly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=monthly.columns)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        from data.ensure_cache import ensure_cache

        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
        vix = pd.read_csv(ensure_cache("vix_cache.csv"), index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        vix3m = pd.read_csv(ensure_cache("vix3m_cache.csv"), index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        if "SPY" not in px.columns or "SHY" not in px.columns:
            raise ValueError("taa_prices.csv missing SPY/SHY")
        out = px[["SPY", "SHY"]].join(pd.DataFrame({"^VIX": vix, "VIX3M": vix3m}), how="inner")
        return out.dropna(subset=["SPY", "^VIX", "VIX3M"])

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


# ============================================================
# Reentry-lag analysis: how much earlier does `reentry` get back in?
# ============================================================
def analyze_reentry_lag(prices_daily: pd.DataFrame, exit_mode: str = "reentry"):
    """Per defensive episode (as defined by `base`): when did `exit_mode`
    re-enter vs base, in trading days? Also flags whipsaws: exits that are
    reversed (back to defensive) within 3 months."""
    if exit_mode not in VIXBACKREENTRY_MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {exit_mode}")
    algos = {m: VIXBackReentry.from_registry(m) for m in ("base", exit_mode)}
    sig = {m: algos[m]._compute_monthly_signals(prices_daily) for m in algos}
    eq = algos["base"].tickers["equity"]

    # Monthly risk-on indicator per mode (True = in SPY).
    risk_on = {m: (sig[m][eq] > 0.5) for m in algos}
    months = sig["base"].index

    # Defensive episodes from the base (control) mode.
    base_def = ~risk_on["base"]
    episodes, start = [], None
    for i, dt in enumerate(months):
        if base_def.loc[dt] and start is None:
            start = dt
        elif not base_def.loc[dt] and start is not None:
            episodes.append((start, months[i - 1], dt))  # (def_start, def_end, base_exit)
            start = None
    if start is not None:  # still defensive at sample end
        episodes.append((start, months[-1], None))

    spy = prices_daily["SPY"].astype(float)
    rows = []
    for def_start, def_end, base_exit in episodes:
        # First month-end in (def_start, base_exit] where exit_mode is risk-on.
        window = months[(months >= def_start) & (base_exit is None or months <= base_exit)]
        ex_risk = window[risk_on[exit_mode].reindex(window).fillna(False)]
        exit_date = ex_risk[0] if len(ex_risk) else None

        # Trading-day lag: exit_mode exit vs base exit.
        lag_days = None
        if exit_date is not None and base_exit is not None:
            d_ex = prices_daily.index[prices_daily.index > exit_date]
            d_base = prices_daily.index[prices_daily.index > base_exit]
            if len(d_ex) and len(d_base):
                lag_days = int((d_base[0] - d_ex[0]).days)

        # Whipsaw: exit_mode went risk-on but returned to defensive within
        # 3 month-ends while base stayed defensive.
        whipsaw, whipsaw_ret = False, np.nan
        if exit_date is not None:
            after = months[months > exit_date][:3]
            for dt in after:
                if not risk_on[exit_mode].loc[dt]:
                    whipsaw = True
                    break
            if whipsaw:
                d0 = prices_daily.index[prices_daily.index > exit_date]
                d1 = prices_daily.index[prices_daily.index > after[-1]]
                if len(d0) and len(d1):
                    whipsaw_ret = float(spy.loc[d1[0]] / spy.loc[d0[0]] - 1.0)

        # SPY return from exit_mode exit to base exit (the captured rebound).
        captured = np.nan
        if exit_date is not None and base_exit is not None and lag_days and lag_days > 0:
            d_ex = prices_daily.index[prices_daily.index > exit_date]
            d_base = prices_daily.index[prices_daily.index > base_exit]
            captured = float(spy.loc[d_base[0]] / spy.loc[d_ex[0]] - 1.0)

        rows.append(
            {
                "exit_mode": exit_mode,
                "def_start": def_start.date().isoformat(),
                "def_end": def_end.date().isoformat(),
                "base_exit": base_exit.date().isoformat() if base_exit else None,
                "exit_date": exit_date.date().isoformat() if exit_date else None,
                "lag_trading_days": lag_days,
                "spy_rebound_captured": round(captured, 4) if pd.notna(captured) else None,
                "whipsaw": whipsaw,
                "whipsaw_spy_ret": round(whipsaw_ret, 4) if pd.notna(whipsaw_ret) else None,
            }
        )
    return pd.DataFrame(rows)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = VIXBackReentry._load_prices()
    print(f"Data: {prices.index[0].date()} -> {prices.index[-1].date()} ({len(prices)} trading days)")

    rows = []
    for mode in VIXBACKREENTRY_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = VIXBackReentry.from_registry(mode)
            res = algo.run(prices)
            # Runner convention (Convention A): B[t] = decision at t,
            # executed from t+1.
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            s = compute_stats((1 + rets).cumprod())
            eq_col = algo.tickers["equity"]
            pct_invested = float((res.B[eq_col] > 0.5).mean())
            n_def = int((res.B[algo.tickers["cash"]] > 0.5).sum())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            print(f"  time in SPY: {pct_invested:.1%} | defensive months: {n_def} of {len(res.B)}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "pct_invested": pct_invested,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "error": str(e)})
    out_path = os.path.join(DATA, "vixbackreentry_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")

    # --- Reentry-lag analysis ---
    print("\n=== Reentry-lag analysis (base defensive episodes) ===")
    for exit_mode in ("reentry", "reentry_sahm"):
        lag = analyze_reentry_lag(prices, exit_mode=exit_mode)
        lag_path = os.path.join(DATA, f"vixbackreentry_{exit_mode}_lag.csv")
        lag.to_csv(lag_path, index=False)
        print(f"\n--- exit_mode={exit_mode} ---")
        if len(lag):
            pos = lag["lag_trading_days"].dropna()
            pos = pos[pos > 0]
            print(
                f"  episodes: {len(lag)} | {exit_mode} earlier in "
                f"{len(pos)} | "
                f"median lead: {pos.median():.0f} trading days"
                if len(pos)
                else f"  episodes: {len(lag)} | {exit_mode} never earlier"
            )
            print(f"  whipsaws (re-entered then re-defended <3m): {int(lag['whipsaw'].sum())}")
            cap = lag["spy_rebound_captured"].dropna()
            if len(cap):
                print(f"  median SPY rebound captured by early reentry: {cap.median():.2%}")
            with pd.option_context("display.width", 200, "display.max_rows", 30):
                print(lag.to_string())
        print(f"Wrote {lag_path}")

    # --- True next-open execution robustness check ---
    # NOTE: the repo OHLCV panel (sp500_ohlcv.parquet) holds single stocks
    # only — no SPY/SHY — so this check pulls Yahoo opens directly.
    print("\n=== Next-open execution check (Yahoo opens, 2bp cost) ===")
    try:
        import yfinance as yf

        ohlc = yf.download(["SPY", "SHY"], start="2006-01-01", auto_adjust=False, progress=False)
        opens = ohlc["Open"]
        if isinstance(opens.columns, pd.MultiIndex):
            opens.columns = opens.columns.get_level_values(0)
        opens.index = pd.to_datetime(opens.index).tz_localize(None).normalize()
        closes = prices[["SPY", "SHY"]]
        closes.index = pd.to_datetime(closes.index).normalize()
        idx = closes.index.intersection(opens.index).sort_values()
        closes, opens = closes.loc[idx], opens.loc[idx]
        GAMMA = 0.0002
        for mode in ("base", "reentry", "reentry_sahm", "unconditional"):
            algo = VIXBackReentry.from_registry(mode)
            B_sig = algo._compute_monthly_signals(prices)
            B_sig = B_sig.loc[B_sig.abs().sum(axis=1) > 1e-12]
            cols = ["SPY", "SHY"]
            trade_days = []
            for T in B_sig.index:
                pos = idx.searchsorted(T, side="right")
                if pos < len(idx):
                    trade_days.append(idx[pos])
            trade_map = {
                d: B_sig.loc[T, cols].values.astype(float) for T, d in zip(B_sig.index, trade_days, strict=False)
            }
            O, C = opens[cols].values, closes[cols].values
            W, w = 1.0, np.zeros(2)
            eq = [1.0]
            for d in range(1, len(idx)):
                o_rel = np.where(np.isfinite(O[d] / C[d - 1]), O[d] / C[d - 1], 1.0)
                W *= float(w @ o_rel) + (1.0 - w.sum())  # overnight, old w
                if idx[d] in trade_map:
                    tgt = trade_map[idx[d]]
                    to = float(np.abs(tgt - w).sum()) / 2.0
                    W *= 1.0 - GAMMA * to
                    w = tgt  # bought at the open
                c_rel = np.where(np.isfinite(C[d] / O[d]), C[d] / O[d], 1.0)
                W *= float(w @ c_rel) + (1.0 - w.sum())  # intraday
                eq.append(W)
            eq = pd.Series(eq, index=idx)
            eq = eq.loc[trade_days[0] :] / eq.loc[trade_days[0]]
            s = compute_stats(eq)
            print(
                f"  {mode}: CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']}) "
                f"[{len(trade_days)} trades, next-open, 2bp]"
            )
    except Exception as e:
        print(f"  SKIP: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
