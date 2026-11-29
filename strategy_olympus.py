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

ALGORITHM INTUITION:
  A 70% five-asset core carries leveraged Nasdaq exposure with small-value,
  managed-futures and gold diversification. A 30% R4 sleeve changes its
  risk mix when QQQ volatility rises or QQQ becomes oversold above its
  long-term trend. Holdings drift until a sleeve signal flips.

WHEN IT WORKS:
  It can participate in persistent Nasdaq-led advances while diversifying
  with small value, managed futures and gold. The volatility switch can
  reduce exposure during sustained high-volatility periods.

PAPER-UNIQUE ITEMS:
  Next-session-open execution, open-to-open returns, separate sleeve drift,
  live-ETF-only history, and explicitly labeled assumptions are repository
  implementation choices. They are not the BestFolio close-fill backtest.

DRAWDOWN ANATOMY:
  No independent next-open backtest has been run yet. The source identifies
  leveraged Nasdaq exposure as the dominant risk and notes joint declines
  in equities, managed futures and gold as a difficult regime.

WHERE TO FIND RESULTS:
  Strategy: strategy_olympus.py
  Tests: tests/test_olympus.py
  OHLC builder: data/pull_olympus_ohlc.py
  Specification: docs/specs/strategy_olympus.md
  Local CAGR/Sharpe/MaxDD: pending data-cache generation and CI validation.

MAINTENANCE NOTE:
  Keep next-open execution and drift-until-flip accounting intact. If a
  source ambiguity is resolved, update ASSUMPTIONS, tests and the spec.
  Never silently replace actual ETF histories with synthetic proxy returns.
