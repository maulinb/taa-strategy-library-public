#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Adam Zaremba (2018), "The Momentum Effect in Country-Level
    Stock Market Anomalies", Economic Research-Ekonomska Istraživanja,
    31(1), 703-721. DOI: 10.1080/1331677X.2018.1441045.
    PDF saved at docs/literature/zaremba_country_anomaly_momentum_2018.pdf
    (17 pages, open access via Taylor & Francis).
  - Status: LABELED RECONSTRUCTION (v2, from the full paper; v1
    sandbox_strategy_anomalymom.py was built from the abstract/CXO
    summary only and got a NEGATIVE verdict).
  - What the paper claims:
    * 78 countries, 1995-2015, MSCI indices (Bloomberg), USD, excess
      over US 1m T-Bill. 40 cross-sectional anomalies tested; 16
      selected as reliable.
    * The 16: EP, CFP, EBEV, EBP, SEV (value); StdMom, IntMom
      (momentum); Skew (sign-reversed); AD, ED (quality/indebtedness);
      VaR; Turn, TR (liquidity, sign-reversed); Iss (sign-reversed);
      TR&skew, EP&skew (double-ranks).
    * Anomaly portfolios: rank countries on metric at month t-1
      (accounting lagged t-4), 20th/80th percentile breakpoints ->
      tertiles; 100% long top-tertile / 100% short bottom-tertile
      (zero-investment). For Skew/Turn/TR/Iss the sign is reversed
      (long low, short high) so all have positive expected returns.
    * Momentum ACROSS anomalies (the meta-test, our focus): sort the
      16 anomalies on past returns at month t-1 (sorting periods 3, 6,
      9, 12 months), group into 3 tertiles, equal-weight the anomaly
      returns in month t within each tertile.
    * Table 3 (gross, equal-weighted): 6m sort -> Low 0.23%/mo
      (Sharpe 0.26), Middle 0.56% (0.79), High 0.77% (0.99). 12m sort
      -> Low 0.38% (0.42), Middle 0.52% (0.83), High 0.78% (0.99).
      Monotonic pattern significant for 6-12m sorts (Patton-Timmermann
      MR test). Average pairwise anomaly correlation: 0.10.
    * Table 2 (composite, all 16 equal-weighted): 0.54%/mo, vol 1.69%,
      Sharpe 1.11 (gross).
  - What we implemented (v2):
    The paper's EXACT meta-methodology (tertile sorts on past
    anomaly returns, 3/6/9/12m sorting periods, equal-weighting
    within tertiles), applied to the price-implementable subset of
    anomalies on 15 country ETFs:
      From the paper's 16 (4):
        1. StdMom: 12-1m momentum (top-tertile long / bottom short).
        2. IntMom: t-12 to t-7 momentum (Novy-Marx).
        3. Skew: 12m return skewness; SIGN-REVERSED (long low-skew).
        4. VaR: 12m 5% value-at-risk; long HIGH VaR (Bali & Cakici).
      From the paper's tested-40 but NOT in the 16 (2, labeled):
        5. StMom: 6m momentum (paper: positive but insignificant).
        6. SD: 12m volatility; long LOW vol (paper: no sig. pattern).
    Each anomaly is a monthly-rebalanced L/S tertile portfolio
    (5 long / 5 short of 15 ETFs). The meta-portfolios hold the
    tertile of anomalies for month t, equal-weighted.
    Costs: 0.1%/trade one-way, 1%/yr borrow on shorts (our
    assumptions; the paper reports gross).
  - Our deviations / choices:
    (D1) 6 anomalies vs paper's 16. The other 10 require country-level
         fundamentals (EP/CFP/EBEV/EBP/SEV/AD/ED), volume data
         (Turn/TR), or issuance data -- all unavailable. This is the
         binding constraint; the paper's diversification benefit
         (avg corr 0.10 across 16) cannot be fully replicated with 6
         price-based anomalies.
    (D2) 15-ETF universe vs 78 countries (1995-2015). Our window:
         1997+ (after 12m warmup).
    (D3) Tertiles of 6 = 2/2/2 anomalies per tertile (vs ~5/5/6).
    (D4) StMom and SD are from the tested-40, not the selected-16.
  - Validation: Paper High-tertile (6m): 0.77%/mo, Sharpe 0.99.
    Our numbers: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Second-order momentum: anomalies themselves trend. A value strategy
  that worked over the past 6-12 months keeps working; a faltering one
  keeps faltering. The paper's mechanism: slow diffusion of capital
  across strategies, one level up from stock momentum. The tertile
  sort is the cleanest possible test -- no parameters beyond the
  sorting window.

