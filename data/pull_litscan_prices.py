#!/usr/bin/env python3
"""Build data/litscan_20261108_prices.csv. Yahoo first, FMP only for the rest.

Registered with ensure_cache. Does not call ensure_cache itself.
Does not print the FMP key. Every FMP fill is printed by data_loader.
"""

from __future__ import annotations

import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "research", "sandbox"))

os.environ["LITSCAN_BUILDING"] = "1"

from litscan_common import load_etf  # noqa: E402

TICKERS = [
    "SPY",
    "BIL",
    "IVV",
    "PDP",
    "DVOL",
    "OEF",
    "MDY",
    "TLT",
    "GLD",
    "QQQ",
    "EFA",
    "IEF",
    "SHY",
    "XLB",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLU",
    "XLV",
    "XLY",
    "XLRE",
    "XLC",
    "^VIX",
    "^IRX",
]


def main() -> None:
    frame = load_etf(TICKERS)
    print(f"[pull_litscan_prices] {frame.shape[0]} rows x {frame.shape[1]} columns", flush=True)


if __name__ == "__main__":
    main()
