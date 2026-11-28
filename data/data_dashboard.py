#!/usr/bin/env python3
"""Data health dashboard for the taa-strategy-library.

Scans every input data panel the strategies read, cross-references the
data/ensure_cache.py builder registry, and renders a static HTML dashboard:
data/dashboard.html. Regenerate any time with:

    python3 data/data_dashboard.py

The dashboard shows per panel: exists/missing, rows, date range, size, age,
and which builder regenerates it (or "manual" when no public source exists).
"""

import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "dashboard.html")

sys.path.insert(0, REPO)
from data.ensure_cache import BUILDERS  # noqa: E402

# (filename, description, category)
PANELS = [
    # prices
    ("sp500_prices.parquet", "S&P 500 OHLCV panel", "prices"),
    ("spy_daily.parquet", "SPY daily prices", "prices"),
    ("sector_etf_prices_11.parquet", "11 sector ETF prices", "prices"),
    ("daa_prices.csv", "DAA strategy price set", "prices"),
    ("vfisx_daily.csv", "VFISX daily (Treasury proxy)", "prices"),
    # factors / industries
    ("french_48_industry_vw.parquet", "French 48 industries, value-weight", "factors"),
    ("french_48_industry_ew.parquet", "French 48 industries, equal-weight", "factors"),
    ("french_ff5_monthly.parquet", "Fama-French 5 factors, monthly", "factors"),
    # macro
    ("fredmd_current.csv", "FRED-MD macro panel (14 series)", "macro"),
    ("fred_cache.csv", "FRED series cache", "macro"),
    ("fred_t5yie.csv", "FRED 5Y inflation expectations", "macro"),
    ("bamlh0a0hym2_full.csv", "BofA HY credit spread (full history)", "macro"),
    ("consolidated_tips_10yr_yield.csv", "10Y TIPS real yield", "macro"),
    ("oecd_cli_monthly.csv", "OECD Composite Leading Indicators", "macro"),
    # valuation / earnings
    ("cape_monthly.csv", "Shiller CAPE, monthly", "valuation"),
    ("sacevs_earnings.csv", "S&P 500 earnings yield inputs", "valuation"),
    ("erp_inputs.csv", "Equity risk premium model inputs", "valuation"),
    ("carry_divyields.csv", "Dividend yields for carry strategies", "valuation"),
    ("sector_pe_cache.csv", "Sector P/E ratios", "valuation"),
    # membership
    ("sp500_membership.csv", "S&P 500 historical membership", "membership"),
    ("nasdaq100_membership.csv", "Nasdaq-100 historical membership", "membership"),
    # sentiment
    ("aaii_sentiment.csv", "AAII investor sentiment", "sentiment"),
    ("nyse_ad.csv", "NYSE advance/decline (manual drop-in)", "sentiment"),
    ("pcr.csv", "Put/call ratio", "sentiment"),
    ("epu.csv", "Economic policy uncertainty", "sentiment"),
    # FMP caches
    ("payout_cache.csv", "FMP net payout yields (S&P 500)", "fmp"),
    ("insider_stats_cache.csv", "FMP insider transaction stats", "fmp"),
    ("insider_opportunistic.csv", "Opportunistic insider signal", "fmp"),
    ("analyst_grades_cache.csv", "FMP analyst rating grades", "fmp"),
]


def probe(path):
    """Return (rows, date_min, date_max) or (None, None, None)."""
    try:
        if path.endswith(".parquet"):
            import pandas as pd

            df = pd.read_parquet(path, columns=None)
            rows = len(df)
        else:
            import pandas as pd

            df = pd.read_csv(path, usecols=[0], low_memory=False)
            rows = len(df)
        col = df.columns[0]
        try:
            d = pd.to_datetime(df[col], errors="coerce").dropna()
            if len(d):
                return rows, str(d.min())[:10], str(d.max())[:10]
        except Exception:
            pass
        return rows, None, None
    except Exception:
        return None, None, None


def age_days(mtime):
    return (datetime.datetime.now() - datetime.datetime.fromtimestamp(mtime)).days


