#!/usr/bin/env python3
"""
generate_dashboard.py -- Build a standalone, offline HTML replica of the
TAA Strategy Library (Dynamic) web artifact.

Reads (same row model as the web artifact's scanLibrary):
  ~/workspace/taa-repo/data/library_strategy_detail.json  (MODE_REGISTRY modes)
  ~/workspace/taa-repo/data/final_summary_report.csv      (backtest metrics)
  ~/workspace/taa-repo/strategy_*.py                     (repo scan; files with
                                                          no rows appear as "missing")
  <ts-space>/server/data/library_lazy_detail.json        (lazy portfolios)
  ~/workspace/taa-repo/data/equity_curves*.parquet       (equity curves, optional)

Writes:
  taa_library_dashboard.html   (single self-contained file, no external deps)

Re-run any time after adding new algos / re-running backtests:
    python3 tools/generate_dashboard.py

Defensive: missing columns, missing parquet files, or rows without curves
all degrade gracefully instead of crashing.
"""

import ast
import csv
import glob
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

# Repo root = parent of tools/ (this script lives in tools/; issue #32).
# The dashboard HTML is still written at the repo root, as before.
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(REPO, "data", "final_summary_report.csv")
OUT_DIR = REPO
OUT_HTML = os.path.join(OUT_DIR, "taa_library_dashboard.html")

MAX_CURVE_POINTS = 100  # downsample each equity curve to at most this many points


def fnum(v):
    """Parse a float robustly; return None on empty/garbage."""
    if v is None:
        return None
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "none", "null", "na", "n/a", "-"):
        return None
    try:
        x = float(s)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError):
        return None


def split_mode(label):
    """'DMA200Defense [dma200_cash]' -> ('DMA200Defense', 'dma200_cash')."""
    label = (label or "").strip()
    if label.endswith("]") and " [" in label:
        name, mode = label.rsplit(" [", 1)
        return name.strip(), mode[:-1].strip()
    return label, None


