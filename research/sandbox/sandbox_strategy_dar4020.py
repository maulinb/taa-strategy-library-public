#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Baltussen, G., Martens, M. & van der Linden, L. (2025),
    "The Best Defensive Strategies: Two Centuries of Evidence", SSRN
    5815464 (posted 1 Dec 2025; written 25 Nov 2025). Financial Analyst
    Journal 2026 (per searcher).
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5815464
    Abstract page saved at docs/literature/web/dar4020/ (SSRN blocks
    anonymous PDF download; see DOWNLOAD_LOG.md).
  - The paper's defensive horse-race over 220 years of global history
    finds that "multi-asset defensive strategies, particularly a
    return-enhanced version of the Defensive Absolute Return (DAR)
    portfolio introduced by Cavaglia et al. (2022) and trend-following,
    provide the most effective downside protection."
  - Status: RULE REPLICATION (ETF-adapted) of the paper's return-enhanced
    DAR construction. The paper's 24 factors are long-run factor-index
    series (value, momentum, quality, low-risk, trend, ...); we replicate
    with 24 liquid factor ETFs from the repo panel (exact list below).
  - Rules (per the verified summary):
      * Monthly cadence. Benchmark: 60/40 index (60% SPY / 40% AGG,
        monthly-rebalanced).
      * Each month-end: 60-month rolling correlation of each factor's
        monthly returns vs the 60/40 monthly returns.
      * Portfolio: LONG the 40% of factors most NEGATIVELY correlated to
        60/40, SHORT the 20% most POSITIVELY correlated, equal-weighted
        within each leg. (Return-enhanced asymmetry vs Cavaglia, Hua, Fan
        & Wang (2022)'s original symmetric 33%-tercile DAR, which is
        near-zero long-run return by construction; the 40/20 asymmetry
        creates net long factor-premia exposure.)
      * T+1 execution, 0.1%/trade.
  - Weighting interpretation (documented assumption): each SELECTED
    factor gets the same absolute weight w0 = 1/(n_long + n_short), so
    gross exposure is 1.0 and the 40/20 split yields a structural net
    long tilt of +1/3 (long leg sums to +2/3, short leg to -1/3). The
    alternative dollar-neutral reading (each leg sums to +/-1) would
    give net zero and contradict the paper's "net long factor-premia
    exposure" claim, so it is rejected. The symmetric 33/33 control is
    exactly dollar-neutral under this rule.
  - Our deviations:
    (a) D1 universe: 24 liquid factor ETFs (all with >=60 months history
        in data/taa_prices.csv) vs the paper's 24 long-run factor-index
        series. Long-only ETFs, not long-short factor portfolios: the
        negative-correlation leg is dominated by bonds/gold/dollar, the
        short leg by equity factors — the mechanism (structurally
        negative 60/40 beta) is preserved but the composition differs.
    (b) D2 dynamic entry: a factor joins the live universe once it has
        60 valid monthly returns; the backtest starts when >=12 factors
        qualify (~2009-02) and the universe grows to the full 24 by
        ~2018-07. The paper's factors all start in the 1800s-1900s; ETFs
        did not exist then.
    (c) D3 price-only: repo panel has no distributions, so the 60/40
        benchmark and factor returns exclude dividends/coupons (the paper
        uses total return). Monthly correlations are barely affected;
        benchmark CAGR is understated ~1.5-2pp/yr.
    (d) D4 no dedicated trend/CTA factor: DBMF (2019-05) and CTA
        (2022-03) have <60 months for most of the window and are excluded;
        trend exposure is proxied by duration (TLT/IEF) and commodity
        (DBC) factors, whose crisis correlations behave similarly.
    (e) D5 short-borrow cost: 1.0%/yr on short-leg notional (stated
        assumption; the paper is silent on borrow costs in the summary).
    (f) D6 interior data gaps (max 4 daily closes observed) are
        forward-filled at load; leading pre-inception NaNs preserved.
  - Validation: the paper's headline numbers are CONDITIONAL, not a
    CAGR: in the 10% worst 60/40 months DAR delivers positive average
    returns, works more often than not (hit rate >50%), and reacts
    immediately at drawdown starts (structurally negative 60/40 beta).
    Our window (see WHERE TO FIND RESULTS): dar4020 conditional stats
    vs these qualitative targets, reported honestly.

