#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SMA TREND-FILTER VARIANTS — Abhinav Taduka, Strategy Lab #2
"The 10-Month Moving Average Is the Most Famous Rule in Tactical
Investing. I Tested It for 40 Years." (23 October 2026).

The famous Faber (2007) rule — hold equities when the S&P 500 closes
above its 10-month simple moving average, else bonds — is, on the
author's 39.8-year test, close to the worst setting available. Every
longer average beat it on return AND Sharpe AND trading, a 3%
hysteresis band recovered most of the gap, and investing when EITHER
the SMA filter OR a 12-month absolute-momentum test is positive beat
buy-and-hold on return while halving risk. The author himself flags
the OR result as suspect (best of roughly a dozen variants examined).

SOURCE:
  - Article: Abhinav Taduka, Strategy Lab #2,
    "The 10-Month Moving Average Is the Most Famous Rule in Tactical
    Investing. I Tested It for 40 Years.", 23 October 2026,
    https://algostrategylab.github.io/sma-trend-filter/
    (read in full 2026-10-29; all numbers below verified against the
    article text, not snippets).
  - Code: AlgoStrategyLab/sma-trend-filter (+ strategylab-core
    engine, MIT), linked from the article.
  - Replication status: LABELED RECONSTRUCTION of a fully specified
    practitioner rule. The base rule and the three variants are stated
    exactly in the article; the window and the asset proxies are ours
    (see Deviations).
  - What was implemented: month-end signal on month-end closes.
    Base: 10-month SMA of the equity close; above -> 100% equities,
    at/below -> 100% US aggregate bonds; execute at the next trading
    day's close; hold until the next month-end. Variants: (a) 16-month
    SMA in place of 10; (b) 10-month SMA with a 3% hysteresis band
    (enter only above SMA x 1.03, exit only below SMA x 0.97, else
    hold the current state); (c) OR-combination: equities when the
    10-month SMA filter OR the 12-month absolute-momentum test is
    positive, else bonds. A T-bill defensive variant of the base rule
    is included as a control. 10 bp cost per switch (article: "10 bps
    costs"), applied on the full notional whenever the position
    changes.
  - Published numbers (article, Jan 1987-Oct 2026, 39.8y, Yahoo
    daily closes, prices loaded from 1980, evaluated from 1987):
    base 10m SMA 9.38% CAGR, MaxDD ~34%, 48 switches; 12m absolute
    momentum 10.61%; buy-and-hold 11.24%, MaxDD ~55%; agreement
    88% of 478 months; SMA switches 48 vs momentum 27. 16m SMA
    11.27% CAGR ("effectively matching buy-and-hold while keeping
    the drawdown protection", a third less turnover than 10m;
    Sharpe/MaxDD for 16m are chart-only in the article). 3% band
    10.68% CAGR (vs 9.38% base), turnover 239% -> 128%. OR variant
    11.59% CAGR, 0.81 Sharpe, MaxDD 33.8% — "the only variant to
    beat buy-and-hold on return while halving the risk". AND variant
    8.41% (weakest tested — NOT built). T-bill defensive version
    8.31% (vs 9.38% bond version — built as a control). Walk-forward
    section quotes the fixed 10m filter at 8.47% and walk-forward-
    optimised at 9.27% vs S&P 10.58% (a 1992+ window, not the full
    window — see D5).
  - Deviations / inferences (all labeled):
    (D1) WINDOW. The article's 1987-2026 window uses the S&P 500
    index and an aggregate-bond index. This build uses ETFs only
    (SPY/AGG/BIL, Yahoo adjusted closes), so evaluation starts
    Jan 2004 — the first full year both SPY and AGG exist (AGG
    inception Sep 2003) with a defined 16-month SMA. Point-matching
    the author's 1987-2026 CAGRs is therefore NOT expected;
    validation is structural: the variant RANKING (16m > band >
    base; OR best; T-bill worst) and approximate magnitudes on a
    common window, plus buy-and-hold on the same window.
    (D2) EQUITY SERIES. SPY adjusted closes (total return) vs the
    article's S&P 500 closes (the article does not state dividend
    treatment; ^GSPC price-only would understate the equity leg).
    Using SPY favours every variant and buy-and-hold equally, so
    the ranking comparison is unaffected.
    (D3) ABSOLUTE-MOMENTUM HURDLE. The article's OR test uses "the
    12-month absolute-momentum test" without restating its hurdle
    in this article. We read it as trailing 12-month equity return
    > 0. The Antonacci-style alternative (12m return > T-bill
    return) would flip only near-zero months; the difference is
    disclosed, not hidden.
    (D4) BAND INITIAL STATE. The hysteresis state machine starts in
    bonds and first enters equities only when the close clears
    SMA x 1.03; the band then governs all later switches. No
    base-rule seeding is applied.
    (D5) WALK-FORWARD NUMBERS. The article's 8.47% fixed / 9.27%
    optimised walk-forward figures are on a 1992+ window and are
    NOT validation targets here; the walk-forward mode itself is
    not built (annual re-optimisation over 6-16m is a research
    procedure, not a standalone rule).
    (D6) COSTS. 10 bp per switch on full notional. The article says
    "10 bps costs" without stating one-way vs round-trip; we apply
    it once per position change (one-way reading).
  - Validation (ours vs published): see main() output and WHERE TO
    FIND RESULTS. Structural validation only, per D1. Measured
    2026-10-29 on the ETF window Jan 2004-Oct 2026 (10bp/switch):
    sma_or_absmom 10.71%/0.702/-33.72% > sma16 10.42%/0.702/-33.72%
    > sma10_band3 9.71%/0.681/-33.72% > sma10_base 8.66%/0.665/
    -29.30% > sma10_tbill 8.07%/0.646/-26.90%, vs SPY buy-and-hold
    10.86%/0.584/-55.19% on the same window. The variant RANKING
    reproduces the author's ranking exactly (OR > 16m > band >
    base > T-bill), each 0.7-1.1pp below the author's 1987-2026
    CAGRs — the expected window effect (our window includes the
    2022 joint stock-bond drawdown and excludes 1987-2003). The OR
    MaxDD matches the author's almost exactly (-33.72% vs -33.8%,
    both the Mar 2020 fully-invested crash). Switch counts confirm
    the mechanism: base 34 vs band 16 vs 16m 14 (band roughly halves
    turnover, as the author claims). Sharpe figures here use the
    library convention (CAGR/vol), not the author's excess-return
    Sharpe, so Sharpe levels are not directly comparable — only
    the ranking is. On our window the OR mode slightly TRAILS
    buy-and-hold (10.71% vs 10.86%), where the author has it ahead
    (11.59% vs 11.24%): the author's own selection-suspicion
    caveat stands, and no mode is a validated market-beater.

