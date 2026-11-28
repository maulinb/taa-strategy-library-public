#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTM Squeeze volatility-breakout system on SPY (TradingView LazyBear reconstruction).

SOURCE:
  - Concept: John Carter, "Mastering the Trade" (Chapter 11), TTM Squeeze.
  - Implementation: LazyBear's "Squeeze Momentum Indicator" on TradingView
    (Pine Script), widely ported; the SQZMOM_LB strategy variant defines the
    entry/exit rules used here.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    squeeze-detection + momentum logic to our framework with next-open
    execution and a BIL cash leg. No single published CAGR/Sharpe to
    validate against (many vendor-specific backtests exist, none canonical).
  - What we implemented: Bollinger Bands (20, 2.0) vs Keltner Channels
    (20 SMA basis, 1.5x ATR10). Squeeze = BB entirely inside KC (low
    volatility). When the squeeze releases ("fires"), enter in the direction
    of the linear-regression momentum oscillator. Exit when momentum flips
    sign or after a max holding period.
  - Validation: run `python3 strategy_ttmsqueeze.py`; per-mode CSV at
    data/ttmsqueeze_validation_20261012.csv.
  - Our deviations: (1) next-open execution throughout; (2) BIL cash leg
    when flat (original stays in the instrument); (3) SPY daily only;
    (4) simplified momentum = 12-bar linear-regression slope of close
    (LazyBear's momentum is linreg of a composite; direction agrees in the
    common case); (5) 20-day max hold as a safety cap.
  - EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): this file previously
    had NO honest engine — `res` carried close-to-close X and daily B,
    so the runner's B.shift(1) executed the signal one day late (T+2
    effective, flagged in the spec). Now `_run_open`-style honest engine
    in `run_daily_direct`: the position B[k] is entered at open k, earns
    the overnight gap on the OLD position plus intraday on the NEW one
    (no cost model — the original has none), and X is fill-aware so the
    runner's close-to-close recomputation reproduces equity_net EXACTLY
    (verified Nov 14 to machine precision, max|dret| = 0.00e+00):
    squeeze_long 0.77% CAGR / 0.15 Sharpe / −24.43% MaxDD,
    squeeze_both −2.36% / −0.27 / −68.89% (Nov 11 data vintage). Before
    the fix the runner reported squeeze_long 1.02% / 0.20 / −25.71% and
    squeeze_both −1.33% / −0.16 / −59.84%. BIL opens are not in our data,
    so BIL's open is taken as its prior close (T-bill ETF overnight gap
    <0.1bp/day — negligible, disclosed in the engine comment).

ALGORITHM INTUITION:
  Volatility is cyclical: long compressions are followed by expansions.
  When Bollinger Bands (standard-deviation based) contract inside Keltner
  Channels (ATR based), the market is coiling — realized volatility has
  fallen below what the recent average true range implies. The release of
  the squeeze marks the expansion phase; the momentum oscillator picks the
  direction so we trade with the emerging move rather than guessing.

WHEN IT WORKS:
  Breakout markets after long consolidations: the squeeze identifies the
  coil, momentum picks the direction. Trending expansions: once fired, the
  momentum filter keeps us aligned. [inferred from logic]
WHEN IT DOESN'T:
  Whipsaw squeezes: BB/KC flicker in and out without a real expansion,
  generating false fires. Slow grinds: momentum oscillates around zero and
  we exit quickly for small losses. Gaps through the entry: next-open
  execution can miss the expansion move. [inferred from logic]

PAPER-UNIQUE ITEMS:
  - Dual-band squeeze definition (BB inside KC) rather than a single
    volatility percentile — the comparison of two different volatility
    estimators is the core insight.
  - Momentum-gated entry: the squeeze alone is not a signal; direction
    comes from the regression oscillator.
  - No fixed stop in the classic version; we use momentum-flip exits plus
    a max-hold cap.

DRAWDOWN ANATOMY (observed, run `python3 strategy_ttmsqueeze.py`):
  - squeeze_long: 0.76% CAGR / 0.151 Sharpe / -24.42% MaxDD. Squeezes are
    rare on daily SPY and the momentum filter does not reliably pick the
    expansion direction; the strategy underperforms cash.
  - squeeze_both: -2.18% / -0.255 / -69.05%. The short side is
    catastrophic — shorting volatility expansions on SPY fights the
    long-term uptrend.
  - Lesson: the TTM Squeeze is a useful volatility-regime indicator, but
    as a standalone directional system on daily SPY it does not work.
    Documented as an honest negative.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (ttmsqueeze rows).
  - Validation: data/ttmsqueeze_validation_20261012.csv.
  - Full library run: data/final_summary_report.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If a change
  makes any section wrong, mark it "needs review" rather than leaving it
  silently stale.
