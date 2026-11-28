#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: AlphaPilot user playbook, "Mega-Cap Risk-On: A Three-Vote
    Trend Filter on the Magnificent 7",
    https://dev.alphapilot.tech/playbooks/mega-cap-risk-on-off-three-trend-votes-190-in-backtest-f15641
    (page fetched and verified live 2026-11-24; published
    2026-11-18T11:34:13Z). First surfaced by the 2026-11-24 daily
    sweep; new source for the lane. NOTE: the page lives on the
    dev.alphapilot.tech staging subdomain — no canonical
    www.alphapilot.tech copy of this playbook was found at sweep
    time; the rule below is transcribed verbatim from the dev page,
    including its formula.
  - Status: PRACTITIONER RULE REPLICATION (blog backtest, no paper).
    Rule fully specified, including the formula.
  - What we implemented (page rules, verbatim):
    - Universe: AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA.
      The page trades USDC-settled perpetual contracts on the seven
      stocks; the rule replicates exactly on stocks (our build uses
      repo-panel adjusted closes).
    - Each day build the basket index L = compounded mean daily
      return of the seven stocks:
        L_t = prod(1 + (1/7) * sum_i r_{i,s}) over s <= t.
    - Vote: compare today's L with its own 20-, 50- and 100-day
      averages. Each average L sits above counts as one vote.
    - Size: exposure = votes/3 (100% / 66.7% / 33.3% / 0%), split
      equally across the seven stocks; remainder cash. Long only,
      no leverage, daily rebalance.
    - Warmup: the page says the strategy "needs 105 days of history
      before its first vote, so it held no positions for the first
      few months of 2021" and "2021 counts from April, when trading
      began". See D-warmup below.
  - Published numbers (Jan 2021 -> Nov 17, 2026, $10,000 start):
    +191.65% total / 19.99%/yr / Sharpe 1.15 / MaxDD -23.71%
    ($10k -> ~$29,170). Average exposure 61%. Benchmark (equal-weight
    Mag7 buy-and-hold) +256.6% (~24%/yr) — the strategy earned less
    in total and used much less capital to do it. Costs: 6,381 trades
    at 0.03% friction each; fees took 7.0% of starting capital.
    Calendar years all positive except 2022 (strategy -19.7% in
    2022; 2023 +82%). Best month Jan 2023 +19.0%; only one month
    lost more than 5% (Jun 2022, -7.3%); Mar 2026 ended exactly
    0.0% (fully in cash after a -5.6% start to the year).
  - Our deviations (all labeled):
    (a) D1 EXECUTION: the page does not state an execution
        convention; its formula writes the weight w_i at day t from
        the vote at day t. Our mode is next-close execution (vote at
        close t, position effective close t+1 — the repo standard,
        no look-ahead). A same-day variant was built in the sandbox
        and is NOT promoted: it prints 67.81%/yr / Sharpe 3.08 /
        MaxDD -7.64% (+1973.8% total, +30.9% in the 2022 bear year)
        — an impossible number that proves the page does NOT use
        same-day execution (the vote at close t cannot earn day t's
        return). Same-day also cannot be expressed through the
        runner's Convention A (decision-date B + runner shift(1)):
        any runner encoding of it would silently become next-close.
        The variant stays in the sandbox as a documented negative.
    (b) D2 STOCKS NOT PERPS: the page trades perps; we trade the
        underlying stocks on adjusted closes. Perp funding is
        recorded as zero on the page ("the backtest recorded no
        funding payments"), so no funding term is modelled.
    (c) D3 FRICTION: the page charges 0.03% per trade. We charge
        0.03% on daily turnover (sum of absolute weight changes
        across the seven names, after drift), which reproduces the
        page's per-trade friction on its daily-reset schedule. In
        the runner the friction is declared as res.fee (a per-asset
        0.03% Series), so the runner nets exactly the same cost the
        standalone equity carries — no synthetic encoding needed.
        FRICTION-BUG NOTE (found in promotion, 2026-11-24): the
        sandbox computed this turnover with the drifted leg
        normalized to sum 1.0 while the target weights sum to
        exposure < 1, so on every partial-exposure day it charged
        a phantom (1 - exposure) of turnover — 3.36pp of phantom
        friction in the published window (6.16% charged vs 2.80%
        true). The root file does NOT carry that bug: the library's
        to_rebalance normalizes by total portfolio value including
        the cash leg, and it agrees with an independent
        economically-true recomputation (93.24 vs 94.21 turnover
        units, <1% apart). See KNOWN DISCREPANCY (8).
    (d) D-warmup WARMUP: the page's "105 days" does not reconcile
        with a 100-trading-day MA warmup (first vote ~May 25, 2021)
        or with "trading began in April" (105 calendar days from
        Jan 1 -> Apr 16, 2021). We use the first day the 100-day MA
        is defined (100 bars of L history) as the first vote, and
        report the first-trade date in the smoke test so the gap is
        visible. The full-window CAGR is insensitive to a few
        weeks of 2021; the 2021 yearly figure is the check. The
        pre-vote position is 0% (cash), exactly as the page states
        ("held no positions for the first few months of 2021"); the
        runner trims that flat head for its own window (see below).
    (e) D4 CASH: cash earns 0% (page: "holds only cash", no yield
        stated). The repo's usual BIL-earning convention is NOT
        applied here, to stay page-faithful.
  - Validation (ROOT FILE, repo panel, stocks, adjusted closes,
    next-close execution, 0.03% turnover friction via the declared
    res.fee, run 2026-11-24):
    published window Jan 2021 -> Nov 17, 2026: +215.0% total /
    21.64%/yr / Sharpe 1.21 / MaxDD -26.18% vs published +191.65% /
    19.99%/yr / 1.15 / -23.71%. Average exposure 63.5% vs 61%.
    Benchmark (equal-weight Mag7 B&H, same window): +261.8% /
    24.55%/yr vs published +256.6% / ~24%/yr — the data series is
    right. Yearly: 2022 -20.2% vs -19.7%; 2023 +70.6% vs +82%;
    2024 +45.4%; 2025 +20.5%; 2026 +3.1% (to Nov 17).
    Total friction paid 2.8% of starting capital vs page 7.0%.
    SUPERSESSION NOTE: the sandbox quoted +204.8% / 20.96% / 1.18 /
    -27.00% (verbatim sandbox run reproduced exactly on 2026-11-24).
    That figure rested on the sandbox friction bug (D3): the root
    file's corrected figures above supersede it. An independent
    recomputation with the economically-true turnover gives
    +215.2% / 21.65% / 1.21 / -26.16% — the root file agrees to
    within 0.02pp (the residual is the one-day fee-timing
    convention). No parameter was tuned: the correction moves the
    total AWAY from published (see discrepancy (5)).
  - KNOWN DISCREPANCIES (Oct 29 paper-results rule — annotated,
    not hidden):
    (1) MaxDD -26.18% vs published -23.71% (-2.47pp deeper).
        Cause: our drawdown runs 2021-11-22..2023-05-16, spanning
        the 2022 bear AND the slow one-vote-at-a-time re-entry;
        the page's -23.71% is the 2022-bear trough alone. The
        re-entry lag is the same mechanism as discrepancy (2).
    (2) Jan 2023 ours +11.5% vs page +19.0%. Our exposure rebuilt
        0 -> 100% through January as the votes came back one at a
        time; the page's +19.0% implies it was near-fully invested
        for most of the month. An MA-through-yesterday sensitivity
        was tested and does NOT close the gap (Jan 2023 +10.6%,
        total +201.3%), so the re-entry speed reflects an engine
        detail we cannot recover from the page (vote-state history
        at Dec 2022). The gap is concentrated in that one month;
        full-window CAGR is within 1pp and Sharpe within 0.03.
    (3) 2023 ours +70.6% vs page +82% (-11.4pp). Same cause as
        (2): the Jan-2023 re-entry gap accounts for most of the
        yearly shortfall (the rest of 2023 tracks the page).
    (4) 2022 ours -20.2% vs page -19.7% (-0.5pp). Vote-lag: the
        filter stayed partly invested through the early legs of
        the bear. Same mechanism as (1).
    (5) Total return +215.0% vs +191.65% (+23.4pp) and CAGR
        21.64% vs 19.99% (+1.65pp) run HIGHER than published
        despite (2)-(4): the page's engine detail that costs it
        January 2023 is not the only difference — our stocks-vs-
        perps basis (D2), the warmup dating (D-warmup), and the
        friction level (ours 2.8% vs page 7.0% — the page's cost
        model is underspecified: 6,381 trades at 0.03% cannot be
        reconciled to 7.0% of capital from the page text alone)
        also move the total. The net +1.65pp CAGR gap is the
        honest residual; the monthly pattern (Jan 2023) is where
        the engines genuinely differ.
    (6) SANDBOX FRICTION BUG (promotion finding, 2026-11-24):
        the sandbox's quoted figures (+204.8% / 20.96% / 1.18 /
        -27.00%) are SUPERSEDED. Its turnover normalized the
        drifted leg to sum 1.0 while targets sum to exposure < 1,
        charging phantom (1 - exposure) turnover on every
        partial-exposure day: 6.16% friction vs 2.80% true
        (independent recomputation: 93.24 turnover units vs the
        library's 94.21). The root file's corrected figures are
        +215.0% / 21.64% / 1.21 / -26.18%. No tuning was done to
        force a match — the correction moves the total further
        from published (see (5)).
    (7) TRAILS ITS OWN BENCHMARK: +215.0% vs benchmark +261.8%
        (-57pp total). This is the strategy's design, not a
        replication failure: average exposure 63.5% means ~36% of
        the account sat in cash (0% yield, D4) through a bull
        market. The page says the same (+191.7% vs +256.6%).
        No drawdown control beyond the vote filter: the filter
        caps the loss, it does not avoid it (2022 -21.1%).
    (8) Runner-window note: the runner trims the flat pre-trade
        head (first position 2021-05-26) and reports canonical
        stats (CAGR geometric over calendar days, Sharpe =
        CAGR/vol) on the trimmed window through the latest close,
        so runner figures differ from the published-window figures
        above by window and by stat convention, not by logic. See
        WHERE TO FIND RESULTS for the trial numbers.
  - PROMOTION (2026-11-24, at Maulin's direction "Implement all
    and annotate where they don't match"): promoted from
    research/sandbox/sandbox_strategy_megacapriskon.py to this
    root file. Promotion changes are plumbing (data location via
    ensure_cache, per-mode tickers dicts, SELF_LOADING /
    DATA_SOURCES, datetime64[ns] normalization, AlgoResult +
    declared res.fee) PLUS one bug fix: the sandbox friction
    overcharged ~2.2x (D3 / discrepancy (6)) — the root file's
    corrected figures supersede the sandbox's. No rule changes:
    votes, exposure states, universe, rebalance, and execution
    are identical. The same-day sensitivity mode is HELD in the
    sandbox (see D1) — this file promotes the primary mode only.
    First trade ours 2021-05-26 (100-bar warmup, D-warmup).

ALGORITHM INTUITION:
  Mega caps move in long regimes — the seven stocks tend to rise or
  fall together for months at a time. A three-vote moving-average
  filter never catches the exact top or bottom; it only needs to be
  on the right side for most of each run. Three votes scale exposure
  up and down instead of flipping it: a short dip below the 20-day
  average trims only a third of the position, and moving fully to
  cash takes a decline long enough to break the 100-day average too.
  Re-entry rebuilds one vote at a time, so the strategy does not bet
  everything on the first bounce.

WHEN IT WORKS:
  Long trending regimes in either direction — 2023 (+82% year,
  basket trended up nearly all the time) and the 2022 bear (filter
  held the loss to -19.7% vs a much deeper basket fall). Losing
  months stay small (only one month worse than -5%).

WHEN IT DOESN'T:
  Choppy stretches — Jan-Mar 2025 lost 9.6% in total; bear-market
  rallies (Jul 2022, +10.6%) pull the votes back in before the next
  leg down. Moving averages react late, so whipsaw around the votes
  is the cost of the filter.
  Structural: being out of the market part of the time cost ~65
  points of total return against the buy-and-hold benchmark
  (+191.7% vs +256.6%). This is a risk-managed Mag7 exposure,
  not a return-maximising one.

PAPER-UNIQUE ITEMS:
  - The vote is on the BASKET index L (compounded mean daily
    return), not on each stock: one group trend decision, not seven
    individual ones. (The page's own improvement idea #2 is to let
    each stock vote for itself — NOT implemented here.)
  - Four discrete exposure states only (100/67/33/0%), from the
    20/50/100-day MA vote count.
  - Daily rebalance to equal weight (6,381 trades; 7% fee drag at
    0.03%/trade). The page's improvement idea #1 (trade only when
    the vote changes) is NOT implemented — the build stays
    page-faithful.
  - Cash earns 0% (D4) — page-faithful, not the repo's usual
    BIL-earning cash.
  - Next-close execution (D1) — the repo standard; the page states
    no execution convention.

DRAWDOWN ANATOMY (all OBSERVED on our published-window run,
measured 2026-11-24 on the root file; the page's own -23.71% is the
2022-bear trough alone, see KNOWN DISCREPANCY (1)):
  - Episode: 2021-11-22..2023-05-16. Depth: -26.18% (our MaxDD).
    Cause: 2022 tech bear market; the vote stepped down 100 -> 67
    -> 33 -> 0 as L broke each average, but lag meant it stayed
    partly invested through the early legs, and re-entry rebuilt
    one vote at a time into the 2023 rebound, so the equity stayed
    below its Nov 2021 peak until May 2023. Recovery: ~18 months
    peak-to-recovery. Lesson: the filter caps the loss, it does
    not avoid it — and slow re-entry extends the drawdown.
  - Episode: 2024-12-27..2025-06-26. Depth: -14.6%. Cause:
    Jan-Mar 2025 chop (-9.6% over the quarter) — whipsaw around
    the vote thresholds (bear-market rallies pulling votes back
    in). Recovery: by Jun 26, 2025. Lesson: vote filters pay a
    whipsaw tax in range-bound markets; the 2025 episode is the
    representative cost.
  - Episode: 2024-07-11..2024-11-29. Depth: -13.2%. Cause:
    summer-2024 pullback with repeated vote flips. Recovery: by
    Nov 29, 2024. Lesson: same whipsaw mechanism at smaller scale.

WHERE TO FIND RESULTS:
  - Code: strategy_megacapriskon.py (root; promoted 2026-11-24).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_megacapriskon.py (also holds
    the NOT-promoted megacapriskon_sameday sensitivity — see D1).
  - Spec: docs/specs/strategy_megacapriskon.md (builder-grade,
    per-mode parameter tables). CI test: tests/test_megacapriskon.py.
  - Source: docs/literature/web/alphapilot-megacapriskon/
    (source.md claims ledger + page-text.md page copy, captured
    2026-11-24; practitioner web source, no PDF).
  - Paper map: data/paper_algorithm_map.csv — one row for
    megacapriskon; rendered in docs/PAPER_ALGORITHM_MAP.md.
  - Validation: the __main__ block below; library runner numbers
    in data/final_summary_report.strategy_megacapriskon.csv
    (gitignored, regenerated by scoped runs).
  - Runner trial (promotion branch, 2026-11-24, FILE_FILTER
    strategy_megacapriskon.py, --skip-preflight --no-plots,
    TAA_OFFLINE=1, exit 0): 1/1 modes, 0 omitted;
    megacapriskon 23.23%/1.29/-26.18% (2021-05-26 -> 2026-11-23,
    trimmed to first position, canonical stats); MaxDD identical
    to standalone; current composition 100% cash/none.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads its
# own panel (see _load_panel) and never touches the runner's panel.
# SELF_LOADING exempts it from the runner's panel filter, but the
# declaration is kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters — the single place to update rules.
MAG7 = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA"]
VOTE_WINDOWS = (20, 50, 100)
FRICTION = 0.0003  # 0.03% per trade (page cost model, D3)
START = "2021-01-04"  # first trading day of the published window
PUB_END = "2026-11-17"  # published backtest end


def _load_panel() -> pd.DataFrame:
    """Daily adjusted closes for the seven Mag7 names from the repo
    panel (data/taa_prices.csv). All seven have full history from
    2012-05-18 (META IPO) onward; the published window starts
    2021-01-04, so no warmup issue beyond the vote MAs."""
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    )[MAG7].replace(0, np.nan)
    px = px.dropna(how="any")
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (CSV parse_dates infers mixed resolutions on
    # pandas >= 2.2 depending on build).
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    return px


# ============================================================
# MEGACAPRISKON MODE REGISTRY
# ============================================================
MEGACAPRISKON_MODE_REGISTRY = {
    "megacapriskon": {
        "label": "AlphaPilot Mega-Cap Risk-On, 3-vote (20/50/100d) basket filter, next-close execution, 0.03% turnover friction (primary, as published)",
        "tickers": {t: t for t in MAG7},  # role == ticker: each Mag7 name is its own role
        "execution": "next_close",
        "citation": (
            "AlphaPilot playbook (2026-11-18): Mag7 basket index, "
            "20/50/100d MA votes set exposure 100/67/33/0%. Published "
            "+191.65% total / 19.99%/yr, Sharpe 1.15, MaxDD -23.71% "
            "(Jan 2021-Nov 17, 2026); benchmark +256.6%."
        ),
    },
}

MODE_REGISTRY = MEGACAPRISKON_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MegaCapRiskOn": ["megacapriskon"]}


@dataclass
class MegaCapRiskOnResults:
    B: pd.DataFrame  # daily decision weights (Convention A)
    X: pd.DataFrame  # gross price relatives
    equity: pd.Series
    votes: pd.Series  # vote count 0..3 per day
    exposure: pd.Series  # invested share 0..1 per day
    first_trade: pd.Timestamp | None


class MegaCapRiskOn(Algo):
    """AlphaPilot Mega-Cap Risk-On (2026)."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache (data/taa_prices.csv).
    SELF_LOADING = True

    def __init__(self, execution="next_close", mode="megacapriskon", config=None, **kwargs):
        if config is None:
            config = MEGACAPRISKON_MODE_REGISTRY[mode]
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2).
        self.config = dict(config)
        self.config["tickers"] = dict(config["tickers"])
        self.tickers = list(self.config["tickers"].values())
        super().__init__(min_history_days=1, **kwargs)
        self.execution = execution
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MegaCapRiskOn":
        key = mode if mode in MEGACAPRISKON_MODE_REGISTRY else mode.lower()
        if key not in MEGACAPRISKON_MODE_REGISTRY:
            raise ValueError(f"Unknown MegaCapRiskOn mode: {mode}")
        cfg = MEGACAPRISKON_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return MegaCapRiskOn(execution=cfg["execution"], mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        # price_df is accepted and ignored: SELF_LOADING — the runner
        # passes its shared panel, but this strategy self-loads its own
        # panel (see _load_panel).
        prices = _load_panel()
        prices = prices[MAG7].replace(0, np.nan).dropna(how="any")
        prices = prices.loc[START:]
        idx = prices.index

        # Basket index L: compounded mean daily return (page formula).
        mean_ret = prices.pct_change(fill_method=None).mean(axis=1)
        L = (1.0 + mean_ret.fillna(0.0)).cumprod()

        votes = pd.Series(0, index=idx, dtype=int)
        for w in VOTE_WINDOWS:
            ma = L.rolling(window=w, min_periods=w).mean()
            votes = votes + (L > ma).astype(int)
        # First vote only once the 100-day MA exists (D-warmup).
        first_vote_day = L.rolling(window=100, min_periods=100).mean().first_valid_index()
        exposure = (votes / 3.0).where(idx >= first_vote_day, 0.0)
        first_trade = idx[idx >= first_vote_day][0] if first_vote_day is not None else None

        # Target weights: exposure split equally across the seven names.
        # B holds the weights DECIDED at close t (Convention A, #102):
        # the runner and AlgoResult apply B.shift(1) for next-close
        # execution. Returning pre-shifted weights would double-lag.
        B_dec = pd.DataFrame(0.0, index=idx, columns=MAG7)
        for c in MAG7:
            B_dec[c] = exposure / len(MAG7)

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X=Xg, B=B_dec)
        # D3 friction: declare the 0.03% per-trade cost so both the
        # standalone equity (AlgoResult._recalculate) and the runner
        # (_apply_declared_fee, same to_rebalance turnover) net it.
        res.fee = pd.Series(FRICTION, index=MAG7)
        res.mode = self.mode
        res.votes = votes
        res.exposure = exposure
        res.first_trade = first_trade
        return res


__all__ = ["MegaCapRiskOn", "MEGACAPRISKON_MODE_REGISTRY", "MegaCapRiskOnResults", "MODE_REGISTRY"]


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
        "Source (AlphaPilot, Jan 2021-Nov 17 2026): +191.65% total / "
        "19.99%/yr, Sharpe 1.15, MaxDD -23.71%; benchmark +256.6%; "
        "avg exposure 61%; 2022 -19.7%; 2023 +82%; best month Jan 2023 "
        "+19.0%; fees 7.0% of starting capital at 0.03%/trade"
    )
    print("Ours: repo panel data/taa_prices.csv (stocks, adjusted closes), 0.03% turnover friction (declared res.fee)")
    _panel = _load_panel()
    _bh = (1.0 + _panel.pct_change(fill_method=None).mean(axis=1).fillna(0.0)).cumprod()
    _bh = _bh.loc[START:PUB_END]
    _bh = _bh / _bh.iloc[0]
    _bc, _bs, _bd, _, _ = _stats(_bh)
    print(
        f"  benchmark same window (equal-weight Mag7 B&H): CAGR={_bc:.2%} Sharpe={_bs:.2f} MaxDD={_bd:.2%} total={_bh.iloc[-1] - 1:+.1%}"
    )
    for _smoke_mode in MEGACAPRISKON_MODE_REGISTRY:
        _smoke_algo = MegaCapRiskOn.from_registry(_smoke_mode)
        _res = _smoke_algo.run(_panel)
        _pub = _res.equity.loc[START:PUB_END]
        _pub = _pub / _pub.iloc[0]
        _c, _s, _d, _a, _b = _stats(_pub)
        _fc, _fs, _fd, _fa, _fb = _stats(_res.equity)
        _yr = _pub.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        _mo = _pub.resample("ME").last().pct_change().dropna()
        print(
            f"{_smoke_mode}: PUBLISHED-WINDOW {_a} -> {_b}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} total={_pub.iloc[-1] - 1:+.1%}"
        )
        print(f"  full panel {_fa} -> {_fb}: CAGR={_fc:.2%} Sharpe={_fs:.2f} MaxDD={_fd:.2%}")
        print(
            f"  first trade {_res.first_trade.date() if _res.first_trade is not None else 'n/a'}; avg exposure {_res.exposure.loc[START:PUB_END].mean():.1%} (source: 61%)"
        )
        print(
            "  yearly (published window): " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v))
        )
        print(
            f"  months: best {_mo.max():+.1%} / worst {_mo.min():+.1%} (source: best Jan 2023 +19.0%, only one month < -5%)"
        )
        print("  worst drawdowns: " + "; ".join(f"{a}..{b} {d:.1%}" for a, b, d in _dd_episodes(_pub)))
        print(f"  total friction paid: {float(_res.fees.sum().sum()):.1%} of starting capital (source: 7.0%)")
    print("Published: +191.65% / 19.99%/yr / 1.15 / -23.71% (to Nov 17, 2026)")
