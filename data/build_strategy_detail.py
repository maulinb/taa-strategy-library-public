#!/usr/bin/env python3
"""Build data/library_strategy_detail.json — per-mode detail data for the
TAA Strategy Library web artifact (per-strategy detail pages).

One entry per column of data/equity_curves.parquet (346), with owning file,
mode, tickers, audit verdict, paper-map metadata, computed stats, and
month-end downsampled equity + drawdown series.

Usage: python3 data/build_strategy_detail.py
"""

import csv
import glob
import importlib
import inspect
import json
import math
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "library_strategy_detail.json")

sys.path.insert(0, REPO)
os.chdir(REPO)


TICKER_KEY_HINTS = (
    "ticker",
    "fund",
    "asset",
    "universe",
    "risky",
    "risk_",
    "cash",
    "offensive",
    "defensive",
    "equity",
    "bond",
    "holding",
    "security",
    "etf",
    "sleeve",
    "book",
    "ladder",
    "chain",
)
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-^=]*$")
NON_TICKERS = {"CASH", "NONE", "N/A", "NA"}


def _looks_like_ticker(s):
    return bool(TICKER_RE.match(s)) and len(s) <= 12 and s not in NON_TICKERS


def _extract_tickers_from_cfg(cfg):
    """Best-effort ticker list from a registry entry (varied key conventions)."""
    t = cfg.get("tickers")
    if isinstance(t, dict):
        vals = [str(v) for v in t.values()]
    elif isinstance(t, (list, tuple, set)):
        vals = [str(v) for v in t]
    else:
        vals = []
    if vals:
        return sorted({v for v in vals if _looks_like_ticker(v)})
    for alt in ("funds",):
        f = cfg.get(alt)
        if isinstance(f, (list, tuple, set)):
            vals = [str(v) for v in f]
            if vals:
                return sorted({v for v in vals if _looks_like_ticker(v)})
    out = set()
    for k, v in cfg.items():
        if not any(h in k.lower() for h in TICKER_KEY_HINTS):
            continue
        if isinstance(v, dict):
            # keys or values may be tickers (e.g. book {TQQQ: 0.3},
            # roles {cash: BIL})
            candidates = list(v.keys()) + list(v.values())
        elif isinstance(v, (list, tuple, set)):
            candidates = list(v)
        else:
            candidates = [v]
        for x in candidates:
            s = str(x).strip()
            if _looks_like_ticker(s):
                out.add(s)
    return sorted(out)


def _module_fallback_tickers(mod):
    """Module-level ALL_CAPS constants (e.g. RISKY_ASSETS, IVY_UNIVERSE)."""
    out = set()
    for name in dir(mod):
        if not (name.isupper() and any(h in name.lower() for h in TICKER_KEY_HINTS)):
            continue
        try:
            v = getattr(mod, name)
        except Exception:
            continue
        items = v.values() if isinstance(v, dict) else v if isinstance(v, (list, tuple)) else []
        for x in items:
            s = str(x).strip()
            if _looks_like_ticker(s):
                out.add(s)
    return sorted(out)


def load_registries():
    """Import every strategy_*.py safely; collect mode_key and class maps."""
    # SKIP_IMPORTS: modules whose import triggers slow network cache builds.
    # (strategy_insider -> FMP insider pull; no insider columns exist in the
    # equity curves, so nothing is lost.)
    SKIP_IMPORTS = {"strategy_insider"}
    mode_map = {}  # mode_key -> (file, tickers_list_or_None, registry_label)
    class_map = {}  # ClassName -> file
    file_default_tickers = {}  # file -> tickers of first registry entry seen
    file_fallback_tickers = {}  # file -> module-constant tickers (no registry)
    for f in sorted(glob.glob("strategy_*.py")):
        mod_name = f[:-3]
        if mod_name in SKIP_IMPORTS:
            continue
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        fb = _module_fallback_tickers(mod)
        if fb:
            # module constants are a weaker signal than registry entries;
            # registry wins when it yields tickers (see file_tickers chain)
            file_fallback_tickers[f] = fb
        for name in dir(mod):
            if not name.endswith("MODE_REGISTRY"):
                continue
            try:
                reg = getattr(mod, name)
            except Exception:
                continue
            if not isinstance(reg, dict):
                continue
            for mode_key, cfg in reg.items():
                if not isinstance(cfg, dict):
                    continue
                tickers = _extract_tickers_from_cfg(cfg) or None
                label = cfg.get("label")
                if mode_key not in mode_map:
                    mode_map[mode_key] = (f, tickers, label)
                if f not in file_default_tickers and tickers:
                    file_default_tickers[f] = tickers

        try:
            for cname, cls in inspect.getmembers(mod, inspect.isclass):
                if getattr(cls, "__module__", "") == mod_name and cname not in class_map:
                    class_map[cname] = f
        except Exception:
            pass
    return mode_map, class_map, file_default_tickers, file_fallback_tickers


