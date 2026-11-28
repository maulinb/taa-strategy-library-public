#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rebuild_site_data.py — One-command regeneration of ALL website data files.

Reads data/equity_curves.parquet and rebuilds:
  - data/library_strategy_detail.json  (per-mode entries + benchmark)
  - data/library_master.json           (per-strategy ranking records)

Each entry and each master strategy also carries a "documentation" dict
(algorithm / paper_unique / works / doesnt / deviations / source /
drawdowns) in the shape the static dashboard's documentationMarkup
expects, plus a plain-language "description" string on master strategies
(first ALGORITHM INTUITION paragraph). Source priority for the
algorithm text: strategy docstring ALGORITHM INTUITION, then
paper_algorithm_map.csv what_it_is, then the docs/specs/<strategy>.md
summary paragraph. This is what the strategy detail page renders as its
description (added Oct 24, 2026: previously renderDetail showed title
only, and detail entries carried no documentation at all, so mode pages
fell back to "Documentation is pending").

Mapping: parquet column "[mode_key]" bracket text → strategy file via
MODE_REGISTRY/MODE_PARAMS scan. Attribution: paper_algorithm_map.csv →
strategy docstring SOURCE. Verdicts: library_ranking_prelim.csv.

Entries whose (file, mode) are NOT in the parquet (manually-added curves)
are preserved, not dropped — except modes listed in
research/sandbox/QUARANTINE.md that are no longer in the registry:
quarantined modes stay off the site (Oct 31, 2026: without this gate
the split modes were resurrected here on every rebuild).

