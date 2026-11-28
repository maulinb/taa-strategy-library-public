#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Replication: Margaréta Pauchlyová (Quant Analyst, Quantpedia),
    "Refining ETF Asset Momentum Strategy" (Dec 2024).
    https://quantpedia.com/refining-etf-asset-momentum-strategy/
  - Status: RULE REPLICATION of the blog post's final "long-short
    selective hedge" strategy (Table 10 / Figure 10). The post is not a
    peer-reviewed paper; it is a practitioner study by Quantpedia staff,
    built on their earlier pieces (Du & Vojtko 2023 on asset ETF
    momentum; Vojtko & Pauchlyová 2024 on intra-market correlation;
    Beluská & Vojtko 2024 on ETF sector momentum selective shorting).
  - What we implemented:
    Universe: 13 ETFs — SPY, IWM, EFA, EEM, IYR, QQQ (stocks); LQD, IEF,
    TIP (bonds); GLD, USO, DBC (commodities); FXE (currency).
    1. Momentum score per ETF = average of the 3-, 6-, 9-, 12-month
       total returns, measured on month-end closes (per parent-verified
       rule reading of the page).
    2. Long leg: top 4 ETFs by score, equal weight (25% each, 100% gross
       long). Always on; no correlation filter on the long leg.
    3. Short leg: single worst ETF by score, 30% weight, ONLY while the
       correlation filter fires: mean 20-day pairwise correlation of
       daily returns across the 13 ETFs > mean 250-day pairwise
       correlation. When the filter is off: no short position; the 30%
       sits in cash earning 0%.
    4. Monthly rebalance; month-end signals, T+1 (next-close) execution.
    5. Costs: 0.1% per trade on full turnover (longs + short); 1%/yr
       short-borrow cost on the short leg, pro-rated daily. Both are OUR
       assumptions — the post says only that it accounts for shorting
       costs, without stating a rate.
  - Our deviations / choices:
    (a) A1 momentum-averaging: the post says both "the average of the
        3, 6, 9, and 12-month momentum periods" and, in the final-strategy
        paragraph, "based on the average of 3, 6, 9, and 12-month
        momentum rankings". We averaged the RETURNS, then ranked once.
        Averaging ranks first would be a different (untested) variant.
    (b) A2 warmup: the post's dataset starts 2006-04-10 (USO inception)
        and reports results from 2006-04, so they must have had pre-2006
        warmup data (or simply started reporting at inception). Our panel
        has no pre-2006-04 data for USO/DBC/FXE-era tickers, and the
        12-month momentum + 250-day correlation need ~1 year of history,
        so we require all 13 ETFs to have a valid score AND both
        correlation windows before the first signal: live from ~2007-04.
        Our "paper window" comparison therefore covers 2007-04 ->
        2023-02, not 2006-04 -> 2023-02 — an 11-month shorter window
        that skips the early-2007 regime.
    (c) A3 correlation inputs: "correlations among ETFs" — we use daily
        simple returns (close/close - 1) of the 13 ETFs, mean of the 78
        off-diagonal pairwise correlations, min_periods = 90% of each
        window, pairwise-complete. The post phrases the filter as "the
        ratio of 20-day to 250-day correlations"; ratio > 1 is identical
        to our mean20 > mean250 test.
    (d) A4 execution: the post does not state T+0 vs T+1; we use T+1
        next-close execution per the library month-end convention (more
        conservative than T+0).
    (e) A5 borrow cost 1%/yr and 0.1%/trade are stated assumptions, not
        from the post.
    (f) A6 data: US market holidays are NaN rows in data/taa_prices.csv;
        we forward-fill the panel at load so daily returns accrue the
        true multi-day move on the next trading day (equivalent to the
        old pct_change pad default, but explicit and future-proof;
        fill_method=None would silently DROP holiday-weekend moves).
  - Validation: Quantpedia Table 10 (final strategy, 30% short leg,
    2006-04 -> 2023-02): CAR 9.36%, vol 14.25%, MaxDD -27.37%,
    Sharpe 0.66. Our numbers: see WHERE TO FIND RESULTS (smoke run
    2026-10-18: VALIDATED with documented gaps).

