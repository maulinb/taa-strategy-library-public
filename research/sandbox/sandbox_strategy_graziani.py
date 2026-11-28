#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GRAZIANI AGGREGATE TIME-SERIES REVERSAL (end-of-month signal).

Monthly sign rule on the S&P 500: if the return from the 4th Friday of
month t to the month-end close is NEGATIVE, hold +1x the market for all
of month t+1; if POSITIVE, hold -1x (long-short form) or cash
(long-only form).

SOURCE:
  - Paper: Giuliano Graziani (Bocconi), "Aggregate Market Reversal" /
    "Time Series Reversal: An End-of-the-Month Perspective", SSRN
    abstract_id 4349253 (posted 8 Feb 2023, last revised 21 Mar 2026,
    57 pp.); job-market paper; Chapter 1 of the author's Bocconi PhD
    thesis (Mar 2025). Full text read 2026-10-22 from the open thesis
    PDF: docs/literature/graziani_time_series_reversal_2025.pdf
    (rule at Ch. 1 sec. 2.1-2.2, Eq. 1; results Tables 2-3).
  - Exact rule (verbatim substance, Eq. 1): the predictor is
    r_w=4,t = (p_t / p_w=4,t) - 1, where p_w=4,t is the S&P 500 close
    on the 4th Friday of month t and p_t is the month-end close.
    TSR (long-short): position for month t+1 = +r_{t+1} if r_w=4,t < 0,
    -r_{t+1} if r_w=4,t > 0 (sign only, estimation-free, monthly).
    TSR-L (long-only): long if r_w=4,t < 0, else risk-free; active 44%
    of months in the paper's sample. TSR-S: the short leg alone.
  - Published numbers (Jan 1975-Dec 2019, EXCESS returns over the
    risk-free rate; these are annualized MEAN excess returns, not
    CAGRs -- do not convert): TSR +5.702%/yr, Sharpe 0.399, vol 14.3%,
    CAPM alpha +5.537% (sig. 5%); TSR-L +4.689%/yr, Sharpe 0.453,
    alpha +2.763%, beta 0.492; TSR-S +1.014%/yr, Sharpe 0.103. Same
    window benchmarks: S&P 500 passive +3.916%/yr, Sharpe 0.265;
    12-month TSMOM +3.858%/yr, Sharpe 0.261 (alpha insignificant).
    Sample extended 1950-2023 in the paper's appendix; effect also
    replicates on the Dow Jones and is cyclical (concentrated in
    expansions). Mechanism (paper): pension funds' month-end liquidity
    trading to meet benefit payments (ANcerno flow data -- mechanism
    evidence only, NOT part of the rule).
  - What we implemented: identical sign rule on SPY (total-return
    adjusted closes from the repo panel), monthly B weights stamped at
    month-end t, executed with the repo Convention A single
    B.shift(1) -- the position decided at the close of month t is held
    through month t+1. No estimation, no look-ahead: r_w=4,t uses only
    closes inside month t.
  - Our deviations / labeled choices:
      D1 (instrument/window): SPY (from 1993-01-29) instead of the
         S&P 500 index from 1975. Our window (first valid signal
         Feb 1993) is NOT the paper's 1975-2019; validation is on
         mechanism + Sharpe scale, and the window gap is stated
         wherever numbers are compared.
      D2 (return definition): ours are TOTAL returns (SPY adjusted
         closes, dividends reinvested), gross of the risk-free rate;
         the paper's are price-index EXCESS returns. Ours therefore
         run hotter by roughly (dividend yield - rf); the Sharpe
         comparison is the cleaner one.
      D3 (4th-Friday close): if the calendar 4th Friday is not a
         trading day, we use the last trading day on or before it
         inside month t (the paper does not discuss the holiday case;
         the S&P close it uses is that day's index close).
      D4 (zero signal): r_w=4,t exactly 0 -> flat/cash that month
         (measure-zero; the paper's Eq. 1 is silent).
      D5 (cash leg): TSR-L's idle leg is BIL; before BIL's inception
         (May 2007) the idle leg earns 0% in our run (panel NaNs ->
         zero gross return), a small drag vs the paper's rf leg.
      D6 (costs): none charged, matching the paper's gross-of-cost
         headline exercise (the paper stresses the strategy is cheap:
         one instrument, monthly).

ALGORITHM INTUITION:
  Pension funds sell equities at month-end to raise cash for benefit
  payments dated at the start of the next month. That predictable,
  non-informational selling depresses the final-week return and the
  price pressure partially reverses over the following month -- so a
  DOWN final week predicts a positive next month and vice versa. The
  rule is the simplest possible extraction: throw away magnitudes,
  keep only the sign of the 4th-Friday-to-month-end return, and bet
  against it for one month. The bet: a recurring institutional payment
  cycle leaves a monthly footprint in the aggregate index that is too
  small/slow for the cross-sectional reversal literature's machinery
  but large enough for a sign rule (paper: +5.7%/yr mean excess for the
  long-short form on 1975-2019).

WHEN IT WORKS:
  Expansions / normal-liquidity regimes (the paper finds the effect
  concentrated in expansions): the payment cycle is regular, flows are
  predictable, and the reversal completes inside the next month. The
  long-only form captures most of the value (Sharpe 0.453 > the
  long-short 0.399 in the paper) because the signal's long side is the
  strong side -- the short leg alone is weak (+1.0%/yr, Sharpe 0.10).

WHEN IT DOESN'T:
  Crises and flow-regime breaks: in a genuine bear the final-week
  decline is information, not payment pressure, and the rule buys into
  a falling market for a full month (monthly cadence = no intra-month
  exit). The short leg fights the equity premium in bull markets. And
  any calendar regularity this public decays if the payment cycle
  shifts (e.g. pension derisking into LDI reduces equity selling).

PAPER-UNIQUE ITEMS:
  - The signal window itself: 4th-Friday close -> month-end close of
    the SAME month, sign only. No other library strategy conditions
    next-month aggregate exposure on an intra-month final-week return:
    strategy_turnmonth.py is an UNCONDITIONAL turn-of-month long,
    strategy_streversal.py is cross-sectional weekly decile reversal,
    sandbox pretom is cross-sectional WML timing.
  - Aggregate-level (index) reversal, where the classic reversal
    literature is cross-sectional.
  - Estimation-free: no fitted parameters at all (the paper's
    forecast-based Campbell-Thompson variant is NOT built).

DRAWDOWN ANATOMY:
  (All OBSERVED in our run, 1993-03-01 -> 2026-10-22, SPY window.)
  - TSR-LS worst: -50.37% (peak 2018-12-24 -> trough 2020-10-12).
    Mechanism: the short leg bled through the 2019 bull (short SPY
    for full months after positive final weeks), then the long side
    was fully long into the COVID crash's aftermath -- the LS form
    inherits both legs' worst regimes. [observed]
  - TSR-L worst: -38.69% (peak 1999-05-13 -> trough 2002-10-09).
    Mechanism: dot-com bear -- repeated negative final weeks in a
    genuine downtrend are information, not payment pressure, and the
    rule re-buys monthly into the grind; still 16.5pp shallower than
    passive SPY's -55.19% on the same window. [observed]
  - TSR-S worst: -84.64% (peak 1993-04-26 -> trough 2026-08-13) --
    shorting the index for ~half of all months across three bull
    decades; the paper's already-weak leg (+0.10 Sharpe on
    1975-2019) is decisively negative in the SPY era. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_graziani.py
  - Literature: docs/literature/graziani_time_series_reversal_2025.pdf
    (author's Bocconi thesis, Ch. 1 = the paper, incl. Eq. 1 and
    Tables 2-3); SSRN abstract_id 4349253.
  - Our numbers (run 2026-10-22, SPY total returns 1993-03-01 ->
    2026-10-22; paper = 1975-2019 mean EXCESS returns, D1/D2):
      graziani_tsr_ls       CAGR 0.06% / Sharpe 0.08 / MaxDD -50.37%
                            mean-ann +1.08%  (paper +5.70% / 0.40)
      graziani_tsr_longonly CAGR 6.45% / Sharpe 0.52 / MaxDD -38.69%
                            mean-ann +6.87%  (paper +4.69% / 0.45)
                            SPY-active 43% of months (paper: 44%)
      graziani_tsr_shortonly CAGR -5.25% / Sharpe -0.39 / MaxDD -84.64%
                            mean-ann -4.99%  (paper +1.01% / 0.10)
      graziani_spy_passive  CAGR 10.83% / Sharpe 0.60 / MaxDD -55.19%
                            (same-window control)
  - VERDICT (2026-10-22): PARTIAL, split by leg. TSR-L (long-only)
    VALIDATED: Sharpe 0.52 vs the paper's 0.45 and the active-month
    fingerprint (43% vs 44%) replicate on a different instrument and
    a window shifted ~20 years later; it also cuts passive MaxDD by
    ~16pp. TSR-LS and TSR-S are honest NEGATIVES in the SPY era: the
    short leg, marginally positive in 1975-2019 (+0.10 Sharpe),
    loses heavily post-1993 (-0.39), dragging the headline
    long-short form to Sharpe 0.08 vs the paper's 0.40. Consistent
    with the paper's own emphasis ("sizable gains without the need
    for short selling"; TSR-L Sharpe > TSR Sharpe in-sample) -- in
    our window ALL of the value is the long side.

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

import os
import sys
from dataclasses import dataclass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from trading_calendar import last_trading_days  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
GRAZIANI_MODE_REGISTRY = {
    "graziani_tsr_ls": {
        "label": "TSR long-short (headline, Eq. 1): month t+1 SPY weight "
        "+1 if the 4th-Friday->month-end return of month t is "
        "negative, -1 if positive.",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "form": "ls",
        "citation": (
            "Graziani (SSRN 4349253, rev. 2026), Table 2: TSR mean "
            "excess +5.702%/yr, Sharpe 0.399, vol 14.3% (1975-2019, "
            "excess returns; ours are SPY total returns, D1/D2)."
        ),
    },
    "graziani_tsr_longonly": {
        "label": "TSR-L long-only: +1 SPY if r_w=4,t < 0, else BIL cash.",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "form": "longonly",
        "citation": (
            "Graziani (SSRN 4349253, rev. 2026), Table 3: TSR-L mean "
            "excess +4.689%/yr, Sharpe 0.453, alpha +2.763%, active "
            "44% of months (1975-2019)."
        ),
    },
    "graziani_tsr_shortonly": {
        "label": "TSR-S diagnostic: -1 SPY if r_w=4,t > 0, else BIL (the paper's weak leg, reported separately).",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "form": "shortonly",
        "citation": (
            "Graziani (SSRN 4349253, rev. 2026), Table 3: TSR-S mean excess +1.014%/yr, Sharpe 0.103 (1975-2019)."
        ),
    },
    "graziani_spy_passive": {
        "label": "Control: 100% SPY buy-and-hold (paper's passive benchmark analog).",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "form": "passive",
        "citation": ("Control (paper Table 2: S&P 500 passive +3.916%/yr mean excess, Sharpe 0.265, 1975-2019)."),
    },
}

MODE_REGISTRY = GRAZIANI_MODE_REGISTRY

PUBLISHED = {
    "graziani_tsr_ls": {"mean_excess": 0.05702, "sharpe": 0.399},
    "graziani_tsr_longonly": {"mean_excess": 0.04689, "sharpe": 0.453},
    "graziani_tsr_shortonly": {"mean_excess": 0.01014, "sharpe": 0.103},
    "graziani_spy_passive": {"mean_excess": 0.03916, "sharpe": 0.265},
    "window": "1975-2019 (excess returns)",
}


@dataclass
class GrazianiResults:
    B: pd.DataFrame  # daily execution weights
    X: pd.DataFrame  # gross daily leg returns (1 + r)
    equity: pd.Series  # daily equity from B.shift(1) execution
    monthly_B: pd.DataFrame  # signal-date (month-end) weights
    signal: pd.Series  # r_w=4,t per signal month


def _load_panel(tickers: dict) -> pd.DataFrame:
    """Daily adjusted closes from the repo panel, datetime64[ns]."""
    path = ensure_cache("taa_prices.csv")
    need = sorted(set(tickers.values()))
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + need)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    return px.replace(0, np.nan).ffill()


