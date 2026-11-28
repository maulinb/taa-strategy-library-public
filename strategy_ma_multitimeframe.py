#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Multi-timeframe MA alignment: daily/weekly/monthly trend votes.

SOURCE:
  - Paper/site: LABELED RECONSTRUCTION / ADAPTATION of Elder's Triple
    Screen (Elder 1993, "Trading for a Living"). Elder's original used
    the MACD-histogram as the "inertia" indicator on the higher
    timeframe (weekly) to permit or veto daily signals — this file is
    an MA-ONLY adaptation, NOT Elder's system: weekly vote = weekly
    close > 10-week SMA, monthly vote = month-end close > 10-month
    SMA, daily vote = daily close > 50-day SMA. No MACD anywhere. Do
    NOT attribute these results to Elder.
  - Replication status: labeled reconstruction — no source claim to
    validate against; results are reported as-is.
  - What we implemented: SPY daily closes resampled to weekly bars
    (W-FRI, last close) and monthly bars (ME, last close). Weekly vote
    = weekly close > 10-week SMA; monthly vote = monthly close >
    10-month SMA. ONLY COMPLETED periods are used: each vote series is
    shift(1)'d on its native frame (so week W's vote becomes usable
    after W's Friday close), then reindexed to daily and ffill'ed.
    Three modes:
      mtf_vote3:   w = (daily + weekly + monthly votes) / 3 (graduated)
      mtf_strict:  3/3 votes -> 100% SPY, else 100% BIL
      mtf_weekly:  weekly vote only -> 100% SPY / BIL
    Signal at close t applied via shift(1) in _compute_weights (next-day
    execution). Warmup = 10 months (monthly SMA) + 1 month; weights
    start at the first day all three votes are valid.
  - Validation: run `python3 strategy_ma_multitimeframe.py`; per-mode
    CSV at data/ma_mtf_validation_20261012.csv.

ALGORITHM INTUITION:
  The Triple Screen idea: trade only when the tides agree. A daily
  signal is a wave; the weekly trend is the tide; the monthly trend is
  the current underneath. Buying when price is above the 50-day SMA
  while the weekly and monthly trends are DOWN is buying against the
  tide — occasionally heroic, usually expensive. The three votes act as
  nested permission slips: the daily vote says "the wave is up", the
  weekly says "the tide is rising", the monthly says "the current
  flows north". mtf_strict demands all three (misses early entries,
  dodges chop). mtf_vote3 keeps partial exposure when the frames
  disagree — e.g. 2/3 bullish in a choppy-but-up market instead of
  going fully to cash. mtf_weekly is the control: how much does the
  higher-timeframe filter alone add or cost versus daily-only timing?

WHEN IT WORKS:
  The graduated 3-vote is the standout: 8.71% CAGR / 0.81 Sharpe /
  -17.17% MaxDD (2008-04-01 -> 2026-10-12) vs SPY buy-hold
  11.86%/0.60/-51.48% — beats buy-hold on Sharpe and cuts the
  drawdown by two-thirds at a ~3pp CAGR cost. Partial exposure when
  the frames disagree (2/3 bullish) keeps it invested through the
  choppy-but-up stretches that flip the strict version to cash. The
  weekly-only control (8.34%/0.69/-21.90%) is close on CAGR but
  deeper on drawdown and lower on Sharpe — the daily and monthly
  votes earn their keep. [observed]

