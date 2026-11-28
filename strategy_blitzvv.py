#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Blitz & Van Vliet (2008) Global Tactical Cross-Asset Allocation (GTAA).

Implements David Blitz and Pim van Vliet's "Global Tactical Cross-Asset
Allocation: Applying Value and Momentum Across Asset Classes" (ERIM
ERS-2008-033-F&A, May 2008; Journal of Portfolio Management).

SOURCE:
  - Paper: David Blitz & Pim van Vliet (2008), "Global Tactical Cross-Asset
      Allocation: Applying Value and Momentum Across Asset Classes",
      ERIM Report Series ERS-2008-033-F&A.
      Author PDF: https://repub.eur.nl/pub/12598/ERS-2008-033-F&A.pdf
  - Replication status: VERIFIED (paper read directly; Exhibit 3/4/10
    construction details extracted from the author PDF).
  - What was implemented:
    - 12 assets ranked monthly on value and momentum; sorted into 4
      quartiles of 3 by the combined score; long-only top quartile and
      long-Q1/short-Q4 zero-net hedge (paper's main Exhibit 4 object).
    - Value score = yield - local risk-free - structural hurdle
      (equities: trailing E/P; bonds: YTM = term premium; REITs: D/P;
      cash: 0.0). Hurdles: govt bonds -1pp, IG -2pp, HY -6pp, EM -1pp,
      REITs -2pp (paper Exhibit 3).
    - Momentum: 1-month return; 12-1 month = cumulative return over the
      12 months ending the month before the signal month (paper: "12
      months excluding the most recent month").
    - Combined score = 50% value rank + 25% 1m-momentum rank +
      25.01% 12-1m-momentum rank (paper footnote ix: the extra 0.01pp
      avoids ties and tilts to the slower factor to limit turnover).
    - Vol-weighted sensitivity mode (paper Section "Robustness tests" /
      Exhibit 10): trailing 60m annualized vol per asset, lever/de-lever
      each quartile leg to a 10% target vol; cash excepted (zero vol).
    - Monthly signals on the last tradable day; next-trading-day execution
      via Convention A (B_d[t] = weights decided at close t, unshifted; the
      shared runner's B.shift(1) applies the one-day lag — no double shift);
      PIT data only. (Fixed 2026-10-13: the AlgoResult previously carried
      pre-shifted weights, double-lagging the runner's official returns.)
  - Our deviations (all labeled; ranking is cross-sectional so level
    approximations wash out, but the window and proxies differ):
    - D1 WINDOW: paper 1986-2007 on Datastream/MSCI/Lehman/Citigroup index
      data. Not replicable: those histories are proprietary and the ETF
      proxies start 1993-2007 (HYG/BIL/BWX 2007). Our window is the
      maximum feasible ETF window, signals from 2010-03, i.e. fully
      OUT-OF-SAMPLE vs the paper. No overlap with 1986-2007.
    - D2 ETF proxies for paper indices: SPY/MDY/VNQ/EWU/EWJ/EEM/TLT/LQD/
      HYG/BIL; German govt -> BWX (intl Treasury ETF, heavy Bund weight);
      Japanese govt -> IGOV (intl Treasury ETF, heavy JGB weight). Neither
      BWX nor IGOV is a pure single-country fund - documented proxy.
    - D3 Value panel from public sources (data/pull_blitzvv_valuation.py):
      US large-cap trailing E/P = Shiller splice (exact concept); US
      mid/UK/Japan/EM E/P unavailable monthly -> trailing-12m DIVIDEND
      yield, labeled substitution B1 (paper used D/P only for REITs);
      bond YTMs from FRED (DGS10; IG=(AAA+BAA)/2; HY=OAS+DGS10; German/JP
      10y); local risk-free = 3m T-bill/interbank (paper: 1M LIBOR).
    - D4 Simple (not log) returns for the hedge spread; paper Exhibit 4
      reports annualized LOG excess returns. Small definitional gap.
    - D5 Costs default 0 (paper's Exhibit 4 is before costs); turnover
      reported so Exhibit-8-style after-cost math can be applied.
  - Validation: paper (1986-2007, log excess, Datastream indices): hedge
    6.9% (1m) / 7.9% (12-1m) / 7.9% (value) / 11.9% combined, vol ~10%,
    IR 1.19. Ours (ETF proxies, fully OOS, simple returns, costs=0,
    refreshed 2026-10-14): hedge -3.2% (1m, from 2009-03) / +1.0%
    (12-1m) / +3.9% (value, from 2005-10) / +6.1% combined at 8.9% vol
    (IR 0.68); vol-weighted combined +5.5% at 7.1% vol (IR 0.78, from
    2014-02); long-only top quartile +9.2% / 0.82 / -34.3%. Turnover
    matches the paper's profile
    (combined 644% vs 728%; 1m 1743% vs 1675%; value 144% vs 234%;
    12-1m 524% vs 491% one-way annual) - the machinery replicates, the
    1986-2007 return levels do not (different window, different data).
    The 1m-momentum leg decayed OOS (-2.4%); value held up best.

ALGORITHM INTUITION:
  Value and momentum work across asset classes, not just within equities.
  Each month every asset gets a cheapness score (yield minus the local
  risk-free rate, hurdle-adjusted so structurally high-yield assets like
  HY don't permanently dominate) and two trend scores (last month and
  the prior year). The rank-average blends slow value (50%) with fast
  and slow momentum (25%/25.01%). Buying the cheapest/strongest quartile
  and shorting the priciest/weakest harvests cross-asset mispricing that
  the paper argues persists because few investors do full-fledged GTAA
  ("macro inefficiency" from insufficient smart money).

WHEN IT WORKS:
  When value and momentum disagree mildly across asset classes so the
  blend diversifies (paper: value loads negatively on UMD, momentum
  positively - they offset); persistent cross-asset trends (e.g. long
  bond bull market vs equities) and slow valuation divergences.
WHEN IT DOESN'T:
  Sharp cross-asset reversals (momentum legs whipsaw - the 1m leg's
  1675%/yr turnover is the expensive one); regime breaks where trailing
  yields mislead (e.g. 2022: bonds' term premium looked fine into a
  historic drawdown); the short leg bleeds in secular bull markets.
  Observed OOS: the value-only hedge lost money 2010-2026 (see DRAWDOWN
  ANATOMY) - the paper's 1986-2007 value premium did not persist here.

PAPER-UNIQUE ITEMS:
  - Cross-asset ranking of 12 assets (6 equity-like, 5 bond-like, cash)
    on a single value+momentum rank-average - unusual vs single-asset
    timing or within-equity factors.
  - Hurdle-adjusted yields: fixed structural subtractions (-1pp govt,
    -2pp IG, -6pp HY, -1pp EM, -2pp REITs) chosen so no asset is
    structurally preferred (paper: unadjusted HY would sit in the top
    value quartile 93% of the time).
  - Cash as a rankable 12th asset (value score identically 0).
  - 25.01% (not 25%) weight on the 12-1m leg - explicit tie-break.
  - Vol-target sensitivity: 60m trailing vol -> 10% target (Exhibit 10).

DRAWDOWN ANATOMY (all [observed], ETF/OOS window, costs=0):
  - blitzvv_hedge (combined, 2010-03->2026-10, MaxDD -24.2%):
    Feb 2018 - Mar 2021 (trough Mar 2020, -24.2%). Cause: COVID crash +
    2018-19 whipsaw. Mechanism: the 1m-momentum leg whipsawed on the
    V-reversal (short risk into the March 2020 crash then long into the
    rebound lag); value leg hurt as cheap assets (UK/EU-exposed via BWX,
    EM) kept underperforming. Recovery ~12 months.
  - blitzvv_hedge (combined): Mar 2015 - Oct 2017 (trough Oct 2016,
    -9.3%). Cause: 2015-16 grinding regime (China scare, oil collapse).
    Mechanism: momentum legs chopped as leadership rotated US->EM->US;
    the paper's 1m leg is the fragile one OOS.
  - blitzvv_hedge_value (2005-10->2026-10, MaxDD -37.4%):
    Nov 2005 - Jan 2012 (trough Feb 2009, -37.4%). Cause: GFC grinding
    bear. Mechanism: value kept buying the cheapest quartile (financials-
    heavy UK/EU equities, HY) into the 2008-09 collapse - classic value
    trap; the paper's 1986-2007 value premium (+7.9%) did not survive
    this episode. Recovery ~3 years.
  - blitzvv_hedge_mom1m (2009-03->2026-10, MaxDD -57.6%, never recovered
    by Oct 2026): Jul 2010 - Jun 2023 (-57.6%). Cause: secular decay of
    1-month cross-asset momentum OOS. Mechanism: 1743%/yr turnover churns
    through whipsaws; every sharp reversal (2011, 2015-16, 2018-Q4, 2020)
    resets the leg. Matches the paper's own warning that the 1m leg is
    the most cost/fragility-sensitive (Exhibit 8).
  - blitzvv_longonly (2010-03->2026-10, MaxDD -22.6%):
    Jan 2020 - Nov 2020 (trough Mar 2020, -22.6%). Cause: COVID flash
    crash. Mechanism: fully invested in top-quartile risk assets with no
    defensive gate; monthly cadence cannot exit intra-month. Also
    Jan 2022 - Feb 2024 (trough Sep 2022, -20.2%): 2022 bear - top
    quartile held duration-hit bonds/EM into the inflation shock.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: plots/strategy_blitzvv_<mode>.png dashboards
  - Valuation panel: data/blitzvv_valuation.csv
    (builder: data/pull_blitzvv_valuation.py)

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
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "BWX",
        "EEM",
        "EWJ",
        "EWU",
        "HYG",
        "IGOV",
        "LQD",
        "MDY",
        "SPY",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["blitzvv_valuation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PRICE_PATH = ensure_cache("taa_prices.csv")
VAL_PATH = ensure_cache("blitzvv_valuation.csv")

ASSETS = ["us_large", "us_mid", "reit", "uk", "japan", "em", "ust", "ig", "hy", "de_govt", "jp_govt", "cash"]

# Ticker ROLES for this strategy (per-algorithm convention): role -> ETF.
BLITZVV_TICKERS = {
    "us_large": "SPY",  # US large-cap equity
    "us_mid": "MDY",  # US mid-cap equity
    "reit": "VNQ",  # US REITs
    "uk": "EWU",  # UK equities
    "japan": "EWJ",  # Japan equities
    "em": "EEM",  # EM equities
    "ust": "TLT",  # US Treasuries
    "ig": "LQD",  # US IG corporate
    "hy": "HYG",  # US HY corporate
    "de_govt": "BWX",  # German govt bonds (intl Treasury ETF proxy)
    "jp_govt": "IGOV",  # Japanese govt bonds (intl Treasury ETF proxy)
    "cash": "BIL",  # cash (risk-free)
}

W_VALUE, W_MOM1, W_MOM121 = 0.50, 0.25, 0.2501  # paper footnote ix
VOL_TARGET = 0.10  # vol-weighted mode: lever/de-lever to 10% (paper)
VOL_WINDOW = 60  # trailing months for vol estimate (paper)

BLITZVV_MODE_REGISTRY = {
    "blitzvv_longonly": {
        "label": "Blitz-Van Vliet GTAA long-only top quartile (combined)",
        "signal": "combined",
        "long_short": False,
        "vol_weight": False,
        "cost_bps": 0.0,
        "tickers": dict(BLITZVV_TICKERS),
    },
    "blitzvv_hedge": {
        "label": "Blitz-Van Vliet GTAA long Q1 / short Q4 (combined)",
        "signal": "combined",
        "long_short": True,
        "vol_weight": False,
        "cost_bps": 0.0,
        "tickers": dict(BLITZVV_TICKERS),
    },
    "blitzvv_hedge_volw": {
        "label": "Blitz-Van Vliet GTAA hedge, vol-weighted to 10% (paper sensitivity)",
        "signal": "combined",
        "long_short": True,
        "vol_weight": True,
        "cost_bps": 0.0,
        "tickers": dict(BLITZVV_TICKERS),
    },
    "blitzvv_hedge_value": {
        "label": "Blitz-Van Vliet GTAA hedge, value signal only",
        "signal": "value",
        "long_short": True,
        "vol_weight": False,
        "cost_bps": 0.0,
        "tickers": dict(BLITZVV_TICKERS),
    },
    "blitzvv_hedge_mom1m": {
        "label": "Blitz-Van Vliet GTAA hedge, 1m momentum only",
        "signal": "mom1m",
        "long_short": True,
        "vol_weight": False,
        "cost_bps": 0.0,
        "tickers": dict(BLITZVV_TICKERS),
    },
    "blitzvv_hedge_mom121": {
        "label": "Blitz-Van Vliet GTAA hedge, 12-1m momentum only",
        "signal": "mom121",
        "long_short": True,
        "vol_weight": False,
        "cost_bps": 0.0,
        "tickers": dict(BLITZVV_TICKERS),
    },
}

MODE_PARAMS = list(BLITZVV_MODE_REGISTRY)


def monthly_stats(equity):
    # equity may be daily: resample to month-end before annualizing
    eq = (
        equity[equity.notna().any(axis=1)]
        .groupby(equity[equity.notna().any(axis=1)].index.to_period("M"))
        .tail(1)
        .dropna()
    )
    if len(eq) < 2:
        return {
            "Start": None,
            "End": None,
            "CAGR": np.nan,
            "Vol": np.nan,
            "Sharpe": np.nan,
            "MaxDD": np.nan,
            "Turnover": np.nan,
        }
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    mrets = eq.pct_change().dropna()
    vol = mrets.std() * np.sqrt(12)
    sharpe = (mrets.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
    }


def _rank_best_first(df):
    """Cross-sectional rank per row: higher score -> rank 1 (best)."""
    return df.rank(axis=1, ascending=False, method="average")


class BlitzVanVlietGTAA(Algo):
    """Blitz & Van Vliet (2008) GTAA: value+momentum quartiles."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="blitzvv_hedge", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.signal = self.config.get("signal", "combined")
        self.long_short = bool(self.config.get("long_short", True))
        self.vol_weight = bool(self.config.get("vol_weight", False))
        self.cost_bps = float(self.config.get("cost_bps", 0.0))
        self.tickers = dict(self.config.get("tickers", BLITZVV_TICKERS))
        self._px = None
        self._val = None

    @classmethod
    def from_registry(cls, mode="blitzvv_hedge", **kwargs):
        key = mode.lower()
        if key not in BLITZVV_MODE_REGISTRY:
            raise ValueError(f"Unknown Blitz-Van Vliet mode: {mode}")
        cfg = BLITZVV_MODE_REGISTRY[key].copy()
        cfg.update(kwargs)
        return cls(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        return [self.tickers[a] for a in ASSETS]

    # ----------------------------------------------------------
    # data
    # ----------------------------------------------------------
    def _build_px(self, px_raw):
        tickers = [self.tickers[a] for a in ASSETS]
        missing = [t for t in tickers if t not in px_raw.columns]
        if missing:
            raise KeyError(f"tickers missing from price data: {missing}")
        px = px_raw[tickers].copy()
        px.columns = ASSETS
        px = px.sort_index()
        # taa_prices.csv carries a union calendar (crypto tickers trade
        # weekends): ffill single-ticker gaps (loader contract), then
        # drop all-NaN rows so groupby-month tail(1) is the last
        # TRADABLE day and pct_change never spans a NaN weekend row
        # (which would zero out the following Monday's return).
        return px.ffill().dropna(how="all")

    def _load_val(self):
        if self._val is None:
            if not os.path.exists(VAL_PATH):
                raise FileNotFoundError(
                    f"Missing {VAL_PATH}: run data/pull_blitzvv_valuation.py (registered in data/ensure_cache.py)"
                )
            val = pd.read_csv(VAL_PATH, parse_dates=["date"])
            self._val = val.set_index("date").sort_index()
        return self._val

    def _load(self, prices_daily=None):
        if prices_daily is not None:
            return self._build_px(prices_daily), self._load_val()
        if self._px is None:
            if not os.path.exists(PRICE_PATH):
                raise FileNotFoundError(f"Missing {PRICE_PATH}: run data/pull_taa_prices.py")
            px_raw = pd.read_csv(PRICE_PATH, index_col=0, parse_dates=True)
            self._px = self._build_px(px_raw)
        return self._px, self._load_val()

    # ----------------------------------------------------------
    # signals
    # ----------------------------------------------------------
    def _monthly_panel(self, prices_daily=None):
        """Monthly closes (last tradable day), momentum, value, vol."""
        px, val = self._load(prices_daily)
        # last tradable day of each month (framework convention)
        C = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        mom1m = C.pct_change(fill_method=None)  # month-m return
        mom121 = C.pct_change(12, fill_method=None).shift(1)  # months m-12..m-1
        # value scores: valuation CSV is calendar month-end -> align by month
        v = self._val[[f"{a}_score" for a in ASSETS]].copy()
        v.index = v.index.to_period("M")
        v = v[~v.index.duplicated(keep="last")]
        vscores = v.reindex(C.index.to_period("M"))
        vscores.index = C.index
        vscores.columns = ASSETS
        # trailing 60m annualized vol of monthly total returns
        mret = C.pct_change(fill_method=None)
        vol60 = mret.rolling(VOL_WINDOW).std(ddof=1) * np.sqrt(12)
        return C, mom1m, mom121, vscores, vol60

    def _signal_scores(self, prices_daily=None):
        C, mom1m, mom121, vscores, vol60 = self._monthly_panel(prices_daily)
        rV = _rank_best_first(vscores)
        r1 = _rank_best_first(mom1m)
        r12 = _rank_best_first(mom121)
        combined = W_VALUE * rV + W_MOM1 * r1 + W_MOM121 * r12
        if self.signal == "combined":
            s = combined
        elif self.signal == "value":
            s = rV
        elif self.signal == "mom1m":
            s = r1
        elif self.signal == "mom121":
            s = r12
        else:
            raise ValueError(f"unknown signal {self.signal}")
        need = [s]
        if self.vol_weight:
            need.append(vol60)
        ok = pd.concat([x.notna().all(axis=1) for x in need], axis=1).all(axis=1)
        # no weights before every input exists for all 12 assets
        s = s.loc[ok]
        vol60 = vol60.loc[ok]
        return s, vol60, C

    # ----------------------------------------------------------
    # weights
    # ----------------------------------------------------------
    def _monthly_weights(self, prices_daily=None):
        s, vol60, C = self._signal_scores(prices_daily)
        W = pd.DataFrame(0.0, index=s.index, columns=ASSETS)
        for m in s.index:
            row = s.loc[m]
            order = sorted(ASSETS, key=lambda a: (row[a], a))  # deterministic
            q1, q4 = order[:3], order[-3:]
            if not self.long_short:
                W.loc[m, q1] = 1.0 / 3.0
            elif self.vol_weight:
                for a in q1:
                    # paper footnote xiv: risk-free asset excepted (zero vol)
                    w = 1.0 / 3.0 if a == "cash" else (1.0 / 3.0) * (VOL_TARGET / vol60.loc[m, a])
                    W.loc[m, a] = w
                for a in q4:
                    w = 1.0 / 3.0 if a == "cash" else (1.0 / 3.0) * (VOL_TARGET / vol60.loc[m, a])
                    W.loc[m, a] = -w
            else:
                W.loc[m, q1] = 1.0 / 3.0
                W.loc[m, q4] = -1.0 / 3.0
        return W

    # ----------------------------------------------------------
    # execution: signal at month-end close -> next trading day
    # (Convention A: B_d[t] = weights decided at close t, unshifted in the
    # AlgoResult; the shared runner's B.shift(1) applies the one-day lag.
    # The display equity below uses one explicit shift for the same timing.)
    # ----------------------------------------------------------
    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        if prices_daily is None:
            px, _ = self._load(None)
            Wm = self._monthly_weights(None)
        else:
            px, _ = self._load(prices_daily)
            Wm = self._monthly_weights(prices_daily)
        tickers = [self.tickers[a] for a in ASSETS]
        # daily decision-weight matrix in ticker space
        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        sig_pos = [px.index.get_loc(d) for d in Wm.index]
        for i, p in enumerate(sig_pos):
            nxt = sig_pos[i + 1] if i + 1 < len(sig_pos) else len(px)
            w = Wm.iloc[i]
            B_d.iloc[p:nxt] = [w[a] for a in ASSETS]
        r_daily = px.pct_change().fillna(0.0)
        r_daily.columns = tickers
        B_eff = B_d.shift(1).fillna(0.0)  # single shift: next-day execution
        gross = (B_eff * r_daily).sum(axis=1)
        # one-way turnover on rebalance days (excludes initial establishment)
        traded = B_d.diff().abs().sum(axis=1) / 2.0
        if len(sig_pos):
            traded.iloc[sig_pos[0]] = 0.0
        net = gross - self.cost_bps * traded
        # trim leading no-weight days: no weights before sufficient history
        first_eff = B_eff.abs().sum(axis=1).gt(1e-12).idxmax()
        net = net.loc[first_eff:]
        B_eff = B_eff.loc[first_eff:]
        r_daily = r_daily.loc[first_eff:]
        equity = initial_wealth * (1.0 + net.fillna(0.0)).cumprod()
        X = (1.0 + r_daily).fillna(1.0)
        # Convention A (fixed 2026-10-13): the AlgoResult carries the
        # UNSHIFTED decision weights B_d[t] = weights decided at close t;
        # the shared runner's B.shift(1) applies the one-day execution lag.
        # The old code returned the pre-shifted B_eff, so the runner's shift
        # stacked into a two-day stale signal (and disagreed with res._equity).
        B_out = B_d.loc[first_eff:]
        res = AlgoResult(X, B_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        years = (net.index[-1] - net.index[0]).days / 365.25
        res._turnover_ann = traded.loc[first_eff:].sum() / years
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=None)
        else:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


__all__ = ["BlitzVanVlietGTAA", "BLITZVV_MODE_REGISTRY"]


def main():
    from utils_plotting import plot_standard_dashboard

    print("Blitz & Van Vliet (2008) GTAA: value+momentum cross-asset quartiles")
    print(
        "Paper targets (1986-2007, log excess, Datastream indices): "
        "hedge 6.9% (1m) / 7.9% (12-1m) / 7.9% (value) / 11.9% combined, "
        "vol ~10%, IR ~1.2"
    )
    print("Ours: ETF proxies, OOS window (no overlap with paper sample).")
    algo0 = BlitzVanVlietGTAA.from_registry("blitzvv_hedge")
    px, _ = algo0._load()
    bench = (1.0 + px.pct_change().fillna(0.0).mean(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = BlitzVanVlietGTAA.from_registry(mode)
        try:
            res = algo.run_monthly_direct()
        except Exception as e:
            print(f"{mode:22s} FAILED: {e}")
            continue
        equity = res._equity
        stats = monthly_stats(equity)
        to = getattr(res, "_turnover_ann", np.nan)
        print(
            f"{mode:22s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%} "
            f"Turnover={to:6.1%}/yr"
        )
        out = os.path.join(HERE, "plots", f"strategy_blitzvv_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Blitz-Van Vliet GTAA {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    sys.exit(0)


if __name__ == "__main__":
    main()