def _stats(equity: pd.Series) -> dict:
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = equity.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    # Annualized arithmetic mean of monthly returns (paper's "mean
    # excess return" is this quantity on excess returns; ours is on
    # total returns -- D2).
    m = equity.resample("ME").last().pct_change().dropna()
    mean_ann = float(m.mean() * 12.0)
    dd = equity / equity.cummax() - 1.0
    maxdd = float(dd.min())
    trough = dd.idxmin()
    peak = equity.loc[:trough].idxmax()
    return {
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "mean_ann": mean_ann,
        "peak": peak,
        "trough": trough,
    }


def _fourth_friday(year: int, month: int) -> pd.Timestamp:
    """Calendar date of the 4th Friday of the given month."""
    first = pd.Timestamp(year=year, month=month, day=1)
    # weekday(): Mon=0 .. Fri=4
    offset = (4 - first.weekday()) % 7
    first_friday = first + pd.Timedelta(days=offset)
    return first_friday + pd.Timedelta(days=21)


class GrazianiTSR(Algo):
    """Graziani aggregate end-of-month time-series reversal."""

    def __init__(self, form: str = "ls", mode: str = "graziani_tsr_ls", **kwargs):
        super().__init__(min_history_days=40, **kwargs)
        self.form = form
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GrazianiTSR":
        key = mode.lower()
        if key not in GRAZIANI_MODE_REGISTRY:
            raise ValueError(f"Unknown graziani mode: {mode}")
        cfg = GRAZIANI_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return GrazianiTSR(form=cfg["form"], mode=key, **kwargs)

    def _monthly_weights(self, px: pd.DataFrame, tk: dict):
        eq, cash = tk["equity"], tk["cash"]
        me_dates = last_trading_days(px.index)
        me = px.loc[me_dates, eq]
        sig = pd.Series(np.nan, index=me_dates, dtype=float)
        for t in me_dates:
            ff = _fourth_friday(t.year, t.month)
            # Last trading day on or before the 4th Friday, inside t.
            cand = px.index[
                (px.index <= ff) & (px.index <= t) & (px.index.month == t.month) & (px.index.year == t.year)
            ]
            if len(cand) == 0:
                continue
            p_w4 = px.loc[cand[-1], eq]
            p_me = me.loc[t]
            if pd.notna(p_w4) and pd.notna(p_me) and p_w4 > 0:
                sig.loc[t] = p_me / p_w4 - 1.0
        B = pd.DataFrame(0.0, index=me_dates, columns=[eq, cash])
        valid = sig.notna()
        for t in me_dates[valid]:
            s = sig.loc[t]
            if self.form == "ls":
                B.loc[t, eq] = 1.0 if s < 0 else (-1.0 if s > 0 else 0.0)
                if s == 0:
                    B.loc[t, cash] = 1.0
            elif self.form == "longonly":
                if s < 0:
                    B.loc[t, eq] = 1.0
                else:
                    B.loc[t, cash] = 1.0
            elif self.form == "shortonly":
                if s > 0:
                    B.loc[t, eq] = -1.0
                else:
                    B.loc[t, cash] = 1.0
            elif self.form == "passive":
                B.loc[t, eq] = 1.0
        return B.loc[valid], sig.loc[valid]

    def run(self, price_df: pd.DataFrame = None) -> GrazianiResults:
        cfg = GRAZIANI_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        px = _load_panel(tk)
        cols = sorted(set(tk.values()))
        px = px[cols]
        monthly_B, sig = self._monthly_weights(px, tk)
        if monthly_B.empty:
            raise ValueError("No valid Graziani signals in sample.")
        start = monthly_B.index[0]
        px = px.loc[start:]
        X = px.pct_change().add(1.0).fillna(1.0)
        B_d = monthly_B.reindex(px.index, method="ffill").fillna(0.0)
        port_r = (B_d.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port_r).cumprod()
        equity = equity.loc[equity.index > start]
        return GrazianiResults(B=B_d, X=X, equity=equity, monthly_B=monthly_B, signal=sig)


