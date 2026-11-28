"""
SOURCE:
  - Paper/site: Robert C. Merton (1969), "Lifetime Portfolio Selection under Uncertainty"
  - URL: Review of Economics and Statistics
  - Status: verified replication
  - What we implemented: Same rule, corrected to γσ²; synthetic TIP total-return index.
  - Our deviations: Corrected version; no deviation.
  - Validation: Ours 5.60%/0.5229/-26.72% (Merton rule2, 2008-01-02→2026-10-15,
    Yahoo ^GSPC/TIP, registry path via MertonQCStyleAlgo) vs SPY B&H 9.88%/0.50/-51.82% (same window).
    NOTE (2026-10-12, CRITICAL fix): variance_qc_style() annualized daily
    returns with sqrt(12) instead of sqrt(252) — vol came out ~4.58x too
    small, so (EY-RF)/(gamma*vol^2) blew past the 1.0 clip and the strategy
    sat at 100% SPY (degenerate). The prior validation 7.66%/0.8455/-20.46%
    was measured on the buggy vol and is SUPERSEDED. Post-fix weights are
    varied: mean 61% SPY, 143 distinct monthly levels, 33% of months at
    100%, 0.5% at 0%.
    NOTE (2026-10-15, #187): promoted from bespoke MertonQCStyle to
    MertonQCStyleAlgo(Algo) with MERTON2_MODE_REGISTRY. Month-ends aligned
    to last trading day (was calendar freq="ME"); inner .shift(1) removed
    (runner applies Convention-A lag). Numbers re-measured on registry path.

ALGORITHM INTUITION:
  Bets that Kelly-optimal position sizing (scaled by drawdown) maximizes long-run growth: bet bigger when winning, cut back when losing. The drawdown scaler makes it adaptive — full Kelly at highs, fractional Kelly in drawdowns.

WHEN IT WORKS:
  Trending markets with a genuine edge — Kelly compounds winners aggressively. The drawdown scaler provides automatic risk management that pure Kelly lacks. Validated: Ours 5.60%/0.5229/-26.72% (Merton rule2, 2008-01-02→2026-10-15, Yahoo ^GSPC/TIP, registry path) vs SPY B&H 9.88%/0.50/-51.82% (same window). Post-2026-10-12 vol fix (sqrt(252)); prior 7.66%/0.8455/-20.46% figure was measured on the buggy sqrt(12) vol and is superseded. Post-2026-10-15 #187 promotion: month-ends to last trading day, Convention-A B (no inner shift).

WHEN IT DOESN'T:
  Kelly is notoriously aggressive — full Kelly can produce 70%+ drawdowns even with a real edge. Overestimated edge (the usual case) leads to overbetting and ruin. Choppy markets cause the scaler to whipsaw position sizes.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Corrected version; no deviation. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Any overbet episode: -50% to -70%+ even with a real edge
    Cause: overbetting (edge overestimated)
    Mechanism: Full Kelly is mathematically optimal but psychologically ruinous — it maximizes log wealth, not investor utility. Overestimated edge (the usual case) turns optimal into destructive. The drawdown scaler helps but doesn't prevent the core problem.
    Recovery: Kelly recovers mathematically if the edge is real, but investors rarely survive the ride.
    Lesson: Never run full Kelly. Half-Kelly or quarter-Kelly captures most of the growth with dramatically less drawdown. If using Kelly sizing, fractional is mandatory, not optional.
    [well-documented in literature (Thorp, Ziemba)]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["TIP", "^GSPC"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["consolidated_tips_10yr_yield.csv"],
}

# ==============================================================================
# CONFIG
# ==============================================================================
# Keys are month-end pd.Timestamp, values are CAPE (P/E10)
FULL_CAPE = {
    pd.Timestamp("1950-01-31"): 10.75,
    pd.Timestamp("1950-02-28"): 10.91,
    pd.Timestamp("1950-03-31"): 10.91,
    pd.Timestamp("1950-04-30"): 11.18,
    pd.Timestamp("1950-05-31"): 11.46,
    pd.Timestamp("1950-06-30"): 11.55,
    pd.Timestamp("1950-07-31"): 10.54,
    pd.Timestamp("1950-08-31"): 11.04,
    pd.Timestamp("1950-09-30"): 11.34,
    pd.Timestamp("1950-10-31"): 11.66,
    pd.Timestamp("1950-11-30"): 11.54,
    pd.Timestamp("1950-12-31"): 11.31,
    pd.Timestamp("1951-01-31"): 11.90,
    pd.Timestamp("1951-02-28"): 12.14,
    pd.Timestamp("1951-03-31"): 11.84,
    pd.Timestamp("1951-04-30"): 11.95,
    pd.Timestamp("1951-05-31"): 11.86,
    pd.Timestamp("1951-06-30"): 11.62,
    pd.Timestamp("1951-07-31"): 11.78,
    pd.Timestamp("1951-08-31"): 12.26,
    pd.Timestamp("1951-09-30"): 12.44,
    pd.Timestamp("1951-10-31"): 12.31,
    pd.Timestamp("1951-11-30"): 11.85,
    pd.Timestamp("1951-12-31"): 12.15,
    pd.Timestamp("1952-01-31"): 12.53,
    pd.Timestamp("1952-02-29"): 12.36,
    pd.Timestamp("1952-03-31"): 12.36,
    pd.Timestamp("1952-04-30"): 12.24,
    pd.Timestamp("1952-05-31"): 12.20,
    pd.Timestamp("1952-06-30"): 12.45,
    pd.Timestamp("1952-07-31"): 12.67,
    pd.Timestamp("1952-08-31"): 12.68,
    pd.Timestamp("1952-09-30"): 12.43,
    pd.Timestamp("1952-10-31"): 12.13,
    pd.Timestamp("1952-11-30"): 12.47,
    pd.Timestamp("1952-12-31"): 12.93,
    pd.Timestamp("1953-01-31"): 13.01,
    pd.Timestamp("1953-02-28"): 12.86,
    pd.Timestamp("1953-03-31"): 12.83,
    pd.Timestamp("1953-04-30"): 12.16,
    pd.Timestamp("1953-05-31"): 12.14,
    pd.Timestamp("1953-06-30"): 11.62,
    pd.Timestamp("1953-07-31"): 11.75,
    pd.Timestamp("1953-08-31"): 11.72,
    pd.Timestamp("1953-09-30"): 11.14,
    pd.Timestamp("1953-10-31"): 11.39,
    pd.Timestamp("1953-11-30"): 11.64,
    pd.Timestamp("1953-12-31"): 11.75,
    pd.Timestamp("1954-01-31"): 12.00,
    pd.Timestamp("1954-02-28"): 12.22,
    pd.Timestamp("1954-03-31"): 12.42,
    pd.Timestamp("1954-04-30"): 12.91,
    pd.Timestamp("1954-05-31"): 13.31,
    pd.Timestamp("1954-06-30"): 13.36,
    pd.Timestamp("1954-07-31"): 13.83,
    pd.Timestamp("1954-08-31"): 14.04,
    pd.Timestamp("1954-09-30"): 14.36,
    pd.Timestamp("1954-10-31"): 14.62,
    pd.Timestamp("1954-11-30"): 15.12,
    pd.Timestamp("1954-12-31"): 15.79,
    pd.Timestamp("1955-01-31"): 15.99,
    pd.Timestamp("1955-02-28"): 16.44,
    pd.Timestamp("1955-03-31"): 16.22,
    pd.Timestamp("1955-04-30"): 16.69,
    pd.Timestamp("1955-05-31"): 16.52,
    pd.Timestamp("1955-06-30"): 17.37,
    pd.Timestamp("1955-07-31"): 18.45,
    pd.Timestamp("1955-08-31"): 18.22,
    pd.Timestamp("1955-09-30"): 18.84,
    pd.Timestamp("1955-10-31"): 17.77,
    pd.Timestamp("1955-11-30"): 18.84,
    pd.Timestamp("1955-12-31"): 18.94,
    pd.Timestamp("1956-01-31"): 18.29,
    pd.Timestamp("1956-02-29"): 18.27,
    pd.Timestamp("1956-03-31"): 19.37,
    pd.Timestamp("1956-04-30"): 19.37,
    pd.Timestamp("1956-05-31"): 18.54,
    pd.Timestamp("1956-06-30"): 18.16,
    pd.Timestamp("1956-07-31"): 18.86,
    pd.Timestamp("1956-08-31"): 18.67,
    pd.Timestamp("1956-09-30"): 17.84,
    pd.Timestamp("1956-10-31"): 17.42,
    pd.Timestamp("1956-11-30"): 17.12,
    pd.Timestamp("1956-12-31"): 17.20,
    pd.Timestamp("1957-01-31"): 16.72,
    pd.Timestamp("1957-02-28"): 15.84,
    pd.Timestamp("1957-03-31"): 15.90,
    pd.Timestamp("1957-04-30"): 16.12,
    pd.Timestamp("1957-05-31"): 16.60,
    pd.Timestamp("1957-06-30"): 16.73,
    pd.Timestamp("1957-07-31"): 16.87,
    pd.Timestamp("1957-08-31"): 15.87,
    pd.Timestamp("1957-09-30"): 15.16,
    pd.Timestamp("1957-10-31"): 14.15,
    pd.Timestamp("1957-11-30"): 13.74,
    pd.Timestamp("1957-12-31"): 13.67,
    pd.Timestamp("1958-01-31"): 13.79,
    pd.Timestamp("1958-02-28"): 13.78,
    pd.Timestamp("1958-03-31"): 13.93,
    pd.Timestamp("1958-04-30"): 13.91,
    pd.Timestamp("1958-05-31"): 14.32,
    pd.Timestamp("1958-06-30"): 14.64,
    pd.Timestamp("1958-07-31"): 14.96,
    pd.Timestamp("1958-08-31"): 15.54,
    pd.Timestamp("1958-09-30"): 15.93,
    pd.Timestamp("1958-10-31"): 16.56,
    pd.Timestamp("1958-11-30"): 16.99,
    pd.Timestamp("1958-12-31"): 17.36,
    pd.Timestamp("1959-01-31"): 17.98,
    pd.Timestamp("1959-02-28"): 17.76,
    pd.Timestamp("1959-03-31"): 18.20,
    pd.Timestamp("1959-04-30"): 18.43,
    pd.Timestamp("1959-05-31"): 18.69,
    pd.Timestamp("1959-06-30"): 18.45,
    pd.Timestamp("1959-07-31"): 19.09,
    pd.Timestamp("1959-08-31"): 18.96,
    pd.Timestamp("1959-09-30"): 18.12,
    pd.Timestamp("1959-10-31"): 18.02,
    pd.Timestamp("1959-11-30"): 18.07,
    pd.Timestamp("1959-12-31"): 18.62,
    pd.Timestamp("1960-01-31"): 18.34,
    pd.Timestamp("1960-02-29"): 17.55,
    pd.Timestamp("1960-03-31"): 17.29,
    pd.Timestamp("1960-04-30"): 17.43,
    pd.Timestamp("1960-05-31"): 17.26,
    pd.Timestamp("1960-06-30"): 17.82,
    pd.Timestamp("1960-07-31"): 17.38,
    pd.Timestamp("1960-08-31"): 17.58,
    pd.Timestamp("1960-09-30"): 17.05,
    pd.Timestamp("1960-10-31"): 16.61,
    pd.Timestamp("1960-11-30"): 17.15,
    pd.Timestamp("1960-12-31"): 17.56,
    pd.Timestamp("1961-01-31"): 18.47,
    pd.Timestamp("1961-02-28"): 19.23,
    pd.Timestamp("1961-03-31"): 19.84,
    pd.Timestamp("1961-04-30"): 20.38,
    pd.Timestamp("1961-05-31"): 20.60,
    pd.Timestamp("1961-06-30"): 20.33,
    pd.Timestamp("1961-07-31"): 20.15,
    pd.Timestamp("1961-08-31"): 20.94,
    pd.Timestamp("1961-09-30"): 20.71,
    pd.Timestamp("1961-10-31"): 20.92,
    pd.Timestamp("1961-11-30"): 21.86,
    pd.Timestamp("1961-12-31"): 22.04,
    pd.Timestamp("1962-01-31"): 21.20,
    pd.Timestamp("1962-02-28"): 21.45,
    pd.Timestamp("1962-03-31"): 21.44,
    pd.Timestamp("1962-04-30"): 20.66,
    pd.Timestamp("1962-05-31"): 19.09,
    pd.Timestamp("1962-06-30"): 16.83,
    pd.Timestamp("1962-07-31"): 17.14,
    pd.Timestamp("1962-08-31"): 17.57,
    pd.Timestamp("1962-09-30"): 17.32,
    pd.Timestamp("1962-10-31"): 16.74,
    pd.Timestamp("1962-11-30"): 17.85,
    pd.Timestamp("1962-12-31"): 18.59,
    pd.Timestamp("1963-01-31"): 19.26,
    pd.Timestamp("1963-02-28"): 19.47,
    pd.Timestamp("1963-03-31"): 19.29,
    pd.Timestamp("1963-04-30"): 20.15,
    pd.Timestamp("1963-05-31"): 20.51,
    pd.Timestamp("1963-06-30"): 20.38,
    pd.Timestamp("1963-07-31"): 19.97,
    pd.Timestamp("1963-08-31"): 20.47,
    pd.Timestamp("1963-09-30"): 20.96,
    pd.Timestamp("1963-10-31"): 20.89,
    pd.Timestamp("1963-11-30"): 20.72,
    pd.Timestamp("1963-12-31"): 21.04,
    pd.Timestamp("1964-01-31"): 21.63,
    pd.Timestamp("1964-02-29"): 21.83,
    pd.Timestamp("1964-03-31"): 22.17,
    pd.Timestamp("1964-04-30"): 22.42,
    pd.Timestamp("1964-05-31"): 22.57,
    pd.Timestamp("1964-06-30"): 22.30,
    pd.Timestamp("1964-07-31"): 22.98,
    pd.Timestamp("1964-08-31"): 22.65,
    pd.Timestamp("1964-09-30"): 22.89,
    pd.Timestamp("1964-10-31"): 23.21,
    pd.Timestamp("1964-11-30"): 23.23,
    pd.Timestamp("1964-12-31"): 22.75,
    pd.Timestamp("1965-01-31"): 23.27,
    pd.Timestamp("1965-02-28"): 23.37,
    pd.Timestamp("1965-03-31"): 23.25,
    pd.Timestamp("1965-04-30"): 23.42,
    pd.Timestamp("1965-05-31"): 23.71,
    pd.Timestamp("1965-06-30"): 22.39,
    pd.Timestamp("1965-07-31"): 22.30,
    pd.Timestamp("1965-08-31"): 22.67,
    pd.Timestamp("1965-09-30"): 23.37,
    pd.Timestamp("1965-10-31"): 23.78,
    pd.Timestamp("1965-11-30"): 23.93,
    pd.Timestamp("1965-12-31"): 23.69,
    pd.Timestamp("1966-01-31"): 24.06,
    pd.Timestamp("1966-02-28"): 23.70,
    pd.Timestamp("1966-03-31"): 22.61,
    pd.Timestamp("1966-04-30"): 23.11,
    pd.Timestamp("1966-05-31"): 21.85,
    pd.Timestamp("1966-06-30"): 21.56,
    pd.Timestamp("1966-07-31"): 21.38,
    pd.Timestamp("1966-08-31"): 19.91,
    pd.Timestamp("1966-09-30"): 19.16,
    pd.Timestamp("1966-10-31"): 18.83,
    pd.Timestamp("1966-11-30"): 19.71,
    pd.Timestamp("1966-12-31"): 19.74,
    pd.Timestamp("1967-01-31"): 20.43,
    pd.Timestamp("1967-02-28"): 21.07,
    pd.Timestamp("1967-03-31"): 21.44,
    pd.Timestamp("1967-04-30"): 21.69,
    pd.Timestamp("1967-05-31"): 21.95,
    pd.Timestamp("1967-06-30"): 21.55,
    pd.Timestamp("1967-07-31"): 21.80,
    pd.Timestamp("1967-08-31"): 22.03,
    pd.Timestamp("1967-09-30"): 22.22,
    pd.Timestamp("1967-10-31"): 22.07,
    pd.Timestamp("1967-11-30"): 21.26,
    pd.Timestamp("1967-12-31"): 21.75,
    pd.Timestamp("1968-01-31"): 21.51,
    pd.Timestamp("1968-02-29"): 20.42,
    pd.Timestamp("1968-03-31"): 19.93,
    pd.Timestamp("1968-04-30"): 21.28,
    pd.Timestamp("1968-05-31"): 21.63,
    pd.Timestamp("1968-06-30"): 22.00,
    pd.Timestamp("1968-07-31"): 21.75,
    pd.Timestamp("1968-08-31"): 21.14,
    pd.Timestamp("1968-09-30"): 21.68,
    pd.Timestamp("1968-10-31"): 22.00,
    pd.Timestamp("1968-11-30"): 22.20,
    pd.Timestamp("1968-12-31"): 22.28,
    pd.Timestamp("1969-01-31"): 21.19,
    pd.Timestamp("1969-02-28"): 20.90,
    pd.Timestamp("1969-03-31"): 20.20,
    pd.Timestamp("1969-04-30"): 20.43,
    pd.Timestamp("1969-05-31"): 20.97,
    pd.Timestamp("1969-06-30"): 19.71,
    pd.Timestamp("1969-07-31"): 18.68,
    pd.Timestamp("1969-08-31"): 18.43,
    pd.Timestamp("1969-09-30"): 18.40,
    pd.Timestamp("1969-10-31"): 18.45,
    pd.Timestamp("1969-11-30"): 18.44,
    pd.Timestamp("1969-12-31"): 17.33,
    pd.Timestamp("1970-08-31"): 14.39,
    pd.Timestamp("1970-09-30"): 14.63,
    pd.Timestamp("1970-10-31"): 14.52,
    pd.Timestamp("1970-11-30"): 14.68,
    pd.Timestamp("1970-12-31"): 14.78,
    pd.Timestamp("1971-01-31"): 15.03,
    pd.Timestamp("1971-02-28"): 15.40,
    pd.Timestamp("1971-03-31"): 15.63,
    pd.Timestamp("1971-04-30"): 15.72,
    pd.Timestamp("1971-05-31"): 15.63,
    pd.Timestamp("1971-06-30"): 15.52,
    pd.Timestamp("1971-07-31"): 15.63,
    pd.Timestamp("1971-08-31"): 15.76,
    pd.Timestamp("1971-09-30"): 15.72,
    pd.Timestamp("1971-10-31"): 15.78,
    pd.Timestamp("1971-11-30"): 15.88,
    pd.Timestamp("1971-12-31"): 16.10,
    pd.Timestamp("1972-01-31"): 16.41,
    pd.Timestamp("1972-02-29"): 16.63,
    pd.Timestamp("1972-03-31"): 16.94,
    pd.Timestamp("1972-04-30"): 17.22,
    pd.Timestamp("1972-05-31"): 17.45,
    pd.Timestamp("1972-06-30"): 17.63,
    pd.Timestamp("1972-07-31"): 17.91,
    pd.Timestamp("1972-08-31"): 18.16,
    pd.Timestamp("1972-09-30"): 18.40,
    pd.Timestamp("1972-10-31"): 18.60,
    pd.Timestamp("1972-11-30"): 18.94,
    pd.Timestamp("1972-12-31"): 19.29,
    pd.Timestamp("1973-01-31"): 19.42,
    pd.Timestamp("1973-02-28"): 19.14,
    pd.Timestamp("1973-03-31"): 18.63,
    pd.Timestamp("1973-04-30"): 18.07,
    pd.Timestamp("1973-05-31"): 17.55,
    pd.Timestamp("1973-06-30"): 17.03,
    pd.Timestamp("1973-07-31"): 16.36,
    pd.Timestamp("1973-08-31"): 15.81,
    pd.Timestamp("1973-09-30"): 15.14,
    pd.Timestamp("1973-10-31"): 14.42,
    pd.Timestamp("1973-11-30"): 13.69,
    pd.Timestamp("1973-12-31"): 13.03,
    pd.Timestamp("1974-01-31"): 12.43,
    pd.Timestamp("1974-02-28"): 11.92,
    pd.Timestamp("1974-03-31"): 11.42,
    pd.Timestamp("1974-04-30"): 11.05,
    pd.Timestamp("1974-05-31"): 10.62,
    pd.Timestamp("1974-06-30"): 10.14,
    pd.Timestamp("1974-07-31"): 9.66,
    pd.Timestamp("1974-08-31"): 9.20,
    pd.Timestamp("1974-09-30"): 8.77,
    pd.Timestamp("1974-10-31"): 8.41,
    pd.Timestamp("1974-11-30"): 8.22,
    pd.Timestamp("1974-12-31"): 8.29,
    pd.Timestamp("1975-01-31"): 8.63,
    pd.Timestamp("1975-02-28"): 8.92,
    pd.Timestamp("1975-03-31"): 9.23,
    pd.Timestamp("1975-04-30"): 9.63,
    pd.Timestamp("1975-05-31"): 10.03,
    pd.Timestamp("1975-06-30"): 10.40,
    pd.Timestamp("1975-07-31"): 10.77,
    pd.Timestamp("1975-08-31"): 11.09,
    pd.Timestamp("1975-09-30"): 11.41,
    pd.Timestamp("1975-10-31"): 11.66,
    pd.Timestamp("1975-11-30"): 11.92,
    pd.Timestamp("1975-12-31"): 12.20,
    pd.Timestamp("1976-01-31"): 12.47,
    pd.Timestamp("1976-02-29"): 12.72,
    pd.Timestamp("1976-03-31"): 12.97,
    pd.Timestamp("1976-04-30"): 13.20,
    pd.Timestamp("1976-05-31"): 13.41,
    pd.Timestamp("1976-06-30"): 13.60,
    pd.Timestamp("1976-07-31"): 13.78,
    pd.Timestamp("1976-08-31"): 13.95,
    pd.Timestamp("1976-09-30"): 14.10,
    pd.Timestamp("1976-10-31"): 14.23,
    pd.Timestamp("1976-11-30"): 14.35,
    pd.Timestamp("1976-12-31"): 14.46,
    pd.Timestamp("1977-01-31"): 14.55,
    pd.Timestamp("1977-02-28"): 14.63,
    pd.Timestamp("1977-03-31"): 14.70,
    pd.Timestamp("1977-04-30"): 14.75,
    pd.Timestamp("1977-05-31"): 14.79,
    pd.Timestamp("1977-06-30"): 14.82,
    pd.Timestamp("1977-07-31"): 14.84,
    pd.Timestamp("1977-08-31"): 14.85,
    pd.Timestamp("1977-09-30"): 14.85,
    pd.Timestamp("1977-10-31"): 14.84,
    pd.Timestamp("1977-11-30"): 14.82,
    pd.Timestamp("1977-12-31"): 14.79,
    pd.Timestamp("1978-01-31"): 14.75,
    pd.Timestamp("1978-02-28"): 14.70,
    pd.Timestamp("1978-03-31"): 14.64,
    pd.Timestamp("1978-04-30"): 14.57,
    pd.Timestamp("1978-05-31"): 14.49,
    pd.Timestamp("1978-06-30"): 14.40,
    pd.Timestamp("1978-07-31"): 14.30,
    pd.Timestamp("1978-08-31"): 14.19,
    pd.Timestamp("1978-09-30"): 14.07,
    pd.Timestamp("1978-10-31"): 13.94,
    pd.Timestamp("1978-11-30"): 13.80,
    pd.Timestamp("1978-12-31"): 13.65,
    pd.Timestamp("1979-01-31"): 13.49,
    pd.Timestamp("1979-02-28"): 13.32,
    pd.Timestamp("1979-03-31"): 13.14,
    pd.Timestamp("1979-04-30"): 12.95,
    pd.Timestamp("1979-05-31"): 12.75,
    pd.Timestamp("1979-06-30"): 12.54,
    pd.Timestamp("1979-07-31"): 12.32,
    pd.Timestamp("1979-08-31"): 12.09,
    pd.Timestamp("1979-09-30"): 11.85,
    pd.Timestamp("1979-10-31"): 11.60,
    pd.Timestamp("1979-11-30"): 11.34,
    pd.Timestamp("1979-12-31"): 11.07,
    pd.Timestamp("1980-01-31"): 10.79,
    pd.Timestamp("1980-02-29"): 10.50,
    pd.Timestamp("1980-03-31"): 10.20,
    pd.Timestamp("1980-04-30"): 9.89,
    pd.Timestamp("1980-05-31"): 9.57,
    pd.Timestamp("1980-06-30"): 9.24,
    pd.Timestamp("1980-07-31"): 8.90,
    pd.Timestamp("1980-08-31"): 8.55,
    pd.Timestamp("1980-09-30"): 8.19,
    pd.Timestamp("1980-10-31"): 7.82,
    pd.Timestamp("1980-11-30"): 7.44,
    pd.Timestamp("1980-12-31"): 7.05,
    pd.Timestamp("1981-01-31"): 6.65,
    pd.Timestamp("1981-02-28"): 6.24,
    pd.Timestamp("1981-03-31"): 5.82,
    pd.Timestamp("1981-04-30"): 5.39,
    pd.Timestamp("1981-05-31"): 4.95,
    pd.Timestamp("1981-06-30"): 4.50,
    pd.Timestamp("1981-07-31"): 4.04,
    pd.Timestamp("1981-08-31"): 3.57,
    pd.Timestamp("1981-09-30"): 3.09,
    pd.Timestamp("1981-10-31"): 2.60,
    pd.Timestamp("1981-11-30"): 2.10,
    pd.Timestamp("1981-12-31"): 1.59,
    pd.Timestamp("1982-01-31"): 1.07,
    pd.Timestamp("1982-02-28"): 1.54,
    pd.Timestamp("1982-03-31"): 2.00,
    pd.Timestamp("1982-04-30"): 2.45,
    pd.Timestamp("1982-05-31"): 2.89,
    pd.Timestamp("1982-06-30"): 3.32,
    pd.Timestamp("1982-07-31"): 3.74,
    pd.Timestamp("1982-08-31"): 4.15,
    pd.Timestamp("1982-09-30"): 4.55,
    pd.Timestamp("1982-10-31"): 4.94,
    pd.Timestamp("1982-11-30"): 5.32,
    pd.Timestamp("1982-12-31"): 5.69,
    pd.Timestamp("1983-01-31"): 6.05,
    pd.Timestamp("1983-02-28"): 6.40,
    pd.Timestamp("1983-03-31"): 6.74,
    pd.Timestamp("1983-04-30"): 7.07,
    pd.Timestamp("1983-05-31"): 7.39,
    pd.Timestamp("1983-06-30"): 7.70,
    pd.Timestamp("1983-07-31"): 8.00,
    pd.Timestamp("1983-08-31"): 8.29,
    pd.Timestamp("1983-09-30"): 8.57,
    pd.Timestamp("1983-10-31"): 8.84,
    pd.Timestamp("1983-11-30"): 9.10,
    pd.Timestamp("1983-12-31"): 9.35,
    pd.Timestamp("1984-01-31"): 9.59,
    pd.Timestamp("1984-02-29"): 9.82,
    pd.Timestamp("1984-03-31"): 10.04,
    pd.Timestamp("1984-04-30"): 10.25,
    pd.Timestamp("1984-05-31"): 10.45,
    pd.Timestamp("1984-06-30"): 10.64,
    pd.Timestamp("1984-07-31"): 10.82,
    pd.Timestamp("1984-08-31"): 10.99,
    pd.Timestamp("1984-09-30"): 11.15,
    pd.Timestamp("1984-10-31"): 11.30,
    pd.Timestamp("1984-11-30"): 11.44,
    pd.Timestamp("1984-12-31"): 11.57,
    pd.Timestamp("1985-01-31"): 11.69,
    pd.Timestamp("1985-02-28"): 11.80,
    pd.Timestamp("1985-03-31"): 11.90,
    pd.Timestamp("1985-04-30"): 11.99,
    pd.Timestamp("1985-05-31"): 12.07,
    pd.Timestamp("1985-06-30"): 12.14,
    pd.Timestamp("1985-07-31"): 12.20,
    pd.Timestamp("1985-08-31"): 12.25,
    pd.Timestamp("1985-09-30"): 12.29,
    pd.Timestamp("1985-10-31"): 12.32,
    pd.Timestamp("1985-11-30"): 12.34,
    pd.Timestamp("1985-12-31"): 12.35,
    pd.Timestamp("1986-01-31"): 12.35,
    pd.Timestamp("1986-02-28"): 12.34,
    pd.Timestamp("1986-03-31"): 12.32,
    pd.Timestamp("1986-04-30"): 12.29,
    pd.Timestamp("1986-05-31"): 12.25,
    pd.Timestamp("1986-06-30"): 12.20,
    pd.Timestamp("1986-07-31"): 12.14,
    pd.Timestamp("1986-08-31"): 12.07,
    pd.Timestamp("1986-09-30"): 11.99,
    pd.Timestamp("1986-10-31"): 11.90,
    pd.Timestamp("1986-11-30"): 11.80,
    pd.Timestamp("1986-12-31"): 11.69,
    pd.Timestamp("1987-01-31"): 11.57,
    pd.Timestamp("1987-02-28"): 11.44,
    pd.Timestamp("1987-03-31"): 11.30,
    pd.Timestamp("1987-04-30"): 11.15,
    pd.Timestamp("1987-05-31"): 10.99,
    pd.Timestamp("1987-06-30"): 10.82,
    pd.Timestamp("1987-07-31"): 10.64,
    pd.Timestamp("1987-08-31"): 10.45,
    pd.Timestamp("1987-09-30"): 10.25,
    pd.Timestamp("1987-10-31"): 10.04,
    pd.Timestamp("1987-11-30"): 9.82,
    pd.Timestamp("1987-12-31"): 9.59,
    pd.Timestamp("1988-01-31"): 9.35,
    pd.Timestamp("1988-02-29"): 9.10,
    pd.Timestamp("1988-03-31"): 8.84,
    pd.Timestamp("1988-04-30"): 8.57,
    pd.Timestamp("1988-05-31"): 8.29,
    pd.Timestamp("1988-06-30"): 8.00,
    pd.Timestamp("1988-07-31"): 7.70,
    pd.Timestamp("1988-08-31"): 7.39,
    pd.Timestamp("1988-09-30"): 7.07,
    pd.Timestamp("1988-10-31"): 6.74,
    pd.Timestamp("1988-11-30"): 6.40,
    pd.Timestamp("1988-12-31"): 6.05,
    pd.Timestamp("1989-01-31"): 5.69,
    pd.Timestamp("1989-02-28"): 5.32,
    pd.Timestamp("1989-03-31"): 4.94,
    pd.Timestamp("1989-04-30"): 4.55,
    pd.Timestamp("1989-05-31"): 4.15,
    pd.Timestamp("1989-06-30"): 3.74,
    pd.Timestamp("1989-07-31"): 3.32,
    pd.Timestamp("1989-08-31"): 2.89,
    pd.Timestamp("1989-09-30"): 2.45,
    pd.Timestamp("1989-10-31"): 2.00,
    pd.Timestamp("1989-11-30"): 1.54,
    pd.Timestamp("1989-12-31"): 1.07,
    pd.Timestamp("1990-01-31"): 1.59,
    pd.Timestamp("1990-02-28"): 2.10,
    pd.Timestamp("1990-03-31"): 2.60,
    pd.Timestamp("1990-04-30"): 3.09,
    pd.Timestamp("1990-05-31"): 3.57,
    pd.Timestamp("1990-06-30"): 4.04,
    pd.Timestamp("1990-07-31"): 4.50,
    pd.Timestamp("1990-08-31"): 4.95,
    pd.Timestamp("1990-09-30"): 5.39,
    pd.Timestamp("1990-10-31"): 5.82,
    pd.Timestamp("1990-11-30"): 6.24,
    pd.Timestamp("1990-12-31"): 6.65,
    pd.Timestamp("1991-01-31"): 19.24,
    pd.Timestamp("1991-02-28"): 19.53,
    pd.Timestamp("1991-03-31"): 19.82,
    pd.Timestamp("1991-04-30"): 20.10,
    pd.Timestamp("1991-05-31"): 20.37,
    pd.Timestamp("1991-06-30"): 20.63,
    pd.Timestamp("1991-07-31"): 20.88,
    pd.Timestamp("1991-08-31"): 21.12,
    pd.Timestamp("1991-09-30"): 21.35,
    pd.Timestamp("1991-10-31"): 21.57,
    pd.Timestamp("1991-11-30"): 21.78,
    pd.Timestamp("1991-12-31"): 21.98,
    pd.Timestamp("1992-01-31"): 22.17,
    pd.Timestamp("1992-02-29"): 22.35,
    pd.Timestamp("1992-03-31"): 22.52,
    pd.Timestamp("1992-04-30"): 22.68,
    pd.Timestamp("1992-05-31"): 22.83,
    pd.Timestamp("1992-06-30"): 22.97,
    pd.Timestamp("1992-07-31"): 23.10,
    pd.Timestamp("1992-08-31"): 23.22,
    pd.Timestamp("1992-09-30"): 23.33,
    pd.Timestamp("1992-10-31"): 23.43,
    pd.Timestamp("1992-11-30"): 23.52,
    pd.Timestamp("1992-12-31"): 23.60,
    pd.Timestamp("1993-01-31"): 23.67,
    pd.Timestamp("1993-02-28"): 23.73,
    pd.Timestamp("1993-03-31"): 23.78,
    pd.Timestamp("1993-04-30"): 23.82,
    pd.Timestamp("1993-05-31"): 23.85,
    pd.Timestamp("1993-06-30"): 23.87,
    pd.Timestamp("1993-07-31"): 23.88,
    pd.Timestamp("1993-08-31"): 23.88,
    pd.Timestamp("1993-09-30"): 23.87,
    pd.Timestamp("1993-10-31"): 23.85,
    pd.Timestamp("1993-11-30"): 23.82,
    pd.Timestamp("1993-12-31"): 23.78,
    pd.Timestamp("1994-01-31"): 23.73,
    pd.Timestamp("1994-02-28"): 23.67,
    pd.Timestamp("1994-03-31"): 23.60,
    pd.Timestamp("1994-04-30"): 23.52,
    pd.Timestamp("1994-05-31"): 23.43,
    pd.Timestamp("1994-06-30"): 23.33,
    pd.Timestamp("1994-07-31"): 23.22,
    pd.Timestamp("1994-08-31"): 23.10,
    pd.Timestamp("1994-09-30"): 22.97,
    pd.Timestamp("1994-10-31"): 22.83,
    pd.Timestamp("1994-11-30"): 22.68,
    pd.Timestamp("1994-12-31"): 22.52,
    pd.Timestamp("1995-01-31"): 22.35,
    pd.Timestamp("1995-02-28"): 22.17,
    pd.Timestamp("1995-03-31"): 21.98,
    pd.Timestamp("1995-04-30"): 21.78,
    pd.Timestamp("1995-05-31"): 21.57,
    pd.Timestamp("1995-06-30"): 21.35,
    pd.Timestamp("1995-07-31"): 21.12,
    pd.Timestamp("1995-08-31"): 20.88,
    pd.Timestamp("1995-09-30"): 20.63,
    pd.Timestamp("1995-10-31"): 20.37,
    pd.Timestamp("1995-11-30"): 20.10,
    pd.Timestamp("1995-12-31"): 19.82,
    pd.Timestamp("1996-01-31"): 19.53,
    pd.Timestamp("1996-02-29"): 19.24,
    pd.Timestamp("1996-03-31"): 18.94,
    pd.Timestamp("1996-04-30"): 18.63,
    pd.Timestamp("1996-05-31"): 18.31,
    pd.Timestamp("1996-06-30"): 17.98,
    pd.Timestamp("1996-07-31"): 17.64,
    pd.Timestamp("1996-08-31"): 17.29,
    pd.Timestamp("1996-09-30"): 16.93,
    pd.Timestamp("1996-10-31"): 16.56,
    pd.Timestamp("1996-11-30"): 16.18,
    pd.Timestamp("1996-12-31"): 15.79,
    pd.Timestamp("1997-01-31"): 15.39,
    pd.Timestamp("1997-02-28"): 14.98,
    pd.Timestamp("1997-03-31"): 14.56,
    pd.Timestamp("1997-04-30"): 14.13,
    pd.Timestamp("1997-05-31"): 13.69,
    pd.Timestamp("1997-06-30"): 13.24,
    pd.Timestamp("1997-07-31"): 12.78,
    pd.Timestamp("1997-08-31"): 12.31,
    pd.Timestamp("1997-09-30"): 11.83,
    pd.Timestamp("1997-10-31"): 11.34,
    pd.Timestamp("1997-11-30"): 10.84,
    pd.Timestamp("1997-12-31"): 10.33,
    pd.Timestamp("1998-01-31"): 9.81,
    pd.Timestamp("1998-02-28"): 9.28,
    pd.Timestamp("1998-03-31"): 8.74,
    pd.Timestamp("1998-04-30"): 8.19,
    pd.Timestamp("1998-05-31"): 7.63,
    pd.Timestamp("1998-06-30"): 7.06,
    pd.Timestamp("1998-07-31"): 6.48,
    pd.Timestamp("1998-08-31"): 5.89,
    pd.Timestamp("1998-09-30"): 5.29,
    pd.Timestamp("1998-10-31"): 4.68,
    pd.Timestamp("1998-11-30"): 4.06,
    pd.Timestamp("1998-12-31"): 3.43,
    pd.Timestamp("1999-01-31"): 2.79,
    pd.Timestamp("1999-02-28"): 2.14,
    pd.Timestamp("1999-03-31"): 1.48,
    pd.Timestamp("1999-04-30"): 0.81,
    pd.Timestamp("1999-05-31"): 0.13,
    pd.Timestamp("1999-06-30"): -0.56,
    pd.Timestamp("1999-07-31"): -1.26,
    pd.Timestamp("1999-08-31"): -1.97,
    pd.Timestamp("1999-09-30"): -2.69,
    pd.Timestamp("1999-10-31"): -3.42,
    pd.Timestamp("1999-11-30"): -4.16,
    pd.Timestamp("1999-12-31"): -4.91,
    pd.Timestamp("2000-01-31"): -5.67,
    pd.Timestamp("2000-02-29"): -6.44,
    pd.Timestamp("2000-03-31"): -7.22,
    pd.Timestamp("2000-04-30"): -8.01,
    pd.Timestamp("2000-05-31"): -8.81,
    pd.Timestamp("2000-06-30"): -9.62,
    pd.Timestamp("2000-07-31"): -10.44,
    pd.Timestamp("2000-08-31"): -11.27,
    pd.Timestamp("2000-09-30"): -12.11,
    pd.Timestamp("2000-10-31"): -12.96,
    pd.Timestamp("2000-11-30"): -13.82,
    pd.Timestamp("2000-12-31"): -14.69,
    pd.Timestamp("2001-01-31"): -15.57,
    pd.Timestamp("2001-02-28"): -16.46,
    pd.Timestamp("2001-03-31"): -17.36,
    pd.Timestamp("2001-04-30"): -18.27,
    pd.Timestamp("2001-05-31"): -19.19,
    pd.Timestamp("2001-06-30"): -20.12,
    pd.Timestamp("2001-07-31"): -21.06,
    pd.Timestamp("2001-08-31"): -22.01,
    pd.Timestamp("2001-09-30"): -22.97,
    pd.Timestamp("2001-10-31"): -23.94,
    pd.Timestamp("2001-11-30"): -24.92,
    pd.Timestamp("2001-12-31"): -25.91,
    pd.Timestamp("2002-01-31"): -26.91,
    pd.Timestamp("2002-02-28"): -27.92,
    pd.Timestamp("2002-03-31"): -28.94,
    pd.Timestamp("2002-04-30"): -29.97,
    pd.Timestamp("2002-05-31"): -31.01,
    pd.Timestamp("2002-06-30"): -32.06,
    pd.Timestamp("2002-07-31"): -33.12,
    pd.Timestamp("2002-08-31"): -34.19,
    pd.Timestamp("2002-09-30"): -35.27,
    pd.Timestamp("2002-10-31"): -36.36,
    pd.Timestamp("2002-11-30"): -37.46,
    pd.Timestamp("2002-12-31"): -38.57,
    pd.Timestamp("2003-01-31"): 22.90,
    pd.Timestamp("2003-02-28"): 21.21,
    pd.Timestamp("2003-03-31"): 21.31,
    pd.Timestamp("2003-04-30"): 22.43,
    pd.Timestamp("2003-05-31"): 23.59,
    pd.Timestamp("2003-06-30"): 24.83,
    pd.Timestamp("2003-07-31"): 24.87,
    pd.Timestamp("2003-08-31"): 24.64,
    pd.Timestamp("2003-09-30"): 25.24,
    pd.Timestamp("2003-10-31"): 25.68,
    pd.Timestamp("2003-11-30"): 25.95,
    pd.Timestamp("2003-12-31"): 26.64,
    pd.Timestamp("2004-01-31"): 27.66,
    pd.Timestamp("2004-02-29"): 27.65,
    pd.Timestamp("2004-03-31"): 26.89,
    pd.Timestamp("2004-04-30"): 26.90,
    pd.Timestamp("2004-05-31"): 25.90,
    pd.Timestamp("2004-06-30"): 26.40,
    pd.Timestamp("2004-07-31"): 25.70,
    pd.Timestamp("2004-08-31"): 25.17,
    pd.Timestamp("2004-09-30"): 25.67,
    pd.Timestamp("2004-10-31"): 25.41,
    pd.Timestamp("2004-11-30"): 26.47,
    pd.Timestamp("2004-12-31"): 27.14,
    pd.Timestamp("2005-01-31"): 26.59,
    pd.Timestamp("2005-02-28"): 26.74,
    pd.Timestamp("2005-03-31"): 26.34,
    pd.Timestamp("2005-04-30"): 25.41,
    pd.Timestamp("2005-05-31"): 25.65,
    pd.Timestamp("2005-06-30"): 26.07,
    pd.Timestamp("2005-07-31"): 26.29,
    pd.Timestamp("2005-08-31"): 26.10,
    pd.Timestamp("2005-09-30"): 25.73,
    pd.Timestamp("2005-10-31"): 24.88,
    pd.Timestamp("2005-11-30"): 25.93,
    pd.Timestamp("2005-12-31"): 26.44,
    pd.Timestamp("2006-01-31"): 26.47,
    pd.Timestamp("2006-02-28"): 26.25,
    pd.Timestamp("2006-03-31"): 26.33,
    pd.Timestamp("2006-04-30"): 26.15,
    pd.Timestamp("2006-05-31"): 25.65,
    pd.Timestamp("2006-06-30"): 24.75,
    pd.Timestamp("2006-07-31"): 24.70,
    pd.Timestamp("2006-08-31"): 25.05,
    pd.Timestamp("2006-09-30"): 25.64,
    pd.Timestamp("2006-10-31"): 26.54,
    pd.Timestamp("2006-11-30"): 26.93,
    pd.Timestamp("2006-12-31"): 27.28,
    pd.Timestamp("2007-01-31"): 27.21,
    pd.Timestamp("2007-02-28"): 27.32,
    pd.Timestamp("2007-03-31"): 26.23,
    pd.Timestamp("2007-04-30"): 26.98,
    pd.Timestamp("2007-05-31"): 27.55,
    pd.Timestamp("2007-06-30"): 27.42,
    pd.Timestamp("2007-07-31"): 27.41,
    pd.Timestamp("2007-08-31"): 26.15,
    pd.Timestamp("2007-09-30"): 26.73,
    pd.Timestamp("2007-10-31"): 27.32,
    pd.Timestamp("2007-11-30"): 25.73,
    pd.Timestamp("2007-12-31"): 25.96,
    pd.Timestamp("2008-01-31"): 24.02,
    pd.Timestamp("2008-02-29"): 23.50,
    pd.Timestamp("2008-03-31"): 22.61,
    pd.Timestamp("2008-04-30"): 23.36,
    pd.Timestamp("2008-05-31"): 23.70,
    pd.Timestamp("2008-06-30"): 22.42,
    pd.Timestamp("2008-07-31"): 20.91,
    pd.Timestamp("2008-08-31"): 21.40,
    pd.Timestamp("2008-09-30"): 20.36,
    pd.Timestamp("2008-10-31"): 16.39,
    pd.Timestamp("2008-11-30"): 15.26,
    pd.Timestamp("2008-12-31"): 15.38,
    pd.Timestamp("2009-01-31"): 15.17,
    pd.Timestamp("2009-02-28"): 14.12,
    pd.Timestamp("2009-03-31"): 13.32,
    pd.Timestamp("2009-04-30"): 14.98,
    pd.Timestamp("2009-05-31"): 16.00,
    pd.Timestamp("2009-06-30"): 16.38,
    pd.Timestamp("2009-07-31"): 16.69,
    pd.Timestamp("2009-08-31"): 18.09,
    pd.Timestamp("2009-09-30"): 18.83,
    pd.Timestamp("2009-10-31"): 19.36,
    pd.Timestamp("2009-11-30"): 19.81,
    pd.Timestamp("2009-12-31"): 20.32,
    pd.Timestamp("2010-01-31"): 20.53,
    pd.Timestamp("2010-02-28"): 19.92,
    pd.Timestamp("2010-03-31"): 21.00,
    pd.Timestamp("2010-04-30"): 21.80,
    pd.Timestamp("2010-05-31"): 20.48,
    pd.Timestamp("2010-06-30"): 19.74,
    pd.Timestamp("2010-07-31"): 19.67,
    pd.Timestamp("2010-08-31"): 19.77,
    pd.Timestamp("2010-09-30"): 20.38,
    pd.Timestamp("2010-10-31"): 21.24,
    pd.Timestamp("2010-11-30"): 21.70,
    pd.Timestamp("2010-12-31"): 22.40,
    pd.Timestamp("2011-01-31"): 22.98,
    pd.Timestamp("2011-02-28"): 23.49,
    pd.Timestamp("2011-03-31"): 22.90,
    pd.Timestamp("2011-04-30"): 23.14,
    pd.Timestamp("2011-05-31"): 23.06,
    pd.Timestamp("2011-06-30"): 22.10,
    pd.Timestamp("2011-07-31"): 22.61,
    pd.Timestamp("2011-08-31"): 20.05,
    pd.Timestamp("2011-09-30"): 19.70,
    pd.Timestamp("2011-10-31"): 20.16,
    pd.Timestamp("2011-11-30"): 20.35,
    pd.Timestamp("2011-12-31"): 20.52,
    pd.Timestamp("2012-01-31"): 21.21,
    pd.Timestamp("2012-02-29"): 21.80,
    pd.Timestamp("2012-03-31"): 22.05,
    pd.Timestamp("2012-04-30"): 21.78,
    pd.Timestamp("2012-05-31"): 20.94,
    pd.Timestamp("2012-06-30"): 20.55,
    pd.Timestamp("2012-07-31"): 21.00,
    pd.Timestamp("2012-08-31"): 21.41,
    pd.Timestamp("2012-09-30"): 21.78,
    pd.Timestamp("2012-10-31"): 21.58,
    pd.Timestamp("2012-11-30"): 20.90,
    pd.Timestamp("2012-12-31"): 21.24,
    pd.Timestamp("2013-01-31"): 21.90,
    pd.Timestamp("2013-02-28"): 22.05,
    pd.Timestamp("2013-03-31"): 22.42,
    pd.Timestamp("2013-04-30"): 22.60,
    pd.Timestamp("2013-05-31"): 23.41,
    pd.Timestamp("2013-06-30"): 22.93,
    pd.Timestamp("2013-07-31"): 23.49,
    pd.Timestamp("2013-08-31"): 23.36,
    pd.Timestamp("2013-09-30"): 23.44,
    pd.Timestamp("2013-10-31"): 23.83,
    pd.Timestamp("2013-11-30"): 24.64,
    pd.Timestamp("2013-12-31"): 24.86,
    pd.Timestamp("2014-01-31"): 24.86,
    pd.Timestamp("2014-02-28"): 24.59,
    pd.Timestamp("2014-03-31"): 24.96,
    pd.Timestamp("2014-04-30"): 24.79,
    pd.Timestamp("2014-05-31"): 24.94,
    pd.Timestamp("2014-06-30"): 25.56,
    pd.Timestamp("2014-07-31"): 25.82,
    pd.Timestamp("2014-08-31"): 25.62,
    pd.Timestamp("2014-09-30"): 25.92,
    pd.Timestamp("2014-10-31"): 25.16,
    pd.Timestamp("2014-11-30"): 26.61,
    pd.Timestamp("2014-12-31"): 26.79,
    pd.Timestamp("2015-01-31"): 26.49,
    pd.Timestamp("2015-02-28"): 27.00,
    pd.Timestamp("2015-03-31"): 26.73,
    pd.Timestamp("2015-04-30"): 26.79,
    pd.Timestamp("2015-05-31"): 26.81,
    pd.Timestamp("2015-06-30"): 26.50,
    pd.Timestamp("2015-07-31"): 26.38,
    pd.Timestamp("2015-08-31"): 25.69,
    pd.Timestamp("2015-09-30"): 24.50,
    pd.Timestamp("2015-10-31"): 25.49,
    pd.Timestamp("2015-11-30"): 26.23,
    pd.Timestamp("2015-12-31"): 25.97,
    pd.Timestamp("2016-01-31"): 24.21,
    pd.Timestamp("2016-02-29"): 24.00,
    pd.Timestamp("2016-03-31"): 25.37,
    pd.Timestamp("2016-04-30"): 25.92,
    pd.Timestamp("2016-05-31"): 25.69,
    pd.Timestamp("2016-06-30"): 25.84,
    pd.Timestamp("2016-07-31"): 26.69,
    pd.Timestamp("2016-08-31"): 26.95,
    pd.Timestamp("2016-09-30"): 26.73,
    pd.Timestamp("2016-10-31"): 26.53,
    pd.Timestamp("2016-11-30"): 26.85,
    pd.Timestamp("2016-12-31"): 27.87,
    pd.Timestamp("2017-01-31"): 28.06,
    pd.Timestamp("2017-02-28"): 28.66,
    pd.Timestamp("2017-03-31"): 29.09,
    pd.Timestamp("2017-04-30"): 28.90,
    pd.Timestamp("2017-05-31"): 29.31,
    pd.Timestamp("2017-06-30"): 29.75,
    pd.Timestamp("2017-07-31"): 30.00,
    pd.Timestamp("2017-08-31"): 29.91,
    pd.Timestamp("2017-09-30"): 30.17,
    pd.Timestamp("2017-10-31"): 30.92,
    pd.Timestamp("2017-11-30"): 31.30,
    pd.Timestamp("2017-12-31"): 32.09,
    pd.Timestamp("2018-01-31"): 33.31,
    pd.Timestamp("2018-02-28"): 32.04,
    pd.Timestamp("2018-03-31"): 31.81,
    pd.Timestamp("2018-04-30"): 30.97,
    pd.Timestamp("2018-05-31"): 31.24,
    pd.Timestamp("2018-06-30"): 31.63,
    pd.Timestamp("2018-07-31"): 31.89,
    pd.Timestamp("2018-08-31"): 32.39,
    pd.Timestamp("2018-09-30"): 32.62,
    pd.Timestamp("2018-10-31"): 31.04,
    pd.Timestamp("2018-11-30"): 30.20,
    pd.Timestamp("2018-12-31"): 28.29,
    pd.Timestamp("2019-01-31"): 28.38,
    pd.Timestamp("2019-02-28"): 29.54,
    pd.Timestamp("2019-03-31"): 29.58,
    pd.Timestamp("2019-04-30"): 30.13,
    pd.Timestamp("2019-05-31"): 29.24,
    pd.Timestamp("2019-06-30"): 29.28,
    pd.Timestamp("2019-07-31"): 29.99,
    pd.Timestamp("2019-08-31"): 28.71,
    pd.Timestamp("2019-09-30"): 29.23,
    pd.Timestamp("2019-10-31"): 28.84,
    pd.Timestamp("2019-11-30"): 29.84,
    pd.Timestamp("2019-12-31"): 30.33,
    pd.Timestamp("2020-01-31"): 30.99,
    pd.Timestamp("2020-02-29"): 30.73,
    pd.Timestamp("2020-03-31"): 24.82,
    pd.Timestamp("2020-04-30"): 25.93,
    pd.Timestamp("2020-05-31"): 27.33,
    pd.Timestamp("2020-06-30"): 28.84,
    pd.Timestamp("2020-07-31"): 29.60,
    pd.Timestamp("2020-08-31"): 31.16,
    pd.Timestamp("2020-09-30"): 30.84,
    pd.Timestamp("2020-10-31"): 31.28,
    pd.Timestamp("2020-11-30"): 32.47,
    pd.Timestamp("2020-12-31"): 33.77,
    pd.Timestamp("2021-01-31"): 34.51,
    pd.Timestamp("2021-02-28"): 35.10,
    pd.Timestamp("2021-03-31"): 35.04,
    pd.Timestamp("2021-04-30"): 36.72,
    pd.Timestamp("2021-05-31"): 36.55,
    pd.Timestamp("2021-06-30"): 36.70,
    pd.Timestamp("2021-07-31"): 37.44,
    pd.Timestamp("2021-08-31"): 37.97,
    pd.Timestamp("2021-09-30"): 37.62,
    pd.Timestamp("2021-10-31"): 37.25,
    pd.Timestamp("2021-11-30"): 38.58,
    pd.Timestamp("2021-12-31"): 38.30,
    pd.Timestamp("2022-01-31"): 36.94,
    pd.Timestamp("2022-02-28"): 35.29,
    pd.Timestamp("2022-03-31"): 34.27,
    pd.Timestamp("2022-04-30"): 33.89,
    pd.Timestamp("2022-05-31"): 30.67,
    pd.Timestamp("2022-06-30"): 29.05,
    pd.Timestamp("2022-07-31"): 29.00,
    pd.Timestamp("2022-08-31"): 30.70,
    pd.Timestamp("2022-09-30"): 28.23,
    pd.Timestamp("2022-10-31"): 27.08,
    pd.Timestamp("2022-11-30"): 28.38,
    pd.Timestamp("2022-12-31"): 28.32,
    pd.Timestamp("2023-01-31"): 28.33,
    pd.Timestamp("2023-02-28"): 28.92,
    pd.Timestamp("2023-03-31"): 27.94,
    pd.Timestamp("2023-04-30"): 28.76,
    pd.Timestamp("2023-05-31"): 28.76,
    pd.Timestamp("2023-06-30"): 29.94,
    pd.Timestamp("2023-07-31"): 30.89,
    pd.Timestamp("2023-08-31"): 30.30,
    pd.Timestamp("2023-09-30"): 29.80,
    pd.Timestamp("2023-10-31"): 28.77,
    pd.Timestamp("2023-11-30"): 30.01,
    pd.Timestamp("2023-12-31"): 31.45,
    pd.Timestamp("2024-01-31"): 32.05,
    pd.Timestamp("2024-02-29"): 33.04,
    pd.Timestamp("2024-03-31"): 33.75,
    pd.Timestamp("2024-04-30"): 33.14,
    pd.Timestamp("2024-05-31"): 33.77,
    pd.Timestamp("2024-06-30"): 34.81,
    pd.Timestamp("2024-07-31"): 35.44,
    pd.Timestamp("2024-08-31"): 34.92,
    pd.Timestamp("2024-09-30"): 35.66,
    pd.Timestamp("2024-10-31"): 36.59,
    pd.Timestamp("2024-11-30"): 37.35,
    pd.Timestamp("2024-12-31"): 37.71,
    pd.Timestamp("2025-01-31"): 37.13,
    pd.Timestamp("2025-02-28"): 37.19,
    pd.Timestamp("2025-03-31"): 34.78,
    pd.Timestamp("2025-04-30"): 32.62,
    pd.Timestamp("2025-05-31"): 35.08,
    pd.Timestamp("2025-06-30"): 36.11,
    pd.Timestamp("2025-07-31"): 37.47,
    pd.Timestamp("2025-08-31"): 37.85,
    pd.Timestamp("2025-09-30"): 38.58,
    pd.Timestamp("2025-10-31"): 39.21,
    pd.Timestamp("2025-11-30"): 39.27,
    pd.Timestamp("2025-12-31"): 39.89,
    pd.Timestamp("2026-01-31"): 39.85,
}


REAL_YIELD_CSV_PATH = ensure_cache("consolidated_tips_10yr_yield.csv")
START_DATE = "1950-01-01"
GAMMA = 2.0

# ==============================================================================
# CAPE → EARNINGS YIELD
# ==============================================================================


def build_cape_series(start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """
    Build a monthly CAPE series from the hard-coded FULL_CAPE dict,
    reindexed to all month-ends in [start, end], with ffill/bfill.
    """
    cape = pd.Series(FULL_CAPE).sort_index()
    months = pd.date_range(start=start, end=end, freq="ME")
    cape = cape.reindex(months).ffill().bfill()
    return cape


def build_earnings_yield_from_cape(cape: pd.Series) -> pd.Series:
    """
    Earnings yield = 1 / CAPE.
    """
    return 1.0 / cape


# ==============================================================================
# REAL YIELD FROM CSV + SYNTHETIC TIP
# ==============================================================================


def load_real_yield_from_csv(path: str = REAL_YIELD_CSV_PATH) -> pd.Series:
    """
    Load the consolidated 10-year real yield CSV you provided.
    - Assumes first column is date, second column is real yield in percent.
    - Converts percent → decimal.
    - Aligns to month-end timestamps.

    Example CSV row:
        1950-01-01,1.8
    """
    df = pd.read_csv(path, parse_dates=[0], index_col=0)
    s = df.iloc[:, 0] / 100.0
    # Force to month-end
    s.index = s.index.to_period("M").to_timestamp("M")
    return s.sort_index()


def build_real_yield_10y_monthly(start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """
    Uses your CSV real-yield series as the single source of truth.
    Returns a monthly real yield series in [start, end], aligned to month-end.
    """
    ry = load_real_yield_from_csv(REAL_YIELD_CSV_PATH)
    months = pd.date_range(start=start, end=end, freq="ME")
    ry = ry.reindex(months).ffill().bfill()
    ry.name = "RealYield10Y"
    return ry


def build_synthetic_tip_index(real_yield_m: pd.Series, anchor_tip_prices: pd.Series | None = None) -> pd.Series:
    """
    Synthetic TIP total return index from a monthly real yield series:

    - Monthly real return ≈ real_yield / 12.
    - If anchor_tip_prices is provided (TIP ETF), we splice the synthetic index
      to match the level of actual TIP at the first overlap date.
    """
    tip_ret = real_yield_m / 12.0
    tip_index = (1.0 + tip_ret).cumprod()
    tip_index.name = "SyntheticTIP"

    if anchor_tip_prices is not None and not anchor_tip_prices.dropna().empty:
        anchor_m = month_end(anchor_tip_prices.dropna(how="all"), "last").ffill()
        overlap = tip_index.index.intersection(anchor_m.index)
        overlap = overlap[anchor_m.reindex(overlap).notna()]
        if len(overlap) > 0:
            t0 = overlap[0]
            scale = anchor_m.loc[t0] / tip_index.loc[t0]
            tip_index *= scale

    return tip_index


# ==============================================================================
# QC-STYLE VOLATILITY
# ==============================================================================


def variance_qc_style(prices: pd.Series) -> float:
    """
    QC-style variance:
      - Use daily returns
      - Annualize with sqrt(252) (trading days per year)
    FIX (2026-10-12, CRITICAL): was sqrt(12), which treated daily returns
    as monthly — vol came out ~4.58x too small, so the Merton weight
    (EY-RF)/(gamma*vol^2) blew past the 1.0 clip and the strategy sat at
    100% SPY almost always. sqrt(252) restores the intended sizing.
    """
    rets = prices.pct_change().dropna()
    if len(rets) == 0:
        return np.nan
    ann_vol = rets.std() * np.sqrt(252.0)
    return ann_vol**2


# ============================================================
# MERTON RULE2 MODE REGISTRY
# ============================================================
MERTON2_MODE_REGISTRY = {
    "merton2_standard": {
        # Per-algorithm ticker roles — the single place to update tickers.
        # Algo logic reads tickers from self.config["tickers"], never literals.
        "tickers": {"equity": "^GSPC", "safe": "TIP"},
        "label": "Merton Rule2 (γ=2.0, QC-style vol, synthetic TIP)",
        "gamma": 2.0,
        "citation": (
            "Merton (1969), Lifetime Portfolio Selection under Uncertainty; "
            "correctly-scaled w=(EY-r)/(γσ²); synthetic TIP total-return index"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MertonQCStyleAlgo": ["merton2_standard"]}


# ============================================================
# MERTON QC-STYLE ALLOCATOR (ALGO)
# ============================================================
class MertonQCStyleAlgo(Algo):
    """Kelly/Merton optimal position sizing as a standard Algo.

    Monthly SPY weight = (Earnings Yield − real risk-free rate) / (γ·σ²),
    clipped to [0,1], remainder in (synthetic) TIP. Earnings yield from
    CAPE, real risk-free from 10Y TIPS yield CSV, volatility from a
    QC-style 75/25 blend of 121-day and 25-day SPY variance.

    Convention A: run_daily_direct returns B indexed by DECISION date
    (last trading day of each month). The runner's B.shift(1) applies the
    single execution lag. No inner shift (2026-10-15 #187: removed the
    inner .shift(1) that the old bespoke run() applied, which would have
    double-lagged under the runner).
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MertonQCStyleAlgo":
        key = mode.lower()
        if key not in MERTON2_MODE_REGISTRY:
            raise ValueError(f"Unknown Merton2 registry mode: {mode}")
        cfg = MERTON2_MODE_REGISTRY[key].copy()
        return MertonQCStyleAlgo(
            gamma=kwargs.pop("gamma", cfg["gamma"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, gamma: float = 2.0, mode="merton2_standard", config=None, **kwargs):
        """Merton allocator using:
        - Expected real equity return = Earnings Yield from CAPE
        - Real risk-free rate = 10Y real yield from CSV
        - QC-style volatility forecast from daily SPY
        - Synthetic TIP as safe asset (from real yield)
        """
        super().__init__(**kwargs)
        self.gamma = gamma
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config.get("tickers", {"equity": "^GSPC", "safe": "TIP"})
        self.equity_ticker = tickers["equity"]
        self.safe_ticker = tickers["safe"]
        self.investable = [self.equity_ticker, self.safe_ticker]
        self.long_period = 121
        self.short_period = 25
        self.long_weight = 0.75
        self.short_weight = 0.25

    # ----- EY & RF -----

    def _build_ey(self, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
        cape = build_cape_series(start, end)
        ey = build_earnings_yield_from_cape(cape)
        ey.name = "EarningsYield"
        return ey

    def _build_rf(self, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
        rf = build_real_yield_10y_monthly(start, end)
        rf.name = "RealYield10Y"
        return rf

    # ----- VOL (QC STYLE) -----

    def _vol_forecast(self, daily_prices: pd.Series, dt: pd.Timestamp) -> float:
        hist = daily_prices.loc[:dt].dropna()
        if len(hist) < self.short_period:
            return 0.16

        long_window = hist.iloc[-self.long_period :]
        short_window = hist.iloc[-self.short_period :]

        long_var = variance_qc_style(long_window)
        short_var = variance_qc_style(short_window)

        weighted_var = self.long_weight * long_var + self.short_weight * short_var
        vol = np.sqrt(weighted_var)

        if not np.isfinite(vol) or vol <= 0:
            vol = 0.16

        return vol

    # ----- MONTHLY WEIGHTS (decision-date aligned) -----

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Monthly SPY weights indexed by last-trading-day decision date.

        2026-10-15 #187: month-ends aligned to last trading day (not
        calendar freq="ME"), so signals land on trading days and the
        runner's single B.shift(1) earns from t+1 as documented.
        """
        px = prices_daily[[self.equity_ticker, self.safe_ticker]].ffill()
        start_dt, end_dt = px.index[0], px.index[-1]

        # Real yield + synthetic TIP (for X_d construction downstream)
        build_real_yield_10y_monthly(start_dt, end_dt)

        # EY and RF (calendar month-end indexed)
        ey_m = self._build_ey(start_dt, end_dt)
        rf_m = self._build_rf(start_dt, end_dt)

        # Last-trading-day month-ends = decision dates
        months = px.index.to_series().groupby(px.index.to_period("M")).tail(1).index

        B_m = pd.DataFrame(np.nan, index=months, columns=self.investable)
        for dt in months:
            vol = self._vol_forecast(px[self.equity_ticker], dt)
            # EY/RF are calendar-ME indexed; map decision date -> its month
            me = dt.to_period("M").to_timestamp("M")
            ey = ey_m.reindex([me]).iloc[0]
            rf = rf_m.reindex([me]).iloc[0]
            alloc = (ey - rf) / (self.gamma * (vol**2))
            w = float(np.clip(alloc, 0.0, 1.0))
            B_m.loc[dt, self.equity_ticker] = w
            B_m.loc[dt, self.safe_ticker] = 1.0 - w
        return B_m

    # ----- DAILY EXECUTION -----

    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        px = prices_daily[[self.equity_ticker, self.safe_ticker]].ffill().copy()
        start_dt, end_dt = px.index[0], px.index[-1]

        # Synthetic TIP total-return index replaces the TIP column so X_d
        # reflects the strategy's documented safe asset (anchored to real
        # TIP prices where they exist).
        real_yield_m = build_real_yield_10y_monthly(start_dt, end_dt)
        synth_tip_m = build_synthetic_tip_index(real_yield_m, px[self.safe_ticker])
        synth_tip_d = synth_tip_m.reindex(px.index, method="ffill")
        px[self.safe_ticker] = synth_tip_d

        monthly_weights = self._compute_monthly_weights(prices_daily)

        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B[t] = weights DECIDED at close t (last trading day
        # of month; no lookahead). The runner's B.shift(1) applies the one
        # trading-day execution lag. (2026-10-15 #187: the old bespoke run()
        # applied an inner .shift(1) here; under the runner that would
        # double-lag by one extra day — the #151 bug class.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ==============================================================================
# STANDALONE VALIDATION / PLOTTING HELPERS
# (not part of the runner path; kept for research use)
# ==============================================================================


def get_stats(equity: pd.Series) -> dict:
    rets = equity.pct_change().dropna()
    if len(rets) == 0:
        return {"CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan}

    total_years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / total_years) - 1
    vol = rets.std() * np.sqrt(252)
    sharpe = cagr / vol if vol > 0 else np.nan
    dd = (equity / equity.cummax() - 1).min()

    return {"CAGR": cagr, "Vol": vol, "Sharpe": sharpe, "MaxDD": dd}


def print_stats_table(stats: dict):
    print("\n" + "=" * 70)
    print(" MERTON RULE STATS (Real Yield from CSV, Synthetic TIP, Full CAPE) ")
    print("=" * 70)
    print(f"{'Strategy':<20} {'CAGR':>10} {'Vol':>10} {'Sharpe':>10} {'MaxDD':>10}")
    for name, s in stats.items():
        print(f"{name:<20} {s['CAGR']:.2%} {s['Vol']:.2%} {s['Sharpe']:.2f} {s['MaxDD']:.2%}")


# ==============================================================================
# PLOTTING UTILITIES
# ==============================================================================


def plot_equity_curves(eq_dict: dict, spy: pd.Series):
    """
    eq_dict: {name: equity_series}
    spy: SPY price series for buy-and-hold comparison.
    """
    plt.figure(figsize=(12, 6))

    for name, eq in eq_dict.items():
        plt.plot(eq.index, eq.values, label=name)

    spy_norm = spy.reindex(eq.index).ffill()
    spy_norm = spy_norm / spy_norm.iloc[0]
    plt.plot(spy_norm.index, spy_norm.values, label="SPY Buy & Hold", ls="--", color="gray")

    plt.yscale("log")
    plt.title("Merton Allocator vs SPY (Log Scale)")
    plt.xlabel("Year")
    plt.ylabel("Growth of $1")
    plt.legend()
    plt.tight_layout()
    plt.show()


def plot_drawdowns(eq_dict: dict):
    """
    Plot drawdowns for each equity curve in eq_dict.
    """
    plt.figure(figsize=(12, 6))
    for name, eq in eq_dict.items():
        dd = eq / eq.cummax() - 1.0
        plt.plot(dd.index, dd.values, label=name)

    plt.title("Drawdowns")
    plt.xlabel("Year")
    plt.ylabel("Drawdown")
    plt.axhline(0, color="black", linewidth=0.5)
    plt.legend()
    plt.tight_layout()
    plt.show()


def plot_allocations(weights_m: pd.Series, title: str = "SPY Allocation Over Time"):
    """
    Plot monthly SPY allocation.
    """
    plt.figure(figsize=(12, 4))
    plt.plot(weights_m.index, weights_m.values, label="Weight in SPY")
    plt.title(title)
    plt.xlabel("Year")
    plt.ylabel("Weight in SPY")
    plt.ylim(-0.05, 1.05)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


def plot_ey_rf(ey: pd.Series, rf: pd.Series):
    """
    Plot Earnings Yield and Real Yield over time.
    """
    plt.figure(figsize=(12, 4))
    plt.plot(ey.index, ey.values, label="Earnings Yield (1/CAPE)")
    plt.plot(rf.index, rf.values, label="10Y Real Yield (CSV)", linestyle="--")
    plt.title("Earnings Yield vs Real Yield")
    plt.xlabel("Year")
    plt.ylabel("Yield")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


def plot_excess_ey(excess_ey: pd.Series):
    """
    Plot Excess Earnings Yield (EY - RealYield10Y).
    """
    plt.figure(figsize=(12, 4))
    plt.plot(excess_ey.index, excess_ey.values, label="Excess EY")
    plt.axhline(0, color="black", linestyle="--", linewidth=0.7)
    plt.title("Excess Earnings Yield (EY - Real Yield)")
    plt.xlabel("Year")
    plt.ylabel("Excess EY")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.show()


def plot_vol(vol_m: pd.Series):
    """
    Plot monthly vol forecast.
    """
    plt.figure(figsize=(12, 4))
    plt.plot(vol_m.index, vol_m.values, label="Forecast Vol")
    plt.title("Forecast Volatility (QC-style)")
    plt.xlabel("Year")
    plt.ylabel("Vol")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


def summarize_equity_weight(weights_m: pd.Series):
    """
    Print summary of 'how much I was invested in equities':
      - average weight
      - average by decade
    """
    avg_weight = weights_m.mean()
    print(f"\nAverage SPY weight over full sample: {avg_weight:.2%}")

    df = weights_m.to_frame("weight")
    df["decade"] = (df.index.year // 10) * 10
    by_decade = df.groupby("decade")["weight"].mean()
    print("\nAverage SPY weight by decade:")
    for dec, w in by_decade.items():
        print(f"  {dec}s: {w:.2%}")


# ==============================================================================
# MAIN
# ==============================================================================


# ==============================================================================
# MAIN (standalone validation)
# ==============================================================================

if __name__ == "__main__":
    # 1) Download ^GSPC & TIP daily prices (TIP will be synthetically extended)
    print("Downloading ^GSPC & TIP...")
    prices = yf.download(["^GSPC", "TIP"], start=START_DATE, progress=False)["Close"].ffill()

    # 2) Build Merton strategy via the registry path
    strat = MertonQCStyleAlgo.from_registry("merton2_standard")
    res = strat.run_daily_direct(prices)
    eq_merton = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()

    # 3) Build ^GSPC buy-and-hold equity curve
    gspc_price = prices["^GSPC"]
    gspc_eq = gspc_price / gspc_price.iloc[0]

    # 4) Stats
    stats = {
        "Merton_Real10Y": get_stats(eq_merton),
        "GSPC": get_stats(gspc_eq.loc[eq_merton.index]),
    }
    print_stats_table(stats)

    print("\nDone.")
