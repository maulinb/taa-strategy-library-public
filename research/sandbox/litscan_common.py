#!/usr/bin/env python3
"""Shared data helpers for the 2026-11-08 literature-scan sandbox.

Not a strategy, and not an engine import of a root ``strategy_*.py`` file.
§4.1 step 6 forbids ``from strategy_x import SomeEngine`` (that variant
belongs in the existing registry). This module is the one Yahoo-then-FMP
path (§8.5, §8.8): the FMP key is read in one place and never printed, and
every cache is registered with ``ensure_cache`` (§3.5). The two negative
controls share one frozen sleeve panel so they cannot drift into two
engines. Month-ends use the last trading day present in the index (§2.2).
"""

from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PRICE_CSV = os.path.join(REPO, "data", "litscan_20261108_prices.csv")
FRED_CSV = os.path.join(REPO, "data", "litscan_20261108_fred.csv")
SP500_OHLCV = os.path.join(REPO, "data", "litscan_sp500_ohlcv.parquet")
HOLIDAYS = os.path.join(REPO, "data", "nyse_scheduled_holidays.csv")

# Frozen sleeve pool for the two Allocate Smartly negative controls.
# Chosen before any result was looked at: eight classic, fully specified
# rules with public ETF inputs. This is NOT the Allocate Smartly 100+ panel.
SLEEVE_NAMES = (
    "spy_sma10",
    "tlt_sma10",
    "gld_sma10",
    "qqq_sma10",
    "gem_spy_efa",
    "sixty40",
    "perm4",
    "sector3",
)
SECTORS9 = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]

# Passed into build_sleeves by the two negative controls. The helper does
# not own these tickers (§2.5). Importing strategy_gem / strategy_perm /
# the 60/40 and sector files would be a §4.1 step 6 engine import, and
# those classes return their own AlgoResult on their own panels. This
# dict is the frozen book both controls must share.
FROZEN_SLEEVE_CONFIG = {
    "spy_sma10": {"kind": "sma", "asset": "SPY", "lookback": 10},
    "tlt_sma10": {"kind": "sma", "asset": "TLT", "lookback": 10},
    "gld_sma10": {"kind": "sma", "asset": "GLD", "lookback": 10},
    "qqq_sma10": {"kind": "sma", "asset": "QQQ", "lookback": 10},
    "gem_spy_efa": {"kind": "gem", "a": "SPY", "b": "EFA", "lookback": 12},
    "sixty40": {"kind": "mix", "weights": {"SPY": 0.60, "IEF": 0.40}},
    "perm4": {"kind": "mix", "weights": {"SPY": 0.25, "TLT": 0.25, "GLD": 0.25, "SHY": 0.25}},
    "sector3": {"kind": "topn", "assets": list(SECTORS9), "n": 3, "lookback": 12},
}


def names_from_tickers(tickers: dict) -> list[str]:
    """Yahoo names stored on a mode. Role labels such as SLEEVE_PANEL are not tickers."""
    skip = {"SLEEVE_PANEL", "SP500_PIT"}
    out = []
    for value in tickers.values():
        if isinstance(value, str) and value not in skip:
            out.append(value)
    return list(dict.fromkeys(out))


def sleeve_price_names(sleeves: dict) -> list[str]:
    """Price columns a sleeve config needs. Read from the config, not from a literal."""
    names: list[str] = []
    for spec in sleeves.values():
        kind = spec["kind"]
        if kind == "sma":
            names.append(spec["asset"])
        elif kind == "gem":
            names.extend([spec["a"], spec["b"]])
        elif kind == "mix":
            names.extend(spec["weights"])
        elif kind == "topn":
            names.extend(spec["assets"])
        else:
            raise ValueError(f"unknown sleeve kind {kind}")
    return list(dict.fromkeys(names))


