#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: AlphaPilot user playbook, "BTC/ETH Rotation Long-Short:
    Ride the Leader, Short the Laggard",
    https://www.alphapilot.tech/playbooks/btc-eth-rotation-with-a-trend-filter-274-backtest-983773
    (page fetched and verified live 2026-11-24; published
    2026-11-19). First surfaced by the 2026-11-24 daily sweep
    (practitioner lane). Page copy + source.md saved at
    docs/literature/web/alphapilot-btc-eth-rotation/ (full-page PDF
    capture was unavailable in this environment — page text
    preserved instead; see the folder's source.md).
  - Status: PRACTITIONER RULE REPLICATION (blog backtest, no paper).
    Rule fully specified.
  - CRYPTO FLAG: this strategy trades CRYPTOCURRENCY (BTC and ETH)
    and holds a SHORT leg. Our build uses repo-panel spot closes
    BTC-USD / ETH-USD (see D2). Promoted into the LIBRARY at
    Maulin's direction Nov 24, 2026 ("Implement all and annotate
    where they don't match"); the no-crypto rule applied to the
    dashboard section only, not the library. The crypto + short-leg
    + unmodeled-funding nature is stated here, in the spec, in the
    paper-map row, and in the PR.
  - What we implemented (page rules, verbatim):
    - Universe: BTC and ETH (the page trades perpetual contracts;
      our build uses repo-panel spot closes BTC-USD / ETH-USD — see
      D2).
    - Daily. Momentum = 20-day return, trend = close vs 50-day
      moving average, per coin.
    - Leader = the coin with the higher 20-day return. Switch
      leader only when the other coin's 20-day return exceeds the
      leader's by more than 2pp (switching band).
    - Long the leader 100% if the leader is above its 50-day MA;
      else short the laggard 100% if the laggard is below its 50-day
      MA; else cash. 0.03% friction.
  - Published numbers (Mar 23, 2025 -> Nov 18, 2026, ~20 months,
    $10k start): +344.05% total / +145.45%/yr / Sharpe 1.90 /
    MaxDD -24.28%; benchmark -17.1%. Best month Aug 2026 +31.9%,
    worst Mar 2026 -18.8%; 14 of 21 months positive; 101 trades
    (~1 per 6 days); average long exposure 60%, short 34%, cash
    ~6%.
  - Page cost section (captured live 2026-11-24 — this CORRECTS the
    sandbox note that funding was "not quantified on the page"):
    trading fees reduced the return by 6.4%; perpetual funding
    reduced it by 14.0%. Our build charges the 0.03%/trade friction
    (the fee leg) and models NO funding term (see D2).
  - Our deviations (all labeled):
    (a) D1 EXECUTION: the page does not state an execution
        convention. Our primary is next-close execution (signal at
        close t, position effective close t+1 — the repo standard,
        no look-ahead). A same-day sensitivity is reported in the
        smoke test only if the primary lands far from published.
    (b) D2 SPOT NOT PERPS, FUNDING UNMODELED: the page trades
        perps; we trade spot closes. Perp funding is NOT modeled:
        the page quantifies it as a 14.0% reduction of return (fees
        a further 6.4%), and our build carries neither funding leg
        (the 0.03%/trade friction is the fee leg only). The
        perp-vs-spot basis is unaddressed by the page and by this
        build. Funding is the leading suspect for the MaxDD/total
        gaps (see KNOWN DISCREPANCIES below).
    (c) D3 FRICTION: the page charges 0.03% friction per trade. We
        charge 0.03% on position changes only (a long -> short flip
        trades 200% of capital = 0.06%; long -> cash = 0.03%):
        the strategy holds a single 100% position, so there is no
        daily drift rebalancing to charge for (unlike an
        equal-weight basket). Charging on drifted-weight changes
        instead would bill the short leg 2.0 units of turnover on
        every day it is held (a sign error in the drift
        computation) — the transition-only model is the correct
        one for this rule. PROMOTION NOTE: the promoted file charges
        the same 0.03% through the library-standard mechanism
        (AlgoResult fee, applied by the runner via to_rebalance
        traded notional). That mechanism drift-charges a held short
        leg a little each day, so the promoted figures sit a touch
        below the sandbox's transition-only figures (published
        window, like-for-like 365d basis: total +362.2% vs sandbox
        +364.1%, CAGR 151.43% vs 152.05%, MaxDD -32.47% vs -32.42%
        — measured, not assumed; see Validation).
        No rule, threshold, universe, rebalance, or data change.
    (d) D4 BENCHMARK: the page's "-17% benchmark" is not defined
        (BTC B&H? equal-weight BTC/ETH B&H?). The smoke test prints
        both so the comparison is visible. Equal-weight BTC/ETH B&H
        matches exactly (-17.1%), confirming the data series and
        window.
    (e) D5 WINDOW: 20 months only. The backtest starts Mar 23,
        2025 with warmup data from Jan 2025 used for the 20d/50d
        lookbacks; the first signal day is the window start.
    (f) D6 FROM-CASH LEADER RESET: the page says the 2pp band
        "only applies while a position is open" and that "from cash,
        the coin with the higher momentum becomes the leader". Our
        build keeps the band-persistent leader across cash states
        (the leader only changes on a 2pp gap, whatever the state).
        NO effect on the published-window figures: the build is in
        cash on 0% of window days, so the reset rule never triggers
        there. Flagged as a spec difference, not silently adopted.
  - Validation (ours, run 2026-11-24, spot closes, next-close
    execution, 0.03% transition friction, 365-day annualisation):
    published window Mar 23, 2025 -> Nov 18, 2026: +364.1% total /
    152.05%/yr / Sharpe 1.81 / MaxDD -32.42% (daily) vs published
    +344.05% / +145.45%/yr / 1.90 / -24.28%. Best month +32.6% vs
    +31.9% (Aug 2026); worst month -19.3% vs -18.8% (Mar 2026).
    Benchmark (equal-weight BTC/ETH B&H, same window): -17.1% vs
    page -17.1% — exact, confirming the data series and window.
    States: long 59% / short 41% / cash 0%; leader BTC 55% /
    ETH 45%; 26 leader switches. GAP (documented, not tuned
    away): total +20pp high and MaxDD 8.1pp deeper. The page's
    MaxDD sits between our daily (-32.42%) and month-end-only
    (-19.31%) figures, so it is not a pure reporting-convention
    difference. Likely causes: perp funding (the page's net-long
    book pays funding in a bull market — direction fits our
    overshoot) and perp-vs-spot price differences around the
    Feb-Aug 2026 drawdown (ours 2026-02-06..2026-08-18 -32.4%).
    Same-day execution was tested and REJECTED as the page's
    convention (total +3549% — a look-ahead artifact). The rule is
    confirmed (monthly extremes and benchmark match; CAGR within
    7pp, Sharpe within 0.09); the residual is a perp/funding gap,
    not a rule error.
  - Validation (promoted file, runner/canonical stats — the
    library's canonical figures per AGENT_PROCEDURES §2.7):
    published window Mar 23, 2025 -> Nov 18, 2026, AlgoResult
    equity net of the 0.03% fee: +362.2% total / 151.97%/yr /
    Sharpe 2.96 / MaxDD -32.47%. The canonical Sharpe is higher
    than the sandbox's 1.81 on the SAME returns: canonical Sharpe
    = CAGR / Vol with Vol annualised by sqrt(252), while the
    sandbox (like the page, presumably) uses mean/std annualised
    by sqrt(365) for a 7-day crypto market — a convention
    difference, not a performance difference. Canonical CAGR
    151.97% vs sandbox 152.05% mixes the fee-model delta (D3)
    with the calendar-year (days/365.25) vs bar-count (n/365)
    year definition; like-for-like on the 365d basis the
    fee-model delta is 151.43% vs 152.05% (-0.62pp). Full panel (Mar 23, 2025 -> Nov 23, 2026, panel
    end): +375.6% total / 154.39%/yr / Sharpe 2.99 / MaxDD
    -32.47% (canonical) — the extra Nov 19-23 days were a short-
    ETH tailwind (ETH -7.7% on Nov 20). NOTE: the repo panel has
    no Nov 21-22 (Sat/Sun) rows for BTC/ETH — a pull artifact at
    the tail only; the published window is unaffected.
  - KNOWN DISCREPANCIES (Oct 29 paper-results rule — annotated,
    never hidden; paper number, our number, cause):
    KD1 MaxDD: ours -32.47% (daily, promoted file) vs published -24.28%
      (-8.2pp deeper; sandbox -32.42%). Likely causes: unmodeled perp funding
      (page: funding -14.0% of return) and perp-vs-spot price
      differences around the Feb-Aug 2026 drawdown. Not a
      reporting-convention difference (page MaxDD sits between our
      daily -32.47% and month-end-only -19.38%).
    KD2 Total/CAGR: ours +362.2% / 151.97%/yr (promoted file,
      canonical) vs published +344.05% / +145.45%/yr (+18.2pp /
      +6.5pp high; sandbox +364.1% / 152.05%). Same likely causes
      as KD1 (funding unmodeled — direction fits: the page's
      net-long book pays funding in a bull market, so the funded
      return should sit below our unfunded one).
    KD3 Sharpe: ours 1.80 (promoted-file 365d mean/std; sandbox
      1.81) vs published 1.90 (-0.10). Canonical library Sharpe on
      the same returns is 2.96 — the 1.80-vs-1.90 gap is the
      validation-convention comparison; the 2.96-vs-1.90 gap is
      the canonical-vs-page annualisation difference (sqrt(252)
      CAGR/Vol vs sqrt(365) mean/std). Same returns, different
      rulers.
    KD4 State mix: ours long 59% / short 41% / cash 0% vs page
      long 60% / short 34% / cash ~6%. Long matches; short 7pp
      high and cash never held in-window (the leader-above-trend
      or laggard-below-trend condition always held on window
      days).
    KD5 Monthly extremes: ours best +32.6% vs +31.9% (Aug 2026);
      worst -19.4% vs -18.8% (Mar 2026; sandbox -19.3%). Same
      months, small gaps.
    KD6 Trade count — RECONCILED, not a gap: page 101 trades;
      ours 50 position-change days = 100 leg-trades (each
      long->short flip trades two legs: close the old leg, open
      the new one) + the initial entry from cash = 101 exactly.
  - PROMOTION (2026-11-24, at Maulin's direction, branch
    promote/btcethrot-20261124): promoted from
    research/sandbox/sandbox_strategy_btcethrot.py to this root
    file. Promotion changes are plumbing only — no rule changes:
    (1) run() returns runner-grade AlgoResult (decision-date B,
    Convention A; X = price relatives) instead of the sandbox's
    custom results object, so the runner's single B.shift(1)
    reproduces the audited next-close timing exactly — returning
    the sandbox's pre-shifted effective weights would double-lag;
    (2) the 0.03% friction is declared as res.fee (library-standard
    to_rebalance mechanism; see D3 for the measured delta);
    (3) SELF_LOADING + DATA_SOURCES declared; data loads from the
    shared repo panel data/taa_prices.csv via ensure_cache
    (registered builder data/pull_taa_prices.py; BTC-USD/ETH-USD
    need NO new builder or cache); (4) from_registry copies the
    registry entry (.copy(), incl. nested tickers/params);
    (5) MODES declared; (6) panel index normalized to
    datetime64[ns] at load. Standalone published-window figures
    after promotion: +362.2% / 151.97% / 2.96 / -32.47%
    (canonical) vs sandbox +364.1% / 152.05% / 1.81 / -32.42%
    (365d) — the delta is the D3 fee-model alignment only.

ALGORITHM INTUITION:
  Crypto majors take turns leading: the coin with the stronger
  20-day return tends to keep leading for a while, and the 2pp
  switching band stops the strategy whipsawing between two coins
  whose momentum is nearly tied. The 50-day trend filter decides
  the direction: ride the leader while it trends up; when the
  leader's trend breaks, short the laggard while IT trends down
  (the laggard in a downtrend is the weakest name, so the short
  has the same logic as the long, mirrored); when neither leg
  trends, sit in cash. The edge is regime persistence in a
  two-asset horse race, plus the short leg monetising the down
  moves that a long-only rotation must sit out.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: when one coin leads persistently and trends are clean —
    the published window (Mar 2025-Nov 2026) is exactly that
    regime, and the short leg caught the down moves (+344% total
    vs a -17% benchmark).
  - Doesn't work: when BTC and ETH momentum are tied (the 2pp band
    leaves the strategy in the stale leader), when both coins chop
    sideways (cash earns nothing while the band keeps the leader
    unchanged), or when the leader's trend breaks but the laggard
    is not yet in a downtrend (cash while the market falls).
  - Structural: 20-month window, two assets, crypto perps with a
    short leg — the published +145%/yr is a short-window, high-
    turnover, regime-specific number, not a through-cycle rate.
    The short leg is the entire downside protection; without it
    this is a plain momentum rotation. Funding is the hidden tax:
    the page says funding cost 14.0% of return over the window —
    a long-perp book pays funding in bull markets, so the edge
    shrinks (or reverses) when funding rates spike.