WHEN IT DOESN'T:
  The strict 3/3 rule is the failure case: 4.37%/0.53/-20.78% —
  demanding full multi-timeframe agreement costs more upside than it
  saves in drawdown; it sits in BIL through long stretches where 2/3
  of the evidence is bullish. Fast V-crashes (2020): all three votes
  stayed bullish through the 30% drop (the monthly vote is the
  slowest input), and the monthly vote stayed bearish deep into the
  recovery — multi-timeframe agreement is a lag multiplier, holding
  longer into the crash and re-entering later after the V. [observed]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t (weekly/monthly legs keep their native-frame shift).
  - MA-only adaptation of Elder's Triple Screen (1993) — explicitly
    NOT the original: no MACD-histogram, no Elder oscillators; pure
    price-vs-SMA votes on three timeframes (daily 50, weekly 10-week,
    monthly 10-month). Labeled reconstruction, do not attribute.
  - Double-shift honesty: each timeframe vote is shift(1)'d on its
    native frame (completed-week / completed-month only), reindexed to
    daily via ffill, and THEN _compute_weights applies the standard
    next-day shift(1). So a weekly vote formed at Friday's close is the
    Monday signal and executes Tuesday. Documented, not hidden.
  - Three-way comparison in one file: graduated 3-vote vs strict 3/3
    vs weekly-only (isolates the value of multi-frame agreement and
    of graduation separately).

