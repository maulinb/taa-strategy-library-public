#!/usr/bin/env python3
"""Build the Dahlquist & Hasseltoft (2020) country-economic-momentum caches.

Writes TWO files (one builder, both registered in data/ensure_cache.py):
  1. data/countrymom_macro.csv -- monthly OECD MEI levels for the five
     fundamental variables (IP, retail sales, unemployment, CPI, PPI)
     for the G10 currency universe.
  2. data/countrymom_fx.csv -- monthly FX panel for the same universe:
     month-end spot (USD per foreign) with the DEM spliced to EUR
     pre-1999, and 3-month interest rates (CIP proxy for 1-month forward
     discounts) with the DEM rate pre-1999 and a Japan T-bill splice
     pre-2002.

WHY DBnomics FOR THE MACRO LEG (not FRED):
  FRED mirrors OECD MEI only partially and under mixed vintage IDs, which
  was verified series-by-series on 2026-10-27:
    - No monthly industrial production for AUS / NZL / CHE on FRED
      (AUS/NZL publish IP quarterly only; CHE has no *PROINDMISMEI id).
    - No usable retail-trade index IDs found for any country (only
      growth-rate variants resolve, e.g. DEUSLRTTO01GYSAM).
    - PPI index IDs resolve only to frozen vintages (DEUPPDMMINMEI
      ends 2022-12).
    - EA19 has no CPI and no unemployment series in MEI at all.
  DBnomics serves the COMPLETE OECD MEI under one stable key scheme
  (LOCATION.SUBJECT.MEASURE.FREQUENCY), monthly + quarterly, from the
  identical underlying dataset (OECD Main Economic Indicators). The
  macro leg is therefore pulled from DBnomics; FRED remains the source
  for every FX leg (repo convention: fredgraph.csv, DEFAULT urllib
  User-Agent -- FRED slow-lorises custom UAs; see data/pull_fredmd.py).

UNIVERSE (paper Appendix Table 1, G10):
  AUD, CAD, EUR, JPY, NZD, NOK, SEK, CHF, GBP (USD is the home
  currency / numeraire and is not traded). The EUR leg is Germany
  (DEU) through 1998-12 and the euro area (EA19) from 1999-01, exactly
  as in the paper ("Before January 1, 1999, Germany is used in G10").

SERIES (OECD MEI subjects; index 2015=100 unless noted):
  IP  PRINTO01.IXOBSA   production of total industry, s.a. index
  RS  SLRTTO01.IXOBSA   retail trade, total, volume, s.a. index
  UN  LRHUTTTT.STSA     harmonised unemployment rate, s.a. (%)
  CPI CPALTT01.IXOB     consumer prices, all items, index (n.s.a.)
  PPI PIEAMP02.IXOB     producer prices, manufacturing, domestic, index
  Quarterly-only in MEI (paper's own handling: "quarterly data (with
  repeated values)"): AUS + NZL for IP/RS/CPI/PPI; NZL + CHE for UN.
  They are expanded to monthly by repeating the quarterly value across
  its three months. EA19 has NO unemployment series in MEI and NO CPI
  series in MEI, so (paper-faithful: "use all available fundamental
  variables at a particular point in time"):
    S1 EUR CPI = Eurostat HICP via FRED (CP0000EZ19M086NEST, monthly,
       1996-12 -> present) -- the standard euro-area CPI.
    S4 EUR activity index = IP + retail only (no unemployment leg).
  All other cells are the MEI series themselves; nothing is proxied.
  (S4 detail: the EUR activity index uses German unemployment through
  1998-12 while the leg is Germany, and IP + retail only from 1999.)

FX LEG (paper excess return is forward-based; no free forward history
exists, so the repo's CIP proxy is used, exactly as in
data/pull_fx_g10.py and research/sandbox/sandbox_strategy_fxmvfactors.py):
  rx_{c,m} = dlog(spot_m) + (r_{c,m-1} - r_{US,m-1}) / 1200
  with r the 3-month interbank rate (% p.a.). Documented splices:
    S2 JPY 3m rate: IMF IFS Japan 3m T-bill (FRED INTGSTJPM193N,
       1955-04 -> 2017-06) spliced to the MEI 3m interbank rate
       (IR3TIB01JPM156N) from 2002-04, when the MEI series starts.
       T-bill vs interbank spreads are small (<~50bp) vs the
       1980s-90s JPY rate level (4-8%).
    S3 CHF 3m rate: MEI series (IR3TIB01CHM156N) starts 1999-07; no
       free earlier CHF 3m series was found (SNB CHF LIBOR history
       is portal-only). CHF therefore ENTERS the strategy only in
       1999-07. Its macro signal exists from 1976 but is unused
       before the rate exists -- a data limitation, stated loud.
  Spot: repo cache fx_g10_spot_daily.csv (FRED DEX daily) month-end;
  EUR pre-1999 = DEM via FRED EXGEUS (DEM per USD, monthly, inverted).
  EUR rate pre-1999 = DEM 3m interbank (FRED IR3TIB01DEM156N).

Failure mode: LOUD. Any required series that returns no data, fails
its sanity band, or is shorter than its documented minimum raises
RuntimeError naming the series and the manual step. Nothing is
silently substituted or dropped (except S1/S2/S3/S4 above, which are
the documented, explicit substitutions).

Usage:
    python3 data/pull_countrymom_macro.py            # build if missing
    python3 data/pull_countrymom_macro.py --force    # rebuild
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
DATA_DIR = HERE
MACRO_CSV = os.path.join(DATA_DIR, "countrymom_macro.csv")
FX_CSV = os.path.join(DATA_DIR, "countrymom_fx.csv")

DBNOMICS = "https://api.db.nomics.world/v22/series/OECD/MEI"
FREDGRAPH = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"

# ---------------------------------------------------------------------------
# Macro series map: currency -> MEI location; var -> (subject, measures to
# try in order, monthly-first then quarterly fallback).
# ---------------------------------------------------------------------------
LOC = {
    "AUD": "AUS",
    "CAD": "CAN",
    "DEU": "DEU",
    "EUR": "EA19",
    "JPY": "JPN",
    "NZD": "NZL",
    "NOK": "NOR",
    "SEK": "SWE",
    "CHF": "CHE",
    "GBP": "GBR",
}
CCYS = ["AUD", "CAD", "DEU", "EUR", "JPY", "NZD", "NOK", "SEK", "CHF", "GBP"]

VAR_SPECS = {
    # var: (subject, [monthly measures in try-order], [quarterly measures])
    "IP": ("PRINTO01", ["IXOBSA", "IXOB"], ["IXOBSA", "IXOB"]),
    "RS": ("SLRTTO01", ["IXOBSA", "IXOB"], ["IXOBSA", "IXOB"]),
    "UN": ("LRHUTTTT", ["STSA", "ST"], ["STSA", "ST"]),
    "CPI": ("CPALTT01", ["IXOB", "IXOBSA"], ["IXOB", "IXOBSA"]),
    "PPI": ("PIEAMP02", ["IXOB"], ["IXOB"]),
}

# Minimum observations for a series to be accepted (10y monthly / 40q
# expanded to 120 monthly rows).
MIN_OBS_MONTHLY = 120
MIN_OBS_QUARTERLY = 40

# FRED ids for the FX leg + EUR HICP.
FRED_EUR_HICP = "CP0000EZ19M086NEST"  # S1
FRED_DEM_SPOT = "EXGEUS"  # DEM per USD, monthly
FRED_DEM_RATE = "IR3TIB01DEM156N"  # DEM 3m interbank, % p.a.
FRED_JPY_TBILL = "INTGSTJPM193N"  # S2: Japan 3m T-bill, % p.a.

# Plausibility bands for month-end spot (USD per foreign) and rates.
SPOT_BAND = {
    "AUD": (0.40, 1.20),
    "CAD": (0.55, 1.10),
    "EUR": (0.50, 2.00),
    "JPY": (0.004, 0.020),
    "NZD": (0.30, 1.60),
    "NOK": (0.085, 0.220),
    "SEK": (0.080, 0.200),
    "CHF": (0.40, 1.60),
    "GBP": (0.90, 2.60),
}
RATE_BAND = (-5.0, 30.0)


# ---------------------------------------------------------------------------
# Fetch helpers (default UA for FRED -- see module docstring; DBnomics
# needs no key). Retry with backoff, then fail loudly.
# ---------------------------------------------------------------------------
def _fetch_json(url, tries=3):
    last = None
    for a in range(tries):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            # 404 = series does not exist in this dataset: do NOT retry,
            # the caller falls through to the next candidate key.
            if e.code == 404:
                raise RuntimeError(f"DBnomics 404 (no such series): {url}") from e
            last = f"HTTPError {e.code}: {str(e)[:140]}"
            time.sleep(5 * (a + 1))
        except Exception as e:  # noqa: BLE001 - retry then raise
            last = f"{type(e).__name__}: {str(e)[:140]}"
            time.sleep(5 * (a + 1))
    raise RuntimeError(f"DBnomics fetch failed for {url}: {last}")


def _fetch_fred(series_id, tries=3):
    url = FREDGRAPH.format(series_id)
    last = None
    for a in range(tries):
        try:
            # NOTE: default UA -- FRED slow-lorises custom UAs.
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=90) as r:
                df = pd.read_csv(r, index_col=0, parse_dates=True)
            s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
            if len(s) > 10:
                return s.sort_index()
            last = f"too few rows ({len(s)})"
        except Exception as e:  # noqa: BLE001 - retry then raise
            last = f"{type(e).__name__}: {str(e)[:140]}"
            time.sleep(5 * (a + 1))
    raise RuntimeError(f"FRED download failed for {series_id}: {last}")


# ---------------------------------------------------------------------------
# Macro leg (DBnomics OECD MEI + FRED HICP for EUR CPI)
# ---------------------------------------------------------------------------
def _dbnomics_series(code):
    """One MEI series -> monthly PeriodIndex Series (quarterly repeated)."""
    url = f"{DBNOMICS}/{code}?format=json&observations=1"
    d = _fetch_json(url)
    docs = d["series"]["docs"]
    if not docs:
        raise RuntimeError(f"DBnomics: no series returned for {code}")
    doc = docs[0]
    periods = doc.get("period", [])
    values = doc.get("value", [])
    pairs = []
    for p, v in zip(periods, values, strict=True):
        if v is None:
            continue
        try:
            fv = float(v)  # DBnomics encodes gaps as the string 'NA'
        except (TypeError, ValueError):
            continue
        pairs.append((p, fv))
    if not pairs:
        raise RuntimeError(f"DBnomics: series {code} has no observations")
    idx, vals = [], []
    for p, v in pairs:
        if "-Q" in p:  # quarterly: repeat across its three months
            y, q = p.split("-Q")
            m0 = (int(q) - 1) * 3 + 1
            for m in range(m0, m0 + 3):
                idx.append(pd.Period(year=int(y), month=m, freq="M"))
                vals.append(float(v))
        else:
            y, m = p.split("-")
            idx.append(pd.Period(year=int(y), month=int(m), freq="M"))
            vals.append(float(v))
    s = pd.Series(vals, index=pd.PeriodIndex(idx, freq="M"))
    return s[~s.index.duplicated(keep="last")].sort_index()


def _resolve_macro(ccy, var):
    """Fetch one (ccy, var) macro level series; monthly preferred."""
    loc = LOC[ccy]
    subj, m_meas, q_meas = VAR_SPECS[var]
    for meas in m_meas:
        code = f"{loc}.{subj}.{meas}.M"
        try:
            s = _dbnomics_series(code)
            if len(s) >= MIN_OBS_MONTHLY:
                return s, code
            print(f"  [warn] {code}: only {len(s)} obs, trying quarterly", flush=True)
        except RuntimeError as e:
            print(f"  [info] {code} unavailable ({str(e)[:80]}); trying next", flush=True)
    for meas in q_meas:
        code = f"{loc}.{subj}.{meas}.Q"
        try:
            s = _dbnomics_series(code)
            if len(s) >= MIN_OBS_QUARTERLY * 3:  # expanded to months
                return s, code
        except RuntimeError as e:
            print(f"  [info] {code} unavailable ({str(e)[:80]}); trying next", flush=True)
    raise RuntimeError(
        f"MACRO GAP: no usable OECD MEI series for {ccy}/{var} "
        f"(subject {subj}). Manual step: find the series in OECD MEI "
        f"(https://data-explorer.oecd.org/) and add its DBnomics key to "
        f"VAR_SPECS in data/pull_countrymom_macro.py; refusing to write "
        f"a cache with a silently missing variable."
    )


def build_macro():
    frames, used = {}, {}
    for ccy in CCYS:
        for var in ["IP", "RS", "UN", "CPI", "PPI"]:
            if ccy == "EUR" and var == "UN":
                # S4: no EA19 unemployment in MEI -- no EUR_UN column;
                # the strategy splices DEU_UN through 1998-12, so the
                # EUR activity index is IP+RS only from 1999.
                print(
                    "  EUR/UN: S4 -- no EA19 unemployment in MEI; no EUR_UN column (DEU_UN used through 1998-12)",
                    flush=True,
                )
                continue
            if ccy == "EUR" and var == "CPI":
                # S1: euro-area CPI is HICP, via FRED.
                s = _fetch_fred(FRED_EUR_HICP)
                s.index = pd.to_datetime(s.index).to_period("M")
                s = s[~s.index.duplicated(keep="last")].sort_index()
                frames["EUR_CPI"] = s
                used["EUR_CPI"] = f"FRED:{FRED_EUR_HICP} (HICP, S1)"
                print(f"  EUR/CPI: FRED {FRED_EUR_HICP} {s.index[0]}..{s.index[-1]} n={len(s)}", flush=True)
                continue
            s, code = _resolve_macro(ccy, var)
            frames[f"{ccy}_{var}"] = s
            used[f"{ccy}_{var}"] = f"DBnomics:OECD/MEI/{code}"
            print(f"  {ccy}/{var}: {code} {s.index[0]}..{s.index[-1]} n={len(s)}", flush=True)
    macro = pd.DataFrame(frames).sort_index()
    # Sanity: index levels strictly positive; unemployment in (0, 30).
    for col in macro.columns:
        var = col.split("_")[1]
        if var in ("IP", "RS", "CPI", "PPI"):
            if (macro[col].dropna() <= 0).any():
                raise RuntimeError(f"Sanity failed: {col} has non-positive index levels")
        if var == "UN":
            bad = macro[col].dropna()
            if ((bad <= 0) | (bad >= 30)).any():
                raise RuntimeError(f"Sanity failed: {col} unemployment outside (0, 30)")
    # Coverage report (also the honest window statement for the spec).
    print("MACRO COVERAGE (first / last / n months):", flush=True)
    for col in macro.columns:
        s = macro[col].dropna()
        print(f"  {col:8s} {s.index[0]} .. {s.index[-1]}  n={len(s)}", flush=True)
    return macro, used


# ---------------------------------------------------------------------------
# FX leg (repo caches + FRED splices)
# ---------------------------------------------------------------------------
def build_fx():
    spot_path = os.path.join(DATA_DIR, "fx_g10_spot_daily.csv")
    rates_path = os.path.join(DATA_DIR, "fx_g10_rates3m.csv")
    for p, builder in ((spot_path, "data/pull_fx_g10.py"), (rates_path, "data/pull_fx_g10.py")):
        if not os.path.exists(p):
            raise RuntimeError(
                f"FX INPUT MISSING: {p} not found. Manual step: run "
                f"python3 {builder} (or import data.ensure_cache and call "
                f"ensure_cache('{os.path.basename(p)}')) before rebuilding "
                f"the countrymom FX panel."
            )
    spot_d = pd.read_csv(spot_path, index_col=0, parse_dates=True)
    spot_d.index = pd.to_datetime(spot_d.index).astype("datetime64[ns]")
    spot_m = spot_d.resample("ME").last()
    spot_m.index = spot_m.index.to_period("M")

    rates = pd.read_csv(rates_path, index_col=0, parse_dates=True)
    rates.index = pd.to_datetime(rates.index).to_period("M")
    rates = rates[~rates.index.duplicated(keep="last")].sort_index()

    # DEM spot (EXGEUS, DEM per USD, monthly) -> USD per DEM, pre-1999.
    # Converted to EUR units at the irrevocable rate 1 EUR = 1.95583
    # DEM so the spliced EUR series has no unit jump at Jan 1999
    # (without the x1.95583 the Dec-1998 -> Jan-1999 log change would
    # read +64% instead of the true -2.9%).
    dem = _fetch_fred(FRED_DEM_SPOT)
    dem.index = pd.to_datetime(dem.index).to_period("M")
    dem = (1.0 / dem * 1.95583).sort_index()
    print(f"  DEM spot FRED {FRED_DEM_SPOT}: {dem.index[0]}..{dem.index[-1]} n={len(dem)}", flush=True)
    # DEM 3m rate, 1960 -> present.
    dem_r = _fetch_fred(FRED_DEM_RATE)
    dem_r.index = pd.to_datetime(dem_r.index).to_period("M")
    dem_r = dem_r[~dem_r.index.duplicated(keep="last")].sort_index()
    print(f"  DEM rate FRED {FRED_DEM_RATE}: {dem_r.index[0]}..{dem_r.index[-1]} n={len(dem_r)}", flush=True)
    # JPY T-bill splice (S2).
    jpy_tb = _fetch_fred(FRED_JPY_TBILL)
    jpy_tb.index = pd.to_datetime(jpy_tb.index).to_period("M")
    jpy_tb = jpy_tb[~jpy_tb.index.duplicated(keep="last")].sort_index()
    print(f"  JPY T-bill FRED {FRED_JPY_TBILL}: {jpy_tb.index[0]}..{jpy_tb.index[-1]} n={len(jpy_tb)}", flush=True)

    fx = {}
    for ccy in ["AUD", "CAD", "JPY", "NZD", "NOK", "SEK", "CHF", "GBP"]:
        fx[f"SPOT_{ccy}"] = spot_m[ccy]
    # EUR spot: DEM through 1998-12, EUR from 1999-01.
    eur = pd.concat(
        [dem[dem.index < pd.Period("1999-01", freq="M")], spot_m["EUR"][spot_m.index >= pd.Period("1999-01", freq="M")]]
    )
    fx["SPOT_EUR"] = eur.sort_index()
    for ccy in ["AUD", "CAD", "JPY", "NZD", "NOK", "SEK", "CHF", "GBP"]:
        fx[f"RATE_{ccy}"] = rates[ccy]
    # EUR rate: DEM through 1998-12, EZ from 1999-01.
    eur_r = pd.concat(
        [
            dem_r[dem_r.index < pd.Period("1999-01", freq="M")],
            rates["EUR"][rates.index >= pd.Period("1999-01", freq="M")],
        ]
    )
    fx["RATE_EUR"] = eur_r.sort_index()
    # JPY rate: T-bill splice (S2) before 2002-04, MEI interbank after.
    jpy_r = pd.concat(
        [
            jpy_tb[jpy_tb.index < pd.Period("2002-04", freq="M")],
            rates["JPY"][rates.index >= pd.Period("2002-04", freq="M")],
        ]
    )
    fx["RATE_JPY"] = jpy_r.sort_index()
    fx["RATE_USA"] = rates["USA"]
    panel = pd.DataFrame(fx).sort_index()
    # Sanity bands (loud failure, per pull_fx_g10.py).
    for ccy, (lo, hi) in SPOT_BAND.items():
        s = panel[f"SPOT_{ccy}"].dropna()
        med = float(s.median())
        if not (lo < med < hi):
            raise RuntimeError(f"Sanity failed: SPOT_{ccy} median {med:.4f} outside [{lo}, {hi}]")
    for col in panel.columns:
        if col.startswith("RATE_"):
            s = panel[col].dropna()
            med = float(s.median())
            if not (RATE_BAND[0] < med < RATE_BAND[1]):
                raise RuntimeError(f"Sanity failed: {col} median {med:.2f}% outside {RATE_BAND}")
    print("FX COVERAGE (first / last / n months):", flush=True)
    for col in panel.columns:
        s = panel[col].dropna()
        print(f"  {col:9s} {s.index[0]} .. {s.index[-1]}  n={len(s)}", flush=True)
    return panel


def _write_csv(df, path):
    out = df.copy()
    out.index = pd.PeriodIndex(out.index, freq="M")
    out.index = [p.strftime("%Y-%m-01") for p in out.index]
    out.index.name = "Date"
    tmp = path + ".tmp"
    out.to_csv(tmp)
    # Strict-parse verify, then atomic replace (repo JSON-write rule's
    # spirit: never leave a half-written live cache).
    chk = pd.read_csv(tmp, index_col=0, parse_dates=True)
    if chk.shape != out.shape or chk.isna().sum().sum() != out.isna().sum().sum():
        raise RuntimeError(f"Verify failed after writing {tmp}")
    os.replace(tmp, path)
    print(f"WROTE {path}  shape={out.shape}", flush=True)


def main(force=False):
    if (
        not force
        and os.path.exists(MACRO_CSV)
        and os.path.exists(FX_CSV)
        and os.path.getsize(MACRO_CSV) > 0
        and os.path.getsize(FX_CSV) > 0
    ):
        print("[pull_countrymom_macro] caches exist; use --force to rebuild")
        return
    print("[pull_countrymom_macro] building macro leg (DBnomics OECD MEI) ...", flush=True)
    macro, used = build_macro()
    print("[pull_countrymom_macro] building FX leg (repo caches + FRED) ...", flush=True)
    fx = build_fx()
    _write_csv(macro, MACRO_CSV)
    _write_csv(fx, FX_CSV)
    print("[pull_countrymom_macro] done. Series map:", flush=True)
    for k in sorted(used):
        print(f"  {k:8s} {used[k]}", flush=True)


if __name__ == "__main__":
    main(force="--force" in sys.argv)