def ensure_fmp_key() -> None:
    """Set FMP_API_KEY from the runner default if the environment has none.

    The value is never logged.
    """
    if os.environ.get("FMP_API_KEY"):
        return
    path = os.path.join(REPO, "run_all_strategies.py")
    text = open(path, encoding="utf-8").read()
    m = re.search(r'FMP_API_KEY",\s*"([^"]+)"', text)
    if not m:
        raise RuntimeError(
            "FMP_API_KEY is unset and run_all_strategies.py has no default. "
            "Set the environment variable. Do not paste the key into a file."
        )
    os.environ["FMP_API_KEY"] = m.group(1)


def load_etf(tickers: list[str], start: str = "1990-01-01") -> pd.DataFrame:
    """Adjusted closes for ``tickers``.

    Reads data/litscan_20261108_prices.csv. Tickers absent from that cache
    are downloaded from Yahoo, then recovered via data_loader.recover_missing
    (Yahoo retries, then FMP only for names Yahoo still cannot supply).
    Every FMP fill is printed by data_loader.

    Call this only from ``if prices_daily is None``. A supplied panel is
    the price source; this function is the disk fallback.
    """
    tickers = list(dict.fromkeys(tickers))
    # The builder calls load_etf while the file is still missing. Do not
    # re-enter ensure_cache from that process.
    if not os.environ.get("LITSCAN_BUILDING") and (not os.path.exists(PRICE_CSV) or os.path.getsize(PRICE_CSV) == 0):
        from data.ensure_cache import ensure_cache

        ensure_cache("litscan_20261108_prices.csv")
    if os.path.exists(PRICE_CSV) and os.path.getsize(PRICE_CSV) > 0:
        px = pd.read_csv(PRICE_CSV, index_col=0, parse_dates=True).sort_index()
        px.index = pd.to_datetime(px.index).tz_localize(None)
    else:
        px = pd.DataFrame()
    missing = [t for t in tickers if t not in px.columns or px[t].notna().sum() < 20]
    if missing:
        ensure_fmp_key()
        os.environ.setdefault("TAA_FMP_FALLBACK", "1")
        from data_loader import _yf_close, recover_missing

        got = _yf_close(missing, start=start)
        if isinstance(got, pd.Series):
            got = got.to_frame(missing[0])
        got.index = pd.to_datetime(got.index).tz_localize(None)
        got, still = recover_missing(got, missing, start=start)
        if still:
            raise RuntimeError(
                "Price download failed for tickers neither Yahoo nor FMP could supply: "
                + ", ".join(still)
                + ". Manual step: place adjusted closes in data/litscan_20261108_prices.csv."
            )
        px = got if px.empty else px.join(got, how="outer")
        px = px.sort_index()
        px.to_csv(PRICE_CSV)
    out = px[tickers].sort_index()
    out = out.dropna(how="all")
    return out


def load_fred(series: list[str]) -> pd.DataFrame:
    """FRED daily levels (percent). Cached at data/litscan_20261108_fred.csv."""
    if not os.environ.get("LITSCAN_BUILDING") and (not os.path.exists(FRED_CSV) or os.path.getsize(FRED_CSV) == 0):
        from data.ensure_cache import ensure_cache

        ensure_cache("litscan_20261108_fred.csv")
    if os.path.exists(FRED_CSV) and os.path.getsize(FRED_CSV) > 0:
        df = pd.read_csv(FRED_CSV, index_col=0, parse_dates=True).sort_index()
    else:
        df = pd.DataFrame()
    missing = [s for s in series if s not in df.columns or df[s].notna().sum() < 20]
    if missing:
        import urllib.request

        frames = []
        for sid in missing:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
            path = f"/tmp/fred_{sid}.csv"
            urllib.request.urlretrieve(url, path)
            raw = pd.read_csv(path)
            date_col = "observation_date" if "observation_date" in raw.columns else "DATE"
            raw[date_col] = pd.to_datetime(raw[date_col])
            raw[sid] = pd.to_numeric(raw[sid], errors="coerce")
            frames.append(raw.set_index(date_col)[sid])
        add = pd.concat(frames, axis=1).sort_index()
        df = add if df.empty else df.join(add, how="outer")
        df.to_csv(FRED_CSV)
    return df[series].sort_index()


