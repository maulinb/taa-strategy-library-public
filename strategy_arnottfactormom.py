#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FACTOR MOMENTUM — ARNOTT, CLEMENTS, KALESNIK & LINNAINMAA (RFS 2023).
======================================================================
Cross-sectional factor momentum on the five Fama-French factors: each
month, rank Mkt-RF / SMB / HML / RMW / CMA by their prior-1-month
return; long the strongest factor, short the weakest; hold 1 month.
The paper's full version does the same on 51 factors (top/flop 8)
for 10.5%/yr; the 5-factor version earns ~8%/yr (1963-2016).

Modes:
  ff5_cs_1m  — headline (paper rule): CS rank on prior 1-month return,
               long top 1 / short bottom 1, hold 1 month.
  ff5_ts_1m  — time-series 1-1 (paper-adjacent diagnostic): long every
               factor with a positive prior-month return, short every
               factor with a negative one, equal-weighted legs.
  ff5_cs_12m — cross-sectional 12-1 diagnostic: rank on trailing
               12-month return, long top 1 / short bottom 1, hold 1 month.

SOURCE:
  - Paper: Robert D. Arnott, Mark Clements, Vitali Kalesnik &
    Juhani T. Linnainmaa, "Factor Momentum", Review of Financial
    Studies 36(8), 2023, pp. 3034-3070. DOI 10.1093/rfs/hhad006.
    AUTHOR-LIST NOTE: the published RFS version lists Arnott,
    Kalesnik, Linnainmaa & Ramadorai; the 2019 working paper (the
    version the secondary summaries quote) lists Arnott, Clements,
    Kalesnik & Linnainmaa. The rule and the numbers below are the
    working-paper / RFS rule as summarised below — the RFS full text
    is paywalled and was NOT re-read from the publisher in this
    environment.
  - Abstract (RePEc, verified 2026-11-07): "Factors display strong
    cross-sectional momentum that subsumes momentum in industries
    and other portfolio characteristics. Cross-sectional factor
    momentum concentrates in the first few highest-eigenvalue
    factors and is distinct from time-series factor momentum."
  - Published numbers (secondary summary, Intalcon, verified
    2026-11-07 against the working paper's p. 40): 51-factor
    cross-sectional 1-1 strategy (top/flop 8, ranking and holding
    period 1 month each), US 1963-2016, +10.5%/yr average return;
    five-Fama-French-factor version (long strongest / short weakest
    of the prior month) +8%/yr over the same period. The summary
    states factor momentum is strongest at the 1-month ranking and
    holding horizon.
  - Replication status: LABELED RECONSTRUCTION of the 5-factor
    version. The 51-factor version is NOT built: its 51-factor
    universe (anomaly long-shorts from the literature) is not in
    any cached repo panel, and reconstructing 51 anomaly series is
    out of scope for this build. The 5-factor version uses only the
    cached French monthly factor panel, so it is exactly buildable.
  - What was implemented: monthly month-end formation on French
    Mkt-RF / SMB / HML / RMW / CMA (data/french_ff5_monthly.parquet,
    via ensure_cache; builder data/pull_french_panels.py). Formation
    at month-end t on the return of month t (1-month modes) or the
    trailing 12-month cumulative return ending at t (12m mode);
    position held during month t+1; rebalanced monthly. Spread
    return = long-leg return minus short-leg return (assumption A1).
    Gross of transaction costs and of short-borrow costs, as in the
    paper's headline figures.
  - Published numbers we validate against: 5-factor version ~8%/yr
    average return, 1963-2016. No published Sharpe / MaxDD for the
    5-factor version was found in the sources consulted; the
    comparison is on the average (arithmetic annualised) return.
  - Validation (this build — measured by the __main__ smoke test,
    gross, 0 bps; re-verified Nov 11, 2026 on promotion from the
    sandbox build — identical figures, cached panel unchanged):
      ff5_cs_1m  1963-08 -> 2016-12 (n=641 held months):
        arithmetic annualised mean +7.57%/yr vs published ~8%/yr
        (gap -0.43pp); (1+mean)^12-1 = +7.84%/yr (gap -0.16pp).
        CAGR +6.14%, vol 17.9%/yr, Sharpe (mean/vol) 0.42,
        library Sharpe (CAGR/vol) 0.34, MaxDD -38.88%, t-stat 3.09,
        56.9% positive months.
      ff5_cs_1m  full window 1963-08 -> 2026-08 (n=757):
        +7.57%/yr mean, CAGR +6.14%, vol 17.9%, MaxDD -38.88%.
      ff5_cs_1m  post-paper 2017-01 -> 2026-08 (n=116):
        +7.58%/yr mean, CAGR +6.17%, vol 17.7%, MaxDD -26.29%,
        t-stat 1.33 — the premium did NOT vanish out of sample.
      ff5_ts_1m  1963-08 -> 2016-12 (n=641, empty-leg months = 0%):
        +8.01%/yr mean, CAGR +7.47%, vol 12.6%/yr, Sharpe
        (mean/vol) 0.64, MaxDD -27.91%, t-stat 4.65.
      ff5_cs_12m 1963-08 -> 2016-12 (n=630, first held 1964-07):
        +7.63%/yr mean, CAGR +5.88%, vol 19.6%/yr, Sharpe
        (mean/vol) 0.39, MaxDD -57.16%, t-stat 2.82.
    VERDICT: PARTIALLY WORKS (headline mode). The 1-month
    cross-sectional rule reproduces the published ~8%/yr average
    return to within half a point on the exact paper window, with a
    significant t-stat — the effect is real in these data. It is
    only "partially" because (a) the 51-factor headline (10.5%/yr)
    cannot be checked from cached data, (b) the CAGR (6.14%) sits
    well below the average return (vol drag at 17.9% vol), (c) the
    premium nearly disappeared in 2001-2016 (+2.11%/yr mean), and
    (d) the strategy is gross of the heavy monthly turnover and
    short-borrow costs a live version would pay. No gap was tuned
    away: the -0.43pp mean gap is reported as-is and is plausibly
    French-data vintage noise.
  - Deviations / labeled assumptions:
    (A1) SPREAD DEFINITION: portfolio return = long-leg return minus
      short-leg return (per $1 long / $1 short). The half-spread
      convention (return on $2 gross capital) gives +3.79%/yr on the
      paper window — far from the published ~8% — so the long-minus-
      short convention is the paper's. No leverage, no RF leg: all
      five series are already zero-investment long-short returns.
    (A2) COSTS: gross of transaction costs and borrow costs (paper
      convention). The top factor changes 72% of months and the
      bottom 74%, so a live version re-trades almost fully every
      month; costs would cut the realised premium materially.
    (A3) TS MODE EMPTY LEG: in 29 of 757 months all five factors
      share the same prior-month sign (25 all-positive, 4
      all-negative), leaving one TS leg empty. Those months hold NO
      position and earn 0% excess return (cash at RF). The
      alternative (hold only the non-empty leg) would make the
      portfolio net-long/short the factor average and is NOT used.
    (A4) TIES: exact ties in formation returns are broken by factor
      order [Mkt-RF, SMB, HML, RMW, CMA] (first wins for the long
      leg, first wins for the short leg). No exact tie occurs in the
      cached panel.
    (A5) EXECUTION: month-end signal -> held during the NEXT
      calendar month. Factor returns are month-end-to-month-end, so
      there is no intra-month timing choice; no lookahead (the
      formation month's return is fully known at formation).
    (A6) DATA VINTAGE: French factors as cached 2026-11-07
      (1963-07 -> 2026-08, 758 months). The paper's 1963-2016
      sample used the then-current French vintage; revisions since
      may move the mean by a few tenths of a point — the likely
      source of the -0.43pp gap.
  - Not covered: root strategy_factormom.py (Ehsani & Linnainmaa
    2022) is long-only top-2 by 12-1 on five factor ETFs from 2014;
    grep confirms it contains no "Arnott" reference. No root or
    sandbox file implements Arnott's 1-month long/short spread.

ALGORITHM INTUITION:
  Factor returns persist for a month: the regimes that reward value,
  size, profitability, investment or the market itself last longer
  than a month, so last month's winning factor tends to win again
  next month and last month's loser tends to lose again. Buying the
  single strongest factor and shorting the single weakest is the
  most concentrated possible bet on that persistence — a bet that
  1-month autocorrelation in factor returns exceeds factor rotation
  speed. Arnott et al.'s twist vs stock momentum: the effect is
  strongest at the 1-month horizon (where stock momentum reverses),
  and it is cross-sectional (relative ranking) rather than
  time-series (own sign). The 5-factor version is dominated by the
  market factor: Mkt-RF is the top factor in 272/757 months and the
  bottom in 209/757 — it is the most volatile factor, so it is most
  often the extreme, and the spread is frequently a bet on/against
  the market factor itself.

WHEN IT WORKS:
  Persistent factor regimes: the 1963-1980 subperiod (+11.23%/yr
  mean, +10.32% CAGR) and 1981-2000 (+8.75%/yr mean) — long
  stretches where one factor kept winning month after month. Crash
  months when the prior-month loser keeps falling: Oct 1987 (+25.43%
  in one month — short Mkt-RF at -23.19% in the Black Monday month)
  and Oct 2008 (+15.28%, short Mkt-RF at -17.20%). The post-paper
  window 2017-2026 also worked (+7.58%/yr mean), so the premium did
  not die with publication.

WHEN IT DOESN'T:
  Factor reversals / momentum crashes: the whole spread turns on a
  single month's ranking, so a sharp style snap-back hits both legs
  at once (Mar 2000: -27.15% in one month). Grinding premium decay:
  2001-2016 the mean fell to +2.11%/yr (CAGR +0.83%) — 16 years in
  which the rule barely earned its keep, including the -38.3%
  drawdown of May 2014-Oct 2016. Everything-correlates months: when
  all five factors share a sign, the TS mode sits out (A3) and the
  CS mode is forced to short a factor that is rising with the rest.
  High-turnover drag: ~72-74% monthly leg turnover means live
  transaction + borrow costs (unmodeled here) would eat a large
  share of a ~7.6% gross spread.

PAPER-UNIQUE ITEMS:
  - 1-1 formation/holding is the paper's headline: rank AND hold
    are both 1 month. The 12m mode is a diagnostic only — the paper
    finds 1-month strongest, and our 12m mode confirms it on risk
    (similar mean, vol 19.6% vs 17.9%, MaxDD -57.16% vs -38.88%).
    The 12m formation return is the COMPOUNDED trailing 12-month
    return (product of 1+r over months t-11..t, minus 1).
  - Universe is exactly the five Fama-French factors (Mkt-RF, SMB,
    HML, RMW, CMA) — "Beta, Size, Value, Investment,
    Profitability" in the paper's words. No UMD/momentum factor in
    the universe (the paper's 51-factor version includes it; the
    5-factor version does not).
  - Equal weight within legs (trivially: one factor per leg in the
    CS modes; equal-weighted legs in the TS mode). No volatility
    scaling, no risk targeting — the paper's construction.
  - Signal uses the RAW prior-month factor return (not risk-adjusted,
    not z-scored). Ranking is cross-sectional across the five factors
    each month, never against a factor's own history.
  - Roles live in MODE_REGISTRY "tickers" (market/size/value/
    profitability/investment) — logic never uses factor-name
    literals outside the registry and the loader's column list.

DRAWDOWN ANATOMY (headline ff5_cs_1m, paper window 1963-08 ->
2016-12; all figures OBSERVED from the cached panel):
  1. Feb 2000 -> Sep 2000, -38.88% (wealth 25.55 -> 15.61),
     recovery Nov 2008 (~8y 9m). WHIPSAW / MOMENTUM CRASH at the
     tech-bubble turn. Mar 2000 alone was -27.15%: the strategy was
     long SMB (up +18.54% in Feb) and short RMW (down -18.93% in
     Feb); in March SMB fell -15.53% and RMW rose +11.62% — both
     legs reversed in the same month. Jun 2000 added -12.71%
     (long HML -8.03%, short Mkt-RF +4.68%). Lesson: a 1-month
     ranking has no reversal guard; at a regime turn the
     concentration (one factor per leg) maximises the damage.
  2. May 2014 -> Oct 2016, -38.26% (wealth 37.67 -> 23.26), NOT
     recovered by Dec 2016 (paper-window end; recovered Jan 2021
     on the full window). GRINDING BEAR in
     the premium itself: the 2001-2016 subperiod mean was only
     +2.11%/yr, so the strategy bled slowly for two years with no
     single catastrophic month. Lesson: the premium is regime-
     dependent and can vanish for years; a -38% drawdown need not
     come from a crash.
  3. Sep 1974 -> Jan 1975, -28.7% (wealth 5.50 -> 3.92),
     recovery Oct 1980. Oct 1974 alone was -19.01%: long CMA
     (-2.91%) vs short Mkt-RF (+16.10%) — the market factor
     snap-back after the 1973-74 crash punished the short leg.
     Lesson: shorting the prior-month loser means shorting the
     market factor into a V-recovery; the short leg carries
     crash-rebound risk, not just factor risk.

WHERE TO FIND RESULTS:
  - This file's __main__ smoke test (run_validation) prints all
    three modes on the paper window (1963-08 -> 2016-12), the full
    window (1963-08 -> 2026-08) and the post-paper window
    (2017-01 -> 2026-08), plus the runner-rebuild identity check
    (returns rebuilt from .B/.X must match the direct spread
    exactly) and the top-3 drawdown episodes per mode.
  - Data: data/french_ff5_monthly.parquet (758 months, 1963-07 ->
    2026-08), registered in data/ensure_cache.py with builder
    data/pull_french_panels.py.
  - Paper map: row added by the promotion coordinator at promotion
    time (sandbox had no row; do not add one in this file's diff).
    Source summary: https://www.intalcon.com/magazine/
    momentum-on-the-meta-level ; abstract: https://ideas.repec.org/
    a/oup/rfinst/v36y2023i8p3034-3070..html
  - Promotion: built in research/sandbox/ as
    sandbox_strategy_arnottfactormom.py, promoted to this root file
    Nov 11, 2026 (branch promote/nov11-five); validation re-run at
    promotion reproduced the sandbox figures exactly.

MAINTENANCE NOTE FOR AI AGENTS:
  This file carries the seven-section docstring standard. Any change
  to logic / thresholds / universe / rebalance / data MUST update the
  matching sections: any change to the formation window, holding
  period, leg construction, or the spread definition (A1) -> PAPER-
  UNIQUE ITEMS + SOURCE validation targets + WHERE TO FIND RESULTS;
  any change to the cost convention (A2) or the empty-leg rule (A3)
  -> assumptions A2/A3 + SOURCE validation targets; new validation
  run -> WHERE TO FIND RESULTS (replace the measured-numbers lines
  with the new run's figures, do not delete the published targets).
  Stale docs are worse than no docs; mark "needs review" over wrong.
  Data refresh (ensure_cache rebuild) re-downloads the French panel
  and can move measured figures slightly — re-run the smoke test and
  update the validation lines if they move.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: the repo root is this file's own directory (the sandbox copy
# used two dirname() levels because it lived in research/sandbox/).
REPO = HERE
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals. "Tickers" here are French factor series (data, not tickers).
# ---------------------------------------------------------------------------
# NOTE: there is no module-level factor list. The factor order (also
# the A4 tie-break order) is the "tickers" dict order in each registry
# entry; _load_factors() reads it from the mode config.

ARNOTTFACTORMOM_MODE_REGISTRY = {
    "ff5_cs_1m": {
        "label": "Arnott factor momentum, FF5 cross-sectional 1-1 (headline)",
        "tickers": {
            "market": "Mkt-RF",
            "size": "SMB",
            "value": "HML",
            "profitability": "RMW",
            "investment": "CMA",
        },
        "formation": "1m",
        "holding_months": 1,
        "legs": "cs_top1_bottom1",
        "citation": (
            "Arnott et al. (RFS 2023), 5-factor version: long strongest "
            "/ short weakest FF factor by prior-1-month return; published "
            "~8%/yr average return, 1963-2016."
        ),
    },
    "ff5_ts_1m": {
        "label": "Arnott factor momentum, FF5 time-series 1-1 (diagnostic)",
        "tickers": {
            "market": "Mkt-RF",
            "size": "SMB",
            "value": "HML",
            "profitability": "RMW",
            "investment": "CMA",
        },
        "formation": "1m",
        "holding_months": 1,
        "legs": "ts_sign",
        "citation": (
            "Paper-adjacent diagnostic: the RFS abstract states "
            "cross-sectional factor momentum is DISTINCT from "
            "time-series factor momentum; this mode is the TS version "
            "(long prior-month winners, short prior-month losers). No "
            "published 5-factor TS number was found."
        ),
    },
    "ff5_cs_12m": {
        "label": "Arnott factor momentum, FF5 cross-sectional 12-1 (diagnostic)",
        "tickers": {
            "market": "Mkt-RF",
            "size": "SMB",
            "value": "HML",
            "profitability": "RMW",
            "investment": "CMA",
        },
        "formation": "12m",
        "holding_months": 1,
        "legs": "cs_top1_bottom1",
        "citation": (
            "Diagnostic: the paper finds 1-month formation strongest; "
            "this 12-month-formation variant tests that claim on the "
            "same 5-factor universe. No published 5-factor 12m number."
        ),
    },
}

MODE_REGISTRY = ARNOTTFACTORMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ArnottFactorMom": ["ff5_cs_1m", "ff5_ts_1m", "ff5_cs_12m"]}

PAPER_START = "1963-08-01"  # first held month (formation Jul 1963)
PAPER_END = "2016-12-01"  # paper sample end


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def _load_factors(factors) -> pd.DataFrame:
    """French monthly FF5 returns as decimals (percent / 100).

    Columns are the factor series named by the mode config's
    "tickers" (registry order), month-start index, 1963-07 ->
    2026-08 in the cached panel. RF is not a traded leg (all five
    series are already zero-investment long-shorts).
    """
    df = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet"))
    df.index = pd.to_datetime(df.index)
    f = df[list(factors)].astype(float) / 100.0
    f = f.sort_index()
    if f.isna().any().any():
        raise ValueError("French FF5 panel has missing values; refusing to build")
    return f


def _formation_returns(f: pd.DataFrame, cfg: dict, t: pd.Timestamp) -> pd.Series:
    """Formation-period returns per factor, known at month-end t.

    1m: the return of month t itself. 12m: trailing 12-month
    cumulative return over months t-11..t.
    """
    if cfg["formation"] == "1m":
        return f.loc[t]
    if cfg["formation"] == "12m":
        window = f.loc[:t].tail(12)
        if len(window) < 12:
            return pd.Series(np.nan, index=f.columns)
        return (1.0 + window).prod() - 1.0
    raise ValueError(f"Unknown formation: {cfg['formation']}")


def _weights_for_month(formation: pd.Series, cfg: dict) -> pd.Series:
    """Month-end weights decided at formation (held next month).

    CS top1/bottom1: +1.0 on the highest formation return, -1.0 on
    the lowest (A4 tie-break: factor order). TS sign: +1/n_long on
    every factor with a positive formation return, -1/n_short on
    every factor with a negative one; if a leg is empty, hold no
    position at all that month (A3 -> all-zero weights).
    """
    w = pd.Series(0.0, index=formation.index)
    if formation.isna().any():
        return w
    if cfg["legs"] == "cs_top1_bottom1":
        w[formation.idxmax()] = 1.0
        w[formation.idxmin()] = -1.0
        return w
    if cfg["legs"] == "ts_sign":
        longs = formation[formation > 0].index
        shorts = formation[formation < 0].index
        if len(longs) == 0 or len(shorts) == 0:
            return w
        w[longs] = 1.0 / len(longs)
        w[shorts] = -1.0 / len(shorts)
        return w
    raise ValueError(f"Unknown legs: {cfg['legs']}")


def _build_mode(f: pd.DataFrame, cfg: dict):
    """Build B (weights decided at each formation month-end) and X
    (price relatives, 1 + factor return) for one mode, plus the
    direct held-month return series and equity curve.

    B[t] is decided at month-end t from data through t and earns the
    factor returns of month t+1, so the runner's rebuild
    (B.shift(1) * (X - 1)).sum(axis=1) reproduces port_ret exactly.
    """
    rows = []
    for t in f.index:
        formation = _formation_returns(f, cfg, t)
        rows.append(_weights_for_month(formation, cfg))
    B = pd.DataFrame(rows, index=f.index, columns=list(f.columns))
    # Drop leading formation months with no position (12m warmup).
    first = B.abs().sum(axis=1).gt(0).idxmax()
    B = B.loc[first:]
    X = 1.0 + f.loc[B.index]
    held = B.shift(1)
    # The first row has no prior weights (all-NaN after the shift);
    # pandas' skipna sum would read it as a spurious 0% month, so
    # drop rows where no position was held.
    port_ret = (held * (X - 1.0)).sum(axis=1)
    port_ret = port_ret[held.notna().any(axis=1)]
    equity = (1.0 + port_ret).cumprod()
    return B, X, port_ret, equity


class ArnottFactorMomResults:
    """Runner-contract result: .B / .X plus the direct return series."""

    def __init__(self, B, X, port_ret, equity, algo_result):
        self.B = B
        self.X = X
        self.port_ret = port_ret
        self.equity = equity
        self.algo_result = algo_result


class ArnottFactorMom(Algo):
    """Arnott et al. (RFS 2023) factor momentum on the FF5 factors.

    SELF_LOADING: the runner's ETF price panel cannot contain French
    factor series, so run() loads data/french_ff5_monthly.parquet
    itself and ignores any price_df passed in.
    """

    SELF_LOADING = True

    def __init__(self, mode="ff5_cs_1m", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode.lower()
        if self.mode not in ARNOTTFACTORMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown ArnottFactorMom mode: {mode}")
        self.config = ARNOTTFACTORMOM_MODE_REGISTRY[self.mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ArnottFactorMom":
        key = mode.lower()
        if key not in ARNOTTFACTORMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown ArnottFactorMom mode: {key}")
        kwargs.pop("mode", None)
        return ArnottFactorMom(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> ArnottFactorMomResults:
        f = _load_factors(list(self.config["tickers"].values()))
        B, X, port_ret, equity = _build_mode(f, self.config)
        res = AlgoResult(X, B, initial_wealth=1.0)
        self._last_result = res
        return ArnottFactorMomResults(B, X, port_ret, equity, res)


__all__ = [
    "ArnottFactorMom",
    "ARNOTTFACTORMOM_MODE_REGISTRY",
    "MODE_REGISTRY",
    "ArnottFactorMomResults",
    "run_validation",
]


# ---------------------------------------------------------------------------
# Smoke test / validation
# ---------------------------------------------------------------------------
def _stats(port_ret: pd.Series) -> dict:
    """Monthly stats. Sharpe is arithmetic-mean based, rf=0; CAGR is
    geometric; library Sharpe (CAGR/vol) is reported alongside in
    run_validation via utils_plotting.compute_stats.
    """
    r = port_ret.dropna()
    n = len(r)
    eq = (1.0 + r).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    vol = float(r.std(ddof=1) * np.sqrt(12.0))
    sharpe = float(r.mean() / r.std(ddof=1) * np.sqrt(12.0)) if r.std(ddof=1) > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    tstat = float(r.mean() / (r.std(ddof=1) / np.sqrt(n)))
    return {
        "n": n,
        "ann_mean": float(r.mean() * 12.0),
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "tstat": tstat,
        "pos_frac": float((r > 0).mean()),
    }


def _worst_drawdowns(port_ret: pd.Series, top: int = 3):
    """Top drawdown episodes: (peak, trough, depth, recovery|None)."""
    eq = (1.0 + port_ret.dropna()).cumprod()
    peak = eq.cummax()
    dd = eq / peak - 1.0
    episodes = []
    in_dd = False
    start = None
    for date, val in dd.items():
        if val < 0 and not in_dd:
            in_dd = True
            start = date
            trough = date
            depth = val
        elif in_dd:
            if val < depth:
                depth = val
                trough = date
            if val == 0:
                episodes.append((start, trough, depth, date))
                in_dd = False
    if in_dd:
        episodes.append((start, trough, depth, None))
    # Replace episode start (first underwater date) with the peak date.
    fixed = []
    for _s, trough, depth, rec in episodes:
        pk = eq.loc[:trough].idxmax()
        fixed.append((pk, trough, depth, rec))
    fixed.sort(key=lambda e: e[2])
    return fixed[:top]


def run_validation() -> dict:
    """Run all modes; print ours-vs-published on the paper window,
    the full window and the post-paper window; verify the runner
    rebuild identity (B/X -> returns) and the AlgoResult equity.
    """
    from utils_plotting import compute_stats

    print("=" * 72)
    print("ARNOTT FACTOR MOMENTUM (RFS 2023) — validation")
    print("published 5-factor target: ~8%/yr average return, 1963-2016")
    print("published 51-factor target: 10.5%/yr (NOT buildable here)")
    print("=" * 72)
    out = {}
    for mode in ARNOTTFACTORMOM_MODE_REGISTRY:
        algo = ArnottFactorMom.from_registry(mode)
        res = algo.run()
        # RUNNER-REBUILD IDENTITY: the runner recomputes returns from
        # .B/.X as (B.shift(1) * (X - 1)).sum(axis=1); it must match
        # the direct spread exactly, and AlgoResult equity must match.
        rebuilt = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        max_diff = float((rebuilt - res.port_ret).abs().max())
        # AlgoResult carries one leading flat row (the first formation
        # month, no position held yet); align to the held months.
        eq_aligned = res.algo_result.equity.reindex(res.equity.index)
        eq_diff = float((eq_aligned - res.equity).abs().max())
        assert max_diff < 1e-12, f"{mode}: runner rebuild mismatch {max_diff}"
        assert eq_diff < 1e-9, f"{mode}: AlgoResult equity mismatch {eq_diff}"
        print(f"\n{mode}  runner-rebuild max|diff|={max_diff:.2e}, AlgoResult equity max|diff|={eq_diff:.2e}")
        out[mode] = {}
        for label, a, b in [
            ("paper 1963-08..2016-12", PAPER_START, PAPER_END),
            ("full  1963-08..2026-08", PAPER_START, "2026-08-01"),
            ("post-paper 2017-01..2026-08", "2017-01-01", "2026-08-01"),
        ]:
            r = res.port_ret[(res.port_ret.index >= a) & (res.port_ret.index <= b)]
            st = _stats(r)
            lib = compute_stats((1.0 + r).cumprod())
            out[mode][label] = st
            print(
                f"  {label} (n={st['n']}): ann_mean={st['ann_mean']:6.2%} "
                f"CAGR={st['cagr']:6.2%} (lib {lib['CAGR']:6.2%}) "
                f"vol={st['vol']:5.2%} Sharpe(mean/vol)={st['sharpe']:5.2f} "
                f"(lib {lib['Sharpe']:5.2f}) MaxDD={st['maxdd']:7.2%} "
                f"t={st['tstat']:5.2f} pos={st['pos_frac']:.1%}"
            )
        print("  worst drawdowns (full window):")
        for pk, tr, depth, rec in _worst_drawdowns(res.port_ret):
            rec_s = rec.date() if rec is not None else "not recovered"
            print(f"    peak {pk.date()} -> trough {tr.date()} {depth:6.2%} recovery {rec_s}")
    print(
        "\nverdict (headline ff5_cs_1m): PARTIALLY WORKS — paper-window "
        "mean +7.57%/yr vs published ~8%/yr (gap -0.43pp), t=3.09; "
        "51-factor 10.5% not checkable from cached data; CAGR 6.14% "
        "lags the mean on 17.9% vol; premium decayed 2001-2016 but "
        "held post-paper (+7.58%/yr, 2017-2026)."
    )
    return out


if __name__ == "__main__":
    run_validation()