def main():
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    rows_html = []
    counts = {"ok": 0, "missing": 0, "stale": 0}
    for fname, desc, cat in PANELS:
        path = os.path.join(HERE, fname)
        builder = BUILDERS.get(fname, "manual / none")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            size = os.path.getsize(path)
            size_s = f"{size / 1e6:.1f} MB" if size > 1e6 else f"{size / 1e3:.0f} KB"
            age = age_days(os.path.getmtime(path))
            n, d0, d1 = probe(path)
            stale = age > 45
            status = "stale" if stale else "ok"
            counts[status] += 1
            status_badge = '<span class="badge stale">STALE</span>' if stale else '<span class="badge ok">OK</span>'
            age_s = f"{age}d" + (" ⚠" if stale else "")
            rows_html.append(
                f"<tr><td>{fname}</td><td>{desc}</td><td>{cat}</td>"
                f"<td>{status_badge}</td>"
                f"<td class=num>{n if n is not None else '?'}</td>"
                f"<td>{(d0 or '?') + ' → ' + (d1 or '?')}</td>"
                f"<td class=num>{size_s}</td><td class=num>{age_s}</td>"
                f"<td class=mono>{builder}</td></tr>"
            )
        else:
            counts["missing"] += 1
            rows_html.append(
                f"<tr class=miss><td>{fname}</td><td>{desc}</td><td>{cat}</td>"
                f'<td><span class="badge miss">MISSING</span></td>'
                f"<td class=num>–</td><td>–</td><td class=num>–</td>"
                f"<td class=num>–</td><td class=mono>{builder}</td></tr>"
            )

    total = len(PANELS)
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>TAA Data Dashboard</title>
<style>
body {{ font-family: -apple-system, Helvetica, Arial, sans-serif; margin: 24px; color: #222; }}
h1 {{ font-size: 22px; }} .sub {{ color: #666; margin-bottom: 16px; }}
.cards {{ display: flex; gap: 12px; margin-bottom: 18px; }}
.card {{ border: 1px solid #ddd; border-radius: 8px; padding: 12px 18px; min-width: 110px; }}
.card .n {{ font-size: 26px; font-weight: 700; }}
.card .l {{ color: #666; font-size: 12px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
th, td {{ border-bottom: 1px solid #eee; padding: 7px 9px; text-align: left; }}
th {{ background: #f7f7f7; position: sticky; top: 0; }}
tr.miss {{ background: #fff5f5; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.mono {{ font-family: monospace; font-size: 12px; }}
.badge {{ font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 10px; }}
.badge.ok {{ background: #def7e5; color: #157a3a; }}
.badge.stale {{ background: #fff3d6; color: #8a6d00; }}
.badge.miss {{ background: #ffd9d9; color: #a02020; }}
.foot {{ margin-top: 14px; color: #888; font-size: 12px; }}
</style></head><body>
<h1>TAA Strategy Library — Data Dashboard</h1>
<div class="sub">Generated {now} · {total} input panels · regenerate with <code>python3 data/data_dashboard.py</code> · full rebuild with <code>python3 data/build_all.py</code></div>
<div class="cards">
<div class="card"><div class="n">{counts['ok']}</div><div class="l">healthy</div></div>
<div class="card"><div class="n">{counts['stale']}</div><div class="l">stale (&gt;45d)</div></div>
<div class="card"><div class="n">{counts['missing']}</div><div class="l">missing</div></div>
<div class="card"><div class="n">{len(BUILDERS)}</div><div class="l">builders registered</div></div>
</div>
<table><tr><th>file</th><th>description</th><th>category</th><th>status</th>
<th style="text-align:right">rows</th><th>date range</th>
<th style="text-align:right">size</th><th style="text-align:right">age</th><th>builder</th></tr>
{''.join(rows_html)}
</table>
<div class="foot">STALE = older than 45 days (price panels refresh via data/pull_ohlcv.py). MISSING files with a builder auto-generate on strategy import; "manual / none" files fail loudly with the manual step.</div>
</body></html>"""
    with open(OUT, "w") as f:
        f.write(html)
    print(f"wrote {OUT}: {counts['ok']} ok, {counts['stale']} stale, {counts['missing']} missing of {total}")


if __name__ == "__main__":
    main()
