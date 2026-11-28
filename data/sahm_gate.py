"""Shared Sahm Rule recession gate for defensive TAA strategies.

Sahm Rule (Sahm, C. 2019, "Direct Stimulus Payments to Individuals"):
    Sahm = 3m avg UNRATE - min(3m avg UNRATE over trailing 12m)
    Sahm >= 0.5  =>  recession.

Implements the FRED SAHMREALTIME methodology from monthly UNRATE in
data/fred_cache.csv, with a one-month release lag so each month-end
signal uses only published unemployment data (no lookahead).

Usage (ticket #78 — Maulin decision 2026-10-15: Sahm-gated variants are
added as NEW modes, e.g. "<mode>_sahm", alongside existing modes):

    from data.sahm_gate import sahm_trigger_at

    trig = sahm_trigger_at(signal_dates)   # bool Series indexed like input
    gated_defensive = base_defensive & trig  # defensive only when the
                                             # algo is defensive AND the
                                             # Sahm Rule says recession

Research (research/beargate_reentry/, Oct 11 2026): gating the 10
defensive algos' defensive signals with the Sahm Rule improves CAGR
+0.7pp to +3.7pp for every algo, cuts false-defensive months ~80%
(9.5% -> 2.1%). Cost: crisis hit rate halves (84% -> 42%) — the gate
trades crisis protection for return, matching the standing preference
to not miss profitable periods.

MAINTENANCE NOTE FOR AI AGENTS: this is shared infrastructure. If you
change the threshold, the release lag, or the UNRATE source, update the
docstrings of every strategy that imports this module. Stale docs are
worse than no docs.
"""

import os

import pandas as pd

SAHM_THRESHOLD = 0.5  # Sahm Rule: 3m avg UNRATE 0.5pp above its 12m low = recession

_HERE = os.path.dirname(os.path.abspath(__file__))


def load_sahm_trigger() -> pd.Series:
    """Monthly Sahm Rule recession state (bool), indexed at each
    month's stamp (the first trading day of the month in the FRED cache).

    Sahm = 3m avg UNRATE - min(3m avg over trailing 12m); >= 0.5 is a
    recession (Sahm 2019; FRED SAHMREALTIME method).

    RELEASE LAG (no lookahead): UNRATE for month m is released in month
    m+1, so the Sahm value computed through month m is first usable for
    signals at the END of month m. The series is shifted by one month:
    the value indexed at month M's stamp is the Sahm state through month
    M-1, i.e. what was known as of end of M. Returns boolean
    (True = recession). NaN until 14 months of UNRATE history exist.
    """
    from data.ensure_cache import ensure_cache

    ensure_cache("fred_cache.csv")
    df = pd.read_csv(os.path.join(_HERE, "fred_cache.csv"), index_col=0, parse_dates=True).sort_index()
    u = df["UNRATE"].dropna().sort_index()
    u3 = u.rolling(3, min_periods=3).mean()
    low12 = u3.rolling(12, min_periods=12).min()
    sahm = (u3 - low12).shift(1)  # availability lag: through m-1
    return sahm >= SAHM_THRESHOLD


def sahm_trigger_at(signal_dates: pd.DatetimeIndex) -> pd.Series:
    """Sahm recession state (bool) for each signal date.

    For a signal at month-end T in calendar month M, use the Sahm state
    through month M-1 (the latest released as of T). Missing values
    default to False (gate open). In practice UNRATE starts 1919 so this
    is only reachable for pre-1920 signal dates.
    """
    trig = load_sahm_trigger()
    out = pd.Series(False, index=signal_dates, dtype=bool)
    for T in signal_dates:
        # Bound by the signal month's END, not its start (2026-11-17):
        # fred_cache stamps monthly observations on the first trading
        # day of the month (trading-day grid), which can fall a few days
        # after the 1st — a month-start bound would miss the signal
        # month's own stamp and read the Sahm state one month stale.
        # The month-end bound selects exactly the stamps of months <= M
        # under both the old month-start stamps and the new grid (the
        # trig value at month M's stamp is the state through M-1, per
        # the shift in load_sahm_trigger).
        m_end = T.to_period("M").to_timestamp("M")  # month-end of T's month
        past = trig.loc[:m_end]
        if len(past):
            v = past.iloc[-1]
            out.loc[T] = bool(v) if pd.notna(v) else False
    return out
