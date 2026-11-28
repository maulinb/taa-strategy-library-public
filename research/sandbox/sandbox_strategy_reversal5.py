#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REVERSAL5 — weekly trend-filtered losers
(Cenk Ufuk Yildiran, 28 October 2026 note; SSRN 7636019).

S&P 500 POINT-IN-TIME ADAPTATION of the published trade ledger.
The note's universe is a frozen 399-name mid-cap reconstruction, not
point-in-time S&P 400 membership, and that list is not in the article
body. This repo has no S&P 400 point-in-time file. The screen, the
ranking, the next-open fill, the ATR stop, the 7.5% trail, the
five-session clock, and the $5,000 / two-name / $125-risk ledger are
the published ones. The universe is not.

SOURCE:
  - Note: Cenk Ufuk Yildiran, "Reversal5: Reconstructing Weekly
    Short-Horizon Reversal in Python", 28 October 2026,
    https://cenk-yildiran.com/writing/post-5/ (read 2026-11-08).
    Working paper: "From Breakouts and Momentum to Short-Term
    Reversal", SSRN 7636019 (verified 2026-11-09; abstract +
    Delivery.cfm resolve). The note is HTML. The SSRN PDF is not yet
    downloaded — SSRN returns 403 to direct download, needs a browser
    download. Citation and URL are above.
  - Duplicate check (§4.1 step 6): strategy_streversal.py is Jegadeesh
    (1990) and Lehmann (1990): a weekly or monthly decile long-short
    of point-in-time S&P 500 names, dollar-neutral, next open, 2bp.
    The shared ingredient is a 5-day loser sort on that universe.
    Reversal5 is a different engine: a rising-SMA filter, an ATR stop
    clipped to 4-8 percent, a two-name cash ledger, whole shares, a
    $125 risk budget, and a five-session clock. Those are not
    parameter variants of the decile book. Not folded into
    strategy_streversal.py. The S&P 500 run failed the author's
    mid-cap ledger, which is a validation failure, not a duplicate.
  - Replication status: LABELED UNIVERSE ADAPTATION. Not the frozen
    399-name book and not a point-in-time mid-cap test.
  - What was implemented, from the note's section 3:
      signal date = last session of each ISO week on the MDY calendar;
      r5 = close/close.shift(5)-1; score = r5 - MDY r5 (this does not
      change the cross-sectional order versus r5, and the note says so);
      eligible if close>=10, 20-day dollar ADV>=5e6, close>SMA200,
      SMA200 is higher than 20 sessions ago, r5<0, ATR14/close<=0.10;
      ATR14 is the simple mean of true range, not Wilder;
      bottom decile K=max(1, ceil(0.1*N)), ties by r5 then symbol;
      enter next session at open*(1+5bp);
      stop percent = clip(1.5*ATR/close, 4%, 8%);
      initial stop = entry*(1-stop percent);
      at most two positions, two new orders a session, $2,500 a name,
      $125 of planned risk, whole shares, $1 commission a side;
      5% trail arms after a +7.5% high versus the executed entry and
      never moves down; a stop raised today is not applied to today's
      low; gap through the stop exits at the open;
      time exit at the close of the fifth session, counting the entry
      session; sale slippage 5bp.
  - Deviations: (D1) Universe is point-in-time S&P 500 members on the
    signal date, not the author's 399 mid-caps and not the S&P 400.
    Large-cap prices change the whole-share counts under a $5,000
    account. (D2) Prices are split/dividend-adjusted Yahoo OHLCV
    (auto_adjust=True). The note used auto_adjust=False and says
    Yahoo close may already be split-adjusted. (D3) Names Yahoo could
    not supply are absent unless FMP returned a bar. FMP rows without
    high, low, and volume cannot pass ATR or ADV and are skipped.
    (D4) The note's development / confirmation split is not re-used
    to pick the 7.5% trigger. 7.5% is the published final rule and
    is the only trigger here. (D5) Membership is the repo PIT file.
    A name that leaves the index after entry is kept until the stop
    or the time exit.
  - Published full-calendar final +7.5% book, author's frozen list,
    13 Sep 2021 to 10 Sep 2026, signals from 29 Jul 2022:
      368 trades, +70.5363% total, CAGR 11.2874%, max DD -18.1064%,
      profit factor 1.2543, ending equity $8,526.81 on $5,000.
    Common window vs raw MDY: strategy +6.2405%, MDY +15.6469%.
    2025 year-reset: -11.3003%. These numbers are the author's
    mid-cap ledger. This adaptation is not expected to match them.
    The note also says the confirmation window was inspected before
    the 7.5% trigger was chosen.

