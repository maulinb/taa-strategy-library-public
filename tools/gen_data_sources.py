#!/usr/bin/env python3
"""Propose / apply a module-level DATA_SOURCES dict for each strategy file.

DATA_SOURCES = {"yahoo": [...], "fmp": [...], "fred": [...],
                "parquet": [...], "csv": [...]}
tells run_all_strategies exactly which names go to the price loader
(yahoo + fmp); fred series are read by the strategy from the FRED caches and
parquet/csv entries are files. Files without DATA_SOURCES keep the
definition-aware discovery (tools/collect_tickers.source_tickers).

Classification per file:
  yahoo   : the runner's discovered set for every planned run of the module
            (--dump, from TAA_DISCOVERY_DUMP=path python run_all_strategies.py),
            else the static source_tickers() set
  fred    : string literals that are FRED ids (fred_*.csv headers + known ids)
            and values of {label: "<FRED id>"} maps (their keys leave yahoo)
  parquet / csv : string literals ending in .parquet / .csv
  fmp     : [] (FMP fills Yahoo gaps by name in the loader; strategies that
            call FMP directly are listed as ambiguous)
Scope (President, Oct 15 2026): only files that use a non-Yahoo source (fred,
parquet/csv, FMP) or had junk tokens in docs/TICKER_DISCOVERY_AUDIT.csv.
Ambiguous files (FMP API use, yahoo names absent from the price snapshot,
empty yahoo set without SELF_LOADING / PIT_MANAGED_UNIVERSE, already
declared) are not edited; they are reported (--report CSV).

Usage: python tools/gen_data_sources.py [--dump disc.json] [--apply]
                                        [--report out.csv] [--prices taa_prices.csv]
"""

import argparse
import ast
import csv
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import collect_tickers as ct  # noqa: E402

FILE_RE = re.compile(r"^[\w./\-{}]*\.(parquet|csv)$")


def classify(path, dumped, fred, prices_cols, junk_files, junk_tokens):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    lits = {n.value.strip() for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    name = os.path.basename(path)
    yahoo = set(dumped if dumped is not None else ct.source_tickers(path))
    # Keys of {key: "<FRED id>"} maps (growthcycle {"DE": "DEULOLITONOSTSAM"})
    # are labels for FRED series, not stocks (DE = Deere on Yahoo).
    fred_map = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values, strict=True):
                if (
                    isinstance(k, ast.Constant)
                    and isinstance(k.value, str)
                    and isinstance(v, ast.Constant)
                    and isinstance(v.value, str)
                    and (v.value in fred or re.match(r"^[A-Z0-9]{10,}$", v.value))
                ):
                    fred_map[k.value] = v.value
    # Tokens the discovery audit classed as non-tickers for this file
    # (tango's self.fund = "GP"/"EP" reaches the runner via the object walk).
    yahoo = sorted(yahoo - set(fred_map) - junk_tokens.get(name, set()))
    lits |= set(fred_map.values())
    fred = fred | set(fred_map.values())
    ds = {
        "yahoo": yahoo,
        "fmp": [],
        "fred": sorted(t for t in lits if t in fred and t not in fred_map),
        "parquet": sorted(t for t in lits if FILE_RE.match(t) and t.endswith(".parquet")),
        "csv": sorted(t for t in lits if FILE_RE.match(t) and t.endswith(".csv")),
    }
    uses_fmp = bool(re.search(r"\bfmp\b|financialmodelingprep", src, re.I))
    in_scope = bool(ds["fred"] or ds["parquet"] or ds["csv"] or uses_fmp or name in junk_files)
    why = []
    if ct.data_sources(path) is not None:
        why.append("already declares DATA_SOURCES")
    if uses_fmp:
        why.append("calls FMP directly (names not static)")
    if prices_cols:
        odd = [t for t in yahoo if t not in prices_cols and t != "SPY"]
        if odd:
            why.append("yahoo names not in price snapshot: " + " ".join(odd))
    if not yahoo and not re.search(r"SELF_LOADING|PIT_MANAGED_UNIVERSE", src):
        why.append("no yahoo names and not self-loading")
    if set(yahoo) & fred:
        why.append("FRED id in yahoo set: " + " ".join(sorted(set(yahoo) & fred)))
    return ds, in_scope, why


