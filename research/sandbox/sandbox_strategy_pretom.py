#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Daniel Nathan, Matti Suominen, Joni Tasa, "The Intramonth
    Momentum Cycle", SSRN 6426026. Posted 23 Mar 2026, revised 4 Jun 2026.
    58 pages. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6426026
    2nd place, Quantpedia Awards 2026.
  - Status: RULE REPLICATION of the paper's headline decomposition. The
    full "dispensability" sort (tax-loss/dividend/salience measure) is NOT
    implemented here — only the tradable 6-day PreTOM timing of a standard
    WML portfolio.
  - Paper's core findings (U.S., 1980-2025, value-weighted WML):
    * Momentum returns concentrate in six trading days per month, the
      "PreTOM" window ending 4 trading days before month-end: days T-9 to
      T-4 relative to the last trading day T of the month.
    * $1 in value-weighted Winners-Minus-Losers grows to $18.78 if held
      ONLY during those six days, vs $2.37 during the rest of the month.
      77% of momentum's cumulative return is earned in 6 days (~29% of
      trading days).
    * The effect is driven by bottom-decile LOSERS underperforming
      (-7.2bp/day extra during the window); winners show no comparable
      concentration. Same loser-driven pattern across 19 developed
      markets.
    * Settlement-cycle reforms validate the timing: the U.S. T+2 -> T+1
      reform (effective 2024-05-28) and the synchronized European
      T+3 -> T+2 transition each shift loser-selling pressure exactly one
      trading day closer to month-end. Pre-reform window T-9..T-4 becomes
      T-8..T-3 post-reform.
    * Momentum crashes concentrate at month-START, not during PreTOM.
  - What we implemented:
    Universe: S&P 500 PIT constituents (repo data/membership/sp500.csv).
    Monthly formation at month-end close; next-close execution; 0.1%/trade;
    cash earns 0%.
    1. At each month-end F, rank PIT members by standard 12-1 momentum:
       P(F_prev)/P(F_12mo_ago) - 1 using month-end closes (most recent
       month skipped), requiring both prices valid (stocks that joined
       the index within the last 12 months are excluded).
    2. Winners = top decile, losers = bottom decile; EQUAL-weighted
       within each leg (see deviation D1). Long winners (+1.0 total),
       short losers (-1.0 total): a dollar-neutral WML with gross 2.0.
    3. pretom_wml: hold the WML ONLY on the 6 PreTOM return-days of the
       hold month (pre-reform: T-9..T-4; from 2024-05-28: T-8..T-3);
       flat/cash on all other days. Decisions are made one close earlier
       (T-10..T-5 / T-9..T-4) so that, under next-close execution, the
       captured close-to-close returns are EXACTLY the paper's 6-day
       windows.
    4. pretom_wml_fullmonth: same monthly WML held every trading day of
       the hold month (negative control).
  - Our deviations:
    (a) D1 equal-weight vs value-weight: the repo OHLCV panel carries no
        market-cap history, so legs are equal-weighted. Direction of the
        concentration claim is unaffected, but levels are not directly
        comparable to the paper's $18.78/$2.37.
    (b) D2 price returns only: the repo S&P 500 panel has no Adj Close
        column, so dividends are excluded (~1.5-2%/yr drag on long-leg
        levels vs a total-return replication).
    (c) D3 window: repo panel starts 2015-01-02, so our backtest covers
        ~2016-02 -> 2026-09 vs the paper's 1980-2025. The 2015-2024
        regime is T+2 (pre-reform window); the May-2024 reform gives us
        ~2.4 years of the T+1 window inside our sample.
    (d) D4 universe: S&P 500 PIT only (~500 large caps) vs the paper's
        broad CRSP universe. The paper finds the effect STRONGEST among
        liquid institutional stocks, so the S&P 500 is a fair testbed;
        small-cap effects are out of scope.
    (e) D5 execution lag: weights decided at close d apply to day d+1
        returns (library convention). Window boundaries are shifted one
        day earlier at decision time so captured returns match the
        paper's windows exactly.
  - Validation: paper 1980-2025: $18.78 (PreTOM) vs $2.37 (rest), 77% of
    cumulative WML return in 6 days. Our window is far shorter; the test
    is QUALITATIVE: the PreTOM leg must capture the MAJORITY of our
    WML's cumulative return. See WHERE TO FIND RESULTS for our numbers.