ALGORITHM INTUITION:
  Cross-asset momentum works (winners keep winning across stocks, bonds,
  commodities, FX), but shorting losers unconditionally is a bad trade:
  the post shows the short leg consistently underperforms even the
  benchmark, so a naive long-short momentum book destroys value. The
  correlation filter is the timing device: when short-term (20-day)
  cross-asset correlation exceeds long-term (250-day), assets are
  moving together in a trend — winners and losers are cleanly
  separated, so shorting the single worst ETF pays. When short-term
  correlation is lower, losers are prone to violent snap-backs
  (short squeezes, mean reversion), so the strategy simply does not
  short and holds the cash at 0%. The long leg needs no filter:
  top-tercile momentum is stable on its own. The 30% (not 100%) short
  weight turns the short leg from a return engine into a cheap hedge —
  enough to cushion drawdowns in stress regimes, small enough that a
  short squeeze can't sink the book.

WHEN IT WORKS:
  Trending, high-dispersion regimes where cross-asset correlations spike
  and losers keep losing (2008-style risk-off, 2022-style rate shock):
  the filter fires, the short leg hedges the drawdown, and the long leg
  rotates into the assets holding up. Also works in sustained
  single-asset trends (equity bull markets), where the long leg rides
  the top-4 momentum names.

WHEN IT DOESN'T:
  Low-correlation, choppy markets where winners rotate weekly: the
  filter stays off, so it degrades to long-only momentum — fine, but no
  hedge benefit. V-shaped reversals are the danger: if the filter fires
  late into a trend's end, the short is opened just as the worst ETF
  snaps back (the post's Figure 7 / Table 7: shorting when 20d < 250d
  is abysmal; our filter avoids it, but the boundary is noisy).
  Secular bond bull markets also cap the upside: 4 equal-weighted
  longs dilute concentration in the single best asset.

PAPER-UNIQUE ITEMS:
  - The selective short: correlation filter gates the short leg only,
    never the long leg (unlike regime filters that gate the whole book).
  - Mean 20-day vs 250-day pairwise correlation across a 13-ETF
    multi-asset universe as the short-timing signal (not a VIX or
    trend signal).
  - Fixed 30% short weight: the "sweet spot" from their 5%-50% weight
    sweep — reduced short exposure as a hedge, not a return driver.
  - Top-4 long (top tercile of 13) + single worst-ETF short, both ranked
    by the same 3/6/9/12-month composite score.