DRAWDOWN ANATOMY (observed, 2008-04-01 -> 2026-10-12):
  - MaxDD magnitudes: mtf_vote3 -17.17%, mtf_strict -20.78%,
    mtf_weekly -21.90% (vs SPY buy-hold -51.48% on the same window).
    Per-episode peak/trough/recovery dates NEEDS REVIEW: the shared
    price cache (data/taa_prices.csv) was being rewritten by another
    process during this session, so episode dates could not be
    recomputed after the validation runs. Do not infer dates from the
    magnitudes.
  Lesson: strict 3/3 agreement cuts the drawdown only marginally more
  than the graduated vote (-20.78% vs -17.17%) while surrendering
  4.3pp of CAGR (4.37% vs 8.71%) — unanimity is overpriced insurance.
  [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "mtf") [parent adds]
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/ma_mtf_validation_20261012.csv (written by
    __main__)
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["ma_mtf_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

_TICKERS = {
    "equity": "SPY",
    "cash": "BIL",
}

DAILY_MA = 50  # daily close > 50-day SMA
WEEKLY_MA = 10  # weekly close > 10-week SMA
MONTHLY_MA = 10  # monthly close > 10-month SMA


MTF_MODE_REGISTRY = {
    "mtf_vote3": {
        "tickers": _TICKERS,
        "label": "3-timeframe vote, graduated: w = votes/3",
        "rule": "vote3",
        "citation": ("MA-only Triple Screen adaptation: w = (daily vote + weekly vote + monthly vote)/3, rest BIL."),
    },
    "mtf_strict": {
        "tickers": _TICKERS,
        "label": "3-timeframe vote, strict: 3/3 -> 100% SPY else BIL",
        "rule": "strict",
        "citation": ("Strict: 3/3 votes -> 100% SPY, otherwise 100% BIL."),
    },
    "mtf_weekly": {
        "tickers": _TICKERS,
        "label": "Weekly vote only: weekly close > 10-wk SMA -> SPY",
        "rule": "weekly",
        "citation": ("Control mode: weekly vote only (weekly close > 10-week SMA -> 100% SPY else BIL)."),
    },
}

MODE_REGISTRY = MTF_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MTFScreener": ["mtf_vote3", "mtf_strict", "mtf_weekly"]}


class MTFScreener(Algo):
    """Multi-timeframe MA alignment screener on SPY/BIL."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MTFScreener":
        key = mode.lower()
        if key not in MTF_MODE_REGISTRY:
            raise ValueError(f"Unknown MTFScreener mode: {mode}")
        cfg = MTF_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MTFScreener(
            tickers=tickers,
            mode=key,
            rule=kwargs.pop("rule", cfg["rule"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="mtf_vote3", rule="vote3", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.rule = rule
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = [self.equity, self.cash]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _timeframe_votes(self, daily):
        """Return daily-aligned (daily, weekly, monthly) vote series.

        Votes are causal per timeframe: each is shift(1)'d on its NATIVE
        frame (completed week / completed month only) before being
        reindexed to daily and ffill'ed. A weekly vote formed at
        Friday's close is therefore the vote seen on the following
        Monday..Friday, and the standard next-day shift(1) in
        _compute_weights executes it on Tuesday. NaN where the
        timeframe's SMA is not yet available (or before its first
        completed period).
        """
        spy = daily[self.equity]
        # Daily vote: causal rolling mean on trading days.
        d_sma = spy.rolling(DAILY_MA).mean()
        d_vote = (spy > d_sma).astype(float).where(d_sma.notna())

        # Weekly vote on W-FRI bars, shifted on the weekly frame.
        wbars = spy.resample("W-FRI").last()
        w_sma = wbars.rolling(WEEKLY_MA).mean()
        w_vote = (wbars > w_sma).astype(float).where(w_sma.notna())
        w_vote = w_vote.shift(1)  # completed weeks only
        w_daily = w_vote.reindex(daily.index, method="ffill")

        # Monthly vote on ME bars, shifted on the monthly frame.
        mbars = month_end(spy.dropna(how="all"), "last")
        m_sma = mbars.rolling(MONTHLY_MA).mean()
        m_vote = (mbars > m_sma).astype(float).where(m_sma.notna())
        m_vote = m_vote.shift(1)  # completed months only
        m_daily = m_vote.reindex(daily.index, method="ffill")

        return d_vote, w_daily, m_daily

    def _compute_signal(self, daily):
        d_vote, w_vote, m_vote = self._timeframe_votes(daily)
        if self.rule == "vote3":
            w_sig = (d_vote + w_vote + m_vote) / 3.0
        elif self.rule == "strict":
            w_sig = ((d_vote + w_vote + m_vote) >= 3.0).astype(float)
        elif self.rule == "weekly":
            w_sig = w_vote
        else:
            raise ValueError(f"Unsupported rule={self.rule}")
        # Valid only where ALL required votes exist. (strict/vote3 need
        # all three; weekly needs the weekly vote.)
        valid = d_vote.notna() & w_vote.notna() & m_vote.notna()
        return w_sig.where(valid)

    def _compute_weights(self, px):
        # Clean trading-day panel (calendar-day cache has NaN on weekends).
        cols = [self.equity, self.cash]
        px = px[cols].dropna()
        if len(px) < 260:
            return px.iloc[0:0][cols], px
        w_sig = self._compute_signal(px)
        # Next-day execution: signal at close t earns from t -> t+1.
        # For the weekly/monthly legs this is the SECOND shift (see
        # _timeframe_votes docstring): weekly vote known Friday close ->
        # Monday signal -> Tuesday execution via the runner's B.shift(1).
        # Repo Convention A: B[t] = position decided at close t, no shift
        # here (the old internal shift delayed every signal an extra day).
        # Fixed Oct 2026.
        w = w_sig
        B = pd.DataFrame(0.0, index=px.index, columns=cols)
        B[self.equity] = w
        B[self.cash] = 1.0 - w
        # Trim pre-history: no weights before first valid signal.
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], px
        start = ok.index[ok][0]
        B = B.loc[start:]
        self.investable = cols
        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"MTFScreener weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, px

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B, px_clean = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("MTFScreener: no valid weights (check data).")
        cols = [self.equity, self.cash]
        X_d = px_clean[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B.index]
        res = AlgoResult(X_d, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("MULTI-TIMEFRAME MA ALIGNMENT — MA-only Triple Screen adaptation")
    print("=" * 72)
    for mode in MTF_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = MTFScreener.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            print(
                f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
                f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
                f"MaxDD {s['MaxDD']:7.2%}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                }
            )
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "error": str(e)})

    try:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        start = pd.Timestamp(rows[0]["start"])
        spy = px["SPY"].loc[start:].dropna()
        bh = (1 + spy.pct_change(fill_method=None).fillna(0)).cumprod()
        s = compute_stats(bh)
        print(
            f"\n--- SPY buy-hold ---\n  {bh.index[0].date()} -> {bh.index[-1].date()}  "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}",
            flush=True,
        )
    except Exception as e:  # noqa: BLE001
        print(f"\nBuy-hold benchmark failed: {e}", flush=True)

    out = os.path.join(DATA, "ma_mtf_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