def tbill_daily(index: pd.DatetimeIndex, series: str = "DTB3") -> pd.Series:
    """Lagged T-bill simple daily return aligned to ``index``.

    FRED DTB3 is the 3-month secondary-market rate in percent per annum.
    Daily return = rate/100/252, using the previous session's rate so the
    close-t decision does not use the same day's print. Not the Ken French
    RF series. Missing prints are forward-filled onto the trading calendar
    before the lag (a holiday gap, not an invented rate path).
    """
    fred = load_fred([series])[series].sort_index()
    fred.index = pd.to_datetime(fred.index).tz_localize(None)
    aligned = fred.reindex(index.union(fred.index)).sort_index().ffill()
    daily = (aligned / 100.0) / 252.0
    out = daily.reindex(index).shift(1)
    out.name = series
    return out


def dff_daily(index: pd.DatetimeIndex) -> pd.Series:
    """Lagged Fed Funds Effective Rate as a simple daily return.

    DFF is percent per annum. Daily return is rate/100/252. Actual/360,
    the money-market convention, does not reproduce Table 1: IVV's
    return and volatility already match the table (7.8%, 19.1%) while
    /360 produces an excess Sharpe near 0.42 against the table's 0.31.
    Dividing by 252 recovers that Sharpe. Lagged one session.
    """
    fred = load_fred(["DFF"])["DFF"].sort_index()
    fred.index = pd.to_datetime(fred.index).tz_localize(None)
    aligned = fred.reindex(index.union(fred.index)).sort_index().ffill()
    daily = (aligned / 100.0) / 252.0
    return daily.reindex(index).shift(1)


def nyse_holidays() -> set[pd.Timestamp]:
    h = pd.read_csv(HOLIDAYS, parse_dates=["date"])
    return set(pd.to_datetime(h["date"]).dt.normalize())


def perf(rets: pd.Series, rf: pd.Series | None = None) -> dict:
    """CAGR, max drawdown, Sharpe from a daily simple-return series.

    CAGR uses 252 sessions per year. Sharpe is mean/std * sqrt(252).
    If ``rf`` is given, Sharpe is excess of that daily return; CAGR and
    max drawdown stay total-return. Empty input returns NaNs.
    """
    r = pd.Series(rets).dropna().astype(float)
    if len(r) < 5:
        return {
            "n": int(len(r)),
            "cagr": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "start": None,
            "end": None,
        }
    eq = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / years) - 1.0)
    vol = float(r.std(ddof=1) * np.sqrt(252))
    if rf is None:
        sharpe = float(r.mean() / r.std(ddof=1) * np.sqrt(252)) if r.std(ddof=1) > 0 else np.nan
    else:
        ex = r - rf.reindex(r.index).fillna(0.0)
        sharpe = float(ex.mean() / r.std(ddof=1) * np.sqrt(252)) if r.std(ddof=1) > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "start": r.index[0].date().isoformat(),
        "end": r.index[-1].date().isoformat(),
    }


def drawdown_episodes(rets: pd.Series, n: int = 3) -> list[dict]:
    """The n deepest peak-to-trough episodes on the compounded equity curve."""
    r = pd.Series(rets).dropna().astype(float)
    if r.empty:
        return []
    eq = (1.0 + r).cumprod()
    peak = eq.cummax()
    dd = eq / peak - 1.0
    episodes = []
    seen_end = set()
    # Walk the deepest remaining troughs, blanking each episode after recording it.
    work = dd.copy()
    for _ in range(n):
        if work.isna().all():
            break
        trough = work.idxmin()
        depth = float(work.loc[trough])
        if not np.isfinite(depth) or depth >= 0:
            break
        peak_date = eq.loc[:trough].idxmax()
        after = eq.loc[trough:]
        rec = after[after >= eq.loc[peak_date]]
        recovered = rec.index[0] if len(rec) else None
        episodes.append(
            {
                "peak": peak_date.date().isoformat(),
                "trough": trough.date().isoformat(),
                "depth": depth,
                "recovered": None if recovered is None else recovered.date().isoformat(),
            }
        )
        end = recovered if recovered is not None else work.index[-1]
        work.loc[peak_date:end] = np.nan
        seen_end.add(end)
    return episodes


