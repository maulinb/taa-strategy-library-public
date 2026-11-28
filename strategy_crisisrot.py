#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sector Rotation in Times of Crises — Sharma et al. (JPM 2022), reconstruction.

SOURCE:
  - Paper: Sharma, S. et al. (2022), "Sector Rotation in Times of Crises,"
    Journal of Portfolio Management. PAYWALLED — reconstructed from the
    published concept (volatility-regime rotation: calm regimes hold a
    diversified/momentum sector basket; crisis regimes rotate to defensive
    sectors and/or T-bills). Exact paper thresholds are NOT public, so
    every parameter below is a labeled reconstruction choice, not the
    paper's number.
  - Replication status: LABELED RECONSTRUCTION (paper paywalled; concept
    reconstructed, parameters ours).
  - What we implemented: monthly rotation over the 9 Select Sector SPDRs
    (1998-12-22 -> present; XLC/XLRE did not exist in the paper window).
    High-volatility-regime signal: 21-day realized vol of the equal-weight
    sector basket, percentile-ranked vs trailing 252 trading days; crisis
    state entered at >=80th pct, exited at <60th pct (hysteresis, our
    choice). Calm: top-5 sectors by trailing 126-day momentum, equal
    weight. Crisis: 50% synthetic 3m T-bill leg + 50% defensive basket
    (XLU/XLP/XLV equal weight). Modes: `crisisrot` (full rule),
    `crisisrot_notbill` (ablation: crisis -> 100% defensive sectors, no
    T-bill leg).
  - Our deviations: (1) paper's exact vol signal unknown — we use a
    21d/252d percentile gate with hysteresis; (2) calm-leg "diversified
    sector basket (or the best-momentum sectors)" implemented as top-5
    6m-momentum (the paper's calm-leg spec is qualitative); (3) crisis
    split 50/50 defensives/T-bills is our choice ("and/or" in the concept);
    (4) T-bill leg is a synthetic DTB3 total-return index (BIL starts
    2007; the paper window starts Dec 1998); (5) universe is the 9
    original SPDRs — XLC (2018) and XLRE (2015) post-date the paper
    window, matching the repo's 9-ETF convention for pre-2018 history.
  - Validation: paper reports +6.6pp/yr over the S&P 500, Dec 1998-Dec
    2020, edge concentrated in crisis periods. OUR run (2000-01-31 ->
    2026-10-09, vol-warmup start, gross of costs, Convention A):
    crisisrot 9.49% CAGR / 0.71 Sharpe / -34.15% MaxDD vs SPY buy-and-hold
    8.55% / 0.49 / -55.19% on the same window — +0.94pp/yr excess, far
    shallower drawdown. Regime decomposition (state at month-end t
    applied to month t+1): crisis months (n=91) strat +4.69% ann vs SPY
    +3.61% (+1.08pp edge); calm months (n=230) strat +11.42% vs SPY
    +10.19% (+1.23pp). crisisrot_notbill (ablation): 9.88% / 0.61 /
    -43.05% — higher CAGR than the full rule but a 9pp deeper MaxDD,
    i.e. the T-bill leg buys drawdown protection, not return. NOT a
    verification of the paper's +6.6pp (different parameters, longer
    window): our reconstruction captures the SHAPE of the claim
    (crisis resilience + positive excess) at a smaller magnitude, and —
    honestly — the excess is NOT concentrated in crisis months the way
    the paper describes (see the 2000-02 episode below).

ALGORITHM INTUITION:
  Equity sectors don't fall together. In calm markets, leadership rotates
  and momentum across sectors persists, so holding the recent winners
  harvests the rotation premium. When volatility spikes into the top
  quintile of its trailing year, the market is repricing risk — the
  concept bets that defensive cash flows (utilities, staples, health
  care) and T-bills draw down far less than cyclicals during those
  episodes, and that the whipsaw cost of false alarms is smaller than the
  crisis losses avoided. The hysteresis band keeps the rule from
  flip-flopping on borderline months.

WHEN IT WORKS:
  Sharp, sustained volatility episodes where defensives/T-bills
  materially outperform cyclicals: 2000-02 (tech bust), 2008 (GFC),
  2020-Q1 (COVID crash), 2022 (rate shock — T-bill leg carries). Works
  when the vol spike is persistent enough to keep the state machine in
  crisis for several months, amortizing the entry/exit whipsaw.