ALGORITHM INTUITION:
  The bet: factors whose recent 5-year return co-movement with 60/40 is
  most negative are the ones that zig when 60/40 zags — they are the
  live hedge set. Buying them and shorting the most pro-cyclical
  factors builds a portfolio with structurally negative 60/40 beta, so
  it pays off exactly when the benchmark suffers (crisis alpha), funded
  the rest of the time by the net-long factor-premia tilt (the 40/20
  asymmetry). It is a defensive overlay, not a return engine: expect a
  modest/negative unconditional CAGR with positive skew — the return
  shows up in the left tail of 60/40.

WHEN IT WORKS:
  Drawdown starts and protracted 60/40 selloffs: the negative-beta leg
  (duration, gold, dollar) rallies into equity stress while the short
  equity-factor leg profits from the factor selloff. The paper finds it
  "reacts immediately at drawdown starts" — the correlation sort
  refreshes monthly, so newly defensive factors rotate in quickly.
  Works when factor correlations are regime-stable enough that the
  trailing 60-month sort still describes next month.

WHEN IT DOESN'T:
  Sharp V-shaped recoveries (the short equity leg bleeds as pro-cyclical
  factors snap back); bond bear markets where duration — the usual
  negative-correlation anchor — correlates positively with equities
  (e.g. 2022, when the 60-month window still labeled bonds defensive);
  calm bull markets, where the strategy earns only the small net-long
  tilt minus turnover and borrow costs. Correlation-regime breaks make
  the 60-month lookback stale.

PAPER-UNIQUE ITEMS:
  - The 60-month rolling factor-vs-60/40 correlation SORT as the sole
    allocation signal (no momentum, no vol targeting).
  - The asymmetric 40%-long / 20%-short split (return-enhanced DAR) vs
    the symmetric 33/33 original — the asymmetry IS the enhancement.
  - Structurally negative 60/40 beta "by construction", verified
    conditionally (worst-decile months), not via headline CAGR.

DRAWDOWN ANATOMY:
  - Episode: Aug 2011 -> Dec 2024, -37.21% over 13.3 years. [observed]
    The strategy peaked 2011-08-22 (right after banking +3.86% in the
    Aug-2011 EU-crisis month) and bled slowly for 13 years. Mechanism:
    the structural short of equity factors (IVW/VUG/QUAL/SPHQ/VIG) paid
    a massive bull-market premium 2012-2024 while the long defensive leg
    (bonds/gold/dollar) earned bond-like returns minus turnover/borrow.
    Unrecovered as of 2026-10. Lesson: DAR is an insurance premium, not
    an engine — its unconditional CAGR is SUPPOSED to be poor; judge it
    only on the left tail of 60/40.
  - Episode: 2022 joint stock/bond selloff. [observed] The 60-month
    window still labeled duration defensive, so the long leg held
    TLT/IEF/TIP into a historic bond drawdown. DAR was -1.08% in
    Sep-2022 (60/40: -7.20%) and roughly flat across the 2022 worst
    months — the short equity leg offset the bond losses, but the
    long leg contributed nothing. Lesson: inflation-driven joint
    selloffs are the correlation-regime break this sort cannot see.
  - Episode: Mar 2020, -2.36% vs 60/40 -7.70%. [observed] Worked as
    designed: the negative-beta construction reacted immediately at the
    drawdown start; the monthly refresh then rotated into newly
    defensive factors for the rebound.
  - Lesson: drawdowns come from (a) the multi-year insurance bleed in
    bull markets and (b) correlation-regime breaks (2022-style), not
    from the factor premia themselves.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_dar4020.py (this file).
  - Data: repo panel data/taa_prices.csv (daily, price-only; window
    2010-08-31 -> 2026-10-18 after dynamic universe entry; 12 -> 24
    factors; avg monthly turnover 4.9% of gross).
  - Paper targets (conditional, qualitative): worst-decile 60/40 months
    -> positive average DAR return, hit rate >50%, negative 60/40 beta.
  - Smoke run 2026-10-18 (price-only, T+1, 0.1%/trade, 1%/yr borrow):
      dar4020:     CAGR -1.96% / Sharpe -0.39 / MaxDD -37.21%
      dar4020_sym: CAGR -5.33% / Sharpe -0.69 / MaxDD -60.75%
      60/40 benchmark on window: +9.90% CAGR (price-only).
    Conditional (20 worst-decile 60/40 months, threshold -2.66%/mo):
      dar4020:     avg +0.63%/mo PASS(>0); hit rate 65% PASS(>50%);
                   corr -0.25, beta -0.11 (negative PASS)
      dar4020_sym: avg +2.34%/mo; hit rate 100%; corr -0.79, beta -0.50
    Worst single months: 2020-03 DAR -2.36% vs 60/40 -7.70%;
    2022-09 DAR -1.08% vs 60/40 -7.20%.
  - VERDICT: VALIDATED on the paper's actual claims. All three
    conditional targets pass for the headline 40/20 mode. The negative
    unconditional CAGR is EXPECTED for a defensive overlay (insurance
    premium through the 2010-2026 bull market), not a replication
    failure. The symmetric control is much worse unconditionally
    (-5.33% vs -1.96%), confirming the 40/20 asymmetry is the return
    enhancement — though more negative than the paper's "near-zero",
    because our long-only-ETF universe (D1) shorts high-drift equity
    factors while the paper's long-short factor legs are ~zero-drift.
    The control's stronger conditional stats (100% hit rate) are the
    purer-hedge arithmetic of its larger short leg, at the cost of a
    deeper bull-market bleed.
  - Paper map row: added only if/when promoted to strategy_dar4020.py.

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