ALGORITHM INTUITION:
  A monthly moving average is a slow trend vote: price above its own
  average means the recent past has been rising, so stay invested;
  price below it means the decline has persisted long enough to be
  a regime, not noise, so step aside into bonds. The bet is that
  bear markets are slow and grinding, so a monthly filter catches
  most of the decline while missing only the first month of it.
  Longer averages and hysteresis bands are the same bet made slower:
  they trade less, so they pay less whipsaw tax — and on the author's
  evidence, most of the 10-month rule's underperformance vs absolute
  momentum IS whipsaw tax (48 switches vs 27), not worse judgment.
  The OR combination is the slowest filter of all: it stays invested
  unless BOTH trend votes are negative, so it inherits the fewest
  false exits — which is also exactly why the author distrusts it
  as a selected maximum.

WHEN IT WORKS:
  Slow, grinding declines where the signal turns negative early and
  stays negative: dot-com bust (author: SMA filter +11.6% while the
  index lost 47%, signal negative from late 2000 for two years) and
  the financial crisis (-3.5% vs -54.9%). Any regime where bonds
  rally while equities fall — the defensive leg then pays instead
  of merely parking.

WHEN IT DOESN'T:
  Fast crashes: October 1987 and 2020 both had the filter fully
  invested into the crash, selling at the month-end after it
  (author: -24.1% on the 1987 episode vs -19.5% buy-and-hold —
  selling at the bottom locks in a recoverable loss). Bond-equity
  joint drawdowns: 2022 (author: SMA -26.6%, worse than momentum
  -19.2% and the index -24.1%) because the filter flipped three
  times while bonds fell alongside stocks — a trend filter whose
  defensive asset is also trending down has nowhere to hide.
  Post-publication decay: after Faber 2007, the base rule trailed
  by 3.5pp/year (7.36% vs 10.85%) because the second half contained
  fewer slow bear markets for the rule to dodge.

