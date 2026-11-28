#!/usr/bin/env python3
"""
generate_lowdd_dashboard.py -- Build a standalone, offline HTML replica of
the Low Drawdown Dashboard (the interactive §13 page) for check-in.

Reads (same row model as the live §13 fragment):
  <lowdd_section>/section13.html        (v24 fragment: 244 library + 11
                                          sandbox rows, binned, with states
                                          and rule text -- the published §13)
  <lowdd_section>/final240.json         (Sharpe lookup for library rows)
  <lowdd_section>/build_section13.py    (SANDBOX15: Sharpe + GFC flag)
  ~/workspace/taa-repo/data/library_strategy_detail.json
                                          (attempt-39 monthly equity series)
  <lowdd_composite>/composite.json      (featured composites 12.01/-5.78,
                                          10.01/-5.19)
  <lowdd_composite>/composite_*_monthly.csv
                                          (featured composite monthly series)
  <regime-dash>/assets/lowdd_composite.png
                                          (composite chart, inlined base64)
  <lowdd_section>/lowdd_section_240.csv (table download, inlined data URI)

Template: the live standalone page
  ~/workspace/ts-spaces/low-drawdown-dashboard/index.html
(its table rows, bin headers, callouts and as-of text are regenerated from
the current §13 fragment; its stylesheet and interactive JS are kept
verbatim, so the checked-in file behaves identically.)

Writes:
  low_drawdown_dashboard.html   (single self-contained file, no external
                                  deps -- Google Fonts links removed, fonts
                                  fall back to system stacks)

Re-run any time after a rebaseline / §13 refresh:
    python3 tools/generate_lowdd_dashboard.py

Pattern mirrors tools/generate_dashboard.py (taa_library_dashboard.html):
same repo-root output, same defensive degradation, same verify-then-exit
contract. Verification counts are printed; the build fails loudly when the
row counts, bins, composites or series coverage do not match the §13
source. No fund->stocks look-through: allocations stay fund-level, SPY
stays SPY (Nov 25, 2026 reversal).

Sandbox rows (11) ship WITHOUT a monthly series: their equity was never
exported as EQ files, so the detail panel says "No monthly equity series
is available" and they are excluded from the live selection composite
(the page JS handles a missing series). Library rows (244) all carry an
attempt-39 monthly series from the detail index.
"""

import ast
import base64
import csv
import html as htmllib
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECTION_DIR = os.path.expanduser("~/workspace/goals/market-regime-dashboard-daily-refresh/hidden_files/lowdd_section")
LOWDD_COMPOSITE_DIR = os.path.expanduser(
    "~/workspace/goals/market-regime-dashboard-daily-refresh/hidden_files/lowdd_composite"
)
TEMPLATE = os.path.expanduser("~/workspace/ts-spaces/low-drawdown-dashboard/index.html")
PNG_PATH = os.path.expanduser("~/workspace/ts-spaces/market-regime-dashboard/assets/lowdd_composite.png")
OUT_HTML = os.path.join(REPO, "low_drawdown_dashboard.html")

EXPECTED_LIBRARY = 244
EXPECTED_SANDBOX = 11
EXPECTED_BINS = {"5-10": 4, "10-15": 21, "15-20": 57, "20-25": 94, "25-30": 68}
EXPECTED_PENDING = 1
EXPECTED_EQ = (12.01, -5.78)
EXPECTED_IV = (10.01, -5.19)


def fail(msg):
    print("FAIL: %s" % msg, file=sys.stderr)
    sys.exit(1)


def month_index(dt):
    """datetime -> months since year 0 (Jan 2008 == 24096)."""
    return dt.year * 12 + (dt.month - 1)