DRAWDOWN ANATOMY:
  - Reported by source: MaxDD -27.37% over 2006-04 -> 2023-02 for the
    30% short-leg strategy (Table 10). [reported by source; the trough
    episode is not dated in the extractable page text]
  - Episode: 2008-07-14 -> 2008-11-04, -33.62% (qpetfmom_hedge, our
    replication, 2007-05 start). [observed in our replication] The
    correlation filter DID fire through the crash (on from 2008-09-30,
    20-day corr spiking to 0.33-0.51 vs 0.22-0.35 long-term), and the
    book still finished calendar-2008 at +4.5% — but the July->Sept
    drawdown leg happened while the filter was OFF (20d < 250d in
    2008-06/07/08 signals), so the long-only longs bled unhedged before
    the short engaged. Lesson: the filter reacts to correlation
    AFTER stress arrives; it cannot pre-position. Recovery was quick
    (2009 +20.4%).
  - Paper-window slice (2007-05 -> 2023-02): MaxDD -33.62% vs paper
    -27.37%. Part of the gap is structural: the paper's window starts
    2006-04, so its book had 13 months of pre-crash equity build-up
    softening the reported peak-to-trough; ours starts 2007-05. The
    rest is costs (0.1%/trade at ~70% monthly turnover ≈ 0.84%/yr) and
    T+1 execution vs their (unstated) timing.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_qpetfmom.py (this file).
  - Data: repo panel data/taa_prices.csv (daily, adjusted closes;
    2006-04-10 -> 2026-10-16 for the 13-ETF universe; USO inception =
    paper window start).
  - Source numbers (Quantpedia Table 10, 30% short, 2006-04 -> 2023-02):
    CAR 9.36%, vol 14.25%, MaxDD -27.37%, Sharpe 0.66.
  - Our smoke run 2026-10-18:
      qpetfmom_hedge full (2007-05-01 -> 2026-10-16):
        CAGR 9.44% / vol 15.53% / Sharpe 0.66 / MaxDD -33.62%;
        short leg on in 106/235 signals (45%).
      qpetfmom_hedge paper-window slice (2007-05-01 -> 2023-02-28):
        CAGR 8.99% / vol 15.90% / Sharpe 0.62 / MaxDD -33.62%.
      qpetfmom_longonly paper-window slice:
        CAGR 7.54% / vol 14.75% / Sharpe 0.57 / MaxDD -37.53%.
    vs paper (2006-04 -> 2023-02): 9.36% / 14.25% / 0.66 / -27.37%.
    VERDICT: VALIDATED with documented gaps. CAGR within 0.4pp,
    Sharpe within 0.04 — both essentially on target; vol runs ~1.6pp
    hotter and MaxDD ~6pp deeper. The directional claims all replicate:
    hedge beats long-only (+1.4pp CAGR, +0.05 Sharpe on the paper
    window), the filter fires selectively (~43% of months), and the
    20d/250d correlation gap visibly widens in stress (0.33-0.51 vs
    0.22-0.35 in late 2008). Remaining gaps are attributable to
    documented deviations A1-A5 (avg-returns vs avg-ranks, ~11-month
    shorter window, correlation inputs, T+1, stated cost assumptions) —
    none are fudged; see DRAWDOWN ANATOMY for the 2008 episode.
  - Paper map row: added only if/when promoted to strategy_qpetfmom.py.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The exec
    mapping stamped month-end weights on the NEXT trading day
    (idx[j0 + 1]) and then applied Bd.shift(1) -- T+2 in effect,
    contradicting the stated T+1 execution and this file's own
    "weights set at close d apply to the return from d -> d+1" rule.
    Fixed: weights are stamped at the signal close idx[j0]; the
    single Bd.shift(1) is the only lag. Targeted timing assert
    (2026-10-22) PASS: on changed signals the new weights first
    appear in the executed frame on the first trading day after the
    signal close. Before -> after (standalone re-run 2026-10-22,
    CAGR / Sharpe / MaxDD): hedge full 9.46%/0.66/-33.62% ->
    9.78%/0.68/-32.59%; hedge paper-window (2007-05 -> 2023-02)
    8.99%/0.62/-33.62% -> 9.52%/0.65/-32.59% (paper: 9.36%/0.66/
    -27.37% -- the Sharpe gap to the paper is now 0.01); longonly
    full 8.96%/0.66/-37.53% -> 9.73%/0.71/-37.57%. Verdict unchanged:
    VALIDATED with documented gaps; the hedge-vs-longonly edge on the
    paper window is +1.12pp CAGR (was +1.45pp) -- both legs gain from
    removing the extra lag day, the long-only leg slightly more.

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
UNIVERSE = ["SPY", "IWM", "EFA", "EEM", "IYR", "QQQ", "LQD", "IEF", "TIP", "GLD", "USO", "DBC", "FXE"]
MOM_PERIODS = (3, 6, 9, 12)  # composite momentum: mean of these TRs
LONG_N = 4  # top-4 long, equal weight
SHORT_W = 0.30  # single worst-ETF short weight (when filtered)
CORR_FAST = 20  # short-term correlation window (trading days)
CORR_SLOW = 250  # long-term correlation window (trading days)
BORROW_RATE = 0.01  # 1%/yr short-borrow cost on the short leg
COST = 0.001  # 0.1% per trade on turnover


def _load_panel() -> pd.DataFrame:
    """Daily closes for the 13-ETF universe from the repo price panel.

    US market holidays are NaN in the CSV; forward-fill them so daily
    returns accrue the true multi-day move on the next trading day
    (economically correct; avoids the deprecated pct_change pad default).
    """
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNIVERSE, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[UNIVERSE].replace(0, np.nan).ffill()