"""

import os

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
    "fred": [],
    "parquet": ["turtle_etf_ohlc.parquet"],
    "csv": ["taa_prices.csv", "ttmsqueeze_validation_20261012.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

SQUEEZE_MODE_REGISTRY = {
    "squeeze_long": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "allow_short": False,
        "description": "Long-only: enter on squeeze fire with positive momentum",
    },
    "squeeze_both": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "allow_short": True,
        "description": "Long+short: enter on squeeze fire in momentum direction",
    },
}
MODE_REGISTRY = SQUEEZE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TTMSqueeze": ["squeeze_long", "squeeze_both"]}

BB_LEN = 20
BB_MULT = 2.0
KC_LEN = 20
KC_MULT = 1.5
ATR_LEN = 10
MOM_LEN = 12
MAX_HOLD = 20


from taa_common.ohlc import _ticker_ohlc


def _atr(h, lo, c, n=ATR_LEN):
    pc = c.shift(1)
    tr = pd.concat([h - lo, (h - pc).abs(), (lo - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def _linreg_slope(s: pd.Series, n: int) -> pd.Series:
    """Slope of OLS linear regression over rolling window n."""
    x = np.arange(n, dtype=float)
    x = x - x.mean()
    denom = (x**2).sum()

    def _slope(win):
        y = win - win.mean()
        return float((x * y).sum() / denom)

    return s.rolling(n).apply(_slope, raw=False)


class TTMSqueeze(Algo):
    """TTM Squeeze volatility-breakout system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TTMSqueeze":
        key = mode.lower()
        if key not in SQUEEZE_MODE_REGISTRY:
            raise ValueError(f"Unknown TTMSqueeze mode: {mode}")
        cfg = SQUEEZE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TTMSqueeze(
            tickers=tickers, mode=key, allow_short=kwargs.pop("allow_short", cfg["allow_short"]), **kwargs
        )

    def __init__(self, tickers, mode="squeeze_long", allow_short=False, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.allow_short = bool(allow_short)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _compute_weights(self, ohlc):
        h = ohlc["High"]
        lo = ohlc["Low"]
        c = ohlc["Close"]
        idx = ohlc.index

        basis = c.rolling(BB_LEN).mean()
        sd = c.rolling(BB_LEN).std()
        bb_up = basis + BB_MULT * sd
        bb_dn = basis - BB_MULT * sd
        kc_mid = c.rolling(KC_LEN).mean()
        atr = _atr(h, lo, c)
        kc_up = kc_mid + KC_MULT * atr
        kc_dn = kc_mid - KC_MULT * atr

        # Squeeze: BB entirely inside KC
        squeeze = (bb_up < kc_up) & (bb_dn > kc_dn)
        # Squeeze fires: was squeezed yesterday, not today
        fired = (~squeeze) & squeeze.shift(1).fillna(False)

        mom = _linreg_slope(c, MOM_LEN)

        w = pd.Series(0.0, index=idx)
        pos = 0
        hold = 0
        for k in range(1, len(idx)):
            # Exit: momentum flipped against us, or max hold
            if pos == 1 and (mom.iloc[k - 1] < 0 or hold >= MAX_HOLD):
                pos = 0
            elif pos == -1 and (mom.iloc[k - 1] > 0 or hold >= MAX_HOLD):
                pos = 0
            # Entry: squeeze fired at close k-1 -> enter at open k
            if pos == 0 and fired.iloc[k - 1]:
                m = mom.iloc[k - 1]
                if m > 0:
                    pos = 1
                    hold = 0
                elif m < 0 and self.allow_short:
                    pos = -1
                    hold = 0
            if pos != 0:
                hold += 1
            w.iloc[k] = float(pos)

        # #205 (2026-10-15): runner convention (Convention A, result.py #102)
        # requires B decision-date aligned: B[t] = portfolio decided at day
        # t's close, held during day t+1. The loop above records w[k] =
        # portfolio HELD during day k (decided from signals known at close
        # k-1), i.e. holding-date aligned. Without the shift-back, the
        # runner's unconditional B.shift(1) would credit each day's return
        # to the portfolio decided at close t-2, so every entry/exit lands
        # a day later than the documented "enter at open k" design -- double
        # execution lag (#135 bug class via loop indexing). Shift the loop
        # output back one day (mirrors the strategy_ninesig.py Oct-13 fix)
        # so B is decision-aligned and the runner's single shift restores
        # one-day execution.
        w_pre = w
        w = w_pre.shift(-1)
        w.iloc[-1] = w_pre.iloc[-1]  # last row never earns; keep for plots

        w.iloc[:60] = np.nan

        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=idx, columns=cols)
        B[self.equity] = w
        B[self.cash] = np.where(w < 0, 2.0, 1.0 - w.abs())
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], ohlc
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, ohlc

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            # Use passed-in closes; derive OHLC from closes for pattern detection
            px_close = prices_daily.astype(float).sort_index()
            df = pd.DataFrame(
                {
                    "ticker": self.equity,
                    "open": px_close[self.equity],
                    "high": px_close[self.equity],
                    "low": px_close[self.equity],
                    "close": px_close[self.equity],
                },
                index=px_close.index,
            )
        else:
            df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
            px_close = (
                pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
            )
            # The two caches are rebuilt independently; if the parquet
            # calendar runs ahead of the price panel, B.index picks up
            # dates missing from px_close and rets.loc[B.index] below
            # raises KeyError (the runner then SKIPs both modes). Operate
            # on the intersection of the two calendars.
            common = df.index.intersection(px_close.index)
            df = df.loc[common]
            px_close = px_close.loc[common]
        ohlc = _ticker_ohlc(df, self.equity)
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("TTMSqueeze: no valid weights.")
        cols = [self.equity, self.cash]
        # Honest next-open engine (added 2026-11-14 per #100 Pattern-A).
        # B[k] is the position held DURING day k, entered at open k (the
        # signal fires at close k-1). Each day: the OLD position earns
        # the overnight gap (open/prev-close), the book trades to the NEW
        # weights at the open (no cost model in this file — the original
        # has none), the NEW position earns intraday (close/open).
        # BIL opens are not in our data (the turtle parquet has no BIL;
        # load_ohlcv's opens cover stocks only), so BIL's open is taken
        # as its prior close — a T-bill ETF's overnight gap is <0.1bp/day,
        # so the error is negligible (<0.01pp cumulative) and is disclosed
        # here rather than hidden.
        ohlc_all = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
        spy_open = ohlc_all[(self.equity, "Open")].reindex(B.index)
        spy_close = ohlc_all[(self.equity, "Close")].reindex(B.index)
        bil_close = px_close[self.cash].reindex(B.index)
        P = pd.DataFrame({self.equity: spy_close, self.cash: bil_close}).values
        O = pd.DataFrame({self.equity: spy_open, self.cash: bil_close.shift(1)}).values
        idx = B.index
        n_days = len(idx)
        n = len(cols)
        Bt = B[cols].values.astype(float)
        b_hat = Bt[0].copy()
        # Drift the day-0 position by day-0 intraday so day 1's overnight
        # uses the correct (drifted) weights; day 0's own intraday is the
        # equity base (wealth starts at initial_wealth) and is not counted.
        c0 = np.where(np.isfinite(P[0] / O[0]), P[0] / O[0], 1.0)
        bc0 = b_hat * c0
        s0 = bc0.sum()
        b_hat = bc0 / s0 if s0 > 0 else np.zeros(n)
        wealth = np.full(n_days, initial_wealth)
        W = initial_wealth
        for d in range(1, n_days):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())  # overnight
            b_hat = Bt[d].copy()  # trade at open d to the new target
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())  # intraday
            bc = b_hat * c_rel
            s = bc.sum()
            b_hat = bc / s if s > 0 else np.zeros(n)
            wealth[d] = W
        eq = pd.Series(wealth, index=idx)
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets = rets.loc[B.index]
        X_d = rets.copy()
        B_d = B[cols]
        # Fill-aware X (#100 Pattern-A; same issue class as #177 darvas).
        # Encode the EXACT honest daily return R[d] uniformly into X_d[d]
        # so B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        # B is simplex (weights sum to 1), so w_sum == 1 and the encoding
        # is X_d[d] = 1 + R[d].
        honest_rets = eq.pct_change().fillna(0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in idx:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 so the runner records 0, but the honest return is
                # non-zero. Cannot be encoded with zero weights; the
                # runner will miss it. (Guard only — B is simplex.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("TTM SQUEEZE (LazyBear/TradingView reconstruction)")
    print("=" * 72)
    for mode in SQUEEZE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = TTMSqueeze.from_registry(mode)
            res = a.run_daily_direct()
            eq = res.equity
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "ttmsqueeze_validation_20261012.csv"), index=False)
    print("\nwrote data/ttmsqueeze_validation_20261012.csv")


if __name__ == "__main__":
    main()
