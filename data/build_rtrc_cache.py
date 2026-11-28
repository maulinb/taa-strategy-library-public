#!/usr/bin/env python3
"""Build data/rtrc_cache.csv: monthly Relative Total Return CAPE (RTRC).

RTRC (labeled approximation R1 of Peláez 2021, "Tactical Asset Allocation
with the Relative Total Return CAPE", JPM 47(4):180-191 — paywalled):

    TRCAPE_t = W_t / mean_{120m}( E_s * C_s )        (Shiller/Bunn-Shiller
                                                     Total Return CAPE)
    RTRC_t   = TRCAPE_t / expanding_mean(TRCAPE_t)   ("Relative" leg)

where W_t = total-return wealth from $1 invested in 1871-01 (dividends
reinvested), C_s = W_s / (P_s / P_1876-01) is Shiller's dividend-correction
coefficient, and E_s are S&P earnings. This is a monthly reimplementation
of the TR-CAPE construction described in Shiller's ie_data documentation
(corr 0.95 to Shiller's published TR CAPE column, 1881-2023).

The cache uses Shiller's own published TR CAPE column where available
(1881-01 -> 2023-09, from ie_data.xls) and extends it to the present with
the reimplementation above, spliced by ratio at the junction (2023-09).
Extension inputs:
  - P: Shiller S&P price -> FMP SPY price-only (data/spy_daily.parquet),
       ratio-spliced at 2023-09.
  - E: Shiller earnings -> multpl.com S&P 500 TTM EPS by month (scraped),
       ratio-spliced at 2023-06; forward-filled at the very tail.
  - DIVFACTOR (TR/P): Shiller -> (SPY TR / SPY price-only) monthly,
       from data/taa_prices.csv and data/spy_daily.parquet.

Validation of the construction (see strategy_rtrc.py docstring):
  - ADF test: RTRC p ~= 0.01 (level-stationary) vs CAPE p ~= 0.10
    (unit root) — reproduces the paper's time-series claim.
  - 1901Q1-2019Q4 timing diagnostic (S&P TR vs 10y-Treasury TR from
    Shiller GS10, quarterly signals, 1m lag): the RTRC > 1.5 / < 1.0
    hysteresis filter is directionally consistent with the paper
    (+79% terminal wealth) but does not reproduce its magnitude
    (ours ~0.96x); the paper's exact filters are paywalled.

Output: data/rtrc_cache.csv with columns date (month-end), TRCAPE, RTRC.
First valid RTRC: 1891-01 (needs 120 months of TRCAPE history for a
stable expanding mean).

Dependencies (fail loudly naming the manual step if missing):
  - network: http://www.econ.yale.edu/~shiller/data/ie_data.xls
             https://www.multpl.com/s-p-500-earnings/table/by-month
  - data/spy_daily.parquet   -> python3 data/pull_spy_daily.py
  - data/taa_prices.csv      (committed)

Usage:
    python3 data/build_rtrc_cache.py          # no-op if cache exists
    python3 data/build_rtrc_cache.py --force  # rebuild
"""

import argparse
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "rtrc_cache.csv")
SPY_DAILY = os.path.join(HERE, "spy_daily.parquet")
TAA_PRICES = os.path.join(HERE, "taa_prices.csv")

SHILLER_URL = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
EARN_URL = "https://www.multpl.com/s-p-500-earnings/table/by-month"
EARN_RE = re.compile(
    r'<tr class="(?:odd|even)">\s*<td>([A-Za-z]+ \d{1,2}, \d{4})</td>'
    r"\s*<td>\s*&#x2002;\s*\n([\d.]+)\n</td>"
)

TRCAPE_WIN = 120  # months of modified earnings in TR CAPE
RTRC_MINHIST = 120  # months of TRCAPE history before RTRC is valid
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _month_end(idx):
    return idx.to_period("M").to_timestamp("M")