def load_quarantined_modes():
    """(file, mode) pairs listed in research/sandbox/QUARANTINE.md.

    Same gate as data/rebuild_site_data.py: the run's CSV carries forward
    stale rows for removed modes (Oct 31, 2026: xsmom_6m_shortonly kept
    its Oct 30 numbers into the post-split run's CSV), and the ranking
    table would otherwise resurrect them. Struck-through rows (promoted
    back) are skipped. Missing/unreadable manifest -> empty set.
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


def load_registry_modes():
    """Mode keys currently defined by root strategy_*.py *REGISTRY* dicts."""
    modes = set()
    for path in glob.glob(os.path.join(REPO, "strategy_*.py")):
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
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
            for k in value.keys:
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    modes.add(k.value)
    return modes


def is_quarantined_mode(file_, mode, quarantined):
    """True if (file, mode) is a manifest-listed mode (stem-prefix aware)."""
    if (file_, mode) in quarantined:
        return True
    if file_.startswith("strategy_") and file_.endswith(".py"):
        stem = file_[9:-3]
        return (file_, stem + "_" + mode) in quarantined
    return False


DETAIL_JSON = os.path.join(REPO, "data", "library_strategy_detail.json")
# Lazy detail JSON: optional enrichment source (allocation, verdict,
# description). The CSV is authoritative for the lazy list; this JSON only
# adds metadata where labels match. Falls back to the legacy ts-spaces
# location on this machine if no repo-local copy exists.
LAZY_JSON = os.path.join(REPO, "data", "library_lazy_detail.json")
if not os.path.exists(LAZY_JSON):
    _legacy = os.environ.get("TAA_LEGACY_LAZY_JSON", "")
    if _legacy and os.path.exists(_legacy):
        LAZY_JSON = _legacy


def label_from_file(file_):
    """Mirror the web artifact: strategy_ma_triple.py -> 'Ma Triple'."""
    base = file_
    if base.startswith("strategy_"):
        base = base[len("strategy_") :]
    if base.endswith(".py"):
        base = base[:-3]
    return " ".join(p[:1].upper() + p[1:] for p in base.split("_") if p)


_DETAIL_CACHE = None


def load_detail_entries():
    """Modes discovered from MODE_REGISTRY (the repo's own indexer output).

    Falls back to regex-parsing MODE_REGISTRY from the .py files when the
    JSON index is absent, so the dashboard never silently undercounts.
    Returns a list of dicts with file/label/mode/verdict/tickers/start/end/
    cagr_pct/maxdd_pct/sharpe/equity.
    """
    global _DETAIL_CACHE
    if _DETAIL_CACHE is not None:
        return _DETAIL_CACHE
    entries = _read_detail_entries()
    _DETAIL_CACHE = entries
    return entries


def _read_detail_entries():
    if os.path.exists(DETAIL_JSON):
        try:
            with open(DETAIL_JSON, encoding="utf-8") as f:
                entries = json.load(f).get("entries", [])
            print("detail index: %d entries" % len(entries))
            return entries
        except Exception as e:
            print("WARNING: could not read %s: %s" % (DETAIL_JSON, e), file=sys.stderr)
    # Fallback: regex-parse MODE_REGISTRY keys from each strategy file.
    import re

    entries = []
    for path in sorted(glob.glob(os.path.join(REPO, "strategy_*.py"))):
        file_ = os.path.basename(path)
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                src = f.read()
        except OSError:
            continue
        modes = []
        # Match any *REGISTRY name (MODE_REGISTRY, DEFROT_MODE_REGISTRY, ...).
        m = re.search(r"\w*REGISTRY\s*=\s*\{", src)
        if m:
            depth = 0
            start = m.start()
            end = m.end()
            for i, ch in enumerate(src[m.end() - 1 :], start=m.end() - 1):
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            block = src[start:end]
            # mode keys are the 4-space-indented quoted keys at the top level
            # of the registry literal.
            modes = re.findall(r'^\s{4}["\']([^"\']+)["\']\s*:', block, re.M)
        if not modes:
            # registry may use a different variable name; treat file as one mode
            entries.append(
                {
                    "file": file_,
                    "label": label_from_file(file_),
                    "mode": None,
                    "verdict": "",
                    "tickers": [],
                    "start": None,
                    "end": None,
                    "cagr_pct": None,
                    "maxdd_pct": None,
                    "sharpe": None,
                    "equity": [],
                }
            )
        else:
            for mode in modes:
                entries.append(
                    {
                        "file": file_,
                        "label": "%s [%s]" % (label_from_file(file_), mode),
                        "mode": mode,
                        "verdict": "",
                        "tickers": [],
                        "start": None,
                        "end": None,
                        "cagr_pct": None,
                        "maxdd_pct": None,
                        "sharpe": None,
                        "equity": [],
                    }
                )
    print("detail index missing; regex-parsed %d modes from .py files" % len(entries))
    return entries


def load_lazy_entries():
    """Lazy portfolios, same source the web artifact uses, with CSV fallback."""
    if os.path.exists(LAZY_JSON):
        try:
            with open(LAZY_JSON, encoding="utf-8") as f:
                entries = json.load(f).get("entries", [])
            print("lazy detail: %d entries" % len(entries))
            return entries, "json"
        except Exception as e:
            print("WARNING: could not read %s: %s" % (LAZY_JSON, e), file=sys.stderr)
    return [], "none"


_SYNTHETIC_CACHE = {}
_COMPUTATION_CACHE = {}
_MAX_DATA_DATE = None


def _get_max_data_date():
    """Last actual trading day with data (caps future end-dates)."""
    global _MAX_DATA_DATE
    if _MAX_DATA_DATE is not None:
        return _MAX_DATA_DATE
    try:
        import pandas as pd

        px = pd.read_csv(os.path.join(REPO, "data", "taa_prices.csv"), index_col=0, parse_dates=True)
        _MAX_DATA_DATE = px.index.max().strftime("%Y-%m-%d")
    except Exception:
        from datetime import date

        _MAX_DATA_DATE = date.today().strftime("%Y-%m-%d")
    return _MAX_DATA_DATE


def _cap_end_date(end):
    """Cap end dates at the last actual trading day (no future dates)."""
    if not end:
        return end
    maxd = _get_max_data_date()
    try:
        if str(end)[:10] > maxd:
            return maxd
    except Exception:
        pass
    return end


def _detect_synthetic(file_):
    """True if the strategy uses synthetic data (docstring or paper map)."""
    if file_ in _SYNTHETIC_CACHE:
        return _SYNTHETIC_CACHE[file_]
    result = False
    try:
        path = os.path.join(REPO, file_)
        with open(path, encoding="utf-8", errors="ignore") as f:
            head = f.read(12000).lower()
        if "synthetic" in head:
            result = True
    except Exception:
        pass
    if not result:
        try:
            import csv as _csv

            pmap = os.path.join(REPO, "data", "paper_algorithm_map.csv")
            with open(pmap, encoding="utf-8", errors="ignore") as f:
                for row in _csv.DictReader(f):
                    if (row.get("file") or "").strip() == file_:
                        blob = " ".join(str(v or "") for v in row.values()).lower()
                        if "synthetic" in blob:
                            result = True
                            break
        except Exception:
            pass
    _SYNTHETIC_CACHE[file_] = result
    return result


def _detect_computation(file_):
    """Describe where the numbers come from (local vs published)."""
    if file_ in _COMPUTATION_CACHE:
        return _COMPUTATION_CACHE[file_]
    result = "Locally computed by our backtest engine"
    try:
        path = os.path.join(REPO, file_)
        with open(path, encoding="utf-8", errors="ignore") as f:
            head = f.read(12000)
        low = head.lower()
        if "cboe" in low and ("published" in low or "official" in low or "cdn" in low):
            result = "Returns from CBOE-published index values (downloaded from CBOE), not locally computed"
        elif "official" in low and "daily" in low and "history" in low:
            result = "Returns from officially published index values, not locally computed"
    except Exception:
        pass
    _COMPUTATION_CACHE[file_] = result
    return result


_DOC_HEADER_RE = re.compile(
    r"^(SOURCE|ALGORITHM INTUITION|WHEN IT WORKS|WHEN IT DOESN['\u2019]T|"
    r"PAPER-UNIQUE ITEMS|DRAWDOWN ANATOMY|WHERE TO FIND RESULTS|"
    r"MAINTENANCE NOTE FOR AI AGENTS):\s*$",
    re.M,
)

PAPERMAP_PATH = os.path.join(REPO, "data", "paper_algorithm_map.csv")
_PAPER_FIELDS = (
    "algorithm",
    "authors",
    "year",
    "title",
    "source_url",
    "base_rule",
    "deviation",
    "status",
    "results_comparison",
    "what_it_is",
    "improves_upon",
    "when_it_works",
    "when_it_doesnt",
)


def load_paper_map():
    """First paper_algorithm_map.csv row per strategy file -> {file: {field: value}}."""
    by_file = {}
    try:
        with open(PAPERMAP_PATH, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                file_ = (r.get("file") or "").strip()
                if file_ and file_ not in by_file:
                    by_file[file_] = {k: (r.get(k) or "").strip() for k in _PAPER_FIELDS}
    except OSError:
        print("WARNING: paper map not found: %s" % PAPERMAP_PATH, file=sys.stderr)
    print("paper map: %d files" % len(by_file))
    return by_file


def load_strategy_docs():
    """Per-strategy 'how it works' content (AST parse, no imports).

    Primary source: data/paper_algorithm_map.csv (keyed by file basename).
    The .py 7-section module docstring supplies DRAWDOWN ANATOMY (no CSV
    column exists) and ALGORITHM INTUITION as fallback when a file has no
    paper-map row. MAINTENANCE NOTE is excluded (for AI agents, not users).
    Files with neither source are skipped silently.

    Returns {basename: {"paper": {field: value} | None,
                        "intuition": str, "drawdown": str}}.
    """
    paper = load_paper_map()
    docs = {}
    for path in sorted(glob.glob(os.path.join(REPO, "strategy_*.py"))):
        base = os.path.basename(path)
        pm = paper.get(base)
        intuition = drawdown = ""
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                tree = ast.parse(f.read(), filename=path)
        except (SyntaxError, ValueError, OSError):
            tree = None
        if tree is not None:
            doc = ast.get_docstring(tree)
            if doc:
                sections = {}
                matches = list(_DOC_HEADER_RE.finditer(doc))
                for i, m in enumerate(matches):
                    start = m.end()
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(doc)
                    text = doc[start:end].strip()
                    key = m.group(1).replace("\u2019", "'")
                    if key == "MAINTENANCE NOTE FOR AI AGENTS":
                        continue
                    if text:
                        sections[key] = text
                intuition = sections.get("ALGORITHM INTUITION", "")
                drawdown = sections.get("DRAWDOWN ANATOMY", "")
        if pm is None and not intuition and not drawdown:
            continue
        docs[base] = {"paper": pm, "intuition": intuition, "drawdown": drawdown}
    n_paper = sum(1 for v in docs.values() if v["paper"])
    print("strategy docs: %d files (%d with paper-map rows)" % (len(docs), n_paper))
    return docs


def md_to_html(md):
    """Minimal Markdown -> HTML for the builder-grade spec files.

    Handles headers, bold/italic/inline-code, fenced code blocks, tables,
    bulleted/numbered lists, blockquotes, and rules. Not a full CommonMark
    parser -- specs use a small, predictable subset.
    """
    import html as _html

    lines = md.split("\n")
    out = []
    i = 0
    in_code = False
    code_buf = []
    list_stack = []

    def close_lists():
        while list_stack:
            out.append("</%s>" % list_stack.pop())

    def inline(s):
        s = _html.escape(s)
        s = re.sub(r"`([^`]+)`", lambda m: "<code>%s</code>" % m.group(1), s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
        return s

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                out.append("<pre><code>%s</code></pre>" % _html.escape("\n".join(code_buf)))
                code_buf = []
                in_code = False
            else:
                close_lists()
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue
        if not stripped:
            close_lists()
            i += 1
            continue
        # Table: header row followed by a delimiter row.
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?[\s:\-|]+\|?$", lines[i + 1].strip()):
            close_lists()
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            body_rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                body_rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append(
                '<div class="table-wrap"><table><thead><tr>%s</tr></thead>'
                '<tbody>%s</tbody></table></div>'
                % (
                    "".join("<th>%s</th>" % inline(h) for h in headers),
                    "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r) for r in body_rows),
                )
            )
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            close_lists()
            lvl = min(len(m.group(1)) + 3, 6)
            out.append("<h%d>%s</h%d>" % (lvl, inline(m.group(2)), lvl))
            i += 1
            continue
        if re.match(r"^(\*{3,}|-{3,}|_{3,})$", stripped):
            close_lists()
            out.append("<hr>")
            i += 1
            continue
        m = re.match(r"^\s*[-*]\s+(.*)$", line)
        if m:
            if not list_stack or list_stack[-1] != "ul":
                close_lists()
                out.append("<ul>")
                list_stack.append("ul")
            out.append("<li>%s</li>" % inline(m.group(1)))
            i += 1
            continue
        m = re.match(r"^\s*\d+[.)]\s+(.*)$", line)
        if m:
            if not list_stack or list_stack[-1] != "ol":
                close_lists()
                out.append("<ol>")
                list_stack.append("ol")
            out.append("<li>%s</li>" % inline(m.group(1)))
            i += 1
            continue
        m = re.match(r"^>\s?(.*)$", stripped)
        if m:
            close_lists()
            out.append("<blockquote>%s</blockquote>" % inline(m.group(1)))
            i += 1
            continue
        close_lists()
        out.append("<p>%s</p>" % inline(stripped))
        i += 1
    close_lists()
    return "\n".join(out)


def load_strategy_specs():
    """Builder-grade implementation specs, keyed by strategy file basename.

    One file per strategy at docs/specs/<strategy>.md (AGENT_PROCEDURES
    section 4.4); converted to HTML once at build time and rendered as the
    "Algorithm Strat" section on the per-strategy detail page
    (TAA_SITE_DESIGN.md). Specs ship through the author -> independent-review
    pipeline; review status is tracked by the spec rollout.
    Returns {basename.py: html}.
    """
    specs = {}
    d = os.path.join(REPO, "docs", "specs")
    if not os.path.isdir(d):
        print("WARNING: specs dir missing: %s" % d, file=sys.stderr)
        return specs
    for path in sorted(glob.glob(os.path.join(d, "strategy_*.md"))):
        base = os.path.basename(path)[:-3] + ".py"  # strategy_x.md -> .py
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                specs[base] = md_to_html(f.read())
        except OSError as e:
            print("WARNING: could not read %s: %s" % (path, e), file=sys.stderr)
    print("strategy specs: %d files" % len(specs))
    return specs


def load_rows():
    try:
        strat_files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(REPO, "strategy_*.py")))
    except OSError:
        strat_files = []
    name_set = set(strat_files)

    # ---- CSV summary rows (only for files still in the repo) ----
    # Quarantined modes are dropped even though their file still exists:
    # the run's CSV carries stale rows for removed modes, and the file
    # filter alone cannot tell them from live modes. Modes back in the
    # registry are kept.
    summary_by_identity = {}
    quarantined = load_quarantined_modes()
    registry_modes = load_registry_modes()
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                file_ = (r.get("File") or "").strip()
                if file_ not in name_set:
                    continue
                label = (r.get("Strategy") or "").strip() or label_from_file(file_)
                _name, _mode = split_mode(label)
                if _mode and _mode not in registry_modes and is_quarantined_mode(file_, _mode, quarantined):
                    continue
                ident = (file_, label)
                if ident not in summary_by_identity:
                    summary_by_identity[ident] = r
    else:
        print("WARNING: %s not found." % CSV_PATH, file=sys.stderr)

    def csv_tickers(r):
        raw = (r.get("Tickers_Used") or "").strip()
        return [t.strip().strip('"').strip("'") for t in raw.split(",") if t.strip().strip('"').strip("'")]

    def base_row(file_, label, kind):
        name, mode = split_mode(label)
        return {
            "label": label,
            "name": name,
            "mode": mode,
            "file": file_,
            "kind": kind,
            "verdict": "",
            "start": None,
            "end": None,
            "cagr": None,
            "sharpe": None,
            "maxdd": None,
            "vol": None,
            "maxMonthlyDD": None,
            "worstMonth": None,
            "ytd": None,
            "oneYear": None,
            "taxLT": None,
            "taxST": None,
            "turnover": None,
            "avgHold": None,
            "benchCagr": None,
            "benchMaxdd": None,
            "composition": "",
            "tickers": [],
            "hasCurve": False,
            "synthetic": _detect_synthetic(file_),
            "computation": _detect_computation(file_),
            "n_positions": None,
        }

    rows = []
    represented = set()

    # ---- 1. Detail-index modes (MODE_REGISTRY discoveries) ----
    for e in load_detail_entries():
        file_ = str(e.get("file") or "")
        if file_ not in name_set:
            continue
        label = str(e.get("label") or "").strip() or label_from_file(file_)
        if label.startswith("Lazy:"):
            continue
        ident = (file_, label)
        if ident in represented:
            continue
        represented.add(ident)
        s = summary_by_identity.get(ident, {})
        row = base_row(file_, label, "strategy")
        # CSV metrics take precedence; fall back to the detail index (percent -> ratio).
        cagr_pct = fnum(e.get("cagr_pct"))
        maxdd_pct = fnum(e.get("maxdd_pct"))
        row["cagr"] = fnum(s.get("CAGR")) if s else None
        if row["cagr"] is None and cagr_pct is not None:
            row["cagr"] = cagr_pct / 100
        row["maxdd"] = fnum(s.get("MaxDD")) if s else None
        if row["maxdd"] is None and maxdd_pct is not None:
            row["maxdd"] = maxdd_pct / 100
        row["sharpe"] = (fnum(s.get("Sharpe")) if s else None) or fnum(e.get("sharpe"))
        row["vol"] = fnum(s.get("Vol")) if s else None
        row["maxMonthlyDD"] = fnum(s.get("MaxMonthlyDD")) if s else None
        row["worstMonth"] = fnum(s.get("WorstMonth")) if s else None
        row["ytd"] = fnum(s.get("YTD")) if s else None
        row["oneYear"] = fnum(s.get("1YR")) if s else None
        row["taxLT"] = fnum(s.get("Tax_LT_Pct")) if s else None
        row["taxST"] = fnum(s.get("Tax_ST_Pct")) if s else None
        row["turnover"] = fnum(s.get("Tax_Turnover")) if s else None
        row["avgHold"] = fnum(s.get("Tax_AvgHoldDays")) if s else None
        row["benchCagr"] = fnum(s.get("Benchmark_CAGR")) if s else None
        row["benchMaxdd"] = fnum(s.get("Benchmark_MaxDD")) if s else None
        row["start"] = ((s.get("Start") or "")[:10] or None) if s else None
        if not row["start"]:
            row["start"] = str(e.get("start") or "")[:10] or None
        row["end"] = ((s.get("End") or "")[:10] or None) if s else None
        if not row["end"]:
            row["end"] = str(e.get("end") or "")[:10] or None
        row["composition"] = (s.get("Current_Composition") or "").strip() if s else ""
        tickers = csv_tickers(s) if s else []
        if not tickers and isinstance(e.get("tickers"), list):
            tickers = [str(t) for t in e["tickers"] if str(t).strip()]
        row["tickers"] = tickers
        row["verdict"] = str(e.get("verdict") or "")
        if not row["mode"] and e.get("mode"):
            row["mode"] = str(e["mode"])
        if e.get("n_positions") is not None:
            try:
                row["n_positions"] = int(e["n_positions"])
            except (TypeError, ValueError):
                pass
        rows.append(row)

    # ---- 2. CSV-only rows (backtest ran, not in the mode index) ----
    for ident, s in summary_by_identity.items():
        if ident in represented:
            continue
        represented.add(ident)
        file_, label = ident
        row = base_row(file_, label, "strategy")
        # Lazy portfolios are housed as modes of strategy_lazy.py ("Lazy: ...")
        # in current run output (older runs used portfolios.py rows). They are
        # portfolios, not strategy modes: mark them so the kind="lazy"
        # badge, type filter, and portfolio detail view apply.
        if file_ == "strategy_lazy.py" and label.startswith("Lazy:"):
            row["kind"] = "lazy"
        row["start"] = (s.get("Start") or "")[:10] or None
        row["end"] = (s.get("End") or "")[:10] or None
        row["cagr"] = fnum(s.get("CAGR"))
        row["sharpe"] = fnum(s.get("Sharpe"))
        row["maxdd"] = fnum(s.get("MaxDD"))
        row["vol"] = fnum(s.get("Vol"))
        row["maxMonthlyDD"] = fnum(s.get("MaxMonthlyDD"))
        row["worstMonth"] = fnum(s.get("WorstMonth"))
        row["ytd"] = fnum(s.get("YTD"))
        row["oneYear"] = fnum(s.get("1YR"))
        row["taxLT"] = fnum(s.get("Tax_LT_Pct"))
        row["taxST"] = fnum(s.get("Tax_ST_Pct"))
        row["turnover"] = fnum(s.get("Tax_Turnover"))
        row["avgHold"] = fnum(s.get("Tax_AvgHoldDays"))
        row["benchCagr"] = fnum(s.get("Benchmark_CAGR"))
        row["benchMaxdd"] = fnum(s.get("Benchmark_MaxDD"))
        row["composition"] = (s.get("Current_Composition") or "").strip()
        row["tickers"] = csv_tickers(s)
        rows.append(row)

    # ---- 3. Strategy files with no rows at all -> one "missing" row each ----
    files_with_rows = {file_ for (file_, _label) in represented}
    for file_ in strat_files:
        if file_ in files_with_rows:
            continue
        row = base_row(file_, label_from_file(file_), "strategy")
        rows.append(row)

    # ---- 4. Lazy portfolios ----
    # The CSV is authoritative for the lazy list (158 rows, current metrics).
    # The lazy JSON (when present) only enriches with allocation/verdict/
    # description; it must never shrink the list (it once held just 70).
    # JSON "portfolio" names map to CSV labels as "Lazy: " + name, matching
    # the equity-curve column naming.
    lazy_entries, lazy_src = load_lazy_entries()
    lazy_by_label = {}
    for e in lazy_entries or []:
        name = str(e.get("portfolio") or "").strip()
        if name:
            lazy_by_label["Lazy: " + name] = e
            lazy_by_label[name] = e
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if (r.get("File") or "").strip() != "portfolios.py":
                    continue
                label = (r.get("Strategy") or "").strip()
                if not label:
                    continue
                row = base_row("portfolios.py", label, "lazy")
                row["start"] = (r.get("Start") or "")[:10] or None
                row["end"] = (r.get("End") or "")[:10] or None
                row["cagr"] = fnum(r.get("CAGR"))
                row["sharpe"] = fnum(r.get("Sharpe"))
                row["maxdd"] = fnum(r.get("MaxDD"))
                row["ytd"] = fnum(r.get("YTD"))
                row["oneYear"] = fnum(r.get("1YR"))
                row["composition"] = (r.get("Current_Composition") or "").strip()
                row["tickers"] = csv_tickers(r)
                e = lazy_by_label.get(label)
                if e:
                    row["verdict"] = str(e.get("verdict") or "")
                    alloc = e.get("allocation") if isinstance(e.get("allocation"), list) else []
                    comp_parts, ticks = [], []
                    for a in alloc:
                        if not isinstance(a, dict):
                            continue
                        t = str(a.get("ticker") or "").strip()
                        w = str(a.get("weight") or "").strip()
                        if t:
                            ticks.append(t)
                            comp_parts.append(("%s %s" % (t, w)).strip())
                    if ticks:
                        row["tickers"] = ticks
                    if comp_parts:
                        row["composition"] = ", ".join(comp_parts)
                rows.append(row)

    for i, r in enumerate(rows):
        r["i"] = i
        # Cap end dates at the last actual trading day (no future dates).
        r["end"] = _cap_end_date(r["end"])
    return rows


def downsample(days, values, max_points):
    """Evenly-spaced downsample keeping first/last; drops NaN/non-positive."""
    pts = []
    for d, v in zip(days, values, strict=False):
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fv) and fv > 0:
            pts.append([int(d), round(fv, 4)])
    if len(pts) <= max_points:
        return pts
    step = (len(pts) - 1) / (max_points - 1)
    idx = sorted({int(round(k * step)) for k in range(max_points)})
    idx[-1] = len(pts) - 1
    return [pts[j] for j in idx]


def load_curves(labels, detail_entries=None):
    """Return (curves dict, benchmark list, stats dict). Graceful if pandas/parquet missing.

    Curves come from the equity-curve parquet shards first; labels still
    missing are filled from the detail index's embedded equity arrays
    (same source the web artifact's detail view uses).
    """
    curves, bench, stats = {}, [], {}
    try:
        import pandas as pd
    except ImportError:
        print("WARNING: pandas not available -- skipping equity curves.", file=sys.stderr)
        pd = None

    wanted = set(labels) | {"SPY Buy & Hold"}
    per_file = {}
    if pd is not None:
        # Load every equity-curve shard the runner ever wrote
        # ("equity_curves.parquet", ".shardN", ".batchN", ...). Newest file
        # wins for duplicate labels, so fresher runs override stale ones.
        def _mtime(p):
            try:
                return os.path.getmtime(p)
            except OSError:
                return 0

        eq_paths = sorted(glob.glob(os.path.join(REPO, "data", "equity_curves*.parquet")), key=_mtime, reverse=True)
        for path in eq_paths:
            try:
                df = pd.read_parquet(path)
            except Exception as e:
                print("WARNING: could not read %s: %s" % (path, e), file=sys.stderr)
                continue
            keep = [c for c in df.columns if c in wanted and c not in per_file]
            if not keep:
                continue
            days = (df.index - pd.Timestamp("1970-01-01")).days.to_numpy()
            for c in keep:
                per_file[c] = (days, df[c].to_numpy())
    # Fill gaps from the detail index (timestamps are ms -> convert to days).
    if detail_entries:
        for e in detail_entries:
            label = str(e.get("label") or "")
            if not label or label in per_file or label.startswith("Lazy:"):
                continue
            pts = e.get("equity")
            if not isinstance(pts, list) or len(pts) < 2:
                continue
            days, vals = [], []
            for p in pts:
                try:
                    ms, v = float(p[0]), float(p[1])
                except (TypeError, ValueError, IndexError):
                    continue
                if math.isfinite(ms) and math.isfinite(v) and v > 0:
                    days.append(int(ms // 86400000))
                    vals.append(v)
            if len(days) >= 2:
                import numpy as np

                per_file[label] = (np.array(days), np.array(vals))
    if "SPY Buy & Hold" in per_file:
        d, v = per_file.pop("SPY Buy & Hold")
        bench = downsample(d, v, 240)
    for label in labels:
        if label in per_file:
            d, v = per_file[label]
            curves[label] = downsample(d, v, MAX_CURVE_POINTS)
            if pd is not None:
                stats[label] = _year_stats(d, v)
    print("curves embedded for %d/%d rows; benchmark points: %d" % (len(curves), len(labels), len(bench)))
    return curves, bench, stats


def _year_stats(days, values):
    """Best/worst full calendar-year return and % positive months, in percent."""
    import pandas as pd

    try:
        s = pd.Series(values, index=pd.to_datetime(days, unit="D", origin="1970-01-01"))
        s = s.dropna()
        s = s[s > 0]
        if len(s) < 24:
            return {"bestY": None, "worstY": None, "posM": None}
        m = s.resample("ME").last().dropna()
        mr = m.pct_change().dropna()
        if len(mr) < 12:
            return {"bestY": None, "worstY": None, "posM": None}
        yrs = mr.groupby(mr.index.year).apply(lambda x: (1 + x).prod() - 1 if len(x) == 12 else float("nan"))
        yrs = yrs.dropna()
        return {
            "bestY": round(float(yrs.max()) * 100, 2) if len(yrs) else None,
            "worstY": round(float(yrs.min()) * 100, 2) if len(yrs) else None,
            "posM": round(float((mr > 0).mean()) * 100, 1),
        }
    except Exception:
        return {"bestY": None, "worstY": None, "posM": None}


def repo_stats(rows):
    strat_rows = [r for r in rows if r["kind"] == "strategy"]
    lazy_rows = [r for r in rows if r["kind"] == "lazy"]
    files = {r["file"] for r in strat_rows if r["file"]}
    lazy = len(lazy_rows)
    # A file "awaits results" when none of its rows carries any result metric.
    awaiting = sum(
        1
        for f in files
        if not any(
            r["file"] == f and (r["cagr"] is not None or r["sharpe"] is not None or r["maxdd"] is not None)
            for r in strat_rows
        )
    )
    try:
        mtime = datetime.fromtimestamp(os.path.getmtime(CSV_PATH), tz=timezone.utc)
        updated = mtime.strftime("%b %d, %Y")
    except OSError:
        updated = "unknown"
    # Run provenance (Oct 16, 2026): state whether data was rebuilt/refreshed
    # and caches rebuilt for the run behind this CSV.
    prov = {}
    try:
        with open(os.path.join(REPO, "data", "run_provenance.json")) as _pf:
            prov = json.load(_pf)
    except (OSError, ValueError):
        prov = {}
    return {
        "activeFiles": len(files),
        "lazyCount": lazy,
        "ranked": len(rows),
        "awaiting": awaiting,
        # Mode-row rule (TAA_SITE_DESIGN.md): every strategy row is one mode;
        # counts name their units. "missing" file rows carry no mode.
        "modeCount": sum(1 for r in strat_rows if r["mode"]),
        "libraryRecords": len(files) + lazy,
        "updated": updated,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "provDataAsof": prov.get("data_asof", "unknown"),
        "provRefreshed": "yes" if prov.get("refresh_data") else "no",
        "provCachesRebuilt": "yes" if prov.get("rebuild_stale_caches") else "no",
        "provPreflight": "yes" if prov.get("preflight_ran") else "no",
    }


CSS = """
:root {
  color-scheme: light dark;
  --bg: #f4f7f5; --surface: #ffffff; --surface-alt: #e9efeb;
  --text: #17211c; --dim: #647169; --border: #cad5ce;
  --accent: #0d7a5f; --accent-strong: #075a46;
  --danger: #b5483e; --danger-soft: #f3dfdc;
  --warning: #9a680f; --warning-soft: #f5e8c8;
  --navy: #17384a;
  --shadow: 0 12px 34px rgba(18, 55, 42, 0.09);
  --radius: 10px;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f1713; --surface: #18231d; --surface-alt: #202e27;
    --text: #eef4ef; --dim: #a9b7ae; --border: #34483c;
    --accent: #56caa6; --accent-strong: #83ddc0;
    --danger: #f08b80; --danger-soft: #452622;
    --warning: #efc36a; --warning-soft: #40351f;
    --navy: #9bcce3;
    --shadow: 0 14px 38px rgba(0, 0, 0, 0.26);
  }
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; min-width: 0; background: var(--bg); color: var(--text);
  font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; line-height: 1.45; }
button, input, select { font: inherit; }
button { -webkit-tap-highlight-color: transparent; }
.tabular { font-variant-numeric: tabular-nums; }
.focus-ring:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
.app-shell { width: min(1180px, 100%); margin: 0 auto; padding: 22px 16px 64px; }
.masthead { display: grid; gap: 24px; padding: 18px 0 26px; border-bottom: 1px solid var(--border); }
.coverage-title { margin: 0; font: 500 clamp(2.5rem, 12vw, 5.4rem)/0.92 Georgia, serif; letter-spacing: -0.045em; }
.coverage-title span { color: var(--accent); }
.mast-meta { color: var(--dim); margin: 14px 0 0; max-width: 62ch; }
.metrics-strip { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); border: 1px solid var(--border); background: var(--border); gap: 1px; }
.metric { background: var(--surface); padding: 14px 15px; min-width: 0; }
.metric b { display: block; font: 500 1.8rem/1 Georgia, serif; margin-bottom: 6px; }
.metric span { color: var(--dim); font-size: 0.72rem; font-weight: 750; }
.toolbar { display: flex; flex-wrap: wrap; gap: 9px; align-items: center; justify-content: space-between; margin: 22px 0; }
.timestamp { color: var(--dim); font-size: 0.8rem; }
.button { appearance: none; border: 1px solid var(--border); background: var(--surface); color: var(--text);
  min-height: 44px; padding: 10px 14px; font-weight: 760; cursor: pointer; border-radius: 3px; }