PAPER-UNIQUE ITEMS:
  - The 2pp switching band on the 20-day return gap is the
    defining detail: the leader changes only on a decisive
    momentum gap, not on every daily cross.
  - The position is always exactly one of three states: 100% long
    leader, 100% short laggard, or cash. No partial sizing, no
    second leg.
  - The short leg is conditional on the LAGGARD's own trend (below
    its 50-day MA), not on the leader's — the two filters are
    independent and either can veto the trade into cash.
  - Load-bearing choices (any change must be re-validated against
    the published +344.05% / +145.45%/yr / 1.90 / -24.28%): the
    2pp switching band, the 20d/50d lookbacks, the long/short/cash
    state machine, the spot-vs-perp deviation (D2, funding
    unmodeled), the from-cash leader rule (D6, not implemented —
    no in-window effect), and the 0.03% transition-only friction
    (D3, now charged via the library-standard fee mechanism).

DRAWDOWN ANATOMY:
  - Episode: worst month Mar 2026 -18.8% (page). The strategy was
    presumably long the wrong leader or short into a squeeze; the
    page does not attribute the month to a leg. (Marked as
    published-but-unattributed; our run's worst months are printed
    by the smoke test: worst -19.3% Mar 2026 [observed].)
  - Episode: MaxDD -24.28% (page, window Mar 2025-Nov 2026).
    Dates not published. A long-short rotation's drawdown comes
    from being on the wrong side of a sharp reversal — the 2pp
    band delays the switch by design, so a V-recovery costs the
    band width plus the trend-filter lag.
  - Episode (ours, observed): 2026-02-06..2026-08-19, -32.5% —
    the worst drawdown in our run. The strategy ground lower for
    six months across the Feb-Aug 2026 crypto drawdown: the
    leader kept flipping or the short leg kept catching
    relief rallies while the 2pp band delayed each switch.
    Mechanism [inferred]: band delay + trend-filter lag in a
    choppy, lower-highs tape; the page's -24.28% MaxDD sits
    inside this same episode on a monthly equity curve, so the
    gap is partly the daily-vs-monthly measurement and partly
    the unmodeled funding/perp-vs-spot difference (KD1).
  - Episode (ours, observed): 2025-11-23..2026-02-03, -26.0% —
    a three-month grind into the Feb 2026 low. Mechanism
    [inferred]: same band-plus-lag whipsaw in a topping tape.
  - Episode (ours, observed): 2025-08-23..2025-11-16, -22.9% —
    the autumn 2025 drawdown. Mechanism [inferred]: leader
    switches into strength that faded; short leg late.

