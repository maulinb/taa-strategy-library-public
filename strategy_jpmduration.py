#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
*** LABELED RECONSTRUCTION — DO NOT ATTRIBUTE TO J.P. MORGAN ***

SOURCE:
  - Paper/site: J.P. Morgan Asset Management, "JPM View", April 2024
    (described to us as a leaked PDF).
  - URL: n/a (no public copy located; web search Oct 2026 found no
    verifiable record of this document or of its 5-signal duration
    framework).
  - Replication status: LABELED RECONSTRUCTION. The signal NAMES
    (PMI momentum, earnings-revision momentum, bond price momentum, equity
    price momentum, carry-to-risk decile sizing) are the only elements taken
    from the source description; every threshold, lookback, vote rule, and
    the aggregation/sizing scheme below is OUR SPECIFICATION, invented to
    make a runnable strategy from the names. Nothing here is verified against
    JPM's internals.
  - What was implemented: a monthly 5-signal duration framework. Signals
    1-4 each vote long (+1) / short (-1) / neutral (0) duration; signal 5
    (carry-to-risk decile vs trailing 10y) sizes the position. Net vote > 0
    -> long duration, < 0 -> short, = 0 -> neutral; implemented long-only via
    TLT / IEF / SHY.
  - Deviations: everything structural is a deviation by construction — see
    the [R1]-[R6] reconstruction notes in PAPER-UNIQUE ITEMS. Data-source
    substitutions: FRED removed all ISM PMI series in Jun 2016 (licensing),
    so PMI comes from a third-party mirror of ISM releases
    (data/jpmduration_macro.csv, see its builder); earnings revisions use the
    repo's FMP analyst-grade-revision panel (a documented proxy for IBES EPS
    revisions, cf. strategy_earnrev.py).
  - Validation: NOT VALIDATABLE — no published figures exist for the source
    framework, and the internals are reconstructed. Internal stats are
    reported below for the record only.

ALGORITHM INTUITION (reconstructed):
  Four macro/market-momentum votes decide the DIRECTION of the duration bet,
  and a carry-to-risk gauge decides its SIZE. Rising PMI or rising earnings
  revisions mean growth is accelerating -> yields should rise -> SHORT
  duration. Rising bond prices (12m TLT momentum) mean the trend favors
  duration -> LONG. Rising equities (12m SPY momentum) mean risk-on ->
  SHORT duration (bonds sell off as money rotates to stocks). The
  carry-to-risk decile scales conviction: when the 10y term spread is large
  relative to recent yield volatility AND high vs its own 10y history, a long
  vote is sized up and a short vote is sized down (carry pays you to own
  duration; it charges you to fight it). Net-zero votes -> neutral 100% IEF.

WHEN IT WORKS:
  Trending rate regimes where growth, earnings revisions, and price momentum
  agree (e.g. 2013-2019: steady expansion, short-duration stance avoided the
  slow bleed of long bonds; 2020: joint long vote caught the flight to
  duration). High carry-to-risk decades let the sizing leg add value on top
  of direction.

WHEN IT DOESN'T:
  Whipsaw regime flips (2015-2016, 2022-2023): PMI and equity momentum turn
  faster than the monthly vote, and the 12m bond-momentum leg fights the new
  trend for months. Policy-driven bond rallies/selloffs that no growth
  signal predicted (e.g. 2022: PMI stayed expansionary while duration
  collapsed — the framework was structurally long-ish into a -30% TLT year
  until votes flipped). Earnings-revision breadth is a slow, noisy proxy.