# ------------------------------------------------------------------
# 24-factor ETF universe. Every series has >=60 months of history in
# data/taa_prices.csv (first-available dates from the 2026-10-18
# inventory; all price-only). A factor joins the live universe once it
# has 60 valid monthly returns; the backtest starts at >=12 factors.
# ------------------------------------------------------------------
#   factor  style                     first daily obs
UNIVERSE = [
    "MTUM",  # momentum (US)               2013-04-18
    "VLUE",  # value (US)                  2013-04-18
    "QUAL",  # quality (US)                2013-07-18
    "USMV",  # low volatility (US)         2011-10-20
    "PDP",  # momentum (US, DWA)          2007-03-01
    "IVE",  # value (S&P 500)             2000-05-26
    "IVW",  # growth (S&P 500)            2000-05-26
    "VTV",  # value (US large)            2004-01-30
    "VUG",  # growth (US large)           2004-01-30
    "IWM",  # size (US small)             2000-05-26
    "IWD",  # value (Russell 1000)        2000-05-26
    "EFV",  # value (EAFE)                2005-08-05
    "DLS",  # size/income (intl small)    2006-06-16
    "SPHQ",  # quality (S&P 500)           2005-12-06
    "VIG",  # dividend growth (quality)   2006-05-02
    "VYM",  # high dividend               2006-11-16
    "TLT",  # duration (long Treasury)    2002-07-30
    "IEF",  # intermediate Treasury       2002-07-30
    "HYG",  # credit (high yield)         2007-04-11
    "TIP",  # inflation-linked            2003-12-05
    "GLD",  # gold                        2004-11-18
    "DBC",  # commodity basket            2006-02-06
    "VNQ",  # REIT                        2004-09-29
    "UUP",  # US dollar (currency)        2007-03-01
]
# Excluded (documented): SIZE (redundant with IWM); DBMF/QMOM/IMOM/AVUV/
# AVDV (insufficient 60m history for most of the window); CTA (4.6y);
# SPLV (not in panel; USMV covers low-vol).

BENCH_EQ, BENCH_BD = "SPY", "AGG"  # 60/40 benchmark legs
BENCH_W_EQ = 0.60  # monthly-rebalanced

CORR_WINDOW = 60  # months of trailing correlation
MIN_FACTORS = 12  # minimum live universe size to start trading
COST = 0.001  # 0.1% per trade
BORROW = 0.01  # 1.0%/yr short-borrow assumption (short-leg notional)


def _load_panel() -> pd.DataFrame:
    """Daily closes for the factor universe + 60/40 legs (price-only).

    Interior NaN closes (short data gaps; max 4 days observed in the
    2026-10-18 inventory) are forward-filled — a missing daily close
    carries the last valid price. Leading pre-inception NaNs are
    preserved so the 60-month history gate keeps working.
    """
    cols = ["Date"] + UNIVERSE + [BENCH_EQ, BENCH_BD]
    df = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=cols, parse_dates=["Date"]).sort_values(
        "Date"
    )
    px = df.set_index("Date")
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    return px.replace(0, np.nan).ffill()


