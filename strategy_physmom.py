#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Physical Momentum — physics-analogy stock ranker (Devulapally & Tripurana 2023).

SOURCE:
  - Paper: Naresh Kumar Devulapally & Tulasi Narendra Das Tripurana,
    "Physical Momentum in the Indian Stock Market", arXiv:2302.13245 (Feb 2023).
  - Replication status: LABELED RECONSTRUCTION. The paper's ranking formulas
    are taken verbatim from the open text (they are Choi 2014's definitions,
    Physica A 415:61-72, which the paper re-uses): with log-price x(t)=log S(t),
    velocity v(t)=log return, and financial mass m (turnover rate upsilon,
    1/upsilon, or 1/sigma), the three momentum indices are
      p^1 = sum_{i=0}^{k-1} m_{t-i} v_{t-i}
      p^2 = p^1 / sum_{i=0}^{k-1} m_{t-i}      (center-of-mass momentum)
      p^3 = mean(v) / sigma                    (mass = 1/sigma)
    The paper ranks the NSE 500 into 50 groups of 10, buys the top group
    (R50, "winners") and shorts the bottom group (R1, "losers"),
    dollar-neutral, Jegadeesh-Titman J/K overlapping portfolios, for daily /
    weekly / monthly / yearly horizons over 2014-2021.
  - What we implemented: the paper's MEDIUM-horizon (monthly) setup, which is
    this library's cadence. Mode `physmom` = p^2 with mass 1/upsilon,
    traditional (long winners / short losers), J=6 months lookback, K=2 months
    holding with overlapping tranches, decile sort on the S&P 500 PIT
    membership, dollar-neutral (0.5 long / 0.5 short, paper short, no borrow
    costs — same convention as strategy_pead.py).
  - Validation: paper's best medium-horizon portfolio, p^2(1/upsilon)
    traditional 6-2 on NSE 500 (2015-2021): monthly mean 4.32%, monthly std
    5.31%, Sharpe 0.325, max drawdown -16.94%, final wealth 4.35x vs Nifty 50.
    OUR numbers are measured on a DIFFERENT universe (S&P 500 PIT, US) and a
    longer window, so they are NOT a replication of the paper's figures —
    they stand alone. See data/physmom_validation.csv.
  - Our deviations (all labeled): (1) universe NSE 500 -> S&P 500 PIT via
    data.investable_universe (no survivorship bias by construction);
    (2) paper's 50 groups of 10 -> deciles (~50 names per leg on ~500 names),
    same granularity; (3) turnover rate upsilon = volume / shares-outstanding
    is NOT available in our panel, so we use a self-normalized proxy
    upsilon* = monthly share volume / trailing-12m mean monthly volume
    (labeled proxy; preserves the "relative trading intensity" ordering the
    mass is meant to capture); (4) monthly rebalance at month-end with
    next-trading-day execution (library Convention A); (5) the
    dollar-neutral book (0.5 long / 0.5 short, weights summing to 0)
    holds no cash leg, so reported returns are spread-only and omit
    the T-bill carry on the capital.

ALGORITHM INTUITION:
  Treat each stock's log-price as a particle's position: its log return is the
  particle's velocity, and a liquidity-like "financial mass" (turnover rate)
  filters how much information each move carries — heavy (high-turnover)
  particles need more force to move, so their moves are more meaningful.
  Physical momentum p = m*v then ranks stocks by information-weighted trend
  strength. p^2 (center-of-mass form) won the paper's horse race: it normalizes
  the mass-weighted velocity by total mass, i.e. the turnover-weighted average
  log return over the lookback — a liquidity-tilted trend score. Buying
  high-p^2 deciles and shorting low-p^2 deciles bets that information-rich
  trends persist over 1-2 months.

WHEN IT WORKS:
  Persistent medium-horizon trends with stable liquidity hierarchies: the
  paper's medium-horizon portfolios are ALL traditional (continuation), and
  the best gains came in the post-COVID-19 bull run (Indian market, 2020-21),
  where winner continuation was strongest. Works when past liquidity-weighted
  winners keep attracting flow.
  [paper-observed on NSE 500; US behavior measured standalone]

WHEN IT DOESN'T:
  Reversal regimes: the paper's HIGH-frequency (daily) portfolios were
  contrarian — the physical momentum effect reverses at 1-7 day horizons, so
  a monthly formation still eats short-term reversal noise. Sharp liquidity
  shocks (COVID crash Mar-2020): the p^1(upsilon) portfolio was the most hit;
  mass proxies spike exactly when turnover explodes, distorting ranks.
  The paper concludes all physical-momentum Sharpe ratios are < 1, i.e. the
  raw signal is weak and "not suitable for investment" without weight
  optimization.
  [paper-observed]