ALGORITHM INTUITION:
  The paper's bet is that momentum is not (only) about beliefs or priced
  risk — it is equity-market plumbing. Institutions face predictable
  month-end cash demand (settlement obligations, redemptions); to raise
  settled cash they sell their most "dispensable" holdings first: losers
  with embedded tax losses, low foregone dividend income, and salient
  underperformance. That predictable selling pressure lands on loser
  stocks in the six trading days before the settlement cutoff, so a
  winners-minus-losers portfolio earns most of its return in those days
  and nearly nothing the rest of the month. The causal fingerprint is
  the settlement reform: when T+2 became T+1, the pressure moved exactly
  one trading day closer to month-end. The tradable implication: hold
  WML only during the PreTOM window and sit in cash otherwise, cutting
  time-in-market (and crash exposure — crashes live at month-start) by
  ~70% while keeping most of the premium.

WHEN IT WORKS:
  Months with orderly institutional liquidity management: the dash-for-
  cash lands on losers in the PreTOM window and the short leg pays.
  Liquid, institutionally-owned universes (the paper's effect is
  strongest in liquid names — our S&P 500 PIT universe is the sweet
  spot). Regimes where the momentum premium itself is positive; the
  timing overlay concentrates the premium but cannot create it.

WHEN IT DOESN'T:
  Momentum crashes (concentrated at month-start, outside PreTOM — the
  gate avoids them, but the full-month control eats them). Months where
  WML is negative overall: the PreTOM leg still captures most of the
  move, i.e. most of the LOSS. Post-earnings / macro-event months where
  loser selling is swamped by idiosyncratic news flow. If the anomaly
  decays (published 2026, 2nd-place Quantpedia — crowded fast), the
  6-day concentration is the first thing arbitrage would flatten.

PAPER-UNIQUE ITEMS:
  - The 6-trading-day PreTOM gate (T-9..T-4, T-8..T-3 post 2024-05-28)
    as a WML timing overlay — no other library strategy gates momentum
    on settlement-calendar days.
  - The T+1 regime switch at 2024-05-28 hard-coded from the settlement
    reform date (causal identification, not a fitted parameter).
  - The asymmetry: the trade is a bet on LOSER underperformance in the
    window, not winner continuation — winners show no concentration.
  - pretom_wml_fullmonth as a built-in negative control: identical WML,
    no timing, so the PreTOM/rest-of-month decomposition is exact.

