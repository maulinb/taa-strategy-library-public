#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI-ASSISTED MULTI-ASSET PULLBACK — Quantpedia (2026), blog 19 Jun 2026.

Daily short-term mean reversion across six liquid ETFs (SPY, EEM, IEF,
FXE, GLD, DBC, Feb 2006–Dec 2025). If the ETF's close is above its
200-day simple moving average and its last N daily returns are negative,
buy at the close and exit at the next close (1-day hold). Simultaneous
signals are equal-weighted (dynamic EW); an optional vol-targeted
variant sizes each position as 10% / 21-day realised vol, capped at
100% total exposure.

SOURCE:
  - Blog: Quantpedia, "Testing an AI-Assisted Research Workflow for
    Multi-Asset Pullback Strategy Discovery", 19 Jun 2026.
    https://quantpedia.com/testing-an-ai-assisted-research-workflow-for-multi-asset-pullback-strategy-discovery/
    (read and verified in full 2026-10-24).
  - Replication status: FAITHFUL RECONSTRUCTION of the blog's stated
    rules (not a replication of the AI-generated backtest tables,
    which are themselves AI outputs — see the selection-bias flag).
  - What was implemented: MA200 trend filter (close > 200-day SMA);
    N consecutive negative daily returns (N=2 sweep-best, N=3
    recommended spec); buy at the signal close, exit at the next
    close (1-day hold); dynamic EW across simultaneous signals
    (100%/N_active, cash otherwise); vol-targeted variant: position
    = 10% / annualised 21-day realised vol per entering ETF, total
    capped at 100%. EW buy-and-hold benchmark of the six ETFs.
  - Deviations: (D1) Data is Yahoo adjusted closes
    (data/taa_prices.csv) vs the blog's EODHD prices; adjusted
    closes include dividends, the blog's treatment is unspecified.
    The panel carries all-NaN weekend rows and scattered single-day
    NaNs: per repo convention (strategy_200dmadefense.py) the
    all-NaN rows are dropped and rolling stats are computed on each
    ticker's valid closes only; a ticker with a missing close simply
    produces no signal that day. History is loaded from 2005-01-01
    so the 200-day SMA is warm by the Feb 2006 start.
    (D2) Execution is at the signal close exactly as the blog
    states ("buy at close, exit next close") — no t->t+1 lag, because
    the signal is defined on closes through t and the trade is at
    t's close. (D3) Sample Feb 2006–Oct 2026 (panel through
    2026-10-21; the blog ends Dec 2025). (D4) No transaction costs
    (the blog is also gross). (D5) FXE has a data gap on 2026-10-21
    in the panel (NaN) — that day simply produces no FXE signal.
  - SELECTION-BIAS FLAG (in-file, per the task brief — read this
    before trusting the headlines): the study was produced with
    ChatGPT/Claude assistance and the "best" specification was chosen
    by a parameter sweep of 600 backtests (MA length x down days x
    hold period), selecting on the MINIMUM Sharpe ratio across the
    six ETFs. The headlines below are the best-of-sweep outputs of
    an AI-assisted workflow, not an out-of-sample validation. Treat
    the 2-day/3-day choice as data-mined until confirmed on fresh
    data.
  - INCONSISTENCY FLAG: the page is inconsistent on the down-day
    count — the individual-ETF rule and Figure 1 say "3 day row of
    negative returns" while Table 1/Figure 1's caption say "2 Down
    Days"; the sweep's best is 2-day, and the RECOMMENDED spec is
    3-day. Both are built here as separate modes so the discrepancy
    is testable rather than resolved by fiat.
  - Validation (blog, Feb 2006–Dec 2025, dynamic EW, MA200):
    2-day spec: ~8.96% annualised, Sharpe 0.95, MaxDD -25.11%,
    invested <50% of days. Vol-targeted 2-day: 6.80% / 0.98 /
    -17.12% (realised vol 9.42% -> 6.96%). Recommended 3-day spec:
    MaxDD -13.69% vs -33.28% for EW buy-and-hold; 21% invested-day
    ratio; average win rate 58.5% across ETFs. 2->3 down days:
    Sharpe 0.95 -> 0.78, annual return -3.6pp, trade count halves
    (2,152 -> 1,030).