PAPER-UNIQUE ITEMS (all OUR SPEC — labeled reconstruction):
  [R1] PMI momentum = 3m change in ISM Manufacturing PMI, 1-month
       publication lag (PMI for month M is released the 1st business day of
       M+1; at month-end M the latest knowable print is M-1). Vote: rising
       PMI -> short duration (-1); falling -> long (+1); |3m change| < 0.5
       points -> neutral. (Source gives no lookback/threshold.)
  [R2] Earnings-revision momentum = 3m change in the monthly
       cross-sectional mean of the repo's rev_3m analyst-grade-revision
       panel (PIT, FMP-sourced; documented EPS-revision proxy). Vote:
       rising breadth -> short duration (-1); falling -> long (+1);
       |3m change| < 0.02 -> neutral. (Source gives no definition; IBES
       data is not available to us.)
  [R3] Bond price momentum = trailing 12m total return of TLT; positive ->
       long (+1), negative -> short (-1). (Lookback/sign convention ours.)
  [R4] Equity price momentum = trailing 12m total return of SPY; positive ->
       short (-1), negative -> long (+1). (Lookback/sign convention ours.)
  [R5] Carry-to-risk = (DGS10 - DGS1) / trailing-12m std of monthly DGS10
       changes; decile d (1-10) vs trailing 120 months of the same metric.
       Sizing: long stance -> w(TLT) = d/10, rest SHY; short stance ->
       w(SHY) = (11-d)/10, rest IEF (high carry pays you to own duration,
       so it scales long bets up and short bets down). (Source says only
       "carry-to-risk sized by decile vs 10-year range".)
  [R6] Long-only mapping of the paper's long/short/neutral duration stance:
       long -> TLT, short -> SHY, neutral (net vote 0) -> 100% IEF.
  [R7] Trailing-month hygiene (data plumbing, not signal): the last
       calendar month is dropped only when its last trading day is more
       than 3 days before the calendar month-end (a genuinely partial
       month). A complete month ending on a Friday (gap <= 3 days) is
       kept — the old exact-equality check dropped every such month and
       left stale 1-month-old votes via ffill. Fixed 2026-10-13.
  Replication status: labeled reconstruction (see SOURCE).

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 2012-04-02 -> 2026-10-14;
  observed, not inferred.)
  - Episode 1: 2020-08-04 -> 2022-10-24: -16.14% (not recovered as of
    2026-10-14). Cause: 2022 hiking-cycle bond bear. Mechanism: net votes
    hovered near zero into the Aug 2020 bond top (PMI/earnings long-votes
    canceled by equity/bond short-votes), leaving the strategy 100% IEF;
    as 2022 unfolded the short votes arrived but only gradually rotated
    toward SHY, so it wore most of the drawdown. Lesson: the "neutral" IEF
    default is not a safe harbor in a bond bear market.
  - Episode 2: 2012-06-01 -> 2013-09-05: -10.08% (recovered 2015-01-05).
    Cause: 2013 taper tantrum. Mechanism: same deadlock — 100% IEF through
    the sharp mid-2013 yield spike; the 12m bond-momentum leg was still
    voting long from the pre-tantrum rally while PMI voted short.
  - Episode 3: 2016-07-08 -> 2018-02-21: -8.99% (recovered 2019-08-05).
    Cause: 2016-2018 steady yield grind higher. Mechanism: 100% IEF again;
    slow-moving votes never built a short-duration consensus, so the
    strategy collected the full slow bleed of intermediate duration.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for strategy_jpmduration.py;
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
  If the docstring and the code disagree, the code is wrong until proven
  otherwise — fix the code, then the docs. Do not "fix" the docs to match a
  buggy implementation. Stale docs are worse than no docs: when in doubt,
  mark a section "needs review" rather than leaving a wrong statement.
  THIS FILE IS A LABELED RECONSTRUCTION: never present its rules or results
  as J.P. Morgan's, and never remove the banner at the top of this docstring.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))

# Reconstruction parameters [R1]-[R5] — OUR SPEC, not JPM's.
PMI_MOM_MONTHS = 3  # [R1] PMI momentum lookback (months)
PMI_NEUTRAL_BAND = 0.5  # [R1] |3m PMI change| below this -> neutral vote
EARNREV_MOM_MONTHS = 3  # [R2] earnings-revision breadth change lookback
EARNREV_NEUTRAL_BAND = 0.02  # [R2] |3m breadth change| below this -> neutral
BOND_MOM_MONTHS = 12  # [R3] TLT momentum lookback (months)
EQ_MOM_MONTHS = 12  # [R4] SPY momentum lookback (months)
CARRY_RISK_MONTHS = 12  # [R5] yield-vol window for carry-to-risk
CARRY_DECILE_MONTHS = 120  # [R5] 10-year range for the decile


# Per-algorithm ticker roles — the single place to update tickers for
# JPMDuration. Algo logic reads tickers from self.config["tickers"], never
# from literals.
_TICKERS = {
    "bond_long": "TLT",  # long-duration leg
    "bond_mid": "IEF",  # intermediate-duration (neutral stance)
    "cash": "SHY",  # short-duration / cash leg
    "equity": "SPY",  # equity-momentum signal input
}

# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. Without this, the "PMI" column literal was discovered as a Yahoo
# ticker (a 2025 IPO), truncating the common period and skipping the run.
DATA_SOURCES = {
    "yahoo": ["TLT", "IEF", "SHY", "SPY"],
    "fmp": [],
    "fred": ["DGS10", "DGS1"],
    "parquet": ["earnrev_revision.parquet"],
    "csv": ["jpmduration_macro.csv", "fred_cache.csv"],
}


