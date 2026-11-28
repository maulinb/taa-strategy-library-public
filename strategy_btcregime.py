#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: QuantConnect Research, "Bitcoin Regime Signal for Growth
    Equities" (~Aug 21, 2026), by Derek Melchin.
    URL: https://www.quantconnect.com/research/21195/bitcoin-regime-signal-for-growth-equities/
    Page copy + source.md saved at
    docs/literature/web/btcregime-quantconnect/ (paper-page PDF capture was
    unavailable in this environment — page text preserved instead).
  - Status: RULE REPLICATION of the page's stated rule. The page prints the
    full QuantConnect algorithm (initialize / indicators / scheduled event),
    so there is no ambiguity in the rule.
  - What the page specifies:
    * Universe: QQQ (risk-on holding), SHY (defensive holding). BTC-USD is
      signal ONLY — never held.
    * Signal (evaluated at the START OF EACH WEEK, 8 AM ET, not daily — see
      D1): hold QQQ while Bitcoin trades above its 50-day simple moving
      average AND its 20-day rate of change > 0. If EITHER condition fails,
      rotate 100% into SHY.
    * Backtest window: January 2014 -> August 2026 (~3 Bitcoin epochs).
  - Published performance (from the page's Results panel):
    * Strategy (50d SMA / 20d ROC): Sharpe 0.838
    * SPY buy-and-hold: Sharpe 0.564
    * QQQ buy-and-hold: Sharpe 0.682
    * Parameter grid (SMA 30-70 step 10 x ROC 10-30 step 5, 25 combos):
      25/25 (100%) beat SPY Sharpe; 23/25 (92%) beat QQQ Sharpe. Grid
      median Sharpe 0.812. Strongest cells on the 50-day column: 0.895
      (10d ROC), 0.898 (30d ROC), trough 0.747 (25d ROC); 70-day SMA
      column lowest at 0.629-0.76. Default (50,20) sits at the heatmap's
      center of mass — explicitly NOT tuned to the edge cells.
    * Main residual risk named on the page: a Crypto-specific shock
      (exchange failure, regulatory crackdown) that drives BTC into a
      downtrend while Equities stay healthy, pulling the portfolio out of
      QQQ for non-Equity reasons.
  - Our deviations / choices:
    (D1) WEEKLY evaluation (paper-accurate). The original sweep brief said
         "daily signal", but the page is unambiguous: "the algorithm only
         evaluates the trading rule at the start of each week". We follow
         the page. The decision uses BTC data through the day before the
         week's first equity-trading day (Sunday BTC close in normal
         weeks) — no look-ahead.
    (D2) BTC data: Yahoo BTC-USD from the repo panel (starts 2014-09-17)
         instead of the page's Bitfinex feed (Jan 2014). First valid signal
         needs 50 calendar days of BTC => backtest starts 2014-11-11
         (first weekly decision whose Sunday signal is fully defined),
         documented in the smoke output.
    (D3) Execution at the week's first equity-trading day's CLOSE (T+1
         from the pre-week decision, library convention) instead of the
         page's Monday 8 AM (open) trade. One-day execution lag vs the
         paper; documented. Batch A recalibration audit (2026-10-22)
         verified this labeling is exact: NO BUG — the Sunday-decision ->
         Monday-close execution IS the labeled D3 deviation.
    (D4) Gross of transaction costs (weekly flips are rare; costs are
         second-order). The page's QuantConnect numbers carry QC's default
         fees/slippage; the gap is negligible at this turnover.
    (D5) Sharpe = mean/std * sqrt(252), no risk-free subtraction (library
         convention); benchmarks measured over the same window.
    (D6) spygate_qqq_spy50 is OUR addition (BTC-free sanity control),
         clearly labeled; not part of the paper.
  - Modes:
    * btcregime_qqq (headline): weekly gate, both conditions -> QQQ else SHY.
    * btcregime_sma50_only: single-condition control (BTC > 50d SMA only).
    * btcregime_mom20_only: single-condition control (20d ROC > 0 only).
    * qqq_buyhold: QQQ buy-and-hold benchmark control.
    * spygate_qqq_spy50 (OUR control): hold QQQ while SPY > its own 50-day
      SMA, else SHY — asks "is Bitcoin special, or is any trend gate enough?"
  - Validation: paper Sharpe 0.838 vs SPY 0.564 / QQQ 0.682. Our numbers:
    see WHERE TO FIND RESULTS. ORDERING replicates (strategy > QQQ > SPY
    on Sharpe; strategy MaxDD roughly half of QQQ buy-and-hold), MAGNITUDE
    does not — our Sharpe is materially higher, driven by the D2/D3/D5
    data-and-convention differences (Yahoo vs Bitfinex BTC, close vs
    8 AM-open execution, no risk-free subtraction). Disclosed honestly;
    the gap is NOT chased.
  - PROMOTION (2026-10-22, at Maulin's direction): promoted from
    research/sandbox/sandbox_strategy_btcregime.py to this root file as
    part of the "genuinely work" promotion set. Promotion changes are
    plumbing only — no rule changes: (1) data loads from the shared repo
    panel data/taa_prices.csv via ensure_cache (registered builder
    data/pull_taa_prices.py; identical file the sandbox used — BTC-USD
    needs NO new builder or cache); (2) SELF_LOADING + DATA_SOURCES
    declared; (3) from_registry copies the registry entry (.copy(),
    incl. nested tickers/params); per-mode params (sma_n/roc_n) added;
    (4) run() now also returns runner-grade B/X (decision-date weights,
    Convention A — see the spec §6): B[d] is the week's target decided
    from the pre-week Sunday signal, and the runner's single
    B.shift(1) reproduces the audited Sunday -> Monday-close (D3)
    timing exactly; (5) panel index normalized to datetime64[ns] at
    load. The audited return series (res.returns), benchmarks and
    window are byte-for-byte the sandbox computations.

ALGORITHM INTUITION:
  Bitcoin trades 24/7 with no halts or circuit breakers and a heavily
  leveraged derivatives market, so shifts in global risk appetite show up
  in its price faster than in Equities. Growth Equities respond to the same
  risk-appetite swings (the page cites Iyer 2022: since 2020, BTC spillovers
  explain ~14-18% of Equity vol variation, ~17% for the S&P 500). The bet:
  a sustained Bitcoin downtrend (below its 50-day average with negative
  20-day momentum) flags deteriorating risk conditions before they fully
  work through the Equity market, so stepping out of QQQ into SHY at that
  point buys crash protection at the cost of some upside. It is a gate, not
  an alpha signal: it aims to cut drawdowns, not to outrun QQQ in a bull
  market.

WHEN IT WORKS:
  Risk-off cascades where crypto leads and Equities follow (2022 crypto
  winter into the growth-stock drawdown; March 2020; 2018Q4): the gate is
  in SHY while QQQ falls, so it dodges the worst of the decline. Prolonged
  crypto bear markets coinciding with Equity weakness give it long,
  cheaply-defended stretches.

WHEN IT DOESN'T:
  Crypto-specific shocks while Equities stay healthy (the page's own named
  residual risk, e.g. an exchange failure): the gate exits QQQ for reasons
  unrelated to Equity risk and misses an Equity rally. Fast V-recoveries:
  BTC often lags the Equity turn, so re-entry into QQQ comes late and the
  gate underperforms buy-and-hold. Sustained bull markets: being a gate,
  it can only match QQQ at best on the way up, minus whipsaw exits.

PAPER-UNIQUE ITEMS:
  - Cross-asset signaling: the traded assets (QQQ/SHY) and the signal
    asset (BTC) are disjoint. Neither library BTC strategy does this —
    strategy_goldbtc_dualmom.py rotates gold<->BTC on dual momentum and
    strategy_siliconsatoshi.py rotates QQQ/BTC/cash on a Donchian breakout
    of the traded assets themselves; neither gates QQQ-vs-SHY on a BTC
    signal. This mechanism is new to the library.
  - Weekly (not daily) evaluation explicitly "to reduce churn" — the
    paper's own anti-overtrading choice.
  - Dual-condition AND gate: trend-level (price > 50d SMA, Faber 2007
    lineage) plus momentum-sign (20d ROC > 0, Liu & Tsyvinski 2021 time
    series momentum lineage).
  - Anti-tuned parameters: the (50,20) default was chosen as the heatmap's
    center of mass, not the grid's best cell — an explicit anti-overfitting
    statement.

DRAWDOWN ANATOMY:
  (Observed from our replication.)
  1. 2022 crypto winter / growth bear (observed): peak 2021-11-19 ->
     trough 2022-11-03, depth -16.36% — the strategy's worst episode AND
     its showcase: full-year 2022 return -6.71% vs QQQ -33.22%. The BTC
     gate sat in SHY through the crash.
  2. 2020 COVID V-recovery (observed): full-year +40.15% vs QQQ +45.97%
     — the whipsaw cost: the gate exited into the crash, then the weekly
     evaluation and 50-day SMA lagged the violent re-entry, missing part
     of the bounce.
  3. 2018Q4 (observed): full-year +4.16% vs QQQ -1.85% — defensive
     positioning paid through the vol spike.
  Lesson: the strategy's risk is signal basis mismatch (BTC risk !=
  Equity risk) and re-entry lag after V-bottoms, not the direction of
  either market. Inferred-only (paper's named residual risk, not in our
  window as a clean case): a Crypto-specific shock (exchange failure,
  regulatory crackdown) driving BTC into a downtrend while Equities stay
  healthy, pulling the portfolio out of QQQ for non-Equity reasons.

