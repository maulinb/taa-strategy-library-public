#!/usr/bin/env python3
"""Build data/fundamentals_ttm_pit.parquet: monthly PIT TTM fundamentals panel.

For each ticker, quarterly FMP PIT statements (data/fundamentals_pit_q.csv)
are collapsed to:
  - TTM flow sums (trailing 4 reported quarters): rev_ttm, ni_ttm, cfo_ttm,
    gp_ttm, oi_ttm, ebitda_ttm, eps_ttm, plus latest quarterly eps_q
  - point-in-time balance-sheet levels: ta, ca, cl, debt, equity, shares, cash
then mapped to month-ends via merge_asof on availability date.

PIT discipline: month-end T only ever sees quarters whose max acceptedDate
over the input window is <= T. Flow TTM(q) needs 4 consecutive non-null
quarters; its availability is the max acceptedDate of the income-statement
and cash-flow rows across those 4 quarters. Balance-sheet levels use the
balance-sheet row's own acceptedDate. Mirrors the approach proven in
strategy_piotroski.py (compute_pit_fscore_panel), generalized to a field
panel instead of a single score.

Output: parquet, DatetimeIndex month-ends 2016-01-31..2026-09-30,
MultiIndex columns (field, ticker). Missing = NaN.

Registered in data/ensure_cache.py so strategies regenerate it on demand.
"""

import os
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FUND_PIT_Q = os.path.join(HERE, "fundamentals_pit_q.csv")
OUT = os.path.join(HERE, "fundamentals_ttm_pit.parquet")

FLOW_FIELDS = {  # field -> (stmt, column)
    "rev_ttm": ("income-statement", "revenue"),
    "ni_ttm": ("income-statement", "netIncome"),
    "gp_ttm": ("income-statement", "grossProfit"),
    "oi_ttm": ("income-statement", "operatingIncome"),
    "ebitda_ttm": ("income-statement", "ebitda"),
    "eps_ttm": ("income-statement", "epsDiluted"),
    "cfo_ttm": ("cash-flow-statement", "operatingCashFlow"),
}
BAL_FIELDS = {  # field -> (stmt, column); point-in-time quarterly level
    "ta": ("balance-sheet-statement", "totalAssets"),
    "ca": ("balance-sheet-statement", "totalCurrentAssets"),
    "cl": ("balance-sheet-statement", "totalCurrentLiabilities"),
    "debt": ("balance-sheet-statement", "totalDebt"),
    "equity": ("balance-sheet-statement", "totalStockholdersEquity"),
    "cash": ("balance-sheet-statement", "cashAndCashEquivalents"),
    "shares": ("income-statement", "weightedAverageShsOutDil"),
    "eps_q": ("income-statement", "epsDiluted"),
}