DRAWDOWN ANATOMY:
  - Episode: momentum crashes live at MONTH-START (paper), outside the
    PreTOM window. [observed by source] The gate structurally avoids
    them; the full-month control does not. Our window's crashes (e.g.
    Mar 2020, 2022 bear) will show this split.
  - Episode: months where the 12-1 signal is stale — a fast reversal
    right after formation leaves the WML holding yesterday's losers
    into a rebound; the PreTOM leg then captures most of the whipsaw
    loss. [inferred from mechanism]
  - Lesson (paper): PreTOM profits are NOT compensation for crash risk
    (crashes happen elsewhere in the month), so the timing overlay does
    not earn a risk premium — it harvests a liquidity cycle. If the
    cycle compresses, the edge vanishes without a "risk" story to fall
    back on.
  - Observed (our window, 2016-2026): full-month WML MaxDD -60.30% vs
    gated -42.53% — the gate cut the worst drawdown by ~18pp, consistent
    with crashes living outside the PreTOM window. The Nov-2020
    momentum-crash month (-22.6% ours, -12.6% UMD) still hurt the gated
    leg: the gate avoids crash TIMING, not negative-premium months.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_pretom.py (this file).
  - Data: repo panel data/sp500_ohlcv.parquet (2015-01-02 -> 2026-10-09,
    price-only) + data/membership/sp500.csv (PIT).
  - Paper numbers: 1980-2025 value-weighted WML: $1 -> $18.78 (PreTOM
    days only) vs $2.37 (rest of month); 77% of cumulative return in
    the 6-day window.
  - Our smoke-run numbers (2016-02 -> 2026-09, S&P 500 PIT,
    EQUAL-weighted legs, price-only, 0.1%/trade, next-close execution,
    128 months formed):
      pretom_wml:            NET CAGR -2.86% / Sharpe -0.15 / MaxDD -42.53%;
                             gross $1 -> $1.23; ~4.0 turnover/month
      pretom_wml_fullmonth:  NET CAGR -3.30% / Sharpe  0.01 / MaxDD -60.30%;
                             gross $1 -> $0.81; ~1.1 turnover/month
    Decomposition of the SAME monthly WML (gross, no costs):
      $1 -> PreTOM $1.23 | full-month $0.85 | rest-of-month $0.70
      (1.23 x 0.70 = 0.86 checks the multiplicative split).
      Per-day: WML averages +3.9bp/day on PreTOM days (n=768) vs
      -0.3bp/day on all other days (n=1913).
    WML engine check: our monthly full-month WML correlates 0.871 with
    the French UMD momentum factor over 2016-02 -> 2026-09 (ours
    -0.09%/mo mean, 6.50% std vs UMD +0.06%/mo, 4.06% — equal-weighted
    S&P deciles are noisier than value-weighted NYSE-breakpoint UMD,
    as expected); worst/best months line up directionally.
  - VERDICT: QUALITATIVE REPLICATION, honest negative on tradability.
    The paper's signature replicates on our window: ALL of the WML's
    relative outperformance accrues in the 6 PreTOM days (+3.9bp/day
    vs -0.3bp/day outside; PreTOM leg +23% gross while the rest-of-
    month leg lost -30%). The $18.78/$2.37 RATIO cannot replicate here
    because 2016-2026 momentum was cumulatively negative on our
    universe (gross full-month WML $1 -> $0.85), so the paper's share
    metric is undefined; plus D1/D2/D4 (equal-weight, price-only,
    S&P-only). Net of 0.1%/trade the gated strategy loses money:
    the ~4.0/month turnover (enter+exit flips of a 2.0-gross book)
    costs ~4.9%/yr against a ~1.9%/yr gross edge. The paper's numbers
    are gross of costs. The concentration is real; the net edge at
    retail costs is not (on this window).
  - Paper map row: added only if/when promoted to strategy_pretom.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# Per-algorithm parameters — the single place to update rules.
MOM_SKIP = 1  # skip most recent month (12-1 momentum)
MOM_FORM = 12  # formation lookback in months
DECILE = 0.10  # winner/loser decile cutoffs
MIN_UNIVERSE = 60  # need >= 60 ranked names (deciles >= 6)
REFORM_DATE = pd.Timestamp("2024-05-28")  # US T+2 -> T+1 settlement reform
COST = 0.001  # 0.1% per trade (turnover-based)


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px[px.index.dayofweek < 5]


def _load_membership() -> pd.DataFrame:
    m = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> list:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return sub["ticker"].unique().tolist()


# ============================================================
# PRETOM MODE REGISTRY
# ============================================================
PRETOM_MODE_REGISTRY = {
    "pretom_wml": {
        "label": "PreTOM-gated WML (headline: hold momentum only in the 6-day window)",
        "gate": True,
        "citation": (
            "Nathan/Suominen/Tasa 2026: value-weighted WML held only during "
            "the six PreTOM trading days (T-9..T-4; T-8..T-3 after the "
            "2024-05-28 T+1 reform) turned $1 into $18.78 over 1980-2025 "
            "vs $2.37 the rest of the month. Flat/cash otherwise."
        ),
    },
    "pretom_wml_fullmonth": {
        "label": "Same WML held all month (negative control)",
        "gate": False,
        "citation": (
            "Negative control for pretom_wml: identical monthly 12-1 "
            "decile WML with no timing gate, so the PreTOM/rest-of-month "
            "decomposition is exact."
        ),
    },
}

MODE_REGISTRY = PRETOM_MODE_REGISTRY


@dataclass
class PretomResults:
    B: pd.DataFrame  # daily weights (executed t -> t+1)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    equity_gross: pd.Series  # before costs (for the paper's decomposition)
    pretom_days: pd.Series  # bool: return-day is a PreTOM day