def _load_shiller():
    """Load and parse Shiller ie_data.xls -> monthly P, D, E, TRCAPE.

    Prefers a local copy before network download (Yale GET often times out):
      1. $TAA_DATA_DIR/data/ie_data.xls and $TAA_DATA_DIR/ie_data.xls
      2. data/ie_data.xls next to this builder
      3. network SHILLER_URL
    Local file must exist and be >100KB.
    """
    import numpy as np
    import pandas as pd
    import xlrd

    candidates = []
    taa_data = os.environ.get("TAA_DATA_DIR") or ""
    if taa_data:
        candidates.append(os.path.join(taa_data, "data", "ie_data.xls"))
        candidates.append(os.path.join(taa_data, "ie_data.xls"))
    candidates.append(os.path.join(HERE, "ie_data.xls"))

    raw = None
    for path in candidates:
        if path and os.path.isfile(path) and os.path.getsize(path) > 100_000:
            with open(path, "rb") as f:
                raw = f.read()
            print(f"[build_rtrc_cache] Shiller ie_data.xls from local: {path}", flush=True)
            break
    if raw is None:
        try:
            print("[build_rtrc_cache] downloading Shiller ie_data.xls ...", flush=True)
            raw = _get(SHILLER_URL)
            print(f"[build_rtrc_cache] Shiller ie_data.xls from network: {SHILLER_URL}", flush=True)
        except Exception as e:
            raise RuntimeError(
                f"[build_rtrc_cache] could not download Shiller ie_data.xls from "
                f"{SHILLER_URL} ({type(e).__name__}: {e}). Manual step: download "
                f"it in a browser and place it at data/ie_data.xls (or under "
                f"$TAA_DATA_DIR), then re-run with --force."
            ) from e
    wb = xlrd.open_workbook(file_contents=raw)
    sh = wb.sheet_by_name("Data")
    rows = []
    for r in range(8, sh.nrows):
        try:
            dstr = str(sh.cell_value(r, 0)).strip()
            if not dstr or "." not in dstr:
                continue
            yy, mm = dstr.split(".")
            # NOTE (Oct 2026 fix): Shiller writes October as "YYYY.1" but
            # January as "YYYY.01", so the raw month string is ambiguous
            # ("1" = October, "01" = January). The sheet is chronological
            # monthly with no gaps, so calendar months are assigned
            # SEQUENTIALLY from the first row instead of trusting the raw
            # month string. (The old parse mapped every October onto
            # January and then deduped it away: 152 Octobers silently lost
            # and every January row holding October's values.)
            yy = int(yy)

            def num(c, r=r):
                v = sh.cell_value(r, c)
                return float(v) if isinstance(v, (int, float)) else np.nan

            rows.append((yy, num(1), num(2), num(3), num(14)))
        except Exception:
            break
    if not rows:
        raise RuntimeError(
            "[build_rtrc_cache] ie_data.xls parse produced no rows; the spreadsheet layout may have changed."
        )
    start = pd.Timestamp(rows[0][0], 1, 1) + pd.offsets.MonthEnd(0)
    dates = pd.date_range(start, periods=len(rows), freq="ME")
    # NOTE: Shiller's Yale ie_data.xls genuinely ends 2023-09 (stale by
    # years); the extension logic below carries P/E/DIVFACTOR to the
    # present, so no staleness guard here.
    df = pd.DataFrame(
        [(P, D, E, T) for _, P, D, E, T in rows], index=dates, columns=["P", "D", "E", "TRCAPE"]
    ).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    if len(df) < 1000 or df["TRCAPE"].notna().sum() < 1000:
        raise RuntimeError(
            "[build_rtrc_cache] ie_data.xls parse produced too few rows; "
            "the spreadsheet layout may have changed. Manual step: inspect "
            f"{SHILLER_URL} and update the column indices in this builder."
        )
    return df


def _load_multpl_earnings():
    """Scrape multpl S&P 500 TTM EPS by month -> month-end Series."""
    import pandas as pd

    try:
        html = _get(EARN_URL).decode("utf-8", "ignore")
    except Exception as e:
        raise RuntimeError(
            f"[build_rtrc_cache] could not fetch {EARN_URL} "
            f"({type(e).__name__}: {e}). Manual step: open the URL in a "
            "browser, copy the S&P 500 Earnings by-month table, and extend "
            "the E series manually."
        ) from e
    rows = EARN_RE.findall(html)
    if len(rows) < 100:
        raise RuntimeError(
            "[build_rtrc_cache] multpl earnings parse found only "
            f"{len(rows)} rows (expected ~1800+); page layout may have "
            "changed. Manual step: copy the table by hand."
        )
    s = pd.Series({pd.to_datetime(d): float(v) for d, v in rows}).sort_index()
    s.index = _month_end(s.index)
    return s.groupby(level=0).last()