.button.primary { background: var(--accent); border-color: var(--accent); color: white; }
.library-head { display: grid; gap: 14px; margin: 32px 0 14px; }
.library-head h2 { margin: 0; font: 500 clamp(2rem, 8vw, 3.4rem)/1 Georgia, serif; letter-spacing: -0.035em; }
.filters { display: grid; grid-template-columns: 1fr; gap: 9px; }
.field { min-width: 0; }
.field label { display: block; margin-bottom: 5px; color: var(--dim); font-size: 0.72rem; font-weight: 800; }
.field input, .field select { width: 100%; min-height: 44px; border: 1px solid var(--border); border-radius: 0;
  background: var(--surface); color: var(--text); padding: 9px 11px; }
.results-line { display: flex; gap: 12px; justify-content: space-between; color: var(--dim); font-size: .8rem; margin: 12px 1px; }
.rank-list { display: grid; gap: 10px; }
.rank-row { appearance: none; width: 100%; text-align: left; color: var(--text); background: var(--surface);
  border: 1px solid var(--border); padding: 0; cursor: pointer; box-shadow: var(--shadow);
  display: grid; grid-template-columns: 48px minmax(0, 1fr); font: inherit; }
.rank-index { display: grid; place-items: start center; padding-top: 17px; color: var(--dim); font: 500 1rem/1 Georgia, serif; }
.rank-main { min-width: 0; padding: 15px 15px 14px 0; }
.rank-name { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.rank-name strong { overflow-wrap: anywhere; }
.mode { color: var(--accent-strong); font: 760 .67rem/1.3 ui-monospace, SFMono-Regular, Menlo, monospace; }
.file { color: var(--dim); font: 11px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace; overflow-wrap: anywhere; margin-top: 3px; }
.row-metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1px; background: var(--border); border: 1px solid var(--border); margin-top: 13px; }
.row-metric { background: var(--surface-alt); padding: 8px 9px; min-width: 0; }
.row-metric span { display: block; color: var(--dim); font-size: .62rem; font-weight: 800; text-transform: uppercase; letter-spacing: .04em; }
.row-metric b { display: block; margin-top: 3px; font: 500 1rem/1.1 Georgia, serif; font-variant-numeric: tabular-nums; }
.badge-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.type-badge { display: inline-block; padding: 4px 7px; font-size: .64rem; line-height: 1.1; font-weight: 850;
  letter-spacing: .035em; text-transform: uppercase; background: var(--surface-alt); color: var(--navy); }
