"""Test: does a Sahm Rule gate improve the Faber 200-day / 10-month timing rule?

Baseline (Faber): SPY below 200DMA (daily) or below 10-month MA (monthly) -> defensive.
Gated variant:  defensive only when below trend AND Sahm Rule triggered.

Sahm Rule (Sahm 2019; FRED SAHMREALTIME method):
    3m avg UNRATE >= 0.5pp above trailing 12m low => recession.
One-month publication lag (UNRATE for month m released in month m+1).

No lookahead: trend signals use trailing data only; trades apply next day/month.
Defensive leg: accrued 3-month T-bill return (FRED DTB3), per standing convention.
"""

import os
import numpy as np
import pandas as pd

DATA = os.path.expanduser("~/workspace/taa-repo/data")
SAHM_THRESHOLD = 0.5


def load_unrate_monthly() -> pd.Series:
    df = pd.read_csv(os.path.join(DATA, "fred_cache.csv"), index_col=0, parse_dates=True).sort_index()
    return df["UNRATE"].dropna()


def sahm_triggered_monthly(unrate: pd.Series) -> pd.Series:
    """Boolean Sahm recession state, indexed at month-START.

    The value at month-start M is the Sahm state through month M-1
    (the latest UNRATE release available as of month M, i.e. the
    one-month publication lag). NaN until 15 months of history.
    """
    u = unrate.dropna().sort_index()
    u3 = u.rolling(3, min_periods=3).mean()
    low12 = u3.rolling(12, min_periods=12).min()
    sahm = (u3 - low12).shift(1)  # through month m-1 only
    return (sahm >= SAHM_THRESHOLD).astype("boolean")


def sahm_daily(index: pd.DatetimeIndex) -> pd.Series:
    """Daily Sahm state: for date d in month M, use state through M-1."""
    trig = sahm_triggered_monthly(load_unrate_monthly())
    # month-start index -> daily forward fill; value at M = state through M-1
    daily = trig.reindex(index.union(trig.index)).sort_index().ffill()
    out = pd.Series(daily.reindex(index).to_numpy(dtype=float), index=index).fillna(0.0)
    return out > 0.5


def load_spy_daily() -> pd.DataFrame:
    return pd.read_parquet(os.path.join(DATA, "spy_ohlc_daily.parquet"))


def tbill_daily(index: pd.DatetimeIndex) -> pd.Series:
    """Daily accrued T-bill return from DTB3 (annualized % discount rate)."""
    df = pd.read_csv(os.path.join(DATA, "fred_cache.csv"), index_col=0, parse_dates=True).sort_index()
    r = df["DTB3"].reindex(index).ffill() / 100.0 / 252.0
    return r.fillna(0.0)


def metrics(rets: pd.Series, freq: int = 252):
    rets = rets.dropna()
    n = len(rets)
    cagr = (1 + rets).prod() ** (freq / n) - 1
    sharpe = rets.mean() / rets.std() * np.sqrt(freq) if rets.std() > 0 else np.nan
    eq = (1 + rets).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    return cagr, sharpe, dd


def backtest_daily():
    px = load_spy_daily()
    spy = px["close"].astype(float).asfreq("B").ffill()
    spy_ret = spy.pct_change()
    ma200 = spy.rolling(200, min_periods=200).mean()
    below = spy < ma200  # signal at close d -> position on d+1
    sahm = sahm_daily(spy.index)
    tb = tbill_daily(spy.index)

    pos_base = below.shift(1).fillna(False)  # True = defensive
    pos_gate = (below & sahm).shift(1).fillna(False)

    r_spy = spy_ret.fillna(0.0)
    r_tb = tb
    eq_base = (1 + np.where(pos_base, r_tb, r_spy)).cumprod()
    eq_gate = (1 + np.where(pos_gate, r_tb, r_spy)).cumprod()

    idx = spy.index
    rets_base = pd.Series(np.where(pos_base, r_tb, r_spy), index=idx)
    rets_gate = pd.Series(np.where(pos_gate, r_tb, r_spy), index=idx)

    # episodes: contiguous defensive runs
    def episodes(pos):
        p = pos.astype(int).to_numpy()
        chg = np.diff(np.r_[0, p, 0])
        starts = idx[np.where(chg == 1)[0]]
        ends = idx[np.where(chg == -1)[0] - 1]
        return list(zip(starts, ends))

    ep_base, ep_gate = episodes(pos_base.fillna(False)), episodes(pos_gate.fillna(False))

    # crisis windows (hit = defensive at any point during window)
    crises = {
        "Tech bust": ("2000-03-01", "2002-10-31"),
        "GFC": ("2007-10-01", "2009-03-31"),
        "COVID": ("2020-02-01", "2020-04-30"),
        "2022 bear": ("2022-01-01", "2022-10-31"),
        "2018-Q4": ("2018-10-01", "2018-12-31"),
        "2015-16": ("2015-06-01", "2016-02-29"),
    }

    def hit_rate(pos):
        out = {}
        for name, (a, b) in crises.items():
            w = pos.loc[a:b]
            out[name] = bool(w.any()) if len(w) else None
        return out

    def defensive_share(pos, a, b):
        w = pos.loc[a:b]
        return float(w.mean()) if len(w) else np.nan

    cb, sb, db = metrics(rets_base)
    cg, sg, dg = metrics(rets_gate)
    # buy & hold for reference
    ch, sh, dh = metrics(r_spy)

    print("=== DAILY 200DMA (1999 -> 2026-10) ===")
    print(f"{'':28s} {'CAGR':>8s} {'Sharpe':>8s} {'MaxDD':>9s} {'#episodes':>10s} {'def%':>7s}")
    print(f"{'Faber baseline':28s} {cb:7.2%} {sb:8.2f} {db:9.2%} {len(ep_base):10d} {float(pos_base.mean()):7.1%}")
    print(f"{'Faber + Sahm gate':28s} {cg:7.2%} {sg:8.2f} {dg:9.2%} {len(ep_gate):10d} {float(pos_gate.mean()):7.1%}")
    print(f"{'SPY buy&hold':28s} {ch:7.2%} {sh:8.2f} {dh:9.2%}")
    print()
    hb, hg = hit_rate(pos_base), hit_rate(pos_gate)
    print(f"{'Crisis':12s} {'base hit':>9s} {'gated hit':>10s} {'base def%':>10s} {'gated def%':>11s}")
    for name, (a, b) in crises.items():
        print(
            f"{name:12s} {str(hb[name]):>9s} {str(hg[name]):>10s} "
            f"{defensive_share(pos_base, a, b):10.0%} {defensive_share(pos_gate, a, b):11.0%}"
        )
    print()
    print("Baseline defensive episodes (first 15):")
    for s, e in ep_base[:15]:
        print(f"  {s.date()} -> {e.date()}")
    print("Gated defensive episodes:")
    for s, e in ep_gate:
        print(f"  {s.date()} -> {e.date()}")
    # false-positive months avoided: defensive in baseline but not gated
    avoided = ((pos_base.fillna(False)) & ~(pos_gate.fillna(False))).sum()
    print(f"\nDefensive days avoided by gate: {avoided} ({avoided / pos_base.sum():.0%} of baseline defensive days)")
    return rets_base, rets_gate


