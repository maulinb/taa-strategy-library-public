#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site/paper: Quantpedia (2026), "Commodity Portfolio Strategy for a
    Potential 2026 Inflationary and Supply Shock Regime", published
    29-Apr-2026.
    URL: https://quantpedia.com/commodity-portfolio-strategy-for-a-potential-2026-inflationary-and-supply-shock-regime/
  - Status: RULE REPLICATION of a practitioner's published backtest
    (free Quantpedia research article with full methodology; performance
    tables are IMAGE-ONLY — no text figures — so validation is structural,
    not numeric).
  - What we implemented (from the article text):
    * Universe = 10 single-commodity ETFs: CANE (sugar), CPER (copper),
      CORN (corn), GLD (gold), PALL (palladium), PPLT (platinum),
      SLV (silver), SOYB (soybeans), USO (oil), WHEAT (wheat).
    * Variant (a) equal-weight baseline: 10% each, monthly rebalance.
    * Variant (b) 12-month cross-sectional momentum: at each month-end,
      rank all 10 by 12-month total return, hold the top M (M=3,4)
      equal-weighted, monthly rebalance.
    * Variant (c) STRONGEST per the article: cross-asset volatility
      targeting — at each month-end, estimate each ETF's trailing realized
      volatility, size positions inversely proportional to vol targeting
      a 10% per-ETF vol, THEN rank by 12-month momentum and hold the top 3.
  - Our deviations / labeled choices (the article is text-precise on the
    rule skeleton but omits some parameters):
    (a) Execution at the month-end close (weights set on the EOM bar,
        applied from the next day's return via the standard B.shift(1)
        convention) — the article rebalances monthly.
    (b) Trailing-vol window for the vol target: 63 trading days (~3M),
        annualized — the article does not state its vol window; labeled.
    (c) Momentum measured as 12-month total return on raw (unscaled)
        prices; vol targeting affects POSITION SIZING (w_i proportional to
        0.10/vol_i, renormalized to fully invested) — labeled
        interpretation of "scaled to a 10% volatility target before
        12-month momentum ranking + selection". The ranking step precedes
        selection; sizing is applied to the selected top-3.
    (d) Signals require the full 252-day momentum history + 63-day vol
        history (no partial-window warmup). All 10 ETFs must be valid at
        the signal date; leading NaNs (pre-inception, e.g. CANE/CPER/SOYB/
        WHEAT launch 2011) stay NaN — no forward tricks.
    (e) 0 bps transaction costs, 0% risk-free — the article's backtest
        convention (not stated; assumed neutral).
    (f) The article lists "WHEAT" as the wheat ETF; the live ticker is
        WEAT (Teucrium Wheat Fund) — saved as commshock_WHEAT_daily.csv.
        CANE/SOYB/WEAT start 2011-09-19 and CPER (the last inception)
        2011-11-15, so the effective strategy start is late 2012 after
        the 12M momentum warmup. (The sandbox docstring said all four
        start 2011-09-19; CPER's date is corrected here from the cache.)
  - Validation: the article's tables are image-only, so there is no
    published CAGR/Sharpe/MaxDD to match. Structural checks:
    (1) 12-month momentum must be the robust config family (article:
    "the 12-month lookback consistently emerges as the most robust
    parameter"); (2) the vol-targeted variant must deliver the strongest
    risk-adjusted results of the three variants (article: "volatility-
    targeted momentum delivers the strongest risk-adjusted results").
  - PROMOTION (2026-10-22, at Maulin's direction): promoted from
    research/sandbox/sandbox_strategy_commshock.py to this root file
    (sandbox file kept as record). Promotion changes are plumbing only —
    no rule changes:
    (1) data loads from repo-root data/commshock_<T>_daily.csv via
        ensure_cache (identical files the sandbox used, copied from
        research/sandbox/data/; builder data/pull_commshock_inputs.py
        and its ensure_cache registrations are reported to the
        coordinator — see WHERE TO FIND RESULTS);
    (2) per-mode "tickers" dicts added (universe role);
        SELF_LOADING + DATA_SOURCES declared;
    (3) panel index normalized to datetime64[ns] at load;
    (4) from_registry copies the registry entry (.copy(), incl. the
        nested tickers dict);
    (5) MONTH-END LABEL FIX (convention compliance, AGENT_PROCEDURES
        SS2.2): the sandbox sampled month-end bars with
        prices.resample("ME").last() — CALENDAR month-end labels — and
        sampled the trailing vol by reindexing on those labels. On the
        ~29% of month-ends falling on a weekend/holiday the vol lookup
        returned NaN, the month failed the all-valid mask, and its
        zero-weight row then forward-filled into B: 49 of 168 signal
        months (2013-04, 2013-07, ..., 2021-02, ...) were spent (almost)
        entirely in cash and the book was invested only ~71.5% of days.
        The root file uses trading_calendar.month_end(prices, "last")
        — identical VALUES, labels moved to the last trading day (the
        sibling strategy_commdualmom.py pattern) — so every signal
        month is decided and the book is invested 100% of days after
        the start. This is the one promotion change that moves the
        numbers vs the sandbox/ledger (see WHERE TO FIND RESULTS for
        both sets); the signal rule itself is unchanged.

ALGORITHM INTUITION:
  Commodity markets trend in long, lurching regimes (supply shocks,
  inventory cycles) but individual commodities have wildly different
  volatilities — natural gas/oil can swing 3-4x gold's vol. Raw momentum
  on commodities therefore over-selects the high-vol names: the "top 3
  by 12M return" is usually the three most volatile ETFs, and the
  portfolio inherits their crash dynamics. Volatility targeting fixes the
  risk budget first: each ETF is sized so it contributes ~10% vol, and
  THEN the momentum ranking picks which risk-normalized trends to ride.
  The bet is twofold: (1) commodity trends persist at the 12M horizon
  (the article's robust parameter), and (2) risk-normalization prevents
  the momentum screen from being a disguised long-volatility bet.

WHEN IT WORKS:
  Sustained commodity bull regimes with clear leadership — the post-2020
  inflation surge (energy/metals leadership), the 2007-2008 pre-GFC run.
  The vol-targeting shines when high-vol commodities (oil, palladium)
  lead: it keeps their position sizes honest so a leadership reversal
  doesn't crater the book. Equal-weight baseline benefits from broad,
  correlated commodity rallies.

WHEN IT DOESN'T:
  Commodity bear markets (2008 H2, 2014-2015, 2020 Q1): cross-sectional
  momentum with no absolute filter is forced to hold the "least declining"
  commodities — the article tests no SMA veto, unlike the dual-momentum
  sibling (strategy_commdualmom). Sharp V-reversals whipsaw the 12M rank
  (leadership flips while the lookback still credits the old leader).
  The vol-targeted variant underperforms in low-vol trending regimes
  where raw momentum's vol concentration would have paid.

PAPER-UNIQUE ITEMS:
  - Single-commodity ETF universe (10 names) vs the sector-ETF universe
    (DBA/DBB/DBE/DBP) of the sibling Quantpedia article — different
    granularity, no overlap with strategy_commdualmom.py.
  - Cross-asset volatility targeting (10% per-ETF target) as a PRE-STEP to
    momentum selection, not as a portfolio-level overlay.
  - No absolute trend filter anywhere in the article's variants — the edge
    is claimed to come from risk normalization alone.
  - Equal-weight baseline included as a named variant (the article's
    control).

DRAWDOWN ANATOMY:
  (Our track record starts 2012-11-30 — the all-10-valid date plus the
  12M warmup — so the 2008 GFC episode is outside our window; it is
  retained at the end as [inferred] from strategy type. Episodes 1-3
  are OBSERVED on the promoted root run, measured 2026-10-22, headline
  mode commshock_mom12_voltarget_top3.)
  - Episode 1 [observed]: the long commodity bear, peak 2013-02-05 ->
    trough 2017-05-18, -42.11%. Cause: grinding bear (the 2014-2016
    energy collapse inside it). Mechanism: 12M momentum keeps
    recently-strong commodities ranked high well into the decline
    (lookback inertia) and, with no absolute veto, the book stays long
    the "least-bad" names for years; the vol target only shrinks
    position sizes, it does not exit. Recovery: prior peak regained
    only 2022-03-01 — roughly nine years underwater, peak to recovery.
  - Episode 2 [observed]: the 2026 precious-metals reversal — the
    strategy's MaxDD — peak 2026-01-28 -> trough 2026-06-24, -42.12%,
    NOT recovered as of the last bar (2026-10-20; equity 2.04 vs the
    3.15 peak). Cause: parabolic-then-collapse metals tape (SLV
    105.6 -> 51.8, PPLT 24.5 -> 14.2, PALL 37.2 -> 21.1 between the
    peak and the trough). Mechanism: after the 2025 metals run, the
    12M rank held PALL/PPLT/SLV (then PPLT/SLV/USO) straight into the
    reversal — concentration plus momentum inertia, exactly the
    failure mode the vol target cannot fix (it sized SLV at 0.37,
    not zero). Lesson: the "strongest variant" label is a
    risk-adjusted statement, not a drawdown promise.
  - Episode 3 [observed]: 2022 post-spike reversal, peak 2022-05-16 ->
    trough 2022-07-22, -23.22%; recovery 2025-03-13. The book rode the
    post-invasion commodity spike up and the first leg of its
    normalization down.
  - Context [observed]: the equal-weight baseline's worst episode is
    even deeper — peak 2013-01-30 -> trough 2020-03-18 (COVID low),
    -49.91%, recovered 2022-03-04. Breadth diversifies the path, not
    the commodity beta.
  - Episode: 2008 GFC commodity collapse [inferred from strategy type;
    article tables are image-only; outside our 2012+ window].
    Cross-sectional momentum with no absolute veto holds "least-bad"
    commodities through the crash; expect concentrated variants to
    draw down on the order of the 2008 commodity complex. The
    vol-targeted variant should be shallower (smaller oil/palladium
    sizing at the top) but still directionally long commodities.
  - Lesson: unlike the dual-momentum sibling, this family has no cash
    veto; concentration (top-3) amplifies both legs. The vol target is
    a position-size control, not a drawdown control. (The sandbox
    file's shallower MaxDDs were flattered by its inadvertent ~29%
    cash months — see the PROMOTION note in SOURCE.)

WHERE TO FIND RESULTS:
  - Code: strategy_commshock.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_commshock.py.
  - Spec: docs/specs/strategy_commshock.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_commshock.py.
  - Source: Quantpedia article (URL in SOURCE; performance tables
    image-only — structural validation only).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (commshock_eq, commshock_mom12_top3, commshock_mom12_top4,
    commshock_mom12_voltarget_top3); rows added by the coordinator on
    the promotion commit (this file's author does not edit the map).
  - Data: data/commshock_<T>_daily.csv x10 (Yahoo daily frames,
    header=[0,1], Adj Close; WHEAT file holds live ticker WEAT).
    Builder data/pull_commshock_inputs.py (yfinance, start="2008-01-01",
    tickers CANE CPER CORN GLD PALL PPLT SLV SOYB USO + WEAT saved as
    commshock_WHEAT_daily.csv) and 10 registrations in
    data/ensure_cache.py mapping each commshock_<T>_daily.csv to it
    were added by the coordinator on the promotion commit. The caches
    in this tree are the validated sandbox copies, present on disk and
    gitignored (data/*.csv); ensure_cache returns them as-is.
  - Validation: the __main__ block below; library runner numbers in
    data/final_summary_report.strategy_commshock.csv (gitignored,
    regenerated by scoped runs).
  - Measured, ROOT file (Yahoo adjusted closes, 2012-11-30 ->
    2026-10-20, n=3492d, 0 bps, 0% cash; month-end labels on last
    trading days, book invested 100% of days — see the PROMOTION
    note in SOURCE):
      commshock_eq                  1.82% / 0.20 / -49.91%
      commshock_mom12_top3          5.42% / 0.35 / -44.19%
      commshock_mom12_top4          4.16% / 0.30 / -50.83%
      commshock_mom12_voltarget_top3 5.29% / 0.36 / -42.12%
    Structural validation PASSES on the root run, but NARROWLY: the
    vol-targeted variant has the best Sharpe (0.36 vs top-3's 0.35)
    and the shallowest MaxDD (-42.12%), at a slightly lower CAGR
    than plain top-3 (5.29% vs 5.42%); 12M momentum beats
    equal-weight on CAGR and Sharpe in both breadth variants (top-4's
    MaxDD, -50.83%, is the family's worst). The article's headline
    claim ("vol-targeted momentum strongest on risk-adjusted terms")
    replicates in direction, with a much thinner margin than the
    sandbox suggested.
  - Measured, SANDBOX file (superseded; calendar month-end labels,
    ~29% of months inadvertently in cash, which flattered every
    risk number — see SOURCE):
      commshock_eq                  3.96% / 0.38 / -33.02%
      commshock_mom12_top3          8.58% / 0.56 / -25.43%
      commshock_mom12_top4          6.18% / 0.45 / -33.75%
      commshock_mom12_voltarget_top3 8.35% / 0.57 / -24.23%
    (These are the recalibration-ledger numbers of 2026-10-22; the
    root numbers above supersede them. The ledger's "VALIDATED
    structural" verdict stands on ordering, but its margins were
    measured on the cash-flattered run.)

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT
DATA_DIR = os.path.join(HERE, "data")

# Explicit data sources (declare-then-use): the strategy self-loads the
# 10 per-ticker Yahoo daily frames in data/ (builder
# data/pull_commshock_inputs.py — to be registered in
# data/ensure_cache.py; see WHERE TO FIND RESULTS). SELF_LOADING
# (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "commshock_CANE_daily.csv",
        "commshock_CPER_daily.csv",
        "commshock_CORN_daily.csv",
        "commshock_GLD_daily.csv",
        "commshock_PALL_daily.csv",
        "commshock_PPLT_daily.csv",
        "commshock_SLV_daily.csv",
        "commshock_SOYB_daily.csv",
        "commshock_USO_daily.csv",
        "commshock_WHEAT_daily.csv",
    ],
}

# Per-algorithm ticker roles — the single place to update tickers.
# "WHEAT" is the article's name for the wheat ETF; the live ticker inside
# commshock_WHEAT_daily.csv is WEAT (see SOURCE deviation (f)).
UNIVERSE = ["CANE", "CPER", "CORN", "GLD", "PALL", "PPLT", "SLV", "SOYB", "USO", "WHEAT"]
MOM_LOOKBACK_DAYS = 252  # 12-month momentum formation window
VOL_LOOKBACK_DAYS = 63  # trailing vol window for the 10% vol target
VOL_TARGET = 0.10  # per-ETF annualized vol target (article's headline param)


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes for the 10-ETF single-commodity universe.

    Handles the yfinance >= 1.7 two-header CSV layout (Price/Ticker rows)
    plus the stray "Date" row, mirroring sandbox_strategy_acanto8a.py.
    """
    frames = {}
    for t in UNIVERSE:
        df = pd.read_csv(
            ensure_cache(f"commshock_{t}_daily.csv"),
            index_col=0,
            parse_dates=True,
            header=[0, 1],
        )
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]  # drop the stray "Date" row
        # Second header level is the live ticker (e.g. WEAT), which may
        # differ from our filename key (WHEAT) — match on level 0 only.
        lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
        s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
        s = s[~s.index.duplicated(keep="first")]
        frames[t] = s.rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan).ffill()
    px = px[px.index.dayofweek < 5]  # weekdays only
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (per-ticker CSVs parse at mixed resolutions).
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    return px


# ============================================================
# COMMODITY INFLATION-SHOCK MODE REGISTRY (4 modes)
# ============================================================
COMMSHOCK_MODE_REGISTRY = {
    "commshock_eq": {
        "label": "Commodity inflation-shock equal-weight baseline (10% x 10)",
        "tickers": {"universe": UNIVERSE},
        "variant": "eq",
        "breadth": 10,
        "voltarget": False,
        "citation": (
            "Quantpedia (2026) 'Commodity Portfolio Strategy for a "
            "Potential 2026 Inflationary and Supply Shock Regime', "
            "equal-weight baseline variant."
        ),
    },
    "commshock_mom12_top3": {
        "label": "Commodity inflation-shock 12M momentum top-3 equal-weight",
        "tickers": {"universe": UNIVERSE},
        "variant": "mom",
        "breadth": 3,
        "voltarget": False,
        "citation": ("Quantpedia (2026), 12-month cross-sectional momentum, top-3 variant."),
    },
    "commshock_mom12_top4": {
        "label": "Commodity inflation-shock 12M momentum top-4 equal-weight",
        "tickers": {"universe": UNIVERSE},
        "variant": "mom",
        "breadth": 4,
        "voltarget": False,
        "citation": ("Quantpedia (2026), 12-month cross-sectional momentum, top-4 variant."),
    },
    "commshock_mom12_voltarget_top3": {
        "label": (
            "Commodity inflation-shock 12M momentum top-3 with 10% per-ETF vol targeting (article's strongest variant)"
        ),
        "tickers": {"universe": UNIVERSE},
        "variant": "mom",
        "breadth": 3,
        "voltarget": True,
        "citation": (
            "Quantpedia (2026), cross-asset volatility targeting (10% vol target) + 12-month momentum selection, top-3."
        ),
    },
}

MODE_REGISTRY = COMMSHOCK_MODE_REGISTRY


@dataclass
class CommShockResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class CommShock(Algo):
    """Quantpedia commodity inflation-shock portfolio: EW / 12M momentum /
    vol-targeted 12M momentum, monthly rebalance."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # per-ticker frames via ensure_cache (data/commshock_<T>_daily.csv).
    SELF_LOADING = True

    def __init__(self, variant="eq", breadth=10, voltarget=False, mode="commshock_eq", **kwargs):
        super().__init__(min_history_days=MOM_LOOKBACK_DAYS + VOL_LOOKBACK_DAYS + 5, **kwargs)
        self.variant = variant
        self.breadth = breadth
        self.voltarget = voltarget
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CommShock":
        key = mode.lower()
        if key not in COMMSHOCK_MODE_REGISTRY:
            raise ValueError(f"Unknown commodity shock mode: {mode}")
        cfg = COMMSHOCK_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return CommShock(
            variant=cfg["variant"],
            breadth=cfg["breadth"],
            voltarget=cfg["voltarget"],
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> CommShockResults:
        prices = _load_prices()
        idx = prices.index

        # Month-end bars (last trading day of each calendar month).
        # trading_calendar.month_end: same values as resample("ME").last()
        # but labels on the last trading day — calendar labels put the
        # vol reindex on non-trading days (NaN -> month skipped; see the
        # PROMOTION note in the module docstring).
        me = month_end(prices, "last")
        me = me.dropna(how="all")

        # 12-month total return sampled at month-ends (full window required).
        mom = me / me.shift(12) - 1.0
        # Trailing 63-day realized vol, annualized, sampled at month-ends.
        daily_rets = prices.pct_change()
        vol = (daily_rets.rolling(VOL_LOOKBACK_DAYS, min_periods=VOL_LOOKBACK_DAYS).std() * np.sqrt(252)).reindex(
            me.index
        )

        px_me = me
        monthly_w = pd.DataFrame(0.0, index=me.index, columns=UNIVERSE)
        ok = mom.notna().all(axis=1) & vol.notna().all(axis=1) & px_me.notna().all(axis=1)

        for t in me.index[ok]:
            if self.variant == "eq":
                monthly_w.loc[t] = 1.0 / len(UNIVERSE)
                continue
            r = mom.loc[t].rank(ascending=False, method="first")
            leaders = r[r <= self.breadth].index.tolist()
            if not leaders:
                continue  # all cash at 0%
            if self.voltarget:
                v = vol.loc[t, leaders].clip(lower=1e-6)
                raw = VOL_TARGET / v
                w = raw / raw.sum()
                monthly_w.loc[t, leaders] = w
            else:
                monthly_w.loc[t, leaders] = 1.0 / len(leaders)

        # Expand to daily: weights decided at month-end close t are held for
        # the whole next month (B.shift(1) applies them from the next bar).
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        B = B.loc[me.index[ok].min() :]

        Xg = prices.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return CommShockResults(B=B, X=Xg, equity=equity)


__all__ = ["CommShock", "COMMSHOCK_MODE_REGISTRY", "CommShockResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in COMMSHOCK_MODE_REGISTRY:
        _smoke_algo = CommShock.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        _flag = " <== article's strongest" if "voltarget" in _smoke_mode else ""
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)}){_flag}")
    print(
        "article: performance tables are image-only; structural checks — "
        "vol-targeted momentum should lead on risk-adjusted terms."
    )