ALGORITHM INTUITION:
  Buy a stock that has been weak for a week, but only if it is still
  in a rising longer trend, liquid, and not already whipping around.
  Hold at most two of the worst names, with a tight stop and a
  five-day deadline. The economic idea is short-horizon reversal
  inside an uptrend. The note is a reconstruction of one specific
  ledger, not a claim that the rule still beats the mid-cap index.

WHEN IT WORKS:
  On the author's frozen list, the full window compounded to about
  11.3% a year with an 18% drawdown, led by 2023 and 2024. That is
  their universe and their price snapshot.

WHEN IT DOESN'T:
  Their 2025 year-reset lost 11.3%. Over the common window the book
  lagged raw MDY by about 9 points. A large-cap adaptation will not
  reproduce either figure: the names, the prices, and the share
  counts differ. Daily bars cannot order the high and the low inside
  the day; the note says this too. Stops fill at the stop price when
  the low trades through and the open does not, which is an
  assumption, not a tape.

PAPER-UNIQUE ITEMS:
  - Screen, decile, next-open, ATR stop, 7.5/5 trail, five-session
    exit, $5,000 ledger: as published.
  - Universe: S&P 500 PIT adaptation. Not mid-cap. Not the frozen 399.
  - Benchmark in the score: MDY. It does not change ranks.
  - No market-level SMA50/SMA200 gate. The note explicitly omits one.
  - Trigger: +7.5% only.

DRAWDOWN ANATOMY:
  Observed on the S&P 500 PIT ledger, $5,000 start, 1996-01-03 to
  2026-11-06, 1,547 signal weeks, 1,983 exits:
  The account ends at $9.61. CAGR -18.38%, vol 25.05%, Sharpe -0.684,
  max drawdown -99.88%. That drawdown is the account itself, not one
  crash inside a surviving book. The 2022-07-29 to 2026-09-10 window
  (the author's signal era) is worse: CAGR -44.09%, Sharpe -2.766,
  max drawdown -90.63%.
  Published frozen mid-cap ledger: CAGR 11.2874%, max DD -18.1064%,
  368 trades, no Sharpe. Verdict: MISMATCH. Same ledger rules, wrong
  universe, and the large-cap version does not survive. 415 PIT names
  had no Yahoo history. FMP returned HTTP 429 and filled none.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_reversal5.py
  - Spec: docs/specs/strategy_reversal5.md
  - Source capture: docs/literature/yildiran_2026_reversal5/source.md

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.dirname(__file__))

from litscan_common import (  # noqa: E402
    algo_result_from_weights,
    fmp_report,
    fmt_perf,
    load_etf,
    load_sp500_ohlcv,
    perf,
    runner_simple_returns,
    wide_field,
)

from algo import Algo  # noqa: E402
from data.investable_universe import members_on  # noqa: E402

REVERSAL5_MODE_REGISTRY = {
    "sp500_pit_ledger": {
        "tickers": {"benchmark": "MDY", "universe": "SP500_PIT"},
        "params": {"capital": 5000.0},
        "description": "Published ledger on a point-in-time S&P 500 universe. Not the mid-cap 399.",
    },
}

DATA_SOURCES = {
    "yahoo": [REVERSAL5_MODE_REGISTRY["sp500_pit_ledger"]["tickers"]["benchmark"]],
    "fmp": [],
    "fred": [],
    "parquet": ["litscan_sp500_ohlcv.parquet"],
    "csv": ["data/membership/sp500.csv", "data/litscan_20261108_prices.csv"],
}


def _iso_last(index: pd.DatetimeIndex) -> list[pd.Timestamp]:
    iso = index.isocalendar()
    key = list(zip(iso["year"].astype(int), iso["week"].astype(int), strict=True))
    last: dict[tuple[int, int], pd.Timestamp] = {}
    for dt, k in zip(index, key, strict=True):
        last[k] = pd.Timestamp(dt)
    return [last[k] for k in sorted(last)]


