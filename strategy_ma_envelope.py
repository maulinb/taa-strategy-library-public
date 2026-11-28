#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Moving-average envelopes: SMA(50) +/- k% bands, four trading rules.

SOURCE:
  - Paper/site: TEXTBOOK — moving-average envelopes, Murphy (1999)
    "Technical Analysis of the Financial Markets" (Chapter 9: envelopes
    around a moving average). No single paper to replicate; envelope
    bands are a standard charting construction. This file tests four
    systematic rules built on the SMA(50) envelope — original
    adaptations, so validation status is "original research, results
    as-is".
  - Replication status: N/A (textbook rule, not a paper replication).
  - What we implemented: SMA(50) of SPY daily closes; upper/lower bands
    at +/-k%. Four modes:
      envelope_hyst:   trend breakout — price > upper -> 100% SPY;
                       price < lower -> 100% BIL; inside band -> HOLD
                       prior position (stateful, ffill; initial 0% equity).
      envelope_revert:  contrarian — price < lower -> 100% SPY (oversold
                       bounce); price > upper -> 100% BIL (overbought
                       fade); inside -> HOLD prior.
      envelope_grad:    graduated — w = clip((price - lower) /
                       (upper - lower), 0, 1); top of band = full equity.
      envelope_wide:   same logic as envelope_hyst but k = 5% (wider
                       band, less whipsaw).
    All signals computed on daily close; position signal decided at
    close t is applied via shift(1) (next-day execution, no lookahead).
    For stateful modes the position series is built daily, ffill'ed to
    carry the last decision through in-band days, THEN shifted. Warmup
    is 50 trading days (SMA length); weights start at the first valid
    signal. SPY from 1993, BIL from 2007-05-30; backtest window starts
    at the later of the two after warmup.
  - Validation: run `python3 strategy_ma_envelope.py`; per-mode CSV at
    data/ma_envelope_validation_20261012.csv.

ALGORITHM INTUITION:
  An envelope says: price normally oscillates around its trend within
  a few percent. A breakout ABOVE the upper band means buying pressure
  overwhelmed the band — the trend version (hyst) reads that as a
  breakout to ride, staying in until price breaks BELOW the lower band;
  the two-band structure is what makes it a hysteresis switch rather
  than a single-line whipsaw machine. The contrarian version (revert)
  reads the same events opposite: a lower-band break is panic to buy,
  an upper-band break is euphoria to fade. The graduated version drops
  the binary bet entirely: position is simply where price sits inside
  the band — near the top is full equity, near the bottom is cash —
  so it de-risks smoothly instead of jumping. The wide-band variant
  (5%) is the same trend rule with a looser leash: fewer trades,
  bigger committed moves.

WHEN IT WORKS:
  The graduated rule is the standout: 6.68% CAGR / 0.67 Sharpe /
  -29.15% MaxDD (2007-08-09 -> 2026-10-12), the only mode beating SPY
  buy-hold (11.16%/0.57/-55.19%) on Sharpe — band-relative position
  sizing de-risks smoothly into grinding bears instead of jumping.
  The wide-band (5%) trend rule earned the best CAGR of the four
  (7.17%) by sitting through the 2018-Q4 and 2015-16 wobbles that
  shake the 3% hyst version out; hyst itself has the shallowest MaxDD
  (-20.98%) but pays for its hair-trigger exits with the lowest trend-
  variant CAGR (6.34%). [observed]

WHEN IT DOESN'T:
  Fast V-crashes (2020): the 50DMA lags, so the lower-band break
  triggers deep into the fall and re-entry buys late — all four modes
  trail SPY buy-hold CAGR by 4-5pp over the full window because the
  secular bull punishes every defensive exit. The contrarian rule is
  the failure case: 5.96%/0.37/-47.46% — buying each lower-band break
  in the 2008 and 2022 grinds is catching knives, and the rule only
  exits on an upper-band break, so it rode the GFC nearly fully
  invested. Sideways chop grinds hyst (flips at the worst moments)
  while graduated just dithers mid-weight. [observed]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - Textbook construction (Murphy 1999), not a paper — the four-way
    rule comparison is the original contribution: trend-hysteresis vs
    contrarian vs graduated vs wide-band on the same SMA(50) envelope.
  - Stateful HOLD-prior logic for hyst/revert/wide: in-band days carry
    the last position forward (daily ffill BEFORE the execution shift),
    initial position 0% equity (starts in cash, enters only on a lower/
    upper-band break respectively).
  - Graduated mode is band-relative position, not vote counting —
    contrasts with mavote's confidence-from-MA-stack and
    dma200_graduated's distance-from-one-MA.
  - k = 3% / 5% are the textbook-standard envelope widths (Murphy's
    examples use ~3-5%); SMA length fixed at 50 (a medium trend, ~2.5
    months).