WHEN IT DOESN'T:
  Brief vol spikes that reverse within weeks (e.g., Aug 2015, Dec 2018,
  Apr 2025 tariff shock): the monthly rule enters crisis after the worst
  is over and exits into the rebound, buying the top of defensives.
  Also underperforms in long low-vol bull markets where the top-5
  momentum basket concentrates in 1-2 hot sectors and lags the cap-
  weighted market. The notbill ablation keeps full equity beta in
  crises, so it helps only when defensives alone beat the market.

PAPER-UNIQUE ITEMS:
  - Regime signal: 21-trading-day realized vol of the EW 9-sector basket
    x sqrt(252), percentile-ranked against its own trailing 252-day
    history. Enter crisis at >=80th percentile, exit below the 60th
    (hysteresis) — all evaluated at month-end close, weights apply from
    the next trading day's open (Convention A; the runner shifts B by 1).
  - Calm leg: top-5 of 9 sectors by trailing 126-trading-day total
    return, equal-weighted, rebalanced monthly.
  - Crisis leg: 50% synthetic 3m T-bill index + 50% equal-weight
    XLU/XLP/XLV. The synthetic bill accrues at the prior-month FRED DTB3
    rate (daily: y/100/252, rate lagged one trading day) — no lookahead.
  - Warmup: 252+21 trading days of sector history before the first
    signal (~Jan 2000); no weights emitted before that.
  - Costs: none modeled (gross) — this strategy declares no fee, so
    the runner nets nothing here; where a strategy declares res.fee
    the runner nets it (since 2026-11-19).
    Turnover is moderate (monthly, top-5 rotation + regime flips).

DRAWDOWN ANATOMY: [observed 2000-01-31 -> 2026-10-09 validation runs]
  - crisisrot (-34.15%, peak 2001-03-08, trough 2002-07-23, recovered
    2004-10-04): the dot-com GRIND, not a spike. The 21d-vol percentile
    gate was ON only 12 of 28 months from Sep 2000-Dec 2002 — a slow
    bleed keeps realized vol middling, so the state machine sat in
    "calm" holding top-5 momentum sectors straight through a -45%
    sector-basket drawdown. Mechanism: vol-percentile gates detect
    shocks, not grinds; hysteresis then keeps you OUT of crisis just
    long enough to eat the drawdown. Lesson: this rule protects against
    volatility events (2008: gate on 16/24 months, DD only -29%;
    2022: on 10/12), not against low-vol bear markets. The paper's
    "edge concentrated in crisis periods" does not survive this
    episode in our reconstruction.
  - crisisrot (-29.10%, peak 2008-05-19, trough 2009-03-09, recovered
    2010-01-07): GFC — the gate worked as designed (on 16/24 months),
    but the 50% defensive-equity sleeve still fell ~-40% peak-to-trough
    (XLU/XLP/XLV are not immune when everything correlates to 1) and
    the monthly re-entry lagged the March 2009 bottom by weeks.
    Mechanism: defensive sectors dampen but don't dodge a systemic
    crash; the T-bill half is what kept this at -29% vs SPY's -55%.
    Lesson: half the crisis leg is still equity — size expectations
    accordingly.
  - crisisrot (-21.25%, peak 2020-02-19, trough 2020-03-23, recovered
    2020-09-02): COVID crash — the gate fired (5/12 months of 2020),
    but the crash unfolded in 4 weeks, faster than the monthly decision
    cadence: February's close was still "calm" (top-5 momentum into the
    crash), and the crisis portfolio was only in place for the late-
    March rebound. Mechanism: monthly gates cannot catch a 30-day
    crash; you pay the entry after the damage. Lesson: the rule's value
    is in multi-month stress (2008, 2022), not flash crashes.
  - crisisrot_notbill (-43.05%, peak 2007-12-10, trough 2009-03-09,
    recovered 2011-01-14): the ablation's GFC — 100% defensive equities
    in crisis still drew down -43%, only 12pp better than SPY. This is
    the documented cost of dropping the T-bill leg: same signal, far
    less protection. Kept as the ablation that justifies the bills.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data_loader import load_fred_with_fallback
from result import AlgoResult
from trading_calendar import relabel_month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

CITATIONS = {
    "Sharma": (
        "Sharma, S. et al. (2022). Sector Rotation in Times of "
        "Crises. Journal of Portfolio Management. PAYWALLED — "
        "this file is a labeled reconstruction of the published "
        "concept, not a verified replication."
    ),
}