def _prepare(panel: pd.DataFrame, mdy: pd.Series):
    dates = mdy.dropna().index
    dates = dates[(dates >= panel["date"].min()) & (dates <= panel["date"].max())]

    def on_cal(field: str) -> pd.DataFrame:
        w = wide_field(panel, field) if field in panel.columns else None
        if w is None:
            raise RuntimeError(f"OHLCV panel has no {field} column; ATR and ADV cannot be computed.")
        return w.reindex(dates)

    close = on_cal("close")
    high = on_cal("high")
    low = on_cal("low")
    opn = on_cal("open")
    vol = on_cal("volume")
    prev = close.shift(1)
    tr = np.maximum(high - low, np.maximum((high - prev).abs(), (low - prev).abs()))
    atr = tr.rolling(14).mean()
    sma = close.rolling(200).mean()
    slope = sma - sma.shift(20)
    ret5 = close / close.shift(5) - 1.0
    adv = (close * vol).rolling(20).mean()
    mdy_aligned = mdy.reindex(dates)
    mdy_r = mdy_aligned / mdy_aligned.shift(5) - 1.0
    return dates, close, high, low, opn, atr, sma, slope, ret5, adv, mdy_r


def _signals(dates, close, atr, sma, slope, ret5, adv, mdy_r) -> dict[pd.Timestamp, list[tuple]]:
    """Map execution date -> ranked (ticker, stop_pct) bottom decile."""
    idx = pd.DatetimeIndex(dates)
    loc = {dt: i for i, dt in enumerate(idx)}
    out: dict[pd.Timestamp, list[tuple]] = {}
    for sig in _iso_last(idx):
        i = loc[pd.Timestamp(sig)]
        if i + 1 >= len(idx):
            continue
        members = set(members_on("sp500", pd.Timestamp(sig).date().isoformat()))
        c = close.iloc[i]
        a = atr.iloc[i]
        s = sma.iloc[i]
        sl = slope.iloc[i]
        r = ret5.iloc[i]
        d = adv.iloc[i]
        bench = mdy_r.iloc[i]
        if not np.isfinite(bench):
            continue
        rows = []
        for t in c.index:
            if t not in members:
                continue
            ct, at, st, slt, rt, dt = c[t], a[t], s[t], sl[t], r[t], d[t]
            if not all(np.isfinite(v) for v in (ct, at, st, slt, rt, dt)):
                continue
            if ct < 10 or dt < 5_000_000 or ct <= st or slt <= 0 or rt >= 0 or (at / ct) > 0.10:
                continue
            rows.append((rt - bench, rt, t, at / ct))
        if not rows:
            continue
        rows.sort(key=lambda z: (z[0], z[1], z[2]))
        k = max(1, math.ceil(0.10 * len(rows)))
        ranked = []
        for _, _, t, atr_pct in rows[:k]:
            stop_pct = min(0.08, max(0.04, 1.5 * atr_pct))
            ranked.append((t, stop_pct))
        out[idx[i + 1]] = ranked
    return out