def render(ds):
    lines = [
        "# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES",
        "# §8.11): the runner downloads only yahoo + fmp names; fred series come",
        "# from the FRED caches; parquet/csv are files.",
        "DATA_SOURCES = {",
    ]
    for k in ("yahoo", "fmp", "fred", "parquet", "csv"):
        v = ds[k]
        body = ", ".join(json.dumps(x) for x in v)
        one = f'    "{k}": [{body}],'
        if len(one) <= 88:
            lines.append(one)
        else:
            lines.append(f'    "{k}": [')
            cur = "       "
            for x in v:
                piece = " " + json.dumps(x) + ","
                if len(cur) + len(piece) > 88:
                    lines.append(cur)
                    cur = "       "
                cur += piece
            lines.append(cur)
            lines.append("    ],")
    lines.append("}")
    return "\n".join(lines) + "\n"


def insert(path, block):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    last = 0
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            last = node.end_lineno
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            break
    if last == 0:  # no imports: after the module docstring
        b0 = tree.body[0] if tree.body else None
        if b0 is not None and isinstance(b0, ast.Expr) and isinstance(b0.value, ast.Constant):
            last = b0.end_lineno
    lines = src.splitlines(keepends=True)
    new = "".join(lines[:last]) + "\n" + block + "".join(lines[last:])
    ast.parse(new)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", help="TAA_DISCOVERY_DUMP json (runtime discovered sets)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--prices", default=os.path.join(REPO, "data", "taa_prices.csv"))
    ap.add_argument("--audit", default=os.path.join(REPO, "docs", "TICKER_DISCOVERY_AUDIT.csv"))
    a = ap.parse_args()
    by_mod, max_run = None, {}
    if a.dump:
        by_mod = {}
        for v in json.load(open(a.dump)).values():
            by_mod.setdefault(v["module"], set()).update(v["new"])
            max_run[v["module"]] = max(max_run.get(v["module"], 0), len(v["new"]))
    cols = set()
    if os.path.exists(a.prices):
        with open(a.prices) as fh:
            cols = set(fh.readline().strip().split(","))
    junk, junk_tokens = set(), {}
    if os.path.exists(a.audit):
        with open(a.audit) as fh:
            audit_rows = list(csv.DictReader(fh))
        junk = {r["file"] for r in audit_rows if r.get("token")}
        for r in audit_rows:
            if r.get("real_ticker_dropped") == "no":
                junk_tokens.setdefault(r["file"], set()).add(r["token"])
    fred = ct.fred_ids(REPO)
    rows = []
    for p in sorted(glob.glob(os.path.join(REPO, "strategy_*.py"))):
        mod = os.path.splitext(os.path.basename(p))[0]
        dumped = by_mod.get(mod) if by_mod is not None else None
        if by_mod is not None and dumped is not None and len(dumped) > 20 and max_run.get(mod, 0) < 0.5 * len(dumped):
            rows.append(
                (
                    mod,
                    "ambiguous",
                    "per-run sets much smaller than the module "
                    "union (multi-portfolio module, e.g. lazy); keeps discovery",
                    "",
                )
            )
            continue
        if by_mod is not None and dumped is None:
            rows.append((mod, "deferred", "not planned by runner (no runs)", ""))
            continue
        ds, scope, why = classify(p, dumped, fred, cols, junk, junk_tokens)
        if not scope:
            rows.append((mod, "deferred", "pure Yahoo; keeps discovery", ""))
        elif why:
            rows.append((mod, "ambiguous", "; ".join(why), json.dumps(ds)))
        else:
            if a.apply:
                insert(p, render(ds))
            rows.append((mod, "applied" if a.apply else "proposed", "", json.dumps(ds)))
    if a.report:
        with open(a.report, "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["file", "data_sources_status", "reason", "data_sources"])
            w.writerows(rows)
    from collections import Counter

    print(Counter(r[1] for r in rows))


if __name__ == "__main__":
    main()