"""

from __future__ import annotations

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
        "core_trim_rebalance": "TQQQ_to_20pct_core_add_excess_equally_to_other_four",
        "core_volatility_gate": "replace_baseline_20pct_TQQQ_with_10pct_KMLM_and_10pct_GLD",
        "core_trim_weight_drift": "OHLC_open_close_and_overnight_mark_to_market",
    }

    @classmethod
    def from_registry(cls, mode="olympus_live_etf_next_open", **kwargs):
        key = mode.lower()
        if key not in OLYMPUS_MODE_REGISTRY:
            raise ValueError(f"Unknown Olympus mode: {mode}")
        return cls(mode=key, config=OLYMPUS_MODE_REGISTRY[key], **kwargs)

    def __init__(self, mode="olympus_live_etf_next_open", config=None,
                 fee=None, **kwargs):
        super().__init__(min_history_days=205, **kwargs)
        if config is None:
            config = OLYMPUS_MODE_REGISTRY.get(mode)
        if config is None:
            raise ValueError(f"Unknown Olympus mode: {mode}")
        self.mode = mode
        self.config = dict(config)
        self.fee = float(self.config.get("fee", self.TURNOVER_FEE) if fee is None else fee)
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
    def _core_base():
        return {a: 0.20 for a in Olympus.CORE_ASSETS}

    @staticmethod
    def _core_target(high_vol: bool) -> dict:
        w = Olympus._core_base()
        if high_vol:
            # Assumption A1: BestFolio says the TQQQ weight moves to managed
            # futures and gold, but does not publish their exact split.
            w["TQQQ"] = 0.0
            w["KMLM"] += 0.10
            w["GLD"] += 0.10
        return w

    @staticmethod
    def _trim_core_weights(actual: pd.Series) -> dict:
        """Cut TQQQ to 20% of core and distribute its excess equally."""
        w = pd.Series(actual, dtype=float).reindex(Olympus.CORE_ASSETS).copy()
        excess = float(w["TQQQ"] - 0.20)
        if excess < -1e-12:
            raise ValueError("Core TQQQ weight must be at least 20% to trim.")
        w["TQQQ"] = 0.20
        for asset in Olympus.CORE_ASSETS:
            if asset != "TQQQ":
                w[asset] += excess / 4.0
        if not np.isclose(w.sum(), 1.0, atol=1e-10):
            raise RuntimeError("Core trim weights do not sum to 1.")
        return w.to_dict()

    @staticmethod
    def _r4_target(high_vol: bool, dip: bool) -> dict:
        if high_vol:
            return {"TQQQ": 0.0, "KMLM": 1/3, "GLD": 1/3, "IEF": 1/3}
        if dip:
            # Assumption A2: 50% TQQQ; remaining 50% split evenly between
            # managed futures and gold. Public page does not specify remainder.
            return {"TQQQ": 0.50, "KMLM": 0.25, "GLD": 0.25, "IEF": 0.0}
        return {"TQQQ": 1/3, "KMLM": 1/3, "GLD": 1/3, "IEF": 0.0}

    def _daily_weights(self, opens: pd.DataFrame, closes: pd.DataFrame) -> pd.DataFrame:
        """Actual total-portfolio weights at each next session's open.

        Core and R4 are tracked independently. Asset weights and the 70/30
        sleeve capital split both drift between signal flips. A sleeve flip
        rebalances only that sleeve at Open[t+1].
        """
        qqq = closes["QQQ"]
        rv = qqq.pct_change(fill_method=None).rolling(20, min_periods=20).std(ddof=1) * np.sqrt(252)
        high_vol = self._volatility_state(rv)
        rsi = self._rsi(qqq, 14)
        sma200 = qqq.rolling(200, min_periods=200).mean()
        dip = (rsi < 30.0) & (qqq > sma200)
        month_ends = set(closes.groupby(closes.index.to_period("M")).tail(1).index)
        valid_signal = rv.notna() & rsi.notna() & sma200.notna()
        if not valid_signal.any():
            raise ValueError("Olympus has insufficient QQQ history for RV20, RSI14 and SMA200.")
        first_valid = int(np.flatnonzero(valid_signal.to_numpy())[0])

        dates = closes.index[first_valid:-1]  # warmup excluded; final date has no next open
        out = pd.DataFrame(0.0, index=dates, columns=self.ALL_ASSETS)
        core_actual = pd.Series(self._core_base(), dtype=float)
        core_target = self._core_target(False)
        core_share = 0.70
        core_vol_state = None
        r4_assets = ["TQQQ", "KMLM", "GLD", "IEF"]
        r4_actual = pd.Series(self._r4_target(False, False), dtype=float)
        r4_target = self._r4_target(False, False)
        r4_share = 0.30
        r4_state = None

        for i, date in enumerate(dates):
            absolute_i = first_valid + i
            next_date = closes.index[absolute_i + 1]
            hv = bool(high_vol.loc[date])
            dip_now = bool(dip.loc[date]) if pd.notna(dip.loc[date]) else False
            next_r4_state = "high_vol" if hv else ("dip" if dip_now else "normal")

            # First signal opens the portfolio at the next session's open.
            if i == 0:
                core_vol_state = hv
                r4_state = next_r4_state
                core_target = self._core_target(hv)
                r4_target = self._r4_target(hv, dip_now)
                core_actual = pd.Series(core_target, dtype=float)
                r4_actual = pd.Series(r4_target, dtype=float)
                total = pd.Series(0.0, index=self.ALL_ASSETS)
                for asset, weight in core_actual.items():
                    total[asset] += core_share * weight
                for asset, weight in r4_actual.items():
                    total[asset] += r4_share * weight
                out.loc[date] = total
                continue

            # Mark each sleeve from today's open to today's close.
            core_intraday = closes.loc[date, list(self.CORE_ASSETS)].div(
                opens.loc[date, list(self.CORE_ASSETS)]
            )
            core_values = core_actual * core_intraday
            core_intraday_growth = float(core_values.sum())
            core_at_close = core_values / core_intraday_growth

            r4_intraday = closes.loc[date, r4_assets].div(opens.loc[date, r4_assets])
            r4_values = r4_actual * r4_intraday
            r4_intraday_growth = float(r4_values.sum())
            r4_at_close = r4_values / r4_intraday_growth

            total_intraday_growth = (
                core_share * core_intraday_growth + r4_share * r4_intraday_growth
            )
            core_share_close = core_share * core_intraday_growth / total_intraday_growth
            r4_share_close = r4_share * r4_intraday_growth / total_intraday_growth

            # Signals use today's close. "Every other December" is assumed
            # to mean even years, using the last trading session of December.
            scheduled_reset = date in month_ends and date.month == 12 and date.year % 2 == 0
            vol_flip = hv != core_vol_state
            trim = (not hv) and core_at_close["TQQQ"] >= 0.40
            core_event = scheduled_reset or vol_flip or trim
            if scheduled_reset or vol_flip:
                core_target = self._core_target(hv)
            elif trim:
                core_target = self._trim_core_weights(core_at_close)

            r4_event = next_r4_state != r4_state
            if r4_event:
                r4_target = self._r4_target(hv, dip_now)

            # Carry each sleeve through the close-to-next-open gap. The
            # overnight growth changes the 70/30 capital split even if no
            # sleeve flips; this avoids an unintended daily 70/30 rebalance.
            core_gap = opens.loc[next_date, list(self.CORE_ASSETS)].div(
                closes.loc[date, list(self.CORE_ASSETS)]
            )
            r4_gap = opens.loc[next_date, r4_assets].div(closes.loc[date, r4_assets])
            core_overnight_growth = float((core_at_close * core_gap).sum())
            r4_overnight_growth = float((r4_at_close * r4_gap).sum())
            total_overnight_growth = (
                core_share_close * core_overnight_growth
                + r4_share_close * r4_overnight_growth
            )
            core_share_next = core_share_close * core_overnight_growth / total_overnight_growth
            r4_share_next = r4_share_close * r4_overnight_growth / total_overnight_growth

            if core_event:
                core_next = pd.Series(core_target, dtype=float)
            else:
                core_values_next = core_at_close * core_gap
                core_next = core_values_next / core_values_next.sum()
            if r4_event:
                r4_next = pd.Series(r4_target, dtype=float)
            else:
                r4_values_next = r4_at_close * r4_gap
                r4_next = r4_values_next / r4_values_next.sum()

            total = pd.Series(0.0, index=self.ALL_ASSETS)
            for asset, weight in core_next.items():
                total[asset] += core_share_next * weight
            for asset, weight in r4_next.items():
                total[asset] += r4_share_next * weight
            out.loc[date] = total

            core_actual, r4_actual = core_next, r4_next
            core_share, r4_share = core_share_next, r4_share_next
            core_vol_state, r4_state = hv, next_r4_state

        if not np.allclose(out.sum(axis=1).values, 1.0, atol=1e-10):
            raise RuntimeError("Olympus drifted weights do not sum to 1.")
        if (out < -1e-12).any().any():
            raise RuntimeError("Olympus produced a short position.")
        return out

    def run_daily_direct(self, ohlc: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        opens, closes = self.normalize_ohlc(ohlc)
        if len(opens) < 210:
            raise ValueError(f"Olympus requires at least 210 common OHLC sessions; got {len(opens)}.")
        # X[t] is Open[t+1]/Open[t]. B[t-1] applies over this interval;
        # B[t] records the post-execution holdings at Open[t+1].
        B = self._daily_weights(opens, closes)
        X = opens.shift(-1).div(opens).reindex(B.index)
        if not np.allclose(B.sum(axis=1).values, 1.0, atol=1e-10):
            raise RuntimeError("Olympus daily weights do not sum to 1.")
        # Compute turnover at the actual next-open execution point. The
        # framework's generic fee helper assumes close-to-close timing, so
        # apply next-open costs directly to X and disable its second fee pass.
        held = B.shift(1)
        asset_after_move = held * X
        gross_portfolio_rel = asset_after_move.sum(axis=1)
        drifted = asset_after_move.div(gross_portfolio_rel.replace(0.0, np.nan), axis=0)
        turnover = (B - drifted).abs().sum(axis=1).fillna(0.0)
        rebalance_costs = turnover * self.fee
        cost_factor = 1.0 - rebalance_costs
        # The first target is established at Open[1]; charge initial
        # one-way deployment cost there. Compose it multiplicatively with
        # any subsequent rebalance cost rather than adding two costs.
        if len(cost_factor) > 1:
            initial_cost = self.fee * B.iloc[0].abs().sum()
            cost_factor.iloc[1] *= (1.0 - initial_cost)
        costs = 1.0 - cost_factor
        X_net = X.mul(cost_factor, axis=0)
        result = AlgoResult(X_net, B, initial_wealth=initial_wealth)
        result.fee = 0.0  # costs already embedded once in X_net
        result.mode = self.mode
        result.execution = "signal_close_to_next_session_open; open_to_open_returns"
        result.gross_X = X
        result.transaction_costs = costs
        result.turnover_by_day = turnover
        result.assumptions = dict(self.ASSUMPTIONS)
        return result

    def run(self, S=None, n_jobs=1, log_progress=True):
        # SELF_LOADING: the runner's close-only price panel is intentionally
        # ignored. The dedicated adjusted-OHLC cache is required.
        from data.ensure_cache import ensure_cache

        path = Path(ensure_cache("olympus_ohlc.parquet"))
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
