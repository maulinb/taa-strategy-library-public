#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SHARED POINT-IN-TIME FUNDAMENTAL PANELS FOR SINGLE-STOCK STRATEGIES.
====================================================================
Builds month-end PIT panels from data/fundamentals_pit_q.csv using only
statement rows with acceptedDate <= T (no lookahead), plus the shared
next-open execution engine used by the single-stock strategy family.

A "panel" is a DataFrame indexed by month-end with one column per ticker.

Panel kinds (built per fiscal quarter, then mapped to month-ends with the
latest quarter whose availability date <= T):
  - ('ttm', field): sum of `field` over fiscal quarters q-3..q. Requires
    all 4 quarters non-NaN. avail = max acceptedDate over the 4 quarters.
  - ('lvl', field): `field` for the latest fiscal quarter. avail = its
    acceptedDate.
  - ('lag4', field): `field` from 4 quarters before the latest quarter
    (for YoY share-count / debt changes). avail = latest quarter's
    acceptedDate (both values are known then).
  - ('qstd', expr, window): trailing-`window`-quarter std of a quarterly
    expression. expr in {'roa', 'sales_growth'}:
      roa          = netIncome_q / totalAssets_q
      sales_growth = revenue_q / revenue_{q-4} - 1  (YoY quarterly)

MAINTENANCE NOTE FOR AI AGENTS:
  If you add a panel kind or change availability semantics, update every
  strategy file that documents its PIT discipline (they reference this
  module). Cache invalidation: bump CACHE_VERSION below whenever panel
  semantics change.