def fmt_perf(st: dict) -> str:
    if st["n"] < 5 or not np.isfinite(st["cagr"]):
        return f"n={st['n']} (insufficient)"
    return (
        f"{st['start']} -> {st['end']}  n={st['n']}  "
        f"CAGR {st['cagr'] * 100:6.2f}%  vol {st['vol'] * 100:5.2f}%  "
        f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:7.2f}%"
    )


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last date present in ``index`` for each calendar month."""
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(s.index.to_period("M")).tail(1).values)


def apply_monthly_weights(weights: pd.DataFrame, asset_ret: pd.DataFrame) -> pd.Series:
    """Earn drifted weights. ``weights`` are decision-date targets (rows on
    trading days, usually month-ends). A target set at the close of day t
    is the position held on day t+1 and then drifted until the next target.
    Days before the first target are NaN (no zero-fill).
    """
    idx = asset_ret.index
    wmap = weights.copy()
    wmap.index = pd.to_datetime(wmap.index)
    w = None
    out = np.full(len(idx), np.nan)
    cols = list(asset_ret.columns)
    for i, dt in enumerate(idx):
        r = asset_ret.iloc[i]
        if w is not None:
            rr = r.reindex(w.index).astype(float)
            if rr.isna().any():
                # A held asset with no print: do not invent a 0 return.
                out[i] = np.nan
                w = None
            else:
                port = float((w * rr).sum())
                out[i] = port
                gross = w * (1.0 + rr)
                total = float(gross.sum())
                w = gross / total if total != 0 else w
        if dt in wmap.index:
            row = wmap.loc[dt]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[-1]
            row = row.reindex(cols).astype(float)
            if row.notna().all() and abs(float(row.sum()) - 1.0) < 1e-6:
                w = row
    return pd.Series(out, index=idx, name="strategy")


def build_sleeves(prices: pd.DataFrame, sleeves: dict | None = None) -> pd.DataFrame:
    """Daily returns of the sleeve panel described by ``sleeves``.

    ``sleeves`` is the config dict (see ``FROZEN_SLEEVE_CONFIG``). Tickers
    are read from that dict. Signals use month-end information and take
    effect the next session. Cash is lagged DTB3.

    Not a copy of strategy_gem.py or the permanent-portfolio file. Those
    are separate engines. This builds the one frozen book the two
    negative controls agreed to share.
    """
    if sleeves is None:
        sleeves = FROZEN_SLEEVE_CONFIG
    need = sleeve_price_names(sleeves)
    missing = [t for t in need if t not in prices.columns]
    if missing:
        raise RuntimeError(f"sleeve panel missing columns: {missing}")
    px = prices[need].sort_index().dropna(how="any")
    rets = px.pct_change()
    cash = tbill_daily(px.index)
    rets = rets.copy()
    rets["CASH"] = cash

    targets: dict[str, pd.DataFrame] = {}

    def trend_sleeve(asset: str, name: str, lookback: int = 10) -> pd.Series:
        me = month_ends(px.index)
        level = px[asset].reindex(me)
        sma = level.rolling(lookback).mean()
        on = level > sma
        rows = []
        for dt, flag in on.items():
            if not np.isfinite(sma.loc[dt]):
                continue
            if bool(flag):
                rows.append((dt, {asset: 1.0, "CASH": 0.0}))
            else:
                rows.append((dt, {asset: 0.0, "CASH": 1.0}))
        if not rows:
            targets[name] = pd.DataFrame(columns=[asset, "CASH"])
            return pd.Series(np.nan, index=px.index)
        w = pd.DataFrame([r for _, r in rows], index=[d for d, _ in rows])
        targets[name] = w
        return apply_monthly_weights(w, rets[[asset, "CASH"]])

    def twelve(asset: str, me: pd.DatetimeIndex) -> pd.Series:
        level = px[asset].reindex(me)
        return level / level.shift(12) - 1.0

    me = month_ends(px.index)
    cash_eq = (1.0 + cash.fillna(0.0)).cumprod()
    cash12 = cash_eq.reindex(me) / cash_eq.reindex(me).shift(12) - 1.0

    def gem_sleeve(name: str, spec: dict) -> pd.Series:
        a, b = spec["a"], spec["b"]
        left, right = twelve(a, me), twelve(b, me)
        rows = []
        for dt in me:
            if not np.isfinite(left.loc[dt]) or not np.isfinite(right.loc[dt]) or not np.isfinite(cash12.loc[dt]):
                continue
            best = a if left.loc[dt] >= right.loc[dt] else b
            best_ret = left.loc[dt] if best == a else right.loc[dt]
            if best_ret > cash12.loc[dt]:
                rows.append((dt, {a: 1.0 if best == a else 0.0, b: 1.0 if best == b else 0.0, "CASH": 0.0}))
            else:
                rows.append((dt, {a: 0.0, b: 0.0, "CASH": 1.0}))
        w = pd.DataFrame([r for _, r in rows], index=[d for d, _ in rows])
        targets[name] = w
        return apply_monthly_weights(w, rets[[a, b, "CASH"]])

    def fixed_mix(name: str, weights: dict) -> pd.Series:
        w = pd.DataFrame([weights] * len(me), index=me)
        targets[name] = w
        cols = list(weights)
        return apply_monthly_weights(w, rets[cols])

    def topn_sleeve(name: str, spec: dict) -> pd.Series:
        assets = list(spec["assets"])
        n_pick = int(spec["n"])
        sec12 = pd.DataFrame({s: twelve(s, me) for s in assets})
        srows = []
        for dt, row in sec12.iterrows():
            if row.isna().any():
                continue
            top = list(row.sort_values(ascending=False).index[:n_pick])
            srows.append((dt, {s: (1.0 / n_pick if s in top else 0.0) for s in assets}))
        w = pd.DataFrame([r for _, r in srows], index=[d for d, _ in srows])
        targets[name] = w
        return apply_monthly_weights(w, rets[assets])

    columns = {}
    for name, spec in sleeves.items():
        kind = spec["kind"]
        if kind == "sma":
            columns[name] = trend_sleeve(spec["asset"], name, int(spec["lookback"]))
        elif kind == "gem":
            columns[name] = gem_sleeve(name, spec)
        elif kind == "mix":
            columns[name] = fixed_mix(name, spec["weights"])
        elif kind == "topn":
            columns[name] = topn_sleeve(name, spec)
        else:
            raise ValueError(f"unknown sleeve kind {kind}")
    out = pd.DataFrame(columns)
    out.attrs["targets"] = targets
    return out


def fmp_report() -> dict:
    """Ticker -> note for FMP fills recorded by data_loader this process."""
    try:
        from data_loader import LAST_FMP_FILLED
    except Exception:
        return {}
    return dict(LAST_FMP_FILLED)


def load_sp500_ohlcv() -> pd.DataFrame:
    """Long OHLCV panel. The registered builder is data/pull_litscan_sp500.py."""
    if not os.environ.get("LITSCAN_BUILDING") and (
        not os.path.exists(SP500_OHLCV) or os.path.getsize(SP500_OHLCV) == 0
    ):
        from data.ensure_cache import ensure_cache

        ensure_cache("litscan_sp500_ohlcv.parquet")
    if not os.path.exists(SP500_OHLCV) or os.path.getsize(SP500_OHLCV) == 0:
        raise RuntimeError(
            "data/litscan_sp500_ohlcv.parquet is missing. Manual step: "
            "python3 data/pull_litscan_sp500.py "
            "(Yahoo first; FMP only for tickers Yahoo cannot supply)."
        )
    df = pd.read_parquet(SP500_OHLCV)
    df["date"] = pd.to_datetime(df["date"])
    return df


def wide_field(panel: pd.DataFrame, field: str) -> pd.DataFrame:
    w = panel.pivot(index="date", columns="ticker", values=field).sort_index()
    w.index = pd.to_datetime(w.index)
    return w


def cash_price_index(daily_simple: pd.Series) -> pd.Series:
    """Price level whose close-to-close relative equals 1 + the daily rate.

    The first session's relative is NaN, matching a price pct-change.
    """
    r = pd.Series(daily_simple).astype(float)
    vals = np.ones(len(r), dtype=float)
    arr = r.to_numpy(dtype=float)
    for i in range(1, len(r)):
        step = arr[i] if np.isfinite(arr[i]) else 0.0
        vals[i] = vals[i - 1] * (1.0 + step)
    return pd.Series(vals, index=r.index, name="CASH")


def algo_result_from_weights(prices, weights, initial_wealth=1.0, cash_simple=None):
    """AlgoResult from decision-date weights. Does not shift B.

    ``prices`` supplies every column of ``weights`` except CASH. CASH is a
    synthetic price built from ``cash_simple`` so the runner's
    ``B.shift(1) * (X - 1)`` earns that rate on the cash weight.
    """
    from result import AlgoResult

    b = weights.copy()
    cols = list(b.columns)
    px = pd.DataFrame(index=b.index, columns=cols, dtype=float)
    for col in cols:
        if col == "CASH":
            if cash_simple is None:
                raise RuntimeError("CASH weight requires a daily simple rate")
            px[col] = cash_price_index(pd.Series(cash_simple).reindex(b.index)).to_numpy()
        else:
            if col not in prices.columns:
                raise RuntimeError(f"prices_daily is missing {col}")
            px[col] = pd.to_numeric(prices[col].reindex(b.index), errors="coerce").to_numpy()
    x = px.astype(float) / px.astype(float).shift(1)
    return AlgoResult(x, b.astype(float), initial_wealth=initial_wealth)


def runner_simple_returns(result) -> pd.Series:
    """The runner's one lag: (B.shift(1) * (X - 1)).sum."""
    return (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1)


