#!/usr/bin/env python3
"""Regenerate docs/PAPER_ALGORITHM_MAP.md from data/paper_algorithm_map.csv.

This is the single source of truth for the paper→algorithm mapping.
Edit the CSV, then run this script. Never edit the .md by hand.

Usage: python3 data/generate_paper_map_md.py
"""

import csv
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(REPO, "data", "paper_algorithm_map.csv")
MD_PATH = os.path.join(REPO, "docs", "PAPER_ALGORITHM_MAP.md")


def esc(cell):
    """Escape pipe characters for markdown table cells."""
    if cell is None:
        return ""
    return str(cell).replace("|", "\\|").replace("\n", " ").strip()


def main():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # Separate strategies from portfolios
    strat_rows = [r for r in rows if not r.get("file", "").startswith("portfolio:")]
    port_rows = [r for r in rows if r.get("file", "").startswith("portfolio:")]

    lines = []
    lines.append("# Paper → Algorithm Mapping")
    lines.append("")
    lines.append(
        "Every tactical-allocation implementation in `strategy_*.py`, mapped to "
        "its source paper/book/card, with the base rule in one line and the "
        "specific way the code deviates from the source."
    )
    lines.append("")
    lines.append(
        "**Status key:** `verified` = source confirmed and rule matches (minor notes inline); "
        "`likely` = source confirmed, mechanics probable; `community` = community-authored, "
        "card-specified; `assumed` = rule reconstructed or materially assumed from an "
        "underspecified card; `n/a` = not a strategy."
    )
    lines.append("")
    lines.append(
        "**Description columns** (`what_it_is`, `improves_upon`, `when_it_works`, "
        "`when_it_doesnt`) are parsed from each file's 7-section docstring. "
        "See the Detailed Descriptions section below."
    )
    lines.append("")
    lines.append(
        "**Correction (Oct 8 2026):** `strategy_faa2.py` was rewritten to Keller & van Putten's "
        "exact RAVC spec (top-3, L=1·rank(R)+0.5·rank(V)+0.5·rank(C), negative-4m → cash); "
        "the old dead-branch bug is gone. Replication: 14.02% CAGR 1998–2012 vs paper ~14.2%."
    )
    lines.append("")

    # --- Main table ---
    lines.append("## Strategy Table")
    lines.append("")
    lines.append(
        "| Algorithm (file) | Paper / Book (authors, year) | Base rule | "
        "Deviation from source | Status | Results vs source |"
    )
    lines.append("|---|---|---|---|---|---|")
    for r in strat_rows:
        paper = f"{r.get('algorithm', '')} — {r.get('authors', '')}, {r.get('year', '')}".strip(" —,")
        lines.append(
            f"| {esc(r.get('file', ''))} | {esc(paper)} | {esc(r.get('base_rule', ''))} | "
            f"{esc(r.get('deviation', ''))} | {esc(r.get('status', ''))} | "
            f"{esc(r.get('results_comparison', ''))} |"
        )
    lines.append("")

    # --- Portfolio table ---
    if port_rows:
        lines.append("## Lazy Portfolio Table")
        lines.append("")
        lines.append("| Portfolio | Allocation | Source | What it is |")
        lines.append("|---|---|---|---|")
        for r in port_rows:
            lines.append(
                f"| {esc(r.get('algorithm', ''))} | {esc(r.get('title', ''))} | "
                f"{esc(r.get('source_url', ''))} | {esc(r.get('what_it_is', ''))} |"
            )
        lines.append("")

    # --- Detailed descriptions ---
    lines.append("## Detailed Descriptions")
    lines.append("")
    lines.append(
        "What each algorithm is, what it improves upon, and when it works/doesn't. "
        "Sourced from the 7-section docstrings in each strategy file."
    )
    lines.append("")
    for r in strat_rows:
        fname = r.get("file", "")
        name = r.get("algorithm", fname)
        lines.append(f"### {esc(name)} (`{esc(fname)}`)")
        lines.append("")
        if r.get("what_it_is"):
            lines.append(f"**What it is:** {esc(r['what_it_is'])}")
            lines.append("")
        if r.get("improves_upon"):
            lines.append(f"**Improves upon:** {esc(r['improves_upon'])}")
            lines.append("")
        if r.get("when_it_works"):
            lines.append(f"**When it works:** {esc(r['when_it_works'])}")
            lines.append("")
        if r.get("when_it_doesnt"):
            lines.append(f"**When it doesn't:** {esc(r['when_it_doesnt'])}")
            lines.append("")
        # Source line
        src_parts = [r.get("authors", ""), r.get("year", ""), r.get("title", "")]
        src = ", ".join(p for p in src_parts if p).strip(", ")
        if r.get("source_url"):
            src += f" ({r['source_url']})"
        if src.strip("(), "):
            lines.append(f"**Source:** {esc(src)}")
            lines.append("")

    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Wrote {MD_PATH}")
    print(f"  Strategy rows: {len(strat_rows)}")
    print(f"  Portfolio rows: {len(port_rows)}")


if __name__ == "__main__":
    main()
