#!/usr/bin/env python3
"""Static (AST, no imports) collection of every ticker each strategy needs.

Sources scanned in each strategy_*.py (plus lazy_portfolios.py / portfolios.py):
  - dict entries keyed "tickers" (MODE_REGISTRY role->ticker dicts, lists)
  - assignments to names containing TICKER / UNIVERSE / ASSETS / RISK_ON /
    RISK_OFF / OFFENSIVE / DEFENSIVE / CANARY / SAFE (module or class level,
    incl. REQUIRED_TICKERS)
  - return values of required_tickers() methods
  - list/tuple/set literals passed to load_prices_with_fallback(...)
Strings must look like a ticker (TICKER_RE) and are filtered against the
runner's non-ticker set (FRED ids, factor names, CBOE index names, pandas
frequency strings, ...).

Output: data/required_tickers.csv with columns strategy,ticker,source.
Usage: python tools/collect_tickers.py [--out PATH]
This is the audit tool behind data/pull_missing_tickers.py and the runner
preflight (see AGENT_PROCEDURES §8.8).
"""

import argparse
import ast
import csv
import glob
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICKER_RE = re.compile(r"^\^?[A-Z][A-Z0-9.\-=]{0,9}$")
# Lowercase look-alikes ("spy", "brk-b") seen in ticker-list contexts; only
# reported when collect(include_suspect=True) (tools/check_tickers.py).
LOWER_RE = re.compile(r"^\^?[a-z][a-z0-9.\-=]{0,7}$")
# ISO codes that NON_TICKERS drops as prose/labels; inside an actual ticker
# list they are a real mistake (EUR -> EURUSD=X), reported when suspect=True.
LIST_ISO = {"USD", "EUR"}
NAME_RE = re.compile(
    r"TICKER|UNIVERSE|ASSETS|RISK_?ON|RISK_?OFF|OFFENSIVE|"
    r"DEFENSIVE|CANARY|CANARIES|SAFE|SECTORS|ETFS|BASKET",
    re.I,
)
NON_TICKERS = {
    "ME",
    "D",
    "M",
    "A",
    "N",
    "N/A",
    "DATE",
    "CASH",
    "Q",
    "W",
    "Y",
    "H",
    "S",
    "MS",
    "QS",
    "YS",
    "QE",
    "YE",
    "B",
    "C",
    "BH",
    "CB",
    "SM",
    "SMS",
    "BME",
    "DFF",
    "BAA",
    "RRSFS",
    "HOUST",
    "KCFSI",
    "TB3MS",
    "GS10",
    "DFII10",
    "DGS10",
    "DTB3",
    "UNRATE",
    "INDPRO",
    "PERMIT",
    "IPDCONGD",
    "CPIAUCSL",
    "BAMLH0A0HYM2",
    "M1346BUSM156NNBR",
    "DGS1",
    "DGS2",
    "FEDFUNDS",
    "TBILL",
    "T5YIE",
    "HML",
    "RMW",
    "QMJ",
    "CMA",
    "MKT-RF",
    "SMB",
    "MOM",
    "ST_REV",
    "TSMOM",
    "BM",
    "IRX",
    "BLL1992",
    "RSI2",
    "DAA",
    "CAA",
    "AWEA",
    "SOP",
    "NORMAL",
    "VOL",
    "SYSTEMIC",
    "IXTSM",
    "WARMUP",
    "GTAA",
    "OOPS",
    "W-FRI",
    "W-WED",
    "L1",
    "L2",
    "L3",
    "K",
    "BXMD",
    "BXY",
    "SMILE",
    "RXM",
    "CNDR",
    "LMMS",
    "BXM",
    "BXMC",
    "VXTH",
    "PUTY",
    "WPUT",
    "PPUT",
    "PUT",
    "CLLZ",
    "LOVOL",
    "SLSQP",
    "CMBO",
    "BFLY",
    "CLL",
    "SBG",
    "TNX",
    "VIX",
    "VIX3M",
    "SPX",
    "SCGDX",
    "RF",
    "MKT",
    "OK",
    "SKIP",
    "NAN",
    "USD",
    "EUR",
    "ALL",
    "LONG",
    "SHORT",
    "BUY",
    "SELL",
    "HOLD",
    "ON",
    "OFF",
    "TRUE",
    "FALSE",
    "NONE",
    "AND",
    "OR",
    "GDP",
    "CPI",
    "PE",
    "EPS",
    "ROE",
    "ROA",
    "SMA",
    "EMA",
    "RSI",
    "ATR",
    "MACD",
    "OLS",
    "PCA",
    "HRP",
    "ERC",
    "MVO",
    "CAGR",
    "UTC",
    "ET",
    "PT",
    "OHLC",
    "CSV",
    "API",
    "FMP",
    "FRED",
    "ETF",
    "NYSE",
    "SPDR",
    "TPE",
    "USA",
    "TODO",
    "NOTE",
    "FIX",
    "BIL3",
    "IEF/TIP/BIL",
    # Oct 15, 2026 discovery audit (docs/TICKER_DISCOVERY_AUDIT.csv): still
    # collected by the definition-aware scan but verified non-tickers.
    # FRED ids
    "AAA",
    "GPDI",
    "GSAVE",
    "ICSA",
    "TCU",
    "RPI",
    # growthcycle OECD country-code keys
    "AT",
    "AU",
    "FR",
    "MX",
    "NL",
    "NO",
    "US",
    # strategy / algo / measure labels and dict-description values
    "ADTS",
    "BCM",
    "BL",
    "CRP",
    "FRP",
    "OCRP",
    "ERN12",
    "HERC",
    "ISTEC",
    "MG99",
    "PAAA",
    "PMA",
    "RA",
    "TR",
    "RELP",
    "RS",
    "TRIO",
    "WDPPO",
    "TIPS",
    # index names that are not Yahoo symbols (^NDX is)
    "NDX",
    # Nov 20, 2026 (phantom tickers): names the collector emits that no
    # Yahoo/FMP fetch can ever supply. Each strategy self-loads its own
    # cache and declares yahoo: [], so nothing in the runner or the
    # freshness check needs these in data/required_tickers.csv. Without
    # this, the daily freshness check flags all three "missing" every pass.
    #   UMD    -- French WML ("Mom") factor; strategy_valueboom reads it
    #             from data/french_mom_monthly.parquet (its HML/MKT/RF
    #             siblings are already filtered above; UMD was the one
    #             missing entry).
    #   WHEAT  -- article name for the Teucrium Wheat Fund; the live ticker
    #             is WEAT inside data/commshock_WHEAT_daily.csv
    #             (strategy_commshock panel column, not a Yahoo symbol).
    #   ^VXTLT -- Cboe VXTLT index; Yahoo serves only 1d/5d windows via
    #             yfinance. strategy_vxtlt_overlay reads
    #             data/vxtlt_overlay_cache.csv (Cboe history CSV).
    "UMD",
    "WHEAT",
    "^VXTLT",
}

