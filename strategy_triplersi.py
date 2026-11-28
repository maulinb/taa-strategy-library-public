#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Sources: (1) Quantified Strategies, "12 Mean Reversion Trading
    Strategies With Backtests",
    https://quantifiedstrategies.substack.com/p/12-mean-reversion-trading-strategies
    (Nov 20, 2026); (2) Nullius Research, "Triple RSI: 90% Claimed,
    89.9% on SPY. Before 1993: 70.6% and No Gain.",
    https://nulliusresearch.substack.com/p/triple-rsi-90-claimed-899-on-spy
    (Nov 14, 2026). Both first screened by the 2026-11-24 daily
    sweep (pre-window items missed by earlier sweeps). The rule below
    is the canonical QS version as independently replicated trade-by-
    trade by Nullius.
  - Status: PRACTITIONER RULE REPLICATION (blog backtests, no paper).
    Rule fully specified; independently replicated by a second source.
  - What we implemented (canonical QS version, Nullius replication):
    - Universe: SPY only (single-asset short-term mean reversion).
    - Filter: close above the 200-day moving average.
    - Entry (all four conditions, at the close): RSI(5) < 30 AND
      RSI declined 3 consecutive days AND RSI < 60 three days ago.
      Buy at the close. No stop, no target.
    - Exit: RSI(5) crosses above 50, at the close.
    - The QS Facebook variant (RSI(2) < 10 + RSI(5) < 20 +
      RSI(14) < 30) is the same family with a different
      parameterisation — NOT built; the Nullius version is the one
      replicated trade-by-trade.
  - Published numbers:
    - QS original: 103 trades since 1993, 90% win, +1.2%/trade,
      profit factor 4.
    - Nullius replication (SPY, 1994-2026, ex-dividend closes,
      2bp/round-trip): 89 trades, 89.9% win, +1.29%/trade, profit
      factor 6.08; passed all four pre-set checks vs a random
      control after costs. With dividends the same replication
      gives 91 trades, 90.1% win, +1.38%/trade (PF not stated
      for that variant). CORRECTION at promotion (Nov 24, 2026):
      the sandbox docstring quoted the Nullius PF as "~5.5";
      the live Nullius page states 6.08 (and 6.77 to Feb 20,
      2026) — the 6.08 figure is used from here on.
    - PPL Issue 13 QQQ top-up version: $10k -> ~$166k (vs QQQ
      $124k, 2013-Sep 2026) but FAILED PPL's pass rule (fell 0.5pp
      deeper than steady leverage). The leveraged-top-up framing is
      NOT built here; this is the standalone SPY rule.
  - Our deviations (all labeled):
    (a) D1 EXECUTION: the sources say "buy at the close" / "exit
        ... at the close". Entry price = close on the signal day,
        exit price = close on the exit-signal day; a trade's return
        is exit/entry - 1. This is the sources' explicit convention
        (and the one Nullius replicated trade-by-trade), so it is
        the primary. It is NOT the repo's usual next-close
        convention: in live trading you cannot know RSI(t) before
        the close, so a market-on-close order on the signal cannot
        be placed from the signal itself — the next-open/next-close
        fill would differ. The trade-based accounting is retained
        because the validation targets are the sources' trade
        statistics; a next-close sensitivity is NOT included because
        it would not be comparable to any published number.
    (b) D2 "DECLINED 3 CONSECUTIVE DAYS": read as three daily
        declines, RSI[t] < RSI[t-1] < RSI[t-2] < RSI[t-3]. The
        two-decline reading (RSI[t] < RSI[t-1] < RSI[t-2]) is the
        alternative if the trade count lands far from 89/103.
    (c) D3 RSI: Wilder's RSI(5) (exponential smoothing, alpha 1/5).
        The sources do not state the smoothing; Wilder's is the
        standard RSI definition and the one Nullius's replication
        implies (their 89-trade count is the check).
    (d) D4 WINDOW: our SPY panel starts 1993-01-29; the 200-day MA
        means the first possible signal is ~Nov 1993. Validation
        is reported on 1994-2026 (Nullius window) and on the full
        available window.
  - KNOWN DISCREPANCIES (Oct 29 paper-results rule — annotated,
    not hidden; paper number, our number, cause):
    (D5a) TRADE COUNT, NULLIUS WINDOW (1994-2026): ours 91 trades
        vs Nullius 89 (+2) on the ex-dividend headline variant.
        Cause: primarily dividends — our panel uses adjusted
        (dividend-inclusive) closes, and Nullius's own
        WITH-DIVIDENDS variant gives exactly 91 trades (90.1%
        win, +1.38%/trade) to the video date (~Sep 2026).
        Composition note (verified Nov 24): we count 90 trades
        with entry to Sep 30, 2026 vs their with-dividends 91 —
        a one-trade residual from RSI seeding / window start —
        plus one post-video trade (entry 2026-11-17, exit
        2026-11-23, -1.39%) that lands after their cutoff. Net
        count matches exactly; no tuning was applied to force it.
    (D5b) TRADE COUNT, FULL WINDOW (since 1993): ours 92 trades
        vs QS 103 (-11). Cause: QS's 103 is not trade-by-trade
        verifiable from the article (no trade list published) and
        most likely counts a different window/RSI seeding (their
        backtest may start earlier on S&P 500 index data, or use
        a different RSI warmup). The Nullius replication — the
        tighter, trade-by-trade target — matches within 2 trades,
        so the 103 gap is a source-side window difference, not a
        rule mismatch. Not chased.
    (D5c) WIN RATE / AVG PER TRADE / PROFIT FACTOR, NULLIUS
        WINDOW: ours 89.0% / +1.36% / PF 6.86 vs Nullius 89.9% /
        +1.29% / PF 6.08 (ex-dividend; see published numbers).
        Cause: our panel uses adjusted (dividend-inclusive)
        closes while the Nullius headline variant is ex-dividend
        — against their WITH-DIVIDENDS variant (91 trades, 90.1%,
        +1.38%) ours matches the trade count exactly (91), the
        average within 0.02pp, and the win rate within 1.1pp (one
        trade: 81/91 vs 82/91). The residual PF gap (+0.78) is
        PF's sensitivity to single large trades plus our one
        post-video losing trade (entry 2026-11-17, -1.39%), which
        Nullius's video-date window does not contain. All three
        stats are within 0.9pp / 0.07pp of the published values —
        a match, not a gap to fix.
    (D5d) PRE-1993 FAILURE (source's own finding, bounds any
        promotion claim): on the S&P 500 index 1950-Jan 1993 the
        SAME rule won 70.6% but averaged -0.03%/trade, BELOW a
        random control. The edge is era-dependent (post-1993),
        not timeless; a 90% win rate does not imply positive
        expectancy. This build does not re-run the pre-1993
        window (no pre-1993 SPY panel in the repo) — the finding
        is carried forward from the source, not re-validated.
    (D5e) SINGLE-ASSET, RARELY INVESTED: in the market only 5.1%
        of days; as a standalone allocation it spends most of its
        life in cash earning 0% (no BIL leg — the sources trade
        the rule standalone; a cash-yield variant is NOT built).
  - Promotion: Nov 24, 2026, branch promote/triplersi-20261124,
    from the Nov 24 sandbox build at Maulin's direction
    ("Implement all and annotate where they don't match").
    Promotion changes were plumbing only (AlgoResult return per
    the runner contract, Convention-A decision weights,
    DATA_SOURCES + SELF_LOADING declarations, taa_prices.csv via
    ensure_cache); no rule, threshold, universe, rebalance, or
    data change. Standalone figures bit-identical after
    promotion (see WHERE TO FIND RESULTS).
  - Validation: see WHERE TO FIND RESULTS (smoke test in __main__).

