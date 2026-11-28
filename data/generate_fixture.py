"""
Generate test fixtures for any ticker list.

Usage:
    python3 data/generate_fixture.py --tickers SPY,QQQ,GLD --start 2020-01-01 --end 2023-12-31
    python3 data/generate_fixture.py --tickers DBA,DBB,DBE,DBP --output commodity_fixture.csv
    python3 data/generate_fixture.py --list  (show existing fixtures)

This downloads from Yahoo Finance ONCE to create the fixture, then the fixture is
frozen and committed to git. Agents use the frozen fixture — they never hit the API.

Why: Different strategies need different tickers. A commodity strategy needs DBA/DBB/DBE/DBP.
A sector rotator needs XLK/XLF/XLV. Generic fixtures don't cover these. This generator
lets agents create a fixture for exactly the tickers their strategy needs.

Rules:
- Fixtures are for testing LOGIC, not validation NUMBERS.
- Keep fixtures under 1MB (use 2-3 years of data, not decades).
- Use a descriptive filename.
- Commit the fixture to git so other agents can use it.
"""

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
FIXTURES_DIR = REPO_ROOT / "data" / "test_fixtures"


def generate_fixture(tickers: list[str], start: str, end: str, output: str = None) -> Path:
    """Download ticker data once and save as a frozen fixture."""
    try:
        import pandas as pd  # noqa: F401 -- availability check; removing changes the ImportError path
        import yfinance as yf
    except ImportError as e:
        print(f"Missing dependency: {e}", file=sys.stderr)
        print("Run: pip install yfinance pandas", file=sys.stderr)
        sys.exit(1)

    print(f"Downloading {', '.join(tickers)} from {start} to {end}...")
    print("(This is a ONE-TIME download. The fixture will be frozen.)")

    data = yf.download(tickers, start=start, end=end, auto_adjust=True, progress=False)

    # Handle single vs multi ticker
    if len(tickers) == 1:
        closes = data[["Close"]].rename(columns={"Close": tickers[0]})
    else:
        closes = data["Close"]

    # Drop rows where all are NaN
    closes = closes.dropna(how="all")
    closes.index.name = "Date"
    if closes.empty:
        print("ERROR: yfinance returned no data for the requested tickers.", file=sys.stderr)
        sys.exit(1)
    missing = [t for t in tickers if t not in closes.columns or closes[t].dropna().empty]
    if missing:
        print(f"ERROR: yfinance returned no data for {missing}; not writing a partial fixture.", file=sys.stderr)
        sys.exit(1)

    # Determine output path
    if output:
        out_path = FIXTURES_DIR / output
    else:
        ticker_str = "_".join(tickers[:4]).lower()
        if len(tickers) > 4:
            ticker_str += f"_plus{len(tickers) - 4}"
        start_clean = start.replace("-", "")
        end_clean = end.replace("-", "")
        out_path = FIXTURES_DIR / f"{ticker_str}_{start_clean}_{end_clean}.csv"

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).parent))
    from atomic_io import atomic_write_csv

    atomic_write_csv(closes, out_path)

    size_kb = out_path.stat().st_size / 1024
    print(f"\nGenerated: {out_path}")
    print(f"  Shape: {closes.shape[0]} rows x {closes.shape[1]} cols")
    print(f"  Size: {size_kb:.0f}KB")
    print(f"  Date range: {closes.index[0].date()} to {closes.index[-1].date()}")

    if size_kb > 1024:
        print(f"\n  WARNING: {size_kb:.0f}KB exceeds 1MB guideline.", file=sys.stderr)
        print("  Consider a shorter date range.", file=sys.stderr)

    print("\nNext steps:")
    print(
        f"  1. Test your strategy: python3 -c \"import pandas as pd; df=pd.read_csv('{out_path}', index_col=0, parse_dates=True); print(df.shape)\""
    )
    print(f"  2. Commit: git add {out_path} && git commit -m \"Add test fixture for <strategy>\"")

    return out_path


def list_fixtures():
    """List all existing fixtures."""
    if not FIXTURES_DIR.exists():
        print("No fixtures directory found.")
        return

    fixtures = sorted(FIXTURES_DIR.glob("*.csv"))
    if not fixtures:
        print("No fixtures found.")
        return

    print(f"Existing fixtures in {FIXTURES_DIR}:\n")
    for f in fixtures:
        size_kb = f.stat().st_size / 1024
        print(f"  {f.name} ({size_kb:.0f}KB)")


def main():
    parser = argparse.ArgumentParser(
        description="Generate a test fixture for specific tickers (one-time download, then frozen)"
    )
    parser.add_argument("--tickers", help="Comma-separated tickers (e.g., SPY,QQQ,GLD)")
    parser.add_argument("--start", default="2020-01-01", help="Start date (default: 2020-01-01)")
    parser.add_argument("--end", default="2023-12-31", help="End date (default: 2023-12-31)")
    parser.add_argument("--output", help="Output filename (default: auto-generated)")
    parser.add_argument("--list", action="store_true", help="List existing fixtures")

    args = parser.parse_args()

    if args.list:
        list_fixtures()
        return

    if not args.tickers:
        parser.error("--tickers is required (or use --list to see existing fixtures)")

    tickers = [t.strip().upper() for t in args.tickers.split(",")]
    generate_fixture(tickers, args.start, args.end, args.output)


if __name__ == "__main__":
    main()