def _month_end_days(px: pd.DataFrame) -> pd.DatetimeIndex:
    """Actual last trading day of each calendar month."""
    return px.groupby(px.index.to_period("M"), sort=True).tail(1).index


def _leg_counts(n: int, mode: str):
    """(n_long, n_short) per the paper's asymmetric / symmetric splits."""
    if mode == "dar4020_sym":
        k = int(round(n / 3.0))
        return k, k
    # dar4020: 40% long (most negative corr), 20% short (most positive)
    return int(round(0.40 * n)), int(round(0.20 * n))


# ============================================================
# DAR4020 MODE REGISTRY
# ============================================================
DAR4020_MODE_REGISTRY = {
    "dar4020": {
        "label": "Return-enhanced DAR: long 40% most neg-corr, short 20% "
        "most pos-corr vs 60/40 (Baltussen et al. 2025)",
        "mode": "dar4020",
        "citation": (
            "Baltussen/Martens/van der Linden (2025, SSRN 5815464): 60m "
            "rolling factor-vs-60/40 correlation sort; 40/20 asymmetric "
            "legs, equal absolute weight per selected factor (gross 1.0, "
            "net +1/3 long tilt)."
        ),
    },
    "dar4020_sym": {
        "label": "Original symmetric DAR: 33/33 terciles (Cavaglia et al. 2022), negative control",
        "mode": "dar4020_sym",
        "citation": (
            "Cavaglia, Hua, Fan & Wang (2022) original DAR: symmetric "
            "33%-tercile long/short, dollar-neutral — near-zero long-run "
            "return by construction. Negative control for the 40/20 "
            "asymmetry."
        ),
    },
}

MODE_REGISTRY = DAR4020_MODE_REGISTRY


@dataclass
class Dar4020Results:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    monthly: pd.DataFrame  # per-selection diagnostics (n_long/n_short/corr range)


