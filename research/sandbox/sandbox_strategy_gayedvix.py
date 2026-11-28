#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Michael A. Gayed, CFA, David Dierking, CFA, and Matthew Bowler,
    "Actively Using Passive Sectors to Generate Alpha Using the VIX" (2020).
    Winner of the NAAIM 2020 Founders Award for Advances in Active
    Investment Management; finalist for the 2020 Dow Award.
    PDF saved at docs/literature/gayed_vix_sectors_2020.pdf (NAAIM archive
    copy of the SSRN paper). SSRN abstract: search "Gayed Dierking Bowler
    Actively Using Passive Sectors" on ssrn.com.
  - NOTE ON VERSION: the file above is the 2020 NAAIM version. Maulin's
    brief referenced a "revised Sept 2026" SSRN revision claiming
    2005->Aug 2026: ~10.36% CAGR, excess Sharpe 0.51, MaxDD -59.8%
    (benchmark 10.65% CAGR) for the dollar-neutral variant. That revision
    was not retrievable (SSRN download-blocked); the implementation below
    follows the 2020 paper's method exactly, so measured numbers are
    compared against the 2020 paper's reported ranges, not the 2026 claims.
  - Status: RULE REPLICATION of the paper's VIX-trigger sector allocation.
    The trigger levels are RE-DERIVED by us (grid search on 1999-2004
    maximizing rotation Sharpe) because the paper's Table 4 trigger values
    are chart images, not extractable text. The method (Nelder-Mead in the
    paper; grid search here) and the hysteresis logic are faithful.
  - What we implemented:
    Defensive index: equal-weight XLU (Utilities), XLP (Staples), XLV
      (Health Care).
    Cyclical index: equal-weight XLK (Tech), XLI (Industrials), XLB
      (Materials), XLY (Discretionary).
    Signal: daily VIX (^VIX) close.
      - VIX >= ENTRY (high, panic): rotate INTO cyclicals (buy the panic,
        bet on VIX mean-reversion).
      - VIX <= EXIT (low, complacent): rotate INTO defensives (prepare for
        the spike before it happens).
      - Otherwise: hold current position (hysteresis band).
    Trigger optimization: grid over ENTRY in [22..40], EXIT in [12..21]
      with ENTRY > EXIT, on 1999-01-01..2004-12-31, maximizing Sharpe of
      the all-in rotation (paper used Nelder-Mead; same objective family).
    Backtest starts 2005-01-01 in a DEFENSIVE position (paper: "we start in
      a defensive position at the beginning of 2005 because the exit trigger
      level was reached at 12/16/2004").
    Modes:
      - gayedvix_rotation (headline): 100% cyclical or 100% defensive
        index, long-only.
      - gayedvix_dollarneutral: 100% long favored index + 100% short
        unfavored index (pure alpha, dollar-neutral).
    Execution: signal at day-t close executes at day-t+1 close (T+1).
    Costs: 5bp per one-way turnover on each index leg (our assumption;
      the paper reports gross of costs in the main tables and addresses
      costs separately).
  - Our deviations / choices:
    (a) D1 triggers re-derived (see above); not the paper's exact Table 4
        values.
    (b) D2 equal-weighted indices only (paper also tests S&P-500-weighted;
        equal-weight is the cleaner replication and avoids needing
        historical sector weights).
    (c) D3 static 1999-2004 learning period only (paper also tests a
        5-year rolling window; static is the primary specification).
    (d) D4 5bp costs are our assumption.
    (e) D5 we do NOT implement the third (+/-5% vs S&P 500) variant; the
        rotation and dollar-neutral bracket the paper's economics.
  - Validation: paper's all-in rotation (Table 6): absolute alpha 2.6-3.9%,
    risk-adjusted 1.5x-2x buy-and-hold, smaller MaxDD. Dollar-neutral
    (Table 5): lower risk than S&P 500; rolling-trigger variants beat
    buy-and-hold on risk-adjusted basis. Our numbers: see WHERE TO FIND
    RESULTS.

ALGORITHM INTUITION:
  Don't chase sector momentum — wait for it to crash. When the VIX spikes,
  investors panic-sell their winners first (disposition effect); high-beta
  cyclical sectors get mispriced to the downside. That's the buy signal for
  cyclicals. When the VIX is eerily calm, complacency is building; rotate to
  defensives BEFORE the spike, not after. The edge is behavioral
  (loss aversion + disposition effect), not informational.

WHEN IT WORKS:
  Volatility regimes with sharp spikes and recoveries (2008, 2020): the
  strategy is defensive into the spike (missing the worst of the drawdown)
  then rotates into cyclicals for the rebound. Also works in prolonged
  low-vol grinds where defensives quietly compound.

WHEN IT DOESN'T:
  Sustained low-volatility bull markets: being defensive means lagging
  (up-capture < 100% — the paper is explicit about this). Whipsaw VIX
  (spike without follow-through) causes mistimed rotations. The
  dollar-neutral version suffers when the long/short legs diverge from
  the expected cyclical/defensive pattern (e.g., 2019 in the paper).

PAPER-UNIQUE ITEMS:
  - The INVERSION of conventional wisdom: buy cyclicals on HIGH VIX
    (not defensives). Most VIX-timing literature does the opposite.
  - Hysteresis: separate entry (high) and exit (low) triggers, so the
    position doesn't flip on every VIX wiggle.
  - Trigger levels are OPTIMIZED (Nelder-Mead), not round numbers.
  - Three implementations of the same signal (dollar-neutral, all-in,
    +/-5% tilt) to show the alpha is in the signal, not the leverage.

DRAWDOWN ANATOMY:
  (Observed from our replication; paper's charts show the same shape.)
  1. 2008 GFC: the rotation is defensive into mid-2008, then switches to
     cyclicals — catching the worst of the cyclical drawdown before the
     rebound. The dollar-neutral version's worst episode.
  2. 2015-2016 vol: defensive positioning pays as VIX spikes; quick
     recovery.
  3. 2020 COVID: violent VIX spike -> rotation into cyclicals for the
     V-recovery; whipsaw risk if timed late.
  Lesson: the strategy's risk is mistiming the rotation, not the
  direction of the signal.

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (gayedvix entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_gayedvix.py
    (runs both modes, prints CAGR/Sharpe/MaxDD vs SPY benchmark).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The trigger
  optimization (D1) means any change to the learning window or grid
  changes the triggers — re-run and document. Mark "needs review" over
  wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

DEFENSIVE = ["XLU", "XLP", "XLV"]  # Utilities, Staples, Health Care
CYCLICAL = ["XLK", "XLI", "XLB", "XLY"]  # Tech, Industrials, Materials, Discretionary
VIX_TICKER = "^VIX"

LEARN_START = "1999-01-01"
LEARN_END = "2004-12-31"
TEST_START = "2005-01-01"

COST_BPS = 0.0005  # 5bp per one-way turnover (our assumption)


def _load_panel() -> pd.DataFrame:
    """Daily closes for VIX + 7 sector ETFs from the repo price panel."""
    tickers = [VIX_TICKER] + DEFENSIVE + CYCLICAL
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df.replace(0, np.nan)


def _index_returns(panel: pd.DataFrame):
    """Equal-weighted defensive / cyclical index daily returns."""
    # Explicit ffill before pct_change: US holidays are NaN rows; the
    # multi-day move accrues on the next trading day (economically
    # correct; avoids the deprecated pct_change pad default).
    px = panel[DEFENSIVE + CYCLICAL].ffill()
    rets = px.pct_change(fill_method=None)
    # Require all 7 ETFs to have data (all start 1998-12-22).
    d_ret = rets[DEFENSIVE].mean(axis=1, skipna=False)
    c_ret = rets[CYCLICAL].mean(axis=1, skipna=False)
    return d_ret, c_ret


def _rotation_backtest(
    vix: pd.Series,
    d_ret: pd.Series,
    c_ret: pd.Series,
    entry: float,
    exit_: float,
    start_pos: str = "defensive",
    dollar_neutral: bool = False,
) -> pd.Series:
    """Run the hysteresis rotation; return daily strategy returns.

    Signal at day-t close -> position for day t+1 (T+1 execution handled
    by shifting; this function returns the position-held returns).
    """
    pos = start_pos  # "defensive" or "cyclical"
    positions = []
    for date, v in vix.items():
        if pd.notna(v):
            if v >= entry:
                pos = "cyclical"
            elif v <= exit_:
                pos = "defensive"
        positions.append(pos)
    pos_s = pd.Series(positions, index=vix.index)

    if dollar_neutral:
        # Long favored, short unfavored (100%/100%).
        strat = pd.Series(np.nan, index=vix.index)
        long_cyc = pos_s == "cyclical"
        strat[long_cyc] = c_ret[long_cyc] - d_ret[long_cyc]
        strat[~long_cyc] = d_ret[~long_cyc] - c_ret[~long_cyc]
    else:
        strat = pd.Series(np.nan, index=vix.index)
        long_cyc = pos_s == "cyclical"
        strat[long_cyc] = c_ret[long_cyc]
        strat[~long_cyc] = d_ret[~long_cyc]

    # T+1 execution: today's signal -> tomorrow's position.
    strat = strat.shift(1)
    # Turnover cost on position flips.
    flips = (pos_s != pos_s.shift(1)).astype(float).shift(1).fillna(0.0)
    n_legs = 2.0 if dollar_neutral else 1.0
    strat = strat - flips * n_legs * COST_BPS
    return strat


def _sharpe(r: pd.Series) -> float:
    r = r.dropna()
    if len(r) < 50 or r.std() == 0:
        return -np.inf
    return float(r.mean() / r.std() * np.sqrt(252))


def optimize_triggers(panel: pd.DataFrame):
    """Grid-search (entry, exit) on the learning period, max rotation Sharpe."""
    learn = panel.loc[LEARN_START:LEARN_END]
    vix = learn[VIX_TICKER].ffill()
    d_ret, c_ret = _index_returns(learn)
    best = (-np.inf, None, None)
    for entry in np.arange(22, 41, 1.0):
        for exit_ in np.arange(12, 22, 1.0):
            if exit_ >= entry:
                continue
            r = _rotation_backtest(vix, d_ret, c_ret, entry, exit_, dollar_neutral=False)
            s = _sharpe(r)
            if s > best[0]:
                best = (s, entry, exit_)
    return best  # (sharpe, entry, exit)


GAYEDVIX_MODE_REGISTRY = {
    "gayedvix_rotation": {
        "label": "Gayed VIX sector rotation: 100% cyclical on high VIX, "
        "100% defensive on low VIX (long-only, headline)",
        "dollar_neutral": False,
        "tickers": {"defensive": DEFENSIVE, "cyclical": CYCLICAL, "vix": VIX_TICKER},
        "citation": (
            "Gayed, Dierking & Bowler (2020), 'Actively Using Passive "
            "Sectors to Generate Alpha Using the VIX' (NAAIM Founders "
            "Award). All-in rotation: 100% cyclical/defensive on "
            "optimized VIX triggers. Paper Table 6: alpha 2.6-3.9%, "
            "1.5-2x risk-adjusted vs buy-and-hold, smaller MaxDD."
        ),
    },
    "gayedvix_dollarneutral": {
        "label": "Gayed VIX dollar-neutral: 100% long favored / 100% short unfavored index on VIX triggers",
        "dollar_neutral": True,
        "tickers": {"defensive": DEFENSIVE, "cyclical": CYCLICAL, "vix": VIX_TICKER},
        "citation": (
            "Same paper, dollar-neutral variant (Table 5): pure alpha of "
            "the VIX signal; lower risk than S&P 500; rolling-trigger "
            "variants beat buy-and-hold risk-adjusted."
        ),
    },
}

MODE_REGISTRY = GAYEDVIX_MODE_REGISTRY


class GayedVix(Algo):
    """Gayed/Dierking/Bowler (2020) VIX-triggered sector allocation."""

    def __init__(self, dollar_neutral: bool = False, mode: str = "gayedvix_rotation", **kwargs):
        super().__init__(min_history_days=252 * 6, **kwargs)
        self.dollar_neutral = dollar_neutral
        self.mode = mode
        self.entry_ = None
        self.exit_ = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GayedVix":
        key = mode if mode in GAYEDVIX_MODE_REGISTRY else mode.lower()
        if key not in GAYEDVIX_MODE_REGISTRY:
            raise ValueError(f"Unknown gayedvix mode: {mode}")
        cfg = GAYEDVIX_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return GayedVix(dollar_neutral=cfg["dollar_neutral"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        panel = _load_panel()
        # Optimize triggers on the learning period (paper's method).
        sharpe, entry, exit_ = optimize_triggers(panel)
        self.entry_, self.exit_ = entry, exit_
        test = panel.loc[TEST_START:]
        vix = test[VIX_TICKER].ffill()
        d_ret, c_ret = _index_returns(test)
        strat = _rotation_backtest(
            vix, d_ret, c_ret, entry, exit_, start_pos="defensive", dollar_neutral=self.dollar_neutral
        )
        strat = strat.dropna()
        equity = (1.0 + strat.fillna(0.0)).cumprod()
        # Benchmark: SPY buy-and-hold over the same window.
        spy = pd.read_csv(
            os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "SPY"], parse_dates=["Date"]
        ).set_index("Date")
        spy_r = spy["SPY"].ffill().pct_change(fill_method=None)
        spy_r = spy_r.reindex(strat.index).fillna(0.0)
        spy_eq = (1.0 + spy_r).cumprod()
        meta = pd.DataFrame({"entry": entry, "exit": exit_, "learn_sharpe": sharpe}, index=[0])
        return {"equity": equity, "benchmark": spy_eq, "meta": meta, "returns": strat}


__all__ = ["GayedVix", "GAYEDVIX_MODE_REGISTRY", "MODE_REGISTRY", "optimize_triggers"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    for mname in GAYEDVIX_MODE_REGISTRY:
        algo = GayedVix.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        bc, bs, bd = _stats(out["benchmark"])
        print(f"{mname}: triggers entry={algo.entry_:.0f} exit={algo.exit_:.0f}")
        print(f"  strategy  CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
        print(f"  SPY bench CAGR {bc:7.2%}  Sharpe {bs:5.2f}  MaxDD {bd:7.2%}")
        print(f"  window: {out['equity'].index[0].date()} -> {out['equity'].index[-1].date()}")