PAPER-UNIQUE ITEMS:
  - Ranking formula is Choi (2014) p^1/p^2/p^3 verbatim; our mode uses the
    paper's winning variant p^2(1/upsilon): turnover-weighted mean log return.
  - J=6/K=2 monthly, Jegadeesh-Titman overlapping tranches (K=2 -> each
    month-end holds the freshly formed tranche at 1/2 weight plus last
    month's tranche at 1/2 weight).
  - Decile winner/loser legs, dollar-neutral 0.5/-0.5 (paper: equal cash-size
    positions, long winners / short losers).
  - PIT membership via data.investable_universe.members_on("sp500", date);
    price panel = data/sp500_prices.parquet overlaid with
    data/sp500_pit_prices.parquet (removed members); volume =
    data/sp500_ohlcv.parquet ["Volume"].
  - Turnover proxy upsilon* (labeled): monthly volume / trailing-12m mean;
    mass m = 1/upsilon* per the winning paper variant.
  - Formation-window fix (2026-10-13): the J-month window now INCLUDES
    the rdate month (months[pos-J+1:pos+1]). An earlier build silently
    excluded it — an undocumented 6-1-2. The paper's p^2 sums i=0..k-1
    over v_{t-i}, i.e. includes the formation month, so the code now
    matches the stated 6-2; DRAWDOWN ANATOMY re-measured accordingly.

DRAWDOWN ANATOMY (re-measured 2026-10-13 after the formation-window
fix below — formation now INCLUDES the rdate month, paper-faithful 6-2):
  - Episode: Mar 2020 COVID crash, MaxDD -18.89% peak-to-trough
      (2020-03-18 -> 2020-06-08) — the strategy's MaxDD. [observed]
    Cause: crash + V-recovery momentum whipsaw.
    Mechanism: the J=6 formation window ranked pre-crash
    liquidity-weighted winners into the crash (winner leg collapse),
    then the violent April-May rotation whipsawed the freshly
    re-ranked book before the new leadership persisted long enough
    to pay.
    Recovery: 2026-01-27 (~5.7 years) — the winner/loser spread ground
    sideways for years after; reversals erase months of accumulation
    quickly.
    Lesson: monthly cadence + 2-month overlapping holds cannot exit a
    reversal intra-month; the mass proxy (turnover) lags the rotation.
  - Episode: Jul 2026 momentum drawdown (observed). -17.66%
      peak-to-trough into 2026-07-29; worst single month 2026-07
      (-10.86%). The p^2-ranked winner/loser spread collapsed as prior
      liquidity-weighted leaders reversed — the K=2 overlapping
      tranches held the pre-reversal sort through the drawdown.
    Cause: momentum reversal / factor whipsaw.
    Mechanism: monthly cadence + 2-month overlapping holds cannot exit a
    reversal intra-month; the mass proxy (turnover) lags the rotation.
    Recovery: depends on the new leadership persisting long enough for the
    J=6 formation window to re-rank.
    Lesson: the spread is thin; reversals erase months of accumulation
    quickly.
    [observed 2016-2026 backtest]
  - Episode: Jan 2022 (-5.64% month) and Jul 2022 (-5.77% month)
    (observed). Bear-market-rally whipsaws: the formation window ranked
    defensive winners just as cyclicals snapped back (and vice versa).
    [observed 2016-2026 backtest]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "physmom") — DO NOT EDIT
    (maintained by the map tooling).
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/physmom_validation.csv (written by __main__)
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
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        "sp500_ohlcv.parquet",
        "sp500_pit_prices.parquet",
        "sp500_prices.parquet",
    ],
    "csv": ["physmom_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MAIN_PANEL = os.path.join(DATA, "sp500_prices.parquet")
PIT_PANEL = os.path.join(DATA, "sp500_pit_prices.parquet")
OHLCV_PANEL = os.path.join(DATA, "sp500_ohlcv.parquet")

# ============================================================
# PHYSMOM MODE REGISTRY
# ============================================================
PHYSMOM_MODE_REGISTRY = {
    "physmom": {
        "label": "Physical momentum p^2(1/upsilon) traditional J=6/K=2 "
        "(Devulapally & Tripurana 2023, SP500 PIT deciles)",
        "tickers": {},
        "J": 6,
        "K": 2,
        "n_groups": 10,
        "citation": (
            "Devulapally & Tripurana (2023) arXiv:2302.13245, medium-horizon "
            "monthly: p^2 = sum(m*v)/sum(m) with mass m = 1/turnover, "
            "traditional long top-group / short bottom-group, J=6/K=2 "
            "overlapping, dollar-neutral. Turnover proxied by "
            "monthly volume / trailing-12m mean (labeled)."
        ),
    },
}

MODE_REGISTRY = PHYSMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PhysicalMomentum": ["physmom"]}


def load_panels():
    main = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    pit = pd.read_parquet(ensure_cache("sp500_pit_prices.parquet")).sort_index()
    extra = [c for c in pit.columns if c not in main.columns]
    px = pd.concat([main, pit[extra].reindex(main.index)], axis=1) if extra else main
    ohlcv = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    vol = ohlcv["Volume"].sort_index()
    # align volume columns to the price panel's tickers
    vol = vol.reindex(columns=px.columns)
    return px, vol


class PhysicalMomentum(Algo):
    PRICE_TYPE = "absolute"
    # Loads its own data (run() ignores the runner panel); see FX-DSJUNK-02.
    SELF_LOADING = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PhysicalMomentum":
        key = mode.lower()
        if key not in PHYSMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown physmom mode: {mode}")
        cfg = PHYSMOM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return PhysicalMomentum(
            tickers=tickers,
            mode=key,
            J=kwargs.pop("J", cfg["J"]),
            K=kwargs.pop("K", cfg["K"]),
            n_groups=kwargs.pop("n_groups", cfg["n_groups"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="physmom", J=6, K=2, n_groups=10, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.J = J
        self.K = K
        self.n_groups = n_groups
        self.investable = []
        self._tranches = {}

    def _compute_monthly_weights(self, px_daily, vol_daily):
        # month-end closes on last trading day of each month
        td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        px_m = px_daily.reindex(td)
        # monthly share volume and self-normalized turnover proxy
        # (volume panel starts 2015; price panel earlier — align on calendar
        # month, leaving pre-2015 months NaN)
        vol_m = month_end(vol_daily, "sum", min_count=1)
        vol_m = vol_m.set_axis(vol_m.index.to_period("M")).reindex(td.to_period("M"))
        vol_m.index = td
        avg12 = vol_m.rolling(12, min_periods=12).mean()
        turnover = vol_m / avg12  # upsilon* proxy (labeled)
        mass = 1.0 / turnover  # 1/upsilon mass (paper's winning variant)
        lr = np.log(px_m / px_m.shift(1))  # velocity = log return

        months = px_m.index
        cols = sorted(set(px_daily.columns))
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        J, K = self.J, self.K
        # need J monthly log-returns and 12 months of volume for turnover;
        # the volume panel starts 2015, so the first signal needs 12 valid
        # volume months (avg12) regardless of price history length
        first_valid = max(months[J + 1], avg12.dropna(how="all").index.min())
        tranches = []  # most recent K formation dicts

        for pos in range(len(months)):
            rdate = months[pos]
            if rdate < first_valid:
                continue
            # J formation months through rdate itself (paper's p^2 sums
            # i=0..k-1 over v_{t-i}, i.e. the formation month's velocity
            # is INCLUDED). lr at rdate is known at the month-end close,
            # so this is PIT-safe; the runner's B.shift(1) (Convention A)
            # provides the execution gap.
            win = months[pos - J + 1 : pos + 1]  # J formation months incl. rdate
            v = lr.loc[win]
            m = mass.loc[win]
            try:
                members = set(members_on("sp500", rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            scores = {}
            for t in members:
                if t not in px_daily.columns:
                    continue
                vv = v[t].to_numpy(dtype=float)
                mm = m[t].to_numpy(dtype=float)
                if not np.isfinite(vv).all() or not np.isfinite(mm).all():
                    continue
                if (mm <= 0).any():
                    continue
                p2 = float(np.sum(mm * vv) / np.sum(mm))
                if np.isfinite(p2):
                    scores[t] = p2
            tranche = {}
            if len(scores) >= self.n_groups * 2:
                s = pd.Series(scores)
                try:
                    groups = pd.qcut(s, self.n_groups, labels=False, duplicates="drop")
                except ValueError:
                    groups = None
                if groups is not None and groups.max() > 0:
                    winners = groups[groups == groups.max()].index.tolist()
                    losers = groups[groups == groups.min()].index.tolist()
                    if winners and losers:
                        wl, ll = 0.5 / len(winners), -0.5 / len(losers)
                        for t in winners:
                            tranche[t] = wl
                        for t in losers:
                            tranche[t] = ll
            self._tranches[rdate] = sorted(tranche)
            tranches.append(tranche)
            tranches = tranches[-K:]
            agg = {}
            for tr in tranches:
                for t, w in tr.items():
                    agg[t] = agg.get(t, 0.0) + w / len(tranches)
            for t, w in agg.items():
                B.loc[rdate, t] = w

        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        _px_disk, vol = load_panels()
        # Volume is signal data (not in prices_daily); prices use the
        # passed-in panel when available.
        px = prices_daily if prices_daily is not None else _px_disk
        B_m = self._compute_monthly_weights(px, vol)
        gross = B_m.abs().sum(axis=1)
        start = gross[gross > 1e-12].index.min()
        B_m = B_m.loc[start:]
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in PHYSMOM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = PhysicalMomentum.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            n_legs = np.mean([len(v) for v in algo._tranches.values()]) if algo._tranches else 0
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  avg names/leg-pair {n_legs:.1f}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "avg_names": n_legs,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "physmom_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print(
        "Note: paper's figures are NSE-500/2014-2021 (Sharpe 0.325, "
        "MDD -16.94% for p^2(1/upsilon) 6-2); ours are SP500-PIT and "
        "stand alone as a labeled reconstruction."
    )


if __name__ == "__main__":
    main()