# FRED series ids known to the repo: fred_*.csv cache headers plus ids named
# in NON_TICKERS above. Used by DATA_SOURCES validation (check_tickers) and
# tools/gen_data_sources.py.
FRED_EXTRA = {
    "DFF",
    "BAA",
    "AAA",
    "RRSFS",
    "HOUST",
    "KCFSI",
    "TB3MS",
    "GS10",
    "DFII10",
    "DGS10",
    "DTB3",
    "DGS3MO",
    "UNRATE",
    "INDPRO",
    "PERMIT",
    "IPDCONGD",
    "CPIAUCSL",
    "CPILFESL",
    "BAMLH0A0HYM2",
    "M1346BUSM156NNBR",
    "DGS1",
    "DGS2",
    "FEDFUNDS",
    "T5YIE",
    "PAYEMS",
    "ICSA",
    "TCU",
    "RPI",
    "GPDI",
    "GSAVE",
    "VIXCLS",
    "DCOILWTICO",
    "PCOPPUSDM",
    "DLTIIT",
    "M2REAL",
    "WPSID62",
    "GDP",
}


def fred_ids(repo=REPO):
    ids = set(FRED_EXTRA)
    for p in glob.glob(os.path.join(repo, "data", "fred*.csv")):
        try:
            with open(p, encoding="utf-8") as fh:
                hdr = fh.readline().strip().split(",")
        except (OSError, UnicodeDecodeError):
            continue
        ids |= {h for h in hdr[1:] if re.match(r"^[A-Z][A-Z0-9_]{1,24}$", h)}
    return ids


def data_sources_node(tree):
    """The module-level DATA_SOURCES dict literal, or None."""
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Dict)
            and any(isinstance(t, ast.Name) and t.id == "DATA_SOURCES" for t in node.targets)
        ):
            return node.value
    return None


def data_sources(path):
    """DATA_SOURCES of a strategy file as {kind: [names]} (static), or None."""
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, OSError, UnicodeDecodeError):
        return None
    node = data_sources_node(tree)
    if node is None:
        return None
    out = {}
    for k, v in zip(node.keys, node.values, strict=True):
        if isinstance(k, ast.Constant) and isinstance(k.value, str):
            out[k.value] = [x for x in _strs(v)]
    return out