WHERE TO FIND RESULTS:
  - Source page (see SOURCE above); page copy + source.md at
    docs/literature/web/alphapilot-btc-eth-rotation/.
  - Smoke test: `python strategy_btcethrot.py` (repo panel
    data/taa_prices.csv, BTC-USD / ETH-USD spot closes).
  - Spec: docs/specs/strategy_btcethrot.md.
  - Paper map: data/paper_algorithm_map.csv, strategy_btcethrot.py
    row (key on the file name, NOT the row number — row numbers
    shift on every add/delete).
  - Validation (ours, run 2026-11-24): sandbox 365d figures
    +364.1% total / 152.05%/yr / Sharpe 1.81 / MaxDD -32.42%
    (Mar 23, 2025-Nov 18, 2026); promoted-file canonical figures
    +362.2% / 151.97% / 2.96 / -32.47% (same window). Targets:
    published +344.05% / +145.45%/yr / 1.90 / -24.28%, best month
    Aug 2026 +31.9%, worst Mar 2026 -18.8%.
  - Runner trial: FILE_FILTER="strategy_btcethrot.py" (see PR).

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
  This file's load-bearing choices: the 2pp switching band, the
  20d/50d lookbacks, the long/short/cash state machine, the
  spot-vs-perp deviation (D2, funding unmodeled), and the 0.03%
  friction charged via the library-standard fee mechanism (D3).
  The 20-month window must stay labeled as short-window evidence;
  do not present the +145%/yr as a through-cycle rate. If the page
  ever defines its benchmark, update D4.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Ensure required data is available (registered builder
# data/pull_taa_prices.py; BTC-USD/ETH-USD are columns of the panel —
# no crypto-specific cache or builder exists or is needed).
ensure_cache("taa_prices.csv")

# Explicit data sources (declare-then-use): the strategy self-loads the
# shared repo price panel data/taa_prices.csv via ensure_cache.
# SELF_LOADING (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters — the single place to update rules.
COINS = ["BTC-USD", "ETH-USD"]
MOM_WINDOW = 20
TREND_WINDOW = 50
SWITCH_BAND = 0.02  # 2pp momentum gap required to switch leader
FRICTION = 0.0003  # 0.03% per unit of turnover (D3)
WARMUP_START = "2025-01-01"  # warmup data for the 20d/50d lookbacks
START = "2025-03-23"  # first signal day of the published window
PUB_END = "2026-11-18"  # published backtest end


def _load_panel() -> pd.DataFrame:
    """Daily spot closes for BTC-USD / ETH-USD from the repo panel
    (data/taa_prices.csv). BTC from 2014-09-17, ETH from 2017-11-09;
    the published window starts 2025-03-23, so no warmup issue."""
    path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True)[COINS].replace(0, np.nan)
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (CSV parsing can infer coarser resolutions).
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    return px.dropna(how="any")


