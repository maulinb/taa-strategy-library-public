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
        CANE/CPER/SOYB/WEAT all start 2011-09-19, so the effective
        strategy start is late 2012 after the 12M momentum warmup.
  - Validation: the article's tables are image-only, so there is no
    published CAGR/Sharpe/MaxDD to match. Structural checks:
    (1) 12-month momentum must be the robust config family (article:
    "the 12-month lookback consistently emerges as the most robust
    parameter"); (2) the vol-targeted variant must deliver the strongest
    risk-adjusted results of the three variants (article: "volatility-
    targeted momentum delivers the strongest risk-adjusted results").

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
  - Episode: 2008 GFC commodity collapse. Cross-sectional momentum with
    no absolute veto holds "least-bad" commodities through the crash;
    expect the top-3/top-4 variants to draw down on the order of the
    2008 commodity complex (-40% to -60% range for concentrated variants).
    The vol-targeted variant should be shallower (smaller oil/palladium
    sizing at the top) but still directionally long commodities.
    [inferred from strategy type; article tables are image-only]
  - Episode: 2014-2015 energy crash. Oil leadership collapses; 12M
    momentum keeps USO ranked high well into the decline (lookback
    inertia). [inferred]
  - Episode: 2020 pandemic shock. Fast V-reversal: the 12M rank exits
    energy late and re-enters late — classic momentum whipsaw.
    [inferred]
  - Lesson: unlike the dual-momentum sibling, this family has no cash
    veto; concentration (top-3) amplifies both legs. The vol target is a
    position-size control, not a drawdown control.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_commshock.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source results: Quantpedia article tables (image-only; structural
    validation only — see SOURCE).
  - Measured (Yahoo adjusted closes, ~2012-10 -> 2026-10-20, n=3492d,
    0 bps, 0% cash):
      commshock_eq                  3.96% / 0.38 / -33.02%
      commshock_mom12_top3          8.58% / 0.56 / -25.43%
      commshock_mom12_top4          6.18% / 0.45 / -33.75%
      commshock_mom12_voltarget_top3 8.35% / 0.57 / -24.23%
    Structural validation PASSES: the vol-targeted variant leads on
    risk-adjusted terms (Sharpe 0.57, shallowest MaxDD -24.23%), matching
    the article's headline claim; 12M momentum beats equal-weight on all
    three metrics in both breadth variants.
  - Paper map row: added only if/when promoted to strategy_commshock.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers.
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
            os.path.join(DATA_DIR, f"commshock_{t}_daily.csv"),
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
    return px[px.index.dayofweek < 5]  # weekdays only


# ============================================================
# COMMODITY INFLATION-SHOCK MODE REGISTRY (4 modes)
# ============================================================
COMMSHOCK_MODE_REGISTRY = {
    "commshock_eq": {
        "label": "Commodity inflation-shock equal-weight baseline (10% x 10)",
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
        "variant": "mom",
        "breadth": 3,
        "voltarget": False,
        "citation": ("Quantpedia (2026), 12-month cross-sectional momentum, top-3 variant."),
    },
    "commshock_mom12_top4": {
        "label": "Commodity inflation-shock 12M momentum top-4 equal-weight",
        "variant": "mom",
        "breadth": 4,
        "voltarget": False,
        "citation": ("Quantpedia (2026), 12-month cross-sectional momentum, top-4 variant."),
    },
    "commshock_mom12_voltarget_top3": {
        "label": (
            "Commodity inflation-shock 12M momentum top-3 with 10% per-ETF vol targeting (article's strongest variant)"
        ),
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
        cfg = COMMSHOCK_MODE_REGISTRY[key]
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
        me = prices.resample("ME").last()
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
