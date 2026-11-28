#!/usr/bin/env python3
"""Master data-build: regenerate every regenerable input panel with one command.

Usage:
    python3 data/build_all.py                # build all missing panels, skip existing
    python3 data/build_all.py --force         # rebuild everything from scratch
    python3 data/build_all.py --only fred_cache.csv,cape_monthly.csv
    python3 data/build_all.py --skip payout_cache.csv,analyst_grades_cache.csv

Builds run in dependency order (e.g. insider_stats before insider_opportunistic,
membership before constituents, ohlcv before piotroski fscores). Each builder is
idempotent: existing non-empty files are skipped unless --force is given.

WARNING: a full from-scratch build makes thousands of API calls (FMP, FRED,
Yahoo, OECD, Ken French) and can take hours; respect rate limits. Prefer
--only/--skip for targeted rebuilds.

Panels with no public source (see MANUAL_STEPS in data/ensure_cache.py:
nyse_ad.csv, erp_inputs.csv, membership/sp600.csv) are reported as
MANUAL-ONLY and never built here.

Exit code: 0 if nothing failed, 1 if any builder failed.
"""

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from data.ensure_cache import BUILDERS  # noqa: E402

# Dependency-ordered build list. Each entry: (cache file, builder script).
# Builders that produce multiple files appear once per file; the script itself
# is idempotent so re-running is a cheap no-op.
BUILD_ORDER = [
    # --- original seven ---
    ("payout_cache.csv", "pull_payout.py"),
    ("insider_stats_cache.csv", "insider_sentiment.py"),
    ("insider_opportunistic.csv", "build_opportunistic.py"),
    ("analyst_grades_cache.csv", "pull_analyst_grades.py"),
    ("fredmd_current.csv", "pull_fredmd.py"),
    ("consolidated_tips_10yr_yield.csv", "pull_tips_yield.py"),
    ("bamlh0a0hym2_full.csv", "pull_baml_spread.py"),
    # --- French panels (one script, three files) ---
    ("french_48_industry_vw.parquet", "pull_french_panels.py"),
    ("french_48_industry_ew.parquet", "pull_french_panels.py"),
    ("french_ff5_monthly.parquet", "pull_french_panels.py"),
    # --- French daily industry panels + daily RF (one script, three files) ---
    ("french_48_industry_vw_daily.parquet", "pull_french_industry_daily.py"),
    ("french_48_industry_ew_daily.parquet", "pull_french_industry_daily.py"),
    ("french_rf_daily.parquet", "pull_french_industry_daily.py"),
    # --- membership before constituents ---
    ("membership/sp500.csv", "pull_membership.py"),
    ("membership/nasdaq100.csv", "pull_membership.py"),
    ("membership/dow30.csv", "pull_membership.py"),
    ("sp500_constituents.csv", "pull_constituents.py"),
    ("sector_pe_cache.csv", "pull_sector_pe_adapter.py"),
    # --- fundamentals ---
    ("fundamentals_cache.csv", "pull_fundamentals.py"),
    ("fundamentals_quarterly.csv", "pull_fundamentals.py"),
    ("fundamentals_pit_q.csv", "pull_fundamentals_pit.py"),
    # --- sentiment ---
    ("aaii_sentiment.csv", "pull_aaii.py"),
    ("epu.csv", "pull_epu.py"),
    ("pcr.csv", "pull_pcr.py"),
    # --- macro ---
    ("fred_cache.csv", "pull_fred_cache.py"),
    ("fred_daily_cache.csv", "pull_fred_daily.py"),
    ("fred_t5yie.csv", "pull_t5yie.py"),
    ("fred_cli_panel.csv", "pull_fred_cli_panel.py"),
    ("oecd_cli_monthly.csv", "pull_oecd_cli.py"),
    ("oecd_cli_diffusion_monthly.csv", "pull_oecd_cli.py"),
    ("carry_divyields.csv", "pull_divyields.py"),
    ("cape_monthly.csv", "pull_cape_monthly.py"),
    ("sacevs_earnings.csv", "pull_sacevs_earnings.py"),
    ("treasury_inputs.csv", "pull_treasury_inputs.py"),
    ("jtsjol.csv", "pull_jtsjol.py"),
    ("hec_macro_fred.csv", "pull_hec_macro.py"),
    # --- prices ---
    ("sector_etf_prices_11.parquet", "pull_sector_etf_11.py"),
    ("sector_etf_prices.parquet", "pull_sector_etf_6.py"),
    ("sp500_ohlcv.parquet", "pull_ohlcv.py"),
    ("sp500_prices.parquet", "pull_sp500_prices.py"),
    ("sp500_pit_prices.parquet", "pull_sp500_pit_prices.py"),
    ("spy_daily.parquet", "pull_spy_daily.py"),
    ("taa_prices.csv", "pull_taa_prices.py"),
    ("daa_prices.csv", "pull_daa_prices.py"),
    ("vaa_deep_mf_prices.csv", "pull_vaa_deep_mf_prices.py"),
    ("vix_cache.csv", "pull_vix_cache.py"),
    ("vfisx_daily.csv", "pull_vfisx_daily.py"),
    # --- derived (needs ohlcv + fundamentals first) ---
    ("piotroski_fscores_pit.parquet", "pull_piotroski_fscores.py"),
    ("divstreak_cache.csv", "build_divstreak_cache.py"),
    ("divyield_ttm.csv", "build_divyield_cache.py"),
    ("sp500_sectors.csv", "build_sector_cache.py"),
    ("regimes_macro_cache.parquet", "pull_regimes_macro.py"),
    # --- French momentum (separate from 48-industry panels) ---
    ("french_mom_monthly.parquet", "pull_french_mom.py"),
]

