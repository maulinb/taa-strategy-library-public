#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SG TREND INDICATOR REPLICATION (Societe Generale Prime Services).
================================================================
A rules-based trend-following portfolio in the spirit of SG's CTA
trend barometer: per market, go long when the 20-day simple moving
average is above the 120-day simple moving average, otherwise go short;
size positions by inverse volatility within each asset class and give
each asset class equal conditional risk.

SOURCE:
  - Societe Generale Prime Services, "SG Trend Indicator" (ongoing).
    SG publishes the trading rules openly; as summarized from SG's
    materials: "When the 20-day moving average price is above its
    120-day moving average price, go long the asset (or market) in
    question. Otherwise go short. Trade the most liquid future contracts
    or ETFs across all of the equity, bond, currency, and commodity
    markets." (via Lake Hill Group, "The Trend is Your Friend", 2022:
    https://lakehillgroup.com/static/files/The_Trend_is_Your_Friend.pdf)
    The 20/120-day SMA crossover as "the Societe Generale Trend signal,
    a reference among CTAs" is independently confirmed in Valeyre
    (2024), "Breaking the Trend: How to Avoid Cherry-Picked Signals"
    (arXiv:2504.10914).
  - Replication status: LABELED RECONSTRUCTION. The crossover rule is
    public and implemented exactly (simple MAs, 20/120 days, binary
    long/short). SG's exact risk-budgeting implementation (volatility
    lookback, rebalancing cadence, portfolio target vol) is NOT public;
    our choices are documented below and the mode is marked accordingly.
  - What we implemented (mode `sgtrend`):
      12 liquid ETF proxies across SG's four futures asset classes:
        equities    SPY, EFA, EEM
        bonds       TLT, IEF, LQD
        commodities GLD, USO, DBC
        FX          FXE, FXY, UUP
      (daily OHLC in data/sgtrend_etf_ohlc.parquet, pulled by
      data/pull_sgtrend_etf_ohlc.py, registered in data/ensure_cache.py).
      At each month-end T: signal_i = sign(SMA20_i - SMA120_i) on daily
      closes through T (long/short; flat only when data are insufficient
      -- SG's published rule has no flat state). Vol_i = trailing-60-day
      std of daily returns. Within a class, raw weight a_i = signal_i /
      Vol_i (inverse-vol); the class is scaled so its standalone risk
      (diagonal-vol approximation) is equal across the four classes,
      i.e. equal CONDITIONAL risk per asset class -- the conditioning
      set is the markets currently signaling and their current vols.
      Monthly reconstitution, next-open execution, 2bps half-turnover.
  - Deviations from SG's published indicator:
      * Futures -> ETF proxies (no leverage, no roll yield, long/short
        via the engine's signed-weight book with no short rebate).
      * Signal frequency: SG evaluates the indicator daily; we trade
        monthly per the library's Convention A (month-end signal, next
        open). This deliberately slows the strategy down.
      * Risk budgeting: vol lookback (60 trading days) and the
        diagonal-vol equal-risk math are our reconstruction; SG's exact
        scheme is undisclosed.
      * Absolute scale: the book is vol-targeted at 10% annualized
        (our reconstruction choice; SG's exact target is undisclosed),
        implemented with a local next-open execution loop rather than
        the library engine's net-+/-1 renormalization, which would
        destroy the risk sizing (and blow up on near-dollar-neutral
        months). Signal timing is identical Convention A (month-end
        close -> next open).
  - How this differs from the library's Moskowitz TSMOM
    (strategy_tsmom_factor.py): TSMOM uses sign of the trailing 12-MONTH
    return (a past-return filter), is long/flat only, and vol-targets
    each sleeve at 10% on 36-month vol with equal weights. SG Trend uses
    a 20/120-day moving-AVERAGE CROSSOVER (a trend-state filter, not a
    return sign), goes long AND short, and equalizes risk across asset
    CLASSES with inverse-vol sizing within. Verified distinct: different
    signal, different position set, different risk allocation.

ALGORITHM INTUITION:
  Bets that medium-term price trends persist across asset classes and
  that a diversified, risk-balanced long/short book harvests them with
  crisis alpha: when equities fall in a sustained trend, the short
  equity/bond sleeves and long commodity/FX sleeves pay off. Equal
  conditional risk per class stops the most volatile class from
  dominating the book.

WHEN IT WORKS:
  Sustained multi-asset trends: 2008 (short equities, long bonds),
  2014-2015 (dollar/commodity trends), 2022 (short bonds, long
  commodities/dollar) -- the classic CTA crisis-alpha episodes.

WHEN IT DOESN'T:
  Choppy, range-bound markets where the 20/120 crossover whipsaws
  (2015-2019, 2023): the crossover is slow to enter and slow to exit,
  so reversals cost both legs. Sharp V-reversals (Mar-Apr 2020, Apr
  2025) flip signals at the worst moment.

PAPER-UNIQUE ITEMS:
  - Signal: sign(SMA(20) - SMA(120)) on daily closes through the
    month-end T; simple (not exponential) moving averages per the
    published rule; full min_periods (no partial MAs).
  - Position sizing: a_i = signal_i / Vol_i, Vol_i = 60-trading-day std
    of daily simple returns (min 40 observations); the class is scaled
    so its standalone (diagonal-vol) risk equals TGT_CLASS_VOL =
    10%/sqrt(252)/2 per day -- i.e. equal conditional risk per class at
    a 10%-annual book vol target (reconstruction choice).
  - Flat only when MA or vol cannot be computed (warmup/missing data);
    otherwise every market is always long or short (no neutral state),
    matching SG's binary rule.
  - Execution: local next-open loop (see _execute) with Convention-A
    timing -- month-end signal, trade at the next trading day's open,
    gamma on half-turnover -- but no net renormalization, so the
    vol-targeted weights survive intact. Cash earns zero, no short
    rebate.
  - Execution accounting (fixed 2026-11-14, dual-paths #177 pattern):
    the runner-facing X_d encodes the EXACT honest daily return
    uniformly on every day (not close-to-close), so the library
    runner's (B.shift(1)*(X-1)) reproduces the simulated equity to
    machine precision. Before the fix the runner read 7.00%/0.53/
    -36.38% vs the honest 6.21%/0.48/-35.99%; after the fix the two
    agree at 6.21%/0.48/-35.99%. Note the book is net-short ~36% of
    days, so the encoding uses abs(w_sum); a literal w_sum > 0 guard
    would have skipped those days.
  - min_history_days=190 so the first signal has a full 120-trading-day
    MA plus vol history; the book builds from 1993-08 with whichever
    ETFs have history at each month-end (markets with missing MA/vol
    are skipped, not zero-filled) -- late inceptions (e.g. UUP, Dec
    2007) join the book when their data starts, they do not gate the
    backtest start.
  - Costs: gamma=0.0002 (2bps half-turnover); monthly rebalance of 12
    ETFs keeps realized turnover modest.

DRAWDOWN ANATOMY (observed, from the Oct 13, 2026 backtest, 1993-08 -> 2026-10):
  - 2011-2014: -35.99% (Oct 5, 2011 -> trough Nov 14, 2012 -> recovered
    Nov 28, 2014; ~3 years underwater). Mechanism: post-2011 whipsaw --
    the 20/120 crossover stayed positioned for the 2011 trends (long
    bonds/gold, short equities) into the 2012-2013 risk-on reversal,
    then flipped late. Classic slow-trend-follower drawdown.
  - 2022-2026: -34.10% (Oct 21, 2022 -> trough Jun 4, 2024 -> recovered
    Jul 23, 2026). Mechanism: giveback after the blockbuster 2022 --
    2023-2024 trend reversals (bonds whipsawing on rate-cut repricing,
    dollar chop) bled the book.
  - 2018-2021: -28.31% (Feb 2, 2018 -> trough Mar 12, 2020 -> recovered
    Feb 9, 2021). Mechanism: range-bound 2018-2019 crossover whipsaw,
    then the Mar 2020 V-reversal flipped signals at the worst moment
    (short into the bottom, slow to re-long the rebound).
  All depths/dates observed; mechanism attribution inferred from signal
  behavior, not position-level decomposition.

VALIDATION (measured Oct 13, 2026; PIT, next-open execution, 10% vol target):
  sgtrend  6.37% CAGR / 0.49 Sharpe / -35.99% MaxDD / 6.8x turnover-yr
           (1993-08-02 -> 2026-10-13)
  Crisis spot-checks: 2008 (Jan 2008 -> Mar 2009) +23.01%; 2022
           +44.91% -- both match the indicator's known crisis-alpha
           profile (SG's published indicator was +55% YTD through Sep
           2022 per Lake Hill Group). 2017-2021: 5.74% annualized vs the
           indicator's ~3.5% over the 5y to Dec 2021 -- same order, ours
           modestly higher (ETF proxies, 10% vol target, monthly signals).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "sgtrend")
  - Strategy-specific: data/sgtrend_validation_20261013.csv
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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBC",
        "EEM",
        "EFA",
        "FXE",
        "FXY",
        "GLD",
        "IEF",
        "LQD",
        "SPY",
        "TLT",
        "USO",
        "UUP",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sgtrend_etf_ohlc.parquet"],
    "csv": ["sgtrend_validation_20261013.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

FAST, SLOW = 20, 120  # SG's published crossover parameters (days)
VOL_DAYS = 60  # trailing vol lookback (trading days)
TARGET_VOL = 0.10  # portfolio vol target, annualized
# (reconstruction choice -- SG's target undisclosed)
GAMMA = 0.0002  # 2bps half-turnover cost
TGT_CLASS_VOL = TARGET_VOL / np.sqrt(252) / 2.0  # daily; 4 equal-risk classes

ASSET_CLASSES = {
    "equity": ["SPY", "EFA", "EEM"],
    "bonds": ["TLT", "IEF", "LQD"],
    "commodity": ["GLD", "USO", "DBC"],
    "fx": ["FXE", "FXY", "UUP"],
}
TICKERS = [t for cls in ASSET_CLASSES.values() for t in cls]

MODE_PARAMS = {
    # 20/120-day SMA crossover, equal conditional risk per asset class.
    # Ticker roles = the four asset classes (role -> member tickers);
    # ASSET_CLASSES above is the default the registry entry is built
    # from, and the logic reads only this config (never the literals).
    "sgtrend": {"tickers": {cls: list(members) for cls, members in ASSET_CLASSES.items()}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class SGTrend(Algo):
    """SG Trend Indicator replication (labeled reconstruction)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SGTrend":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown sgtrend mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return SGTrend(mode=key, **cfg, **kwargs)

    def __init__(self, mode="sgtrend", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_days=190, **kwargs)
        self.mode = mode
        self.gamma = float(gamma)
        # tickers: {asset-class role -> [member tickers]} from the
        # registry; direct construction falls back to ASSET_CLASSES.
        self.tickers = (
            {cls: list(members) for cls, members in tickers.items()}
            if tickers
            else {cls: list(members) for cls, members in ASSET_CLASSES.items()}
        )
        self.ticker_list = [t for members in self.tickers.values() for t in members]

    def _monthly_weights(self, closes):
        """Month-end target weights; signals use closes through T only."""
        px = closes[self.ticker_list]
        ma_f = px.rolling(FAST, min_periods=FAST).mean()
        ma_s = px.rolling(SLOW, min_periods=SLOW).mean()
        rets = px.pct_change(fill_method=None)
        vol = rets.rolling(VOL_DAYS, min_periods=40).std()
        # month-end snapshots of the daily indicators (last non-null daily
        # value in each month -> signal as of the last trading day)
        mf_m = month_end(ma_f[ma_f.notna().any(axis=1)], "last")
        ms_m = month_end(ma_s[ma_s.notna().any(axis=1)], "last")
        v_m = month_end(vol[vol.notna().any(axis=1)], "last")
        months = mf_m.index
        # slow MA / vol start later than the fast MA: align to the same months
        ms_m = ms_m.reindex(months)
        v_m = v_m.reindex(months)
        B = pd.DataFrame(0.0, index=months, columns=self.ticker_list)
        for T in months:
            row = {}
            for _cls, members in self.tickers.items():
                a = {}
                for t in members:
                    mf, ms = mf_m.loc[T, t], ms_m.loc[T, t]
                    v = v_m.loc[T, t]
                    if not (np.isfinite(mf) and np.isfinite(ms) and np.isfinite(v) and v > 0):
                        continue
                    sig = 1.0 if mf > ms else (-1.0 if mf < ms else 0.0)
                    if sig == 0.0:
                        continue
                    a[t] = sig / v
                if not a:
                    continue
                # Equal CONDITIONAL risk per asset class: inverse-vol
                # weights within the class (a[t] = signal/vol), scaled so
                # the class's standalone (diagonal-vol) risk equals
                # TGT_CLASS_VOL. r_class = sqrt(k) for k signaling markets,
                # so w_i = signal_i/vol_i * TGT_CLASS_VOL/sqrt(k).
                r_class = float(np.sqrt(len(a)))
                for t in a:
                    row[t] = a[t] / r_class * TGT_CLASS_VOL
            if row:
                B.loc[T, list(row)] = list(row.values())
        return B.loc[(B != 0).any(axis=1)]

    @staticmethod
    def _execute(closes, opens, B_m, gamma):
        """Month-end signals -> next-open execution, vol-targeted weights.

        Same Convention-A timing as stock_pit.execute_next_open (signal
        at close T applies at the next trading day's open; gamma charged
        on half-turnover), but WITHOUT the engine's net +/-1
        renormalization: SG's book is vol-targeted, and forcing |net|=1
        would destroy the risk sizing (and blow up on near-neutral
        months). Weights drift with performance between rebalances;
        cash earns zero; no short rebate (same assumptions as the
        engine).
        """
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            pos = idx.searchsorted(T, side="right")
            if pos < len(idx):
                trade_map[idx[pos]] = w.values.astype(float)
        P, O = closes.values, opens.values
        b_hat = np.zeros(n)
        W = 1.0
        wealth = np.ones(len(idx))
        turnover = np.zeros(len(idx))
        for d in range(1, len(idx)):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())
            if idx[d] in trade_map:
                w = trade_map[idx[d]].copy()
                w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
                to = np.abs(w - b_hat * o_rel).sum() / 2.0
                turnover[d] = to
                W *= 1.0 - gamma * to
                b_hat = w
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())
            b_hat = b_hat * c_rel  # drift; no renormalization
            wealth[d] = W
        traded = np.array([idx[d] in trade_map for d in range(len(idx))])
        first = int(np.argmax(traded)) if traded.any() else 0
        eq = pd.Series(wealth, index=idx).iloc[first:]
        to_s = pd.Series(turnover, index=idx).iloc[first:]
        return eq / eq.iloc[0], to_s

    def required_tickers(self):
        # run() self-loads its data; give the runner a non-empty panel
        # (first member of the configured equity class).
        return [self.tickers["equity"][0]]

    def run(self, S=None, n_jobs=1, log_progress=True):
        px_path = ensure_cache("sgtrend_etf_ohlc.parquet")
        px = pd.read_parquet(px_path).sort_index()
        if px.columns.get_level_values(0)[0] in self.ticker_list:
            closes = px.xs("Close", level=1, axis=1)[self.ticker_list].astype(float)
            opens = px.xs("Open", level=1, axis=1)[self.ticker_list].astype(float)
        else:  # (field, ticker) layout
            closes = px["Close"][self.ticker_list].astype(float)
            opens = px["Open"][self.ticker_list].astype(float)
        B_m = self._monthly_weights(closes)
        eq, to = self._execute(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Fill-aware X (#177 pattern; dual-paths fix 2026-11-14): the honest
        # engine above compounds next-open fills, but the runner ALWAYS
        # recomputes returns as (B.shift(1) * (X - 1)).sum(axis=1) and
        # ignores equity_net, so plain close-to-close X misstated the
        # runner numbers (runner 7.00% vs honest 6.21% CAGR). Encode the
        # EXACT honest daily return R[d] uniformly into X_d[d] so
        # B.shift(1)[d] @ (X_d[d] - 1) == R[d] to machine precision.
        # Generalized from darvas/accruals: abs(w_sum) so net-short days
        # encode (this book is net-short ~36% of days, net sum -3.3..+3.7),
        # plus a minimum-norm fallback X_i = 1 + R*w_i/||w||^2 on zero-net
        # (dollar-neutral) days, where a uniform X cannot encode a nonzero
        # R (sum w_i = 0 ==> the runner sum is 0 for any uniform X).
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in eq.index:
            R = float(honest_rets.loc[day])
            w = B_shifted.loc[day].values.astype(float)
            w_sum = float(w.sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            else:
                w_sq = float((w * w).sum())
                if w_sq > 1e-12:
                    X_d.loc[day] = pd.Series(1.0 + R * w / w_sq, index=B_d.columns)
                elif abs(R) > 1e-12:
                    # B = 0 (all cash) but the honest return is non-zero;
                    # cannot be encoded with zero weights. (Rare.)
                    n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: SGTrend for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SGTrend": ["sgtrend"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = SGTrend.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:10s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}"
        )
        # crisis-alpha spot checks
        for label, s, e in [("2008", "2008-01-01", "2009-03-31"), ("2022", "2022-01-01", "2022-12-31")]:
            w = eq[(eq.index >= s) & (eq.index <= e)]
            if len(w) > 20:
                tr = w.iloc[-1] / w.iloc[0] - 1
                print(f"  {label}: {tr:+.2%} total")
    out = os.path.join(DATA, "sgtrend_validation_20261013.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
