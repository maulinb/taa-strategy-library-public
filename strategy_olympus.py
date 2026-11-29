#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Olympus (GPA OG + R4) — next-session OPEN execution implementation.

SOURCE:
  Manuel Bravo (u/hillionman), "Olympus (GPA OG + R4)", r/LETFs, Nov 2026.
  BestFolio: https://bestfolio.app/strategies/olympus
  Rule freeze: 2026-11-11. BestFolio page checked 2026-11-29.
STATUS:
  Explicit partial reconstruction. Public rules establish sleeve structure,
  35%/25% QQQ 20d-RV hysteresis, 40%-to-20% core TQQQ trim, alternate-December
  core reset, R4 1/3 holdings, high-vol defensive holdings, and RSI dip gate.
  Exact core high-vol split, R4 dip remainder, and simultaneous-state priority
  are not disclosed in the public text. They are isolated as documented
  assumptions below; do not call this a fully faithful replication.
EXECUTION:
  Signals use close t; target weights are effective at open t+1. X[t] is the
  open[t+1]/open[t] price relative, so AlgoResult's single B.shift(1) applies
  the close-t target to the open(t+1)->open(t+2) interval. No close-to-close
  substitution is made. OHLC must be split/dividend adjusted consistently.
HISTORY:
  This first production mode uses actual ETF histories only (common history
  starts when every required ticker is available). It does NOT fabricate
  pre-inception TQQQ, AVUV, AVDV, KMLM, or IEF returns. BestFolio's published
  proxy chain can be added as a separately labeled mode after proxy data
  vintage and total-return conventions are verified.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

