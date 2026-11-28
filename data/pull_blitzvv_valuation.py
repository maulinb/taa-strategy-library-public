#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build data/blitzvv_valuation.csv: monthly value-score panel for
strategy_blitzvv.py (Blitz & Van Vliet 2008, GTAA value/momentum).

For each of the 12 GTAA assets and each month-end m, the value score is

    value_score(m) = yield(m) - local_riskfree(m) - hurdle

exactly as in Blitz & Van Vliet (2008), Exhibit 3:
  - equities: trailing earnings yield (E/P); bonds: yield-to-maturity
    (= term premium after subtracting the local risk-free rate);
  - fixed structural hurdles: govt bonds -1pp, IG -2pp, HY -6pp,
    EM equity -1pp, REITs -2pp;
  - cash (risk-free): 1M LIBOR - US 1M LIBOR = 0.0 always.

PUBLIC-DATA PROXIES (documented; see strategy_blitzvv.py "Our deviations"):
  P1  US large-cap E/P: Shiller trailing-12m earnings yield from
      data/erp_inputs.csv (concept = paper's Datastream trailing E/P).
  P2  US mid-cap / UK / Japan / EM equities: no public monthly E/P history
      exists -> trailing-12m DIVIDEND yield (D/P) from ETF distributions
      (yfinance), LABELED substitution B1. Paper used E/P (D/P only for
      REITs). Ranking-only signal; D/P preserves the yield-value ordering.
  P3  US REITs: trailing-12m D/P (paper used D/P too - no substitution).
  P4  Bond YTMs from FRED: US Treasuries = DGS10 (10y); US IG = (AAA+BAA)/2
      (Moody's seasoned yields); US HY = BAMLH0A0HYM2 OAS + DGS10
      (OAS from data/bamlh0a0hym2_full.csv, full history via Farinelli
      mirror); German govt = IRLTLT01DEM156N (10y); Japan govt =
      IRLTLT01JPM156N (10y).
  P5  Local risk-free: paper used 1M LIBOR -> 3m T-bill/interbank proxies:
      US = DTB3, UK = IR3TIB01GBM156N, Germany = IR3TIB01DEM156N,
      Japan = IR3TIB01JPM156N (starts 2002-04; fine for our window).
  P6  D/P denominator uses UNADJUSTED month-end closes (yfinance,
      auto_adjust=False); taa_prices.csv is dividend-adjusted and would
      overstate D/P.

PIT discipline:
  - FRED daily series -> last observation of the month (FRED-MD convention,
    same as data/pull_fred_cache.py); monthly OECD series -> that month's
    observation. DATA-VINTAGE CAVEAT: fredgraph serves revised values.
  - Dividends: ex-dates in (m-12m, m] only; price at last trading day of m.
  - Shiller E/P: mild 1-2m earnings-interpolation lookahead (documented in
    strategy_erptiming.py); used as-published at month-end.

Output: data/blitzvv_valuation.csv with columns:
  date (month-end), then per asset <ASSET>_yield, <ASSET>_rf, <ASSET>_score
  in decimals. Assets: us_large, us_mid, reit, uk, japan, em, ust, ig, hy,
  de_govt, jp_govt, cash.

Usage:
    python3 data/pull_blitzvv_valuation.py           # no-op if cache exists
    python3 data/pull_blitzvv_valuation.py --force   # rebuild
"""

import io
import os
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(HERE, "blitzvv_valuation.csv")
DIV_CACHE = os.path.join(HERE, "blitzvv_dividends.csv")
ERP_PATH = os.path.join(HERE, "erp_inputs.csv")
HY_OAS_PATH = os.path.join(HERE, "bamlh0a0hym2_full.csv")

DP_TICKERS = ["MDY", "VNQ", "EWU", "EWJ", "EEM"]  # need trailing D/P

FRED_MONTHLY = [  # monthly OECD/FRED series (observation = that month)
    "IRLTLT01DEM156N",  # German 10y govt yield
    "IRLTLT01JPM156N",  # Japan 10y govt yield
    "IR3TIB01GBM156N",  # UK 3m interbank
    "IR3TIB01DEM156N",  # German 3m interbank
    "IR3TIB01JPM156N",  # Japan 3m interbank
    "AAA",  # Moody's Aaa corporate
    "BAA",  # Moody's Baa corporate
]
FRED_DAILY = ["DGS10", "DTB3"]  # -> last observation of month


def fetch_fred(sid):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)  # default UA: custom UAs get throttled
    with urllib.request.urlopen(req, timeout=60) as r:
        txt = r.read().decode("utf-8", errors="replace")
    df = pd.read_csv(io.StringIO(txt), parse_dates=["observation_date"])
    df = df.replace(".", np.nan)
    df[sid] = pd.to_numeric(df[sid], errors="coerce")
    df = df.dropna(subset=[sid]).set_index("observation_date").sort_index()
    return df[sid]


def load_dividends(force=False):
    """Trailing-12m dividend sums need raw ex-date dividends per ETF."""
    if os.path.exists(DIV_CACHE) and not force:
        d = pd.read_csv(DIV_CACHE, parse_dates=["date"])
        print(f"  dividends: loaded cache {DIV_CACHE} ({len(d)} rows)")
        return d
    import yfinance as yf

    rows = []
    for t in DP_TICKERS:
        divs = yf.Ticker(t).dividends
        if divs is None or len(divs) == 0:
            raise SystemExit(f"[pull_blitzvv_valuation] no dividends for {t}; not writing a partial dividends cache.")
        for dt, amt in divs.items():
            rows.append({"symbol": t, "date": pd.Timestamp(dt).date(), "dividend": float(amt)})
        print(f"  dividends: {t} {len(divs)} payments")
    d = pd.DataFrame(rows)
    if d.empty:
        raise SystemExit("[pull_blitzvv_valuation] empty dividends; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(d, DIV_CACHE, index=False)
    print(f"  dividends: wrote {DIV_CACHE}")
    return d


def load_unadj_closes():
    import yfinance as yf

    px = yf.download(DP_TICKERS, start="1990-01-01", auto_adjust=False, progress=False)["Close"]
    return px


def main():
    force = "--force" in sys.argv
    if os.path.exists(OUT_PATH) and not force:
        print(f"[no-op] {OUT_PATH} exists (use --force to rebuild)")
        return 0

    # ---- 0. Self-sufficient: ensure input caches for direct invocation ----
    from ensure_cache import ensure_cache

    ensure_cache("bamlh0a0hym2_full.csv")
    ensure_cache("erp_inputs.csv")

    # ---- 1. FRED yields / risk-free rates ----
    fred = {}
    for sid in FRED_MONTHLY:
        s = fetch_fred(sid) / 100.0
        # monthly OECD series: index to month-end
        s.index = s.index + pd.offsets.MonthEnd(0)
        fred[sid] = s
        print(f"  FRED {sid}: {s.index[0].date()} -> {s.index[-1].date()}")
    for sid in FRED_DAILY:
        s = fetch_fred(sid) / 100.0
        me = s.groupby(s.index.to_period("M")).tail(1)
        me.index = me.index + pd.offsets.MonthEnd(0)
        fred[sid] = me
        print(f"  FRED {sid}: {me.index[0].date()} -> {me.index[-1].date()}")

    dgs10 = fred["DGS10"]
    dtb3 = fred["DTB3"]
    ig_ytm = (fred["AAA"] + fred["BAA"]) / 2.0

    # ---- 2. HY YTM = OAS + 10y Treasury ----
    oas = pd.read_csv(HY_OAS_PATH, parse_dates=["DATE"]).set_index("DATE")
    oas = oas["BAMLH0A0HYM2"] / 100.0
    oas.index = oas.index + pd.offsets.MonthEnd(0)
    oas = oas.groupby(oas.index).last()  # last obs of month (FRED-MD)
    hy_ytm = (oas + dgs10).dropna()
    print(f"  HY YTM: {hy_ytm.index[0].date()} -> {hy_ytm.index[-1].date()}")

    # ---- 3. US large-cap trailing E/P (Shiller splice, manual cache) ----
    if not os.path.exists(ERP_PATH):
        raise RuntimeError(
            f"Missing {ERP_PATH}: multi-source Shiller/multpl splice is "
            "manual-only (see data/ensure_cache.py MANUAL_STEPS). Rebuild by "
            "hand, then re-run this script."
        )
    erp = pd.read_csv(ERP_PATH, parse_dates=["date"]).set_index("date")
    us_ep = erp["ey"].dropna()
    us_ep.index = us_ep.index + pd.offsets.MonthEnd(0)
    print(f"  US large E/P: {us_ep.index[0].date()} -> {us_ep.index[-1].date()}")

    # ---- 4. Trailing-12m D/P for MDY/VNQ/EWU/EWJ/EEM ----
    divs = load_dividends(force=force)
    divs["date"] = pd.to_datetime(divs["date"])
    unadj = load_unadj_closes()
    month_ends = unadj.groupby(unadj.index.to_period("M")).tail(1).index
    month_ends = month_ends + pd.offsets.MonthEnd(0)
    dp = {}
    for t in DP_TICKERS:
        d = divs[divs["symbol"] == t].set_index("date")["dividend"].sort_index()
        px_m = unadj[t].groupby(unadj[t].index.to_period("M")).tail(1)
        px_m.index = px_m.index + pd.offsets.MonthEnd(0)
        first_px = unadj[t].dropna().index[0]
        # no D/P before 12m of price history (else partial-year divs
        # understate the yield, e.g. VNQ's first months)
        valid_from = (first_px + pd.DateOffset(months=12)).to_period("M").to_timestamp("M")
        vals = {}
        for me in px_m.index:
            if me < valid_from:
                vals[me] = np.nan
                continue
            lo = me - pd.DateOffset(months=12)
            trailing = d[(d.index > lo) & (d.index <= me)].sum()
            p = px_m.loc[me]
            vals[me] = trailing / p if p > 0 else np.nan
        dp[t] = pd.Series(vals).sort_index()
        s = dp[t].dropna()
        print(f"  D/P {t}: {s.index[0].date()} -> {s.index[-1].date()}")

    # ---- 5. Assemble panel ----
    idx = pd.DatetimeIndex(sorted(set(us_ep.index) | set(dgs10.index)))
    # yield, rf, hurdle per asset
    spec = {
        "us_large": (us_ep, dtb3, 0.00),
        "us_mid": (dp["MDY"], dtb3, 0.00),
        "reit": (dp["VNQ"], dtb3, 0.02),
        "uk": (dp["EWU"], fred["IR3TIB01GBM156N"], 0.00),
        "japan": (dp["EWJ"], fred["IR3TIB01JPM156N"], 0.00),
        "em": (dp["EEM"], dtb3, 0.01),
        "ust": (dgs10, dtb3, 0.01),
        "ig": (ig_ytm, dtb3, 0.02),
        "hy": (hy_ytm, dtb3, 0.06),
        "de_govt": (fred["IRLTLT01DEM156N"], fred["IR3TIB01DEM156N"], 0.01),
        "jp_govt": (fred["IRLTLT01JPM156N"], fred["IR3TIB01JPM156N"], 0.01),
    }
    out = pd.DataFrame(index=idx)
    out.index.name = "date"
    for asset, (yld, rf, hurdle) in spec.items():
        y = yld.reindex(idx)
        r = rf.reindex(idx).ffill()
        out[f"{asset}_yield"] = y
        out[f"{asset}_rf"] = r
        out[f"{asset}_score"] = y - r - hurdle
    out["cash_yield"] = dtb3.reindex(idx).ffill()
    out["cash_rf"] = out["cash_yield"]
    out["cash_score"] = 0.0  # paper Exhibit 3: 1M LIBOR - US 1M LIBOR = 0
    if out.empty:
        raise SystemExit("[pull_blitzvv_valuation] empty valuation panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT_PATH)
    print(f"Wrote {OUT_PATH} ({len(out)} months, {out.index[0].date()} -> {out.index[-1].date()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