def main(force=False):
    import numpy as np
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[build_rtrc_cache] {OUT} exists; nothing to do. Use --force to rebuild.")
        return 0

    # Self-sufficient: build inputs via their registered builders instead of
    # demanding manual steps. Both have builders in data/ensure_cache.py.
    from ensure_cache import ensure_cache

    ensure_cache("spy_daily.parquet")
    ensure_cache("taa_prices.csv")

    sh = _load_shiller()
    P = sh["P"].astype(float)
    D = sh["D"].astype(float)
    E = sh["E"].astype(float)
    TRCAPE_shiller = sh["TRCAPE"].astype(float)
    last_sh = P.dropna().index.max()  # 2023-09-30
    print(
        f"[build_rtrc_cache] Shiller data through {last_sh.date()}; "
        f"TRCAPE valid from {TRCAPE_shiller.dropna().index.min().date()}",
        flush=True,
    )

    # --- Extension inputs ------------------------------------------------
    # P: Shiller -> SPY price-only (FMP, split-adjusted), ratio-spliced
    spy_px = pd.read_parquet(SPY_DAILY)["close"].astype(float)
    spy_px.index = _month_end(spy_px.index)
    spy_px = spy_px.groupby(level=0).last()
    jpx = spy_px.asof(last_sh)
    P_ext = P.copy()
    for me in spy_px.index[spy_px.index > last_sh]:
        P_ext.loc[me] = P.loc[last_sh] * spy_px.loc[me] / jpx

    # E: Shiller -> multpl TTM EPS, ratio-spliced at last Shiller E
    print("[build_rtrc_cache] scraping multpl S&P 500 earnings ...", flush=True)
    me_earn = _load_multpl_earnings()
    last_e = E.dropna().index.max()  # 2023-06-30
    ratio_e = E.loc[last_e] / me_earn.asof(last_e)
    print(f"[build_rtrc_cache] earnings splice ratio (Shiller/multpl): {ratio_e:.4f} at {last_e.date()}", flush=True)
    E_ext = E.copy()
    me_ff = me_earn.ffill()
    for me in me_ff.index[me_ff.index > last_e]:
        E_ext.loc[me] = me_ff.loc[me] * ratio_e
    E_ext = E_ext.sort_index()

    # DIVFACTOR (TR/P): Shiller -> (SPY TR / SPY price-only)
    price_ret = P / P.shift(1)
    tr_ret_sh = price_ret + (D / 12.0) / P.shift(1)
    # NOTE (Oct 2026 fix): price_ret / tr_ret_sh are already GROSS returns
    # (1+r); the TR/P monthly factor is their ratio, not (1+tr)/(1+pr)
    # (the latter halves the dividend accrual).
    div_ratio = (tr_ret_sh / price_ret).dropna()
    divfactor = div_ratio.cumprod()
    divfactor = divfactor / divfactor.iloc[0]
    divfactor = pd.concat(
        [pd.Series([1.0], index=[divfactor.index.min() - pd.offsets.MonthEnd(1)]), divfactor]
    ).sort_index()
    taa = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[["SPY"]]
    taa.index = _month_end(taa.index)
    spy_tr = taa["SPY"].astype(float).groupby(level=0).last()
    last_df = divfactor.index.max()
    prev = divfactor.iloc[-1]
    ext_idx = spy_tr.index.intersection(spy_px.index)
    ext_idx = ext_idx[ext_idx > last_df].sort_values()
    ext_vals = {}
    for me in ext_idx:
        tr_r = spy_tr.loc[me] / spy_tr.shift(1).loc[me]
        px_r = spy_px.loc[me] / spy_px.shift(1).loc[me]
        if not (np.isfinite(tr_r) and np.isfinite(px_r) and px_r != 0):
            continue
        prev = prev * (tr_r / px_r)
        ext_vals[me] = prev
    divfactor = pd.concat([divfactor, pd.Series(ext_vals)]).sort_index()
    divfactor = divfactor[~divfactor.index.duplicated(keep="last")]

    # --- Reimplemented TRCAPE over the full spliced history ---------------
    # W: total-return wealth from $1 in 1871-01
    P0 = P_ext.iloc[0]
    W = divfactor.reindex(P_ext.index).ffill() * P_ext / P0
    P1876 = P_ext.asof("1876-01-31")
    C = W / (P_ext / P1876)
    Emod = E_ext.reindex(P_ext.index).ffill() * C
    myTRCAPE = W / Emod.rolling(TRCAPE_WIN).mean()

    # Validate against Shiller's published TRCAPE on overlap
    ov = pd.concat([myTRCAPE, TRCAPE_shiller], axis=1, join="inner").dropna()
    corr = ov.iloc[:, 0].corr(ov.iloc[:, 1])
    print(f"[build_rtrc_cache] reimplementation vs Shiller TRCAPE: corr = {corr:.4f} over {len(ov)} months", flush=True)
    if corr < 0.90:
        raise RuntimeError(
            "[build_rtrc_cache] reimplemented TRCAPE correlates only "
            f"{corr:.2f} with Shiller's published TRCAPE (need >= 0.90). "
            "Manual step: inspect the TRCAPE formula in this builder."
        )

    # Splice: Shiller's TRCAPE where available, extension after (ratio-spliced)
    junction = TRCAPE_shiller.dropna().index.max()
    splice_ratio = TRCAPE_shiller.loc[junction] / myTRCAPE.loc[junction]
    TRCAPE = TRCAPE_shiller.copy()
    for me in myTRCAPE.index[myTRCAPE.index > junction]:
        TRCAPE.loc[me] = myTRCAPE.loc[me] * splice_ratio
    TRCAPE = TRCAPE.sort_index()
    print(
        f"[build_rtrc_cache] TRCAPE spliced at {junction.date()} "
        f"(ratio {splice_ratio:.4f}); extends to {TRCAPE.index.max().date()}",
        flush=True,
    )

    # --- RTRC: TRCAPE / expanding mean ------------------------------------
    n_hist = TRCAPE.notna().cumsum()
    RTRC = TRCAPE / TRCAPE.expanding().mean()
    RTRC[n_hist < RTRC_MINHIST] = np.nan

    out = pd.DataFrame({"TRCAPE": TRCAPE, "RTRC": RTRC})
    out.index.name = "date"
    if out.empty or out["RTRC"].dropna().empty:
        raise SystemExit("[build_rtrc_cache] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    v = RTRC.dropna()
    print(
        f"[build_rtrc_cache] wrote {OUT}: {len(out)} months; RTRC valid "
        f"{v.index.min().date()} -> {v.index.max().date()} "
        f"(median {v.median():.3f})."
    )
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    sys.exit(main(force=ap.parse_args().force))