# ============================================================
# BTCETHROT MODE REGISTRY
# ============================================================
BTCETHROT_MODE_REGISTRY = {
    "btcethrot": {
        "label": "AlphaPilot BTC/ETH Rotation Long-Short: 20d-return leader with 2pp switching band, 50d trend filter, long leader / short laggard / cash, next-close execution (primary, as published)",
        "citation": (
            "AlphaPilot playbook (~2026-11-19): +344.05% total / "
            "+145.45%/yr, Sharpe 1.90, MaxDD -24.28% (Mar 23, 2025-"
            "Nov 18, 2026); benchmark -17.1%. Best month Aug 2026 "
            "+31.9%, worst Mar 2026 -18.8%."
        ),
        "tickers": {"btc": "BTC-USD", "eth": "ETH-USD"},
        "params": {
            "mom_window": MOM_WINDOW,
            "trend_window": TREND_WINDOW,
            "switch_band": SWITCH_BAND,
            "friction": FRICTION,
        },
    },
}

MODE_REGISTRY = BTCETHROT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes.
MODES = {"BtcEthRot": ["btcethrot"]}


class BtcEthRot(Algo):
    """AlphaPilot BTC/ETH Rotation Long-Short (2026).

    CRYPTO: holds BTC/ETH (spot closes) including a SHORT leg.
    """

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache (data/taa_prices.csv).
    SELF_LOADING = True

    def __init__(self, mode="btcethrot", config: dict = None, **kwargs):
        super().__init__(min_history_days=1, **kwargs)
        self.mode = mode
        if config is None:
            config = BTCETHROT_MODE_REGISTRY[mode]
        self.config = config
        self.tickers = config["tickers"]
        self.params = config.get("params", {})
        self.mom_window = int(self.params.get("mom_window", MOM_WINDOW))
        self.trend_window = int(self.params.get("trend_window", TREND_WINDOW))
        self.switch_band = float(self.params.get("switch_band", SWITCH_BAND))
        self.friction = float(self.params.get("friction", FRICTION))

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BtcEthRot":
        key = mode if mode in BTCETHROT_MODE_REGISTRY else mode.lower()
        if key not in BTCETHROT_MODE_REGISTRY:
            raise ValueError(f"Unknown BtcEthRot mode: {mode}")
        cfg = BTCETHROT_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        kwargs = {k: v for k, v in kwargs.items() if k not in cfg["params"] and k != "mode"}
        return BtcEthRot(mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        """Run the strategy. price_df is accepted and ignored:
        SELF_LOADING — the strategy self-loads its own panel (see
        _load_panel) and never touches price_df.

        Returns AlgoResult with decision-date-aligned B (Convention
        A): B[t] is the position decided at close t; the runner (and
        AlgoResult) apply the single B.shift(1) for next-close
        execution. Returning pre-shifted (effective) weights would
        double-lag. The 0.03% friction is declared as res.fee (D3).
        """
        # price_df is ignored (SELF_LOADING); the panel is self-loaded.
        del price_df
        prices = _load_panel()
        prices = prices[COINS].replace(0, np.nan).dropna(how="any")
        prices = prices.loc[WARMUP_START:]
        idx = prices.index

        mom = prices.pct_change(self.mom_window)  # 20-day return per coin
        ma50 = prices.rolling(window=self.trend_window, min_periods=self.trend_window).mean()
        above_trend = prices > ma50

        # Leader state machine with the 2pp switching band (D: page rule).
        leader = pd.Series(index=idx, dtype=object)
        switches = 0
        current = None
        for t in idx:
            if pd.isna(mom.loc[t, COINS[0]]) or pd.isna(mom.loc[t, COINS[1]]):
                leader[t] = current
                continue
            if current is None:
                current = COINS[0] if mom.loc[t, COINS[0]] >= mom.loc[t, COINS[1]] else COINS[1]
            else:
                other = COINS[1] if current == COINS[0] else COINS[0]
                if mom.loc[t, other] > mom.loc[t, current] + self.switch_band:
                    current = other
                    switches += 1
            leader[t] = current

        # Position state machine: long leader / short laggard / cash.
        state = pd.Series(index=idx, dtype=object)
        B_dec = pd.DataFrame(0.0, index=idx, columns=COINS)
        for t in idx:
            lead = leader[t]
            if lead is None or pd.isna(above_trend.loc[t, lead]):
                state[t] = "cash"
                continue
            laggard = COINS[1] if lead == COINS[0] else COINS[0]
            if bool(above_trend.loc[t, lead]):
                state[t] = "long"
                B_dec.loc[t, lead] = 1.0
            elif not bool(above_trend.loc[t, laggard]):
                state[t] = "short"
                B_dec.loc[t, laggard] = -1.0
            else:
                state[t] = "cash"

        # Restrict to the published window (signals from START onward).
        # No zero-filling through the warmup: nothing is emitted before
        # the first signal day.
        B_dec = B_dec.loc[START:]
        leader = leader.loc[START:]
        state = state.loc[START:]
        prices = prices.loc[START:]

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B_dec.index]
        # B holds the weights DECIDED at close t (Convention A, #102):
        # the runner and AlgoResult apply B.shift(1) for next-close
        # execution. Returning pre-shifted weights would double-lag.
        res = AlgoResult(X=Xg, B=B_dec)
        # D3: 0.03% per unit of turnover, charged by the runner (and
        # AlgoResult) via the library-standard to_rebalance mechanism.
        res.fee = self.friction
        res.mode = self.mode
        res.leader = leader
        res.state = state
        res.switches = switches
        return res