MANUAL_ONLY = ["nyse_ad.csv", "erp_inputs.csv", "membership/sp600.csv"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="rebuild even if the file exists")
    ap.add_argument("--only", default="", help="comma-separated cache names to build (default: all)")
    ap.add_argument("--skip", default="", help="comma-separated cache names to skip")
    args = ap.parse_args()

    only = {s.strip() for s in args.only.split(",") if s.strip()}
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}

    # Sanity: every registered builder is in the build order.
    unordered = set(BUILDERS) - {c for c, _ in BUILD_ORDER} - set(MANUAL_ONLY)
    if unordered:
        print(f"[build_all] WARNING: registered but not in BUILD_ORDER: {sorted(unordered)}")

    results = []  # (cache, status, detail)
    ran_scripts = set()
    t0 = time.time()
    for cache, script in BUILD_ORDER:
        if only and cache not in only:
            continue
        if cache in skip:
            results.append((cache, "SKIPPED", "user --skip"))
            continue
        path = os.path.join(HERE, cache)
        if os.path.exists(path) and os.path.getsize(path) > 0 and not args.force:
            results.append((cache, "SKIPPED", "exists"))
            continue
        if script in ran_scripts:
            # Multi-file builder already ran for an earlier file; re-check.
            if os.path.exists(path) and os.path.getsize(path) > 0:
                results.append((cache, "BUILT", f"via {script} (earlier file)"))
            else:
                results.append((cache, "FAILED", f"{script} ran but {cache} missing"))
            continue
        ran_scripts.add(script)
        print(f"[build_all] building {cache} via data/{script} ...", flush=True)
        import subprocess

        cmd = [sys.executable, os.path.join(HERE, script)]
        if args.force:
            cmd.append("--force")
        proc = subprocess.run(cmd, capture_output=True, text=True)
        ok = proc.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0
        if ok:
            results.append((cache, "BUILT", f"{os.path.getsize(path)} bytes"))
        else:
            tail = (proc.stderr or proc.stdout or "")[-400:].replace("\n", " ")
            results.append((cache, "FAILED", f"exit {proc.returncode}: {tail}"))

    for m in MANUAL_ONLY:
        results.append((m, "MANUAL-ONLY", "no public source; see ensure_cache.MANUAL_STEPS"))

    print()
    print(f"{'cache':45s} {'status':12s} detail")
    print("-" * 90)
    counts = {}
    for cache, status, detail in results:
        counts[status] = counts.get(status, 0) + 1
        print(f"{cache:45s} {status:12s} {detail[:60]}")
    print("-" * 90)
    print("summary: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) + f"  ({time.time() - t0:.0f}s)")
    return 1 if counts.get("FAILED") else 0


if __name__ == "__main__":
    sys.exit(main())