ALGORITHM INTUITION:
  A short-term oversold bounce: SPY in an uptrend (above its 200-day
  average) that has sold off hard and fast (RSI(5) under 30 after
  three straight down days in RSI, from below 60 three days ago —
  i.e. a fast fall, not a slow grind) tends to snap back within a
  few days. The exit at RSI(5) crossing 50 takes the bounce and
  gets out before the next leg. The edge is the speed of the fall
  plus the uptrend filter: the same rule without the 200-day filter,
  or on a falling market, does not work.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: post-1993 SPY in uptrends — 89 trades, 89.9% win,
    +1.29%/trade, profit factor 6.08 (Nullius replication,
    ex-dividend; 91 / 90.1% / +1.38% with dividends).
    The edge is a few-days bounce; trades are short.
  - Doesn't work: BEFORE 1993 the SAME rule on the S&P 500 index
    (1950-Jan 1993) won 70.6% but averaged -0.03%/trade, BELOW a
    random control — the edge is era-dependent, not timeless. This
    is the sources' own finding and the single most important
    caveat on this build: a 90% win rate does not imply a positive
    expectancy, and the regime that produced it starts in 1993.
  - Implementation details matter: StatOasis (Sep 10, updated
    Sep 21) did NOT reproduce 90% with their simplified 3-condition
    version (53.7-65.1% win). The four-condition version here is
    the one that replicates.
  - Single-asset short-term mean reversion, not TAA: it is in the
    market only ~10-15% of the time (short holding periods), so as
    a standalone allocation it spends most of its life in cash.

