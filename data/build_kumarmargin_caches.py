#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builder for the Deuskar-Kumar-Poland margin-credit caches (registered
in data/ensure_cache.py): kumarmargin_margin.csv,
kumarmargin_gdp_vintages.csv, kumarmargin_prices.csv,
kumarmargin_fred.csv, kumarmargin_shiller.csv.

Delegates to strategy_kumarmargin.fetch_data(), which pulls each
source (NYSE Facts & Figures via the Wayback Machine, the FINRA
margin workbook, Philadelphia Fed NOUTPUT vintages, Yahoo adjusted
closes, FRED DTB3, Shiller ie_data) and writes the caches into data/.
Fails loudly per source; see the strategy file's SOURCE section.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import strategy_kumarmargin  # noqa: E402

if __name__ == "__main__":
    strategy_kumarmargin.fetch_data()
    print("kumarmargin caches built")
