#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MALLIK TQQQ TREND — the unsized base rule behind Vol Target (daily).

One line: NDX close > SMA(250) -> 100% TQQQ, else cash. No hysteresis band,
no VIX gate, no drawdown gate, no vol sizing. This is the control arm for
the whole Tripod cluster: it isolates what the raw trend signal alone is
worth, so the value added by Tripod's gears (hysteresis + VIX + DD gates)
and by Vol Target's latched vote + vol sizing can be read off directly.

SOURCE:
  - Rule: Mallik (@RealTQQQTrader), published on YouTube (B The Trader),
    "STEAL This Simple TQQQ Strategy That Made $1.1 Million".
    https://www.youtube.com/watch?v=xoerEBGf5ZA
    (page text fetched 2026-10-27: title + description confirm the video
    and the guest; no transcript and no rule text are exposed on the page.)
  - Written record of the rule: imtaehyun/tripod-signal README.md
    (captured in docs/literature/web/tripod-signal/README.md):
    "Mallik's published trend rule is a single line: `NDX close >
    SMA(250)` -> 100% TQQQ, else cash. It works, and it takes an **87%
    drawdown** doing it, because it reads direction and never reads size."
    The repo's CONTEXT.md adds: "only its trend signal is his; the
    sizing is not, and his own rule has no sizing at all."
  - Replication status: FAITHFUL RECONSTRUCTION of the one-line rule as
    stated in the tripod-signal README. There is no paper and no
    parameter ambiguity except the reference index (^NDX, inferred —
    the video title says "TQQQ Strategy" and the README states NDX).
  - What was implemented: daily close vs 250-day SMA of the signal
    series; above -> 100% TQQQ, at-or-below -> 100% T-bill leg. Read
    after the close, trade the next session (same execution convention
    as the tripod build, deviation D3 there).
  - Deviations (this build):
    (D1) SIGNAL INDEX: the source judges on ^NDX. data/taa_prices.csv
    carries NDX only 1985-10-01 to 2023-05-23, while QQQ runs through
    2026-10-26. The build therefore judges on QQQ adjusted closes as
    the Nasdaq-100 proxy, labelled here (same D1 as the tripod build).
    QQQ adjusted closes include dividends (a total-return series vs
    the source's price index); the effect on SMA regime calls is
    second-order and is NOT adjusted for.
    (D2) CASH LEG: the source says "cash". The build holds BIL (1-3m
    T-bills, 2007-05-30-) as the cash leg, labelled here — the same
    SGOV-proxy choice as the tripod build. The source's own lab prices
    the T-bill-vs-0% choice at ~2pp CAGR for the vol-sized variant;
    for this all-or-nothing rule the cash leg earns T-bills during
    every out-of-market spell, so the BIL choice is material to CAGR
    and is stated, not hidden. A 0%-cash sensitivity is printed in
    main() for transparency.
    (D3) EXECUTION FILL: primary fill is next-session-open approximated
    by that session's close-to-close return (weights shifted 1
    session). A next-close fill (shifted 2 sessions) is reported as a
    sensitivity. The tripod build showed this choice moves Tripod's
    CAGR by 7.4pp; the same timing dependence applies here.
    (D4) TRADABLE WINDOW: TQQQ starts 2010-02-11, so the real-ETF
    backtest runs 2010-02-11 to 2026-10-26. The source's published
    87% drawdown comes from the tripod repo author's lab on a
    SYNTHETIC TQQQ series over ~41y (1986-2026); that window predates
    TQQQ and CANNOT be matched with real ETFs. No synthetic TQQQ is
    fabricated here. The comparison is labelled as such.
  - Published numbers: NO CAGR and NO Sharpe are published for this
    rule. The ONLY published figure is the 87% maximum drawdown
    (tripod-signal README, attributed to Mallik's rule in the author's
    lab). The video title claims the strategy "Made $1.1 Million" —
    a title claim with no starting capital, window, or cost basis in
    the fetched page text; it is NOT treated as a published backtest
    figure and is NOT validated against.
  - Validation (this build, 2026-10-27 — see main() output):
    on real ETFs 2010-02-11 to 2026-10-26 the rule's MaxDD is reported
    against the published 87% with the window caveat above. The
    2010-2026 window excludes 1987, 2000-02 and 2008 — the episodes
    that produce an 87% drawdown on a 3x Nasdaq rule — so a smaller
    measured MaxDD here is EXPECTED and is not a contradiction of the
    published figure.

ALGORITHM INTUITION:
  The simplest possible leveraged-trend rule: the trend is either on or
  off, and the leverage is either 3x or zero. It bets that the Nasdaq-100
  spends most of its time above its 250-day average, and that the 3x
  compounding during those stretches outweighs both the volatility decay
  suffered while invested and the whipsaw cost of flipping on every SMA
  cross. There is no band and no latch, so a price oscillating around the
  250-day MA flips the whole book on consecutive days — the rule pays full
  whipsaw cost by construction. That is the point: this file measures what
  the naked signal costs, so the cluster's sizing and gating inventions
  can be priced against it.

WHEN IT WORKS:
  Long, clean Nasdaq uptrends — the rule is 100% TQQQ through multi-year
  advances (2013-2021 is the canonical case) and compounds 3x with no
  drag from partial weights or vol caps. It also works as a crash exit
  when the break is slow enough for the 250-day SMA to catch it (the
  2022 rate-shock bear: the rule exits to BIL and sits out most of the
  decline).

WHEN IT DOESN'T:
  Choppy, range-bound Nasdaq — every SMA cross flips the entire book, so
  a sideways year pays repeated round trips at 3x. Fast V-shaped crashes
  (2020 COVID): the 250-day SMA is slow by construction, so the rule is
  in 3x through the fastest leg down and only exits after the damage.
  Secular bears (2000-2002, outside the tradable window): the rule
  limits the damage by going to cash, but the published 87% drawdown
  shows the limit — the SMA exit is far too slow to protect a 3x book
  in a grinding bear with sharp relief rallies that re-trigger entries.

PAPER-UNIQUE ITEMS:
  - There is no paper. Source is YouTube (Mallik via B The Trader) plus
    the written record in the imtaehyun/tripod-signal README.
  - The rule is a single line with a single parameter: SMA length 250.
    No tolerance band, no latch, no VIX, no drawdown gate, no vol
    sizing, no partial weights. Every one of those absences is a
    deliberate feature of the source, not an omission in this build.
  - Reference index ^NDX (QQQ proxy here, D1). Cash leg "cash" in the
    source; BIL here (D2).
  - Execution: read after the close, trade the next session.
  - The 87% drawdown is the only published number; there is no
    published CAGR, Sharpe, or trade count to validate against.

DRAWDOWN ANATOMY (source-published + this build — observed):
  - Source-published: 87% maximum drawdown (tripod-signal README,
    author's lab on synthetic TQQQ, ~41y). No episode dates are
    published for it — do NOT invent them. The natural candidates are
    the 2000-2002 dot-com unwind and the 2008 crash, but the source
    does not state this.
  - This build — observed (real ETFs, 2010-02-11 to 2026-10-26,
    next-open fill lag=1):
    MALLIK: 33.17% CAGR / 0.839 Sharpe / -63.14% MaxDD / MAR 0.525
    ($118.73 per $1). Worst drawdown: peak 2021-11-19 to trough
    2023-03-09 — the 2022 rate-shock bear: the 250-day SMA exits
    slowly, the rule re-enters on relief rallies inside the bear, and
    the trough comes 15 months after the peak. Mechanism: a slow
    binary exit plus whipsaw re-entries at 3x inside a grinding bear.
    TQQQ buy-and-hold over the same window: 41.69% / 0.879 / -81.66% /
    MAR 0.511 ($333.80). So the naked signal CUTS the drawdown
    (-63.14% vs -81.66%) but GIVES UP 8.5pp of CAGR to buy-and-hold
    3x — the trend filter is a drawdown reducer, not a return
    enhancer, on this window. QQQ buy-and-hold: 19.36% / 0.961 /
    -35.12% / MAR 0.551 (identical to the tripod build's qqq_bh —
    cross-check passed). The rule beats the index but trails 3x B&H.
    0%-cash sensitivity (source's literal "cash"): 32.93% / 0.835 /
    -63.85% / MAR 0.516 — the BIL leg is worth only +0.24pp CAGR
    here (vs ~2pp for the vol-sized variant), because the rule is
    invested most of the time: 90 whole-book flips, 5.39/yr.
  - EXECUTION-TIMING SENSITIVITY: with a next-CLOSE fill (lag=2),
    mallik drops to 27.09% / 0.738 / -62.77% / MAR 0.432 — a 6.1pp
    CAGR cost for one extra day of lag, the same timing dependence
    the tripod build found across the cluster. Any promotion must
    carry this: the edge is heavily execution-timing dependent, and
    the lag=1 numbers above are the conservative (next-open) reading.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved; and note: the source is not a
    paper, so a map row on promotion needs the web-source treatment).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_mallik.py`
    (per-mode CAGR/Sharpe/MaxDD/MAR + worst-drawdown dates +
    next-close-fill sensitivity + 0%-cash sensitivity).
  - Spec: docs/specs/mallik.md.
  - Literature: docs/literature/web/mallik-tqqq-trend/ (source.md +
    video page text; no transcript is exposed on the video page and
    no PDF is obtainable without a live browser — see source.md).
  - Sibling build: research/sandbox/sandbox_strategy_tripod.py
    (Tripod + Vol Target — the two rules built ON TOP of this signal).
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes;
    registered builder pull_taa_prices.py). NDX ends 2023-05-23 in
    the panel; QQQ/TQQQ/BIL run through 2026-10-26.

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
  DAILY-CADENCE FLAG: this is a DAILY rule, a deliberate deviation
  from the library's month-end convention. Do NOT "fix" this by
  converting to month-end signals — that would be a different
  strategy. If the library ever gains a daily-signal runner, this
  file's _compute_daily_weights is the entry point.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