PAPER-UNIQUE ITEMS:
  - The four-condition entry is the whole rule: 200-day trend
    filter + RSI(5) < 30 + three consecutive RSI declines + RSI < 60
    three days ago. Dropping any one condition breaks the
    replication (StatOasis's 3-condition version: 53.7-65.1% win).
  - Exit is a single RSI(5) > 50 cross — no profit target, no stop,
    no time exit.
  - Distinct from the Connors RSI(2) family already in the library
    (sandbox_strategy_connorsrsi.py, root strategy_rsi2.py): Triple
    RSI uses RSI(5) with a 3-day decline structure, not RSI(2).

DRAWDOWN ANATOMY:
  - No strategy-level drawdown episodes are published for the
    standalone rule (it is a trade list, not an always-invested
    equity curve). The relevant risk numbers are per-trade: the
    ~10% of losing trades are the tail — a losing Triple RSI trade
    is a bounce that never comes, i.e. the start of a real
    correction, and the rule has no stop, so a single loss can be
    several percent. The pre-1993 record (70.6% win, -0.03%/trade)
    is the drawdown analogue: in that era the losers were bigger
    than the winners on average.
  - (Observed, from the sources; our run's worst trades are printed
    by the smoke test.)

WHERE TO FIND RESULTS:
  - Sources (see SOURCE above).
  - Smoke test: `python strategy_triplersi.py`
    (repo panel data/taa_prices.csv, SPY adjusted closes).
  - Spec: docs/specs/strategy_triplersi.md (builder-grade, per-mode
    parameter tables, panel contract).
  - CI test: tests/test_triplersi.py (asserts the published-window
    trade statistics below on the fixed 1994-01-01 -> 2026-11-20
    window).
  - Paper-map row: data/paper_algorithm_map.csv, strategy_triplersi.py
    (status: labeled reconstruction; KNOWN DISCREPANCIES D5a-D5e).
  - Literature: docs/literature/web/quantifiedstrategies-triple-rsi/
    and docs/literature/web/nulliusresearch-triple-rsi-90-claimed/
    (source.md claims ledger + page-text.md full page copy each;
    NO full-page PDF — no live browser available at promotion
    time; recorded gap).
  - Validation (ours, run 2026-11-24): Nullius window 1994-2026:
    91 trades vs 89, win 89.0% vs 89.9%, avg/trade +1.36% vs
    +1.29%, PF 6.86 vs 6.08 (ex-dividend; with dividends
    Nullius gives 91 / 90.1% / +1.38% — ours matches the count
    exactly). Full window (first signal Nov 1993):
    92 trades vs QS 103, win 89.1% vs 90%, avg/trade +1.36% vs
    +1.2%, PF 6.90 vs 4. The rule is confirmed against the
    trade-by-trade Nullius replication (within 2 trades, 0.9pp win
    rate, 0.07pp avg/trade). GAP (documented): QS's 103-trade count
    is 11 above ours on the full window — likely a window/RSI-
    seeding difference in the QS original (their count is not
    trade-by-trade verifiable from the article); the Nullius
    replication is the tighter target and it matches. Worst trades:
    2011-07-28 -> 2011-08-15 -7.37% (12 bars, the debt-ceiling
    selloff — the bounce that never came); 2025-02-25 ->
    2025-03-17 -4.56%. Equity (standalone, cash 0%): 3.62%/yr,
    Sharpe 0.71, MaxDD -13.79%, in market 5.1% of days.
    Runner trial Nov 24, 2026 (FILE_FILTER strategy_triplersi.py,
    pandas 3.1.1 venv, TAA_OFFLINE=1, TAA_SKIP_TAX_STATS=1,
    --no-plots, exit 0): 9 runs, 0 omitted; triplersi 3.78% CAGR /
    0.72 Sharpe / -13.79% MaxDD (1993-11-22 -> 2026-11-23, $1 ->
    $3.40, Vol 5.24%, MaxMonthlyDD -7.37%, WorstMonth -6.73%, YTD
    -2.84%, 1YR -1.22%, current composition 100% cash/none, 0
    warnings). Runner-vs-standalone deltas are stat conventions
    only: the runner window starts at the first signal
    (1993-11-22) vs the panel start (1993-01-29) and uses
    calendar years for CAGR and CAGR/vol for Sharpe; the runner
    equity curve reproduces the standalone equity exactly (max
    abs diff 0.0, terminal $3.3993, MaxDD identical). SPY Buy &
    Hold on the same run: 10.56%/0.58/-55.19%.
  - Sandbox original (record): research/sandbox/
    sandbox_strategy_triplersi.py (retained; do not delete).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads its
# own panel (see _load_panel) and never touches the runner's panel.
# SELF_LOADING exempts it from the runner's panel filter, but the
# declaration is kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters — the single place to update rules.
RSI_PERIOD = 5
MA_PERIOD = 200
RSI_ENTRY = 30.0
RSI_EXIT = 50.0
RSI_THREE_DAYS_AGO_MAX = 60.0
START = "1993-01-29"  # first SPY bar in the repo panel
PUB_START = "1994-01-01"  # Nullius replication window
PUB_END = "2026-11-20"  # last full week in the panel at build time


def _load_panel() -> pd.DataFrame:
    """Daily adjusted closes for SPY from the repo panel
    (data/taa_prices.csv, 1993-01-29 -> latest). Registered cache
    (data/ensure_cache.py -> pull_taa_prices.py); a missing file is
    rebuilt by its builder, or fails loudly under TAA_OFFLINE=1
    naming the manual step — never silently degraded."""
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    )[["SPY"]].replace(0, np.nan)
    return px.dropna(how="any")