WHEN IT WORKS:
  When anomaly performance is persistent (trending factor regimes)
  and the anomaly set is diverse (low pairwise correlation). The
  paper's 1995-2015 sample had both.

WHEN IT DOESN'T:
  When anomalies are highly correlated (all driven by the same
  price-momentum factor) or when they mean-revert quickly. With only
  6 price-based anomalies, our set is less diverse than the paper's
  16, which weakens the diversification leg of the claim.

PAPER-UNIQUE ITEMS:
  - Momentum applied to STRATEGIES via tertile sorts (not top-N
    selection) -- the paper's exact §2.4 procedure.
  - Four sorting periods (3/6/9/12m); significance concentrated in
    6-12m.
  - Sign-reversal for Skew (and Turn/TR/Iss, which we can't implement).
  - The composite-vs-winners comparison: composite Sharpe (1.11)
    BEATS the High-tertile Sharpe (0.99) -- diversification sometimes
    beats selection.

DRAWDOWN ANATOMY:
  - high_6m: -50.36% MaxDD; high_12m: -51.56%; composite: -21.35%.
    All from grinding decay, not crashes -- the base anomalies are
    ~zero on this universe (stdmom/intmom/skew/var/sd all |Sharpe|
    < 0.05; only stmom +0.21), so the meta-portfolios bleed slowly.
    Post-2010 high_6m: -2.58% CAGR (vs -0.22% pre-2010). [observed]
    Lesson: second-order momentum needs first-order anomalies that
    actually work; ours don't on 15 ETFs.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_anomalymom2.py
    (this file).
  - v1 (abstract-based): research/sandbox/sandbox_strategy_anomalymom.py
    (NEGATIVE: select -0.55%/-0.07, equal -0.63%/-0.16).
  - Paper Table 3 (gross): 6m High 0.77%/mo Sharpe 0.99; 12m High
    0.78%/mo Sharpe 0.99. Table 2 composite: 0.54%/mo Sharpe 1.11.
  - Our validation 2026-10-18 (1997-08 -> 2026-10, 15 ETFs):
      high_3m:  -1.31% CAGR / -0.30 Sharpe(m) / -49.08% MaxDD
      high_6m:  -1.49% CAGR / -0.35 Sharpe(m) / -50.36% MaxDD
      high_9m:  -1.63% CAGR / -0.38 Sharpe(m) / -52.48% MaxDD
      high_12m: -1.57% CAGR / -0.40 Sharpe(m) / -51.56% MaxDD
      composite: -0.44% CAGR / -0.22 Sharpe(m) / -21.35% MaxDD
    Tertile pattern (6m): Low +0.03, Middle -0.17, High -0.12 %/mo --
    NO monotonicity (paper: 0.23/0.56/0.77). Pairwise anomaly
    correlation 0.03 (paper: 0.10) -- diversification is there, but
    there's nothing to diversify (all anomalies ~zero).
    VERDICT: NEGATIVE. The paper's exact meta-methodology does not
    replicate on the price-implementable subset. The 10 data-blocked
    anomalies (value/quality/liquidity/issuance) likely drove the
    paper's result; without them, there is no anomaly momentum.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The
    meta-level exec mapping stamped month-end weights on the NEXT
    trading day (idx[j0 + 1]) and then applied Bd.shift(1) -- T+2 in
    effect, contradicting the T+1 design. Fixed: weights are stamped
    at the signal close idx[j0]; the single Bd.shift(1) is the only
    lag. (The inner _anomaly_returns T+1 segment was already correct
    and is untouched.) Before -> after (standalone re-run 2026-10-22,
    CAGR / Sharpe(d) / MaxDD): high_6m -1.49%/-0.30/-50.36% ->
    -1.57%/-0.32/-51.82%; composite -0.44%/-0.17/-21.35% ->
    -0.40%/-0.15/-20.50% (all 5 modes re-run; verdict unchanged:
    NEGATIVE).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Do not leave stale documentation. When in doubt, mark
  a section "needs review" rather than leaving it wrong.
"""

import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

UNIVERSE = ["EWA", "EWC", "EWD", "EWG", "EWH", "EWI", "EWJ", "EWK", "EWL", "EWN", "EWO", "EWP", "EWQ", "EWS", "EWU"]

COST = 0.001
BORROW_RATE = 0.01

# Anomaly definitions: (key, in_paper_16)
ANOMALIES = [
    ("stdmom", True),  # 12-1m momentum (in the 16)
    ("intmom", True),  # t-12 to t-7 momentum (in the 16)
    ("skew", True),  # 12m skewness, sign-reversed (in the 16)
    ("var", True),  # 12m 5% VaR, long high (in the 16)
    ("stmom", False),  # 6m momentum (tested-40, not in 16)
    ("sd", False),  # 12m vol, long low (tested-40, not in 16)
]
ANOMALY_KEYS = [k for k, _ in ANOMALIES]


def _load_panel():
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNIVERSE, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[UNIVERSE].replace(0, np.nan).ffill()


def _anomaly_weights(me, k, anomaly):
    """Month-k target L/S tertile weights for one anomaly.

    Long top-tertile / short bottom-tertile (5/5 of 15 ETFs),
    dollar-neutral (0.5 / -0.5).
    """
    w = pd.Series(0.0, index=UNIVERSE)
    n = len(UNIVERSE)
    n_leg = n // 3  # 5
    if anomaly == "stdmom":
        if k - 12 < 0:
            return None
        # 12-1m momentum: return from k-12 to k-1
        mom = me.iloc[k - 1] / me.iloc[k - 12] - 1.0
    elif anomaly == "intmom":
        if k - 12 < 0:
            return None
        # t-12 to t-7 momentum (Novy-Marx)
        mom = me.iloc[k - 7] / me.iloc[k - 12] - 1.0
    elif anomaly == "stmom":
        if k - 6 < 0:
            return None
        mom = me.iloc[k - 1] / me.iloc[k - 6] - 1.0
    elif anomaly == "skew":
        if k - 12 < 0:
            return None
        rets = me.pct_change().iloc[k - 12 : k]
        mom = rets.skew()
        # Sign-reversed: long LOW skew
        mom = -mom
    elif anomaly == "var":
        if k - 12 < 0:
            return None
        rets = me.pct_change().iloc[k - 12 : k]
        # 5% VaR (as positive loss number); long HIGH VaR
        mom = -rets.quantile(0.05)
    elif anomaly == "sd":
        if k - 12 < 0:
            return None
        rets = me.pct_change().iloc[k - 12 : k]
        # Long LOW vol -> negate so "high mom" = low vol
        mom = -rets.std()
    else:
        return None
    if mom.isna().any():
        return None
    r = mom.sort_values(ascending=False)
    for c in r.index[:n_leg]:
        w[c] = 0.5 / n_leg
    for c in r.index[-n_leg:]:
        w[c] = -0.5 / n_leg
    return w


def _anomaly_returns(panel):
    """Monthly L/S returns for each anomaly (T+1 execution)."""
    me = panel.resample("ME").last()
    idx = panel.index
    out = {}
    for anomaly in ANOMALY_KEYS:
        rows = []
        for k, t in enumerate(me.index):
            w = _anomaly_weights(me, k, anomaly)
            if w is None:
                continue
            # T+1: execute at next trading day after month-end t
            j0 = idx.searchsorted(t, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            # Holding month: from j0+1 to next month-end
            me_after = me.index[me.index > t]
            if len(me_after) == 0:
                continue
            end = me_after[0]
            j1 = idx.searchsorted(end, side="right") - 1
            if j1 <= j0:
                continue
            seg = panel.pct_change().iloc[j0 + 1 : j1 + 1].fillna(0.0)
            gross = (1 + seg).prod() - 1
            pr = float((w * gross).sum())
            rows.append((end, pr))
        if rows:
            out[anomaly] = pd.Series(dict(rows)).sort_index()
    return out


def _meta_signals(panel, sort_months=6, tertile="high"):
    """Paper §2.4: sort anomalies on trailing sort_months returns,
    group into tertiles, equal-weight anomaly L/S returns in month t.
    Returns DataFrame of month-end -> country weights.
    """
    me = panel.resample("ME").last()
    idx = panel.index
    anom_rets = _anomaly_returns(panel)
    # Align anomalies to common index
    A = pd.DataFrame(anom_rets).dropna()
    if A.empty:
        return pd.DataFrame()

    rows, dates = [], []
    for k, t in enumerate(me.index):
        # Anomaly returns available strictly before t
        hist = A[A.index < t]
        if hist.empty:
            continue
        # Trailing sort_months return per anomaly
        tail = hist.tail(sort_months)
        if len(tail) < max(3, sort_months // 2):
            continue
        score = (1 + tail).prod() - 1
        score = score.dropna()
        if len(score) < 3:
            continue
        ranked = score.sort_values(ascending=False)
        n = len(ranked)
        n_tert = max(1, n // 3)
        if tertile == "high":
            sel = ranked.index[:n_tert]
        elif tertile == "low":
            sel = ranked.index[-n_tert:]
        elif tertile == "middle":
            sel = ranked.index[n_tert : 2 * n_tert] if n >= 6 else ranked.index[1:2]
        else:  # composite: all
            sel = ranked.index
        # Equal-weight selected anomalies' CURRENT (month-k) L/S weights
        w = pd.Series(0.0, index=UNIVERSE)
        cnt = 0
        for a in sel:
            aw = _anomaly_weights(me, k, a)
            if aw is None:
                continue
            w += aw / len(sel)
            cnt += 1
        if cnt == 0:
            continue
        # Require enough price history
        if me.iloc[k].notna().sum() < 8:
            continue
        rows.append(w)
        dates.append(t)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows, index=pd.DatetimeIndex(dates))


def _run_mode(panel, sort_months, tertile):
    W = _meta_signals(panel, sort_months, tertile)
    idx = panel.index
    exec_dates, exec_w = [], []
    for m in W.index:
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        # Single-lag execution: stamp the weights at the signal close
        # idx[j0] (last trading day at-or-before month-end m); the
        # Bd.shift(1) below is the one T+1 lag, so the new weights first
        # earn the return from idx[j0] to the next trading day.
        exec_dates.append(idx[j0])
        exec_w.append(W.loc[m])
    if not exec_dates:
        return None
    E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates))
    E = E[~E.index.duplicated(keep="last")]
    Bd = E.reindex(idx, method="ffill").fillna(0.0)
    if (Bd.abs().sum(axis=1) > 1e-12).any():
        first = Bd[Bd.abs().sum(axis=1) > 1e-12].index.min()
        Bd = Bd.loc[first:]
    Xg = panel.pct_change().add(1.0).fillna(1.0).loc[Bd.index]
    Be = Bd.shift(1).fillna(0.0)
    turnover = (Bd - Bd.shift(1).fillna(0.0)).abs().sum(axis=1)
    short_notional = (-Be.clip(upper=0.0)).sum(axis=1)
    borrow = short_notional * BORROW_RATE / 252.0
    port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST - borrow
    equity = (1.0 + port.fillna(0.0)).cumprod()
    return Anomalymom2Results(B=Be, X=Xg, equity=equity)


@dataclass
class Anomalymom2Results:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


ANOMALYMOM2_MODE_REGISTRY = {
    "anomalymom2_high_3m": {
        "label": "Zaremba (2018) v2: High-tertile anomalies, 3m sort (paper: 0.67%/mo, Sharpe 0.80)",
        "sort_months": 3,
        "tertile": "high",
        "tickers": UNIVERSE,
        "citation": "Zaremba (2018), Economic Research 31(1). Table 3.",
    },
    "anomalymom2_high_6m": {
        "label": "Zaremba (2018) v2: High-tertile anomalies, 6m sort (paper: 0.77%/mo, Sharpe 0.99) -- headline",
        "sort_months": 6,
        "tertile": "high",
        "tickers": UNIVERSE,
        "citation": "Zaremba (2018), Economic Research 31(1). Table 3.",
    },
    "anomalymom2_high_9m": {
        "label": "Zaremba (2018) v2: High-tertile anomalies, 9m sort (paper: 0.74%/mo, Sharpe 0.93)",
        "sort_months": 9,
        "tertile": "high",
        "tickers": UNIVERSE,
        "citation": "Zaremba (2018), Economic Research 31(1). Table 3.",
    },
    "anomalymom2_high_12m": {
        "label": "Zaremba (2018) v2: High-tertile anomalies, 12m sort (paper: 0.78%/mo, Sharpe 0.99)",
        "sort_months": 12,
        "tertile": "high",
        "tickers": UNIVERSE,
        "citation": "Zaremba (2018), Economic Research 31(1). Table 3.",
    },
    "anomalymom2_composite": {
        "label": "Zaremba (2018) v2: equal-weight all 6 anomalies (paper Table 2: 0.54%/mo, Sharpe 1.11)",
        "sort_months": 6,
        "tertile": "composite",
        "tickers": UNIVERSE,
        "citation": "Zaremba (2018), Economic Research 31(1). Table 2.",
    },
}

MODE_REGISTRY = ANOMALYMOM2_MODE_REGISTRY


class Anomalymom2(Algo):
    """Zaremba (2018) momentum across country-level anomalies (v2)."""

    def __init__(self, sort_months: int = 6, tertile: str = "high", mode: str = "anomalymom2_high_6m", **kwargs):
        super().__init__(min_history_days=800, **kwargs)
        self.sort_months = sort_months
        self.tertile = tertile
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Anomalymom2":
        key = mode if mode in ANOMALYMOM2_MODE_REGISTRY else mode.lower()
        if key not in ANOMALYMOM2_MODE_REGISTRY:
            raise ValueError(f"Unknown anomalymom2 mode: {mode}")
        cfg = ANOMALYMOM2_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Anomalymom2(sort_months=cfg["sort_months"], tertile=cfg["tertile"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> Anomalymom2Results:
        panel = _load_panel()
        res = _run_mode(panel, self.sort_months, self.tertile)
        if res is None:
            raise RuntimeError(f"No signals for mode {self.mode}")
        return res


__all__ = ["Anomalymom2", "ANOMALYMOM2_MODE_REGISTRY", "Anomalymom2Results", "MODE_REGISTRY"]


if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        # monthly stats for paper comparison
        meq = eq.resample("ME").last()
        mr = meq.pct_change().dropna()
        mret = float(mr.mean() * 100)
        msharpe = float(mr.mean() / mr.std() * np.sqrt(12)) if mr.std() > 0 else 0.0
        return cagr, sharpe, maxdd, mret, msharpe, eq.index.min().date(), eq.index.max().date()

    print("Zaremba (2018) v2: momentum ACROSS anomalies (tertile sorts).")
    print("Paper Table 3 (gross): 6m High 0.77%/mo Sharpe 0.99; 12m High 0.78%/mo Sharpe 0.99.")
    for _smoke_mode in ANOMALYMOM2_MODE_REGISTRY:
        _algo = Anomalymom2.from_registry(_smoke_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _s, _d, _mr, _ms, _a, _b = _stats(_eq)
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Sharpe(d)={_s:.2f} "
            f"MaxDD={_d:.2%} | monthly={_mr:.2f}%/mo Sharpe(m)={_ms:.2f} "
            f"({_a} -> {_b})"
        )