def compute_equity(panel: pd.DataFrame, mdy: pd.Series, capital: float = 5000.0) -> pd.Series:
    dates, close, high, low, opn, atr, sma, slope, ret5, adv, mdy_r = _prepare(panel, mdy)
    signals = _signals(dates, close, atr, sma, slope, ret5, adv, mdy_r)
    idx = pd.DatetimeIndex(dates)
    cash = float(capital)
    positions: list[dict] = []
    equity = []
    weight_rows: list[dict] = []
    n_exits = 0
    last_close: dict[str, float] = {}
    for i, dt in enumerate(idx):
        # 1. Gap-through exits at the open, using the stop carried in.
        kept = []
        for p in positions:
            op = opn.at[dt, p["ticker"]]
            if np.isfinite(op) and op <= p["stop"]:
                fill = op * (1.0 - 0.0005)
                cash += p["shares"] * fill - 1.0
                n_exits += 1
            else:
                kept.append(p)
        positions = kept
        # 2. Entries at the open.
        if dt in signals and len(positions) < 2:
            held = {p["ticker"] for p in positions}
            orders = 0
            for ticker, stop_pct in signals[dt]:
                if len(positions) >= 2 or orders >= 2:
                    break
                if ticker in held:
                    continue
                op = opn.at[dt, ticker]
                if not np.isfinite(op) or op <= 0:
                    continue
                entry = op * (1.0 + 0.0005)
                q = min(
                    math.floor(125.0 / (entry * stop_pct)),
                    math.floor(2500.0 / entry),
                    math.floor((cash - 1.0) / entry),
                )
                if q < 1:
                    continue
                cash -= q * entry + 1.0
                positions.append(
                    {
                        "ticker": ticker,
                        "shares": q,
                        "entry": entry,
                        "stop": entry * (1.0 - stop_pct),
                        "sessions": 1,
                        "peak": entry,
                        "armed": False,
                        "born": i,
                    }
                )
                held.add(ticker)
                orders += 1
        # 3. Intraday stop using the stop in force at the open (not today's trail).
        kept = []
        for p in positions:
            if p["born"] == i and opn.at[dt, p["ticker"]] <= p["stop"]:
                # Already removed as a gap; defensive.
                continue
            lo = low.at[dt, p["ticker"]]
            if np.isfinite(lo) and lo <= p["stop"] and not (p["born"] == i and opn.at[dt, p["ticker"]] <= p["stop"]):
                # Open was above the stop (gap case already exited). Fill at the stop.
                fill = p["stop"] * (1.0 - 0.0005)
                cash += p["shares"] * fill - 1.0
                n_exits += 1
            else:
                kept.append(p)
        positions = kept
        # 4. Time exit at the close of session 5.
        kept = []
        for p in positions:
            if p["sessions"] >= 5:
                cl = close.at[dt, p["ticker"]]
                if not np.isfinite(cl):
                    kept.append(p)
                    continue
                fill = cl * (1.0 - 0.0005)
                cash += p["shares"] * fill - 1.0
                n_exits += 1
            else:
                kept.append(p)
        positions = kept
        # 5. Mark, then raise the trail for tomorrow. Not applied to today.
        mtm = cash
        for p in positions:
            cl = close.at[dt, p["ticker"]]
            hi = high.at[dt, p["ticker"]]
            # A missing print is not a sale. Carry the last close for the mark.
            if np.isfinite(cl):
                last_close[p["ticker"]] = float(cl)
                mtm += p["shares"] * cl
            elif p["ticker"] in last_close:
                mtm += p["shares"] * last_close[p["ticker"]]
            if np.isfinite(hi):
                if hi >= p["entry"] * 1.075:
                    p["armed"] = True
                if p["armed"]:
                    p["peak"] = max(p["peak"], hi)
                    p["stop"] = max(p["stop"], 0.95 * p["peak"])
            p["sessions"] += 1
        equity.append(mtm)
        row = {"CASH": (cash / mtm) if mtm else np.nan}
        for p in positions:
            mark = last_close.get(p["ticker"], np.nan)
            if mtm and np.isfinite(mark):
                row[p["ticker"]] = p["shares"] * mark / mtm
        weight_rows.append(row)
    eq = pd.Series(equity, index=idx, name="equity")
    eq.attrs["n_signals"] = len(signals)
    eq.attrs["n_exits"] = n_exits
    eq.attrs["eod_weights"] = pd.DataFrame(weight_rows, index=idx)
    return eq


def equity_to_returns(eq: pd.Series) -> pd.Series:
    r = eq.pct_change()
    # The first marked day is not a return.
    return r.iloc[1:]