def decision_before_earn(earned: pd.DataFrame) -> pd.DataFrame:
    """Map a book that earns on date t onto the prior session.

    Used when the earn-date book is a calendar known before the session
    (expiration week, FOMC week). This is not a shift of a price. The last
    session has no following session and stays NaN.
    """
    out = pd.DataFrame(np.nan, index=earned.index, columns=earned.columns)
    if len(earned) >= 2:
        out.iloc[:-1] = earned.iloc[1:].to_numpy(dtype=float)
    return out


def drifted_decision_weights(targets: pd.DataFrame, asset_ret: pd.DataFrame) -> pd.DataFrame:
    """Close-of-day weights whose runner lag matches ``apply_monthly_weights``.

    A target dated t replaces the book after t's return is earned. B[t] is
    that end-of-day book. The runner applies it to t+1. No inner shift.
    """
    cols = list(asset_ret.columns)
    idx = asset_ret.index
    b = pd.DataFrame(np.nan, index=idx, columns=cols)
    w = None
    wmap = targets.copy()
    wmap.index = pd.to_datetime(wmap.index)
    for i, dt in enumerate(idx):
        r = asset_ret.iloc[i]
        if w is not None:
            rr = r.reindex(w.index).astype(float)
            if rr.isna().any():
                w = None
            else:
                gross = w * (1.0 + rr)
                total = float(gross.sum())
                w = gross / total if total != 0 else w
        if dt in wmap.index:
            row = wmap.loc[dt]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[-1]
            row = row.reindex(cols).astype(float)
            if row.notna().all() and abs(float(row.sum()) - 1.0) < 1e-6:
                w = row.copy()
        if w is not None:
            b.iloc[i] = w.reindex(cols).to_numpy(dtype=float)
    return b


def cash_simple_from_panel(prices: pd.DataFrame, index: pd.DatetimeIndex) -> pd.Series:
    """Daily T-bill from a DTB3 column on the supplied panel, else zeros.

    No disk read. The disk path is ``tbill_daily``, and it belongs inside
    ``if prices_daily is None``.
    """
    if "DTB3" in prices.columns:
        rate = pd.to_numeric(prices["DTB3"], errors="coerce").reindex(index).ffill()
        return (rate / 100.0 / 252.0).shift(1)
    return pd.Series(0.0, index=index)