def parse_fragment(path):
    """Return (sections, gfc_callout, method_callout, sandbox_paragraph).

    sections: list of dicts {key, h3, rows} in fragment order; each row is a
    dict of the 7 cell texts (HTML kept verbatim for state/why cells).
    """
    with open(path, encoding="utf-8") as f:
        frag = f.read()

    # Callouts: the <div ...> blocks containing the markers.
    def _div_with(marker):
        m = re.search(r'<div[^>]*>(?:(?!</div>).)*?' + re.escape(marker) + r'.*?</div>', frag, re.S)
        return m.group(0) if m else ""

    gfc = _div_with("knocked out")
    method = _div_with("<strong>Method.</strong>")
    if not gfc or not method:
        fail("could not find GFC/method callouts in %s" % path)
    # Sections: <h3>...</h3> followed by an optional <p> and a <table>.
    sections = []
    for m in re.finditer(
        r'<h3[^>]*>(.*?)</h3>\s*(?:<p>(.*?)</p>\s*)?'
        r'<table[^>]*>(.*?)</table>',
        frag,
        re.S,
    ):
        h3, para, table = m.group(1), m.group(2) or "", m.group(3)
        rows = []
        for rm in re.finditer(r'<tr>(.*?)</tr>', table, re.S):
            cells = re.findall(r'<td data-label="([^"]+)">(.*?)</td>', rm.group(1), re.S)
            if not cells:
                continue  # header row (<th> cells)
            if len(cells) != 7:
                fail("fragment row with %d cells (expected 7): %.120s" % (len(cells), rm.group(1)))
            rows.append(dict(cells))
        key = "sandbox" if "Sandbox" in h3 else re.sub(r'<[^>]+>', '', h3).strip().split(" ")[0]
        sections.append({"h3": re.sub(r'<[^>]+>', '', h3).strip(), "para": para, "rows": rows, "key": key})
    if len(sections) != 6:
        fail("fragment has %d sections (expected 6)" % len(sections))
    return sections, gfc, method