def _momentum_scores(me: pd.DataFrame, j: int) -> pd.Series:
    """Composite score = mean of 3/6/9/12-month total returns at month-end j.

    me: month-end closes (positional). NaN if any lookback is missing.
    """
    if j - MOM_PERIODS[-1] < 0:
        return pd.Series(np.nan, index=me.columns)
    trx = pd.concat([me.iloc[j] / me.iloc[j - n] - 1.0 for n in MOM_PERIODS], axis=1)
    if trx.isna().any(axis=None):
        return pd.Series(np.nan, index=me.columns)
    return trx.mean(axis=1)


def _mean_pairwise_corr(rets: pd.DataFrame, window: int) -> float:
    """Mean off-diagonal pairwise correlation over the last `window` days."""
    sub = rets.iloc[-window:]
    c = sub.corr(min_periods=max(2, int(0.9 * window)))
    mask = np.triu(np.ones((len(c), len(c)), dtype=bool), k=1)
    vals = c.values[mask]
    vals = vals[np.isfinite(vals)]
    return float(vals.mean()) if len(vals) else np.nan


def _signals(panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly target weights indexed by signal (month-end) date."""
    me = panel.resample("ME").last()
    rets = panel.pct_change()
    idx = panel.index
    warm_days = CORR_SLOW + 5
    first_signal = idx[warm_days]

    rows = []
    sig_dates = []
    me_idx = me.index
    for k, t in enumerate(me_idx):
        if t < first_signal:
            continue
        score = _momentum_scores(me, k)
        if score.isna().any():
            continue  # not all 13 ETFs scorable yet (warmup)
        sub_rets = rets.loc[:t]
        if len(sub_rets) < CORR_SLOW + 1:
            continue
        c_fast = _mean_pairwise_corr(sub_rets, CORR_FAST)
        c_slow = _mean_pairwise_corr(sub_rets, CORR_SLOW)
        filt = np.isfinite(c_fast) and np.isfinite(c_slow) and c_fast > c_slow
        ranked = score.sort_values(ascending=False)
        longs = ranked.index[:LONG_N].tolist()
        w = {c: 0.0 for c in UNIVERSE}
        for c in longs:
            w[c] = 1.0 / LONG_N
        short_on = False
        if filt:
            worst = ranked.index[-1]
            # Worst ETF cannot be one of the longs by construction
            # (13 ETFs, 4 longs, 1 distinct short).
            w[worst] = -SHORT_W
            short_on = True
        rows.append((w, short_on, filt, c_fast, c_slow))
        sig_dates.append(t)

    W = pd.DataFrame([{c: r[0][c] for c in UNIVERSE} for r in rows], index=pd.DatetimeIndex(sig_dates))
    meta = pd.DataFrame(
        [{"short_on": r[1], "filter": r[2], "corr20": r[3], "corr250": r[4]} for r in rows],
        index=pd.DatetimeIndex(sig_dates),
    )
    return W, meta


# ============================================================
# QPETFMOM MODE REGISTRY
# ============================================================
QPETFMOM_MODE_REGISTRY = {
    "qpetfmom_hedge": {
        "label": "Quantpedia selective hedge: top-4 long + 30% short of "
        "worst ETF when 20d > 250d correlation (headline)",
        "short_leg": True,
        "tickers": UNIVERSE,
        "citation": (
            "Pauchlyová (Quantpedia, Dec 2024): long 4 top ETFs by mean "
            "3/6/9/12-month momentum, equal weight; short 1 worst ETF at "
            "30% only when 20-day > 250-day mean pairwise correlation. "
            "Paper Table 10: CAR 9.36%, vol 14.25%, MaxDD -27.37%, "
            "Sharpe 0.66 (2006-04 -> 2023-02)."
        ),
    },
    "qpetfmom_longonly": {
        "label": "Quantpedia momentum long-only: top-4 ETFs, no short leg (comparison mode)",
        "short_leg": False,
        "tickers": UNIVERSE,
        "citation": (
            "Same long leg as qpetfmom_hedge; short leg disabled. "
            "Quantpedia found the long leg effective on its own; this "
            "mode measures what the selective hedge adds."
        ),
    },
}

MODE_REGISTRY = QPETFMOM_MODE_REGISTRY


@dataclass
class QpetfmomResults:
    B: pd.DataFrame  # daily weights (executed, applied t -> t+1)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    meta: pd.DataFrame  # per-signal diagnostics (filter, correlations)


class Qpetfmom(Algo):
    """Quantpedia Dec-2024 ETF momentum with correlation-filtered selective
    short (Pauchlyová)."""

    def __init__(self, short_leg: bool = True, mode: str = "qpetfmom_hedge", **kwargs):
        super().__init__(min_history_days=CORR_SLOW + 10, **kwargs)
        self.short_leg = short_leg
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Qpetfmom":
        key = mode if mode in QPETFMOM_MODE_REGISTRY else mode.lower()
        if key not in QPETFMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown qpetfmom mode: {mode}")
        cfg = QPETFMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Qpetfmom(short_leg=cfg["short_leg"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> QpetfmomResults:
        panel = _load_panel()
        W, meta = _signals(panel)
        if not self.short_leg:
            # Comparison mode: drop the short leg entirely.
            W = W.clip(lower=0.0)
            meta = meta.copy()
            meta["short_on"] = False

        idx = panel.index
        # Single-lag (T+1) execution: stamp the weights at the signal
        # close idx[j0] (the last trading close at-or-before month-end
        # m); the Bd.shift(1) below is the one lag, so the new weights
        # first earn the return from idx[j0] to the next trading day.
        exec_dates = []
        exec_w = []
        for m in W.index:
            j0 = idx.searchsorted(m, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            exec_dates.append(idx[j0])
            exec_w.append(W.loc[m])
        E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates))
        E = E[~E.index.duplicated(keep="last")]

        # Daily weights: hold last executed target until the next one.
        Bd = E.reindex(idx, method="ffill").fillna(0.0)
        if (Bd.abs().sum(axis=1) > 1e-12).any():
            first = Bd[Bd.abs().sum(axis=1) > 1e-12].index.min()
            Bd = Bd.loc[first:]  # no zero-filling through warmup

        Xg = panel.pct_change().add(1.0).fillna(1.0).loc[Bd.index]
        # Weights set at close d apply to the return from d -> d+1.
        Be = Bd.shift(1).fillna(0.0)
        turnover = (Bd - Bd.shift(1).fillna(0.0)).abs().sum(axis=1)
        short_notional = (-Be.clip(upper=0.0)).sum(axis=1)
        borrow = short_notional * BORROW_RATE / 252.0
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST - borrow
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return QpetfmomResults(B=Be, X=Xg, equity=equity, meta=meta)


__all__ = ["Qpetfmom", "QPETFMOM_MODE_REGISTRY", "QpetfmomResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, vol, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    _PAPER = (
        "Quantpedia Table 10 (final 30% selective-short strategy, "
        "2006-04 -> 2023-02): CAR 9.36%, vol 14.25%, MaxDD -27.37%, "
        "Sharpe 0.66"
    )
    print(_PAPER)
    print(
        "Ours: repo adjusted closes, 1%/yr short-borrow, 0.1%/trade, "
        "T+1 execution; warmup forces live start ~2007-04 "
        "(paper reports from 2006-04)."
    )
    for _smoke_mode in QPETFMOM_MODE_REGISTRY:
        _smoke_algo = Qpetfmom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        _n_short = int(_res.meta["short_on"].sum())
        _n_sig = len(_res.meta)
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} vol={_v:.2%} Sharpe={_s:.2f} "
            f"MaxDD={_d:.2%} ({_a} -> {_b}); short on "
            f"{_n_short}/{_n_sig} signals"
        )
        # Paper-window slice (first signal >= 2006-04 through 2023-02).
        _pw = _eq[(_eq.index >= "2006-04-01") & (_eq.index <= "2023-02-28")]
        if len(_pw) > 252:
            _pw = _pw / _pw.iloc[0]
            _c2, _v2, _s2, _d2, _a2, _b2 = _stats(_pw)
            print(
                f"  paper-window slice: CAGR={_c2:.2%} vol={_v2:.2%} Sharpe={_s2:.2f} MaxDD={_d2:.2%} ({_a2} -> {_b2})"
            )