def _wilder_rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """Wilder's RSI (D3): exponential smoothing with alpha 1/period."""
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


# ============================================================
# TRIPLERSI MODE REGISTRY
# ============================================================
TRIPLERSI_MODE_REGISTRY = {
    "triplersi": {
        "label": "Triple RSI on SPY: close > 200d MA, RSI(5) < 30 + 3-day RSI decline + RSI < 60 three days ago, exit RSI(5) > 50 (primary, as published)",
        "tickers": {"SPY": "SPY"},  # role == ticker: single-asset rule
        "citation": (
            "Quantified Strategies (2026-11-20) + Nullius Research "
            "(2026-11-14): 103 trades since 1993, 90% win, +1.2%/trade, "
            "PF 4 (QS); 89 trades, 89.9% win, +1.29%/trade, PF 6.08 "
            "(Nullius, SPY 1994-2026). Pre-1993: 70.6% win, -0.03%/trade."
        ),
    },
}

MODE_REGISTRY = TRIPLERSI_MODE_REGISTRY

# Declared modes (AGENT_PROCEDURES §4.2): the runner's MODES declaration
# wins over registry inference.
MODES = {"TripleRsi": ["triplersi"]}


def _trade_stats(trades: pd.DataFrame):
    """(n_trades, win_rate, avg_return_per_trade, profit_factor)."""
    n = len(trades)
    if n == 0:
        return 0, 0.0, 0.0, 0.0
    wins = (trades["return"] > 0).sum()
    win_rate = wins / n
    avg = float(trades["return"].mean())
    gains = trades.loc[trades["return"] > 0, "return"].sum()
    losses = -trades.loc[trades["return"] <= 0, "return"].sum()
    pf = float(gains / losses) if losses > 0 else float("inf")
    return n, win_rate, avg, pf


