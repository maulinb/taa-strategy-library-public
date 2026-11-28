#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Goldman Sachs Global Investment Research, "Bear Market
      Indicator" — Peter Oppenheimer's team, first published Feb 2017 and
      updated in-window (2018/2020/2022/2024 refreshes).
    - URL (secondary coverage; the GS note itself is client-only):
      https://finimize.com/content/goldmans-bear-market-indicator-is-urging-you-to-be-cautious?
      (Finimize, Jul 2024, summarizing the GS 2017 methodology and its
      updates: six factors, percentile-rank averaging, 70%/40% bands).
    - Status: LABELED RECONSTRUCTION — reconstructed from secondary
      coverage, not the original GS note. GS never published the exact
      percentile window, factor transforms, or vintage handling; every
      such choice below is OUR specification and is flagged [OUR SPEC].
    - What we implemented: the six documented factors, each oriented so a
      high value = bearish, percentile-ranked over its expanding history
      (min 120 months), averaged into a 0-100% composite. Month-end rule:
      composite > 70% -> 100% defensive (BIL); < 40% -> 100% equities
      (SPY); between -> hold current position. 1-month publication lag
      on all macro inputs.
    - Our deviations (all flagged [OUR SPEC]):
        * PMI factor: ISM Manufacturing PMI is proprietary and not on
          FRED. Proxy = year-on-year % change of industrial production
          (INDPRO, fred_cache.csv). Orientation kept: a hot economy
          (high INDPRO growth) ranks as bearish, per GS's counter-
          intuitive late-cycle logic.
        * Yield-curve factor: GS compares newly-issued 18-month Treasury
          yields to maturing 18-month yields. Proxy = 18-month-forward
          3-month rate (linear zero interpolation between DGS1/DGS2 par
          yields) minus the current 3-month bill (DGS3MO); more negative
          (inverted) = bearish. Par yields are used as zero-coupon
          approximations.
        * Private-sector financial balance = (gross private saving -
          gross private domestic investment) / GDP, quarterly, ffilled
          to monthly. A negative balance (spending > income) = bearish.
        * Percentile window: expanding history from each factor's first
          observation (GS's window is undisclosed); minimum 120 monthly
          composite observations before the first signal.
        * Initial state: "hold" with no prior position defaults to the
          risk asset (SPY).
    - Validation: no published GS return figure for a mechanical
      70/40 switching rule exists to validate against (GS publishes the
      indicator level, not a tradable backtest). OUR backtest
      (2007-05-31->2026-11-10, Convention A, runner stats): goldman_bb
      9.91% CAGR / 0.87 Sharpe / -19.35% MaxDD vs SPY buy-and-hold
      10.48% / -55.19% over the same window — about a third of the
      drawdown at a ~0.6pp annual return cost. Only 3 allocation
      changes since 1991 (derisked Nov 1997-Feb 2009, risk-on Feb
      2009-Sep 2019, derisked since Sep 2019): the hysteresis band
      dominates the return profile.
      Sanity vs GS's published indicator: composite >70 before 2007-08
      and 2021-22; <40 in 2009 — directionally consistent. Two
      near-misses vs the Oct 2026 write-up: the composite peaked at
      69.5 before the 2000 top (never crossed 70) and never printed
      <40 in 2020 (min 47.0). KNOWN DEVIATION: our composite stays
      structurally elevated (persistent US private-sector deficit pins
      the balance factor near its bearish extreme; CAPE near all-time
      highs), so it has not printed <40% since 2009. GS's published
      indicator falls below 40 more readily — their exact percentile
      windows/transforms are undisclosed, so the level gap is expected
      and is NOT tuned away (tuning to match a chart would be
      overfitting).
      [Nov 10, 2026] The Nov 10 fred_cache rebuild restored the full
      DGS1/DGS2 yield history (DGS1 from 1962, 779 months; DGS2 from
      1976-06, 606 months); the cache the Oct figures were computed on
      carried a truncated yield history. The fuller history moved the
      composite crossings — derisk May 2018 -> Sep 2019, re-risk Dec
      2008 -> Feb 2009 — lifting the backtest from the Oct 13 figures
      (8.30% / 0.72 / -27.13%) to the numbers above. The forward-spread
      factor now ranks against the full FRED yield history, which is
      the spec-correct input; the Oct figures reflected the shorter
      history, not a code change.

ALGORITHM INTUITION:
  Bear markets rarely arrive from a single cause; GS found that six
    slow-moving macro/financial conditions — stretched valuations, an
    inverted near-term curve, a hot-but-peaking factory sector,
    households/firms spending beyond income, rising core inflation, and
    a bottomed-out jobless rate — tend to line up before big drawdowns.
    Ranking each against its own history removes unit problems and lets
    one stretched factor be offset by five calm ones. The composite is a
    consensus vote: above 70% the vote says the cycle is exhausted
    (derisk), below 40% it says fear is overdone (buy risk), and in
    between the vote is inconclusive so the portfolio sits still — which
    is why the strategy can hold one position for years at a time.

WHEN IT WORKS:
  Classic late-cycle tops where valuations, labor tightness and the
    curve all stretch together: the composite crossed 70% in Nov 1997
    and the rule sat in BIL through the GFC (+58.4% vs SPY -23.9%,
    2007-10->2009-12, observed), and it was derisked through the 2022
    inflation bear (+1.4% vs SPY -18.6% in 2022, observed). Exogenous
    shocks it also dodges by luck of positioning: in BIL through the
    Mar-2020 crash (composite never fell below 40% into the crash).

WHEN IT DOESN'T:
  The hysteresis band is a double-edged sword. After derisking in Sep
    2019 the composite never printed <40% again, so the rule sat in
    BIL from Sep 2019 onward (+21.2% vs SPY +99.9%, 2019-2021,
    observed) — the single dominant cost in the backtest.
    Same mechanism in 2020: derisked through the crash but also
    through the V-recovery (+0.3% vs SPY +18.4%, Feb-Dec 2020).
    And the <40% re-risk trigger can fire mid-crisis: in early 2009 the
    collapsing CAPE and spiking unemployment read as "bullish", the
    rule bought SPY at Feb-2009 month-end and rode the final leg into
    Mar 2009 (-7.96%, observed).

PAPER-UNIQUE ITEMS:
  - Six-factor composite: Shiller P/E (CAPE) | 18m-forward Treasury
      spread | PMI/manufacturing | private-sector financial balance |
      core inflation | unemployment — all percentile-ranked over
      history and averaged to 0-100%.
  - Counter-intuitive orientations: HIGH manufacturing activity and
      LOW unemployment rank as BEARISH (late-cycle exhaustion), not
      bullish.
  - Decision bands 70% (derisk) / 40% (buy risk); between = hold
      current position (hysteresis, not a third allocation).
  - [OUR SPEC] deviations: INDPRO-yoy PMI proxy; par-yield-based
      18m-forward spread; (GSAVE-GPDI)/GDP balance; expanding
      percentile window (min 120 obs); 1-month publication lag;
      first-signal default to SPY. Replication status: labeled
      reconstruction.

DRAWDOWN ANATOMY:
  - Episode: Sep-Dec 2018, -19.35% peak-to-trough (2018-09-20 ->
      2018-12-24; recovered 2019-04-12). The strategy's MaxDD. [observed]
    Cause: risk-on through the Q4 2018 selloff.
    Mechanism: the composite hovered at 63-69 through 2018, just below
      the 70% derisk line, so the rule stayed in SPY into the -19% Q4
      drawdown; the derisk only fired Sep 2019 (composite 70.7). The
      hysteresis band that saved the strategy in 2008 cost it here: a
      composite parked 1-7 points under the line for a year reads as
      "hold", not "derisk".
    Recovery: by Apr 2019; the rule stayed risk-on through the recovery
      (composite <70 into Sep 2019).
    Lesson: a composite parked just under the derisk threshold is the
      failure mode of a band rule — no partial derisk exists, so the
      strategy wears the full drawdown when the vote is "almost".
  - Episode: Feb-Mar 2009, -7.96% (trough 2009-03-09). [observed]
    Cause: re-risk near the GFC bottom.
    Mechanism: the collapsing Shiller P/E and the spiking unemployment
      rate dragged the composite below 40% in Feb 2009; the rule bought
      SPY at the Feb-2009 month-end and rode the final leg into the Mar
      2009 bottom. Far smaller than the -27.13% this episode carried in
      the Oct 2026 write-up, because the re-risk fired two months later
      (Feb 2009 vs Dec 2008) on the rebuilt yield history — see SOURCE.
      It had correctly sat in BIL from Nov 1997 through Feb 2009.
    Recovery: by late 2009; the rule stayed risk-on through the
      recovery.
    Lesson: the <40% buy trigger fires on coincident/lagging factors
      (unemployment is the classic lagging indicator) and can mark
      the middle of a crisis as a buying opportunity. A re-risk
      confirmation (e.g. composite <40% for 2 consecutive months)
      would have avoided most of this episode — flagged as a
      possible refinement, not implemented.
  - Episode: 2019-2021 opportunity cost (not a drawdown, but the
      backtest's dominant feature): +21.2% vs SPY +99.9%. [observed]
    Cause: derisked Sep 2019 into the 2020-2021 bull market.
    Mechanism: the composite crossed 70% in Sep 2019 (forward-spread
      factor near its bearish extreme on the Aug 2019 curve inversion)
      and never printed <40% after, so the rule sat in BIL from Sep 2019
      onward — capturing SPY's 2019 rally through Sep, then missing the
      2020-2021 leg entirely.
    Lesson: a cycle indicator calibrated on full-history percentiles
      can get stuck when one factor undergoes a regime shift
      (decades of private-sector deficits). This is the honest cost
      of the undisclosed GS transforms — their published indicator
      falls below 40 more readily.
  - Episode: Mar 2020 — dodged, then missed: +0.3% vs SPY +18.4%
      (Feb-Dec 2020). [observed]
    Cause: exogenous shock while derisked.
    Mechanism: the rule was in BIL before the crash (composite
      elevated on Feb-2020 macro) so it skipped the -33.7% SPY
      drawdown, but the composite never fell below 40% after, so it
      also missed the entire V-recovery.
    Recovery: n/a — the cost is permanent opportunity loss, the
      mirror image of the 2019-2021 episode.
    Lesson: the indicator is a cycle clock, not an event hedge; it
      cannot distinguish "expensive but stable" from "about to
      crash and rebound".

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)
  - _ext MODE (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): goldman_bb_ext holds the
    synthetic DTB3 T-bill series (TBILL) as the defensive cash leg
    instead of the BIL fund; composite, thresholds and switching rule
    unchanged. BIL is HELD (100% defensive when the composite is
    above 70%). Cash-leg construction: _synthetic_tbill_prices (this
    file; ivy / kalmantrend construction — monthly DTB3/12 accrued
    at the prior month-end rate, spread geometrically over the
    month's trading days). Seam: none — TBILL is a series, not a
    splice. The composite's first signal is ~1986, so SPY inception
    (1993-01-29) binds the _ext. Measured overlap cost and
    full-window figures: see docs/specs/strategy_goldmanbb.md and
    the batch-D1 report (lowdd_ext_batch_D1_2026-11-25.md). No
    stress throttle on this mode.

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
from functools import lru_cache

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [
        "CPILFESL",
        "DGS1",
        "DGS2",
        "DGS3MO",
        "DTB3",
        "GDP",
        "GPDI",
        "GSAVE",
        "INDPRO",
        "UNRATE",
    ],
    "parquet": [],
    "csv": ["cape_monthly.csv", "fred_cache.csv", "goldmanbb_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
FRED_CACHE = os.path.join(HERE, "data", "fred_cache.csv")
CAPE_CACHE = os.path.join(HERE, "data", "cape_monthly.csv")

# Registered builder: data/pull_goldmanbb.py (DGS3MO/CPILFESL/GSAVE/GPDI).
GBB_CACHE = ensure_cache("goldmanbb_cache.csv")

DERISK = 70.0  # composite > 70 -> defensive
RISK_ON = 40.0  # composite < 40 -> equities
MIN_HISTORY_MONTHS = 120  # composite percentile needs this much history


# ============================================================
# MODE REGISTRY
# ============================================================
GOLDMANBB_MODE_REGISTRY = {
    "goldman_bb": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Goldman Sachs Bull/Bear Market Indicator (2017) — labeled reconstruction",
        "citation": (
            "Goldman Sachs Global Investment Research, Oppenheimer team "
            "(2017, updated in-window). Reconstructed from secondary "
            "coverage (Finimize, Jul 2024); ISM PMI proxied by INDPRO yoy, "
            "18m-forward spread from par yields. Status: labeled "
            "reconstruction."
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026): the held BIL
    # cash leg is replaced by the synthetic DTB3 T-bill series (TBILL;
    # see _synthetic_tbill_prices below). BIL the fund starts
    # 2007-05-30 and binds the original; the composite's first signal
    # is ~1986, so SPY inception (1993-01-29) binds the _ext.
    # Composite, thresholds and switching rule unchanged. No stress
    # throttle on this mode.
    "goldman_bb_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "label": "Goldman Sachs Bull/Bear Market Indicator (2017) — labeled reconstruction, DTB3 cash",
        "citation": (
            "Goldman Sachs Global Investment Research, Oppenheimer team "
            "(2017, updated in-window). Reconstructed from secondary "
            "coverage (Finimize, Jul 2024); ISM PMI proxied by INDPRO yoy, "
            "18m-forward spread from par yields. Cash leg DTB3 TBILL "
            "(lowdd _ext). Status: labeled reconstruction."
        ),
    },
}

_MACRO_CACHE = None


# ============================================================
# SYNTHETIC T-BILL CASH LEG (low-drawdown _ext, Nov 25, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized %)
# / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1 — the rate
# actually known when month m begins. Validated Nov 2026 (ivy):
# 1.52% CAGR vs BIL's 1.39% over 2007-05-30 -> 2026-11-10 (gap ~
# BIL's expense ratio; the synthetic series carries no fund fee).
# The _ext mode holds TBILL, never VFISX (VFISX is 1-3y duration,
# not cash — audit §3.1 rule 4 / §4).


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=FRED_CACHE, force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series (see above)."""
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


def _expanding_percentile(s: pd.Series) -> pd.Series:
    """Percentile rank of each observation within its expanding history.

    PIT-safe: the rank at month T uses only values <= T.
    """

    def _rank(w):
        w = pd.Series(w)
        if len(w) < MIN_HISTORY_MONTHS or w.iloc[-1] != w.iloc[-1]:
            return np.nan
        return w.rank(pct=True).iloc[-1] * 100.0

    return s.expanding(min_periods=MIN_HISTORY_MONTHS).apply(_rank, raw=False)


def _load_macro() -> pd.DataFrame:
    """Build the 6-factor composite, indexed by month Period.

    Returns DataFrame with columns: composite (0-100), plus one column
    per oriented factor percentile. All inputs carry a 1-month
    publication lag: the composite at month T uses macro data for T-1.
    """
    global _MACRO_CACHE
    if _MACRO_CACHE is not None:
        return _MACRO_CACHE

    if not os.path.exists(FRED_CACHE):
        raise FileNotFoundError(f"GoldmanBB requires {FRED_CACHE}")
    c = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
    need = ["UNRATE", "DGS1", "DGS2", "INDPRO", "GDP"]
    missing = [s for s in need if s not in c.columns]
    if missing:
        raise ValueError(f"fred_cache.csv missing series: {missing}")

    g = pd.read_csv(GBB_CACHE, index_col=0, parse_dates=True)

    if not os.path.exists(CAPE_CACHE):
        raise FileNotFoundError(f"GoldmanBB requires {CAPE_CACHE}")
    cape = pd.read_csv(CAPE_CACHE, index_col=0, parse_dates=True).iloc[:, 0]

    m = pd.DataFrame(index=c.index)
    m.index = m.index.to_period("M")
    m = m[~m.index.duplicated(keep="last")].sort_index()

    def _col(df, name):
        s = df[name].copy()
        # fred_cache.csv is a DAILY panel: monthly series are sparse on it
        # (one observation day per month, NaN elsewhere). Drop the NaN days
        # BEFORE collapsing to months — dedup keep="last" on the raw daily
        # rows keeps the NaN tail of each month and destroys the series
        # (DGS1/DGS2 went all-NaN, emptying the composite and crashing on
        # sig.index[0] in the Nov 10 run). The reindex + ffill below
        # restores the monthly grid.
        s = s.dropna()
        s.index = pd.DatetimeIndex(s.index).to_period("M")
        s = s[~s.index.duplicated(keep="last")].sort_index()
        return s.reindex(m.index).ffill()

    # --- Factor 1: Shiller P/E (higher = bearish) -------------------------
    m["cape"] = _col(cape.to_frame("CAPE"), "CAPE")

    # --- Factor 2: 18m-forward Treasury spread (inverted = bearish) ------
    # [OUR SPEC] 18m-forward 3m rate from linear zero interpolation
    # between the 1y and 2y par yields (par ~= zero approximation),
    # minus the current 3m bill. More negative = more bearish.
    d1 = _col(c, "DGS1")
    d2 = _col(c, "DGS2")
    d3 = _col(g, "DGS3MO")
    z18 = d1 + (d2 - d1) * (6.0 / 12.0)  # 18m zero (linear interp)
    z21 = d1 + (d2 - d1) * (9.0 / 12.0)  # 21m zero (linear interp)
    fwd_18m3m = (z21 * 21.0 - z18 * 18.0) / 3.0
    m["fwd_spread"] = fwd_18m3m - d3

    # --- Factor 3: manufacturing activity, INDPRO yoy (hot = bearish) -----
    # [OUR SPEC] ISM PMI is proprietary; proxy = industrial-production
    # 12m % change, orientation kept (strong late-cycle = bearish).
    m["indpro_yoy"] = _col(c, "INDPRO").pct_change(12) * 100.0

    # --- Factor 4: private-sector financial balance ----------------------
    # (gross private saving - gross private domestic investment) / GDP,
    # quarterly -> ffilled monthly. Spending > income = bearish.
    gdp_q = _col(c, "GDP")
    bal_q = (_col(g, "GSAVE") - _col(g, "GPDI")) / gdp_q.replace(0, np.nan)
    m["balance"] = bal_q

    # --- Factor 5: core inflation yoy (higher = bearish) ------------------
    m["core_yoy"] = _col(g, "CPILFESL").pct_change(12) * 100.0

    # --- Factor 6: unemployment (lower = bearish) -------------------------
    m["unrate"] = _col(c, "UNRATE")

    # --- Oriented percentile ranks (high = bearish), expanding window ----
    out = pd.DataFrame(index=m.index)
    out["cape_p"] = _expanding_percentile(m["cape"])
    out["fwd_p"] = _expanding_percentile(-m["fwd_spread"])
    out["pmi_p"] = _expanding_percentile(m["indpro_yoy"])
    out["bal_p"] = _expanding_percentile(-m["balance"])
    out["core_p"] = _expanding_percentile(m["core_yoy"])
    out["une_p"] = _expanding_percentile(-m["unrate"])

    # 1-month publication lag: composite at month T uses macro for T-1.
    out = out.shift(1)
    factor_cols = ["cape_p", "fwd_p", "pmi_p", "bal_p", "core_p", "une_p"]
    # All six factors required: the composite starts when the last-starting
    # factor (18m-forward spread, DGS2 from 1976) has 120 months of history.
    out = out.dropna(subset=factor_cols)
    out["composite"] = out[factor_cols].mean(axis=1)

    _MACRO_CACHE = out
    return out


def _monthly_signal() -> pd.Series:
    """Month-end state series: 'risk' (SPY) or 'def' (BIL).

    >70% composite -> defensive; <40% -> risk; between -> hold current.
    """
    macro = _load_macro()
    comp = macro["composite"]
    state = pd.Series(index=comp.index, dtype=object)
    cur = "risk"  # [OUR SPEC] first signal with no prior state -> risk-on
    for dt in comp.index:
        v = comp.loc[dt]
        if v > DERISK:
            cur = "def"
        elif v < RISK_ON:
            cur = "risk"
        state.loc[dt] = cur
    return state


# ============================================================
# GOLDMAN SACHS BULL/BEAR MARKET INDICATOR
# ============================================================
class GoldmanBullBear(Algo):
    """GS Bull/Bear composite -> SPY/BIL switching (labeled reconstruction)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="goldman_bb", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(GOLDMANBB_MODE_REGISTRY[mode]["tickers"].values())
        self.roles = dict(GOLDMANBB_MODE_REGISTRY[mode]["tickers"])
        self.investable = list(self.tickers)

    def init_weights(self, columns):
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="goldman_bb", **kwargs):
        key = mode.lower()
        if key not in GOLDMANBB_MODE_REGISTRY:
            raise ValueError(f"Unknown GoldmanBB registry mode: {mode}")
        kwargs.pop("mode", None)
        return cls(mode=key, **kwargs)

    def required_tickers(self):
        return set(self.tickers)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[t for t in self.tickers if t in prices_daily.columns]]
        # _ext mode: the runner's panel carries no TBILL column (it is
        # a synthetic series, not a ticker) — build it on the handed
        # index from FRED DTB3 before the two-column check. Fails
        # loudly if DTB3 is unavailable; never silently degrades to
        # 0% cash.
        if "TBILL" in self.tickers and "TBILL" not in px.columns:
            px = px.copy()
            px["TBILL"] = _synthetic_tbill_prices(px.index, _load_dtb3())
        px = px.dropna(how="all")
        if px.shape[1] < 2:
            raise ValueError("GoldmanBB needs SPY and BIL price history")
        R = self.roles
        risk, cash = R["equity"], R["cash"]

        sig = _monthly_signal()

        # Month-end state frame, then ffill across days (the runner's
        # B.shift(1) applies each month-end decision from the next trading
        # day — Convention A; NO pre-shift here).
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=px.columns)
        for me in month_ends:
            st = sig.get(me.to_period("M"), "risk")
            Bm.loc[me, risk if st == "risk" else cash] = 1.0
        combined = Bm.index.union(px.index).sort_values()
        B = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        # No allocation before the first real signal date (no lookahead).
        first_sig = sig.index[0].to_timestamp("M")
        B.loc[B.index < first_sig, :] = 0.0

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.composite = _load_macro()["composite"]
        return res


MODE_REGISTRY = GOLDMANBB_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GoldmanBullBear": ["goldman_bb", "goldman_bb_ext"]}


def main():
    import yfinance as yf

    from utils_plotting import compute_stats

    tickers = sorted({t for p in GOLDMANBB_MODE_REGISTRY.values() for t in p["tickers"].values()})
    print("Downloading tickers...")
    px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in GOLDMANBB_MODE_REGISTRY:
        algo = GoldmanBullBear.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({type(e).__name__}: {e})")
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1).abs() > 1e-12).idxmax()
        last = res.B.index[-1]
        equity = equity.loc[first:last]
        stats = compute_stats(equity)
        print(
            f"{mode:14s} {first.date()} -> {last.date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
        comp = res.composite
        print(f"  composite: {comp.index[0]} -> {comp.index[-1]}, latest {comp.iloc[-1]:.1f}%")


if __name__ == "__main__":
    main()