def load_paper_map():
    m = {}
    with open(os.path.join(HERE, "paper_algorithm_map.csv")) as fh:
        for r in csv.DictReader(fh):
            fn = (r.get("file") or "").strip()
            if fn and fn not in m:
                m[fn] = {
                    "algorithm": r.get("algorithm", ""),
                    "authors": r.get("authors", ""),
                    "year": r.get("year", ""),
                    "title": r.get("title", ""),
                }
    return m


def load_verdicts():
    m = {}
    with open(os.path.join(HERE, "library_ranking_prelim.csv")) as fh:
        for r in csv.DictReader(fh):
            fn = (r.get("file") or "").strip()
            if fn and fn not in m:
                m[fn] = r.get("verdict", "")
    return m


def load_portfolios():
    try:
        p = importlib.import_module("portfolios").portfolios
    except Exception:
        return {}
    out = {}
    for k, v in p.items():
        t = v.get("tickers") if isinstance(v, dict) else None
        out[k] = sorted({str(x) for x in t}) if t else []
    return out


# Hardcoded-ticker files without a MODE_REGISTRY (custom __main__ labels).
LAA_TICKERS = sorted(["QQQ", "IWD", "GLD", "IEF", "SHY", "VFINX", "NAESX", "VUSTX", "VFISX", "SCGDX"])


def resolve_column(col, mode_map, class_map, file_default_tickers, file_fallback_tickers, portfolios):
    """Return (file, mode, tickers_list_or_None)."""

    def file_tickers(f):
        return file_default_tickers.get(f) or file_fallback_tickers.get(f)

    m = re.match(r"^(.*?)\s*\[([^\]]+)\]\s*$", col)
    if m:
        classname, mode_key = m.group(1).strip(), m.group(2).strip()
        hit = mode_map.get(mode_key)
        if hit:
            return hit[0], mode_key, hit[1] or file_tickers(hit[0])
        f = class_map.get(classname)
        return f, mode_key, file_tickers(f) if f else None
    if col.startswith("Lazy:"):
        name = col[len("Lazy:") :].strip()
        base = re.sub(r"\s*\((PortfolioDB|US)\)\s*$", "", name)
        for cand in (base, base + " (PortfolioDB)", base + " (US)", name):
            if cand in portfolios:
                return "portfolios.py", None, portfolios[cand]
        return "portfolios.py", None, None
    if col == "SPY Buy & Hold":
        return None, None, ["SPY"]
    if col.startswith("LAA "):
        return "strategy_laa2.py", None, LAA_TICKERS
    f = class_map.get(col)
    if not f:
        # class-name prefix match (e.g. 'MertonQCStyleAlgo_merton2')
        for cname, cf in class_map.items():
            if col.startswith(cname):
                f = cf
                break
    if f:
        return f, None, file_tickers(f)
    low = col.lower()
    for f2 in sorted(glob.glob("strategy_*.py")):
        if low in f2[:-3].lower():
            return f2, None, file_tickers(f2)
    return None, None, None


def month_end_downsample(s):
    me = s.resample("ME").last().dropna()
    return me