.type-badge.lazy { background: var(--warning-soft); color: var(--warning); }
.row-summary { min-width: 0; }
.row-facts { display: flex; gap: 6px 12px; flex-wrap: wrap; margin-top: 8px; color: var(--dim); font-size: .68rem; font-weight: 700; }
.load-more { display: block; margin: 18px auto 0; }
.empty { background: var(--surface); border: 1px solid var(--border); padding: 34px 20px; text-align: center; color: var(--dim); }
.back { appearance: none; border: 0; background: none; color: var(--accent-strong); padding: 10px 0; font-weight: 800; cursor: pointer; font-size: 1rem; }
.eyebrow { color: var(--accent); font-size: .78rem; font-weight: 800; letter-spacing: .11em; text-transform: uppercase; margin: 0 0 12px; }
.detail-head h2 { margin: 0; font: 500 clamp(2rem,8vw,3.9rem)/.98 Georgia,serif; letter-spacing: -.035em; overflow-wrap: anywhere; }
.detail-period { color: var(--accent-strong); font-size: .86rem; font-weight: 800; margin: 8px 0 0; font-variant-numeric: tabular-nums; }
.lede { color: var(--dim); margin: 10px 0 0; max-width: 76ch; }
.detail-meta { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); border: 1px solid var(--border); background: var(--border); gap: 1px; margin: 22px 0; }
.meta-item { background: var(--surface); padding: 15px 16px; min-width: 0; }
.meta-item span { display: block; color: var(--dim); font-size: .7rem; font-weight: 800; letter-spacing: .04em; text-transform: uppercase; margin-bottom: 5px; }
.meta-item strong { font-size: .88rem; overflow-wrap: anywhere; font-weight: 600; }
.performance-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); border: 1px solid var(--border); background: var(--border); gap: 1px; margin: 0 0 22px; }
.performance-stat { background: var(--surface); padding: 15px 16px; min-width: 0; }
.performance-stat span { display: block; color: var(--dim); font-size: .67rem; font-weight: 800; letter-spacing: .04em; text-transform: uppercase; margin-bottom: 5px; }
.performance-stat strong { display: block; font: 500 1.28rem/1.15 Georgia,serif; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.performance-stat.primary { border-top: 3px solid var(--accent); padding-top: 12px; }
.performance-stat.primary strong { color: var(--accent-strong); font-size: 1.55rem; }
.ticker-panel { border-top: 1px solid var(--border); padding-top: 17px; margin-bottom: 30px; }
.ticker-panel h3 { font-size: .8rem; color: var(--dim); text-transform: uppercase; letter-spacing: .05em; margin: 0 0 10px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { background: var(--surface-alt); padding: 5px 7px; font: 750 11px/1.3 ui-monospace, SFMono-Regular, Menlo, monospace; }
.muted { color: var(--dim); }
.chart-grid { display: grid; gap: 20px; margin-bottom: 24px; }
.chart-block { background: var(--surface); border: 1px solid var(--border); padding: 14px 8px 8px; box-shadow: var(--shadow); min-width: 0; }
.chart-block h3 { font-size: .9rem; margin: 0 0 8px; padding: 0 8px; font-weight: 600; }
.chart-frame { width: 100%; min-width: 0; background: var(--bg); border: 1px solid var(--border); }
.chart-frame svg { width: 100%; height: auto; display: block; }
.chart-frame text { fill: var(--dim); font: 11px ui-sans-serif,system-ui,sans-serif; }
.chart-frame .grid { stroke: var(--border); stroke-width: 1; }
.chart-frame .axis { stroke: var(--dim); stroke-width: 1; }
.chart-frame .equity-line { fill: none; stroke: var(--accent); stroke-width: 2.2; }
.chart-frame .benchmark-line { fill: none; stroke: var(--dim); stroke-width: 1.8; stroke-dasharray: 7 5; }
.chart-frame .dd-line { fill: none; stroke: #b54a3f; stroke-width: 1.7; }
.chart-frame .dd-area { fill: rgba(181,74,63,0.24); }
.chart-legend { display: flex; flex-wrap: wrap; gap: 14px; margin: 0 0 8px; padding: 0 8px; color: var(--dim); font-size: .74rem; font-weight: 700; }
.legend-item { display: inline-flex; align-items: center; gap: 7px; }
.legend-line { width: 25px; height: 0; border-top: 2px solid var(--accent); }
.legend-line.benchmark { border-color: var(--dim); border-top-style: dashed; }
.detail-error { padding: 36px 20px; color: var(--dim); background: var(--surface); border: 1px solid var(--border); text-align: center; }
.section { margin: 26px 0; }
.section h3 { margin: 0 0 11px; font: 500 1.35rem/1.15 Georgia, serif; }
.doc-text { white-space: pre-wrap; margin: 0 0 16px; line-height: 1.55; }
.doc-text:last-child { margin-bottom: 0; }
.doc-block { margin-bottom: 18px; }
.doc-block:last-child { margin-bottom: 0; }
.doc-block h4 { font-size: 1.02rem; margin: 0 0 6px; font-weight: 600; font-family: Georgia, serif; }
.doc-list { margin: 0 0 16px 20px; line-height: 1.55; padding: 0; }
.doc-list li { margin-bottom: 4px; }
.doc-ep { margin-bottom: 12px; }
.doc-ep:last-child { margin-bottom: 0; }
.doc-ep h5 { font-size: 0.98rem; margin: 0 0 4px; font-weight: 600; }
.table-wrap { background: var(--surface); border: 1px solid var(--border); box-shadow: var(--shadow); overflow: hidden; }
.table-wrap table { width: 100%; border-collapse: collapse; }
.table-wrap th, .table-wrap td { padding: 11px 12px; text-align: left; border-bottom: 1px solid var(--border); font-size: .78rem; vertical-align: top; }
.table-wrap th { color: var(--dim); font-size: .67rem; letter-spacing: .035em; text-transform: uppercase; }
.table-wrap tbody tr:last-child td { border-bottom: 0; }
.table-wrap .num { font-variant-numeric: tabular-nums; text-align: right; }
/* Mode-row rule (TAA_SITE_DESIGN.md): one row per mode, every mode's section open. */
.mode-overview { cursor: default; }
.mode-ov-row { cursor: pointer; }
.mode-ov-row:hover td, .mode-ov-row:focus td { background: var(--surface-alt); }
.mode-ov-row:focus { outline: 2px solid var(--accent); outline-offset: -2px; }
.mode-section { scroll-margin-top: 14px; border-top: 2px solid var(--border); padding-top: 20px; margin: 30px 0; }
.mode-section-head { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; flex-wrap: wrap; margin-bottom: 4px; }
.mode-section-head h3 { margin: 0; font: 500 1.35rem/1.15 Georgia, serif; }
.mode-chip { display: inline-block; background: var(--navy); color: #fff; font: 700 .72rem/1.4 ui-monospace, SFMono-Regular, Menlo, monospace; padding: 4px 10px; border-radius: 20px; }
.algo-strat .spec-body { line-height: 1.55; font-size: .86rem; }
.algo-strat .spec-body h4, .algo-strat .spec-body h5, .algo-strat .spec-body h6 { font-family: Georgia, serif; margin: 18px 0 8px; }
.algo-strat .spec-body h4 { font-size: 1.1rem; }
.algo-strat .spec-body h5 { font-size: 1rem; }
.algo-strat .spec-body h6 { font-size: .92rem; }
.algo-strat .spec-body p { margin: 0 0 12px; }
.algo-strat .spec-body ul, .algo-strat .spec-body ol { margin: 0 0 12px 22px; padding: 0; line-height: 1.55; }
.algo-strat .spec-body li { margin-bottom: 4px; }
.algo-strat .spec-body code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .8rem; background: var(--surface-alt); padding: 1px 5px; border: 1px solid var(--border); }
.algo-strat .spec-body pre { background: var(--surface-alt); border: 1px solid var(--border); padding: 12px; overflow-x: auto; }
.algo-strat .spec-body pre code { background: none; border: 0; padding: 0; }
.algo-strat .spec-body blockquote { border-left: 3px solid var(--accent); margin: 0 0 12px; padding: 6px 12px; color: var(--dim); }
.algo-strat .spec-body hr { border: 0; border-top: 1px solid var(--border); margin: 16px 0; }
.algo-strat .spec-body .table-wrap { margin: 0 0 14px; }
.trailing-returns { margin-bottom: 24px; }
.returns-footnote { margin: 9px 2px 0; color: var(--dim); font-size: .72rem; line-height: 1.45; }
.risk-metrics { margin: 0 0 24px; border-top: 1px solid var(--border); padding-top: 22px; }
.risk-section-head { display: flex; align-items: baseline; justify-content: space-between; gap: 18px; margin-bottom: 12px; flex-wrap: wrap; }
.risk-section-head h3 { margin: 0; font: 500 1.3rem/1.15 Georgia,serif; }
.risk-section-head p, .risk-subsection > p { color: var(--dim); font-size: .76rem; line-height: 1.45; margin: 0; max-width: 68ch; }
.risk-table { border: 1px solid var(--border); background: var(--border); display: grid; gap: 1px; }
.risk-table-head { display: none; }
.risk-row { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 1px; background: var(--border); }
.risk-row > * { background: var(--surface); min-width: 0; }
.risk-label { grid-column: 1 / -1; padding: 11px 12px; }
.risk-label strong { display: block; font-size: .82rem; }
.risk-label span { display: block; color: var(--dim); font-size: .7rem; line-height: 1.4; margin-top: 2px; }
.risk-value { padding: 10px 8px; text-align: right; }
.risk-value span { display: block; color: var(--dim); font-size: .58rem; font-weight: 800; text-transform: uppercase; letter-spacing: .03em; margin-bottom: 3px; }
.risk-value b { font-size: .82rem; font-variant-numeric: tabular-nums; }
.risk-subsection { margin-top: 22px; }
.risk-subsection h4 { font-size: 1.05rem; margin: 0 0 3px; font-weight: 500; font-family: Georgia, serif; }
.risk-subsection > p { margin-bottom: 10px; }
.benchmark-metrics { display: grid; grid-template-columns: 1fr; border: 1px solid var(--border); background: var(--border); gap: 1px; }
.benchmark-metrics > div { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 14px; align-items: start; background: var(--surface); padding: 11px 12px; }
.benchmark-metrics span strong, .benchmark-metrics span small { display: block; }
.benchmark-metrics span strong { font-size: .8rem; }
.benchmark-metrics span small { color: var(--dim); font-size: .68rem; line-height: 1.35; margin-top: 2px; }
.benchmark-metrics > div > b { color: var(--accent-strong); font: 500 1rem/1.2 Georgia,serif; font-variant-numeric: tabular-nums; }
.tax-impact { background: var(--surface-alt); border: 1px solid var(--border); padding: 16px; margin: 26px 0; }
.tax-head h3 { margin: 0 0 3px; font: 500 1.25rem/1.15 Georgia,serif; }
.tax-head p, .tax-pending { color: var(--dim); font-size: .78rem; margin: 0; }
.tax-inputs { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 13px; }
.tax-inputs label { color: var(--dim); font-size: .7rem; font-weight: 800; }
.tax-inputs label > span { display: block; white-space: nowrap; color: var(--text); margin-top: 4px; }
.tax-inputs input { width: 72px; min-height: 40px; border: 1px solid var(--border); background: var(--surface); color: var(--text); padding: 7px 8px; }
.tax-results { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 1px; background: var(--border); border: 1px solid var(--border); margin-top: 12px; }
.tax-results > div { background: var(--surface); padding: 11px; min-width: 0; }
.tax-results span { display: block; color: var(--dim); font-size: .62rem; font-weight: 800; text-transform: uppercase; letter-spacing: .04em; margin-bottom: 4px; }
.tax-results strong { font: 500 1.05rem/1.2 Georgia,serif; font-variant-numeric: tabular-nums; }
.tax-pending { margin-top: 10px; }
.allocation-list { display: flex; flex-wrap: wrap; gap: 7px; }
.allocation-chip { display: inline-flex; gap: 7px; align-items: baseline; background: var(--surface-alt); padding: 6px 8px; }
.allocation-chip b { font: 800 .75rem/1.2 ui-monospace, SFMono-Regular, Menlo, monospace; }
.allocation-chip span { color: var(--dim); font-size: .72rem; font-variant-numeric: tabular-nums; }
.allocation-summaries { display: grid; gap: 18px; margin: 0 0 24px; }
.refresh-note { background: var(--surface-alt); border: 1px solid var(--border); padding: 14px 16px; margin: 0 0 22px; color: var(--dim); font-size: .84rem; }
.refresh-note code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .8rem; color: var(--text); background: var(--surface); padding: 2px 6px; border: 1px solid var(--border); }
.foot { margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--border); color: var(--dim); font-size: .76rem; }
@media (min-width: 700px) {
  .app-shell { padding: 30px 24px 74px; }
  .masthead { grid-template-columns: minmax(0, 1.25fr) minmax(340px, .75fr); align-items: end; gap: 42px; }
  .library-head { grid-template-columns: minmax(0, 1fr) minmax(480px, .9fr); align-items: end; }
  .filters { grid-template-columns: 1.4fr .8fr .8fr; }
  .rank-row { grid-template-columns: 64px minmax(0, 1fr); }
  .rank-main { display: grid; grid-template-columns: minmax(220px, 1.15fr) minmax(330px, .85fr); gap: 20px; align-items: center; padding: 17px 18px 17px 0; }
  .row-metrics { margin-top: 0; }
  .performance-grid { grid-template-columns: repeat(4,minmax(0,1fr)); }
  .detail-meta { grid-template-columns: repeat(4,minmax(0,1fr)); }
  .chart-grid { grid-template-columns: 1fr 1fr; }
  .allocation-summaries { grid-template-columns: 1fr 1fr; }
  .risk-table-head { background: var(--surface-alt); color: var(--dim); font-size: .63rem; font-weight: 800;
    text-transform: uppercase; letter-spacing: .04em; display: grid;
    grid-template-columns: minmax(210px,1.5fr) repeat(3,minmax(92px,.72fr)); }
  .risk-table-head span { padding: 9px 12px; text-align: right; }
  .risk-table-head span:first-child { text-align: left; }
  .risk-row { grid-template-columns: minmax(210px,1.5fr) repeat(3,minmax(92px,.72fr)); }
  .risk-label { grid-column: auto; }
  .risk-value { padding: 12px; }
  .risk-value span { display: none; }
  .benchmark-metrics { grid-template-columns: 1fr 1fr; }
  .tax-results { grid-template-columns: repeat(4,minmax(0,1fr)); }
  .tax-head { display: flex; justify-content: space-between; align-items: end; gap: 18px; }
  .tax-inputs { margin-top: 0; }
  .filters { grid-template-columns: 1.3fr repeat(3,minmax(112px,.55fr)); }
}
@media (max-width: 680px) {
  .performance-grid { grid-template-columns: 1fr 1fr; }
  .chart-frame svg { min-height: 190px; }
}
"""

JS = """
'use strict';
const ROWS = __ROWS_JSON__;
const DOCS = __DOCS_JSON__;
const CURVES = __CURVES_JSON__;
const BENCH = __BENCH_JSON__;
const META = __META_JSON__;
const SPECS = __SPECS_JSON__;

const MS_DAY = 86400000, MS_YEAR = 365.25 * MS_DAY, DASH = '—';
const nf = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const cf = new Intl.DateTimeFormat(undefined, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' });
const state = { search: '', type: 'all', coverage: 'all', synthetic: 'all', sort: 'sharpe', limit: 60, selected: null, anchorRow: null };

function esc(s){ return String(s == null ? '' : s).replace(new RegExp('&','g'),'&amp;').replace(new RegExp('<','g'),'&lt;').replace(new RegExp('>','g'),'&gt;').replace(new RegExp('"','g'),'&quot;'); }
function pct(v){ return (v === null || v === undefined || !isFinite(v)) ? DASH : nf.format(v * 100) + '%'; }
function metric(v, suffix, dec){ if (v === null || v === undefined || !isFinite(v)) return DASH; return v.toFixed(dec === undefined ? 2 : dec) + (suffix || ''); }
function num(v){ return (v === null || v === undefined || !isFinite(v)) ? DASH : nf.format(v); }
function cmpNull(a, b){ if (a === null && b === null) return 0; if (a === null) return 1; if (b === null) return -1; return b - a; }
function fmtDate(iso){ if (!iso) return DASH; const d = new Date(iso + 'T00:00:00Z'); return isNaN(d) ? iso : cf.format(d); }

function toMs(pts){ return pts.map(function(p){ return [p[0] * MS_DAY, p[1]]; }); }
function rebase(s){ const v = s.filter(function(p){ return isFinite(p[0]) && isFinite(p[1]) && p[1] > 0; }); if (!v.length) return []; const b = v[0][1]; return v.map(function(p){ return [p[0], p[1] / b]; }); }
function ddSeries(s){ let hi = -Infinity; return s.filter(function(p){ return isFinite(p[0]) && isFinite(p[1]) && p[1] > 0; }).map(function(p){ hi = Math.max(hi, p[1]); return [p[0], (p[1] / hi - 1) * 100]; }); }
function mkey(ts){ const d = new Date(ts); return d.getUTCFullYear() + '-' + String(d.getUTCMonth() + 1).padStart(2, '0'); }
function monthly(s){ const m = new Map(); s.filter(function(p){ return isFinite(p[0]) && isFinite(p[1]) && p[1] > 0; }).sort(function(a,b){return a[0]-b[0];}).forEach(function(p){ m.set(mkey(p[0]), p); }); return Array.from(m.values()); }
function mRets(s){ const v = monthly(s), out = []; for (let i = 1; i < v.length; i++){ if (v[i-1][1] > 0) out.push([v[i][0], v[i][1] / v[i-1][1] - 1]); } return out; }
function avg(a){ return a.length ? a.reduce(function(x,y){return x+y;},0) / a.length : null; }
function sstd(a){ const m = avg(a); if (m === null || a.length < 2) return null; return Math.sqrt(a.reduce(function(x,y){return x + Math.pow(y - m, 2);},0) / (a.length - 1)); }
function quant(a, q){ if (!a.length) return null; const s = a.slice().sort(function(x,y){return x-y;}); const p = (s.length - 1) * q, lo = Math.floor(p), hi = Math.ceil(p); return s[lo] + (s[hi] - s[lo]) * (p - lo); }
function valAtOrBefore(s, t){ let v = null; for (let i = 0; i < s.length; i++){ if (s[i][0] <= t) v = s[i][1]; else break; } return v; }
function riskValues(s){
  const vals = monthly(s), rets = mRets(vals).map(function(p){return p[1];});
  const a = avg(rets), sd = sstd(rets);
  const dd = rets.length ? Math.sqrt(rets.reduce(function(x,y){return x + Math.pow(Math.min(0,y),2);},0) / rets.length) : null;
  const losses = rets.filter(function(y){return y < 0;}), gains = rets.filter(function(y){return y > 0;});
  const ls = Math.abs(losses.reduce(function(x,y){return x+y;},0));
  const first = vals[0], last = vals[vals.length-1];
  const yrs = (first && last) ? (last[0]-first[0])/MS_YEAR : 0;
  const cagr = (first && last && yrs > 0) ? Math.pow(last[1]/first[1], 1/yrs) - 1 : null;
  let hi = -Infinity; const dds = vals.map(function(p){ hi = Math.max(hi, p[1]); return p[1]/hi - 1; });
  const maxdd = dds.length ? Math.min.apply(null, dds) : null;
  const ulcer = dds.length ? Math.sqrt(dds.reduce(function(x,y){return x+y*y;},0)/dds.length) : null;
  const var95 = quant(rets, .05), tail = (var95 === null) ? [] : rets.filter(function(y){return y <= var95;});
  return {
    sharpe: (a!==null&&sd!==null&&sd>0) ? a/sd*Math.sqrt(12) : null,
    sortino: (a!==null&&dd!==null&&dd>0) ? a/dd*Math.sqrt(12) : null,
    omega: ls>0 ? gains.reduce(function(x,y){return x+y;},0)/ls : null,
    calmar: (cagr!==null&&maxdd!==null&&maxdd<0) ? cagr/Math.abs(maxdd) : null,
    martin: (cagr!==null&&ulcer!==null&&ulcer>0) ? cagr/ulcer : null,
    var95: var95, cvar: avg(tail)
  };
}
function benchMetrics(s, b){
  const sm = new Map(mRets(s).map(function(p){return [mkey(p[0]), p[1]];}));
  const bm = new Map(mRets(b).map(function(p){return [mkey(p[0]), p[1]];}));
  const sv = [], bv = [];
  sm.forEach(function(v,k){ if (bm.has(k)){ sv.push(v); bv.push(bm.get(k)); } });
  const sa = avg(sv), ba = avg(bv), ssd = sstd(sv), bsd = sstd(bv);
  let cov = null;
  if (sa!==null && ba!==null && sv.length>1) cov = sv.reduce(function(x,v,i){return x+(v-sa)*(bv[i]-ba);},0)/(sv.length-1);
  const beta = (cov!==null&&bsd!==null&&bsd>0) ? cov/(bsd*bsd) : null;
  const corr = (cov!==null&&ssd!==null&&bsd!==null&&ssd>0&&bsd>0) ? cov/(ssd*bsd) : null;
  function cap(pos){ const sr=[], br=[]; for (let i=0;i<bv.length;i++){ const v=bv[i]; if((pos&&v>0)||(!pos&&v<0)){ sr.push(sv[i]); br.push(v);} } const sma=avg(sr), bma=avg(br); return (sma!==null&&bma!==null&&bma!==0) ? sma/bma*100 : null; }
  return { alpha: (sa!==null&&ba!==null&&beta!==null) ? (sa-beta*ba)*12*100 : null, beta: beta, corr: corr,
    r2: (corr===null)?null:corr*corr, up: cap(true), down: cap(false), n: sv.length };
}
function perfStats(s){
  const v = rebase(s);
  if (v.length < 2) return { calmar:null, vol:null, bestY:null, worstY:null, posM:null };
  const first=v[0], last=v[v.length-1], yrs=(last[0]-first[0])/MS_YEAR;
  const cagr = yrs>0 ? (Math.pow(last[1]/first[1],1/yrs)-1)*100 : null;
  const dd = ddSeries(v).map(function(p){return p[1];});
  const maxdd = dd.length ? Math.min.apply(null,dd) : null;
  const rets=[]; for(let i=1;i<v.length;i++) rets.push([v[i][0], v[i][1]/v[i-1][1]-1]);
  const m = rets.reduce(function(x,p){return x+p[1];},0)/Math.max(rets.length,1);
  const vari = rets.length>1 ? rets.reduce(function(x,p){return x+Math.pow(p[1]-m,2);},0)/(rets.length-1) : null;
  const ym = new Map();
  rets.forEach(function(p){ const y=new Date(p[0]).getUTCFullYear(); if(!ym.has(y)) ym.set(y,[]); ym.get(y).push(p[1]); });
  const fy = [];
  ym.forEach(function(a){ if (a.length===12) fy.push(a.reduce(function(t,y){return t*(1+y);},1)-1); });
  return { calmar: (cagr!==null&&maxdd!==null&&maxdd<0) ? cagr/Math.abs(maxdd) : null,
    vol: (vari===null)?null:Math.sqrt(vari)*Math.sqrt(12)*100,
    bestY: fy.length?Math.max.apply(null,fy)*100:null, worstY: fy.length?Math.min.apply(null,fy)*100:null,
    posM: rets.length?rets.filter(function(p){return p[1]>0;}).length/rets.length*100:null };
}
function trailRet(s, months, ann, endTs){
  const v = rebase(s); if (v.length < 2) return null;
  const e = valAtOrBefore(v, endTs); const d = new Date(endTs);
  const t = Date.UTC(d.getUTCFullYear(), d.getUTCMonth()-months, d.getUTCDate());
  const st = valAtOrBefore(v, t);
  if (st===null||e===null||st<=0) return null;
  const tot = e/st-1; return (ann ? Math.pow(1+tot,12/months)-1 : tot)*100;
}
function ytdRet(s, endTs){
  const v = rebase(s); if (v.length<2) return null;
  const yr = new Date(endTs).getUTCFullYear();
  const e = valAtOrBefore(v, endTs), st = valAtOrBefore(v, Date.UTC(yr-1,11,31,23,59,59));
  if (st===null||e===null||st<=0) return null; return (e/st-1)*100;
}
function svgChart(strategy, benchmark, kind, modeName){
  const vals = (kind === 'equity') ? rebase(strategy) : strategy.filter(function(p){return isFinite(p[0])&&isFinite(p[1]);});
  const comp = benchmark.filter(function(p){return isFinite(p[0])&&isFinite(p[1]);});
  if (!vals.length) return '<div class="detail-error">No series available.</div>';
  const W=760,H=220,L=57,R=16,T=18,B=34,PW=W-L-R,PH=H-T-B;
  const xs = vals.map(function(p){return p[0];});
  let minX=Math.min.apply(null,xs), maxX=Math.max.apply(null,xs); if(minX===maxX) maxX=minX+1;
  const raw = vals.concat(comp).map(function(p){return p[1];});
  let minY = (kind==='equity') ? Math.min.apply(null,raw) : Math.min.apply(null, raw.concat([0]));
  let maxY = (kind==='equity') ? Math.max.apply(null,raw) : 0;
  const tf = function(v){ return (kind==='equity') ? Math.log(v) : v; };
  if (minY===maxY){ if(kind==='equity'){minY*=0.95;maxY*=1.05;} else {minY-=1;} }
  const tMin=tf(minY), tMax=tf(maxY);
  const X=function(v){return L+(v-minX)/(maxX-minX)*PW;}, Y=function(v){return T+(tMax-tf(v))/(tMax-tMin)*PH;};
  const pts=function(a){return a.map(function(p){return X(p[0]).toFixed(2)+','+Y(p[1]).toFixed(2);}).join(' ');};
  let g='';
  for(let i=0;i<4;i++){ const f=i/3, yy=T+f*PH, tv=tMax-f*(tMax-tMin), val=(kind==='equity')?Math.exp(tv):tv;
    g+='<g><line class="grid" x1="'+L+'" y1="'+yy.toFixed(1)+'" x2="'+(W-R)+'" y2="'+yy.toFixed(1)+'"/>'
      +'<text x="'+(L-8)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end">'+((kind==='equity')?'$'+nf.format(val):nf.format(val)+'%')+'</text></g>'; }
  let body='';
  if (kind==='drawdown') body+='<polygon class="dd-area" points="'+L+','+Y(0).toFixed(1)+' '+pts(vals)+' '+(W-R)+','+Y(0).toFixed(1)+'"/>';
  if (comp.length) body+='<polyline class="benchmark-line" points="'+pts(comp)+'"/>';
  body+='<polyline class="'+(kind==='equity'?'equity-line':'dd-line')+'" points="'+pts(vals)+'"/>';
  body+='<line class="axis" x1="'+L+'" y1="'+(H-B)+'" x2="'+(W-R)+'" y2="'+(H-B)+'"/>';
  [0,0.5,1].forEach(function(f){ const xx=L+f*PW, yr=new Date(minX+f*(maxX-minX)).getUTCFullYear();
    body+='<text x="'+xx.toFixed(1)+'" y="'+(H-10)+'" text-anchor="'+(f===0?'start':(f===1?'end':'middle'))+'">'+yr+'</text>'; });
  return '<div class="chart-legend"><span class="legend-item"><span class="legend-line"></span>'+esc(modeName)+'</span>'
    +'<span class="legend-item"><span class="legend-line benchmark"></span>S&amp;P 500 (SPY total return)</span></div>'
    +'<div class="chart-frame"><svg viewBox="0 0 '+W+' '+H+'" role="img">'+g+body+'</svg></div>';
}
"""

JS2 = """
function filteredRows(){
  const needle = state.search.trim().toLowerCase();
  const out = ROWS.filter(function(r){
    if (state.type !== 'all' && r.kind !== state.type) return false;
    const cov = (r.cagr !== null) ? 'ready' : 'missing';
    if (state.coverage !== 'all' && cov !== state.coverage) return false;
    if (state.synthetic !== 'all'){
      const isSyn = !!r.synthetic;
      if (state.synthetic === 'synthetic' && !isSyn) return false;
      if (state.synthetic === 'nonsynthetic' && isSyn) return false;
    }
    if (needle){
      const hay = (r.label+' '+r.file+' '+(r.mode||'')+' '+r.tickers.join(' ')+' '+r.composition).toLowerCase();
      if (hay.indexOf(needle) < 0) return false;
    }
    return true;
  });
  const sk = state.sort;
  out.sort(function(a,b){
    if (sk === 'file') return a.file.localeCompare(b.file) || a.label.localeCompare(b.label);
    return cmpNull(a[sk], b[sk]) || a.label.localeCompare(b.label);
  });
  return out;
}
function rowHTML(r, rank){
  const ready = (r.cagr !== null);
  const facts = '<span>'+((r.start&&r.end) ? r.start.slice(0,4)+'–'+r.end.slice(0,4) : 'Period —')+'</span>'
    +'<span>1Y '+pct(r.oneYear)+'</span>'
    +'<span>'+(r.tickers.length || '—')+' holdings</span>';
  const summary = ready
    ? '<span class="row-summary"><span class="row-metrics">'
      +'<span class="row-metric"><span>CAGR</span><b>'+pct(r.cagr)+'</b></span>'
      +'<span class="row-metric"><span>Sharpe</span><b>'+num(r.sharpe)+'</b></span>'
      +'<span class="row-metric"><span>Max DD</span><b>'+pct(r.maxdd)+'</b></span>'
      +'</span><span class="row-facts">'+facts+'</span></span>'
    : '<span class="row-summary"><span class="muted" style="font-size:.8rem">Discovered in the library; no completed backtest row is available.</span></span>';
  return '<button class="rank-row focus-ring" data-i="'+r.i+'" type="button">'
    +'<span class="rank-index tabular">'+rank+'</span>'
    +'<span class="rank-main"><span class="rank-identity"><span class="rank-name"><strong>'+esc(r.name)+'</strong>'
    +(r.mode ? '<span class="mode">'+esc(r.mode)+'</span>' : '')
    +'</span><span class="badge-row"><span class="type-badge'+(r.kind==='lazy'?' lazy':'')+'">'+(r.kind==='lazy'?'Lazy':'Active')+'</span>'
    +(r.synthetic ? '<span class="verdict mini" title="Uses synthetic or proxy data">synthetic</span>' : '')
    +'</span>'
    +'<span class="file">'+esc(r.file)+'</span></span>'
    +summary+'</span></button>';
}
function renderList(){
  const rows = filteredRows(), vis = rows.slice(0, state.limit);
  let h = '<section><div class="library-head"><div><h2>One complete ranking</h2>'
    +'<p class="mast-meta">Active modes and lazy portfolios share one view. Each row is one strategy mode (or one lazy portfolio) — modes are never collapsed or folded together. Missing active results remain visible.</p></div>'
    +'<div class="filters">'
    +'<div class="field search-field"><label for="q">Search algorithms, portfolios, files, modes, or tickers</label>'
    +'<input id="q" class="focus-ring" value="'+esc(state.search)+'" placeholder="HAA, All Weather, SPY…"></div>'
    +'<div class="field"><label for="ftype">Type</label><select id="ftype" class="focus-ring">'
    +'<option value="all"'+(state.type==='all'?' selected':'')+'>All</option>'
    +'<option value="strategy"'+(state.type==='strategy'?' selected':'')+'>Active strategies</option>'
    +'<option value="lazy"'+(state.type==='lazy'?' selected':'')+'>Lazy portfolios</option></select></div>'
    +'<div class="field"><label for="fcov">Coverage</label><select id="fcov" class="focus-ring">'
    +'<option value="all"'+(state.coverage==='all'?' selected':'')+'>All results</option>'
    +'<option value="ready"'+(state.coverage==='ready'?' selected':'')+'>With results</option>'
    +'<option value="missing"'+(state.coverage==='missing'?' selected':'')+'>Missing results</option></select></div>'
    +'<div class="field"><label for="fsyn">Data</label><select id="fsyn" class="focus-ring">'
    +'<option value="all"'+(state.synthetic==='all'?' selected':'')+'>All (synthetic + non-synthetic)</option>'
    +'<option value="synthetic"'+(state.synthetic==='synthetic'?' selected':'')+'>Synthetic only</option>'
    +'<option value="nonsynthetic"'+(state.synthetic==='nonsynthetic'?' selected':'')+'>Non-synthetic only</option></select></div>'
    +'<div class="field"><label for="fsort">Rank by</label><select id="fsort" class="focus-ring">'
    +[['sharpe','Sharpe'],['cagr','CAGR'],['maxdd','Shallowest drawdown'],['vol','Volatility'],['ytd','YTD return'],['oneYear','1-year return'],['file','File name']]
      .map(function(o){return '<option value="'+o[0]+'"'+(state.sort===o[0]?' selected':'')+'>'+o[1]+'</option>';}).join('')
    +'</select></div></div></div>'
    +'<div class="results-line"><span>'+rows.length.toLocaleString()+' matching rows</span><span>Showing '+vis.length.toLocaleString()+'</span></div>';
  h += vis.length ? '<div class="rank-list">'+vis.map(function(r,ix){return rowHTML(r, ix+1);}).join('')+'</div>'
    : '<div class="empty">No library records match these filters.</div>';
  if (vis.length < rows.length) h += '<button class="button load-more focus-ring" id="more" type="button">Load 60 more</button>';
  h += '</section>';
  document.getElementById('view').innerHTML = h;
  document.getElementById('q').addEventListener('input', function(e){ state.search = e.target.value; state.limit = 60; renderList(); keepFocus(); });
  document.getElementById('ftype').addEventListener('change', function(e){ state.type = e.target.value; state.limit = 60; renderList(); });
  document.getElementById('fcov').addEventListener('change', function(e){ state.coverage = e.target.value; state.limit = 60; renderList(); });
  document.getElementById('fsyn').addEventListener('change', function(e){ state.synthetic = e.target.value; state.limit = 60; renderList(); });
  document.getElementById('fsort').addEventListener('change', function(e){ state.sort = e.target.value; state.limit = 60; renderList(); });
  const more = document.getElementById('more');
  if (more) more.addEventListener('click', function(){ state.limit += 60; renderList(); });
  const rs = document.querySelectorAll('.rank-row');
  for (let i = 0; i < rs.length; i++){ (function(el){ el.addEventListener('click', function(){ const ix = parseInt(el.getAttribute('data-i'), 10); state.selected = ix; state.anchorRow = ix; render(); }); })(rs[i]); }
}
function keepFocus(){ const el = document.getElementById('q'); if (el){ el.focus(); const v = el.value; el.value = ''; el.value = v; } }
function perfGridHTML(r, curve){
  const calmar = (r.cagr !== null && r.maxdd !== null && r.maxdd < 0) ? (r.cagr*100) / Math.abs(r.maxdd*100) : null;
  const cells = [
    ['CAGR', metric(r.cagr===null?null:r.cagr*100, '%', 2), 1], ['Sharpe', metric(r.sharpe, '', 2), 1], ['Max drawdown', metric(r.maxdd===null?null:r.maxdd*100, '%', 2), 1],
    ['Calmar', metric(calmar, '', 2), 0], ['Annualized volatility', metric(r.vol===null?null:r.vol*100, '%', 2), 0],
    ['Best year', metric(r.bestY, '%', 2), 0], ['Worst year', metric(r.worstY, '%', 2), 0],
    ['Positive months', metric(r.posM, '%', 1), 0]
  ];
  return '<div class="performance-grid">' + cells.map(function(c){
    return '<div class="performance-stat'+(c[2]?' primary':'')+'"><span>'+c[0]+'</span><strong>'+c[1]+'</strong></div>';
  }).join('') + '</div>';
}
function trailHTML(r, curve, bench){
  if (!curve.length || !bench.length) return '';
  const s = rebase(curve), b = rebase(bench);
  const end = Math.min(s[s.length-1][0], b[b.length-1][0]);
  const rows = [
    ['1 month', trailRet(s,1,false,end), trailRet(b,1,false,end)],
    ['3 months', trailRet(s,3,false,end), trailRet(b,3,false,end)],
    ['Year to date', ytdRet(s,end), ytdRet(b,end)],
    ['1 year', trailRet(s,12,false,end), trailRet(b,12,false,end)],
    ['3 years*', trailRet(s,36,true,end), trailRet(b,36,true,end)],
    ['5 years*', trailRet(s,60,true,end), trailRet(b,60,true,end)],
    ['10 years*', trailRet(s,120,true,end), trailRet(b,120,true,end)]
  ];
  return '<div class="chart-block trailing-returns"><h3>Trailing returns · through '+cf.format(new Date(end))+'</h3>'
    +'<div class="table-wrap"><table><thead><tr><th>Period</th><th style="text-align:right">Strategy</th><th style="text-align:right">S&amp;P 500</th></tr></thead><tbody>'
    + rows.map(function(x){ return '<tr><td><strong>'+x[0]+'</strong></td><td class="num">'+metric(x[1],'%',2)+'</td><td class="num">'+metric(x[2],'%',2)+'</td></tr>'; }).join('')
    + '</tbody></table></div><p class="returns-footnote">*Multi-year figures are annualized to reflect compound growth (CAGR)</p></div>';
}
function riskRowHTML(label, def, p, b, fmt){
  const d = (p===null||p===undefined||b===null||b===undefined) ? null : p - b;
  return '<div class="risk-row"><div class="risk-label"><strong>'+label+'</strong><span>'+def+'</span></div>'
    +'<div class="risk-value"><span>Portfolio</span><b>'+fmt(p)+'</b></div>'
    +'<div class="risk-value"><span>S&amp;P 500</span><b>'+fmt(b)+'</b></div>'
    +'<div class="risk-value"><span>Difference</span><b>'+fmt(d)+'</b></div></div>';
}
function riskHTML(r, curve, bench){
  if (!curve.length || !bench.length) return '<section class="risk-metrics"><div class="risk-section-head"><h3>Risk / Return Metrics</h3></div><div class="detail-error">Risk metrics pending until both portfolio and S&amp;P 500 curves are available.</div></section>';
  const P = riskValues(curve), B = riskValues(bench), R = benchMetrics(curve, bench);
  const ratio = function(v){ return metric(v, '', 2); };
  const pc = function(v){ return metric((v===null||v===undefined)?null:v*100, '%', 2); };
  let h = '<section class="risk-metrics"><div class="risk-section-head"><h3>Risk / Return Metrics</h3><p>Calculated from aligned month-end total returns; ratios assume a zero risk-free rate.</p></div>'
    +'<div class="risk-table"><div class="risk-table-head"><span>Metric</span><span>Portfolio</span><span>S&amp;P 500</span><span>Difference</span></div>'
    + riskRowHTML('Sharpe ratio','Return per unit of total volatility.',P.sharpe,B.sharpe,ratio)
    + riskRowHTML('Sortino ratio','Return per unit of downside risk.',P.sortino,B.sortino,ratio)
    + riskRowHTML('Omega ratio','Magnitude of gains relative to losses at a 0% threshold.',P.omega,B.omega,ratio)
    + riskRowHTML('Calmar ratio','Annualized return relative to maximum drawdown.',P.calmar,B.calmar,ratio)
    + riskRowHTML('Martin ratio','Annualized return relative to Ulcer Index (average drawdown depth).',P.martin,B.martin,ratio)
    + '</div><div class="risk-subsection"><h4>Daily Tail Risk</h4><p>Daily curves are not stored in this library; historical 95% VaR and CVaR use the available month-end return observations.</p>'
    + '<div class="risk-table"><div class="risk-table-head"><span>Metric</span><span>Portfolio</span><span>S&amp;P 500</span><span>Difference</span></div>'
    + riskRowHTML('Value at Risk (VaR)','5th-percentile return: only 5% of observed months were worse.',P.var95,B.var95,pc)
    + riskRowHTML('Conditional VaR (CVaR)','Average return in the worst 5% of observed months.',P.cvar,B.cvar,pc)
    + '</div></div><div class="risk-subsection"><h4>Benchmark Metrics</h4><p>Portfolio sensitivity and capture versus aligned S&amp;P 500 month-end returns ('+R.n+' observations).</p><div class="benchmark-metrics">';
  [['Alpha','Annualized return unexplained by S&P 500 exposure; zero risk-free rate assumed.',R.alpha,true],
   ['Beta','Sensitivity to S&P 500 monthly returns.',R.beta,false],
   ['Correlation','Direction and strength of co-movement with S&P 500.',R.corr,false],
   ['R²','Share of return variance explained by S&P 500.',R.r2,false],
   ['Upside capture','Average return in positive S&P 500 months, relative to the benchmark.',R.up,true],
   ['Downside capture','Average return in negative S&P 500 months, relative to the benchmark.',R.down,true]
  ].forEach(function(x){
    h += '<div><span><strong>'+x[0]+'</strong><small>'+x[1]+'</small></span><b>'+(x[3]?metric(x[2],'%',2):metric(x[2],'',2))+'</b></div>';
  });
  return h + '</div></div></section>';
}
function taxHTML(r, sfx){
  const ok = r.taxLT !== null && r.taxST !== null && (r.taxLT + r.taxST) > 0;
  const ls = ok ? (r.taxLT > 1 ? r.taxLT/100 : r.taxLT) : null;
  const ss = ok ? (r.taxST > 1 ? r.taxST/100 : r.taxST) : null;
  return '<section class="tax-impact"><div class="tax-head"><div><h3>Estimated tax impact</h3><p>Adjust the assumed capital-gains rates.</p></div>'
    +'<div class="tax-inputs"><label>Long-term rate <span><input id="ltRate-'+sfx+'" type="number" min="0" max="100" step="0.5" value="15">%</span></label>'
    +'<label>Short-term rate <span><input id="stRate-'+sfx+'" type="number" min="0" max="100" step="0.5" value="32">%</span></label></div></div>'
    +'<div class="tax-results"><div><span>Pre-tax CAGR</span><strong>'+metric(r.cagr===null?null:r.cagr*100,'%',2)+'</strong></div>'
    +'<div><span>Estimated tax drag</span><strong id="taxDrag-'+sfx+'">—</strong></div>'
    +'<div><span>After-tax CAGR</span><strong id="taxAfter-'+sfx+'">—</strong></div>'
    +'<div><span>LT / ST gain split</span><strong>'+(ok?metric(ls*100,'%',1)+' / '+metric(ss*100,'%',1):'Pending')+'</strong></div></div>'
    +(ok ? '' : '<p class="tax-pending">Holding period data pending.</p>') + '</section>';
}
function wireTax(sfx, r){
  const lt = document.getElementById('ltRate-'+sfx), st = document.getElementById('stRate-'+sfx);
  if (!lt || !st) return;
  function updTax(){
    const lr = Math.max(0, Math.min(100, parseFloat(lt.value) || 0)), sr = Math.max(0, Math.min(100, parseFloat(st.value) || 0));
    const dragEl = document.getElementById('taxDrag-'+sfx), afterEl = document.getElementById('taxAfter-'+sfx);
    const ok = r.taxLT !== null && r.taxST !== null && (r.taxLT + r.taxST) > 0 && r.cagr !== null;
    if (!ok){ dragEl.textContent = '—'; afterEl.textContent = '—'; return; }
    const lsh = r.taxLT > 1 ? r.taxLT/100 : r.taxLT, ssh = r.taxST > 1 ? r.taxST/100 : r.taxST;
    const eff = lsh*lr/100 + ssh*sr/100, drag = Math.max(0, r.cagr*100)*eff;
    dragEl.textContent = metric(drag, '%', 2); afterEl.textContent = metric(r.cagr*100 - drag, '%', 2);
  }
  lt.addEventListener('input', updTax); st.addEventListener('input', updTax); updTax();
}
function allocHTML(r){
  const chips = r.tickers.length ? '<div class="chips">'+r.tickers.map(function(t){return '<span class="chip">'+esc(t)+'</span>';}).join('')+'</div>' : '<span class="muted">No ticker data.</span>';
  let comp = '';
  if (r.composition){
    comp = '<div class="allocation-list" style="margin-top:10px">' + r.composition.split(';').map(function(s){return s.trim();}).filter(function(s){return s;}).map(function(s){
      const m = s.match(/^(.*?)\\s+([\\d.]+%?)$/); const t = m ? m[1].trim() : s, w = m ? m[2] : '';
      return '<span class="allocation-chip"><b>'+esc(t)+'</b>'+(w?'<span>'+esc(w)+'</span>':'')+'</span>';
    }).join('') + '</div>';
  }
  return '<section class="section"><h3>Holdings</h3><div class="ticker-panel" style="border-top:0;padding-top:0;margin-bottom:14px"><h3>Tickers traded</h3>'+chips+'</div>'
    + (r.composition ? '<div class="ticker-panel"><h3>Current composition</h3>'+comp+'</div>' : '') + '</section>';
}
function docsHTML(r){
  const d = (typeof DOCS !== 'undefined' && DOCS) ? DOCS[r.file] : null;
  if (!d) return '';
  const p = d.paper || {};
  function txt(s){ return String(s == null ? '' : s).trim(); }
  function para(s){ const t = txt(s); return t ? '<p class="doc-text">'+esc(t)+'</p>' : ''; }
  let h = '';
  // --- What it is ---
  let whatH = '';
  const whatItIs = txt(p.what_it_is);
  if (whatItIs) whatH += para(whatItIs);
  else if (!p || Object.keys(p).length === 0) whatH += para(d.intuition);
  const rules = txt(p.base_rule).split(/\\s*;\\s*/).filter(function(s){ return s; });
  if (rules.length)
    whatH += '<ul class="doc-list">'+rules.map(function(x){ return '<li>'+esc(x)+'</li>'; }).join('')+'</ul>';
  if (whatH) h += '<div class="doc-block"><h4>What it is</h4>'+whatH+'</div>';
  // --- What it tried to improve ---
  let impH = para(p.improves_upon) + para(p.deviation);
  const wb = txt(p.when_it_works), to = txt(p.when_it_doesnt);
  if (wb) impH += '<p class="doc-text"><b>Works best:</b> '+esc(wb)+'</p>';
  if (to) impH += '<p class="doc-text"><b>Trade-offs:</b> '+esc(to)+'</p>';
  if (!impH) impH = '<p class="doc-text muted">The source does not document a separate improvement claim.</p>';
  h += '<div class="doc-block"><h4>What it tried to improve</h4>'+impH+'</div>';
  // --- Source attribution ---
  let srcH = '';
  const bits = [];
  if (txt(p.authors)) bits.push(esc(p.authors));
  if (txt(p.year)) bits.push(esc(p.year));
  if (txt(p.title)) bits.push('<i>'+esc(p.title)+'</i>');
  if (bits.length) srcH += '<p class="doc-text">'+bits.join(' &middot; ')+'</p>';
  const su = txt(p.source_url);
  if (su){
    const href = /^https?:\\/\\//i.test(su) ? su : null;
    srcH += '<p class="doc-text">Source: '+(href ? '<a href="'+esc(href)+'" target="_blank" rel="noopener">'+esc(su)+'</a>' : esc(su))+'</p>';
  }
  if (txt(p.status)) srcH += '<p class="doc-text">Replication status: '+esc(p.status)+'</p>';
  if (txt(p.results_comparison)) srcH += '<p class="doc-text">Our result vs source: '+esc(p.results_comparison)+'</p>';
  if (!srcH) srcH = '<p class="doc-text muted">Source attribution pending.</p>';
  h += '<div class="doc-block"><h4>Source attribution</h4>'+srcH+'</div>';
  // --- Drawdown anatomy ---
  let ddH = '';
  const dd = txt(d.drawdown);
  if (dd){
    const eps = dd.split(/(?=^\\s*-\\s*Episode:)/m).map(function(s){ return s.trim(); }).filter(function(s){ return s; });
    if (eps.length > 1){
      ddH = eps.map(function(e){
        const m = e.match(/^\\s*-\\s*Episode:\\s*([^\\n]+)\\n?([\\s\\S]*)$/);
        const etitle = m ? m[1].trim() : 'Episode';
        const ebody = m ? m[2].trim() : e;
        return '<div class="doc-ep"><h5>'+esc(etitle)+'</h5><p class="doc-text">'+esc(ebody)+'</p></div>';
      }).join('');
    } else {
      ddH = para(dd);
    }
  } else {
    ddH = '<p class="doc-text muted">Episode-level drawdown notes are not available for this entry.</p>';
  }
  h += '<div class="doc-block"><h4>Drawdown anatomy</h4>'+ddH+'</div>';
  return '<section class="section"><h3>How this approach works</h3>'+h+'</section>';
}
function modeSectionHTML(r){
  const curve = toMs(CURVES[r.label] || []), bench = toMs(BENCH);
  const startMs = r.start ? Date.parse(r.start+'T00:00:00Z') : -Infinity;
  const benchFor = bench.filter(function(p){ return p[0] >= startMs - MS_DAY; });
  // Mode-row rule (TAA_SITE_DESIGN.md): every mode's section renders fully
  // OPEN. Charts render inline; no mode starts folded away.
  let h = '<section class="mode-section" id="msec-'+r.i+'">'
    +'<div class="mode-section-head"><h3>Performance and allocation</h3>'
    +'<span class="mode-chip">'+esc(r.mode || r.name)+'</span></div>'
    +'<p class="detail-period">'+esc(r.start||'')+((r.start&&r.end)?' → ':'')+esc(r.end||'')
    +(r.composition ? ' · '+esc(r.composition) : '')+'</p>'
    + perfGridHTML(r, curve);
  if (curve.length){
    h += '<div class="chart-grid"><div class="chart-block"><h3>Growth of $1 · log scale</h3>'+svgChart(curve, benchFor, 'equity', r.mode || r.name)+'</div>'
      +'<div class="chart-block"><h3>Drawdown · % underwater</h3>'+svgChart(ddSeries(curve), ddSeries(benchFor), 'drawdown', r.mode || r.name)+'</div></div>';
    h += trailHTML(r, curve, bench);
  } else {
    h += '<div class="detail-error">Equity curve pending — metrics above are from the latest library run.</div>';
  }
  h += riskHTML(r, curve, bench) + taxHTML(r, r.i) + allocHTML(r);
  return h + '</section>';
}
function modeOverviewHTML(modes){
  const body = modes.map(function(r){
    const per = (r.start&&r.end) ? r.start.slice(0,4)+'–'+r.end.slice(0,4) : '—';
    const pos = (r.n_positions === null || r.n_positions === undefined) ? '—' : String(r.n_positions);
    return '<tr class="mode-ov-row" data-sec="msec-'+r.i+'" tabindex="0"><td><strong>'+esc(r.mode || r.name)+'</strong></td>'
      +'<td class="num">'+pct(r.cagr)+'</td><td class="num">'+num(r.sharpe)+'</td><td class="num">'+pct(r.maxdd)+'</td>'
      +'<td>'+per+'</td><td class="num">'+pos+'</td></tr>';
  }).join('');
  return '<section class="section"><h3>Modes in this strategy</h3>'
    +'<p class="doc-text muted">One row per mode — modes are never collapsed or folded together. Select a row to jump to its Performance and allocation section below.</p>'
    +'<div class="table-wrap"><table class="mode-overview"><thead><tr><th>Mode</th><th style="text-align:right">CAGR</th><th style="text-align:right">Sharpe</th><th style="text-align:right">MaxDD</th><th>Period</th><th style="text-align:right">Positions</th></tr></thead>'
    +'<tbody>'+body+'</tbody></table></div></section>';
}
function algoStratHTML(file){
  const spec = (typeof SPECS !== 'undefined' && SPECS) ? SPECS[file] : null;
  if (!spec) return '';
  const mdName = file.replace(/\\.py$/, '') + '.md';
  return '<section class="section algo-strat"><h3>Algorithm Strat</h3>'
    +'<p class="doc-text muted">Builder-grade implementation spec (<code>docs/specs/'+esc(mdName)+'</code>) — detailed enough to implement the strategy from. Specs ship through the author → independent-review pipeline (AGENT_PROCEDURES §4.4).</p>'
    +'<div class="spec-body">'+spec+'</div></section>';
}
function renderDetail(){
  const r0 = ROWS[state.selected];
  if (!r0){ renderList(); return; }
  if (r0.kind === 'lazy'){ renderLazyDetail(r0); return; }
  const file = r0.file;
  const modes = ROWS.filter(function(x){ return x.file === file && x.kind === 'strategy'; });
  const pmd = (typeof DOCS !== 'undefined' && DOCS) ? DOCS[file] : null;
  const pp = (pmd && pmd.paper) || {};
  function ptxt(s){ return String(s == null ? '' : s).trim(); }
  const ledeSrc = ptxt(pp.what_it_is) || ptxt(pp.title) || ptxt(pp.algorithm) || 'Performance history';
  const lede = ledeSrc.length > 300 ? ledeSrc.slice(0, 300).replace(/\\s+\\S*$/, '') + '…' : ledeSrc;
  const anySyn = modes.some(function(m){ return m.synthetic; });
  const meta = [['Algorithm', ptxt(pp.algorithm) || '—'],
    ['Modes', String(modes.length)],
    ['Authors', ptxt(pp.authors) || '—'],
    ['Year', ptxt(pp.year) || '—'],
    ['Paper / source', ptxt(pp.title) || '—'],
    ['Data source', r0.computation || 'Locally computed by our backtest engine'],
    ['Synthetic data', anySyn ? 'Yes — one or more modes use synthetic/proxy data' : 'No'],
    ['Benchmark', 'S&P 500'],
    ['File', file]];
  let h = '<button class="back focus-ring" id="backBtn" type="button">← Back to unified ranking</button>'
    +'<div class="detail-head"><div><p class="eyebrow">Strategy details</p><h2>'+esc(r0.name)+'</h2>'
    +'<p class="lede">'+esc(lede)+'</p>'
    +'<p class="detail-period">'+esc(file)+'</p></div></div>'
    +'<div class="detail-meta">'+meta.map(function(m){return '<div class="meta-item"><span>'+m[0]+'</span><strong>'+esc(m[1])+'</strong></div>';}).join('')+'</div>'
    + docsHTML(r0)
    + modeOverviewHTML(modes)
    + modes.map(function(r){ return modeSectionHTML(r); }).join('')
    + algoStratHTML(file);
  h += '<div class="foot">Generated '+esc(META.generatedAt)+' from final_summary_report.csv · Re-run <code>python3 generate_dashboard.py</code> to refresh.</div>';
  document.getElementById('view').innerHTML = h;
  document.getElementById('backBtn').addEventListener('click', function(){ state.selected = null; state.anchorRow = null; render(); window.scrollTo(0,0); });
  const ovRows = document.querySelectorAll('.mode-ov-row');
  for (let i = 0; i < ovRows.length; i++){
    (function(el){
      const go = function(){ const t = document.getElementById(el.getAttribute('data-sec')); if (t) t.scrollIntoView(); };
      el.addEventListener('click', go);
      el.addEventListener('keydown', function(e){ if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); go(); } });
    })(ovRows[i]);
  }
  modes.forEach(function(r){ wireTax(r.i, r); });
  // Per-mode deep-linking: a ranking row opens the detail page at its own mode.
  const anchor = (state.anchorRow !== null && state.anchorRow !== undefined)
    ? document.getElementById('msec-' + state.anchorRow) : null;
  if (anchor){ anchor.scrollIntoView(); } else { window.scrollTo(0,0); }
}
function renderLazyDetail(r){
  const curve = toMs(CURVES[r.label] || []), bench = toMs(BENCH);
  const startMs = r.start ? Date.parse(r.start+'T00:00:00Z') : -Infinity;
  const benchFor = bench.filter(function(p){ return p[0] >= startMs - MS_DAY; });
  const pmd = (typeof DOCS !== 'undefined' && DOCS) ? DOCS[r.file] : null;
  const pp = (pmd && pmd.paper) || {};
  function ptxt(s){ return String(s == null ? '' : s).trim(); }
  const ledeSrc = ptxt(pp.what_it_is) || ptxt(pp.title) || ptxt(pp.algorithm) || 'Performance history';
  const lede = ledeSrc.length > 300 ? ledeSrc.slice(0, 300).replace(/\\s+\\S*$/, '') + '…' : ledeSrc;
  const meta = [['Algorithm', ptxt(pp.algorithm) || '—'],
    ['Mode', r.mode || '—'],
    ['Authors', ptxt(pp.authors) || '—'],
    ['Year', ptxt(pp.year) || '—'],
    ['Paper / source', ptxt(pp.title) || '—'],
    ['Data source', r.computation || 'Locally computed by our backtest engine'],
    ['Synthetic data', r.synthetic ? 'Yes — uses synthetic/proxy data' : 'No'],
    ['Positions', (r.n_positions === null || r.n_positions === undefined) ? '—' : String(r.n_positions)],
    ['Benchmark', 'S&P 500'],
    ['File', r.file]];
  let h = '<button class="back focus-ring" id="backBtn" type="button">← Back to unified ranking</button>'
    +'<div class="detail-head"><div><p class="eyebrow">Portfolio details</p><h2>'+esc(r.name)+'</h2>'
    +(r.mode ? '<p class="detail-period">mode: '+esc(r.mode)+'</p>' : '')
    +'<p class="detail-period">'+esc(r.start||'')+((r.start&&r.end)?' → ':'')+esc(r.end||'')+'</p>'
    +'<p class="lede">'+esc(lede)+'</p>'
    +'<p class="detail-period">'+esc(r.file)+(r.composition ? ' · '+esc(r.composition) : '')+'</p></div></div>'
    +'<div class="detail-meta">'+meta.map(function(m){return '<div class="meta-item"><span>'+m[0]+'</span><strong>'+esc(m[1])+'</strong></div>';}).join('')+'</div>'
    + docsHTML(r)
    + perfGridHTML(r, curve);
  if (curve.length){
    h += '<div class="chart-grid"><div class="chart-block"><h3>Growth of $1 · log scale</h3>'+svgChart(curve, benchFor, 'equity', r.mode || r.name)+'</div>'
      +'<div class="chart-block"><h3>Drawdown · % underwater</h3>'+svgChart(ddSeries(curve), ddSeries(benchFor), 'drawdown', r.mode || r.name)+'</div></div>';
    h += trailHTML(r, curve, bench);
  } else {
    h += '<div class="detail-error">Equity curve pending — metrics above are from the latest library run.</div>';
  }
  h += riskHTML(r, curve, bench) + taxHTML(r, r.i) + allocHTML(r);
  h += '<div class="foot">Generated '+esc(META.generatedAt)+' from final_summary_report.csv · Re-run <code>python3 generate_dashboard.py</code> to refresh.</div>';
  document.getElementById('view').innerHTML = h;
  document.getElementById('backBtn').addEventListener('click', function(){ state.selected = null; state.anchorRow = null; render(); window.scrollTo(0,0); });
  wireTax(r.i, r);
  window.scrollTo(0,0);
}
function render(){ if (state.selected === null || state.selected === undefined) renderList(); else renderDetail(); }
function masthead(){
  // Top description: locked verbatim text (TAA_SITE_DESIGN.md). Never dropped.
  const topDesc = 'Compare every completed active mode and lazy portfolio together, then open the full statistics, holdings, research notes, tax estimate, and benchmarked history.';
  return '<header class="masthead"><div><h1 class="coverage-title"><span>'+META.libraryRecords.toLocaleString()+'</span> library records, one view.</h1>'
    +'<p class="mast-meta">'+topDesc+' Works fully offline.</p></div>'
    +'<div class="metrics-strip" aria-label="Library coverage summary">'
    +'<div class="metric"><b>'+META.libraryRecords.toLocaleString()+'</b><span>library records = '+META.activeFiles.toLocaleString()+' strategy files + '+META.lazyCount.toLocaleString()+' lazy portfolios</span></div>'
    +'<div class="metric"><b>'+META.modeCount.toLocaleString()+'</b><span>strategy modes &mdash; one row per mode, never collapsed</span></div>'
    +'<div class="metric"><b>'+META.awaiting.toLocaleString()+'</b><span>strategy files awaiting results</span></div>'
    +'</div></header>'
    +'<div class="toolbar"><span class="timestamp">Results file updated '+esc(META.updated)+' · dashboard generated '+esc(META.generatedAt)+' · data as of '+esc(META.provDataAsof)+' · data refreshed: '+esc(META.provRefreshed)+' · caches rebuilt: '+esc(META.provCachesRebuilt)+'</span></div>'
    +'<div class="refresh-note">Local copy — to refresh after adding algos or re-running backtests: <code>python3 generate_dashboard.py</code> in this folder.</div>';
}
document.addEventListener('DOMContentLoaded', function(){
  document.getElementById('mast').innerHTML = masthead();
  render();
});
"""


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TAA Strategy Library</title>
<style>
__CSS__
</style>
</head>
<body>
<main class="app-shell">
<div id="mast"></div>
<div id="view"><div class="empty">Loading library&hellip;</div></div>
</main>
<script>
__JS__
</script>
</body>
</html>
"""


def safe_json(obj):
    # Escape "</" so embedded data can never break out of the <script> block.
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def build_html(rows, curves, bench, meta, docs, specs):
    for r in rows:
        r["hasCurve"] = r["label"] in curves
    js = (JS + JS2).replace("__ROWS_JSON__", safe_json(rows))
    js = js.replace("__DOCS_JSON__", safe_json(docs))
    js = js.replace("__CURVES_JSON__", safe_json(curves))
    js = js.replace("__BENCH_JSON__", safe_json(bench))
    js = js.replace("__META_JSON__", safe_json(meta))
    js = js.replace("__SPECS_JSON__", safe_json(specs))
    return HTML_TEMPLATE.replace("__CSS__", CSS).replace("__JS__", js)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("reading %s ..." % CSV_PATH)
    rows = load_rows()
    print("%d rows" % len(rows))
    curves, bench, stats = load_curves([r["label"] for r in rows], detail_entries=load_detail_entries())
    for r in rows:
        st = stats.get(r["label"], {})
        r["bestY"] = st.get("bestY")
        r["worstY"] = st.get("worstY")
        r["posM"] = st.get("posM")
    meta = repo_stats(rows)
    docs = load_strategy_docs()
    specs = load_strategy_specs()
    page = build_html(rows, curves, bench, meta, docs, specs)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote %s (%.1f MB)" % (OUT_HTML, os.path.getsize(OUT_HTML) / 1e6))


if __name__ == "__main__":
    main()
