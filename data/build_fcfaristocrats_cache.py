#!/usr/bin/env python3
"""Build data/fcfaristocrats_pit.parquet: monthly PIT FCF-quality panel.

For each ticker, quarterly FMP PIT statements (data/fundamentals_pit_q.csv)
are collapsed to fiscal-year free cash flow:

  FCF_q  = operatingCashFlow_q - capitalExpenditure_q   (cash-flow rows)
  FCF_fy = sum of FCF_q over the fiscal year's 4 quarters (strict: all 4
           quarters must be non-null, else the year is NaN)
  rev_fy = sum of revenue_q  (same strict rule)
  icap_fy = totalDebt + totalStockholdersEquity at the fiscal year's last
           quarter (invested-capital proxy)
  avail_fy = max acceptedDate across the year's quarters/statements

mapped to month-ends 2016-01-31..2026-09-30 with strict PIT discipline:
month-end T only ever sees fiscal years with avail_fy <= T. Output fields:

  fcf_margin5 : mean(FCF_fy / rev_fy) over the 5 most recent known fiscal
                years (>= 3 non-null required; mirrors the index's "simple
                average of remaining values" spirit)
  fcf_roic5   : mean(FCF_fy / icap_fy) over the same 5 years (>= 3 required)
  fcf_pos10   : True iff the 10 most recent known fiscal years all have
                FCF_fy > 0 (the index's 10-consecutive-positive-FCF screen)
  fcf_posrun  : trailing run of consecutive positive-FCF fiscal years
                ending at the latest known fiscal year (int)
  fcf_knownyrs: number of known fiscal years at the month-end (int)

The FMP PIT quarterly data is structurally sparse before FY2012, so
the strict 10-year screen only binds from ~2022. Strategies use
fcf_posrun/fcf_knownyrs for the "longest available" adaptation:
all known years positive with >= 5 known (>= 5 mirrors the SmallCap
600 sibling's minimum threshold; see strategy_fcfaristocrats.py).

Output: parquet, DatetimeIndex month-ends, MultiIndex columns
(field, ticker) matching the data/fundamentals_ttm_pit.parquet convention.
Missing = NaN / False.

Registered in data/ensure_cache.py so strategies regenerate it on demand.
"""

import os
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FUND_PIT_Q = os.path.join(HERE, "fundamentals_pit_q.csv")
OUT = os.path.join(HERE, "fcfaristocrats_pit.parquet")

MONTHS = pd.date_range("2016-01-31", "2026-09-30", freq="ME")


def _build():
    # Self-sufficient: ensure inputs exist for direct invocation.
    from ensure_cache import ensure_cache

    ensure_cache("fundamentals_pit_q.csv")
    ensure_cache("fundamentals_ttm_pit.parquet")
    q = pd.read_csv(FUND_PIT_Q)
    q["acceptedDate"] = pd.to_datetime(q["acceptedDate"], errors="coerce")

    idx = ["symbol", "date", "fiscalYear", "period"]
    piv = q.pivot_table(
        index=idx,
        columns="stmt",
        values=[
            "operatingCashFlow",
            "capitalExpenditure",
            "revenue",
            "totalDebt",
            "totalStockholdersEquity",
            "acceptedDate",
        ],
        aggfunc="last",
    )
    piv.columns = ["__".join(c) for c in piv.columns]
    piv = piv.reset_index()
    piv["date"] = pd.to_datetime(piv["date"])

    def col(base):
        hits = [c for c in piv.columns if c.startswith(base + "__")]
        return hits[0] if hits else None

    ocf = col("operatingCashFlow")
    cex = col("capitalExpenditure")
    rev = col("revenue")
    dbt = col("totalDebt")
    eqt = col("totalStockholdersEquity")
    adt = col("acceptedDate")

    piv["fcf"] = piv[ocf] - piv[cex]
    piv["icap"] = piv[dbt] + piv[eqt]
    piv["avail"] = piv[adt]

    tickers = sorted(piv["symbol"].dropna().unique())
    print(f"[build_fcfaristocrats_cache] {len(tickers)} tickers, {len(piv)} quarterly rows", flush=True)

    m5 = {t: np.full(len(MONTHS), np.nan) for t in tickers}
    r5 = {t: np.full(len(MONTHS), np.nan) for t in tickers}
    p10 = {t: np.zeros(len(MONTHS), dtype=bool) for t in tickers}
    prun = {t: np.zeros(len(MONTHS), dtype=np.int16) for t in tickers}
    pknown = {t: np.zeros(len(MONTHS), dtype=np.int16) for t in tickers}

    n_fy = 0
    for t in tickers:
        d = piv[piv["symbol"] == t].sort_values("date")
        if d.empty:
            continue
        rows = []
        for fy, g in d.groupby("fiscalYear", sort=True):
            fcf = g["fcf"]
            rv = g[rev] if rev else pd.Series(np.nan, index=g.index)
            ok = fcf.notna().sum() >= 4 and rv.notna().sum() >= 4
            ic = g.sort_values("date")["icap"].dropna()
            av = g["avail"].max()
            rows.append(
                {
                    "fy": fy,
                    "fcf": fcf.sum() if ok else np.nan,
                    "rev": rv.sum() if ok else np.nan,
                    "icap": ic.iloc[-1] if len(ic) else np.nan,
                    "avail": av,
                }
            )
        fy = pd.DataFrame(rows).sort_values("fy").reset_index(drop=True)
        fy = fy.dropna(subset=["fcf", "avail"])
        if fy.empty:
            continue
        n_fy += len(fy)
        fy["margin"] = fy["fcf"] / fy["rev"]
        fy["roic"] = fy["fcf"] / fy["icap"]
        fy = fy.replace([np.inf, -np.inf], np.nan)
        avails = fy["avail"].values  # ascending by fy
        # month-end mapping via searchsorted on availability
        pos = np.searchsorted(
            avails.astype("datetime64[ns]"),
            MONTHS.values.astype("datetime64[ns]"),
            side="right",
        )
        for mi, k in enumerate(pos):
            if k <= 0:
                continue
            known = fy.iloc[:k]
            pknown[t][mi] = len(known)
            # trailing run of positive-FCF years ending at latest known FY
            run = 0
            for v in known["fcf"].iloc[::-1].values:
                if v > 0:
                    run += 1
                else:
                    break
            prun[t][mi] = run
            last5 = fy.iloc[max(0, k - 5) : k]
            mg = last5["margin"].dropna()
            rc = last5["roic"].dropna()
            if len(mg) >= 3:
                m5[t][mi] = mg.mean()
            if len(rc) >= 3:
                r5[t][mi] = rc.mean()
            if k < 10:
                continue
            last10 = fy.iloc[k - 10 : k]
            if bool((last10["fcf"] > 0).all()):
                p10[t][mi] = True

    print(f"[build_fcfaristocrats_cache] {n_fy} ticker-fiscal-years aggregated", flush=True)
    frames = []
    for field, store in (
        ("fcf_margin5", m5),
        ("fcf_roic5", r5),
        ("fcf_pos10", p10),
        ("fcf_posrun", prun),
        ("fcf_knownyrs", pknown),
    ):
        df = pd.DataFrame(store, index=MONTHS)
        df.columns = pd.MultiIndex.from_product([[field], df.columns])
        frames.append(df)
    out = pd.concat(frames, axis=1).sort_index(axis=1)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(out, OUT)
    print(f"[build_fcfaristocrats_cache] wrote {OUT} shape={out.shape}", flush=True)


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _build()