Usage: python3 data/rebuild_site_data.py
"""

import ast
import csv
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PARQUET = os.path.join(HERE, "equity_curves.parquet")
DETAIL_JSON = os.path.join(HERE, "library_strategy_detail.json")
MASTER_JSON = os.path.join(HERE, "library_master.json")
RANKING_CSV = os.path.join(HERE, "library_ranking_prelim.csv")
PAPER_MAP = os.path.join(HERE, "paper_algorithm_map.csv")


# Columns known to be stale/broken — never build entries from these.
# (The full library re-run regenerates clean curves; these are pre-fix artifacts.)
DENYLIST = {
    "AdaptiveAssetAllocation",  # bare: pre-fix extended mode stuck in 100% SHY (1.49%)
    "AcceleratedDualMomentum",  # bare: pre-registry stale run; use classic/dynamic_bond modes
}


# ── 1. Mode-key → file index (AST scan) ────────────────────────────────────


def load_quarantined_modes():
    """(file, mode) pairs listed in research/sandbox/QUARANTINE.md.

    Parses `| strategy_<name>.py | <mode> |` table rows, skipping
    struck-through rows (promoted back). The manifest's xsmom rows carry
    a file-stem prefix (xsmom_6m_shortonly); is_quarantined() handles that.
    Missing/unreadable manifest -> empty set (preserve everything, as before).
    """
    path = os.path.join(REPO, "research", "sandbox", "QUARANTINE.md")
    pairs = set()
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "~~" in line:
                    continue
                m = re.match(
                    r"\s*\|\s*(strategy_[A-Za-z0-9_]+\.py)\s*\|\s*([A-Za-z0-9_]+)\s*\|",
                    line,
                )
                if m:
                    pairs.add((m.group(1), m.group(2)))
    except OSError:
        pass
    return pairs


def is_quarantined(key, quarantined, mode_index):
    """True if a preserved detail entry is a quarantined mode that is gone.

    Kept when the mode is back in the current registry (return-path lag:
    the manifest row was not removed yet) or when the entry has no mode
    key (file-level manual entries have mode None and are never listed).
    """
    file, mode = key
    if not isinstance(mode, str):
        return False
    if mode in mode_index:
        return False
    if key in quarantined:
        return True
    if file.startswith("strategy_") and file.endswith(".py"):
        stem = file[9:-3]
    else:
        stem = ""
    return bool(stem) and (file, stem + "_" + mode) in quarantined


def build_mode_index():
    """Scan all strategy_*.py for *REGISTRY* dicts; return {mode_key: (file, tickers)}."""
    index = {}
    for path in sorted(os.listdir(REPO)):
        if not path.startswith("strategy_") or not path.endswith(".py"):
            continue
        fp = os.path.join(REPO, path)
        try:
            tree = ast.parse(open(fp, encoding="utf-8").read())
        except Exception:
            continue
        for node in ast.walk(tree):
            value = None
            if isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                value = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
                value = node.value
            else:
                continue
            if not any("REGISTRY" in n or "PARAMS" in n for n in names):
                continue
            if not isinstance(value, ast.Dict):
                continue
            for k, v in zip(value.keys, value.values, strict=True):
                if not isinstance(k, ast.Constant) or not isinstance(k.value, str):
                    continue
                mode_key = k.value
                tickers = extract_tickers(v)
                # first file wins for a given mode key
                if mode_key not in index:
                    index[mode_key] = (path, tickers)
    return index


def extract_tickers(node):
    """Best-effort ticker list from a registry entry AST node."""
    if isinstance(node, ast.Dict):
        out = []
        for k, v in zip(node.keys, node.values, strict=True):
            if not isinstance(k, ast.Constant):
                continue
            # known ticker-holding keys (roles vary by strategy)
            if k.value in ("tickers", "risky", "uncapped", "universe", "funds", "assets", "etfs", "holdings"):
                out.extend(node_to_list(v))
        return list(dict.fromkeys(out))
    return []


def node_to_list(node):
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        out = []
        for e in node.elts:
            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                out.append(e.value)
        return out
    if isinstance(node, ast.Dict):
        # role -> ticker dict: take values
        return [e.value for e in node.values if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return []


def build_class_index():
    """Map lowercase class names -> strategy file (built once)."""
    index = {}
    for path in sorted(os.listdir(REPO)):
        if not (path.startswith("strategy_") and path.endswith(".py")):
            continue
        try:
            tree = ast.parse(open(os.path.join(REPO, path), encoding="utf-8").read())
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                index.setdefault(node.name.lower(), path)
    return index


# ── 2. Attribution ─────────────────────────────────────────────────────────


def load_paper_map():
    pm = {}
    try:
        for r in csv.DictReader(open(PAPER_MAP, encoding="utf-8")):
            f = (r.get("file") or "").strip()
            if f:
                pm[f] = r
    except FileNotFoundError:
        pass
    return pm


def parse_docstring_source(path):
    """Extract algorithm/authors/year/title from docstring SOURCE block."""
    try:
        src = open(os.path.join(REPO, path), encoding="utf-8").read()[:6000]
    except Exception:
        return {}
    out = {}
    m = re.search(r"Paper/site:\s*(.+)", src)
    if m:
        paper = m.group(1).strip()
        # "Butler, Philbrick & Gordillo (2012/2015), \"Title\"" or similar
        am = re.match(r"(.+?)\s*\((\d{4}(?:/\d{4})?)\)\s*,?\s*[\"“](.+?)[\"”]", paper)
        if am:
            out["authors"] = am.group(1).strip()
            out["year"] = am.group(2).strip()
            out["title"] = am.group(3).strip()
        else:
            out["title"] = paper[:120]
    return out


# ── 2b. Docstring documentation (for dashboard descriptions) ──────────────
# Section headers appear in two styles across the library: numbered
# ("1. SOURCE" followed by a === rule) and plain ("SOURCE:", "ALGORITHM
# INTUITION:"). Both are handled; a line of only =/-/_ characters is
# never a header and is dropped from body text.

_SECTION_KEYS = (
    ("SOURCE", "source"),
    ("ALGORITHM INTUITION", "intuition"),
    ("WHEN IT WORKS / WHEN IT DOESN'T", "when"),
    ("WHEN IT WORKS", "works"),
    ("WHEN IT DOESN'T", "doesnt"),
    ("PAPER-UNIQUE ITEMS", "paper_unique"),
    ("DRAWDOWN ANATOMY", "drawdowns"),
    ("WHERE TO FIND RESULTS", "results"),
    ("MAINTENANCE NOTE", "maintenance"),
)

_FAIL_STARTS = ("fails", "doesn't", "does not", "weak", "underperforms", "struggles", "breaks down")


def _split_sections(docstring):
    """Split a module docstring into {section_key: [paragraph, ...]}."""
    sections = {}
    current = None
    buf = []
    for raw in (docstring or "").splitlines():
        line = raw.strip()
        if line and set(line) <= set("=-_"):
            continue
        header = re.sub(r"^\d+\.\s*", "", line).rstrip(":").strip().upper()
        key = None
        rest = ""
        for name, k in _SECTION_KEYS:
            if header == name:
                key = k
                break
            if header.startswith(name + ":"):
                key = k
                rest = line.split(":", 1)[1].strip()
                break
        if key is not None:
            if current is not None:
                sections[current] = buf
            current, buf = key, ([rest] if rest else [])
            continue
        if current is not None:
            buf.append(raw)
    if current is not None:
        sections[current] = buf
    out = {}
    for k, lines in sections.items():
        paras = []
        for para in "\n".join(lines).split("\n\n"):
            text = " ".join(p.strip() for p in para.splitlines()).strip()
            text = re.sub(r"^[-*]\s+", "", text)
            if text:
                paras.append(text)
        out[k] = paras
    return out


def _spec_summary(path):
    """First substantive paragraph of docs/specs/<strategy>.md, or None."""
    try:
        base = path[:-3] if path.endswith(".py") else path
        text = open(os.path.join(REPO, "docs", "specs", base + ".md"), encoding="utf-8").read()
    except Exception:
        return None
    para = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#") or line.startswith("|"):
            if para:
                break
            continue
        if not line:
            if para:
                break
            continue
        para.append(line)
    if not para:
        return None
    clean = re.sub(r"[*_`#]", "", " ".join(para)).strip()
    return clean or None


def parse_docstring_documentation(path, paper_map_row=None):
    """Build the dashboard documentation dict for one strategy file.

    Priority for the algorithm text: docstring ALGORITHM INTUITION, then
    paper-map what_it_is, then the spec summary paragraph. WHEN text is
    split into works/doesnt only on clear fail-marked paragraphs;
    otherwise the whole section is reported under works.
    Returns None when nothing at all was found.
    """
    try:
        tree = ast.parse(open(os.path.join(REPO, path), encoding="utf-8").read())
        doc = ast.get_docstring(tree) or ""
    except Exception:
        doc = ""
    sections = _split_sections(doc)
    pm = paper_map_row or {}

    def pm_paras(col):
        val = (pm.get(col) or "").strip()
        return [val] if val else []

    intuition = sections.get("intuition") or []
    algorithm = intuition or pm_paras("what_it_is")
    if not algorithm:
        summary = _spec_summary(path)
        algorithm = [summary] if summary else []
    when = sections.get("when") or []
    # Distinct WHEN IT WORKS / WHEN IT DOESN'T headers win outright
    # (they must not collapse into one key, or the second overwrites
    # the first); the combined header is split only on fail-marked
    # paragraphs, and the paper map fills gaps when the docstring has
    # neither header.
    works = sections.get("works") or [p for p in when if not p.lower().startswith(_FAIL_STARTS)]
    doesnt = sections.get("doesnt") or [p for p in when if p.lower().startswith(_FAIL_STARTS)]
    if not works and not doesnt:
        works = pm_paras("when_it_works")
        doesnt = pm_paras("when_it_doesnt")
    doc_out = {
        "algorithm": algorithm,
        "paper_unique": sections.get("paper_unique") or pm_paras("base_rule"),
        "works": works,
        "doesnt": doesnt,
        "deviations": pm_paras("deviation"),
        "source": sections.get("source") or [],
        "drawdowns": sections.get("drawdowns") or [],
    }
    if not any(doc_out.values()):
        return None
    return doc_out


def load_ranking():
    rows = {}
    try:
        for r in csv.DictReader(open(RANKING_CSV, encoding="utf-8")):
            f = (r.get("file") or "").strip()
            if f:
                rows[f] = r
    except FileNotFoundError:
        pass
    return rows


# ── 3. Curve stats ─────────────────────────────────────────────────────────


def curve_stats(s):
    """s: pd.Series of equity values (may contain NaN). Returns dict of stats."""
    s = s.dropna()
    if len(s) < 2:
        return None
    # MaxDD from DAILY data (captures intra-month crashes)
    roll_max_d = s.cummax()
    dd_daily = (s - roll_max_d) / roll_max_d * 100
    maxdd = float(dd_daily.min())
    # Month-end resample for series storage and CAGR/Sharpe
    me = s.resample("ME").last().dropna()
    if len(me) < 2:
        return None
    vals = me.values
    dates_ms = [int(d.value // 10**6) for d in me.index]
    equity = [[ts, round(float(v), 4)] for ts, v in zip(dates_ms, vals, strict=False)]
    roll_max = np.maximum.accumulate(vals)
    dd = (vals - roll_max) / roll_max * 100
    drawdown = [[ts, round(float(v), 2)] for ts, v in zip(dates_ms, dd, strict=False)]
    yrs = (me.index[-1] - me.index[0]).days / 365.25
    cagr = (vals[-1] / vals[0]) ** (1 / yrs) - 1 if yrs > 0 and vals[0] > 0 else 0
    rets = pd.Series(vals).pct_change().dropna()
    sharpe = (rets.mean() / rets.std() * np.sqrt(12)) if rets.std() > 0 else 0
    return {
        "cagr_pct": round(float(cagr) * 100, 2),
        "sharpe": round(float(sharpe), 2),
        "maxdd_pct": round(maxdd, 2),
        "start": me.index[0].strftime("%Y-%m-%d"),
        "end": me.index[-1].strftime("%Y-%m-%d"),
        "equity": equity,
        "drawdown": drawdown,
    }


# ── 4. Main build ──────────────────────────────────────────────────────────


def _sanitize_nonfinite(o):
    """Walk parsed JSON data; convert non-finite floats to None.

    Python's json emits bare Infinity/-Infinity/NaN tokens, which are
    INVALID strict JSON (broke the dynamic dashboard's strict parser,
    Oct 18 2026). Every pipeline writing JSON for strict parsers must
    sanitize first: parse-then-walk, never regex.
    """
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, dict):
        return {k: _sanitize_nonfinite(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_sanitize_nonfinite(v) for v in o]
    return o


def _write_json_strict(path, obj):
    obj = _sanitize_nonfinite(obj)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, allow_nan=False)
    # verify strict parse before replacing
    json.load(open(tmp, encoding="utf-8"))
    os.replace(tmp, path)


def main():
    print("=== rebuild_site_data.py ===")
    built_at = datetime.now(timezone.utc).isoformat()

    eq = pd.read_parquet(PARQUET)
    print(f"parquet: {eq.shape[0]} rows x {eq.shape[1]} cols")
    if not isinstance(eq.index, pd.DatetimeIndex):
        eq.index = pd.to_datetime(eq.index)

    mode_index = build_mode_index()
    print(f"mode index: {len(mode_index)} mode keys from registry scan")
    # file -> union of tickers across all its modes (for curveless files)
    file_tickers = defaultdict(set)
    for mode_key, (path, tickers) in mode_index.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        file_tickers[path].update(tickers)
    class_index = build_class_index()
    print(f"class index: {len(class_index)} classes")
    paper_map = load_paper_map()
    ranking = load_ranking()

    # Docstring documentation per file (memoized: one parse per file).
    _doc_cache = {}

    def file_documentation(path):
        if path not in _doc_cache:
            _doc_cache[path] = parse_docstring_documentation(path, paper_map.get(path))
        return _doc_cache[path]

    # Load existing detail for preservation + attribution fallback
    old_detail = {}
    old_benchmark = None
    old_by_label = {}  # parquet column name -> old entry (mapping database)
    if os.path.exists(DETAIL_JSON):
        try:
            od = json.load(open(DETAIL_JSON, encoding="utf-8"))
            for e in od.get("entries", []):
                old_detail[(e.get("file"), e.get("mode"))] = e
                # index by label for column matching
                lbl = (e.get("label") or "").strip()
                if lbl:
                    old_by_label[lbl] = e
            old_benchmark = od.get("benchmark_spy")
        except Exception as ex:
            print(f"warning: could not read old detail JSON: {ex}")

    entries = []
    mapped_files = set()
    unmapped_cols = []
    preserved = 0
    dropped_quarantined = 0

    # Quarantined modes (research/sandbox/QUARANTINE.md) are dropped from
    # the site in both build paths: stale parquet columns (which map back
    # to a file via the old detail JSON's label index) and preserved old
    # entries alike. Modes back in the registry are kept (see
    # is_quarantined).
    quarantined = load_quarantined_modes()
    print(f"quarantined modes from manifest: {len(quarantined)}")

    for col in eq.columns:
        if col in DENYLIST:
            continue
        s = eq[col]
        if s.dropna().empty:
            unmapped_cols.append((col, "empty"))
            continue
        m = re.search(r"\[([^\]]+)\]", col)
        mode_key = m.group(1) if m else None
        label = col[: m.start()].strip() if m else col.strip()

        file, tickers = None, []
        if mode_key and mode_key in mode_index:
            file, tickers = mode_index[mode_key]
        # fallback: old detail JSON mapping by exact column label
        old_mapped = old_by_label.get(col.strip())
        if not file and old_mapped:
            file = old_mapped.get("file")
            if not tickers:
                tickers = old_mapped.get("tickers") or []
        else:
            # fallback 1: match label to a class name (pre-built index)
            if not m:
                file = class_index.get(label.lower())
            # fallback 2: fuzzy match label to file base name
            if not file:
                base = re.sub(r"[^a-z0-9]", "", label.lower())
                for path in os.listdir(REPO):
                    if path.startswith("strategy_") and path.endswith(".py"):
                        fb = re.sub(r"[^a-z0-9]", "", path[9:-3].lower())
                        if fb and (fb in base or base in fb):
                            file = path
                            break
        if not file:
            unmapped_cols.append((col, "no file match"))
            continue
        if is_quarantined((file, mode_key), quarantined, mode_index):
            dropped_quarantined += 1
            continue
        mapped_files.add(file)

        stats = curve_stats(s)
        if not stats:
            unmapped_cols.append((col, "too short"))
            continue

        # attribution: paper map -> docstring -> old entry
        pm = paper_map.get(file, {})
        ds = parse_docstring_source(file)
        old = old_detail.get((file, mode_key))
        algorithm = pm.get("algorithm") or ds.get("title") or (old or {}).get("algorithm") or label
        # paper map 'algorithm' col is actually the strategy name; prefer docstring title
        title = pm.get("title") or ds.get("title") or (old or {}).get("title") or ""
        authors = pm.get("authors") or ds.get("authors") or (old or {}).get("authors") or "n/a"
        year = pm.get("year") or ds.get("year") or (old or {}).get("year") or "n/a"
        if not tickers and old:
            tickers = old.get("tickers") or []
        n_positions = (old or {}).get("n_positions")
        verdict = ranking.get(file, {}).get("verdict") or (old or {}).get("verdict") or "UNKNOWN"

        entries.append(
            {
                "file": file,
                "mode": mode_key,
                "label": f"{label} [{mode_key}]" if mode_key else label,
                "algorithm": algorithm,
                "authors": authors,
                "year": year,
                "title": title,
                "verdict": verdict,
                "tickers": tickers,
                "n_positions": n_positions,
                "cagr_pct": stats["cagr_pct"],
                "sharpe": stats["sharpe"],
                "maxdd_pct": stats["maxdd_pct"],
                "start": stats["start"],
                "end": stats["end"],
                "equity": stats["equity"],
                "drawdown": stats["drawdown"],
                "documentation": file_documentation(file) or (old or {}).get("documentation"),
            }
        )

    # Preserve manually-added entries not in the parquet — except modes
    # quarantined in research/sandbox/QUARANTINE.md that are no longer in
    # the registry. Without this gate the Oct 31 split modes were
    # resurrected here on every rebuild (e.g. canslim_sm).
    parquet_keys = {(e["file"], e["mode"]) for e in entries}
    for key, e in old_detail.items():
        if key not in parquet_keys:
            if is_quarantined(key, quarantined, mode_index):
                dropped_quarantined += 1
                continue
            entries.append(e)
            preserved += 1
            if e.get("file"):
                mapped_files.add(e["file"])

    # ── Detail JSON ──
    detail = {
        "entries": entries,
        "benchmark_spy": old_benchmark,
        "built_at": built_at,
    }
    _write_json_strict(DETAIL_JSON, detail)
    print(
        f"detail: {len(entries)} entries ({preserved} preserved non-parquet, {dropped_quarantined} quarantined dropped)"
    )

    # ── Master JSON ──
    by_file = defaultdict(list)
    for e in entries:
        if e.get("file"):
            by_file[e["file"]].append(e)

    strategies = []
    ranking_rows = {}
    for r in csv.DictReader(open(RANKING_CSV, encoding="utf-8")):
        f = (r.get("file") or "").strip()
        if f:
            ranking_rows[f] = r
    # Master covers EVERY file with modes in the fresh parquet/detail — the
    # ranking CSV is Oct-11 audit vintage (246 rows) and now only enriches
    # verdicts/notes. Driving the list from it silently dropped ~250 files.
    for file in sorted(set(by_file) | set(ranking_rows)):
        r = ranking_rows.get(file, {})
        modes = by_file.get(file, [])
        pm = paper_map.get(file, {})
        ds = parse_docstring_source(file)

        def rng(vals, fmt="{:.2f}"):
            vals = [v for v in vals if v is not None]
            if not vals:
                return None
            if len(vals) == 1:
                return fmt.format(vals[0])
            return f"{fmt.format(min(vals))}-{fmt.format(max(vals))}"

        tickers = sorted({t for e in modes for t in (e.get("tickers") or [])})
        if not tickers:
            tickers = sorted(file_tickers.get(file, set()))
        cagr = rng([e.get("cagr_pct") for e in modes])
        sharpe = rng([e.get("sharpe") for e in modes])
        maxdd = rng([e.get("maxdd_pct") for e in modes])
        starts = [e["start"] for e in modes if e.get("start")]
        ends = [e["end"] for e in modes if e.get("end")]
        npos = [e["n_positions"] for e in modes if e.get("n_positions") is not None]

        # verdict: ranking CSV wins; then the modes' own verdicts (detail entries
        # already resolved ranking-CSV -> old-detail -> UNKNOWN); keep explicit
        # CLEAN corrections already in master (handled below).
        mode_verdicts = [e.get("verdict") for e in modes if e.get("verdict") and e.get("verdict") != "UNKNOWN"]
        verdict = (r.get("verdict") or "").strip() or (mode_verdicts[0] if mode_verdicts else "UNKNOWN")
        strategies.append(
            {
                "file": file,
                "algorithm": pm.get("algorithm") or ds.get("title") or r.get("algorithm") or file,
                "authors": pm.get("authors") or ds.get("authors") or r.get("authors") or "n/a",
                "year": pm.get("year") or ds.get("year") or r.get("year") or "n/a",
                "title": pm.get("title") or ds.get("title") or r.get("title") or "",
                "tickers": tickers,
                "n_positions": (f"{min(npos)}-{max(npos)}" if len(set(npos)) > 1 else npos[0] if npos else None),
                "cagr": cagr or r.get("cagr_pct") or None,
                "sharpe": sharpe or r.get("sharpe") or None,
                "maxdd": maxdd or r.get("maxdd_pct") or None,
                "period_start": min(starts) if starts else (r.get("period") or None),
                "period_end": max(ends) if ends else None,
                "verdict": verdict,
                "note": r.get("note") or "",
                "has_curves": bool(modes),
                # Strategy-page description: file-level documentation, with
                # the plain-language description string the detail page
                # renders above the mode table (docstring intuition first).
                "documentation": file_documentation(file),
                "description": ((file_documentation(file) or {}).get("algorithm") or [""])[0],
            }
        )

    # Preserve master verdict corrections (e.g. insider/ADTS flipped to CLEAN
    # after the CSV was frozen): keep CLEAN if old master says CLEAN.
    if os.path.exists(MASTER_JSON):
        try:
            om = json.load(open(MASTER_JSON, encoding="utf-8"))
            old_v = {s["file"]: s.get("verdict") for s in om.get("strategies", [])}
            for s in strategies:
                if old_v.get(s["file"]) == "CLEAN" and s["verdict"] != "CLEAN":
                    s["verdict"] = "CLEAN"
        except Exception:
            pass

    master = {
        "strategies": strategies,
        "benchmark_spy": old_benchmark,
        "built_at": built_at,
    }
    _write_json_strict(MASTER_JSON, master)

    # ── Summary ──
    print(f"master: {len(strategies)} strategies")
    print(f"files mapped: {len(mapped_files)}")
    if unmapped_cols:
        print(f"unmapped columns: {len(unmapped_cols)}")
        for c, why in unmapped_cols[:10]:
            print(f"  - {c[:60]} ({why})")
    print("\nNull report (master):")
    for field in [
        "algorithm",
        "authors",
        "tickers",
        "verdict",
        "cagr",
        "sharpe",
        "maxdd",
        "period_start",
        "n_positions",
    ]:
        n = sum(1 for s in strategies if s.get(field) is None or s.get(field) == "" or s.get(field) == [])
        print(f"  {field}: {n} null")
    print(f"\nbuilt_at: {built_at}")
    print("done.")


if __name__ == "__main__":
    main()