ASSUMPTIONS = [
    "A1: Vol-regime signal = 21d realized vol of the EW 9-sector basket, "
    "percentile vs trailing 252d; enter crisis >=80th pct, exit <60th pct "
    "(hysteresis). Paper's exact signal is not public.",
    "A2: Calm leg = top-5 sectors by trailing 126d momentum, EW "
    "(paper: 'diversified sector basket (or the best-momentum sectors)').",
    "A3: Crisis leg = 50% synthetic 3m T-bill + 50% EW XLU/XLP/XLV "
    "(paper: 'defensive sectors and/or T-bills' — split is our choice).",
    "A4: 9-sector universe (XLC 2018 / XLRE 2015 post-date the paper "
    "window); no proxy splices, per repo 9-ETF convention.",
    "A5: T-bill leg = synthetic DTB3 total-return index (BIL starts "
    "2007); accrual uses the prior month-end DTB3 rate, lagged one "
    "trading day — no lookahead.",
    "A6: Month-end signals, Convention A execution (runner shifts B by 1 "
    "trading day). No weights before the 273-trading-day vol warmup.",
]

# Ticker roles live in MODE_PARAMS (the single source); the loader helpers
# default to the crisisrot entry. TBILL is synthetic; in the runner's
# _NON_TICKERS, never downloaded.

VOL_WIN = 21  # realized-vol window (trading days)
VOL_REF = 252  # percentile reference window (trading days)
CRISIS_ENTER = 0.80
CRISIS_EXIT = 0.60
MOM_WIN = 126  # calm-leg momentum lookback (trading days)
TOP_N = 5
CRISIS_BILL_SHARE = 0.50