# ============================================================
# MODE REGISTRY
# ============================================================
JPMDURATION_MODE_REGISTRY = {
    "jpmduration": {
        "tickers": _TICKERS,
        "label": "*** LABELED RECONSTRUCTION *** 5-signal monthly duration "
        "framework (PMI momentum, earnings-revision momentum, bond "
        "price momentum, equity price momentum votes + carry-to-risk "
        "decile sizing), long-only via TLT/IEF/SHY",
        "citation": "J.P. Morgan Asset Management, 'JPM View' (Apr 2024, "
        "leaked PDF — unverifiable). Signal internals partially "
        "reconstructed; all thresholds/lookbacks are our spec. "
        "DO NOT ATTRIBUTE.",
    },
}

MODE_REGISTRY = JPMDURATION_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"JPMDuration": ["jpmduration"]}


# ============================================================
# SIGNAL HELPERS (pure functions, trailing-only)
# ============================================================
def _load_pmi() -> pd.Series:
    """Monthly ISM Manufacturing PMI, month-end stamped."""
    from data.ensure_cache import ensure_cache

    path = ensure_cache("jpmduration_macro.csv")
    p = pd.read_csv(path, index_col=0, parse_dates=True)["PMI"].astype(float)
    p.index = pd.to_datetime(p.index).to_period("M").to_timestamp("M")
    return p.sort_index()


def _load_carry_inputs():
    """Monthly DGS10 / DGS1 (FRED), month-end stamped."""
    from data_loader import load_fred_series

    cache = os.path.join(HERE, "data", "fred_cache.csv")
    d10 = load_fred_series("DGS10", cache_path=cache)
    d1 = load_fred_series("DGS1", cache_path=cache)
    if d10 is None or d1 is None:
        raise RuntimeError("DGS10/DGS1 unavailable from data/fred_cache.csv")
    out = pd.DataFrame({"d10": d10.astype(float), "d1": d1.astype(float)})
    out.index = pd.to_datetime(out.index).to_period("M").to_timestamp("M")
    # fred_cache.csv is a DAILY panel: load_fred_series ffill()s the monthly
    # yields across every day of the month, so the month-end conversion
    # above collapses ~30 daily rows onto one label and reindex() refuses
    # duplicate labels (Nov 10 run). Values within a month are identical
    # (one ffilled observation), so keep the last row per month.
    out = out[~out.index.duplicated(keep="last")]
    return out.sort_index().dropna()


def _load_earnrev_breadth(signal_months: pd.DatetimeIndex) -> pd.Series:
    """Monthly earnings-revision breadth: cross-sectional mean of the PIT
    rev_3m analyst-grade-revision panel (FMP-sourced; documented EPS-revision
    proxy, cf. strategy_earnrev.py). [R2]"""
    rev_path = os.path.join(HERE, "data", "earnrev_revision.parquet")
    if not os.path.exists(rev_path):
        raise RuntimeError(f"{rev_path} missing — required for [R2]")
    d = pd.read_parquet(rev_path)
    cols = [c for c in d.columns if (isinstance(c, tuple) and c[0] == "rev_3m")]
    panel = d[cols].copy()
    panel.columns = [c[1] for c in cols]
    panel.index = pd.to_datetime(panel.index)
    breadth = panel.mean(axis=1, skipna=True)
    breadth = breadth.reindex(signal_months)
    return breadth.astype(float)


