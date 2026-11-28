"""OHLC-panel shaping helpers shared by strategy files (proposed_tickets row 80, copy-paste dedupe).

Each function is a verbatim copy of a body that was byte-identical (same AST) in 3+
strategy files; strategies import it under the original name.
"""

import numpy as np
import pandas as pd


def _ticker_ohlc(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    out = (
        pd.DataFrame(
            {
                "Open": df[(ticker, "Open")],
                "High": df[(ticker, "High")],
                "Low": df[(ticker, "Low")],
                "Close": df[(ticker, "Close")],
            }
        )
        .dropna()
        .sort_index()
    )
    return out


def _ohlc_from_closes(px_close: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Build an OHLC panel from a close-price panel (O=H=L=C).

    Used when prices_daily is supplied but only closes are available;
    pattern fidelity is reduced vs true OHLC (fixture mode).
    """
    c = px_close[ticker].astype(float).sort_index()
    cols = pd.MultiIndex.from_tuples([(ticker, "Open"), (ticker, "High"), (ticker, "Low"), (ticker, "Close")])
    vals = np.column_stack([c.values, c.values, c.values, c.values])
    return pd.DataFrame(vals, index=c.index, columns=cols)


def _ticker_ohlc_v2(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Extract Open/High/Low/Close for one ticker from the
    (ticker, field) MultiIndex turtle_etf_ohlc.parquet."""
    out = (
        pd.DataFrame(
            {
                "Open": df[(ticker, "Open")],
                "High": df[(ticker, "High")],
                "Low": df[(ticker, "Low")],
                "Close": df[(ticker, "Close")],
            }
        )
        .dropna()
        .sort_index()
    )
    return out