"""

import hashlib
import logging
import os
import pickle
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")
FUND_PIT_Q = os.path.join(DATA, "fundamentals_pit_q.csv")
CACHE = os.path.join(DATA, "stock_pit_panels.pkl")
# v2 (Oct 28, 2026): cache key now includes the requested months index.
# v1 keyed only on (spec names, kinds), so a caller using last-trading-day
# month-ends (strategy_fcfaristocrats) silently poisoned the shared cache
# for calendar-month-end callers (strategy_shareholder_yield,
# strategy_trending_value): their .loc[calendar month-end] lookups died on
# the first weekend month-end (2015-05-31, 2015-10-31) in the Oct 28 run.
CACHE_VERSION = 2

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)

RAW_FIELDS = [
    "revenue",
    "grossProfit",
    "operatingIncome",
    "ebitda",
    "netIncome",
    "weightedAverageShsOutDil",
    "totalAssets",
    "totalDebt",
    "cashAndCashEquivalents",
    "totalStockholdersEquity",
    "operatingCashFlow",
    "capitalExpenditure",
]
STMTS = ("income-statement", "balance-sheet-statement", "cash-flow-statement")


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    """Daily closes and opens DataFrames (date x ticker)."""
    px = pd.read_parquet(OHLCV).sort_index()
    return px["Close"].astype(float), px["Open"].astype(float)


def monthly_index():
    closes, _ = load_ohlcv()
    months = closes.resample("ME").last().index
    return months[months >= "2015-01-31"]


def load_symbol_quarters():
    """dict sym -> DataFrame indexed by fiscal quarter end.

    Columns: RAW_FIELDS + 'avail' (acceptedDate as datetime64). One row
    per fiscal quarter where all three statements are present. Sorted by
    quarter. No forward-fill: a quarter is either fully observed or absent.
    """
    df = pd.read_csv(FUND_PIT_Q, parse_dates=["date", "acceptedDate"])
    df["q"] = df["date"].dt.normalize()
    out = {}
    for sym, g in df.groupby("symbol"):
        frames = {}
        try:
            for stmt in STMTS:
                s = (
                    g[g["stmt"] == stmt]
                    .sort_values("acceptedDate")
                    .drop_duplicates("q", keep="last")
                    .set_index("q")
                    .sort_index()
                )
                frames[stmt] = s
        except Exception as _e:
            logging.getLogger(__name__).warning("stock_pit.py:91 swallowed %s: %s", type(_e).__name__, _e)
            continue
        idx = frames["income-statement"].index
        for stmt in STMTS[1:]:
            idx = idx.intersection(frames[stmt].index)
        idx = idx.sort_values()
        if len(idx) == 0:
            continue
        q = pd.DataFrame(index=idx)
        for f in RAW_FIELDS:
            src = {
                "revenue": "income-statement",
                "grossProfit": "income-statement",
                "operatingIncome": "income-statement",
                "ebitda": "income-statement",
                "netIncome": "income-statement",
                "weightedAverageShsOutDil": "income-statement",
                "totalAssets": "balance-sheet-statement",
                "totalDebt": "balance-sheet-statement",
                "cashAndCashEquivalents": "balance-sheet-statement",
                "totalStockholdersEquity": "balance-sheet-statement",
                "operatingCashFlow": "cash-flow-statement",
                "capitalExpenditure": "cash-flow-statement",
            }[f]
            q[f] = pd.to_numeric(frames[src].reindex(idx)[f], errors="coerce")
        q["avail"] = np.maximum.reduce(
            [frames[s].reindex(idx)["acceptedDate"].values.astype("datetime64[ns]") for s in STMTS]
        )
        out[sym] = q
    return out


def _quarterly_series(q, kind, field=None, expr=None, window=None):
    """Per-symbol quarterly (avail, value) frame for one panel spec."""
    n = len(q)
    av = q["avail"].values
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if kind == "lvl":
            v = q[field].values.astype(float)
            a = av
        elif kind == "lag4":
            v = np.full(n, np.nan)
            v[4:] = q[field].values.astype(float)[:-4]
            a = av
        elif kind == "ttm":
            x = q[field].values.astype(float)
            v = np.full(n, np.nan)
            ok = ~np.isnan(x)
            # rolling 4-sum requiring 4 consecutive valid quarters
            for i in range(3, n):
                if ok[i - 3 : i + 1].all():
                    v[i] = x[i - 3 : i + 1].sum()
            a = np.full(n, np.datetime64("NaT", "ns"))
            for i in range(3, n):
                if not np.isnan(v[i]):
                    a[i] = np.max(av[i - 3 : i + 1])
        elif kind == "qstd":
            if expr == "roa":
                ta = q["totalAssets"].values.astype(float)
                ni = q["netIncome"].values.astype(float)
                x = np.where(ta > 0, ni / ta, np.nan)
            elif expr == "sales_growth":
                rv = q["revenue"].values.astype(float)
                x = np.full(n, np.nan)
                with np.errstate(divide="ignore", invalid="ignore"):
                    for i in range(4, n):
                        if rv[i - 4] and rv[i - 4] > 0 and rv[i] > 0:
                            x[i] = rv[i] / rv[i - 4] - 1.0
            else:
                raise ValueError(f"unknown qstd expr {expr}")
            v = pd.Series(x).rolling(window, min_periods=max(8, window - 4)).std(ddof=1).values
            a = av
        else:
            raise ValueError(f"unknown kind {kind}")
    m = ~np.isnan(v) & ~np.isnat(a)
    return pd.DataFrame({"avail": a[m], "v": v[m]}).sort_values("avail")


def _months_fingerprint(months):
    """Short stable hash of a requested months index.

    Calendar month-ends (2015-05-31) and last-trading-day month-ends
    (2015-05-29) are different panels and must never share a cache entry.
    """
    idx = pd.DatetimeIndex(months)
    h = hashlib.sha256()
    h.update(str(len(idx)).encode())
    h.update(idx.astype("datetime64[ns]").values.tobytes())
    return h.hexdigest()[:16]


def _cache_entries():
    """Stored cache entries, or {} for a missing/unreadable/legacy blob.

    Legacy v1 blobs ({"key": ..., "panels": ...}) carry no months key and
    are treated as a miss, never served: serving one is exactly the
    Oct 28, 2026 poisoning failure.
    """
    try:
        with open(CACHE, "rb") as f:
            blob = pickle.load(f)
        entries = blob.get("entries") if isinstance(blob, dict) else None
        if isinstance(entries, dict):
            return entries
    except Exception as _e:
        logging.getLogger(__name__).warning("stock_pit.py: cache read swallowed %s: %s", type(_e).__name__, _e)
    return {}


def build_panels(specs, months=None, force=False):
    """Build month-end PIT panels for `specs`.

    specs: list of dicts with keys:
      name, kind in {'ttm','lvl','lag4','qstd'}, field (for ttm/lvl/lag4),
      expr + window (for qstd).
    Returns dict name -> DataFrame(months x symbols).
    Results are cached in data/stock_pit_panels.pkl, one entry per
    (CACHE_VERSION, spec set, months index) — calendar- and trading-day
    callers coexist instead of overwriting each other. A cached entry
    whose index does not exactly equal the requested months is never
    served; it is rebuilt.
    """
    if months is None:
        months = monthly_index()
    # Datetime-resolution rule (Oct 17, 2026): normalize BOTH sides of every
    # pd.merge_asof to datetime64[ns] explicitly. Under pandas 3 the OHLCV
    # parquet index reads as [us] (pyarrow microsecond default), so months
    # derived from it are [us] while quarterly `avail` (CSV parse_dates) is
    # [ns] — merge_asof raises MergeError. Attempt-38 incident (Nov 24, 2026):
    # acquirer_ebit/ebitda SKIPped on exactly this; attempt-37 never hit it
    # because its months matched a cached panels entry and the merge never ran.
    months = pd.DatetimeIndex(months).astype("datetime64[ns]")
    key = (
        CACHE_VERSION,
        tuple((s["name"], s["kind"], s.get("field"), s.get("expr"), s.get("window")) for s in specs),
        _months_fingerprint(months),
    )
    if not force:
        panels = _cache_entries().get(key)
        if panels is not None:
            try:
                first = next(iter(panels.values()))
                if first.index.equals(months):
                    return panels
            except Exception:
                pass
            logging.getLogger(__name__).warning("stock_pit.py: cached panels index != requested months; rebuilding")

    symq = load_symbol_quarters()
    ms = pd.DataFrame({"T": months})
    panels = {}
    for s in specs:
        out = {}
        for sym, q in symq.items():
            qs = _quarterly_series(q, s["kind"], s.get("field"), s.get("expr"), s.get("window"))
            if len(qs) == 0:
                continue
            # Both merge keys normalized to [ns] (see note above); `avail` is
            # [ns] from CSV today but must not be assumed — it is the other
            # side of this merge_asof.
            qs = qs.assign(avail=pd.to_datetime(qs["avail"]).astype("datetime64[ns]"))
            mg = pd.merge_asof(ms.sort_values("T"), qs, left_on="T", right_on="avail", direction="backward")
            out[sym] = mg.set_index("T")["v"].values
        panels[s["name"]] = pd.DataFrame(out, index=months).sort_index(axis=1)
    try:
        entries = _cache_entries()
        entries[key] = panels
        with open(CACHE, "wb") as f:
            pickle.dump({"version": CACHE_VERSION, "entries": entries}, f, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception as _e:
        logging.getLogger(__name__).warning("stock_pit.py:212 swallowed %s: %s", type(_e).__name__, _e)
        pass
    return panels


def mcap_panel(lvl_shares, closes_m):
    """Market-cap panel: PIT shares (latest known quarter) x close(T).

    No lookahead: shares use acceptedDate <= T, price is the T close.
    """
    common = lvl_shares.columns.intersection(closes_m.columns)
    return lvl_shares[common] * closes_m[common]


def pit_members(members, closes_m, panels=()):
    """Index members that also have price + fundamental coverage.

    Delisted ever-members are often missing from the FMP fundamental
    file entirely; intersecting avoids KeyErrors in .loc selections.
    `panels` is a dict (or iterable) of DataFrames.
    """
    cols = set(closes_m.columns)
    ps = panels.values() if isinstance(panels, dict) else panels
    for p in ps:
        cols &= set(p.columns)
    return [t for t in members if t in cols]


def full_panel_specs():
    """Union of panel specs needed by the single-stock strategy family.

    Strategies call build_panels(full_panel_specs()) so the first build
    computes everything once and later strategies hit the pickle cache.
    """
    return [
        {"name": "ttm_revenue", "kind": "ttm", "field": "revenue"},
        {"name": "ttm_opinc", "kind": "ttm", "field": "operatingIncome"},
        {"name": "ttm_ebitda", "kind": "ttm", "field": "ebitda"},
        {"name": "ttm_ni", "kind": "ttm", "field": "netIncome"},
        {"name": "ttm_ocf", "kind": "ttm", "field": "operatingCashFlow"},
        {"name": "ttm_capex", "kind": "ttm", "field": "capitalExpenditure"},
        {"name": "lvl_debt", "kind": "lvl", "field": "totalDebt"},
        {"name": "lvl_cash", "kind": "lvl", "field": "cashAndCashEquivalents"},
        {"name": "lvl_equity", "kind": "lvl", "field": "totalStockholdersEquity"},
        {"name": "lvl_assets", "kind": "lvl", "field": "totalAssets"},
        {"name": "lvl_shares", "kind": "lvl", "field": "weightedAverageShsOutDil"},
        {"name": "lag4_shares", "kind": "lag4", "field": "weightedAverageShsOutDil"},
        {"name": "lag4_debt", "kind": "lag4", "field": "totalDebt"},
        {"name": "qstd_roa", "kind": "qstd", "expr": "roa", "window": 20},
        {"name": "qstd_sg", "kind": "qstd", "expr": "sales_growth", "window": 20},
    ]


# ============================================================
# EXECUTION ENGINE (shared by the single-stock family)
# ============================================================
def execute_next_open(closes, opens, B_m, gamma=GAMMA, initial_wealth=1.0):
    """Monthly signals -> honest next-open execution.

    Signal at month-end T; old portfolio earns close_T -> open_{T+1};
    trade at open_{T+1} paying gamma * half-turnover; new portfolio earns
    open -> close daily. B_m rows are month-end target weights; rows with
    all-zero weights mean deliberate cash (engine still trades to cash).
    Leading pre-signal period (no non-zero allocation yet) is trimmed.

    Signed weights (dollar-neutral long/short) are supported: wealth
    evolves as 1 + sum w_i*(rel_i - 1), i.e. cash earns zero and there is
    no short rebate (documented assumption). Renormalization is done
    PER LEG (longs to their target gross, shorts to theirs) — dividing a
    dollar-neutral book by its near-zero net sum would blow up.

    Returns (equity Series, daily turnover Series), both starting at the
    first traded day, normalized so equity starts at initial_wealth.
    """
    tickers = list(closes.columns)
    n = len(tickers)
    idx = closes.index
    trade_map = {}
    for T, w in B_m.iterrows():
        pos = idx.searchsorted(T, side="right")
        if pos < len(idx):
            trade_map[idx[pos]] = w.values.astype(float)

    def _legs_norm(v, tgt_pos, tgt_neg):
        """Renormalize signed weights per leg to target gross exposures."""
        out = np.zeros(n)
        pmask = v > 0
        nmask = v < 0
        sp_ = v[pmask].sum()
        sn = v[nmask].sum()
        if sp_ > 0 and tgt_pos > 0:
            out[pmask] = v[pmask] / sp_ * tgt_pos
        if sn < 0 and tgt_neg < 0:
            out[nmask] = v[nmask] / sn * tgt_neg
        return out

    P = closes.values
    O = opens.values
    n_days = len(idx)
    b_hat = np.zeros(n)
    cur_tgt = (0.0, 0.0)  # (target gross long, target gross short)
    wealth = np.full(n_days, initial_wealth)
    turnover = np.zeros(n_days)
    W = initial_wealth
    for d in range(1, n_days):
        o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
        c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
        W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())
        day = idx[d]
        if day in trade_map:
            w = trade_map[day].copy()
            w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
            s = w.sum()
            if abs(s) > 1e-9:
                # long-only (s>0): fully-invested; net-short (s<0): scale
                # to net -1. |s|<=1e-9 means dollar-neutral or cash.
                w = w / abs(s) * (1.0 if s > 0 else -1.0)
            # dollar-neutral (net ~0) and deliberate-cash (all 0) pass
            # through with leg targets intact
            tgt_pos, tgt_neg = w[w > 0].sum(), w[w < 0].sum()
            b_open = _legs_norm(b_hat * o_rel, tgt_pos, tgt_neg)
            to = np.abs(w - b_open).sum() / 2.0
            turnover[d] = to
            W *= 1.0 - gamma * to
            b_hat = w
            cur_tgt = (tgt_pos, tgt_neg)
        W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())
        b_hat = _legs_norm(b_hat * c_rel, *cur_tgt)
        wealth[d] = W

    wgross = {d: np.abs(trade_map[d]).sum() for d in trade_map}
    traded = np.array([(idx[d] in wgross and wgross[idx[d]] > 0) for d in range(n_days)])
    first = int(np.argmax(traded)) if traded.any() else 0
    eq = pd.Series(wealth, index=idx).iloc[first:]
    to_s = pd.Series(turnover, index=idx).iloc[first:]
    return eq / eq.iloc[0] * initial_wealth, to_s


def metrics(equity):
    """(CAGR, Sharpe, MaxDD, years) from a normalized equity series."""
    rets = equity.pct_change().dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else 0.0
    sharpe = rets.mean() / rets.std() * np.sqrt(252) if rets.std() > 0 else 0.0
    maxdd = (equity / equity.cummax() - 1).min()
    return cagr, sharpe, maxdd, years
