#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Awesome Oscillator (Bill Williams) trend system on SPY.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Awesome Oscillator
    backtest.py" (https://github.com/je-suis-tm/quant-trading), 2018.
    Implements Bill Williams' Awesome Oscillator (Williams 1998,
    "New Trading Dimensions"): AO = SMA5(median price) - SMA34(median
    price), where median price = (High + Low) / 2.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    repo's rule (long when AO fast MA >= slow MA) to our framework with
    Convention-A close execution (signals at close, applied next trading
    day via the runner's one-day shift) and a BIL cash leg. No published
    CAGR/Sharpe to validate against.
  - What we implemented: AO(5,34) on SPY median price. awesome_cross:
    100% SPY when SMA5(med) >= SMA34(med), else 100% BIL.
    awesome_zero: 100% SPY when AO > 0 (equivalent to the cross on the
    oscillator itself, kept as a labeled variant). Signals at close,
    applied next trading day (one shift, no lookahead).
  - Validation: run `python3 strategy_awesome.py`; per-mode CSV at
    data/awesome_validation_20261012.csv.
  - Our deviations: Convention-A close execution (original: same-day —
    the signal-day close move is not captured); BIL cash leg; SPY only.

ALGORITHM INTUITION:
  The Awesome Oscillator measures the gap between short-term (5-bar)
  and medium-term (34-bar) momentum using the *median* price instead
  of the close — Williams' argument is that the median better reflects
  the bar's consensus value. When the fast average sits above the slow
  one, near-term momentum exceeds the baseline: stay long. It is a
  MACD with (5,34) on median price rather than (12,26) on closes —
  faster and twitchier than MACD, slower than a 5/20 price crossover.

WHEN IT WORKS:
  Smooth medium-term trends: the 34-bar baseline filters chop that
  would whipsaw a 5/20 system, while the 5-bar fast leg still reacts
  faster than MACD. [inferred from logic]

WHEN IT DOESN'T:
  Chop around the 34-bar average: repeated crosses with no follow
  through. Sharp reversals: the 34-bar leg lags badly (same failure
  as every slow-MA system). [inferred]

PAPER-UNIQUE ITEMS:
  - Median-price MAs (not closes) — the Williams signature; most
    crossover systems use closes.
  - (5,34) pair — Williams' chosen lengths (34 is a Fibonacci number);
    not the (12,26,9) MACD standard.
  - No signal line / histogram in the base rule — pure fast-vs-slow
    cross, simpler than MACD's triple structure.

DRAWDOWN ANATOMY (observed, run `python3 strategy_awesome.py`):
  - See data/awesome_validation_20261012.csv. Expected character:
    whipsaw in range-bound markets; late exits in fast selloffs.
    [to be filled by the validation run]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (awesome rows).
  - Validation: data/awesome_validation_20261012.csv.
  - 2026-10-13 audit fix: removed the in-code w_sig.shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (two-day stale signal). Re-validate on the next full run.
  - Full library run: data/final_summary_report.csv.

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - awesome_cross_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 5.82%/0.5229/-23.28% (1993-03-18->2026-11-23). Overlap vs original: +0.02pp CAGR. No discrepancy.
  - awesome_zero_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 5.82%/0.5229/-23.28% (1993-03-18->2026-11-23). Overlap vs original: +0.02pp CAGR. No discrepancy.
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If a
  change makes any section wrong, mark it "needs review" rather than
  leaving it silently stale.
"""

import os
from functools import lru_cache

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": ["turtle_etf_ohlc.parquet"],
    "csv": ["awesome_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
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


from taa_common.ohlc import _ticker_ohlc_v2 as _ticker_ohlc

AO_MODE_REGISTRY = {
    "awesome_cross": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "fast": 5,
        "slow": 34,
        "description": "AO(5,34): long when SMA5(med) >= SMA34(med)",
    },
    "awesome_zero": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "fast": 5,
        "slow": 34,
        "description": "AO(5,34): long when AO > 0 (zero-line cross)",
    },
    # _ext modes (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg is the synthetic DTB3-accrued T-bill series ("TBILL",
    # built in run() from FRED DTB3 — same construction as
    # strategy_shu_jump.py), so the track record extends to the first
    # 34-bar AO signal (1993-03-18) with no duration change. The AO
    # signals (median-price MAs from the self-loaded OHLC cache) are
    # identical to the originals; only the cash leg's return series
    # changes (DTB3 ≈ BIL + ~0.13pp/yr, the fund's expense ratio —
    # measured overlap cost in the docstring).
    "awesome_cross_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "fast": 5,
        "slow": 34,
        "fred": ["DTB3"],
        "description": "AO(5,34): long when SMA5(med) >= SMA34(med), DTB3 cash",
    },
    "awesome_zero_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "fast": 5,
        "slow": 34,
        "fred": ["DTB3"],
        "description": "AO(5,34): long when AO > 0 (zero-line cross), DTB3 cash",
    },
}
MODE_REGISTRY = AO_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AwesomeOscillator": ["awesome_cross", "awesome_zero", "awesome_cross_ext", "awesome_zero_ext"]}


class AwesomeOscillator(Algo):
    """Bill Williams Awesome Oscillator system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AwesomeOscillator":
        key = mode.lower()
        if key not in AO_MODE_REGISTRY:
            raise ValueError(f"Unknown AwesomeOscillator mode: {mode}")
        cfg = AO_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return AwesomeOscillator(
            tickers=tickers,
            mode=key,
            fast=kwargs.pop("fast", cfg["fast"]),
            slow=kwargs.pop("slow", cfg["slow"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="awesome_cross", fast=5, slow=34, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.fast = int(fast)
        self.slow = int(slow)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_ohlc(self):
        df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
        ohlc = _ticker_ohlc(df, self.equity)
        return ohlc[["High", "Low"]]

    def _compute_weights(self, ohlc):
        med = (ohlc["High"] + ohlc["Low"]) / 2.0
        ma_fast = med.rolling(self.fast).mean()
        ma_slow = med.rolling(self.slow).mean()
        ao = ma_fast - ma_slow
        # _ext modes run their base mode's signal (same rule, DTB3 cash
        # leg); the registry key keeps the _ext identity in res.mode.
        # Without this, "awesome_cross_ext" fell into the else
        # (awesome_zero) branch — mathematically equivalent here
        # (AO > 0 ⟺ SMA5 > SMA34, up to ties), but the code must do what
        # it says. Fixed Nov 25 2026, batch D2.
        _m = self.mode
        if _m.endswith("_ext"):
            _m = _m[: -len("_ext")]
        if _m == "awesome_cross":
            w_sig = (ma_fast >= ma_slow).astype(float)
        else:  # awesome_zero
            w_sig = (ao > 0).astype(float)
        w_sig[ma_slow.isna()] = np.nan
        # Convention A (fixed 2026-10-13): w[t] = signal decided at close t
        # (data through t); the runner's B.shift(1) applies the one-day
        # execution lag. The old w_sig.shift(1) here stacked with the
        # runner's shift into a two-day stale signal.
        w = w_sig
        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=ohlc.index, columns=cols)
        B[self.equity] = w
        B[self.cash] = 1.0 - w
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], ohlc
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, ohlc

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None and {"High", "Low"}.issubset(prices_daily.columns):
            ohlc = prices_daily[["High", "Low"]]
        else:
            ohlc = self._load_ohlc()
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("AwesomeOscillator: no valid weights.")
        px_close = (
            prices_daily
            if prices_daily is not None
            else pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
        )
        if self.cash == "TBILL" and self.cash not in px_close.columns:
            # _ext modes, standalone path (main()): build the synthetic
            # DTB3 T-bill leg here; the runner path injects it in run().
            px_close = px_close.copy()
            px_close[self.cash] = _synthetic_tbill_prices(px_close.index, _load_dtb3())
        cols = [self.equity, self.cash]
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # The runner's panel can start later than the OHLC cache (common
        # valid period after dropna); align on the shared dates.
        idx = B.index.intersection(rets.index)
        if len(idx) == 0:
            raise RuntimeError("no overlap between weights and price panel")
        B = B.loc[idx]
        rets = rets.loc[idx]
        res = AlgoResult(rets, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext modes: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select the equity column only first, so no stale BIL column
            # rides along into run_daily_direct's returns. Originals
            # (cash == "BIL") are untouched.
            S = S[[self.equity]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("AWESOME OSCILLATOR (Bill Williams; je-suis-tm/quant-trading recon.)")
    print("=" * 72)
    for mode in AO_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = AwesomeOscillator.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift applies — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "awesome_validation_20261012.csv"), index=False)
    print("\nwrote data/awesome_validation_20261012.csv")


if __name__ == "__main__":
    main()