DRAWDOWN ANATOMY (observed, 2007-08-09 -> 2026-10-12):
  - envelope_hyst: worst episode peak 2021-09-02, trough 2022-12-28,
    -20.98%, recovered 2024-03-20. Cause: 2022 grinding bear — the 3%
    band flipped in and out as SPY chopped lower, each re-entry buying
    a lower high. Second: peak 2007-10-09, trough 2009-03-30,
    -20.66%, recovered 2009-09-15 (GFC — the lower-band break fired
    late into the crash, re-entry lagged the March bottom).
    [observed]
  - Other modes: MaxDD magnitudes observed on the same window —
    envelope_revert -47.46%, envelope_grad -29.15%, envelope_wide
    -30.31%. Per-episode peak/trough/recovery dates NEEDS REVIEW: the
    shared price cache (data/taa_prices.csv) was being rewritten by
    another process during this session, so episode dates could not be
    recomputed after the validation runs. Do not infer dates from the
    magnitudes.
  Lesson: the contrarian envelope's -47.46% is the file's cautionary
  tale — a mean-reversion entry with a trend-following exit (only
  leaves on an upper-band break) is the worst of both worlds in a
  grinding bear. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "envelope") [parent adds]
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/ma_envelope_validation_20261012.csv (written
    by __main__)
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["ma_envelope_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

_TICKERS = {
    "equity": "SPY",
    "cash": "BIL",
}

MA_WINDOW = 50  # SMA length in trading days


ENVELOPE_MODE_REGISTRY = {
    "envelope_hyst": {
        "tickers": _TICKERS,
        "label": "SMA(50) +/-3% envelope, trend breakout with hold-prior",
        "k": 0.03,
        "rule": "hyst",
        "citation": (
            "Textbook (Murphy 1999): price > upper band -> 100% "
            "SPY; price < lower band -> 100% BIL; inside band -> "
            "hold prior position (init cash)."
        ),
    },
    "envelope_revert": {
        "tickers": _TICKERS,
        "label": "SMA(50) +/-3% envelope, contrarian (buy lower break)",
        "k": 0.03,
        "rule": "revert",
        "citation": (
            "Contrarian envelope rule: price < lower band -> 100% "
            "SPY (oversold bounce); price > upper band -> 100% "
            "BIL; inside -> hold prior (init cash)."
        ),
    },
    "envelope_grad": {
        "tickers": _TICKERS,
        "label": "SMA(50) +/-3% envelope, graduated w=(p-lower)/(upper-lower)",
        "k": 0.03,
        "rule": "graduated",
        "citation": ("Graduated: w = clip((price - lower)/(upper - lower), 0, 1); remainder BIL."),
    },
    "envelope_wide": {
        "tickers": _TICKERS,
        "label": "SMA(50) +/-5% envelope, trend breakout with hold-prior",
        "k": 0.05,
        "rule": "hyst",
        "citation": ("Same as envelope_hyst with k=5% (wider band, less whipsaw)."),
    },
}

MODE_REGISTRY = ENVELOPE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MAEnvelope": ["envelope_hyst", "envelope_revert", "envelope_grad", "envelope_wide"]}


class MAEnvelope(Algo):
    """Moving-average envelope rules on SPY/BIL."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MAEnvelope":
        key = mode.lower()
        if key not in ENVELOPE_MODE_REGISTRY:
            raise ValueError(f"Unknown MAEnvelope mode: {mode}")
        cfg = ENVELOPE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MAEnvelope(
            tickers=tickers,
            mode=key,
            k=kwargs.pop("k", cfg["k"]),
            rule=kwargs.pop("rule", cfg["rule"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="envelope_hyst", k=0.03, rule="hyst", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.k = float(k)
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

    def _compute_signal(self, spy):
        """Equity weight signal per day, decided at close t. Causal:
        rolling SMA uses only data through t. NaN where SMA unavailable."""
        sma = spy.rolling(MA_WINDOW).mean()
        upper = sma * (1.0 + self.k)
        lower = sma * (1.0 - self.k)
        valid = sma.notna()
        if self.rule == "graduated":
            w_sig = ((spy - lower) / (upper - lower)).clip(0.0, 1.0)
            return w_sig.where(valid)
        # Stateful rules: build the position series daily, ffill to hold
        # the prior decision through in-band days, then shift(1) below.
        pos = pd.Series(np.nan, index=spy.index, dtype=float)
        if self.rule == "hyst":
            pos = pos.where(~(spy > upper), 1.0)
            pos = pos.where(~(spy < lower), 0.0)
        elif self.rule == "revert":
            pos = pos.where(~(spy < lower), 1.0)
            pos = pos.where(~(spy > upper), 0.0)
        else:
            raise ValueError(f"Unsupported rule={self.rule}")
        pos = pos.ffill()  # hold prior through in-band days
        pos = pos.fillna(0.0)  # init 0% equity (start in cash)
        return pos.where(valid)  # NaN until SMA exists, for trimming

    def _compute_weights(self, px):
        # Clean trading-day panel (calendar-day cache has NaN on weekends).
        cols = [self.equity, self.cash]
        px = px[cols].dropna()
        if len(px) < MA_WINDOW + 1:
            return px.iloc[0:0][cols], px
        spy = px[self.equity]
        w_sig = self._compute_signal(spy)
        # Next-day execution: signal at close t earns from t -> t+1.
        # For stateful modes the ffill already happened daily above.
        # Repo Convention A: B[t] = position decided at close t; the runner
        # applies the single execution shift B.shift(1), so no shift here
        # (the old internal shift delayed every signal an extra day).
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
            raise RuntimeError(f"MAEnvelope weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, px

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B, px_clean = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("MAEnvelope: no valid weights (check data).")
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
    print("MA ENVELOPES — SMA(50) +/-k% bands (Murphy 1999 textbook)")
    print("=" * 72)
    for mode in ENVELOPE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = MAEnvelope.from_registry(mode)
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

    out = os.path.join(DATA, "ma_envelope_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