ALGORITHM INTUITION:
  A multi-day decline in an uptrending asset is usually a liquidity
  event — forced selling, de-risking models, leveraged-product
  mechanics — not a fundamental reassessment, so the path of least
  resistance is a snap-back. The 200-day filter is the switch: it
  turns the system off in bear markets, precisely when mean
  reversion fails. Diversifying across six weakly-correlated asset
  classes (equities, EM, Treasuries, FX, gold, commodities) turns
  a low-frequency single-asset edge (Sharpe 0.11–0.22 per ETF) into
  a portfolio edge (Sharpe ~0.95) because the pullbacks arrive on
  different days.

WHEN IT WORKS:
  Trend-interrupted, high-volatility regimes — the blog's strongest
  sub-period is 2021–2025 (Sharpe 1.25) — and crisis-and-recovery
  episodes, where pullbacks are sharp and the bounce is fast. The
  strategy is invested <50% of the time, so it works as a
  part-time overlay that harvests fear spikes.

WHEN IT DOESN'T:
  Smooth trending markets with no pullbacks (no signals, cash drag
  vs buy-and-hold). Sustained downtrends that the 200-day filter
  is slow to catch (the filter is a lagging regime classifier).
  The 2-day trigger is the most mined parameter in the study
  (600-backtest sweep) — its edge is the most likely to be
  overstated out of sample; the 3-day spec is more selective but
  fires half as often.

PAPER-UNIQUE ITEMS:
  - Universe: SPY, EEM, IEF, FXE, GLD, DBC (six ETFs, Feb 2006–).
  - Trend filter: close > 200-day simple moving average.
  - Trigger: last 2 (sweep-best) or 3 (recommended) daily returns
    negative.
  - Hold: 1 day — buy at the signal close, exit at the next close.
  - Dynamic EW: 100% / N_active across simultaneous signals.
  - Vol-targeted: position = 10% / 21-day annualised realised vol,
    total capped at 100%.
  - Blog sub-periods (recommended 3-day): positive Sharpe in all
    four 5-year blocks; weakest 2011–2015 (Sharpe 0.69), strongest
    2021–2025 (Sharpe 1.25); win rates >56% in every block.

