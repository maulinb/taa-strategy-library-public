#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SALIENCE THEORY AND STOCK PRICES — Cosemans & Frehen, J. Financial
Economics 140 (2021) 460-483.

Investors overweight salient past returns when forming expectations:
stocks with salient UPSIDES are overbought and earn LOW subsequent
returns; stocks with salient DOWNSIDES are underbought and earn HIGH
subsequent returns. Sort on the salience theory value ST each month,
long the low-ST decile, short the high-ST decile, hold one month.

SOURCE:
  - Paper: Cosemans, Mathijs & Frehen, Rik, "Salience theory and stock
    prices: Empirical evidence", Journal of Financial Economics 140(2),
    2021, pp. 460-483. DOI 10.1016/j.jfineco.2020.12.012.
    SSRN 2887956 (full text, 70 pp., retrieved 2026-10-28 via the SSRN
    cookie-jar + Delivery.cfm redirect; saved in
    docs/literature/cosemans_frehen_salience_2021/).
    Earlier draft: CFR Cologne, Feb 2017 (same title/abstract).
  - Theory: Bordalo, Gennaioli & Shleifer (2012, QJE; 2013a). Salience
    function sigma(x, x-bar) = |x - x-bar| / (|x| + |x-bar| + theta),
    theta = 0.1, delta = 0.7 — the BGS (2012) calibration to experimental
    evidence on long-shot lotteries, adopted unchanged by the paper.
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's stated
    traded rule (decile sorts on ST, 1-month hold, EW and VW legs).
    Deviations are labeled (D1)-(D6) below; none changes the rule,
    only the data available in this repo.
  - What was implemented: state space = daily returns over the past
    calendar month (each day equally likely, pi_s = 1/St). Market
    benchmark r-bar_s = equal-weighted mean return of the panel that
    day (repo proxy for the paper's EW CRSP index — deviation D1).
    Salience sigma_is per Eq. (8); days ranked by salience (k=1 most
    salient, average ranks on ties); salience weights from Eq. (3),
    omega_is = delta^{k_is} / sum_{s'} delta^{k_{is'}} pi_{s'}; ST =
    cov(omega, r) = salience-weighted minus equal-weighted past-month
    daily return, Eq. (9). Monthly month-end sorts into deciles;
    long decile 1 (lowest ST) / short decile 10 (highest ST); hold
    the next calendar month. Filters: month-end close >= $5, >= 15
    daily observations in the formation month (paper §3).
  - Deviations:
    (D1) MARKET BENCHMARK: paper uses the equal-weighted CRSP index
    (all NYSE/AMEX/NASDAQ stocks). Repo proxy = EW mean return of
    S&P 500 index members with a valid return that day. The paper
    itself redefines the benchmark to the choice set in subsample
    analyses (fn. 7), so a member-only benchmark is in the spirit of
    the theory, but it is NOT the CRSP index: the panel is large-cap
    only, so benchmark returns are less dispersed than the CRSP EW
    index and salience (which keys on |r_is - r-bar_s|) is computed
    against a tamer reference.
    (D2) UNIVERSE: paper = all CRSP stocks 1926-2015. Ours = S&P 500
    index members (PIT membership, data/membership/sp500.csv),
    2015-02 to 2026-09 holding months (panel starts 2015-01-02).
    No micro-caps, no NASDAQ small-caps — the segment where the
    paper finds the effect strongest (extreme-decile stocks average
    ~$50m market cap; ours are all large-cap). Expect attenuation,
    especially value-weighted.
    (D3) PRICES: panel closes are split-adjusted (Yahoo-style) while
    the paper uses unadjusted CRSP closes for the $5 filter. A stock
    that later split can show an adjusted price < $5 while its true
    price at formation was >= $5 (and vice versa for reverse splits).
    The filter is applied on adjusted closes as-is and labeled here.
    (D4) VALUE WEIGHTS: paper weights by CRSP market cap (price x
    shares outstanding). Ours = formation-month-end close x latest
    PIT diluted shares outstanding (weightedAverageShsOutDil from
    data/fundamentals_pit_q.csv, acceptedDate <= formation date).
    Diluted shares exceed shares outstanding, but the ratio is near-
    constant within a month so VW weights are approximately right.
    Stocks with no PIT shares record are excluded from the VW legs
    only (coverage reported per run; EW legs unaffected).
    (D5) HOLDING RETURNS: paper uses CRSP monthly returns (delisting
    returns included). Ours = close-to-close over the holding month
    (last trading day of t+1 / last trading day of t - 1). A stock
    with no valid close at either end is dropped from that month's
    decile return (counted in diagnostics).
    (D6) SAMPLE: 2015-2026 (140 holding months) vs the paper's
    1926-2015 (90 years). No overlap with the paper's sample. This
    is an out-of-sample test on a large-cap-only panel, not a
    replication of the paper's numbers — judge it as such.
  - Validation (this build, run 2026-10-28, 140 holding months
    Feb 2015-Sep 2026, S&P 500 PIT members, mean 468 eligible
    stocks/formation month): st_ew mean -0.16%/mo (t=-0.57),
    CAGR -2.56%, Sharpe -0.166, MaxDD -51.40%; FF5 alpha -0.50%/mo
    (t=-1.72), FF6 -0.45%/mo (t=-1.55). st_vw mean -0.25%/mo
    (t=-0.66), CAGR -4.19%, MaxDD -64.12%; FF5 alpha -0.54%/mo
    (t=-1.40). st_longonly (D1 EW) mean +1.00%/mo, CAGR +10.16%,
    Sharpe +0.566, MaxDD -33.58%, FF5 alpha -0.34%/mo (t=-1.78)
    — the long leg earns the market return, no alpha. Decile EW
    means are FLAT, not monotone: D1 +1.00 ... D10 +1.15%/mo.
    Subperiods: 2015-2019 EW +0.58%/mo (t=+1.58, right sign, weak);
    2020-2026 EW -0.70%/mo (t=-1.76, sign flipped). VERDICT:
    honest NEGATIVE on this panel/sample — see WHERE TO FIND
    RESULTS.

ALGORITHM INTUITION:
  Salience theory (Bordalo, Gennaioli & Shleifer 2012) says decision
  makers overweight the attributes of an option that stand out
  relative to the context. A stock's past daily returns are its
  "payoffs"; the context is the market return that day. A +10% day
  when the market is flat is more salient than a +10% day when the
  market is +9% (diminishing sensitivity: the denominator
  |r| + |r-bar| + theta). Investors form expectations by extrapolating
  salience-weighted past returns, so a stock whose best days were the
  salient ones looks better than its objective past return warrants:
  it gets bought, overpriced, and then earns low returns when the
  mispricing corrects. Conversely a stock whose worst days were
  salient looks worse than it is, gets sold, underpriced, and earns
  high returns. ST = salience-weighted minus equal-weighted past-month
  return measures exactly that distortion in expectations; the paper's
  model gives E[r] = -ST. The trade is the correction leg: buy the
  stocks the salient thinkers just sold (low ST), sell the ones they
  just bought (high ST), hold one month while the over/underpricing
  corrects.

WHEN IT WORKS:
  The paper's full sample (1926-2015): the EW high-low ST spread is
  -1.28%/mo (t=-10.73) and the VW spread -0.60%/mo (t=-4.08), with
  FF5 alphas -1.44% (EW) / -0.80% (VW) and FF6 alphas -1.32% / -0.64%.
  The effect is strongest among small stocks with greater limits to
  arbitrage and in high-sentiment months (Baker-Wurgler sentiment
  above median), and it does NOT weaken in the paper's most recent
  subperiod (Table 9: H-L spread 92 bps 1980-1999 -> 98 bps
  2000-2015), unlike short-term reversal, which fades from 227 bps
  (1931-1963) to 54 bps (2000-2015). It survives controls for
  reversal, lottery demand (MAX), idiosyncratic volatility,
  attention-grabbing news, and the bid-ask bounce (quote-midpoint
  returns). As a cross-sectional relative-value bet it is near market-
  neutral by construction (long-short deciles).

WHEN IT DOESN'T:
  Large caps: the paper's own mechanism (limits to arbitrage) says
  the effect should be weakest where arbitrage is cheapest — and an
  independent replication (Kim, Donghoon — see SOURCE note in the
  spec) finds exactly that: on 1962-2020 the VW high-low spread is
  -0.07%/mo (t=-0.40) and the VW alpha -0.28% (t=-1.64) — the
  value-weighted effect VANISHES in the modern sample (1927-2020 VW
  is still -0.46%, t=-3.15, so the early decades carry it). Our panel
  is large-cap-only S&P 500, so VW attenuation is the expected
  outcome here, not a surprise — validate EW first. The effect is
  also a one-month correction: it does not persist at 3/6/12-month
  horizons (Cakici & Zaremba 2022, 49 countries: no salience anomaly
  at longer horizons; no VW anomaly at all internationally). It is a
  mispricing-correction bet, so it loses when salient upsides keep
  running (momentum regimes, squeezes) and when the "salient
  downside" stocks are genuinely distressed rather than merely
  underbought. No transaction costs are modeled here; monthly
  turnover is 100% of both legs, so a live implementation pays full
  monthly round-trip costs plus short borrow on the high-ST leg.

PAPER-UNIQUE ITEMS:
  - State space: daily returns over the past calendar month, each day
    equally likely (pi_s = 1/St, St = trading days in the month).
  - Salience: sigma = |r_is - r-bar_s| / (|r_is| + |r-bar_s| +
    theta), theta = 0.1; r-bar = equal-weighted CRSP index return.
  - Weights: rank days by salience (k=1 most salient);
    omega_is = delta^{k_is} / sum_{s'} delta^{k_{is'}} pi_{s'},
    delta = 0.7. (With equal pi this gives subjective probabilities
    pi-tilde_s = delta^{k_s} / sum delta^{k_s}; ST is then the
    salience-weighted mean daily return minus the equal-weighted
    mean. The build brief's shorthand "delta^k / sum delta^k *
    pi_s" is the same formula up to the Eq. (3) denominator.)
  - ST_i,t = cov(omega, r) = EST[r] - r-bar_i (Eq. 9); E[r] = -ST.
  - Sorts: deciles on ST at month-end; long low-ST / short high-ST;
    hold month t+1. EW and VW legs.
  - Filters: price >= $5 at end of previous month; >= 15 daily
    return observations in the formation month.
  - Sample: CRSP NYSE/AMEX/NASDAQ, Jan 1926-Dec 2015.
  - Headline numbers (paper Table 1, 1926-2015): EW H-L -1.28%/mo
    (t=-10.73), VW H-L -0.60%/mo (t=-4.08); FF5 alphas -1.44% EW
    (t=-12.50) / -0.80% VW; FF6 alphas -1.32% EW (t=-11.01) /
    -0.64% VW (t=-3.91). VW decile raw returns decline nearly
    monotonically from 0.92%/mo (low ST) to 0.32%/mo (high ST).
  - Kim replication (1927-2020): EW H-L -1.21% (t=-8.97), VW -0.46%
    (t=-3.15); 1962-2020: EW (not reported in the brief extract),
    VW H-L -0.07% (t=-0.40), VW alpha -0.28% (t=-1.64).

DRAWDOWN ANATOMY (this build — observed; 140 holding months
  Feb 2015-Sep 2026):
  - Worst, st_ew (OBSERVED): peak 2020-01-31 -> trough 2026-06-30,
    -51.40%, NOT recovered by Sep 2026. A 6.5-year grind, not a
    crash: yearly H-L means turn negative from 2020 on (2020 -0.63,
    2022 -1.15, 2024 -0.71, 2025 -1.53, 2026 -2.01 %/mo; only 2021
    +0.76 and 2023 +0.05 positive). Mechanism (INFERRED): the
    correction leg stopped correcting — salient-upside stocks kept
    running in momentum/squeeze regimes instead of reverting, so
    the short high-ST leg bled while the long low-ST leg did not
    compensate. Worst single months: Nov 2024 -11.26% (post-election
    rally month), Feb 2026 -10.38%, May 2026 -9.37%. Lesson: on
    large caps in the 2020s the trade is a slow bleed, not a blow-up
    — the edge decayed rather than crashing.
  - Worst, st_vw (OBSERVED): same episode, deeper: peak 2020-01-31
    -> trough 2026-06-30, -64.12%, not recovered. VW legs
    concentrate in mega-caps, where salient upsides ran hardest
    (worst month Nov 2024 -19.90%). Second-worst month Mar 2020
    -14.90% (COVID crash month — the long low-ST leg, stocks whose
    downsides were salient in Feb, fell further into the crash
    while the short leg did not offset; mechanism INFERRED).
  - Second episode, st_ew (OBSERVED): peak 2015-05-29 -> trough
    2016-04-29, -11.96%, recovered 2017-02-28 (~9 months). Early-
    sample wobble inside the period when the effect still pointed
    the right way (2015-2019 mean +0.58%/mo).
  - st_longonly (OBSERVED): MaxDD -33.58%, peak 2019-12-31 ->
    trough 2020-03-31 (COVID crash), recovered 2020-11-30; second
    -28.80%, peak 2021-12-31 -> trough 2022-09-30 (2022 bear),
    recovered 2024-02-29. These are market drawdowns, not
    ST-specific: the D1 leg has FF5 R2 = 0.879, i.e. it behaves
    like the market. Worst month Mar 2020 -24.56%.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_salience.py`
    (per-mode monthly mean H-L return + t-stat, FF5/FF6 alphas,
    CAGR / Sharpe / MaxDD, subperiod split, decile means, VW
    coverage diagnostics).
  - Spec: docs/specs/salience.md.
  - Literature: docs/literature/cosemans_frehen_salience_2021/
    (SSRN PDF + source.md).
  - Data: data/sp500_ohlcv.parquet (daily closes, 2015-01-02 to
    2026-10-09, 786 ever-member tickers), data/membership/sp500.csv
    (PIT membership), data/fundamentals_pit_q.csv (PIT diluted
    shares for VW), data/french_ff5_monthly.parquet +
    data/french_mom_monthly.parquet (factor data through Aug 2026).
  - Validation (this build, run 2026-10-28, twice, identical
    figures — deterministic, no randomness):
    Holding months Feb 2015-Sep 2026 (140); eligible stocks mean
    468/formation month (min 395, max 506); deciles ~47 stocks;
    VW PIT-mcap coverage 99.7% (D1) / 99.6% (D10); zero holding-
    return gaps. Mean ST: D1 -2.388%/day, D10 +2.460%/day.
    Decile EW mean monthly returns: D1 +1.00, D2 +0.79, D3 +0.81,
    D4 +0.63, D5 +0.71, D6 +0.73, D7 +0.88, D8 +0.61, D9 +1.08,
    D10 +1.15 (%/mo) — flat, NOT the paper's monotone decline.
    | Mode | Ours mean/mo (t) / CAGR / Sharpe / MaxDD | Paper-implied
      long-low/short-high (H-L sign-flipped) / FF5 alpha |
    | st_ew | -0.16% (t=-0.57) / -2.56% / -0.166 / -51.40% ;
      FF5 alpha -0.50% (t=-1.72), FF6 -0.45% (t=-1.55) |
      paper +1.28%/mo, FF5 +1.44%, FF6 +1.32% |
    | st_vw | -0.25% (t=-0.66) / -4.19% / -0.193 / -64.12% ;
      FF5 alpha -0.54% (t=-1.40), FF6 -0.44% (t=-1.14) |
      paper +0.60%/mo, FF5 +0.80%, FF6 +0.64% |
    | st_longonly | +1.00%/mo (t=+1.93) / +10.16% / +0.566 /
      -33.58% ; FF5 alpha -0.34% (t=-1.78), FF6 -0.24% (t=-1.37) |
      no paper counterpart (long-only leg; earns the market, no alpha) |
    Subperiods (H-L legs): 2015-02..2019-12 EW +0.58%/mo (t=+1.58),
    VW +0.55%/mo (t=+1.56); 2020-01..2026-09 EW -0.70%/mo
    (t=-1.76), VW -0.84%/mo (t=-1.39). Yearly EW H-L means:
    2015 +0.27, 2016 +0.39, 2017 +0.27, 2018 +0.44, 2019 +1.52,
    2020 -0.63, 2021 +0.76, 2022 -1.15, 2023 +0.05, 2024 -0.71,
    2025 -1.53, 2026 -2.01 (%/mo).
    Reevaluation audit (2026-10-28, second look, /tmp diagnostics, not
    committed): headline figures reproduce EXACTLY (re-run of main()).
    Variants, all EW H-L unless noted: theta/delta sensitivity
    (delta 0.5/0.9, theta 0.05/0.20) -0.29 to -0.35%/mo — no
    calibration rescues it; quintile sorts (5 buckets) -0.23%/mo;
    value-weighted benchmark -0.39%/mo; plain 1-month reversal H-L
    -0.04%/mo full-sample (+0.71% in 2015-2019, -0.58% in 2020-2026)
    — reversal itself flips the same way; ST residualized on the
    past-month return (cross-sectional OLS each month, sort on the
    residual) -0.04%/mo full-sample, -0.13% in 2015-2019 and +0.02%
    in 2020-2026 — i.e. the 2015-2019 "right-way" +0.58% was the
    reversal component of ST, not salience: the salience-specific
    component is ~zero in BOTH subperiods. A small-cap-universe test
    is DATA-BLOCKED: no small-cap price panel exists in the repo
    (only S&P 500 / Nasdaq-100 / Dow-30 panels).
    VERDICT: honest NEGATIVE. The paper's effect does not survive
    out-of-sample on large-cap S&P 500 stocks 2015-2026: both legs
    are wrong-signed and insignificant full-sample, the decile
    pattern is flat, and the sign flips after 2019. This is
    consistent with the paper's own mechanism (effect strongest
    where limits to arbitrage bind — small caps, absent here) and
    with Kim's replication (VW -0.07%, t=-0.40, 1962-2020). The
    2015-2019 subperiod points the right way (+0.58%/mo) but is
    insignificant and half the paper's magnitude. Do NOT promote
    on these numbers; a small-cap universe would be needed to test
    the paper's claim fairly. FF alphas use plain OLS t-stats
    (paper: Newey-West) on 139 months (factor data ends Aug 2026).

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

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

ensure_cache("sp500_ohlcv.parquet")
ensure_cache("membership/sp500.csv")
ensure_cache("fundamentals_pit_q.csv")
ensure_cache("french_ff5_monthly.parquet")
ensure_cache("french_mom_monthly.parquet")

# ============================================================
# Paper parameters (single place to update rules)
# ============================================================
THETA = 0.1  # salience-function parameter (BGS 2012 calibration)
DELTA = 0.7  # salience-decay parameter (BGS 2012 calibration)
PRICE_MIN = 5.0  # paper §3: exclude price < $5 at formation month-end
MIN_OBS = 15  # paper §3: >= 15 daily return obs in formation month
N_DECILES = 10  # paper Table 1: decile sorts on ST

MODE_REGISTRY = {
    "st_ew": {
        "label": "Long low-ST decile / short high-ST decile, equal-weighted legs (headline)",
        "weighting": "ew",
        "legs": "long_short",
        # No fixed tickers: cross-sectional universe = S&P 500 PIT
        # members in data/sp500_ohlcv.parquet. Algo logic reads the
        # weighting/legs config, never literals.
        "tickers": {},
    },
    "st_vw": {
        "label": "Long low-ST decile / short high-ST decile, value-weighted legs (PIT mcap)",
        "weighting": "vw",
        "legs": "long_short",
        "tickers": {},
    },
    "st_longonly": {
        "label": "Long low-ST decile only, equal-weighted",
        "weighting": "ew",
        "legs": "long_only",
        "tickers": {},
    },
}

_CACHE = {}


# ============================================================
# Data loading
# ============================================================
def _load_panel():
    """Daily closes, PIT membership mask, daily returns, EW benchmark.

    Benchmark r-bar_s = equal-weighted mean return of index members
    with a valid return on day s (repo proxy for the paper's EW CRSP
    index — deviation D1). Membership follows the repo convention:
    member on [date_added, date_removed] inclusive.
    """
    if "panel" in _CACHE:
        return _CACHE["panel"]
    path = os.path.join(_ROOT, "data", "sp500_ohlcv.parquet")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[salience] data/sp500_ohlcv.parquet is missing or empty.\n"
            "Manual step: rebuild it via the registered builder "
            "(data/pull_ohlcv.py), then re-run this strategy."
        )
    px = pd.read_parquet(path)
    close = px["Close"].copy()
    close.index = pd.to_datetime(close.index).as_unit("ns")
    close = close.sort_index()
    close = close.where(close > 0)  # guard against non-positive prints
    tickers = list(close.columns)

    mem = pd.read_csv(os.path.join(_ROOT, "data", "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"], errors="coerce")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce")
    idx = close.index
    tset = set(tickers)
    pos = {t: i for i, t in enumerate(tickers)}
    lo, hi = idx[0], idx[-1]
    member = np.zeros((len(idx), len(tickers)), dtype=bool)
    for r in mem.itertuples():
        if r.ticker not in tset or pd.isna(r.date_added):
            continue
        s = max(r.date_added, lo)
        e = r.date_removed if pd.notna(r.date_removed) else hi
        e = min(e, hi)
        if e < s:
            continue
        i0 = idx.searchsorted(s)
        i1 = idx.searchsorted(e, side="right")
        member[i0:i1, pos[r.ticker]] = True
    member = pd.DataFrame(member, index=idx, columns=tickers)

    rets = close.pct_change(fill_method=None)
    bench = rets.where(member).mean(axis=1, skipna=True)
    out = (close, member, rets, bench)
    _CACHE["panel"] = out
    return out


def _pit_shares(formation_dates):
    """PIT diluted shares outstanding at each formation date.

    Latest weightedAverageShsOutDil with acceptedDate <= formation
    date (no lookahead). BOTH sides normalized to datetime64[ns]
    (merge_asof convention). Cached per formation-date set.
    """
    key = tuple(pd.to_datetime(formation_dates).strftime("%Y-%m-%d"))
    if key in _CACHE:
        return _CACHE[key]
    fund = pd.read_csv(
        os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
        usecols=["symbol", "stmt", "acceptedDate", "weightedAverageShsOutDil"],
    )
    fund = fund[fund["stmt"] == "income-statement"].dropna(subset=["weightedAverageShsOutDil"])
    fund["acceptedDate"] = pd.to_datetime(fund["acceptedDate"]).dt.as_unit("ns")
    fund = fund.sort_values(["symbol", "acceptedDate"])
    fund = fund.drop_duplicates(subset=["symbol", "acceptedDate"], keep="last")
    sig = pd.DataFrame({"s": pd.to_datetime(formation_dates).as_unit("ns")})
    sig = sig.sort_values("s")
    out = {}
    for sym, g in fund.groupby("symbol", sort=False):
        m = pd.merge_asof(
            sig,
            g[["acceptedDate", "weightedAverageShsOutDil"]],
            left_on="s",
            right_on="acceptedDate",
            direction="backward",
        )
        out[sym] = m["weightedAverageShsOutDil"].to_numpy()
    panel = pd.DataFrame(out, index=pd.to_datetime(formation_dates).as_unit("ns"))
    _CACHE[key] = panel
    return panel


# ============================================================
# ST construction (paper §2.4, Eqs. 3/8/9)
# ============================================================
def _compute_st(R, bench):
    """ST for one formation month.

    R: DataFrame of daily returns (days x stocks) in the formation
    month; bench: Series of benchmark returns (same days).
    Returns (ST Series, n_obs Series). A stock's state space is its
    own valid days (paper requires >= 15; interior missing days are
    dropped from that stock's state space and noted in the docstring).
    Ties in salience get average ranks (fractional k is fine in
    delta**k); tied days then share the same weight.
    """
    b = bench.to_numpy()[:, None]
    r = R.to_numpy(dtype=float)
    sigma = np.abs(r - b) / (np.abs(r) + np.abs(b) + THETA)
    sig = pd.DataFrame(sigma, index=R.index, columns=R.columns)
    ranks = sig.rank(axis=0, method="average", ascending=False)
    w = DELTA**ranks
    w = w.div(w.sum(axis=0, skipna=True), axis="columns")
    sw = (w * R).sum(axis=0, skipna=True)
    ew = R.mean(axis=0, skipna=True)
    st = sw - ew
    n_obs = R.notna().sum(axis=0)
    return st, n_obs


def _complete_holding_months(idx):
    """Holding months whose last trading day is within 3 calendar days
    of month-end (excludes the partial edge month, e.g. Oct 2026)."""
    months = pd.period_range(idx[0].to_period("M"), idx[-1].to_period("M"), freq="M")
    complete = set()
    for m in months:
        days = idx[idx.to_period("M") == m]
        if len(days) == 0:
            continue
        month_end = m.to_timestamp(how="end").normalize()
        if (month_end - days[-1]).days <= 3:
            complete.add(m)
    return complete


def _build_monthly():
    """Per-formation-month decile returns and diagnostics.

    Returns (monthly DataFrame indexed by holding-month-end, decile
    DataFrame of EW decile returns, diagnostics dict). Formation
    months run Jan 2015 .. Aug 2026; holding months Feb 2015 ..
    Sep 2026 (140 months).
    """
    if "monthly" in _CACHE:
        return _CACHE["monthly"]
    close, member, rets, bench = _load_panel()
    idx = close.index
    complete = _complete_holding_months(idx)
    months = pd.period_range(idx[0].to_period("M"), idx[-1].to_period("M"), freq="M")
    # Formation month m needs holding month m+1 complete.
    formation = [m for m in months if (m + 1) in complete and len(idx[idx.to_period("M") == m]) > 0]
    form_ends = pd.DatetimeIndex([idx[idx.to_period("M") == m][-1] for m in formation])
    shares = _pit_shares(form_ends)

    rows, dec_rows, diag = (
        [],
        [],
        {
            "n_elig": [],
            "n_d1": [],
            "n_d10": [],
            "vw_cov_d1": [],
            "vw_cov_d10": [],
            "n_nocov_d1": [],
            "n_nocov_d10": [],
            "n_nohold_d1": [],
            "n_nohold_d10": [],
            "st_d1": [],
            "st_d10": [],
        },
    )
    for m, f_end in zip(formation, form_ends, strict=False):
        h_end = idx[idx.to_period("M") == (m + 1)][-1]
        fdays = idx[idx.to_period("M") == m]
        R = rets.loc[fdays]
        st, n_obs = _compute_st(R, bench.loc[fdays])
        price_end = close.loc[f_end]
        elig = member.loc[f_end] & (price_end >= PRICE_MIN) & (n_obs >= MIN_OBS)
        st_e = st[elig].dropna()
        if len(st_e) < N_DECILES * 2:
            continue
        order = st_e.sort_values(kind="stable")
        n = len(order)
        dec = np.minimum(N_DECILES - 1, (np.arange(n) * N_DECILES) // n)
        buckets = {d: list(order.index[dec == d]) for d in range(N_DECILES)}
        # Holding return: close-to-close over the holding month (D5).
        hold = close.loc[h_end] / close.loc[f_end] - 1.0
        mcap = price_end * shares.loc[f_end]
        mcap = mcap.where(mcap > 0)
        row = {"hold_end": h_end}
        dec_ret = {"hold_end": h_end}
        for d, tickers in buckets.items():
            h = hold.reindex(tickers)
            valid = h.dropna()
            dec_ret[f"d{d + 1}"] = float(valid.mean()) if len(valid) else np.nan
            if d == 0:
                d1_ew = float(valid.mean()) if len(valid) else np.nan
                diag["n_d1"].append(len(valid))
                diag["n_nohold_d1"].append(len(tickers) - len(valid))
                mc = mcap.reindex(tickers)
                vv = valid.index.intersection(mc.dropna().index)
                wsum = float(mc.loc[vv].sum()) if len(vv) else np.nan
                d1_vw = float((hold.loc[vv] * mc.loc[vv]).sum() / wsum) if len(vv) and wsum > 0 else np.nan
                diag["vw_cov_d1"].append(len(vv) / len(tickers))
                diag["n_nocov_d1"].append(len(tickers) - len(vv))
                diag["st_d1"].append(float(order.iloc[dec == 0].mean()))
            if d == N_DECILES - 1:
                d10_ew = float(valid.mean()) if len(valid) else np.nan
                diag["n_d10"].append(len(valid))
                diag["n_nohold_d10"].append(len(tickers) - len(valid))
                mc = mcap.reindex(tickers)
                vv = valid.index.intersection(mc.dropna().index)
                wsum = float(mc.loc[vv].sum()) if len(vv) else np.nan
                d10_vw = float((hold.loc[vv] * mc.loc[vv]).sum() / wsum) if len(vv) and wsum > 0 else np.nan
                diag["vw_cov_d10"].append(len(vv) / len(tickers))
                diag["n_nocov_d10"].append(len(tickers) - len(vv))
                diag["st_d10"].append(float(order.iloc[dec == N_DECILES - 1].mean()))
        row["d1_ew"], row["d10_ew"] = d1_ew, d10_ew
        row["d1_vw"], row["d10_vw"] = d1_vw, d10_vw
        row["hl_ew"] = d1_ew - d10_ew
        row["hl_vw"] = d1_vw - d10_vw
        rows.append(row)
        dec_rows.append(dec_ret)
        diag["n_elig"].append(n)
    monthly = pd.DataFrame(rows).set_index("hold_end").sort_index()
    deciles = pd.DataFrame(dec_rows).set_index("hold_end").sort_index()
    out = (monthly, deciles, diag)
    _CACHE["monthly"] = out
    return out


def compute_mode_returns(mode):
    """Monthly strategy returns for one mode (month-end indexed)."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown salience mode: {mode}")
    cfg = MODE_REGISTRY[mode]
    monthly, _, _ = _build_monthly()
    if cfg["legs"] == "long_only":
        r = monthly["d1_ew"]
    elif cfg["weighting"] == "ew":
        r = monthly["hl_ew"]
    else:
        r = monthly["hl_vw"]
    r = pd.Series(r, dtype=float).dropna()
    r.attrs["n_months"] = int(len(r))
    r.attrs["first"] = str(r.index[0].date()) if len(r) else ""
    r.attrs["last"] = str(r.index[-1].date()) if len(r) else ""
    return r


# ============================================================
# Stats / factor regressions
# ============================================================
def _stats_monthly(r):
    r = pd.Series(r).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "mean_mo": np.nan,
            "tstat": np.nan,
            "cagr": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "win_rate": np.nan,
            "worst": np.nan,
            "best": np.nan,
        }
    eq = (1 + r).cumprod()
    yrs = len(r) / 12
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = r.mean() / r.std(ddof=1) * np.sqrt(12) if r.std(ddof=1) > 0 else np.nan
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std(ddof=1) > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "n": int(len(r)),
        "mean_mo": float(r.mean()),
        "tstat": float(tstat),
        "cagr": float(cagr),
        "vol": float(vol),
        "sharpe": float(sharpe),
        "maxdd": float(maxdd),
        "win_rate": float((r > 0).mean()),
        "worst": float(r.min()),
        "best": float(r.max()),
    }


def _ff_alpha(r):
    """FF5 / FF6 (Fama-French 2018) alphas by OLS on monthly excess
    returns. Factors in percent -> decimals; index is month-start, so
    holding months are keyed by (year, month). Plain OLS t-stats
    (paper uses Newey-West — labeled). Months without factor data
    (Sep 2026) are excluded from the regressions only."""
    ff5 = pd.read_parquet(os.path.join(_ROOT, "data", "french_ff5_monthly.parquet")) / 100.0
    mom = pd.read_parquet(os.path.join(_ROOT, "data", "french_mom_monthly.parquet"))["Mom"] / 100.0
    keys = pd.DatetimeIndex([pd.Timestamp(y, m, 1) for y, m in zip(r.index.year, r.index.month, strict=False)])
    f = pd.DataFrame(
        {
            "rf": ff5["RF"].reindex(keys).to_numpy(),
            "mktrf": ff5["Mkt-RF"].reindex(keys).to_numpy(),
            "smb": ff5["SMB"].reindex(keys).to_numpy(),
            "hml": ff5["HML"].reindex(keys).to_numpy(),
            "rmw": ff5["RMW"].reindex(keys).to_numpy(),
            "cma": ff5["CMA"].reindex(keys).to_numpy(),
            "mom": mom.reindex(keys).to_numpy(),
        },
        index=r.index,
    )
    f = f.dropna()
    y = (r.loc[f.index] - f["rf"]).to_numpy()
    out = {}
    for name, cols in (
        ("ff5", ["mktrf", "smb", "hml", "rmw", "cma"]),
        ("ff6", ["mktrf", "smb", "hml", "rmw", "cma", "mom"]),
    ):
        X = np.column_stack([np.ones(len(f))] + [f[c].to_numpy() for c in cols])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        dof = max(len(y) - X.shape[1], 1)
        s2 = float(resid @ resid / dof)
        cov = s2 * np.linalg.inv(X.T @ X)
        se = float(np.sqrt(cov[0, 0]))
        out[name] = {
            "alpha": float(beta[0]),
            "tstat": float(beta[0] / se) if se > 0 else np.nan,
            "n": int(len(y)),
            "r2": float(1 - resid @ resid / ((y - y.mean()) @ (y - y.mean()))),
        }
    return out


class SalienceAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="st_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown salience mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return SalienceAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("SalienceResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.n_months = rets.attrs.get("n_months", len(rets))
        out.first = rets.attrs.get("first", "")
        out.last = rets.attrs.get("last", "")
        return out


def run_mode(mode):
    return SalienceAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"mean {st['mean_mo'] * 100:+6.2f}%/mo (t={st['tstat']:+.2f})  "
        f"CAGR {st['cagr'] * 100:+6.2f}%  vol {st['vol'] * 100:5.2f}%  "
        f"Sharpe {st['sharpe']:+.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
        f"win {st['win_rate'] * 100:5.1f}%  worst {st['worst'] * 100:+.2f}%  "
        f"best {st['best'] * 100:+.2f}%"
    )


def _drawdown_episodes(equity, top=3):
    """Peak-to-trough episodes (observed), with recovery date or None."""
    eq = pd.Series(equity).dropna()
    peak = eq.cummax()
    dd = eq / peak - 1
    eps = []
    i = 0
    vals = dd.to_numpy()
    dates = dd.index
    while i < len(vals):
        if vals[i] < 0:
            j = i
            while j + 1 < len(vals) and vals[j + 1] < 0:
                j += 1
            k = int(np.argmin(vals[i : j + 1])) + i
            rec = None
            for t in range(k + 1, len(vals)):
                if vals[t] == 0:
                    rec = dates[t]
                    break
            eps.append(
                (
                    dates[i - 1] if i > 0 else dates[i],
                    dates[k],
                    float(vals[k]),
                    rec,
                    float(eq.iloc[k] / eq.iloc[i - 1] - 1) if i > 0 else float(vals[k]),
                )
            )
            i = j + 1
        else:
            i += 1
    eps.sort(key=lambda e: e[2])
    return eps[:top]


def main():
    print("=" * 76)
    print("SALIENCE THEORY AND STOCK PRICES — Cosemans & Frehen, JFE 140 (2021)")
    print("Published (US, 1926-2015): H-L EW -1.28%/mo (t=-10.73), VW -0.60%/mo")
    print("  (t=-4.08); FF5 alphas -1.44% EW / -0.80% VW; FF6 -1.32% / -0.64%.")
    print("  Our sign: LONG low-ST / SHORT high-ST = -(H-L), so a positive mean")
    print("  here corresponds to the paper's negative H-L spread.")
    print("  Kim replication: 1962-2020 VW H-L -0.07% (t=-0.40) — VW vanishes.")
    print("  Gross of costs; monthly turnover 100% of both legs.")
    print("=" * 76)
    monthly, deciles, diag = _build_monthly()
    print(f"\nHolding months: {monthly.index[0].date()} .. {monthly.index[-1].date()} ({len(monthly)} months)")
    print(
        f"Eligible stocks/formation month: mean {np.mean(diag['n_elig']):.0f} "
        f"(min {min(diag['n_elig'])}, max {max(diag['n_elig'])})"
    )
    print(f"Decile size: mean D1 {np.mean(diag['n_d1']):.1f}, D10 {np.mean(diag['n_d10']):.1f}")
    print(
        f"VW mcap coverage: D1 mean {np.mean(diag['vw_cov_d1']) * 100:.1f}%, "
        f"D10 mean {np.mean(diag['vw_cov_d10']) * 100:.1f}% "
        f"(mean stocks w/o PIT shares: D1 {np.mean(diag['n_nocov_d1']):.1f}, "
        f"D10 {np.mean(diag['n_nocov_d10']):.1f})"
    )
    print(
        f"Holding-return gaps (no valid close at hold-end): D1 mean "
        f"{np.mean(diag['n_nohold_d1']):.2f}/mo, D10 mean {np.mean(diag['n_nohold_d10']):.2f}/mo"
    )
    print(f"Mean ST: D1 {np.mean(diag['st_d1']) * 100:+.3f}%/day, D10 {np.mean(diag['st_d10']) * 100:+.3f}%/day")
    print("\nDecile mean monthly returns (EW legs, %/mo):")
    dm = deciles.mean(axis=0) * 100
    print("  " + "  ".join(f"D{i + 1} {dm[f'd{i + 1}']:+.2f}" for i in range(N_DECILES)))
    print(f"  D1-D10 (EW legs): {(dm['d1'] - dm['d10']):+.2f}%/mo")
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        st = _stats_monthly(res.returns)
        al = _ff_alpha(res.returns)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  months {st['n']} ({res.first} .. {res.last})  " + _fmt(st))
        print(
            f"  FF5 alpha {al['ff5']['alpha'] * 100:+.2f}%/mo (t={al['ff5']['tstat']:+.2f}, "
            f"R2={al['ff5']['r2']:.3f}, n={al['ff5']['n']})  "
            f"FF6 alpha {al['ff6']['alpha'] * 100:+.2f}%/mo (t={al['ff6']['tstat']:+.2f}, "
            f"R2={al['ff6']['r2']:.3f}, n={al['ff6']['n']})  [plain OLS t-stats]"
        )
        for p, t, depth, rec, _ in _drawdown_episodes(res.equity):
            rec_s = rec.date().isoformat() if rec is not None else "not recovered"
            print(f"  DD: peak {p.date()} -> trough {t.date()} {depth * 100:.2f}%, recovered {rec_s}")
        worst3 = res.returns.nsmallest(3)
        print("  worst months: " + ", ".join(f"{d.date()} {v * 100:+.2f}%" for d, v in worst3.items()))
        # Subperiod split (EW/VW H-L only).
        if mode in ("st_ew", "st_vw"):
            for label, sl in (
                ("2015-02..2019-12", slice("2015-02", "2019-12")),
                ("2020-01..2026-09", slice("2020-01", "2026-09")),
            ):
                sub = _stats_monthly(res.returns.loc[sl])
                print(
                    f"  subperiod {label}: mean {sub['mean_mo'] * 100:+.2f}%/mo (t={sub['tstat']:+.2f}, n={sub['n']})"
                )
    print("\nDone.")


if __name__ == "__main__":
    main()