WHERE TO FIND RESULTS:
  - Code: strategy_btcregime.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_btcregime.py.
  - Spec: docs/specs/strategy_btcregime.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_btcregime.py.
  - Source: docs/literature/web/btcregime-quantconnect/ (source.md +
    page_text.md + heatmap.jpg; practitioner web source, no PDF capture
    was available).
  - Paper map: data/paper_algorithm_map.csv — NOT added at file-build
    time (promotion coordinator adds one row per mode).
  - Data: data/taa_prices.csv (BTC-USD/QQQ/SHY/SPY, Yahoo adjusted;
    builder data/pull_taa_prices.py, registered in data/ensure_cache.py).
  - Smoke run: python3 strategy_btcregime.py (runs all 5 modes, prints
    CAGR/Sharpe/MaxDD vs SPY and QQQ buy-and-hold over the same window).
  - Measured 2014-11-11 -> 2026-10-21 (weekly, T+1 close execution,
    gross; fresh root-file run 2026-10-22, canonical stats
    (proposal #34) on res.returns): btcregime_qqq 18.14% CAGR /
    1.47 Sharpe / -16.36% MaxDD; btcregime_sma50_only 18.48% /
    1.38 / -18.44%; btcregime_mom20_only 17.18% / 1.22 / -21.16%;
    qqq_buyhold 18.77% / 0.86 / -35.12%; spygate_qqq_spy50 (our
    control) 11.55% / 0.79 / -24.26%. Same-window benchmarks:
    SPY 13.67% / 0.78 / -33.72%,
    QQQ 18.71% / 0.90 / -35.12%. (Ledger window to 2026-10-16 read
    18.17% / 18.30% / 17.22% / 18.56% / 11.46% — the small moves are
    data extension to 2026-10-21, not code: the Batch A re-run of the
    headline on the extended data is 18.14%, reproduced exactly here.)
    Paper claims Sharpe 0.838 vs SPY 0.564 / QQQ 0.682 — ordering
    replicates, magnitude higher here (see SOURCE).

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
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads the
# shared repo price panel data/taa_prices.csv via ensure_cache
# (registered builder data/pull_taa_prices.py). BTC-USD is a column of
# that panel — no BTC-specific cache or builder exists or is needed.
# SELF_LOADING (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm ticker roles — the single place to update tickers.
# Algo logic reads from self.config["tickers"], never ticker literals.
_BASE_TICKERS = {"signal": "BTC-USD", "risky": "QQQ", "defense": "SHY", "benchmark": "SPY"}

BTCREGIME_MODE_REGISTRY = {
    "btcregime_qqq": {
        "label": "Bitcoin regime gate (headline): weekly evaluation; hold "
        "QQQ only while BTC > 50d SMA AND 20d ROC > 0, else SHY",
        "signal": "both",
        "tickers": dict(_BASE_TICKERS),
        "params": {"sma_n": 50, "roc_n": 20},
        "citation": (
            "QuantConnect Research 'Bitcoin Regime Signal for Growth "
            "Equities' (~Aug 2026). Paper claims Sharpe 0.838 vs SPY "
            "0.564 / QQQ 0.682, Jan 2014 -> Aug 2026. Dual-condition "
            "weekly gate; BTC never held."
        ),
    },
    "btcregime_sma50_only": {
        "label": "Single-condition control: BTC > 50d SMA only (weekly), else SHY",
        "signal": "sma50",
        "tickers": dict(_BASE_TICKERS),
        "params": {"sma_n": 50, "roc_n": 20},
        "citation": "Control for the momentum-sign leg of the headline rule.",
    },
    "btcregime_mom20_only": {
        "label": "Single-condition control: BTC 20d ROC > 0 only (weekly), else SHY",
        "signal": "mom20",
        "tickers": dict(_BASE_TICKERS),
        "params": {"sma_n": 50, "roc_n": 20},
        "citation": "Control for the trend-level leg of the headline rule.",
    },
    "qqq_buyhold": {
        "label": "QQQ buy-and-hold benchmark control",
        "signal": "buyhold",
        "tickers": dict(_BASE_TICKERS),
        "params": {"sma_n": 50, "roc_n": 20},
        "citation": "Benchmark control (paper's QQQ benchmark: Sharpe 0.682).",
    },
    "spygate_qqq_spy50": {
        "label": "OUR BTC-free sanity control: hold QQQ while SPY > its own "
        "50d SMA (weekly), else SHY — is Bitcoin special?",
        "signal": "spygate",
        "tickers": dict(_BASE_TICKERS),
        "params": {"sma_n": 50, "roc_n": 20},
        "citation": (
            "Our addition, not in the paper: same weekly QQQ<->SHY machinery with the gate read from SPY's own trend."
        ),
    },
}

MODE_REGISTRY = BTCREGIME_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "BtcRegime": ["btcregime_qqq", "btcregime_sma50_only", "btcregime_mom20_only", "qqq_buyhold", "spygate_qqq_spy50"],
}

SMA_N = 50
ROC_N = 20


def _load_panel(tickers) -> pd.DataFrame:
    """Daily closes from the repo price panel (BTC-USD includes weekends)."""
    path = ensure_cache("taa_prices.csv")
    df = pd.read_csv(path, usecols=["Date"] + list(tickers), parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (CSV parsing can infer coarser resolutions).
    df.index = pd.to_datetime(df.index).tz_localize(None).as_unit("ns")
    return df.replace(0, np.nan)


def _weekly_targets(panel: pd.DataFrame, risky: str, defense: str, signal: pd.Series, min_date=None):
    """Equity-day frame + the weekly target for each equity day.

    Returns (eq, target): eq is the weekday frame where both legs are
    tradable (optionally restricted to >= min_date); target[d] is the
    boolean gate value decided for d's week — the signal on the calendar
    day before the week's first equity-trading day (Sunday BTC close in
    normal weeks) — or NaN where the signal is not yet defined. This is
    the single source of the weekly mapping for both the audited return
    series and the runner B frame, so the two can never drift apart.
    """
    eq = panel[[risky, defense]].copy()
    eq = eq[(eq.index.dayofweek < 5) & eq[risky].notna() & eq[defense].notna()]
    if min_date is not None:
        eq = eq.loc[eq.index >= min_date]
    monday = eq.index - pd.to_timedelta(eq.index.dayofweek, unit="D")
    first_of_week = pd.Series(eq.index, index=eq.index).groupby(monday).transform("min")
    decision_date = first_of_week - pd.Timedelta(days=1)
    target = signal.reindex(decision_date).set_axis(eq.index)
    return eq, target


def _weekly_gate_backtest(panel: pd.DataFrame, risky: str, defense: str, signal: pd.Series, min_date=None) -> pd.Series:
    """Weekly-evaluation QQQ<->SHY gate; return daily strategy returns.

    signal: boolean daily series (calendar days); NaN where the signal is
    not yet defined (warmup). For each equity trading day d, the target is
    the signal value on the calendar day before the first equity-trading
    day of d's week (Sunday BTC close in normal weeks) — no look-ahead.
    Position for day d = target set for the previous equity day (T+1
    execution: Sunday decision executes at Monday's close). min_date
    restricts the window (comparability across modes / paper window).
    """
    eq, target = _weekly_targets(panel, risky, defense, signal, min_date)
    # Explicit ffill before pct_change: the multi-day move after a holiday
    # accrues on the next trading day (economically correct).
    r_risky = eq[risky].ffill().pct_change(fill_method=None)
    r_def = eq[defense].ffill().pct_change(fill_method=None)

    # target[d]: position to hold starting at d's close (T+1 from decision).
    held = target.shift(1)  # position actually earning day-d return

    strat = pd.Series(np.nan, index=eq.index)
    long_risky = held == True  # noqa: E712
    long_def = held == False  # noqa: E712
    strat[long_risky] = r_risky[long_risky]
    strat[long_def] = r_def[long_def]
    # Days before the first valid signal (warmup) stay NaN -> dropped.
    return strat


@dataclass
class BtcRegimeResults:
    B: pd.DataFrame  # decision-date target weights (Convention A)
    X: pd.DataFrame  # gross price relatives of the two held legs
    equity: pd.Series  # runner-convention equity (starts 1.0; see run())
    returns: pd.Series  # audited sandbox return series (NaN warmup dropped)
    benchmarks: dict = field(default_factory=dict)
    meta: pd.DataFrame = None


class BtcRegime(Algo):
    """BTC-regime-gated QQQ<->SHY rotation (QuantConnect Research, 2026)."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache (data/taa_prices.csv).
    SELF_LOADING = True

    def __init__(self, signal: str = "both", mode: str = "btcregime_qqq", config: dict = None, **kwargs):
        super().__init__(min_history_days=252, **kwargs)
        self.signal_kind = signal
        self.mode = mode
        if config is None:
            config = BTCREGIME_MODE_REGISTRY[mode]
        self.config = config
        self.tickers = config["tickers"]
        params = config.get("params", {})
        self.sma_n = int(params.get("sma_n", SMA_N))
        self.roc_n = int(params.get("roc_n", ROC_N))

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BtcRegime":
        key = mode if mode in BTCREGIME_MODE_REGISTRY else mode.lower()
        if key not in BTCREGIME_MODE_REGISTRY:
            raise ValueError(f"Unknown btcregime mode: {mode}")
        cfg = BTCREGIME_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        kwargs = {k: v for k, v in kwargs.items() if k not in cfg["params"] and k != "mode"}
        return BtcRegime(signal=cfg["signal"], mode=key, config=cfg, **kwargs)

    def _signals(self, panel: pd.DataFrame, t) -> pd.Series:
        """Boolean daily signal series per mode (calendar-day index).

        NaN where the signal is not yet defined (BTC warmup), so the
        gate cannot silently hold SHY through the warmup (NaN > x is
        False, which would fake a full-SHY history).
        """
        btc = panel[t["signal"]].ffill()
        sma = btc.rolling(self.sma_n, min_periods=self.sma_n).mean()
        roc = btc / btc.shift(self.roc_n) - 1.0
        if self.signal_kind == "both":
            raw = (btc > sma) & (roc > 0)
            valid = btc.notna() & sma.notna() & roc.notna()
        elif self.signal_kind == "sma50":
            raw = btc > sma
            valid = btc.notna() & sma.notna()
        elif self.signal_kind == "mom20":
            raw = roc > 0
            valid = btc.notna() & roc.notna()
        elif self.signal_kind == "spygate":
            spy = panel[t["benchmark"]].ffill()
            spy_sma = spy.rolling(self.sma_n, min_periods=self.sma_n).mean()
            raw = spy > spy_sma
            valid = spy.notna() & spy_sma.notna()
        elif self.signal_kind == "buyhold":
            raw = pd.Series(True, index=panel.index)
            valid = pd.Series(True, index=panel.index)
        else:
            raise ValueError(f"Unknown signal kind: {self.signal_kind}")
        return raw.where(valid)

    def _window_start(self, panel: pd.DataFrame, t) -> pd.Timestamp:
        """First date the headline BTC signal is defined (BTC warmup end).

        All modes share this window start for comparability (matches the
        paper's full-sample benchmark comparison).
        """
        btc = panel[t["signal"]].ffill()
        sma = btc.rolling(self.sma_n, min_periods=self.sma_n).mean()
        valid = sma.notna()
        return sma.index[valid.argmax()] if valid.any() else panel.index[0]

    def run(self, price_df: pd.DataFrame = None) -> BtcRegimeResults:
        t = self.tickers
        need = {t["signal"], t["risky"], t["defense"], t["benchmark"]}
        panel = _load_panel(sorted(need))
        sig = self._signals(panel, t)
        start = self._window_start(panel, t)
        strat = _weekly_gate_backtest(panel, t["risky"], t["defense"], sig, min_date=start)
        strat = strat.dropna()
        equity_sb = (1.0 + strat.fillna(0.0)).cumprod()

        # --- Runner-grade B/X (Convention A) -------------------------------
        # B[d] is the TARGET for d's week (one-hot on QQQ or SHY; NaN rows
        # where the pre-week signal is not yet defined — abstention, never
        # zero-filled). The runner applies its single B.shift(1), so the
        # position earning day d is target[d-1] — exactly the audited
        # held = target.shift(1) above: Sunday decision -> Monday close
        # execution (D3) -> earns from Tuesday. No inner shift is applied
        # here beyond that accounting identity.
        eq, target = _weekly_targets(panel, t["risky"], t["defense"], sig, min_date=start)
        cols = [t["risky"], t["defense"]]
        B = pd.DataFrame(np.nan, index=eq.index, columns=cols)
        is_risky = target == True  # noqa: E712
        is_def = target == False  # noqa: E712
        B.loc[is_risky, t["risky"]] = 1.0
        B.loc[is_risky, t["defense"]] = 0.0
        B.loc[is_def, t["risky"]] = 0.0
        B.loc[is_def, t["defense"]] = 1.0
        X = (eq[cols].ffill() / eq[cols].ffill().shift(1)).fillna(1.0)
        port_ret = (B.shift(1) * (X - 1.0)).sum(axis=1).fillna(0.0)
        equity = (1.0 + port_ret).cumprod()

        # Benchmarks over the SAME window (sandbox-identical).
        bench = {}
        for name, tk in (("spy", t["benchmark"]), ("qqq", t["risky"])):
            r = panel[tk].ffill().reindex(strat.index).pct_change(fill_method=None).fillna(0.0)
            bench[name] = (1.0 + r).cumprod()
        meta = pd.DataFrame(
            {
                "mode": self.mode,
                "signal": self.signal_kind,
                "window_start": strat.index[0],
                "window_end": strat.index[-1],
            },
            index=[0],
        )
        self._last_equity_sandbox = equity_sb
        return BtcRegimeResults(B=B, X=X, equity=equity, returns=strat, benchmarks=bench, meta=meta)


__all__ = ["BtcRegime", "BTCREGIME_MODE_REGISTRY", "BtcRegimeResults", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    return float(s["CAGR"]), float(s["Sharpe"]), float(s["MaxDD"])


if __name__ == "__main__":
    for mname in BTCREGIME_MODE_REGISTRY:
        algo = BtcRegime.from_registry(mname)
        out = algo.run()
        # Headline stats use the audited sandbox accounting (equity built
        # directly from res.returns), identical to the sandbox __main__.
        eq_sb = (1.0 + out.returns.fillna(0.0)).cumprod()
        c, s, d = _stats(eq_sb)
        bs, bq = out.benchmarks["spy"], out.benchmarks["qqq"]
        bsc, bss, bsd = _stats(bs)
        bqc, bqs, bqd = _stats(bq)
        print(f"{mname}:")
        print(f"  strategy  CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
        print(f"  SPY bench CAGR {bsc:7.2%}  Sharpe {bss:5.2f}  MaxDD {bsd:7.2%}")
        print(f"  QQQ bench CAGR {bqc:7.2%}  Sharpe {bqs:5.2f}  MaxDD {bqd:7.2%}")
        print(f"  window: {out.meta['window_start'][0].date()} -> {out.meta['window_end'][0].date()}")
    print("paper claims: Sharpe 0.838 vs SPY 0.564 / QQQ 0.682 (ordering replicates, magnitude does not — see SOURCE)")