def main():
    import pandas as pd

    mode_map, class_map, file_default_tickers, file_fallback_tickers = load_registries()
    print(f"registries: {len(mode_map)} modes, {len(class_map)} classes")
    paper = load_paper_map()
    verdicts = load_verdicts()
    portfolios = load_portfolios()
    print(f"portfolios: {len(portfolios)}")

    eq = pd.read_parquet(os.path.join(HERE, "equity_curves.parquet"))
    eq.index = pd.to_datetime(eq.index)
    print(f"equity curves: {eq.shape}")

    entries, skipped, unmapped = [], [], 0
    for col in eq.columns:
        s = pd.to_numeric(eq[col], errors="coerce").dropna()
        if len(s) < 60:
            skipped.append(col)
            continue
        n_days = (s.index[-1] - s.index[0]).days
        if n_days < 60:
            skipped.append(col)
            continue
        v0, v1 = float(s.iloc[0]), float(s.iloc[-1])
        cagr = (v1 / v0) ** (252.0 / n_days) - 1 if v0 > 0 and v1 > 0 else float("nan")
        ret = s.pct_change().dropna()
        sharpe = float(ret.mean()) / float(ret.std()) * math.sqrt(252) if float(ret.std()) > 0 else float("nan")
        peak = s.cummax()
        dd = (s / peak - 1.0) * 100.0
        maxdd = float(dd.min())

        me_eq = month_end_downsample(s)
        me_dd = month_end_downsample(dd)
        me_dd = me_dd.reindex(me_eq.index)
        if len(me_eq) < 12:
            skipped.append(col)
            continue
        dates_ms = [int(ts.tz_localize("UTC").timestamp() * 1000) for ts in me_eq.index]
        equity = [[d, round(float(v), 4)] for d, v in zip(dates_ms, me_eq.values, strict=False)]
        drawdown = [[d, round(float(v), 2)] for d, v in zip(dates_ms, me_dd.values, strict=False)]

        file, mode, tickers = resolve_column(
            col, mode_map, class_map, file_default_tickers, file_fallback_tickers, portfolios
        )
        if file is None:
            unmapped += 1
        pm = paper.get(file or "", {})
        entry = {
            "file": file,
            "mode": mode,
            "label": col,
            "algorithm": pm.get("algorithm", ""),
            "authors": pm.get("authors", ""),
            "year": pm.get("year", ""),
            "title": pm.get("title", ""),
            "verdict": verdicts.get(file or "", ""),
            "tickers": tickers if tickers is not None else [],
            "n_positions": len(tickers) if tickers is not None else None,
            "cagr_pct": round(cagr * 100, 2) if not math.isnan(cagr) else None,
            "sharpe": round(sharpe, 2) if not math.isnan(sharpe) else None,
            "maxdd_pct": round(maxdd, 2),
            "start": s.index[0].strftime("%Y-%m-%d"),
            "end": s.index[-1].strftime("%Y-%m-%d"),
            "equity": equity,
            "drawdown": drawdown,
        }
        entries.append(entry)

    with open(OUT, "w") as fh:
        json.dump(entries, fh)
    size_mb = os.path.getsize(OUT) / 1e6
    print(f"wrote {OUT}: {len(entries)} entries, {size_mb:.1f} MB")
    print(f"skipped ({len(skipped)}): {skipped}")
    print(f"unmapped (file=null): {unmapped}")

    # ---- validation ----
    json.load(open(OUT))
    assert len(entries) == 346 - len(skipped), "entry count mismatch"
    for e in entries:
        assert len(e["equity"]) == len(e["drawdown"]) >= 12, f"bad series {e['label']}"
    print("validation: JSON parses, counts and series lengths OK")

    # ---- spot checks vs docstring validations (report >2pp CAGR gaps) ----
    spots = [
        ("HybridAssetAllocation [haa_simple_spy]", "docstring 10.93%/0.927/-19.14% (2008-06-02->2026-10-08)"),
        ("GEMExact [gem_classic]", "docstring 10.42%/0.6514/-33.72% (2008-06-02->2026-10-08)"),
        (
            "AdaptiveAssetAllocation",
            "docstring extended-fixed 5.36%/0.60/-23.77% (2008-04-30->2026-10-09); pre-fix was 1.49%",
        ),
    ]
    by_label = {e["label"]: e for e in entries}
    for lab, doc in spots:
        e = by_label.get(lab)
        if not e:
            print(f"spot {lab}: MISSING from JSON")
            continue
        print(f"spot {lab}\n  json: {e['cagr_pct']}/{e['sharpe']}/{e['maxdd_pct']} ({e['start']}->{e['end']})\n  {doc}")


if __name__ == "__main__":
    main()