def backtest_monthly():
    px = load_spy_daily()
    spy_d = px["close"].astype(float)
    # month-end closes
    me = spy_d.resample("ME").last()
    me_ret = me.pct_change()
    ma10 = me.rolling(10, min_periods=10).mean()
    below = me < ma10  # signal at month-end T -> position for month T+1
    trig = sahm_triggered_monthly(load_unrate_monthly())

    # Sahm known at month-end T: state through month T-1 = trig at month-start of T's month
    def sahm_at(T):
        m0 = T.to_period("M").to_timestamp()
        past = trig.loc[:m0]
        if len(past):
            v = past.iloc[-1]
            return bool(v) if pd.notna(v) else False
        return False

    sahm_m = pd.Series([sahm_at(t) for t in me.index], index=me.index)

    pos_base = below.shift(1).fillna(False)
    pos_gate = (below & sahm_m).shift(1).fillna(False)

    # monthly T-bill from TB3MS
    df = pd.read_csv(os.path.join(DATA, "fred_cache.csv"), index_col=0, parse_dates=True).sort_index()
    tb3ms = df["TB3MS"].resample("ME").last() / 100.0 / 12.0
    tb3ms = tb3ms.reindex(me.index).ffill().fillna(0.0)

    r_spy = me_ret.fillna(0.0)
    rets_base = pd.Series(np.where(pos_base, tb3ms, r_spy), index=me.index)
    rets_gate = pd.Series(np.where(pos_gate, tb3ms, r_spy), index=me.index)

    cb, sb, db = metrics(rets_base, 12)
    cg, sg, dg = metrics(rets_gate, 12)
    ch, sh, dh = metrics(r_spy, 12)

    def episodes(pos):
        p = pos.astype(int).to_numpy()
        chg = np.diff(np.r_[0, p, 0])
        starts = me.index[np.where(chg == 1)[0]]
        ends = me.index[np.where(chg == -1)[0] - 1]
        return list(zip(starts, ends))

    ep_base, ep_gate = episodes(pos_base), episodes(pos_gate)

    print("\n=== MONTHLY 10-MA (Faber's original, 1999 -> 2026-10) ===")
    print(f"{'':28s} {'CAGR':>8s} {'Sharpe':>8s} {'MaxDD':>9s} {'#episodes':>10s} {'def%':>7s}")
    print(f"{'Faber baseline':28s} {cb:7.2%} {sb:8.2f} {db:9.2%} {len(ep_base):10d} {float(pos_base.mean()):7.1%}")
    print(f"{'Faber + Sahm gate':28s} {cg:7.2%} {sg:8.2f} {dg:9.2%} {len(ep_gate):10d} {float(pos_gate.mean()):7.1%}")
    print(f"{'SPY buy&hold':28s} {ch:7.2%} {sh:8.2f} {dh:9.2%}")
    print()
    print("Baseline defensive episodes:")
    for s, e in ep_base:
        print(f"  {s.date()} -> {e.date()}")
    print("Gated defensive episodes:")
    for s, e in ep_gate:
        print(f"  {s.date()} -> {e.date()}")
    avoided = ((pos_base) & ~(pos_gate)).sum()
    print(
        f"\nDefensive months avoided by gate: {avoided} ({avoided / pos_base.sum():.0%} of baseline defensive months)"
    )
    return rets_base, rets_gate


if __name__ == "__main__":
    backtest_daily()
    backtest_monthly()