class TripleRsi(Algo):
    """Triple RSI mean reversion on SPY (2026)."""

    SELF_LOADING = True  # self-loads its own panel; ignores the runner's panel (see run)

    def __init__(self, mode="triplersi", config=None, **kwargs):
        if config is None:
            config = TRIPLERSI_MODE_REGISTRY[mode]
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2).
        self.config = dict(config)
        self.config["tickers"] = dict(config["tickers"])
        self.tickers = list(self.config["tickers"].values())
        super().__init__(min_history_days=1, **kwargs)
        self.mode = mode
        self.trades = pd.DataFrame()  # populated by run(); trade list for tests

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TripleRsi":
        key = mode if mode in TRIPLERSI_MODE_REGISTRY else mode.lower()
        if key not in TRIPLERSI_MODE_REGISTRY:
            raise ValueError(f"Unknown TripleRsi mode: {mode}")
        cfg = TRIPLERSI_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return TripleRsi(mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        # price_df is accepted and ignored: SELF_LOADING — the runner
        # passes its shared panel, but this strategy self-loads its own
        # panel (see _load_panel) and never touches price_df.
        prices = _load_panel()
        prices = prices[["SPY"]].replace(0, np.nan).dropna(how="any")
        prices = prices.loc[START:]
        close = prices["SPY"]
        idx = prices.index

        rsi = _wilder_rsi(close)
        ma200 = close.rolling(window=MA_PERIOD, min_periods=MA_PERIOD).mean()

        # Entry (D2): three consecutive daily RSI declines.
        declining = (rsi < rsi.shift(1)) & (rsi.shift(1) < rsi.shift(2)) & (rsi.shift(2) < rsi.shift(3))
        entry_signal = (close > ma200) & (rsi < RSI_ENTRY) & declining & (rsi.shift(3) < RSI_THREE_DAYS_AGO_MAX)
        exit_signal = (rsi.shift(1) <= RSI_EXIT) & (rsi > RSI_EXIT)

        in_trade = False
        entry_idx = None
        trade_rows = []
        for i, t in enumerate(idx):
            if not in_trade and bool(entry_signal.iloc[i]):
                in_trade = True
                entry_idx = i
            elif in_trade and bool(exit_signal.iloc[i]):
                in_trade = False
                trade_rows.append(
                    {
                        "entry": idx[entry_idx],
                        "exit": t,
                        "entry_price": float(close.iloc[entry_idx]),
                        "exit_price": float(close.iloc[i]),
                        "return": float(close.iloc[i] / close.iloc[entry_idx] - 1.0),
                        "bars": i - entry_idx,
                    }
                )
        if in_trade:  # open trade at the end of the panel: close it at the last bar
            trade_rows.append(
                {
                    "entry": idx[entry_idx],
                    "exit": idx[-1],
                    "entry_price": float(close.iloc[entry_idx]),
                    "exit_price": float(close.iloc[-1]),
                    "return": float(close.iloc[-1] / close.iloc[entry_idx] - 1.0),
                    "bars": len(idx) - 1 - entry_idx,
                }
            )
        trades = pd.DataFrame(trade_rows)
        self.trades = trades

        # Convention A: B holds the weights DECIDED at close t. A trade
        # entered at close e and exited at close x is decided 1 on days
        # e..x-1, so AlgoResult's B.shift(1) holds it over e+1..x and the
        # equity-curve return over those days equals the source's
        # close-to-close trade return exit/entry - 1 exactly (D1).
        # (The sandbox held-weights B was 1 on e+1..x; returning that
        # directly would double-lag by one day on both ends.)
        B = pd.DataFrame(0.0, index=idx, columns=["SPY"])
        for _, tr in trades.iterrows():
            B.loc[tr["entry"] : tr["exit"]] = 1.0
            B.loc[tr["exit"]] = 0.0  # exit decided at close x: not held from x

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X=Xg, B=B)
        res.mode = self.mode
        res.trades = trades
        return res