class Reversal5(Algo):
    """Published Reversal5 ledger on an S&P 500 PIT universe."""

    SELF_LOADING = True

    def __init__(self, mode: str = "sp500_pit_ledger"):
        super().__init__()
        if mode not in REVERSAL5_MODE_REGISTRY:
            raise ValueError(f"Unknown reversal5 mode: {mode}")
        self.mode = mode
        cfg = REVERSAL5_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = REVERSAL5_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = Reversal5(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        """End-of-day ledger weights. The runner's close-to-close lag is not the author's open/stop ledger.

        The ledger (next-open entries, intraday stops, commissions) stays on
        the result as ``ledger_equity``. B is the marked book at the close,
        which is the position carried into the next session.
        """
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_sp500_ohlcv.parquet")
            ensure_cache("litscan_20261108_prices.csv")
            prices_daily = load_sp500_ohlcv()
            mdy_name = self.tickers["benchmark"]
            mdy = load_etf([mdy_name])[mdy_name].dropna()
        else:
            benchmark = self.tickers["benchmark"]
            mdy = None
            if "ticker" in prices_daily.columns and (prices_daily["ticker"] == benchmark).any():
                mdy_rows = prices_daily[prices_daily["ticker"] == benchmark]
                mdy = mdy_rows.set_index("date")["close"].sort_index()
                mdy.index = pd.to_datetime(mdy.index)
            if mdy is None or not len(mdy):
                raise RuntimeError(
                    "reversal5 prices_daily must be the long OHLCV panel including "
                    f"ticker {benchmark}, or None so the registered caches load."
                )
        for col in ("open", "high", "low", "close", "volume"):
            if col not in prices_daily.columns:
                raise RuntimeError(f"reversal5 prices_daily has no '{col}'")
        eq = compute_equity(prices_daily, mdy, **self.params)
        weights = eq.attrs["eod_weights"]
        closes = wide_field(prices_daily, "close")
        rate = pd.Series(0.0, index=weights.index)
        result = algo_result_from_weights(closes, weights, initial_wealth, cash_simple=rate)
        result.mode = self.mode
        result.ledger_equity = eq
        result.n_signals = eq.attrs.get("n_signals", 0)
        result.n_exits = eq.attrs.get("n_exits", 0)
        return result

    def run(self, panel: pd.DataFrame | None = None, mdy: pd.Series | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-09) run() used to return a bare Reversal5Result object with
        .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The ledger (next-open entries,
        intraday stops, commissions) stays on the AlgoResult as
        .ledger_equity; the runner's close-to-close rebuild comes from B/X.

        The OHLCV rule needs the long panel. A wide price panel (what the
        runner passes for a SELF_LOADING strategy) cannot drive it, so the
        registered caches load instead — the SELF_LOADING contract. A
        separately passed MDY series is merged in as MDY rows when the
        long panel has none.
        """
        if panel is None:
            panel = load_sp500_ohlcv()
        if "ticker" not in panel.columns:
            # Wide price panel, not the long OHLCV book: self-load.
            return self.run_daily_direct(None)
        if mdy is None:
            mdy_name = self.tickers["benchmark"]
            mdy = load_etf([mdy_name])[mdy_name].dropna()
        for col in ("open", "high", "low", "close", "volume"):
            if col not in panel.columns:
                raise RuntimeError(
                    f"Reversal5 adaptation refuses to run: OHLCV panel has no '{col}'. "
                    "ATR, dollar volume, and next-open fills are part of the published rule. "
                    "A close-only panel would be a different strategy."
                )
        if mdy is not None and not (panel["ticker"] == "MDY").any():
            rows = pd.DataFrame(
                {
                    "date": pd.to_datetime(mdy.index),
                    "ticker": "MDY",
                    "open": mdy.to_numpy(dtype=float),
                    "high": mdy.to_numpy(dtype=float),
                    "low": mdy.to_numpy(dtype=float),
                    "close": mdy.to_numpy(dtype=float),
                    "volume": 1.0,
                }
            )
            panel = pd.concat([panel, rows], ignore_index=True)
        return self.run_daily_direct(panel)


def main():
    print("=" * 78)
    print("REVERSAL5 — S&P 500 PIT adaptation of Yildiran 2026 (not the 399-name mid-cap book)")
    print("Published frozen-list ledger: CAGR 11.2874%, MaxDD -18.1064%, 368 trades, PF 1.2543.")
    print("No Sharpe in the note. This universe cannot match that ledger.")
    print("=" * 78)
    panel = load_sp500_ohlcv()
    print("panel columns", list(panel.columns), "rows", len(panel), "tickers", panel["ticker"].nunique())
    res = Reversal5.from_registry("sp500_pit_ledger").run()
    ledger_rets = equity_to_returns(res.ledger_equity).replace([np.inf, -np.inf], np.nan).dropna()
    runner_rets = runner_simple_returns(res).dropna()
    runner_stats = perf(runner_rets) if len(runner_rets) > 5 else {}
    print(f"signals={res.n_signals} exits={res.n_exits}  ledger {fmt_perf(perf(ledger_rets))}")
    if runner_stats:
        print(f"  runner close-to-close of EOD weights: {fmt_perf(runner_stats)}")
    end_eq = float(res.ledger_equity.dropna().iloc[-1]) if len(res.ledger_equity) else float("nan")
    print(f"ending equity on $5,000 start: {end_eq:.2f}")
    window = ledger_rets.loc["2022-07-29":"2026-09-10"]
    if len(window) > 5:
        print(f"author signal-era window: {fmt_perf(perf(window))}")
    print("FMP filled:", fmp_report() or "none")
    print("S&P builder: python3 data/pull_litscan_sp500.py")


if __name__ == "__main__":
    main()