MODE_PARAMS = {
    "crisisrot": {
        "label": "Sharma et al. (2022) crisis sector rotation — vol-regime "
        "gate; calm: top-5 momentum sectors; crisis: 50% T-bills + "
        "50% defensives (LABELED RECONSTRUCTION, paper paywalled)",
        "tickers": {
            "sectors": ["XLU", "XLP", "XLV", "XLK", "XLY", "XLI", "XLB", "XLE", "XLF"],
            "defensives": ["XLU", "XLP", "XLV"],
            "bills": "TBILL",
        },
        "portfolio_type": "long_only",
        "citation": (
            "Sharma et al. (2022), JPM: +6.6pp/yr over S&P 500, "
            "Dec 1998-Dec 2020. Our params differ; validation "
            "target is crisis-period outperformance."
        ),
    },
    "crisisrot_notbill": {
        "label": "Sharma et al. (2022) crisis rotation, ablation — crisis leg is 100% defensive sectors, no T-bill leg",
        "tickers": {
            "sectors": ["XLU", "XLP", "XLV", "XLK", "XLY", "XLI", "XLB", "XLE", "XLF"],
            "defensives": ["XLU", "XLP", "XLV"],
            "bills": "TBILL",  # synthetic T-bill panel column, never held in this mode
        },
        "portfolio_type": "long_only",
        "citation": ("Ablation of crisisrot: isolates the defensive-sector leg from the T-bill leg."),
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # placeholder, replaced below


def _load_sector_panel(sectors=None, tbill=None) -> pd.DataFrame:
    """Daily close panel: 9 sector SPDRs + synthetic T-bill index."""
    if sectors is None:
        sectors = MODE_PARAMS["crisisrot"]["tickers"]["sectors"]
    if tbill is None:
        tbill = MODE_PARAMS["crisisrot"]["tickers"]["bills"]
    sectors = list(sectors)
    cache = ensure_cache("sector_etf_prices_11.parquet")
    px = pd.read_parquet(cache)
    px = px[sectors].copy()
    px.index = pd.to_datetime(px.index)
    px = px.sort_index()
    px = px[px.index.dayofweek < 5]

    # --- Synthetic 3m T-bill total-return index (A5) ---
    dtb3 = load_fred_with_fallback("DTB3")  # monthly %, ffill'd
    dtb3 = pd.to_numeric(dtb3, errors="coerce")
    # dtb3 may be a Series (no .any(axis=1)); drop NA rows robustly
    dtb3_clean = dtb3.dropna() if isinstance(dtb3, pd.Series) else dtb3[dtb3.notna().any(axis=1)]
    dtb3_m = relabel_month_end(dtb3_clean.resample("ME").last(), px.index)
    # Rate for month m = DTB3 published for month m-1 (known at m-1 end),
    # then ffill'd to daily and lagged one trading day for the accrual.
    rate_m = dtb3_m.shift(1)
    rate_d = rate_m.reindex(px.index).ffill() / 100.0 / 252.0
    rate_d = rate_d.shift(1).fillna(0.0)
    bill = (1.0 + rate_d).cumprod()
    px[tbill] = bill
    first = px[sectors].notna().all(axis=1).idxmax()
    return px.loc[first:]


def _crisis_states(px: pd.DataFrame, sectors) -> pd.Series:
    """Monthly crisis flag (hysteresis state machine) at month-end closes."""
    rets = px[list(sectors)].pct_change(fill_method=None)
    mkt = rets.mean(axis=1)
    rv = mkt.rolling(VOL_WIN).std() * np.sqrt(252)
    pct = rv.rolling(VOL_REF).rank(pct=True)
    month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
    warm = px.index[VOL_WIN + VOL_REF]
    month_ends = month_ends[month_ends >= warm]
    states = pd.Series(False, index=month_ends)
    crisis = False
    for me in month_ends:
        p = pct.loc[me]
        if crisis:
            if p < CRISIS_EXIT:
                crisis = False
        elif p >= CRISIS_ENTER:
            crisis = True
        states.loc[me] = crisis
    return states


class CrisisRot(Algo):
    """Sharma et al. (2022) vol-regime sector rotation (reconstruction)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="crisisrot", tickers=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode!r}; expected one of {sorted(MODE_PARAMS)}")
        self.mode = mode
        t = dict(tickers) if tickers is not None else dict(MODE_PARAMS[mode]["tickers"])
        self.tickers = t
        self.sectors = list(t["sectors"])
        self.defensives = list(t["defensives"])
        self.tbill = t["bills"]
        self.investable = self.sectors + [self.tbill]
        self.all_assets = list(self.investable)

    @classmethod
    def from_registry(cls, mode="crisisrot", **kwargs):
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode!r}; expected one of {sorted(MODE_PARAMS)}")
        cfg = MODE_PARAMS[mode]
        return cls(mode=mode, tickers=kwargs.pop("tickers", cfg["tickers"]), **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.investable].dropna(how="all")
        states = _crisis_states(px, self.sectors)
        mom = px[self.sectors].pct_change(MOM_WIN, fill_method=None)

        Bm = pd.DataFrame(np.nan, index=states.index, columns=self.investable)
        for me in states.index:
            row = pd.Series(0.0, index=self.investable)
            if states.loc[me]:
                if self.mode == "crisisrot_notbill":
                    for s in self.defensives:
                        row[s] = 1.0 / len(self.defensives)
                else:
                    row[self.tbill] = CRISIS_BILL_SHARE
                    for s in self.defensives:
                        row[s] = (1.0 - CRISIS_BILL_SHARE) / len(self.defensives)
            else:
                m = mom.loc[me].dropna()
                top = m.nlargest(min(TOP_N, len(m))).index.tolist()
                if not top:
                    continue
                for s in top:
                    row[s] = 1.0 / len(top)
            Bm.loc[me] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.crisis_states = states
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Build the strategy's own daily panel (sector cache + synthetic
        # T-bill) so results don't depend on the runner's ticker union.
        px = _load_sector_panel(self.sectors, self.tbill)
        return self.run_daily_direct(px)


MODE_REGISTRY = {k: CrisisRot for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CrisisRot": ["crisisrot", "crisisrot_notbill"]}


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    px = _load_sector_panel()
    for mode in MODE_PARAMS:
        algo = CrisisRot.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Convention A: B is decision-aligned; shift(1) earns from next open.
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        n_crisis = int(res.crisis_states.sum())
        print(
            f"{mode:20s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:5.2f} / "
            f"{stats['MaxDD']:7.2%}  crisis-months={n_crisis}"
        )
    # Benchmark: SPY buy-and-hold over the same window
    spy = load_prices_with_fallback(["SPY"])["SPY"].ffill()
    spy_r = spy.pct_change().fillna(0)
    beq = (1 + spy_r).cumprod()
    beq = beq.loc[equity.index[0] : equity.index[-1]]
    bs = compute_stats(beq / beq.iloc[0])
    print(
        f"{'SPY buy-and-hold':20s} {beq.index[0].date()} -> "
        f"{beq.index[-1].date()}  {bs['CAGR']:6.2%} / {bs['Sharpe']:5.2f} / "
        f"{bs['MaxDD']:7.2%}"
    )


if __name__ == "__main__":
    main()