# --- Universe -----------------------------------------------------------------
SIGNAL_TICKER = "QQQ"  # Nasdaq-100 proxy for the live build (deviation D1)
TICKERS = ["TQQQ", "BIL"]  # BIL = cash leg (D2)
START = "2010-02-11"  # TQQQ inception — first day both legs trade
MA_LENGTH = 250  # the rule's single parameter: SMA(250)

MODE_REGISTRY = {
    "mallik": {"label": "Mallik TQQQ trend — QQQ close > SMA(250) -> 100% TQQQ, else 100% BIL (daily)"},
    "tqqq_bh": {"label": "TQQQ buy-and-hold benchmark"},
    "qqq_bh": {"label": "QQQ buy-and-hold benchmark (Nasdaq-100 proxy)"},
}

_CACHE = {}


def _load():
    """Load the panel: signal series (QQQ) + the two legs."""
    if "px" in _CACHE:
        return _CACHE["px"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[mallik] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    cols = ["Date", "QQQ"] + TICKERS
    df = pd.read_csv(path, usecols=cols, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[df.notna().any(axis=1)]  # drop all-NaN weekend rows
    _CACHE["px"] = df
    return df


def _compute_daily_weights(mode):
    """Daily target weights (decided at each day's close) for one mode.

    Returns a DataFrame indexed by trading day, columns = TICKERS.
    The signal is computed on QQQ (deviation D1).
    """
    px = _load()
    qqq = px["QQQ"].dropna()
    if mode == "qqq_bh":
        w = pd.DataFrame(0.0, index=qqq.index, columns=TICKERS)
        w["QQQ"] = 1.0
        return w
    if mode == "tqqq_bh":
        w = pd.DataFrame(0.0, index=qqq.index, columns=TICKERS)
        w["TQQQ"] = 1.0
        return w
    if mode == "mallik":
        ma = qqq.rolling(MA_LENGTH).mean()
        on = (qqq > ma).astype(float)  # 1.0 above SMA(250), else 0.0; NaN -> 0
        on = on.fillna(0.0)
        w = pd.DataFrame(0.0, index=qqq.index, columns=TICKERS)
        w["TQQQ"] = on
        w["BIL"] = 1.0 - on
        w.loc[ma.isna(), :] = 0.0  # no signal yet: no position
        return w
    raise ValueError(f"Unknown mallik mode: {mode}")


def compute_mode_returns(mode, lag=1, cash_rate=1.0):
    """Daily strategy returns for one mode.

    Signal at close t -> trade the next session. Primary fill (lag=1):
    the weight decided at close t earns the return of day t+1
    (next-session-open fill, approximated by close-to-close returns —
    deviation D3). lag=2 is the next-close-fill sensitivity.
    cash_rate scales the BIL leg's return (1.0 = T-bills as held;
    0.0 = the 0%-cash sensitivity: the cash leg earns nothing).
    Returns are evaluated from TQQQ inception (START).
    """
    px = _load()
    w = _compute_daily_weights(mode)
    # QQQ is a benchmark leg only (qqq_bh mode); include it in returns.
    ret_tickers = list(dict.fromkeys(list(TICKERS) + ["QQQ"]))
    rets = pd.DataFrame({t: px[t].dropna().pct_change(fill_method=None) for t in ret_tickers})
    rets = rets.reindex(w.index)
    if cash_rate != 1.0:
        rets = rets.copy()
        rets["BIL"] = rets["BIL"] * cash_rate
    port = (w.shift(lag) * rets.fillna(0.0)).sum(axis=1)
    port = port.loc[START:]
    w_eff = w.shift(lag).loc[START:]
    port = port[w_eff.sum(axis=1) > 0]  # only days with a position
    return port.dropna()


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "mar": np.nan}
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = (r.mean() * 252) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    mar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "mar": mar,
        "dd_peak": peak,
        "dd_trough": trough,
        "final_equity": float(eq.iloc[-1]),
    }