def _strs(node):
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
    return out


def _list_elems(node):
    """String constants that are direct elements of a list/tuple/set literal
    (never dict keys or role names) -- the only place suspects are reported."""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            vals = [e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            # all-lowercase lists are role-name lists (["stocks", "gold"]), not
            # ticker lists: require at least one real uppercase symbol.
            if any(TICKER_RE.match(v) and v not in LIST_ISO for v in vals):
                out.update(vals)
    return out


def _dict_ticker_values(node):
    out = []
    for k, v in zip(node.keys, node.values, strict=True):
        if isinstance(k, ast.Constant) and k.value == "tickers":
            if isinstance(v, ast.Dict):
                for vv in v.values:
                    out += _strs(vv)
            else:
                out += _strs(v)
    return out


def collect_file(path, include_suspect=False):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, OSError, UnicodeDecodeError):
        return {}
    found = {}

    def add(vals, src, ctx=None):
        elems = _list_elems(ctx) if (include_suspect and ctx is not None) else set()
        for v in vals:
            v = v.strip()
            if TICKER_RE.match(v) and v.upper() not in NON_TICKERS:
                found.setdefault(v, src)
            elif v in elems and v in LIST_ISO:
                found.setdefault(v, src + "|iso-in-list")
            elif v in elems and LOWER_RE.match(v) and v.upper() not in NON_TICKERS:
                found.setdefault(v, src + "|lowercase")

    ds = data_sources_node(tree)
    if ds is not None:
        for k, v in zip(ds.keys, ds.values, strict=True):
            if isinstance(k, ast.Constant) and k.value in ("yahoo", "fmp"):
                add(_strs(v), "DATA_SOURCES:" + k.value, v)
    for node in ast.walk(tree):
        if node is ds:
            continue
        if isinstance(node, ast.Dict):
            add(
                _dict_ticker_values(node),
                "tickers_dict",
                ast.Dict(
                    keys=[],
                    values=[
                        v
                        for k, v in zip(node.keys, node.values, strict=True)
                        if isinstance(k, ast.Constant) and k.value == "tickers"
                    ],
                ),
            )
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [
                t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else "" for t in targets
            ]
            if (
                any(NAME_RE.search(n or "") for n in names)
                and node.value is not None
                and isinstance(node.value, (ast.List, ast.Tuple, ast.Set, ast.Dict, ast.Constant))
            ):
                vals = (
                    _strs(node.value)
                    if not isinstance(node.value, ast.Dict)
                    else [s for v in node.value.values for s in _strs(v)]
                )
                add(vals, "assign:" + ",".join(n for n in names if n), node.value)
        elif isinstance(node, ast.FunctionDef) and node.name == "required_tickers":
            for r in ast.walk(node):
                if isinstance(r, ast.Return) and r.value is not None:
                    add(_strs(r.value), "required_tickers()", r.value)
        elif isinstance(node, ast.Call):
            fn = node.func
            fname = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if fname == "load_prices_with_fallback" and node.args:
                a0 = node.args[0]
                if isinstance(a0, (ast.List, ast.Tuple, ast.Set)):
                    add(_strs(a0), "load_prices_with_fallback", a0)
    return found


# ── Runner discovery (Oct 15, 2026) ─────────────────────────────────────────
# run_all_strategies used to take EVERY quoted uppercase string in a module as
# a ticker, so labels/metrics/prose ("GEM", "CAGR", "FAIL") became Yahoo series
# that truncated the common period. source_tickers() keeps the definitions
# above plus ticker-shaped literals used as values, and drops strings whose
# only role is text: docstrings, f-strings, print/log/raise/warn arguments,
# label/name/title/metric/mode keywords, defaults and assignments, and
# comparison operands (mode == "GEM"). Subscript keys (px["SPY"]) are kept:
# they are real ticker uses; metric keys like stats["CAGR"] are in NON_TICKERS.
TEXT_CALLS = {
    "print",
    "info",
    "warning",
    "warn",
    "error",
    "debug",
    "exception",
    "critical",
    "log",
    "write",
    "format",
    "startswith",
    "endswith",
    "replace",
    "split",
    "strftime",
    "strptime",
    "to_datetime",
    "Timestamp",
    "date_range",
    "resample",
    "rolling",
    "get",
}
TEXT_KW = re.compile(
    r"^_*(label|name|title|mode|mode_name|desc|description|"
    r"metric|kind|method|paper|source|note|notes|msg|message|"
    r"freq|rule|how|sep|fmt|format|columns?|index|key|reason|"
    r"display_name|short_name|strategy_name|status|verdict|"
    r"benchmark_label|tag|text|xlabel|ylabel|suptitle)$",
    re.I,
)

