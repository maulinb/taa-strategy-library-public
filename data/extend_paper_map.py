#!/usr/bin/env python3
"""Extend data/paper_algorithm_map.csv with description columns populated
from strategy_*.py docstrings and portfolios.py.

New columns:
  what_it_is    - plain-language explanation (ALGORITHM INTUITION)
  improves_upon - what it improves vs alternatives (PAPER-UNIQUE + WHEN IT WORKS)
  when_it_works - regimes where it performs well (WHEN IT WORKS)
  when_it_doesnt - regimes where it struggles (WHEN IT DOESN'T)

Also adds rows for strategy files not yet in the CSV and for lazy portfolios.
"""

import ast
import csv
import glob
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(REPO, "data", "paper_algorithm_map.csv")

NEW_COLS = ["what_it_is", "improves_upon", "when_it_works", "when_it_doesnt"]


def get_docstring(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()
        tree = ast.parse(src)
        return ast.get_docstring(tree) or ""
    except Exception:
        return ""


def split_sections(doc):
    pattern = re.compile(r"^(?:(\d+)\.\s*)?([A-Z][A-Z /'\-]+)(?:\s*\([^)]*\))?(?(1)|:)", re.M)
    matches = list(pattern.finditer(doc))
    sections = {}
    preamble = doc[: matches[0].start()] if matches else doc
    for i, m in enumerate(matches):
        header = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(doc)
        sections[header.upper().strip()] = doc[start:end].strip()
    combined = "WHEN IT WORKS / WHEN IT DOESN'T"
    if combined in sections:
        text = sections[combined]
        sections.setdefault("WHEN IT WORKS", text)
        sections.setdefault("WHEN IT DOESN'T", text)
    return preamble.strip(), sections


def clean(t, max_len=800):
    t = re.sub(r"\s+", " ", t).strip()
    # Remove [inferred...] and [observed...] tags for CSV readability
    t = re.sub(r"\[(inferred|observed|from paper)[^\]]*\]", "", t).strip()
    t = re.sub(r"\s+", " ", t)
    if len(t) > max_len:
        t = t[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return t


def extract_descriptions(fname):
    """Return dict with the 4 new columns for a strategy file."""
    path = os.path.join(REPO, fname)
    doc = get_docstring(path)
    _, sections = split_sections(doc)
    intuition = sections.get("ALGORITHM INTUITION", "")
    unique = sections.get("PAPER-UNIQUE ITEMS", "")
    works = sections.get("WHEN IT WORKS", "")
    doesnt = sections.get("WHEN IT DOESN'T", "")

    # improves_upon: combine PAPER-UNIQUE distinctiveness with works context
    improves = clean(unique, 500)

    return {
        "what_it_is": clean(intuition, 800),
        "improves_upon": improves,
        "when_it_works": clean(works, 500),
        "when_it_doesnt": clean(doesnt, 500),
    }


def main():
    # Read existing CSV
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    # Fix rows with None keys (extra commas in unquoted fields):
    # merge extras into the last field instead of dropping the row
    for row in rows:
        if None in row:
            extras = row.pop(None)
            if isinstance(extras, list):
                extra_text = " ".join(str(x) for x in extras)
                last_field = fieldnames[-1]
                row[last_field] = (row.get(last_field, "") + " " + extra_text).strip()
            else:
                row.pop(None, None)

    # Add new columns if not present
    for col in NEW_COLS:
        if col not in fieldnames:
            fieldnames.append(col)

    # Cache descriptions per file to avoid re-parsing
    desc_cache = {}

    def get_desc(fname):
        if fname not in desc_cache:
            desc_cache[fname] = extract_descriptions(fname)
        return desc_cache[fname]

    # Update existing rows
    for row in rows:
        fname = row.get("file", "")
        if fname and fname.startswith("strategy_"):
            d = get_desc(fname)
            for col in NEW_COLS:
                if not row.get(col):
                    row[col] = d[col]

    # Find strategy files not in CSV
    csv_files = set(r.get("file", "") for r in rows)
    all_strat = set(os.path.basename(p) for p in glob.glob(os.path.join(REPO, "strategy_*.py")))
    missing = sorted(all_strat - csv_files)

    # Parse each missing file for basic metadata
    for fname in missing:
        doc = get_docstring(os.path.join(REPO, fname))
        preamble, sections = split_sections(doc)
        name = preamble.split("\n")[0].strip()[:100] if preamble else fname
        src = sections.get("SOURCE", "")
        # Extract author/year/title from SOURCE (best effort)
        src_clean = clean(src, 300)
        d = get_desc(fname)
        rows.append(
            {
                "file": fname,
                "algorithm": name,
                "authors": "",
                "year": "",
                "title": "",
                "source_url": "",
                "base_rule": src_clean[:200],
                "deviation": "",
                "status": "community" if "original research" in src.lower() else "assumed",
                "results_comparison": "",
                "what_it_is": d["what_it_is"],
                "improves_upon": d["improves_upon"],
                "when_it_works": d["when_it_works"],
                "when_it_doesnt": d["when_it_doesnt"],
            }
        )

    # Add lazy portfolio rows
    sys.path.insert(0, REPO)
    import lazy_portfolios as pf

    portfolio_count = 0
    for pname, p in pf.portfolios.items():
        desc = p.get("description", "")
        tickers = p.get("tickers", [])
        weights = p.get("weights", {})
        alloc = ", ".join(f"{t} {weights.get(t, 0) * 100:.0f}%" for t in tickers)
        url_m = re.search(r"https?://[^\s\)]+", desc)
        source_url = url_m.group(0) if url_m else ""
        sentences = re.split(r"(?<=[.!?])\s+", desc.strip())
        what = " ".join(sentences[:2])[:600] if sentences else ""
        improves = ""
        for s in sentences:
            sl = s.lower()
            if any(
                k in sl
                for k in [
                    "improve",
                    "better than",
                    "designed to",
                    "aims to",
                    "seeks to",
                    "versus",
                    "compared to",
                    "alternative to",
                ]
            ):
                improves = s[:400]
                break
        # Check if already in CSV
        existing = [r for r in rows if r.get("file") == f"portfolio:{pname}"]
        if not existing:
            rows.append(
                {
                    "file": f"portfolio:{pname}",
                    "algorithm": pname,
                    "authors": "",
                    "year": "",
                    "title": f"Lazy portfolio: {alloc}",
                    "source_url": source_url,
                    "base_rule": f"Static allocation: {alloc}. {desc[:200]}",
                    "deviation": "",
                    "status": "community",
                    "results_comparison": "",
                    "what_it_is": what,
                    "improves_upon": improves,
                    "when_it_works": "",
                    "when_it_doesnt": "",
                }
            )
            portfolio_count += 1

    # Write back
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"CSV updated: {len(rows)} rows ({len(missing)} new strategy files, {portfolio_count} new portfolios)")
    print(f"Columns: {fieldnames}")


if __name__ == "__main__":
    main()