def load_sandbox15(path):
    """SANDBOX15 tuples from build_section13.py, via AST (no import)."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SANDBOX15" for t in node.targets):
            return ast.literal_eval(node.value)
    fail("SANDBOX15 not found in %s" % path)


def load_detail_series(path):
    """(file, mode) -> monthly (m, v) series from the detail index.

    Single-mode files store the mode in `label` with mode None, so index
    by (file, mode) and (file, label) alike.
    """
    with open(path, encoding="utf-8") as f:
        entries = json.load(f).get("entries", [])
    series = {}
    for e in entries:
        eq = e.get("equity")
        if not isinstance(eq, list) or len(eq) < 2:
            continue
        m, v = [], []
        for p in eq:
            try:
                ms, val = float(p[0]), float(p[1])
            except (TypeError, ValueError, IndexError):
                continue
            if not (math.isfinite(ms) and math.isfinite(val) and val > 0):
                continue
            dt = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
            m.append(month_index(dt))
            v.append(round(val, 4))
        if len(m) >= 2 and all(b > a for a, b in zip(m, m[1:], strict=False)):
            ser = {"m": m, "v": v}
            file_ = str(e.get("file") or "")
            if e.get("mode") is not None:
                series[(file_, str(e["mode"]))] = ser
            if e.get("label"):
                series[(file_, str(e["label"]))] = ser
    print("detail index: %d entries, %d with usable monthly series" % (len(entries), len(series)))
    return series


def load_composite_series(path):
    """Monthly CSV (date, value) -> (m, v) with the Dec-2007 1.0 anchor."""
    m, v = [24095], [1.0]  # Dec 2007 anchor: composite window starts there
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 2 or not row[0].strip():
                continue
            try:
                dt = datetime.strptime(row[0].strip(), "%Y-%m-%d")
                val = float(row[1])
            except ValueError:
                continue
            if math.isfinite(val) and val > 0:
                m.append(month_index(dt))
                v.append(round(val, 4))
    return {"m": m, "v": v}


def series_stats(m, v):
    """(CAGR %, MaxDD %) of a monthly series, for verification only."""
    if len(m) < 2:
        return None, None
    years = (m[-1] - m[0]) / 12.0
    cagr = (v[-1] / v[0]) ** (1.0 / years) - 1.0 if years > 0 else 0.0
    peak, worst = -math.inf, 0.0
    for x in v:
        peak = max(peak, x)
        worst = min(worst, x / peak - 1.0 if peak > 0 else 0.0)
    return round(cagr * 100, 2), round(worst * 100, 2)


def replace_once(page, old, new, what):
    if page.count(old) != 1:
        fail("expected exactly 1 occurrence of %s (found %d)" % (what, page.count(old)))
    return page.replace(old, new, 1)


def main():
    frag_path = os.path.join(SECTION_DIR, "section13.html")
    sections, gfc_callout, method_callout = parse_fragment(frag_path)
    lib_sections = sections[:5]
    sb_section = sections[5]
    n_lib = sum(len(s["rows"]) for s in lib_sections)
    n_sb = len(sb_section["rows"])
    print("fragment: %d library rows, %d sandbox rows" % (n_lib, n_sb))
    if n_lib != EXPECTED_LIBRARY or n_sb != EXPECTED_SANDBOX:
        fail("fragment counts %d+%d != %d+%d" % (n_lib, EXPECTED_LIBRARY, n_sb, EXPECTED_SANDBOX))
    for s, (key, n) in zip(lib_sections, EXPECTED_BINS.items(), strict=True):
        if len(s["rows"]) != n:
            fail("bin %s has %d rows (expected %d)" % (key, len(s["rows"]), n))

    # ---- Sharpe lookups ----
    with open(os.path.join(SECTION_DIR, "final240.json"), encoding="utf-8") as f:
        final240 = json.load(f)
    sharpe_by_name = {}
    for r in final240["rows"]:
        sharpe_by_name[r["name"]] = r.get("sharpe")
    sandbox15 = load_sandbox15(os.path.join(SECTION_DIR, "build_section13.py"))
    sb_sharpe, sb_gfc = {}, {}
    for _f, m_, disp, _cg, sh, _dd, _per, gfc in sandbox15:
        sb_sharpe["%s · %s" % (disp, m_)] = sh
        sb_gfc["%s · %s" % (disp, m_)] = gfc
    if len(sandbox15) != EXPECTED_SANDBOX:
        fail("SANDBOX15 has %d rows (expected %d)" % (len(sandbox15), EXPECTED_SANDBOX))

    # ---- Series ----
    detail_series = load_detail_series(os.path.join(REPO, "data", "library_strategy_detail.json"))
    with open(os.path.join(LOWDD_COMPOSITE_DIR, "composite.json"), encoding="utf-8") as f:
        comp = json.load(f)
    if (comp["equal_weight"]["cagr"], comp["equal_weight"]["maxdd"]) != EXPECTED_EQ or (
        comp["inv_vol"]["cagr"],
        comp["inv_vol"]["maxdd"],
    ) != EXPECTED_IV:
        fail("composite.json does not match the published composites")
    feat_eq = load_composite_series(os.path.join(LOWDD_COMPOSITE_DIR, "composite_equalweight_monthly.csv"))
    feat_iv = load_composite_series(os.path.join(LOWDD_COMPOSITE_DIR, "composite_invol_monthly.csv"))
    for name, ser, exp in (("equal-weight", feat_eq, EXPECTED_EQ), ("inverse-vol", feat_iv, EXPECTED_IV)):
        if len(ser["m"]) != 225:  # 224 months + Dec-2007 anchor
            fail("featured %s series has %d points (expected 225)" % (name, len(ser["m"])))
        cagr, dd = series_stats(ser["m"], ser["v"])
        print("featured %s from series: %.2f%% / %.2f%% (published %.2f%% / %.2f%%)" % (name, cagr, dd, exp[0], exp[1]))
        if abs(cagr - exp[0]) > 0.05 or abs(dd - exp[1]) > 0.05:
            fail("featured %s series stats do not match composite.json" % name)

    # ---- Build rows + LOWDD_DATA (fragment order == data-row order) ----
    lowdd_rows = []
    table_html = {}
    idx = 0
    missing_series = []
    for si, sec in enumerate(sections):
        is_sb = si == 5
        out_rows = []
        for row in sec["rows"]:
            # Algorithm cell may carry the Sandbox pill (fragment already
            # includes it); drop the pill element, then strip tags.
            _cell = re.sub(r'<span class="pill".*?</span>', '', row["Algorithm"])
            name = re.sub(r'<[^>]+>', '', _cell).strip()
            name = htmllib.unescape(name)
            sharpe = sb_sharpe.get(name) if is_sb else sharpe_by_name.get(name)
            if sharpe is None:
                fail("no Sharpe for row %r" % name)
            # Series: library rows from the attempt-39 detail index.
            ser = None
            if not is_sb:
                mode = name.rsplit(" · ", 1)[-1]
                file_ = None
                for r in final240["rows"]:
                    if r["name"] == name:
                        file_ = r["file"]
                        break
                ser = detail_series.get((file_, mode)) if file_ else None
                if ser is None:
                    missing_series.append(name)
            window = row["Window"]
            if is_sb and not sb_gfc.get(name, True):
                window += " · window does not cover the GFC"
            out_rows.append(
                '<tr data-row="%d"><td class="sel-cell">'
                '<input type="checkbox" class="row-sel" data-row="%d" checked '
                'aria-label="Include in composite: %s"></td>'
                '<td data-label="#">%s</td>'
                '<td data-label="Algorithm">%s '
                '<button type="button" class="plot-btn" data-plot="%d">Plot'
                '</button></td>'
                '<td data-label="CAGR">%s</td><td data-label="MaxDD">%s</td>'
                '<td data-label="Sharpe">%.2f</td>'
                '<td data-label="Window">%s</td>'
                '<td data-label="Current state">%s</td>'
                '<td data-label="Why">%s</td></tr>'
                % (
                    idx,
                    idx,
                    htmllib.escape(name, quote=True),
                    row["#"],
                    row["Algorithm"],
                    idx,
                    row["CAGR"],
                    row["MaxDD"],
                    float(sharpe),
                    window,
                    row["Current state"],
                    row["Why"],
                )
            )
            entry = {"name": name, "sharpe": float(sharpe)}
            if ser is not None:
                entry["s"] = ser
            lowdd_rows.append(entry)
            idx += 1
        ctl = (
            '<span class="bin-ctl"><button type="button" data-bin="all">'
            'All</button><button type="button" data-bin="none">None'
            '</button></span>'
        )
        hid = "sandbox" if is_sb else "bin-" + sec["h3"].split(" ")[1].replace("–", "-").rstrip("%")
        table_html[si] = '<h3 id="%s">%s%s</h3>' % (hid, sec["h3"], ctl)
        if is_sb and sec["para"]:
            table_html[si] += "\n      <p>%s</p>" % sec["para"]
        table_html[si] += (
            '\n      <table class="detail-table lowdd-table">'
            '\n        <thead><tr><th aria-label="Select">'
            '</th><th>#</th><th>Algorithm · mode</th>'
            '<th>CAGR</th><th>MaxDD</th><th>Sharpe</th>'
            '<th>Window</th><th>Current state</th>'
            '<th>Why</th></tr></thead>\n        <tbody>\n          '
            + "\n          ".join(out_rows)
            + '\n        </tbody>\n      </table>'
        )
    print(
        "rows built: %d (series missing for %d: %s)"
        % (len(lowdd_rows), len(missing_series), ", ".join(missing_series) if missing_series else "none")
    )
    if missing_series:
        fail("library rows without an attempt-39 series: %s" % ", ".join(missing_series))

    # ---- Template transforms ----
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    # Self-contained: drop Google Fonts (system stacks already in the CSS).
    for tag in (
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link href="https://fonts.googleapis.com/css2?family=Libre+'
        'Franklin:wght@400;500;600;700;800&family=Source+Serif+4:opsz,'
        'wght@8..60,600;8..60,700&display=swap" rel="stylesheet">',
    ):
        page = replace_once(page, tag + "\n", "", "font link")
    page = replace_once(
        page,
        '<div class="asof">Attempt-37 figures<strong>Data through Nov 20, '
        '2026 close</strong>States through Nov 23, 2026 close</div>',
        '<div class="asof">Attempt-39 figures<strong>Data through Nov 23, '
        '2026 close</strong>States through Nov 23, 2026 close</div>',
        "header as-of",
    )
    page = replace_once(
        page,
        "— 240 modes, each on its own row, with its current state and the rule behind it. Attempt-37 figures;",
        "— 244 modes, each on its own row, with its current state and the rule behind it. Attempt-39 figures;",
        "section-head count",
    )
    page = replace_once(
        page,
        "5 of the 240 rows are pending at publication; the 15 sandbox rows are all computed.",
        "1 of the 244 rows is pending at publication; the 11 sandbox rows are all computed.",
        "how-to-read callout",
    )
    # Tables: replace each template table (bin h3 + table, sandbox h3 + p +
    # table) with the regenerated one.
    for si in range(6):
        hid = "sandbox" if si == 5 else "bin-" + sections[si]["h3"].split(" ")[1].replace("–", "-").rstrip("%")
        if si == 5:
            pat = (
                r'<h3 id="sandbox">.*?</h3>\s*<p>.*?</p>\s*'
                r'<table.*?</table>'
            )
        else:
            pat = r'<h3 id="%s">.*?</h3>\s*<table.*?</table>' % hid
        m = re.search(pat, page, re.S)
        if not m:
            fail("template table %d (%s) not found" % (si, hid))
        page = page[: m.start()] + table_html[si] + page[m.end() :]
    # Callouts from the fragment (current v24 text).
    m = re.search(r'<div class="callout warning">.*?</div>', page, re.S)
    if not m:
        fail("template GFC callout not found")
    page = page[: m.start()] + gfc_callout + page[m.end() :]
    m = re.search(r'<div class="callout" id="method">.*?</div>', page, re.S)
    if not m:
        fail("template method callout not found")
    page = page[: m.start()] + method_callout + page[m.end() :]
    # Downloads -> data URIs.
    with open(os.path.join(SECTION_DIR, "lowdd_section_240.csv"), "rb") as f:
        csv240 = f.read()
    with open(os.path.join(LOWDD_COMPOSITE_DIR, "composite_equalweight_monthly.csv"), "rb") as f:
        csvcomp = f.read()
    page = replace_once(
        page,
        '<a href="assets/lowdd_section_240.csv" download>Download the 240-mode table (CSV)</a>',
        '<a href="data:text/csv;base64,%s" download="lowdd_section_244.csv">'
        'Download the 244-mode table (CSV)</a>' % base64.b64encode(csv240).decode(),
        "table download link",
    )
    page = replace_once(
        page,
        '<a href="assets/lowdd_composite_monthly.csv" download>Download composite monthly equity (CSV)</a>',
        '<a href="data:text/csv;base64,%s" download='
        '"lowdd_composite_monthly.csv">Download composite monthly equity '
        '(CSV)</a>' % base64.b64encode(csvcomp).decode(),
        "composite download link",
    )
    # Footer.
    page = replace_once(
        page,
        "Source: attempt-37 full-library run (1,959 modes, Nov 20, 2026 close) + Nov 24 sandbox session builds.",
        "Source: attempt-39 full-library run (1,980 modes, Nov 23, 2026 close) + Nov 24 sandbox session builds.",
        "footer source",
    )
    # Composite chart -> base64 data URI.
    with open(PNG_PATH, "rb") as f:
        png_b64 = base64.b64encode(f.read()).decode()
    page = replace_once(
        page,
        '<img src="assets/lowdd_composite.png"',
        '<img src="data:image/png;base64,%s"' % png_b64,
        "composite chart img",
    )
    # Data -> inline script (same pattern as the live page's lowdd_data.js).
    data_js = (
        "window.LOWDD_DATA="
        + json.dumps(
            {"rows": lowdd_rows, "featured": {"eq": feat_eq, "iv": feat_iv}}, separators=(",", ":"), ensure_ascii=False
        )
        + ";"
    )
    page = replace_once(
        page, '<script src="assets/lowdd_data.js"></script>', "<script>\n" + data_js + "\n</script>", "data script tag"
    )

    # ---- Verification against the §13 source ----
    checks = {
        "library rows": n_lib,
        "sandbox rows": n_sb,
        "data rows rendered": page.count('<tr data-row="'),
        "rows in LOWDD_DATA": len(lowdd_rows),
        "rows with series": sum(1 for r in lowdd_rows if "s" in r),
        "rows without series (sandbox)": sum(1 for r in lowdd_rows if "s" not in r),
        "'state pending' cells": page.count("state pending — not computed in the preview"),
        "Attempt-37 mentions": page.count("Attempt-37"),
        "240-mode mentions": page.count("240-mode") + page.count("240 modes"),
        "crypto tickers in tables (BTC-USD/ETH-USD)": sum(
            page[page.find("<table") : page.rfind("</table>")].count(t) for t in ("BTC-USD", "ETH-USD")
        ),
        "external asset refs": (page.count('src="assets/') + page.count('href="assets/')),
        "Google Fonts refs": page.count("fonts.googleapis.com"),
    }
    for k, v in checks.items():
        print("%s: %s" % (k, v))
    ok = (
        n_lib == EXPECTED_LIBRARY
        and n_sb == EXPECTED_SANDBOX
        and checks["data rows rendered"] == 255
        and checks["rows in LOWDD_DATA"] == 255
        and checks["rows with series"] == 244
        and checks["rows without series (sandbox)"] == 11
        and checks["'state pending' cells"] == EXPECTED_PENDING
        and checks["Attempt-37 mentions"] == 0
        and checks["240-mode mentions"] == 0
        and checks["crypto tickers in tables (BTC-USD/ETH-USD)"] == 0
        and checks["external asset refs"] == 0
        and checks["Google Fonts refs"] == 0
    )
    # Spot rows against the §13 source.
    spot = [
        ("Industry trends (Donchian/Keltner breakout) · indtrend_ew", "35.23%", "-25.17%"),
        ("HAA · haa_simple_spy", "10.49%", "-19.14%"),
        ("Super-algorithm champion · super_champion", "21.04%", "-23.69%"),
    ]
    for name, cagr, dd in spot:

        def _cell_name(cell):
            cell = re.sub(r'<span class="pill".*?</span>', '', cell)
            return htmllib.unescape(re.sub(r'<[^>]+>', '', cell)).strip()

        frag_row = [r for s in sections for r in s["rows"] if _cell_name(r["Algorithm"]) == name]
        if not frag_row:
            fail("spot row missing from fragment: %s" % name)
        got = frag_row[0]
        if got["CAGR"] != cagr or got["MaxDD"] != dd:
            fail("spot row %s: fragment %s/%s != %s/%s" % (name, got["CAGR"], got["MaxDD"], cagr, dd))
        if '>%s <' % name not in page and name not in page:
            fail("spot row missing from output: %s" % name)
        print("spot OK: %s %s / %s" % (name, cagr, dd))
    print("VERIFY:", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote %s (%d bytes)" % (OUT_HTML, len(page)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