# mode -> metric/factor maps (FUND_MODES = {"tango_gp": "GP", ...}).
LABEL_MAP_RE = re.compile(r"(^|_)MODES$|METRICS?$|FACTORS?$|LABELS?$", re.I)


def _text_nodes(tree, defined=frozenset()):
    """ids of string Constant nodes whose role is text, not a ticker."""
    skip = set()
    label_keys = set()
    ds = data_sources_node(tree)
    if ds is not None:  # declared sources: yahoo/fmp come via collect_file
        for c in ast.walk(ds):
            if isinstance(c, ast.Constant):
                skip.add(id(c))

    def mark(n):
        for c in ast.walk(n):
            if isinstance(c, ast.Constant) and isinstance(c.value, str):
                skip.add(id(c))

    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            b0 = node.body[0]
            if isinstance(b0, ast.Expr) and isinstance(b0.value, ast.Constant):
                mark(b0)
        if isinstance(node, ast.JoinedStr):
            mark(node)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            mark(node)
        elif isinstance(node, ast.Raise) and node.exc is not None:
            mark(node.exc)
        elif isinstance(node, ast.Assert) and node.msg is not None:
            mark(node.msg)
        elif isinstance(node, ast.Call):
            fn = node.func
            fname = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if fname in TEXT_CALLS:
                mark(node)
            for kw in node.keywords:
                if kw.arg and TEXT_KW.match(kw.arg):
                    mark(kw.value)
        elif isinstance(node, ast.Compare):
            mark(node)
        elif isinstance(node, ast.Dict):
            # Keys of computed dicts are column labels, not tickers:
            # pd.concat({"R": R, "V": V, "C": C}) (eaa / faabestfolio),
            # {"GP": frow["gp_ttm"] / ta} (tango_fundtiming).
            for k, v in zip(node.keys, node.values, strict=True):
                if (
                    isinstance(k, ast.Constant)
                    and isinstance(k.value, str)
                    and not isinstance(v, (ast.Constant, ast.List, ast.Tuple, ast.Set, ast.Dict))
                ):
                    skip.add(id(k))
                    label_keys.add(k.value)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                n = t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else ""
                if n and (TEXT_KW.match(n) or LABEL_MAP_RE.search(n)) and node.value is not None:
                    mark(node.value)
        elif isinstance(node, ast.arguments):
            pos = node.posonlyargs + node.args
            for a, d in zip(pos[len(pos) - len(node.defaults) :], node.defaults, strict=True):
                if TEXT_KW.match(a.arg):
                    mark(d)
            for a, d in zip(node.kwonlyargs, node.kw_defaults, strict=True):
                if d is not None and TEXT_KW.match(a.arg):
                    mark(d)
    # frame["R"] / panel["V"]: subscripts by a computed-dict label are labels.
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and node.slice.value in label_keys:
            if node.slice.value not in defined:
                skip.add(id(node.slice))
    return skip


def source_tickers(path, use_declared=True):
    """Ticker set the runner downloads for a strategy module: definitions
    (collect_file) plus ticker-shaped string literals in value position."""
    out = set(collect_file(path).keys())
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, OSError, UnicodeDecodeError):
        return out
    ds = data_sources(path) if use_declared else None
    if ds is not None:
        # Explicit declaration wins: only yahoo + fmp names reach the price
        # loader; fred/parquet/csv entries are not tickers.
        return {t for k in ("yahoo", "fmp") for t in ds.get(k, [])}
    skip = _text_nodes(tree, frozenset(out))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            v = n.value.strip()
            if TICKER_RE.match(v) and v.upper() not in NON_TICKERS:
                out.add(v)
    return out


def collect(repo=REPO, include_suspect=False):
    rows = []
    files = sorted(glob.glob(os.path.join(repo, "strategy_*.py")))
    for extra in ("lazy_portfolios.py", "portfolios.py"):
        if os.path.exists(os.path.join(repo, extra)):
            files.append(os.path.join(repo, extra))
    for p in files:
        name = os.path.splitext(os.path.basename(p))[0]
        for t, src in sorted(collect_file(p, include_suspect).items()):
            rows.append((name, t, src))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "data", "required_tickers.csv"))
    a = ap.parse_args()
    rows = collect()
    with open(a.out, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["strategy", "ticker", "source"])
        w.writerows(rows)
    print(
        f"[collect_tickers] {len(rows)} (strategy, ticker) rows, "
        f"{len({r[1] for r in rows})} unique tickers, "
        f"{len({r[0] for r in rows})} files -> {a.out}"
    )


if __name__ == "__main__":
    main()