def _count_flips(mode="mallik"):
    """How often the rule flips the whole book (no band, no latch)."""
    w = _compute_daily_weights(mode)
    sig = w["TQQQ"]
    live = sig[sig.index >= START]
    flips = int((live.diff().abs() > 0).sum())
    yrs = (live.index[-1] - live.index[0]).days / 365.25
    return flips, round(flips / yrs, 2) if yrs else np.nan


class MallikAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="mallik", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mallik mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return MallikAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("MallikResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def main():
    print("=" * 76)
    print("MALLIK TQQQ TREND — @RealTQQQTrader via B The Trader (YouTube)")
    print("DAILY rule (not month-end — see docstring). Real ETFs, 2010-02-11")
    print("to 2026-10-26. Signal index QQQ (NDX proxy, D1); cash leg BIL")
    print("(D2); primary fill next-open lag=1 (D3).")
    print("Published: ONLY an 87% MaxDD (tripod-signal README, author's lab,")
    print("~41y synthetic TQQQ). NO CAGR / Sharpe published. Video title")
    print("claims '$1.1 Million' with no capital/window — NOT validated.")
    print("=" * 76)

    flips, per_yr = _count_flips()
    print(f"\nSignal flips (whole-book, no band/latch): {flips} ({per_yr}/yr) over the window.")

    print("\n--- BACKTEST: real ETFs, 2010-02-11 to 2026-10-26 ---")
    for mode in MODE_REGISTRY:
        res = MallikAlgo.from_registry(mode).run()
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"MAR {st['mar']:5.3f}  final ${st['final_equity']:6.2f} per $1"
        )
        print(f"  worst drawdown: peak {st['dd_peak'].date()} -> trough {st['dd_trough'].date()}")
        r2 = compute_mode_returns(mode, lag=2)
        st2 = _stats(r2)
        print(
            f"  [lag=2 next-close fill] CAGR {st2['cagr'] * 100:6.2f}%  "
            f"Sharpe {st2['sharpe']:5.3f}  MaxDD {st2['maxdd'] * 100:6.2f}%  "
            f"MAR {st2['mar']:5.3f}"
        )

    # 0%-cash sensitivity for the mallik mode (D2: source says "cash")
    r0 = compute_mode_returns("mallik", cash_rate=0.0)
    st0 = _stats(r0)
    print("\n--- mallik, 0%-cash leg (source's literal 'cash') ---")
    print(
        f"  CAGR {st0['cagr'] * 100:6.2f}%  Sharpe {st0['sharpe']:5.3f}  "
        f"MaxDD {st0['maxdd'] * 100:6.2f}%  MAR {st0['mar']:5.3f}  "
        f"final ${st0['final_equity']:6.2f} per $1"
    )
    print("\nDone.")


if __name__ == "__main__":
    main()