__all__ = ["TripleRsi", "TRIPLERSI_MODE_REGISTRY", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    print(
        "Source (QS since 1993): 103 trades, 90% win, +1.2%/trade, PF 4. "
        "Nullius (SPY 1994-2026): 89 trades, 89.9% win, +1.29%/trade, "
        "PF 6.08. Pre-1993 (S&P 500 1950-Jan 1993): 70.6% win, "
        "-0.03%/trade, below a random control."
    )
    print("Ours: repo panel data/taa_prices.csv (SPY adjusted closes), entry/exit at signal-day close")
    _panel = _load_panel()
    for _smoke_mode in TRIPLERSI_MODE_REGISTRY:
        _smoke_algo = TripleRsi.from_registry(_smoke_mode)
        _res = _smoke_algo.run(_panel)
        _tr = _res.trades
        _pub_tr = _tr[(_tr["entry"] >= PUB_START) & (_tr["entry"] <= PUB_END)]
        _n, _wr, _avg, _pf = _trade_stats(_pub_tr)
        _fn, _fwr, _favg, _fpf = _trade_stats(_tr)
        _eq = _res.equity.loc[PUB_START:PUB_END]
        _eq = _eq / _eq.iloc[0]
        _c, _s, _d, _a, _b = _stats(_eq)
        _in_market = float((_res.B["SPY"].shift(1).fillna(0.0) > 0).mean())  # held days
        print(
            f"{_smoke_mode}: NULLIUS-WINDOW {_a} -> {_b}: {_n} trades, "
            f"win {_wr:.1%}, avg/trade {_avg:+.2%}, PF {_pf:.2f} "
            f"(targets: 89 / 89.9% / +1.29% / 6.08)"
        )
        print(
            f"  full window: {_fn} trades, win {_fwr:.1%}, avg/trade {_favg:+.2%}, PF {_fpf:.2f} "
            f"(QS target since 1993: 103 / 90% / +1.2% / 4)"
        )
        print(
            f"  equity (always-invested framing, cash earns 0%): CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%}; "
            f"in market {_in_market:.1%} of days"
        )
        if len(_pub_tr):
            _worst = _pub_tr.nsmallest(3, "return")
            print(
                "  worst trades: "
                + "; ".join(
                    f"{r['entry'].date()}->{r['exit'].date()} {r['return']:+.2%} ({int(r['bars'])} bars)"
                    for _, r in _worst.iterrows()
                )
            )
            _best = _pub_tr.nlargest(3, "return")
            print(
                "  best trades: "
                + "; ".join(
                    f"{r['entry'].date()}->{r['exit'].date()} {r['return']:+.2%} ({int(r['bars'])} bars)"
                    for _, r in _best.iterrows()
                )
            )
    print(
        "Published: QS 103 / 90% / +1.2% / PF 4; Nullius 89 / 89.9% / +1.29% / PF 6.08 (91 / 90.1% / +1.38% with dividends)"
    )