__all__ = ["BtcEthRot", "BTCETHROT_MODE_REGISTRY", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        # Crypto trades 7 days a week: annualise on 365 bars/year,
        # not the 252 used for equities (the page's +145.45%/yr is on
        # a calendar-year basis — see the validation note).
        n = len(eq)
        yrs = n / 365.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(365.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    def _monthly_maxdd(eq: pd.Series):
        # MaxDD on month-end values only: a check on whether the
        # page reports MaxDD on a monthly equity curve.
        me = eq.resample("ME").last()
        return float((me / me.cummax() - 1.0).min())

    def _dd_episodes(eq: pd.Series, topn: int = 3):
        dd = eq / eq.cummax() - 1.0
        out = []
        i = 0
        arr = dd.values
        while i < len(arr):
            if arr[i] < -0.01:
                j = i
                while j + 1 < len(arr) and arr[j + 1] < 0:
                    j += 1
                out.append((eq.index[i].date(), eq.index[j].date(), float(arr[i : j + 1].min())))
                i = j + 1
            else:
                i += 1
        return sorted(out, key=lambda e: e[2])[:topn]

    print(
        "Source (AlphaPilot, Mar 23 2025-Nov 18 2026): +344.05% total / "
        "+145.45%/yr, Sharpe 1.90, MaxDD -24.28%; benchmark -17.1%; best "
        "month Aug 2026 +31.9%, worst Mar 2026 -18.8%; 101 trades; long "
        "60% / short 34% / cash ~6%"
    )
    print("Ours: repo panel data/taa_prices.csv (BTC-USD/ETH-USD spot closes), 0.03% turnover friction")
    _panel = _load_panel()
    _btc = (1.0 + _panel["BTC-USD"].pct_change(fill_method=None).fillna(0.0)).cumprod().loc[START:PUB_END]
    _btc = _btc / _btc.iloc[0]
    _ew = (1.0 + _panel[COINS].pct_change(fill_method=None).mean(axis=1).fillna(0.0)).cumprod().loc[START:PUB_END]
    _ew = _ew / _ew.iloc[0]
    _bc, _bs, _bd, _, _ = _stats(_btc)
    _ec, _es, _ed, _, _ = _stats(_ew)
    print(
        f"  benchmarks same window: BTC B&H CAGR={_bc:.2%} total={_btc.iloc[-1] - 1:+.1%} | equal-weight B&H CAGR={_ec:.2%} total={_ew.iloc[-1] - 1:+.1%} (page benchmark: -17.1%)"
    )
    for _smoke_mode in BTCETHROT_MODE_REGISTRY:
        _smoke_algo = BtcEthRot.from_registry(_smoke_mode)
        _res = _smoke_algo.run(_panel)
        _eq = _res.equity.dropna()
        _pub = _eq.loc[START:PUB_END]
        _pub = _pub / _pub.iloc[0]
        _c, _s, _d, _a, _b = _stats(_pub)
        _fc, _fs, _fd, _fa, _fb = _stats(_eq / _eq.iloc[0])
        # Canonical library stats on the same published-window equity.
        from taa_common.metrics import perf_stats as _perf_stats

        _pc = _perf_stats(_pub)
        _trades = int((_res.B.diff().abs().sum(axis=1) > 1e-12).sum())
        _trades_pub = int((_res.B.loc[START:PUB_END].diff().abs().sum(axis=1) > 1e-12).sum())
        # Leg-trades: each long->short flip trades two legs (close old,
        # open new); + the initial entry from cash = the page's 101.
        _legs_pub = int((_res.B.loc[START:PUB_END].diff().abs() > 1e-12).sum().sum())
        _mo = _pub.resample("ME").last().pct_change().dropna()
        print(
            f"{_smoke_mode}: PUBLISHED-WINDOW {_a} -> {_b}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} total={_pub.iloc[-1] - 1:+.1%}"
        )
        print(
            f"  canonical (runner) same window: CAGR={_pc['CAGR']:.2%} Sharpe={_pc['Sharpe']:.2f} MaxDD={_pc['MaxDD']:.2%} total={_pub.iloc[-1] - 1:+.1%}"
        )
        print(f"  full panel {_fa} -> {_fb}: CAGR={_fc:.2%} Sharpe={_fs:.2f} MaxDD={_fd:.2%}")
        print(
            f"  states: long {float((_res.state == 'long').mean()):.0%} / short {float((_res.state == 'short').mean()):.0%} / cash {float((_res.state == 'cash').mean()):.0%}; "
            f"leader BTC {float((_res.leader == 'BTC-USD').mean()):.0%} / ETH {float((_res.leader == 'ETH-USD').mean()):.0%}; leader switches {_res.switches}; "
            f"position changes {_trades_pub} (published window) / {_trades} (full panel); "
            f"leg-trades {_legs_pub} + initial entry = {_legs_pub + 1} vs page 101 trades"
        )
        print(
            f"  months: best {_mo.max():+.1%} / worst {_mo.min():+.1%} (source: best Aug 2026 +31.9%, worst Mar 2026 -18.8%)"
        )
        print(
            f"  MaxDD on month-end values only: {_monthly_maxdd(_pub):.2%} (page -24.28%; daily MaxDD above is {_d:.2%})"
        )
        print("  worst drawdowns: " + "; ".join(f"{a}..{b} {d:.1%}" for a, b, d in _dd_episodes(_pub)))
    print("Published: +344.05% / +145.45%/yr / 1.90 / -24.28% (to Nov 18, 2026)")
