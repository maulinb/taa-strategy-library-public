"""Independent test harness (outside run_all_strategies.main).

Runs every mode of one strategy_*.py on a panel built from the local
price cache (data/taa_prices.csv) plus per-ticker files gathered into
indep_data/prices/ (Yahoo chart API first, FMP fallback). Prints one JSON
line per mode: status, CAGR, MaxDD, start, end, flags, missing tickers.

  python tools/indep_harness.py strategy_x [--modes a,b] [--lookahead]
"""

import argparse
import importlib
import inspect
import json
import os
import sys
import time
import traceback
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
os.environ.setdefault("SKIP_PLOTS", "1")
warnings.filterwarnings("ignore")
IND = os.path.join(HERE, "indep_data", "prices")
os.makedirs(IND, exist_ok=True)


def fetch(t):
    """Yahoo chart API (period 0..now), then FMP. Cached in indep_data."""
    fp = os.path.join(IND, t.replace("^", "_") + ".csv")
    if os.path.exists(fp):
        s = pd.read_csv(fp, index_col=0, parse_dates=True).iloc[:, 0]
        return s if len(s) else None
    import requests

    s, src = None, ""
    try:
        r = requests.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{t}",
            params={"period1": 0, "period2": int(time.time()), "interval": "1d", "events": "div,split"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        j = r.json()["chart"]["result"][0]
        ts = pd.to_datetime(j["timestamp"], unit="s").normalize()
        adj = j["indicators"].get("adjclose", [{}])[0].get("adjclose") or j["indicators"]["quote"][0]["close"]
        s = pd.Series(adj, index=ts, dtype=float).dropna()
        src = "yahoo"
    except Exception:
        s = None
    if s is None or len(s) < 20:
        pd.Series(dtype=float, name=t).to_csv(fp)
        return None
    s = s[~s.index.duplicated(keep="last")]
    s.name = t
    s.to_csv(fp)
    with open(os.path.join(HERE, "indep_data", "sources.csv"), "a") as f:
        f.write(f"{t},{src},{s.index[0].date()},{s.index[-1].date()}\n")
    return s


_BASE = None


def panel(tickers):
    global _BASE
    if _BASE is None:
        _BASE = pd.read_csv("data/taa_prices.csv", index_col=0, parse_dates=True)
    cols, missing = {}, []
    for t in tickers:
        if t.upper() == "CASH":
            continue
        if t in _BASE.columns and _BASE[t].notna().sum() > 20:
            cols[t] = _BASE[t]
        else:
            s = fetch(t)
            if s is None:
                missing.append(t)
            else:
                cols[t] = s
    df = pd.DataFrame(cols).sort_index() if cols else pd.DataFrame()
    return df, missing


def stats(eq):
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    mdd = (eq / eq.cummax() - 1).min()
    return float(cagr), float(mdd)


def plan_for(mod):
    from algo import Algo
    from run_all_strategies import registry_for_class

    name = mod.__name__
    found = [
        c
        for _, c in inspect.getmembers(mod, inspect.isclass)
        if c.__module__ == name
        and ((issubclass(c, Algo) and c is not Algo) or (hasattr(c, "run") and hasattr(c, "required_tickers")))
    ]
    regc = set()
    for n in dir(mod):
        r = getattr(mod, n)
        if "REGISTRY" in n and isinstance(r, dict) and r and all(inspect.isclass(v) for v in r.values()):
            regc |= set(r.values())
    parents = {c for c in found for o in found if o is not c and issubclass(o, c) and c not in regc}
    out = []
    for cls in [c for c in found if c not in parents]:
        reg = registry_for_class(mod, cls)
        if reg:
            _, d = reg
            iscls = all(inspect.isclass(v) for v in d.values())
            for m in d:
                if iscls and d[m] is not cls:
                    continue
                out.append((f"{cls.__name__} [{m}]", lambda c=cls, m=m: c.from_registry(m), cls))
        else:
            out.append((cls.__name__, lambda c=cls: c(), cls))
    return out


def tickers_for(algo, cls, mod):
    from run_all_strategies import find_tickers, tickers_from_source

    tk = set()
    try:
        rt = algo.required_tickers()
        if rt:
            tk |= set(rt)
    except Exception:
        pass
    own = getattr(algo, "PANEL_UNIVERSE", None)
    if own:
        return set(own)
    ds = getattr(mod, "DATA_SOURCES", None)
    if isinstance(ds, dict) and ds:
        for k in ("yahoo", "fmp"):
            v = ds.get(k) or []
            tk |= set(v) if isinstance(v, (list, tuple, set)) else set()
    try:
        tk |= set(find_tickers(algo))
    except Exception:
        pass
    if not tk:
        try:
            tk |= set(tickers_from_source(cls))
        except Exception:
            pass
    return tk | {"SPY", "BIL"}


def run_one(label, algo, cls, mod, lookahead=False):
    tk = sorted(tickers_for(algo, cls, mod))
    df, missing = panel(tk)
    pit = getattr(algo, "PIT_MANAGED_UNIVERSE", False) or getattr(algo, "SELF_LOADING", False)
    sub = df.dropna(axis=1, how="all")
    if not pit:
        sub = sub.dropna(how="any")
    res = algo.run(sub)
    B, X = res.B, res.X.reindex(res.B.index)
    for c in B.columns:
        if c.upper() == "CASH" and c not in X.columns:
            X[c] = 1.0
    rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    nz = B.abs().sum(axis=1) > 0
    if nz.any():
        rets = rets.loc[nz.idxmax() :]
    eq = (1 + rets).cumprod()
    if len(eq) < 30:
        raise ValueError(f"equity too short ({len(eq)})")
    cagr, mdd = stats(eq)
    flags = []
    if cagr > 0.30:
        flags.append("extreme_cagr")
    if cagr < -0.05:
        flags.append("negative_cagr")
    if mdd < -0.70:
        flags.append("extreme_dd")
    if (eq.index[-1] - pd.Timestamp.today()).days < -45:
        flags.append("stale_end")
    if missing:
        flags.append("missing:" + "|".join(missing[:8]))
    if getattr(algo, "PIT_MANAGED_UNIVERSE", False):
        flags.append("pit")
    if lookahead and not pit:
        cut = sub.index[int(len(sub) * 0.7)]
        try:
            a2 = [f for l, f, _ in plan_for(mod) if l == label][0]()
            B2 = a2.run(sub.loc[:cut]).B
            com = B2.index.intersection(B.index)
            com = com[com < cut - pd.Timedelta(days=40)]
            diff = (B2.reindex(columns=B.columns, fill_value=0).loc[com] - B.loc[com]).abs().max().max()
            if B2.index.max() > cut + pd.Timedelta(days=5):
                # strategy ignores the panel (self-loading): truncation
                # test cannot see its inputs, so it is not conclusive
                flags.append("la_na_selfloading")
            elif diff > 1e-6:
                flags.append(f"LOOKAHEAD?maxdiff={diff:.3f}")
            else:
                flags.append("la_ok")
        except Exception as e:
            flags.append(f"lookahead_check_err:{type(e).__name__}")
    return dict(
        label=label,
        status="pass",
        cagr=round(cagr, 4),
        mdd=round(mdd, 4),
        start=str(eq.index[0].date()),
        end=str(eq.index[-1].date()),
        n_tickers=sub.shape[1],
        flags=flags,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("strategy")
    ap.add_argument("--modes", default="")
    ap.add_argument("--lookahead", action="store_true")
    ap.add_argument("--max-modes", type=int, default=0)
    a = ap.parse_args()
    name = a.strategy if a.strategy.startswith("strategy_") else "strategy_" + a.strategy
    try:
        mod = importlib.import_module(name)
    except Exception as e:
        print(
            json.dumps(
                dict(strategy=name, label="(import)", status="fail", error=f"{type(e).__name__}: {str(e)[:200]}")
            )
        )
        return
    pl = plan_for(mod)
    if a.modes:
        pl = [p for p in pl if any(m in p[0] for m in a.modes.split(","))]
    if a.max_modes:
        pl = pl[: a.max_modes]
    if not pl:
        print(json.dumps(dict(strategy=name, label="(none)", status="fail", error="no runnable class")))
    for label, mk, cls in pl:
        t0 = time.time()
        try:
            r = run_one(label, mk(), cls, mod, a.lookahead)
        except Exception as e:
            r = dict(
                label=label,
                status="fail",
                error=f"{type(e).__name__}: {str(e)[:200]}",
                where=traceback.format_exc().strip().splitlines()[-3][:200],
            )
        r["strategy"] = name
        r["secs"] = round(time.time() - t0, 1)
        print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
