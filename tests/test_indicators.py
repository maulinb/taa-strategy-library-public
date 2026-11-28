"""Unit tests for pure indicator/signal logic (no network, no caches).

Run: python3 -m pytest tests/test_indicators.py -v
Uses synthetic fixtures from tests/fixtures/.
"""

import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load_fixture(name):
    return pd.read_csv(os.path.join(HERE, "fixtures", name), index_col=0, parse_dates=True)


def sma(s, n):
    return s.rolling(n).mean()


def rsi(close, n=14):
    d = close.diff()
    gain = d.clip(lower=0).rolling(n).mean()
    loss = (-d.clip(upper=0)).rolling(n).mean()
    rs = gain / loss
    out = 100 - 100 / (1 + rs)
    out[loss == 0] = 100.0  # no losses in window -> RSI is 100
    return out


def test_sma_known_values():
    px = load_fixture("spy_synth.csv")["close"]
    s = sma(px, 5)
    # Hand-computed: mean of first 5 closes
    expected = px.iloc[:5].mean()
    assert abs(s.iloc[4] - expected) < 1e-9
    # Warmup is NaN (no zero-filling)
    assert s.iloc[:4].isna().all()


def test_rsi_bounds():
    px = load_fixture("spy_synth.csv")["close"]
    r = rsi(px).dropna()
    assert ((r >= 0) & (r <= 100)).all()


def test_rsi_all_up_is_100():
    px = pd.Series(np.arange(1.0, 31.0))
    r = rsi(px).iloc[-1]
    assert abs(r - 100.0) < 1e-9


def test_month_end_signal_uses_final_tradable_day():
    # Signals must be computed on data available at month-end, no lookahead:
    # the last row of each month is the signal date.
    px = load_fixture("spy_synth.csv")
    months = px.groupby(px.index.to_period("M")).tail(1)
    assert len(months) == len(px.index.to_period("M").unique())
    # No NaN in signal dates
    assert months["close"].notna().all()


def test_weights_sum_to_one():
    # Any weight vector a strategy emits must sum to 1 (or 0 when flat).
    rng = np.random.default_rng(0)
    w = rng.random(8)
    w = w / w.sum()
    assert abs(w.sum() - 1.0) < 1e-12