# ============================================================
# STRATEGY
# ============================================================
class JPMDuration(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "JPMDuration":
        key = mode.lower()
        if key not in JPMDURATION_MODE_REGISTRY:
            raise ValueError(f"Unknown jpmduration mode: {mode}")
        cfg = JPMDURATION_MODE_REGISTRY[key].copy()
        return JPMDuration(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="jpmduration", config=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.bond_long = tickers["bond_long"]
        self.bond_mid = tickers["bond_mid"]
        self.cash = tickers["cash"]
        self.equity = tickers["equity"]
        self.investable = [self.bond_long, self.bond_mid, self.cash]

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable + [self.equity] if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        # Binding constraint: earnings-revision panel (starts 2011-12) +
        # EARNREV_MOM_MONTHS for the breadth change -> ~2012-03. Everything
        # else (PMI 1948+, 12m price momentum, 120m carry decile) is ample.
        breadth_start = pd.Timestamp("2011-12-31")
        start = (breadth_start.to_period("M") + EARNREV_MOM_MONTHS).to_timestamp("M")
        # also need 12m price history for the momentum legs
        tlt = prices_daily[self.bond_long].dropna()
        need = tlt.index[0] + pd.DateOffset(months=BOND_MOM_MONTHS + 1)
        need = (need.to_period("M") + 1).to_timestamp("M") - pd.offsets.MonthEnd(0)
        return max(start, need)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily
        # calendar month-ends with real data; drop a trailing partial month.
        # Only drop when the last trading day is more than 3 days before the
        # calendar month-end: a complete month ending on a Friday (e.g.
        # May 2026: last trade Fri 5/29, calendar end Sun 5/31) must be KEPT.
        # The old exact-equality check dropped every such month, leaving
        # stale 1-month-old votes via ffill. (Fixed 2026-10-13.)
        me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        last = me[-1]
        cal_end = last.to_period("M").to_timestamp("M")
        if (cal_end - last).days > 3:
            me = me[:-1]
        # calendar month-end for each trading month-end (macro series live
        # on the calendar grid; prices on the trading grid)
        cal = me.to_period("M").to_timestamp("M")

        pmi = _load_pmi()  # calendar month-end indexed
        carry_in = _load_carry_inputs()  # calendar month-end indexed
        breadth_cal = _load_earnrev_breadth(cal)

        # month-end closes for the price-momentum legs (trading grid)
        tlt_me = px[self.bond_long].reindex(me).astype(float)
        spy_me = px[self.equity].reindex(me).astype(float)

        # --- [R1] PMI momentum, 1-month publication lag, positional ---
        pmi_cal = pmi.reindex(cal).ffill()
        # at signal month i the latest knowable PMI is month i-1
        dpmi = pmi_cal.shift(1) - pmi_cal.shift(1 + PMI_MOM_MONTHS)
        v_pmi = pd.Series(0.0, index=me)
        v_pmi = v_pmi.where(~(dpmi.values > PMI_NEUTRAL_BAND), -1.0)
        v_pmi = v_pmi.where(~(dpmi.values < -PMI_NEUTRAL_BAND), 1.0)
        v_pmi = v_pmi.where(dpmi.notna().values, 0.0)

        # --- [R2] earnings-revision momentum: 3m change in breadth ---
        db = breadth_cal.diff(EARNREV_MOM_MONTHS)
        v_er = pd.Series(0.0, index=me)
        v_er = v_er.where(~(db.values > EARNREV_NEUTRAL_BAND), -1.0)
        v_er = v_er.where(~(db.values < -EARNREV_NEUTRAL_BAND), 1.0)
        v_er = v_er.where(db.notna().values, 0.0)

        # --- [R3]/[R4] 12m price momentum (positional, trading grid) ---
        r_bond = tlt_me / tlt_me.shift(BOND_MOM_MONTHS) - 1.0
        r_eq = spy_me / spy_me.shift(EQ_MOM_MONTHS) - 1.0
        v_bond = pd.Series(0.0, index=me)
        v_bond = v_bond.where(~(r_bond > 0), 1.0)
        v_bond = v_bond.where(~(r_bond < 0), -1.0)
        v_bond = v_bond.where(r_bond.notna() & (r_bond != 0), 0.0)
        v_eq = pd.Series(0.0, index=me)
        v_eq = v_eq.where(~(r_eq > 0), -1.0)
        v_eq = v_eq.where(~(r_eq < 0), 1.0)
        v_eq = v_eq.where(r_eq.notna() & (r_eq != 0), 0.0)

        # --- [R5] carry-to-risk + 10y decile (calendar grid, positional) ---
        d10_cal = carry_in["d10"].reindex(cal).ffill()
        d1_cal = carry_in["d1"].reindex(cal).ffill()
        carry = d10_cal - d1_cal
        risk = carry.diff().rolling(CARRY_RISK_MONTHS, min_periods=CARRY_RISK_MONTHS).std()
        ctr = carry / risk.replace(0.0, np.nan)
        ctr_v = ctr.values
        dec = np.full(len(ctr_v), np.nan)
        for i in range(len(ctr_v)):
            if np.isnan(ctr_v[i]) or i + 1 < CARRY_DECILE_MONTHS:
                continue
            w = ctr_v[i + 1 - CARRY_DECILE_MONTHS : i + 1]
            w = w[~np.isnan(w)]
            if len(w) < CARRY_DECILE_MONTHS:
                continue
            rank = float((w <= ctr_v[i]).sum()) / len(w)
            dec[i] = min(10, max(1, int(np.ceil(10.0 * rank))))
        decile = pd.Series(dec, index=me)

        votes = pd.DataFrame({"pmi": v_pmi, "earnrev": v_er, "bond": v_bond, "equity": v_eq}, index=me)
        net = votes.sum(axis=1)
        # no pre-history emission: rows where any vote input is missing stay
        # inactive (all-zero weights), never ffilled into fake positions
        no_input = (
            pmi_cal.isna().values
            | breadth_cal.isna().values
            | tlt_me.isna().values
            | spy_me.isna().values
            | decile.isna().values
        )
        ok = ~no_input
        net = net.mask(~ok)

        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        # [R5]/[R6] long-only mapping with carry-decile sizing
        long_m = ok & (net > 0)
        short_m = ok & (net < 0)
        neut_m = ok & (net == 0)
        s_long = (decile[long_m] / 10.0).fillna(0.5)
        W.loc[long_m, self.bond_long] = s_long
        W.loc[long_m, self.cash] = 1.0 - s_long
        s_short = ((11.0 - decile[short_m]) / 10.0).fillna(0.5)
        W.loc[short_m, self.cash] = s_short
        W.loc[short_m, self.bond_mid] = 1.0 - s_short
        W.loc[neut_m, self.bond_mid] = 1.0

        sums = W.loc[ok].sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"JPMDuration weights do not sum to 1.0. First bad date: {W.index[ok][bad][0]}")
        # rows with no input stay all-zero (inactive) — never ffilled later
        self._votes = votes
        self._net = net
        self._decile = decile
        return W

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        # zero-weight (pre-input) rows ffill as zero only if the first
        # monthly row is zero; guard explicitly: nothing before start_date.
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily JPMDuration weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Do NOT strip before computing signals: the carry decile needs the
        # full 10y+ yield history; compute_valid_start_date enforces the
        # warmup on the full frame instead.
        return self.run_daily_direct(S)


# ============================================================
# MAIN — smoke test
# ============================================================
from taa_common.metrics import stats_from_weights_c4de839 as _stats_from_weights


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    need = list(_TICKERS.values())
    print(f"Loading prices ({', '.join(need)})...")
    prices = load_prices_with_fallback(need)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    algo = JPMDuration.from_registry("jpmduration")
    res = algo.run(prices)
    s, eq, rets = _stats_from_weights(res.B, res.X)
    start = res.B[res.B.sum(axis=1) > 1e-12].index[0]
    print(f"\n>>> jpmduration  {start.date()} -> {eq.index[-1].date()}")
    for k in ("CAGR", "Sharpe", "MaxDD", "Volatility"):
        if k in s:
            print(f"    {k}: {s[k]}")

    # --- diagnostics ---
    W = algo._compute_monthly_weights(prices)
    start_me = start.to_period("M").to_timestamp("M")
    W = W.loc[W.index >= start_me]
    net = algo._net.loc[algo._net.index >= start_me]
    alloc = W.idxmax(axis=1).value_counts()
    print("\nNet-vote distribution:")
    print(net.value_counts().sort_index().to_string())
    print("\nDominant-allocation months:")
    print(alloc.to_string())
    assert (W.loc[net.notna()].sum(axis=1) == 1.0).all()
    print("\nWeight-sum checks passed.")

    # --- benchmark: buy-and-hold IEF (intermediate duration) ---
    pxb = prices[[_TICKERS["bond_mid"]]].loc[start:].dropna()
    Xb = pxb.pct_change().add(1.0).fillna(1.0)
    Bb = pd.DataFrame(1.0, index=Xb.index, columns=[_TICKERS["bond_mid"]])
    sb, eqb, _ = _stats_from_weights(Bb, Xb)
    print("\nBenchmark buy-and-hold IEF (same window):")
    for k in ("CAGR", "Sharpe", "MaxDD", "Volatility"):
        if k in sb:
            print(f"    {k}: {sb[k]}")

    # --- worst drawdown episodes (for DRAWDOWN ANATOMY) ---
    roll_max = eq.cummax()
    dd = eq / roll_max - 1.0
    print("\nWorst drawdown episodes (strategy):")
    tmp = dd.copy()
    for _ in range(3):
        trough = tmp.idxmin()
        peak = eq.loc[:trough].idxmax()
        depth = tmp.min()
        rec = eq.loc[trough:][eq.loc[trough:] >= eq.loc[peak]]
        rec_date = rec.index[0].date() if len(rec) else "not recovered"
        pos = res.B.loc[peak].to_dict()
        print(
            f"  peak {peak.date()} -> trough {trough.date()}: "
            f"{depth:.2%}, recovered {rec_date}; "
            f"position at peak: {pos}"
        )
        tmp.loc[peak:trough] = 0.0


if __name__ == "__main__":
    main()