DRAWDOWN ANATOMY (this build — observed Feb 2006-Oct 2026):
  - The system holds for one day only, so drawdowns come from
    clusters of failed bounces (several ETFs signalling on the same
    down days that keep falling) rather than from a single position.
    Observed: dyn_ew_2d MaxDD -24.26% (blog -25.11%),
    dyn_ew_3d -15.92% (blog -13.69%), voltarget_2d -17.42%
    (blog -17.12%), voltarget_3d -10.08%; EW buy-and-hold -33.41%
    (blog -33.28%). The 3-day spec halves the drawdown at the cost
    of ~60% fewer trades (1,466 vs 3,659 ETF-day signals) — the same
    trade-off the blog reports (2,152 -> 1,030 by the blog's
    portfolio-day count; ours counts ETF-day signals).
  Lesson: judge this on Sharpe / MaxDD / invested-day ratio, not
  CAGR alone — the strategy's claim is risk-adjusted efficiency
  while invested <50% of days (ours: 45.2% for 2-day, 21.9% for
  3-day, matching the blog's <50% / 21%), and the 2-day headline
  remains a best-of-600-sweep number even though an independent
  Yahoo-data reconstruction reproduces it closely.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row proposed at promotion,
    2026-10-31; the coordinator stages it — this file does not edit it).
  - Promotion context: Oct 31, 2026 post-split full-library run
    (data_as_of 2026-10-30, data/final_summary_report.csv, RUN
    COMPLETENESS 1683 ran / 0 omitted / 25 quarantined). NOTE: this
    strategy was sandbox-only during that run, so it has no row in
    that CSV; its numbers below are standalone validation, and the
    Oct 31, 2026 promotion smoke run is recorded in
    docs/specs/aipullback.md.
  - Strategy-specific: run `python3 strategy_aipullback.py`
    (per-mode CAGR/Sharpe/MaxDD + invested-day ratio + win rate).
  - Spec: docs/specs/aipullback.md.
  - Literature: docs/literature/quantpedia_aipullback_2026/
    (source.md + page-text capture; NO PDF — the blog page is a
    Quantpedia article, captured as text 2026-10-24).
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes;
    registered builder pull_taa_prices.py).

  - pandas 3 compatibility (2026-11-16): _signals() casts the filled
    signal column to bool explicitly (pandas 3 removed fillna's silent
    object->bool downcast; the object dtype otherwise propagated into
    the weights and made the runner's returns non-numeric).
    Semantics-preserving; no logic change.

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

import numpy as np
import pandas as pd

# Root-file anchoring (promotion fix, 2026-10-31): this file lives at the
# repo root, so the repo root IS this file's directory. The sandbox copy
# used dirname(dirname(_HERE)) because it lived in research/sandbox/;
# that double-dirname would resolve to the parent of the repo here and
# break imports, so it is NOT carried over.
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Data sources (declare-then-use; SELF_LOADING strategies are exempt in
# the runner, but the declaration is kept so ticker discovery is exact).
DATA_SOURCES = {
    "yahoo": ["SPY", "EEM", "IEF", "FXE", "GLD", "DBC"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

TICKERS = ["SPY", "EEM", "IEF", "FXE", "GLD", "DBC"]
START = "2006-02-01"
MA_LEN = 200
VOL_WINDOW = 21
VOL_TARGET = 0.10

MODE_REGISTRY = {
    "dyn_ew_2d": {"label": "Dynamic EW, MA200, 2 down days, 1d hold (sweep-best)", "down_days": 2, "sizing": "ew"},
    "dyn_ew_3d": {"label": "Dynamic EW, MA200, 3 down days, 1d hold (recommended)", "down_days": 3, "sizing": "ew"},
    "voltarget_2d": {"label": "Vol-targeted 10%, MA200, 2 down days", "down_days": 2, "sizing": "vol"},
    "voltarget_3d": {"label": "Vol-targeted 10%, MA200, 3 down days", "down_days": 3, "sizing": "vol"},
    "ew_bh": {"label": "EW buy-and-hold benchmark (6 ETFs)", "down_days": None, "sizing": "bh"},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AipullbackAlgo": ["dyn_ew_2d", "dyn_ew_3d", "voltarget_2d", "voltarget_3d", "ew_bh"]}

_CACHE = {}


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    # Linked cache (data/ensure_cache.py registry: taa_prices.csv ->
    # pull_taa_prices.py). No-op when the cache exists; builds it once
    # when missing instead of silently degrading. The explicit check
    # below keeps the fail-loudly behaviour if the build yields nothing.
    path = ensure_cache("taa_prices.csv")
    if path is None or not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[aipullback] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    # Load from 2005-01-01 so the 200-day SMA is warm by Feb 2006.
    # Repo convention (cf. strategy_200dmadefense.py): drop all-NaN
    # rows (weekends) and compute rolling stats on each ticker's
    # valid closes only; scattered single-day NaNs yield no signal
    # for that ETF on that day (conservative, no forward-fill).
    df = pd.read_csv(path, usecols=["Date"] + TICKERS, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df.loc["2005-01-01":]
    df = df[df.notna().any(axis=1)]
    _CACHE["px"] = df
    return df


def _signals(px, down_days):
    """Per-ETF entry signals (True on the signal close).

    Computed per ticker on its valid closes only (see _load)."""
    sig = pd.DataFrame(False, index=px.index, columns=px.columns)
    rets = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    for t in TICKERS:
        c = px[t].dropna()
        r = c.pct_change(fill_method=None)
        sma = c.rolling(MA_LEN).mean()
        neg = r < 0
        all_neg = neg.rolling(down_days).sum() == down_days
        s = (c > sma) & all_neg
        # pandas 3: fillna no longer downcasts the object dtype that
        # reindex produces, so cast explicitly — pandas 2 silently
        # downcast this to bool; an object column here poisons the
        # weights frame and the runner's returns with object dtype.
        sig[t] = s.reindex(px.index).fillna(False).astype(bool)
        rets[t] = r.reindex(px.index)
    return sig, rets


def compute_mode_returns(mode):
    """Daily strategy returns for one mode.

    Signal at close t -> position held from close t to close t+1
    (the blog's "buy at close, exit next close"); the return earned
    is the next day's close-to-close return. Dynamic EW re-weights
    daily over the active signals of day t.
    """
    cfg = MODE_REGISTRY[mode]
    px = _load()
    if cfg["sizing"] == "bh":
        rets = pd.DataFrame({t: px[t].dropna().pct_change(fill_method=None) for t in TICKERS})
        return rets.mean(axis=1).dropna().loc[START:]
    sig, rets = _signals(px, cfg["down_days"])
    next_ret = rets.shift(-1)  # return earned from close t to close t+1
    if cfg["sizing"] == "ew":
        n_active = sig.sum(axis=1)
        w = sig.div(n_active.replace(0, np.nan), axis=0).fillna(0.0)
    else:  # vol-targeted: 10% / 21d annualised realised vol, cap 100%
        vol = rets.rolling(VOL_WINDOW).std() * np.sqrt(252)
        size = VOL_TARGET / vol.replace(0, np.nan)
        w_raw = sig * size
        tot = w_raw.sum(axis=1)
        cap = tot.clip(upper=1.0)
        w = w_raw.div(tot.replace(0, np.nan), axis=0).mul(cap, axis=0)
        w = w.fillna(0.0)
    port = (w * next_ret).sum(axis=1)
    port = port.loc[START:]
    # invested-day ratio + win rate recorded as attrs (from START)
    w_s = w.loc[START:]
    sig_s = sig.loc[START:]
    nr_s = next_ret.loc[START:]
    invested = w_s.sum(axis=1) > 0
    port.attrs["invested_ratio"] = float(invested.mean())
    # per-trade win rate: each (ETF, day) signal is one 1-day trade
    tr = sig_s & invested.values[:, None]
    trade_rets = nr_s.where(tr).stack().dropna()
    port.attrs["n_trades"] = int(len(trade_rets))
    port.attrs["win_rate"] = float((trade_rets > 0).mean()) if len(trade_rets) else np.nan
    return port.dropna()


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    sharpe = s["Sharpe"]
    maxdd = s["MaxDD"]
    return {"n": int(len(r)), "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class AipullbackAlgo(Algo):
    """Algo-subclass wrapper. SELF_LOADING: loads its own daily panel
    (data/taa_prices.csv via ensure_cache) and ignores the runner panel;
    run() returns daily strategy returns directly (no B weights)."""

    SELF_LOADING = True

    def __init__(self, mode="dyn_ew_2d", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown aipullback mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return AipullbackAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("AipullbackResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (Nov 1 run: all 5 modes skipped
        # with AttributeError). These modes have no weights panel in the
        # runner's sense, so B/X carry the mode's own return series on a
        # single synthetic sleeve: runner returns then equal rets (its
        # day-0 row drops via shift, as for every strategy). SYNTH is a
        # representation, not a holding: turnover/tax stats derived from
        # constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        out.invested_ratio = rets.attrs.get("invested_ratio", np.nan)
        out.n_trades = rets.attrs.get("n_trades", 0)
        out.win_rate = rets.attrs.get("win_rate", np.nan)
        return out


def run_mode(mode):
    return AipullbackAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("AI PULLBACK — Quantpedia (2026), blog 19 Jun 2026 [6-ETF reconstruction]")
    print("Blog (Feb 2006-Dec 2025, dynamic EW MA200): 2-day 8.96%/0.95/-25.11%,")
    print("  invested <50% days; vol-targeted 6.80%/0.98/-17.12%; 3-day MaxDD -13.69%")
    print("  vs EW B&H -33.28%. SELECTION-BIAS FLAG: best-of-600-sweep, AI-assisted.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        extra = ""
        if mode != "ew_bh":
            extra = (
                f"  invested {res.invested_ratio * 100:4.1f}%  trades {res.n_trades:5d}  win {res.win_rate * 100:5.1f}%"
            )
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%{extra}"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