DATA_SOURCES = {
    "yahoo": ["TQQQ", "AVUV", "AVDV", "KMLM", "GLD", "IEF", "QQQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

OLYMPUS_MODE_REGISTRY = {
    "olympus_live_etf_next_open": {
        "label": "Olympus — live ETF history, next-open execution",
        "tickers": ["TQQQ", "AVUV", "AVDV", "KMLM", "GLD", "IEF", "QQQ"],
        "ohlc_path": "data/olympus_ohlc.parquet",
        "fee": 0.001,
        "stress_fee_multiplier": 3.0,
    }
}
MODE_REGISTRY = OLYMPUS_MODE_REGISTRY
MODES = {"Olympus": list(OLYMPUS_MODE_REGISTRY)}


class Olympus(Algo):
    """Daily Olympus signals with genuine next-session-open return accounting."""

    PRICE_TYPE = "absolute"
    SELF_LOADING = True
    TURNOVER_FEE = 0.001
    CORE_ASSETS = ("TQQQ", "AVUV", "AVDV", "KMLM", "GLD")
    ALL_ASSETS = ("TQQQ", "AVUV", "AVDV", "KMLM", "GLD", "IEF")
    SIGNAL_ASSETS = ("QQQ",)

    # Public description does not disclose these exact allocation mechanics.
    # Keep assumptions visible and overridable rather than burying them.
    ASSUMPTIONS = {
        "core_high_vol_tqqq_replacement": "split_equally_KMLM_GLD",
        "r4_dip_remainder": "split_equally_KMLM_GLD",
        "r4_state_priority": "high_volatility_over_dip",
        "alternate_december_schedule": "even_calendar_years",
        "core_trim_rebalance": "TQQQ_to_20pct_core_other_four_to_25pct_each",
        "core_volatility_gate": "replace_baseline_20pct_TQQQ_with_10pct_KMLM_and_10pct_GLD",
        "core_trim_weight_drift": "close_to_close_core_sleeve_estimate",
    }

    @classmethod
    def from_registry(cls, mode="olympus_live_etf_next_open", **kwargs):
        key = mode.lower()
        if key not in OLYMPUS_MODE_REGISTRY:
            raise ValueError(f"Unknown Olympus mode: {mode}")
        return cls(mode=key, config=OLYMPUS_MODE_REGISTRY[key], **kwargs)

    def __init__(self, mode="olympus_live_etf_next_open", config=None,
                 fee=None, stress_fee_multiplier=None, **kwargs):
        super().__init__(min_history_days=205, **kwargs)
        if config is None:
            config = OLYMPUS_MODE_REGISTRY.get(mode)
        if config is None:
            raise ValueError(f"Unknown Olympus mode: {mode}")
        self.mode = mode
        self.config = dict(config)
        self.fee = float(self.config.get("fee", self.TURNOVER_FEE) if fee is None else fee)
        self.stress_fee_multiplier = float(
            self.config.get("stress_fee_multiplier", 3.0)
            if stress_fee_multiplier is None else stress_fee_multiplier
        )
        self.investable = list(self.ALL_ASSETS)
        self.ohlc_path = Path(self.config.get("ohlc_path", "data/olympus_ohlc.parquet"))

    @staticmethod
    def _field(panel: pd.DataFrame, ticker: str, field: str) -> pd.Series:
        if isinstance(panel.columns, pd.MultiIndex):
            # Accept (ticker, field) and (field, ticker) layouts.
            for key in ((ticker, field), (ticker, field.title()),
                        (field, ticker), (field.title(), ticker)):
                if key in panel.columns:
                    return panel[key].astype(float)
        candidates = [f"{ticker}_{field}", f"{field}_{ticker}"]
        for c in candidates:
            if c in panel.columns:
                return panel[c].astype(float)
        raise ValueError(f"Olympus OHLC panel missing {ticker} {field}")

    @classmethod
    def normalize_ohlc(cls, panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        if not isinstance(panel.index, pd.DatetimeIndex):
            panel = panel.copy()
            panel.index = pd.to_datetime(panel.index)
        panel = panel.sort_index()
        if panel.index.has_duplicates:
            raise ValueError("Olympus OHLC panel has duplicate dates.")
        opens, closes = {}, {}
        for ticker in cls.ALL_ASSETS + cls.SIGNAL_ASSETS:
            opens[ticker] = cls._field(panel, ticker, "open")
            closes[ticker] = cls._field(panel, ticker, "close")
        op = pd.DataFrame(opens, index=panel.index).replace([np.inf, -np.inf], np.nan)
        cl = pd.DataFrame(closes, index=panel.index).replace([np.inf, -np.inf], np.nan)
        # No backfill: a ticker's first real observation remains its first.
        op, cl = op.ffill(), cl.ffill()
        common = op.notna().all(axis=1) & cl.notna().all(axis=1)
        return op.loc[common], cl.loc[common]

    @staticmethod
    def _rsi(close: pd.Series, period=14) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        rs = gain / loss.replace(0.0, np.nan)
        rsi = 100.0 - 100.0 / (1.0 + rs)
        rsi = rsi.mask((loss == 0) & (gain > 0), 100.0)
        rsi = rsi.mask((gain == 0) & (loss > 0), 0.0)
        return rsi

    @staticmethod
    def _volatility_state(rv: pd.Series, on=0.35, off=0.25) -> pd.Series:
        state = False
        out = []
        for value in rv:
            if np.isfinite(value):
                if not state and value > on:
                    state = True
                elif state and value < off:
                    state = False
            out.append(state)
        return pd.Series(out, index=rv.index, dtype=bool)

    @staticmethod
    def _core_base(trimmed=False):
        if trimmed:
            return {"TQQQ": 0.20, "AVUV": 0.25, "AVDV": 0.25, "KMLM": 0.25, "GLD": 0.25}
        return {a: 0.20 for a in Olympus.CORE_ASSETS}

    @staticmethod
    def _core_target(trimmed: bool, high_vol: bool) -> dict:
        w = Olympus._core_base(trimmed)
        if high_vol:
            # Assumption A1: the public page says the TQQQ sleeve moves to
            # managed futures and gold, but does not publish their split.
            w["TQQQ"] = 0.0
            w["KMLM"] += 0.10
            w["GLD"] += 0.10
        return w

    @staticmethod
    def _r4_target(high_vol: bool, dip: bool) -> dict:
        if high_vol:
            return {"TQQQ": 0.0, "KMLM": 1/3, "GLD": 1/3, "IEF": 1/3}
        if dip:
            # Assumption A2: 50% TQQQ; remaining 50% split evenly between
            # managed futures and gold. Public page does not specify remainder.
            return {"TQQQ": 0.50, "KMLM": 0.25, "GLD": 0.25, "IEF": 0.0}
        return {"TQQQ": 1/3, "KMLM": 1/3, "GLD": 1/3, "IEF": 0.0}

    def _daily_targets(self, close: pd.DataFrame) -> pd.DataFrame:
        qqq = close["QQQ"]
        qret = qqq.pct_change(fill_method=None)
        rv = qret.rolling(20, min_periods=20).std(ddof=1) * np.sqrt(252)
        high_vol = self._volatility_state(rv)
        rsi = self._rsi(qqq, 14)
        sma200 = qqq.rolling(200, min_periods=200).mean()
        dip = (rsi < 30.0) & (qqq > sma200)

        out = pd.DataFrame(0.0, index=close.index, columns=self.ALL_ASSETS)
        trimmed = False
        core_actual = pd.Series(self._core_base(), dtype=float)
        prev_close = close.loc[close.index[0], list(self.CORE_ASSETS)].astype(float)

        for i, date in enumerate(close.index):
            if i > 0:
                today = close.loc[date, list(self.CORE_ASSETS)].astype(float)
                rel = today / prev_close
                core_actual = core_actual * rel
                total = core_actual.sum()
                if np.isfinite(total) and total > 0:
                    core_actual /= total
                prev_close = today

            # Assumption A3: "every other December" is interpreted as even
            # calendar years. This is an explicit schedule, not source-confirmed.
            if date.month == 12 and date.day >= 1 and date.is_month_end:
                if date.year % 2 == 0:
                    trimmed = False
                    core_actual = pd.Series(self._core_base(), dtype=float)

            # TQQQ trim is triggered by the drifted core sleeve's own share,
            # not its total-portfolio share. The target takes effect next open.
            if not trimmed and core_actual.get("TQQQ", 0.0) >= 0.40:
                trimmed = True
                core_actual = pd.Series(self._core_base(trimmed=True), dtype=float)

            hv = bool(high_vol.loc[date])
            core = self._core_target(trimmed, hv)
            r4 = self._r4_target(hv, bool(dip.loc[date]) if pd.notna(dip.loc[date]) else False)

            for asset, weight in core.items():
                out.loc[date, asset] += 0.70 * weight
            for asset, weight in r4.items():
                out.loc[date, asset] += 0.30 * weight

        if not np.allclose(out.sum(axis=1).values, 1.0, atol=1e-10):
            raise RuntimeError("Olympus target weights do not sum to 1.")
        if (out < -1e-12).any().any():
            raise RuntimeError("Olympus produced a short position.")
        return out

    def run_daily_direct(self, ohlc: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        opens, closes = self.normalize_ohlc(ohlc)
        if len(opens) < 210:
            raise ValueError(f"Olympus requires at least 210 common OHLC sessions; got {len(opens)}.")
        targets = self._daily_targets(closes)
        # Open-to-open return on row t is Open[t+1] / Open[t].  B[t-1]
        # was decided at Close[t-1], so AlgoResult's single shift applies it
        # from Open[t] onward. Drop the final date (no next open to price).
        X = opens.shift(-1).div(opens).iloc[:-1]
        B = targets.reindex(X.index).fillna(0.0)
        if not np.allclose(B.sum(axis=1).values, 1.0, atol=1e-10):
            raise RuntimeError("Olympus daily weights do not sum to 1.")
        result = AlgoResult(X, B, initial_wealth=initial_wealth)
        result.fee = self.fee
        result.mode = self.mode
        result.execution = "signal_close_to_next_session_open; open_to_open_returns"
        result.assumptions = dict(self.ASSUMPTIONS)
        return result

    def run(self, S=None, n_jobs=1, log_progress=True):
        # SELF_LOADING: the runner's close-only price panel is intentionally
        # ignored. The dedicated adjusted-OHLC cache is required.
        path = self.ohlc_path
        if not path.exists():
            raise FileNotFoundError(
                f"Olympus requires adjusted daily OHLC cache at {path}. "
                "Build it with data/pull_olympus_ohlc.py; close-only panels "
                "cannot support next-open execution."
            )
        panel = pd.read_parquet(path)
        return self.run_daily_direct(panel)


if __name__ == "__main__":
    import yfinance as yf

    tickers = list(OLYMPUS_MODE_REGISTRY["olympus_live_etf_next_open"]["tickers"])
    raw = yf.download(tickers, start="2018-01-01", auto_adjust=True, progress=False, group_by="ticker")
    # Standalone convenience only; production uses the frozen local parquet.
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.set_names(["ticker", "field"])
    algo = Olympus.from_registry()
    res = algo.run_daily_direct(raw)
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + rets).cumprod()
    print(f"next-open CAGR={(equity.iloc[-1] / equity.iloc[0]) ** (252/len(rets)) - 1:.2%}")