class PretomWml(Algo):
    """Intramonth momentum cycle: WML held only during the PreTOM window."""

    def __init__(self, gate=True, mode="pretom_wml", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.gate = gate
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PretomWml":
        key = mode if mode in PRETOM_MODE_REGISTRY else mode.lower()
        if key not in PRETOM_MODE_REGISTRY:
            raise ValueError(f"Unknown PreTOM mode: {mode}")
        cfg = PRETOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return PretomWml(gate=cfg["gate"], mode=key, **kwargs)

    def _build(self):
        """Shared engine: returns decision-day weight frames + metadata."""
        prices = _load_panel().replace(0, np.nan)
        m = _load_membership()
        idx = prices.index
        loc = {t: k for k, t in enumerate(idx)}

        # Last trading day of each calendar month.
        me = pd.Series(idx, index=idx).resample("ME").max()
        me = me.dropna().unique()
        me = pd.DatetimeIndex(sorted(me))
        # Drop a trailing INCOMPLETE month (panel ends mid-month): its
        # "month-end" is not a true month-end, so neither formation nor the
        # PreTOM window anchored on it is defined.
        last_cal_end = (me[-1] + pd.offsets.MonthEnd(0)).normalize()
        if me[-1].normalize() != last_cal_end:
            me = me[:-1]
        if len(me) < MOM_FORM + 3:
            raise ValueError("Panel too short for 12-1 formation")

        cols = prices.columns.tolist()
        W_pre = pd.DataFrame(0.0, index=idx, columns=cols)  # gated
        W_full = pd.DataFrame(0.0, index=idx, columns=cols)  # control
        pretom_day = pd.Series(False, index=idx)  # return-day tags
        months_run = 0

        for i in range(MOM_FORM, len(me) - 1):
            F = me[i]  # formation close: end of month m
            T = me[i + 1]  # hold month m+1 ends at T
            d_sig1, d_sig0 = me[i - MOM_SKIP], me[i - MOM_FORM]
            members = set(_pit_members(m, F))
            if not members:
                continue
            px1 = prices.loc[d_sig1]
            px0 = prices.loc[d_sig0]
            mom = px1 / px0 - 1.0
            valid = mom.dropna()
            valid = valid[[c for c in valid.index if c in members]]
            if len(valid) < MIN_UNIVERSE:
                continue
            hi = valid.quantile(1.0 - DECILE)
            lo = valid.quantile(DECILE)
            winners = valid[valid >= hi].index.tolist()
            losers = valid[valid <= lo].index.tolist()
            if not winners or not losers:
                continue
            w = {}
            for tkr in winners:
                w[tkr] = 1.0 / len(winners)
            for tkr in losers:
                w[tkr] = -1.0 / len(losers)

            pF, pT = loc[F], loc[T]
            post = T >= REFORM_DATE
            # Paper return-windows (close-to-close days whose returns we earn):
            #   pre-reform  T-9..T-4 ; post-reform T-8..T-3.
            # Decisions are made one close earlier (next-close execution).
            if post:
                r0, r1 = pT - 8, pT - 3
            else:
                r0, r1 = pT - 9, pT - 4
            d0, d1 = r0 - 1, r1 - 1
            assert d0 > pF, f"window decision {idx[d0].date()} not after formation {F.date()}"
            wdays = pd.Series(w)
            W_pre.loc[idx[d0] : idx[d1], wdays.index] = wdays.values
            W_full.loc[idx[pF] : idx[pT - 1], wdays.index] = wdays.values
            pretom_day.loc[idx[r0] : idx[r1]] = True
            months_run += 1

        return W_pre, W_full, pretom_day, months_run, idx

    def run(self, price_df: pd.DataFrame = None) -> PretomResults:
        W_pre, W_full, pretom_day, months_run, idx = self._build()
        W = W_pre if self.gate else W_full

        prices = _load_panel().replace(0, np.nan).loc[idx]
        # Trim leading warmup (no zero-filling through formation warmup).
        first = W.abs().sum(axis=1)
        first = first[first > 1e-12]
        start = first.index.min() if not first.empty else idx[0]
        W = W.loc[start:]
        pretom_day = pretom_day.loc[start:]

        Xg = prices.pct_change().add(1.0).fillna(1.0).loc[W.index]
        Be = W.shift(1).fillna(0.0)  # next-close execution
        turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
        gross = (Be * (Xg - 1.0)).sum(axis=1)
        net = gross - turnover * COST
        equity = (1.0 + net.fillna(0.0)).cumprod()
        equity_gross = (1.0 + gross.fillna(0.0)).cumprod()
        return PretomResults(B=Be, X=Xg, equity=equity, equity_gross=equity_gross, pretom_days=pretom_day)


__all__ = ["PretomWml", "PRETOM_MODE_REGISTRY", "PretomResults", "MODE_REGISTRY"]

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
        "Paper (1980-2025, value-weighted WML): $1 -> $18.78 (PreTOM 6 days "
        "only) vs $2.37 (rest of month); 77% of cumulative return in window."
    )
    print(
        "Ours: ~2016-02 -> 2026-09, S&P 500 PIT, EQUAL-weighted legs "
        "(no market-cap history), price-only, 0.1%/trade, next-close exec."
    )

    _algo = PretomWml(gate=True)
    _W_pre, _W_full, _pday, _nmo, _idx = _algo._build()
    print(f"months formed: {_nmo}")

    # Sample window sanity check (a pre-reform and a post-reform month).
    _prices = _load_panel()
    _me = pd.Series(_idx, index=_idx).resample("ME").max().dropna().unique()
    _me = pd.DatetimeIndex(sorted(_me))
    if _me[-1].normalize() != (_me[-1] + pd.offsets.MonthEnd(0)).normalize():
        _me = _me[:-1]
    for _T in [pd.Timestamp("2019-05-31"), pd.Timestamp("2025-05-30")]:
        _T = _me[pd.DatetimeIndex(_me).get_indexer([_T], method="nearest")[0]]
        _pT = _idx.get_loc(_T)
        _post = _T >= REFORM_DATE
        _r = (_pT - 8, _pT - 3) if _post else (_pT - 9, _pT - 4)
        print(
            f"  T={_T.date()} ({'post' if _post else 'pre'}-reform) "
            f"PreTOM return-days: {_idx[_r[0]].date()} -> {_idx[_r[1]].date()}"
        )

    _res = {}
    for _smoke_mode in PRETOM_MODE_REGISTRY:
        _a = PretomWml.from_registry(_smoke_mode)
        _r = _a.run()
        _res[_smoke_mode] = _r
        _c, _s, _d, _st, _en = _stats(_r.equity)
        _cg = float(_r.equity_gross.iloc[-1])
        _to = float((_r.B - _r.B.shift(1).fillna(0.0)).abs().sum(axis=1).mean() * 21)
        print(
            f"{_smoke_mode}: NET CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
            f"gross $1->${_cg:.2f} (~{_to:.1f} turnover/mo) [{_st} -> {_en}]"
        )

    # Decomposition of the SAME monthly WML (gross): PreTOM leg vs rest.
    _W_rest = _W_full - _W_pre
    _legs = {"pretom": _W_pre, "full": _W_full, "rest": _W_rest}
    _eq = {}
    _prices2 = _load_panel().replace(0, np.nan)
    for _name, _W in _legs.items():
        _W = _W.loc[_res["pretom_wml"].equity.index]
        _X = _prices2.pct_change().add(1.0).fillna(1.0).loc[_W.index]
        _Be = _W.shift(1).fillna(0.0)
        _g = (_Be * (_X - 1.0)).sum(axis=1)
        _eq[_name] = float((1.0 + _g.fillna(0.0)).cumprod().iloc[-1])
    _share = (_eq["pretom"] - 1.0) / (_eq["full"] - 1.0) if _eq["full"] != 1.0 else float("nan")
    print(
        f"DECOMPOSITION (gross, same WML): $1 -> PreTOM ${_eq['pretom']:.2f} "
        f"| full-month ${_eq['full']:.2f} | rest-of-month ${_eq['rest']:.2f}"
    )
    print(f"  PreTOM share of cumulative WML return: {_share:.1%} (paper: 77% over 1980-2025)")

    # Per-day return stats: is the premium concentrated on PreTOM days?
    _Xf = _prices2.pct_change().fillna(0.0)
    _Bf = _W_full.loc[_res["pretom_wml"].equity.index].shift(1).fillna(0.0)
    _rd = (_Bf * _Xf.loc[_Bf.index]).sum(axis=1)
    _pm = _res["pretom_wml"].pretom_days
    _rp, _rr = _rd[_pm], _rd[~_pm]
    print(
        f"  WML avg daily return: PreTOM days {_rp.mean() * 1e4:.1f}bp "
        f"(n={len(_rp)}) vs rest {_rr.mean() * 1e4:.1f}bp (n={len(_rr)})"
    )