__all__ = ["GrazianiTSR", "GRAZIANI_MODE_REGISTRY", "MODE_REGISTRY", "GrazianiResults", "run_validation"]


def run_validation() -> dict:
    print("=" * 72)
    print("GRAZIANI AGGREGATE TSR -- validation")
    print(
        f"published ({PUBLISHED['window']}): TSR-LS mean excess "
        f"+5.70%/yr / Sharpe 0.40; TSR-L +4.69% / 0.45; TSR-S "
        f"+1.01% / 0.10; passive +3.92% / 0.27"
    )
    print("ours: SPY total returns from first valid signal (D1/D2)")
    print("=" * 72)
    out = {}
    for mode in GRAZIANI_MODE_REGISTRY:
        res = GrazianiTSR.from_registry(mode).run()
        s = _stats(res.equity)
        out[mode] = s
        pub = PUBLISHED[mode]
        active = float((res.monthly_B["SPY"] != 0).mean())
        print(
            f"{mode}: {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}: CAGR {s['cagr']:.2%} / "
            f"Sharpe {s['sharpe']:.2f} / MaxDD {s['maxdd']:.2%} / "
            f"mean-ann {s['mean_ann']:.2%} (paper mean-excess "
            f"{pub['mean_excess']:.2%}, Sharpe {pub['sharpe']:.2f}); "
            f"peak {s['peak'].date()} -> trough {s['trough'].date()}; "
            f"SPY-active months {active:.0%}"
        )
    return out


if __name__ == "__main__":
    run_validation()