MONTHS = pd.date_range("2016-01-31", "2026-09-30", freq="ME").astype("datetime64[ns]")
# Oct 17, 2026: normalize explicitly — newer pandas builds infer non-nano
# resolutions for date_range, but merge_asof requires both keys at the same
# resolution and the quarterly availability dates are [ns]. Without this,
# fresh-clone builds crash with MergeError on pandas != 2.2.3.


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def build():
    # Self-sufficient: ensure input exists for direct invocation.
    from ensure_cache import ensure_cache

    ensure_cache("fundamentals_pit_q.csv")
    print("reading PIT quarterly fundamentals...", flush=True)
    df = pd.read_csv(FUND_PIT_Q, parse_dates=["date", "acceptedDate"])
    # Oct 17, 2026: normalize datetime resolution explicitly — newer pandas
    # infers non-nano resolutions from CSV parsing, but merge_asof requires
    # both keys at the same resolution ([ns], matching MONTHS). Without this,
    # fresh-clone builds crash with MergeError on pandas != 2.2.3.
    df["date"] = df["date"].astype("datetime64[ns]")
    df["acceptedDate"] = df["acceptedDate"].astype("datetime64[ns]")
    df["q"] = df["date"].dt.normalize()

    out = {f: {} for f in list(FLOW_FIELDS) + list(BAL_FIELDS)}

    n_sym = 0
    for sym, g in df.groupby("symbol"):
        try:
            frames = {}
            for stmt in ("income-statement", "balance-sheet-statement", "cash-flow-statement"):
                s = (
                    g[g["stmt"] == stmt]
                    .sort_values("acceptedDate")
                    .drop_duplicates("q", keep="last")
                    .set_index("q")
                    .sort_index()
                )
                if len(s) == 0:
                    raise ValueError("empty")
                frames[stmt] = s
        except Exception:
            continue

        inc, bal, cf = (frames["income-statement"], frames["balance-sheet-statement"], frames["cash-flow-statement"])

        # --- TTM flows: need 4 consecutive quarters with all flow inputs ---
        flow_idx = inc.index.intersection(cf.index).sort_values()
        if len(flow_idx) >= 4:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")

                def ttm4(x):
                    x = np.asarray(x, dtype=float)
                    c = np.cumsum(np.where(np.isnan(x), 0.0, x))
                    c4 = np.concatenate([np.zeros(4), c[:-4]])
                    return c - c4

            inc_r = inc.reindex(flow_idx)
            cf_r = cf.reindex(flow_idx)
            vals = {}
            ok = np.ones(len(flow_idx), dtype=bool)
            for _f, (stmt, col) in FLOW_FIELDS.items():
                src = inc_r if stmt == "income-statement" else cf_r
                v = _num(src[col]).values
                vals[_f] = (v, ttm4(v))
                ok &= ~np.isnan(v)
            ttm_ok = pd.Series(ok.astype(float)).rolling(4).min().values == 1.0
            avail_flow = np.maximum(
                inc_r["acceptedDate"].values.astype("datetime64[ns]"),
                cf_r["acceptedDate"].values.astype("datetime64[ns]"),
            )
            # rolling max over datetimes: go through int64 nanos
            af_i = avail_flow.astype("datetime64[ns]").astype("int64")
            q_avail_i = pd.Series(af_i).rolling(4).max().values
            q_avail = q_avail_i.astype("datetime64[ns]")

            qm = pd.DataFrame({"avail": q_avail})
            for _f, (v, t) in vals.items():
                qm[_f] = np.where(ttm_ok, t, np.nan)
                qm[_f + "__q"] = np.where(ttm_ok, v, np.nan)  # latest quarter
            qm = qm[~np.isnat(qm["avail"])].sort_values("avail")
            if len(qm):
                ms = pd.DataFrame({"T": MONTHS})
                mg = pd.merge_asof(ms.sort_values("T"), qm, left_on="T", right_on="avail", direction="backward")
                mg = mg.set_index("T")
                for _f in FLOW_FIELDS:
                    out[_f][sym] = mg[_f].values
                out["eps_q"][sym] = mg["eps_ttm__q"].values

        # --- balance-sheet levels: point-in-time quarterly value ---
        bidx = bal.index.sort_values()
        if len(bidx):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                qm = pd.DataFrame({"avail": bal.reindex(bidx)["acceptedDate"].values})
                for _f, (stmt, col) in BAL_FIELDS.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                    if _f in ("shares", "eps_q"):
                        continue  # shares/eps_q handled via income stmt below
                    qm[_f] = _num(bal.reindex(bidx)[col]).values
                # shares live on the income statement rows
                iidx = inc.index.sort_values()
                sm = pd.DataFrame(
                    {
                        "avail": inc.reindex(iidx)["acceptedDate"].values,
                        "shares": _num(inc.reindex(iidx)["weightedAverageShsOutDil"]).values,
                    }
                )
                qm = qm[~np.isnat(qm["avail"])].sort_values("avail")
                sm = sm[~np.isnat(sm["avail"])].sort_values("avail")
                ms = pd.DataFrame({"T": MONTHS})
                if len(qm):
                    mg = pd.merge_asof(
                        ms.sort_values("T"), qm, left_on="T", right_on="avail", direction="backward"
                    ).set_index("T")
                    for _f in ("ta", "ca", "cl", "debt", "equity", "cash"):
                        out[_f][sym] = mg[_f].values
                if len(sm):
                    mg = pd.merge_asof(
                        ms.sort_values("T"), sm, left_on="T", right_on="avail", direction="backward"
                    ).set_index("T")
                    out["shares"][sym] = mg["shares"].values
        n_sym += 1
        if n_sym % 300 == 0:
            print(f"  ...{n_sym} tickers", flush=True)

    panels = {}
    for _f, d in out.items():
        panels[_f] = pd.DataFrame(d, index=MONTHS).sort_index(axis=1)
    panel = pd.concat(panels, axis=1, keys=list(panels.keys()), names=["field", "ticker"])
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(panel, OUT)
    print(f"wrote {OUT}: {panel.shape}, {n_sym} tickers", flush=True)
    # coverage summary
    for _f in ("rev_ttm", "ni_ttm", "ta", "shares"):
        cov = panels[_f].notna().sum(axis=1)
        print(f"  {_f}: median monthly tickers with data = {int(cov.median())}", flush=True)


def main():
    build()


if __name__ == "__main__":
    main()