class Dar4020(Algo):
    """Defensive Absolute Return overlay (Baltussen/Martens/van der Linden 2025)."""

    def __init__(self, mode="dar4020", **kwargs):
        super().__init__(min_history_days=CORR_WINDOW * 21 + 30, **kwargs)
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Dar4020":
        key = mode if mode in DAR4020_MODE_REGISTRY else mode.lower()
        if key not in DAR4020_MODE_REGISTRY:
            raise ValueError(f"Unknown DAR4020 mode: {mode}")
        kwargs.pop("mode", None)
        return Dar4020(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> Dar4020Results:
        px = _load_panel()
        idx = px.index
        me_days = _month_end_days(px)
        me = px.loc[me_days]
        mr = me.pct_change(fill_method=None)  # monthly simple returns
        bench = BENCH_W_EQ * mr[BENCH_EQ] + (1 - BENCH_W_EQ) * mr[BENCH_BD]

        # Live universe per month-end: factors with a full 60m return history.
        valid = mr[UNIVERSE].notna()
        nqual = (valid.rolling(CORR_WINDOW, min_periods=CORR_WINDOW).sum() == CORR_WINDOW).sum(axis=1)
        sel_dates = nqual[nqual >= MIN_FACTORS].index

        monthly_w = pd.DataFrame(0.0, index=sel_dates, columns=UNIVERSE)
        diag = []
        for t in sel_dates:
            win = mr.loc[:t].tail(CORR_WINDOW)
            b = bench.loc[win.index].values
            # factors with a complete 60m window ending at t
            ok = win[UNIVERSE].notna().all(axis=0)
            facs = [f for f in UNIVERSE if ok[f]]
            if len(facs) < MIN_FACTORS:
                continue
            R = win[facs].values  # (60, k)
            bstd = b.std()
            fstd = R.std(axis=0)
            good = (fstd > 0) & np.isfinite(fstd) & (bstd > 0)
            facs = [f for i, f in enumerate(facs) if good[i]]
            R = R[:, good]
            k = len(facs)
            if k < MIN_FACTORS:
                continue
            Rc = R - R.mean(axis=0, keepdims=True)
            bc = b - b.mean()
            corr = (Rc * bc[:, None]).sum(axis=0) / (np.sqrt((Rc**2).sum(axis=0) * (bc**2).sum()))
            corr = np.where(np.isfinite(corr), corr, 0.0)
            order = np.argsort(corr, kind="stable")  # most negative first
            nL, nS = _leg_counts(k, self.mode)
            nL, nS = min(nL, k), min(nS, k - nL)
            if nL < 1 or nS < 1:
                continue
            w0 = 1.0 / (nL + nS)  # gross 1.0; net tilt
            w = np.zeros(k)
            w[order[:nL]] = w0  # long: most negative corr
            w[order[k - nS :]] = -w0  # short: most positive corr
            monthly_w.loc[t, facs] = w
            diag.append((t, k, nL, nS, float(corr.min()), float(corr.max())))

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling warmup

        Xg = px[UNIVERSE].pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        Be = B.shift(1).fillna(0.0)  # T+1 execution
        turnover = Be.diff().abs().sum(axis=1).fillna(0.0)
        short_notional = (-Be.clip(upper=0.0)).sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST - short_notional * BORROW / 252.0
        equity = (1.0 + port.fillna(0.0)).cumprod()
        diag_df = pd.DataFrame(
            diag, columns=["date", "n_factors", "n_long", "n_short", "corr_min", "corr_max"]
        ).set_index("date")
        return Dar4020Results(B=Be, X=Xg, equity=equity, monthly=diag_df)


__all__ = ["Dar4020", "DAR4020_MODE_REGISTRY", "Dar4020Results", "MODE_REGISTRY"]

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
        "Paper targets (Baltussen et al. 2025, CONDITIONAL not CAGR): in the "
        "10% worst 60/40 months DAR has positive average returns, hit rate "
        ">50%, structurally negative 60/40 beta."
    )
    print("Ours: 24 factor ETFs, dynamic 60m-history entry, price-only, T+1, 0.1%/trade, 1%/yr borrow.")

    _px = _load_panel()
    _me_days = _month_end_days(_px)
    _mr = _px.loc[_me_days].pct_change(fill_method=None)
    _bench_m = 0.6 * _mr["SPY"] + 0.4 * _mr["AGG"]

    for _smoke_mode in DAR4020_MODE_REGISTRY:
        _algo = Dar4020.from_registry(_smoke_mode)
        _res = _algo.run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(
            f"  universe ramp: {_res.monthly['n_factors'].min()} -> "
            f"{_res.monthly['n_factors'].max()} factors; "
            f"legs (last): L={_res.monthly['n_long'].iloc[-1]} / "
            f"S={_res.monthly['n_short'].iloc[-1]}"
        )

        # --- conditional validation on the strategy's own window ---
        # (monthly returns on the same trading-day month-end grid)
        _me_in = _me_days[_me_days >= _res.equity.index.min()]
        _eqm = _res.equity.loc[_me_in].pct_change(fill_method=None).dropna()
        _bm = _bench_m.loc[_eqm.index].dropna()
        _common = _eqm.index.intersection(_bm.index)
        _eqm, _bm = _eqm.loc[_common], _bm.loc[_common]
        _thr = _bm.quantile(0.10)
        _worst = _bm[_bm <= _thr]
        _dar_w = _eqm.loc[_worst.index]
        _avg = float(_dar_w.mean())
        _hit = float((_dar_w > 0).mean())
        _corr = float(_eqm.corr(_bm))
        _beta = float(np.polyfit(_bm.values, _eqm.values, 1)[0])
        _bench_cagr = float(((1 + _bm).prod()) ** (12.0 / len(_bm)) - 1.0)
        print(
            f"  worst-decile 60/40 months (n={len(_worst)}, thr={_thr:.2%}): "
            f"DAR avg={_avg:+.2%}/mo {'PASS' if _avg > 0 else 'FAIL'} "
            f"(target >0); hit rate={_hit:.0%} "
            f"{'PASS' if _hit > 0.5 else 'FAIL'} (target >50%)"
        )
        print(
            f"  DAR-vs-60/40: corr={_corr:+.2f} beta={_beta:+.2f} "
            f"(target: negative); 60/40 CAGR on window={_bench_cagr:.2%}"
        )