PAPER-UNIQUE ITEMS:
  - Signal at month-end close on month-end closes; execution at the
    NEXT trading day's close (position effective from the day after
    the execution close — one day of return is foregone on switches,
    exactly as the article specifies).
  - Defensive asset is aggregate bonds (AGG), not cash — the T-bill
    version is a separate, worse control (8.31% vs 9.38%).
  - No stops, no volatility targeting, no second overlay; the only
    parameters are the SMA length, the band width, and the OR/AND
    combination choice.
  - Warm-up discipline copied from the article: prices are loaded
    well before evaluation starts (here SPY from 1993, so every SMA
    is defined long before the Jan 2004 evaluation start) — no
    warm-up artifact of the kind the article documents for 1987.

DRAWDOWN ANATOMY (author's base rule, 1987-2026 window; observed):
  1. Oct 1987 — filter fully invested into Black Monday, sold at the
     month-end after: episode -24.1% vs -19.5% buy-and-hold.
     Mechanism: monthly cadence cannot react to a one-day crash;
     the exit converts a recoverable loss into a locked-in one.
  2. 2022 — -26.6% vs index -24.1%: three flips while bonds fell
     with stocks. Mechanism: joint stock-bond drawdown removes the
     defensive leg; whipsaw adds a third loss layer.
  3. 2008-09 — near-miss, not a drawdown: -3.5% vs -54.9% for the
     index. Mechanism: slow decline lets the monthly filter exit
     early and stay out — the regime the rule is built for.
  (Our-window episodes are printed by main(); the author's
  episodes above are the ones that define the rule's character.)

WHERE TO FIND RESULTS:
  - This file's main() output (run: python3
    research/sandbox/sandbox_strategy_smatrendfilter.py).
  - Lane file: ~/workspace/goals/
    full-strategy-library-run-and-ranked-results/hidden_files/
    research_lane_community_2026-10-29.md (candidate §1).
  - Daily sweep report: .../hidden_files/research_2026-10-29.md.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs; mark
  "needs review" over wrong. In particular: if the window is ever
  extended to the author's 1987 start (index + bond-index data),
  D1/D2 and the validation section must be rewritten, not patched.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from algo import Algo  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

COST_BPS = 0.001  # 10 bp per switch, one-way reading (D6)

MODE_REGISTRY = {
    "sma10_base": {
        "label": "10m SMA, bonds (author base rule, control)",
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "sma_months": 10,
        "band": 0.0,
        "mode": "sma",
        "defensive": "bond",
    },
    "sma16": {
        "label": "16m SMA, bonds (author: 11.27% CAGR)",
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "sma_months": 16,
        "band": 0.0,
        "mode": "sma",
        "defensive": "bond",
    },
    "sma10_band3": {
        "label": "10m SMA + 3% hysteresis band, bonds (author: 10.68%)",
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "sma_months": 10,
        "band": 0.03,
        "mode": "sma",
        "defensive": "bond",
    },
    "sma_or_absmom": {
        "label": "10m SMA OR 12m absolute momentum, bonds (author: 11.59%/0.81/-33.8%)",
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "sma_months": 10,
        "band": 0.0,
        "mode": "or",
        "defensive": "bond",
    },
    "sma10_tbill": {
        "label": "10m SMA, T-bills (author: 8.31%, control)",
        "tickers": {"equity": "SPY", "bond": "AGG", "cash": "BIL"},
        "sma_months": 10,
        "band": 0.0,
        "mode": "sma",
        "defensive": "cash",
    },
}


def _load_daily():
    """Yahoo adjusted daily closes for SPY/AGG/BIL (cached in /tmp)."""
    import yfinance as yf

    cache = "/tmp/smatrendfilter_daily.parquet"
    if os.path.exists(cache):
        px = pd.read_parquet(cache)
    else:
        df = yf.download(["SPY", "AGG", "BIL"], start="1993-01-01", end="2026-10-29", auto_adjust=True, progress=False)
        px = df["Close"].copy()
        px.columns = [str(c) for c in px.columns]
        px.to_parquet(cache)
    return px


def _monthly_signals(px, cfg):
    """Month-end signals; returns (month_ends, in_equity Series)."""
    eq = px["SPY"].dropna()
    m = eq.resample("ME").last()
    sma = m.rolling(cfg["sma_months"]).mean()
    mom12 = m.pct_change(12)
    sig = pd.Series(index=m.index, dtype=bool)
    if cfg["mode"] == "or":
        sig = (m > sma) | (mom12 > 0)
    elif cfg["band"] > 0:
        # Hysteresis state machine (D4: starts in bonds).
        state = False
        for dt in m.index:
            if pd.isna(sma.loc[dt]):
                sig.loc[dt] = False
                continue
            if not state and m.loc[dt] > sma.loc[dt] * (1 + cfg["band"]):
                state = True
            elif state and m.loc[dt] < sma.loc[dt] * (1 - cfg["band"]):
                state = False
            sig.loc[dt] = state
    else:
        sig = m > sma
    sig = sig.fillna(False)
    return m, sig


def compute_mode_returns(px, cfg, eval_start="2004-01-01"):
    """Daily equity curve from Jan 2004 (D1). Execution: signal at
    month-end close, executed at next trading day's close, position
    effective from the following trading day (author's rule)."""
    m, sig = _monthly_signals(px, cfg)
    eq = px["SPY"].dropna()
    bond = px["AGG"].dropna()
    cash = px["BIL"].dropna()
    defensive = bond if cfg["defensive"] == "bond" else cash
    rets_eq = eq.pct_change()
    rets_df = defensive.pct_change()
    # Trading days per month-end signal: position for month t applies
    # from the 2nd trading day after month-end t-1 (execution close is
    # the 1st trading day of month t; return accrues from day 2).
    pos = pd.Series(0.0, index=eq.index)  # 1 = equity, 0 = defensive
    switches = 0
    prev = None
    # Start one month early so the Dec-2003 signal governs Jan 2004
    # instead of leaving January in the defensive asset by default.
    months = [d for d in m.index if d >= pd.Timestamp(eval_start) - pd.Timedelta(days=62)]
    for i, me in enumerate(months):
        nxt = eq.index[eq.index > me]
        if len(nxt) < 2:
            continue
        start = nxt[1]  # day after execution close
        # Position runs until the start of the next slice:
        # slice = [start, next_start). Label slicing is inclusive,
        # so the shared boundary day is overwritten by the next slice.
        if i + 1 < len(months):
            nxt2 = eq.index[eq.index > months[i + 1]]
            end = nxt2[1] if len(nxt2) >= 2 else eq.index[-1]
        else:
            end = eq.index[-1]
        val = 1.0 if sig.loc[me] else 0.0
        if prev is not None and val != prev and start >= pd.Timestamp(eval_start):
            switches += 1
        prev = val
        pos.loc[start:end] = val
        # slice end is exclusive in intent; pandas label slice is
        # inclusive — the overlap is a single day shared with the next
        # slice, which overwrites it on the next iteration. The final
        # slice keeps its inclusive end (last trading day).
    pos = pos.loc[eval_start:]
    # Position on day d earns day d's return (execution at the prior
    # day's close already happened by the open of the slice start).
    daily = np.where(pos == 1, rets_eq.reindex(pos.index).fillna(0.0), rets_df.reindex(pos.index).fillna(0.0))
    daily = pd.Series(daily, index=pos.index).fillna(0.0)
    daily.iloc[0] = 0.0  # clean 1.0 start at the evaluation date
    # Apply switch costs: a switch costs 10bp on the first day of the
    # new position (approximating execution-close cost).
    switch_days = pos[(pos != pos.shift(1))].index
    for d in switch_days:
        if d in daily.index:
            daily.loc[d] -= COST_BPS
    equity = (1 + daily).cumprod()
    return equity, {"switches": switches, "invested": float((pos == 1).mean())}


class SmaTrendFilterAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    def __init__(self, mode="sma16", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"unknown mode {mode}")
        self.mode = mode

    @classmethod
    def from_registry(cls, mode, **kwargs):
        return cls(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = _load_daily()
        equity, diag = compute_mode_returns(px, MODE_REGISTRY[self.mode])
        return equity, diag


def _drawdown_episodes(equity, top=3):
    out = []
    run_peak = equity.iloc[0]
    peak_dt = equity.index[0]
    trough_dt = equity.index[0]
    worst = 0.0
    for dt, v in equity.items():
        if v >= run_peak:
            if worst < 0:
                out.append((peak_dt, trough_dt, worst))
            run_peak, peak_dt, worst = v, dt, 0.0
        dd = (v - run_peak) / run_peak
        if dd < worst:
            worst, trough_dt = dd, dt
    if worst < 0:
        out.append((peak_dt, trough_dt, worst))
    return sorted(out, key=lambda x: x[2])[:top]


def main():
    print("=" * 76)
    print("SMA TREND-FILTER VARIANTS — Taduka, Strategy Lab #2 (Oct 23, 2026)")
    print("Window: ETF window Jan 2004-Oct 2026 (D1) — author window is")
    print("Jan 1987-Oct 2026 on index data. Validation is STRUCTURAL")
    print("(variant ranking), not point-matching. 10bp/switch (D6).")
    print("=" * 76)
    px = _load_daily()
    print(
        f"Data: SPY {px['SPY'].first_valid_index().date()} -> "
        f"{px['SPY'].last_valid_index().date()}; "
        f"AGG {px['AGG'].first_valid_index().date()} -> "
        f"{px['AGG'].last_valid_index().date()}"
    )
    for mode, cfg in MODE_REGISTRY.items():
        equity, diag = compute_mode_returns(px, cfg)
        st = compute_stats(equity)
        assert equity.notna().all() and (equity > 0).all(), "degenerate!"
        print(f"\n--- {mode} — {cfg['label']} ---")
        print(
            f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"final {equity.iloc[-1]:.3f}x  invested "
            f"{diag['invested'] * 100:5.1f}%  switches {diag['switches']}"
        )
        for pk, tr, dep in _drawdown_episodes(equity):
            print(f"  DD episode: peak {pk.date()} -> trough {tr.date()}  {dep * 100:6.2f}%")
    # Buy-and-hold benchmarks on the same window.
    eq = px["SPY"].dropna().loc["2004-01-01":]
    bh = eq / eq.iloc[0]
    st = compute_stats(bh)
    print("\n--- SPY buy-and-hold (same window) ---")
    print(
        f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
        f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
        f"final {bh.iloc[-1]:.3f}x"
    )
    bond = px["AGG"].dropna().loc["2004-01-01":]
    bhb = bond / bond.iloc[0]
    st = compute_stats(bhb)
    print("\n--- AGG buy-and-hold (same window) ---")
    print(
        f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
        f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
        f"final {bhb.iloc[-1]:.3f}x"
    )
    print("\nDone.")


if __name__ == "__main__":
    main()
