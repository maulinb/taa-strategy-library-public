#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EQER CARRY — Rubaszek, Beckmann, Ca' Zorzi & Kwas (2025), Open
Economies Review 36(4), DOI 10.1007/s11079-024-09795-0. Free full
text: ECB Working Paper 2731 (Sep 2022), verified live 2026-10-28.

Currency portfolios built on the slow convergence of exchange rates
to equilibrium (PPP- and BEER-based EqER). The headline "half-life"
(HL) portfolios add the expected appreciation from the EqER gap —
calibrated, not estimated, at a 3-year (HL3) or 10-year (HL10)
half-life — to the carry (forward premium) signal. The plain EqER
portfolios trade the misalignment alone and underperform carry; the
HL10 beats carry by ~0.06 Sharpe in-sample (HL10 0.47 vs carry 0.41; HL3 0.39 is -0.02 vs carry). The benchmark
is the standard rank-weighted carry portfolio.

SOURCE:
  - Paper: Michal Rubaszek, Joscha Beckmann, Michele Ca' Zorzi &
    Marek Kwas (2025), "Boosting Carry with Equilibrium Exchange
    Rate Estimates", Open Economies Review 36(4).
    DOI 10.1007/s11079-024-09795-0. FREE full text: ECB Working
    Paper 2731 (Sep 2022) — PDF downloaded 2026-10-28 and filed in
    the literature folder (see below). Rule, EqER estimation,
    portfolio construction, weighting schemes and headline numbers
    verified from the full WP text (eqs. 1-10, Tables 2, 3, 6).
  - Replication status: LABELED RECONSTRUCTION (PPP variant only;
    monthly cadence; 3M-rate forward proxy; BEER NOT BUILT — see
    deviations).
  - What was implemented (WP eqs. in brackets):
    G-10 = AUD, CAD, CHF, EUR, GBP, JPY, NZD, NOK, SEK, USD (USD
    is the numeraire; its signal is 0 in every strategy and its
    excess return is 0). Real log exchange rate
    q_it = log(S_it) + log(P_it) - log(P_US,t), S = USD per foreign
    unit (month-end), P = CPI. PPP equilibrium [eq. 1] is the
    RECURSIVE expanding mean of q with a 20-year initial window:
    q_it^PPP = mean(q_i, 1971..t), first formation month is the
    first month with >= 240 q observations. Misalignment
    mis_it = q_it^PPP - q_it; long undervalued (mis > 0).
    Signals [eqs. 5-7]: xEqER = mis; xC = s - f proxied by
    (r_i - r_US)/12 (monthly fraction of the 3M rate); xHL =
    delta * mis + xC with delta = 1 - 2^(-1/(12*HL)) per month,
    i.e. HL3 delta = 0.01907, HL10 delta = 0.00576 (the paper's
    quarterly delta is 1 - 2^(-1/(4*HL))). Benchmarks: value
    xV = -(q_{t-1} - q_{t-60}) (paper: 5-year change, quarterly
    q_{t-1} - q_{t-20}); momentum xM = s_t - s_{t-1} (paper:
    quarterly change) — a 1-month lookback, i.e. a lookback
    SHORTENING, not merely a rescaling to months. Excess return [eq. 3]:
    R_i = (S_{t+1}/S_t)(1 + r_i/12)/(1 + r_US/12) - 1 for a long
    foreign currency; a short position earns -R_i. Portfolio
    return [eq. 10]: R = sum_i w_i R_i.
    Weights: baseline RANK [eq. 8] w = c (rank(x) - mean rank);
    LINEAR [eq. 9] w = c (x - xbar); MINMAX: top 3 / bottom 3
    baskets, equal weights within a basket, middle flat (4 at
    10 signals, 3 at 9 signals). In all three schemes c is scaled
    so the long side sums to +1 and the short side to -1 ("short
    and long positions are the same and amount to one unit",
    sec. 3) — and that +1/-1 INCLUDES the USD numeraire leg
    (signal 0, return 0) in the signal row, so traded foreign
    gross is < 2 whenever USD carries non-zero weight.
  - Deviations: (D1) BEER NOT BUILT. The BEER equilibrium [eq. 2]
    q^BEER = mu_i + a1*gdp + a2*nfa + a3*tot needs a panel FMOLS
    regression on relative per-capita GDP (PPP), net foreign
    assets / GDP and terms of trade — quarterly, 1975-2020, from
    IMF BOP / Lane-Milesi-Ferretti / national sources. NONE of
    these three fundamentals exists in any repo cache (the macro
    panel holds IP/retail/unemployment/CPI/PPI only), and
    vendoring them is a separate data project. No BEER mode is
    shipped and no BEER number is claimed; the PPP variant is
    the primary build. (D2) MONTHLY cadence: the paper rebalances
    QUARTERLY (signals at quarter-end, held one quarter,
    evaluation 1995Q1-2021Q1). This build forms signals at every
    month-end and holds one month; delta and the value lookback
    are rescaled to months (see above), except momentum, which is
    shortened from the paper's 3-month quarterly change to a
    1-month change — a lookback shortening, not merely a
    rescaling. Labeled. (D3) FORWARD
    PROXY: the paper uses 1-quarter forward premia from
    Refinitiv; this build proxies s - f = (r_i - r_US)/12 from
    monthly 3M interbank rates (data/countrymom_fx.csv) — same
    CIP proxy the repo's other FX strategies use. Labeled.
    (D4) EUR CPI splice: the paper uses a PPP-GDP-weighted
    average of the 11 founding euro members pre-1999; the repo
    has only German CPI before the euro-area HICP starts
    (1996-12). EUR CPI is backcast before 1996-12 by chaining
    German CPI growth rates onto the HICP level (no level jump).
    Labeled. (D5) SAMPLE: paper 1995Q1-2021Q1; ours is monthly
    and per-mode. EqER/HL: first formation Dec 1990 (240-month
    PPP window from Jan 1971), last Dec 2023 (N=397) — 9
    currencies until CHF 3M rates start (Jul 1999), 10 after.
    Carry/value/momentum: first formation Jan 1982 (9 currencies
    with rates; CHF joins Jul 1999); carry runs to Feb 2026
    (N=529; GBP/EUR 3M rates in the cache end Jan 2026), value
    to Jan 2024 (CPI end), momentum to Feb 2026. Foreign CPI in
    the repo cache is stale after 2023-12 — re-run
    data/pull_countrymom_macro.py --force to refresh. JPY CPI
    stops 2021-06 in the cache, so JPY drops out of the
    cross-section (N=9) from Jul 2021; same refresh fixes it.
    The headline ours-vs-published comparison uses the COMMON
    window (formations Jul 1999-Dec 2020, N=258) so all modes
    share one sample. (D6) No transaction costs
    (paper's headline Sharpes are gross too; its Table 6 costs
    panel cuts Sharpe by ~0.03).
    (D7) SAME-MONTH CPI: signals use CPI for month t with no
    lag and no publication delay — a backtest convention, not a
    claim that CPI was available at formation; live trading
    would need lagged CPI.
  - Validation (paper, Table 2 baseline, rank weights,
    1995Q1-2021Q1, quarterly):
      C (carry): mean 3.38%, SD 8.34%, Sharpe 0.41, MaxDD -16.94%.
      EqER PPP: mean 1.61%, SD 6.80%, Sharpe 0.24.
      HL3 PPP: mean 3.00%, SD 7.65%, Sharpe 0.39.
      HL10 PPP: mean 4.03%, SD 8.52%, Sharpe 0.47.
      EqER BEER: mean 3.19%, Sharpe 0.42; HL3 BEER 3.67%/0.43;
      HL10 BEER 4.16%/0.47. V: 2.20%/0.28; M: -0.72%/-0.10.
      Table 6, 2010-2020: C Sharpe 0.27; HL10 PPP 0.46 (the
      most stable); HL3 PPP 0.10; HL10 BEER 0.31.
  - Validation (this build, main() output 2026-10-28; COMMON window
    = formations Jul 1999-Dec 2020, N=258, the paper's 1995Q1-2021Q1
    as closely as repo data allow; monthly cadence vs quarterly):
      C carry rank: ours mean 2.68%, SD 7.17%, Sharpe 0.373
        (paper 3.38% / 8.34% / 0.41).
      EqER PPP rank: ours 1.92% / 6.10% / 0.315
        (paper 1.61% / 6.80% / 0.24).
      HL3 PPP rank: ours 2.77% / 5.88% / 0.471
        (paper 3.00% / 7.65% / 0.39).
      HL10 PPP rank: ours 3.86% / 7.04% / 0.548
        (paper 4.03% / 8.52% / 0.47).
      V rank: ours 1.22% / 0.162 (paper 2.20% / 0.28); M rank:
        ours 0.01% / 0.001 (paper -0.72% / -0.10).
      2010-2020: C 0.085 (paper 0.27); HL3 PPP 0.051 (paper 0.10);
        HL10 PPP 0.325 (paper 0.46). Weaker post-2010 in both,
        HL10 still the most stable — same pattern as the paper.
      Tail gap (honest): our MaxDDs are roughly DOUBLE the
        paper's (carry -29.7% vs -16.9%; HL10 -30.4% vs -15.7%)
        — see DRAWDOWN ANATOMY. Means/Sharpes replicate; the
        2007-08 tail does not.
      Full-sample carry rank (Jan 1982-Feb 2026, N=529): mean
        3.24%, Sharpe 0.431 (paper 3.38% / 0.41) — the closest
        single-number match in the build.

ALGORITHM INTUITION:
  The carry trade earns the interest differential and implicitly
  bets exchange rates will not move to offset it (the random-walk
  view). The paper's bet is the opposite of the random walk but
  much weaker than a value bet: exchange rates DO converge to
  their PPP equilibrium, but at a snail's pace — half the gap
  closes in 3 to 10 years. At a one-month horizon that
  convergence is worth only delta * misalignment (about 2% of
  the gap per month for HL3, 0.6% for HL10), so the HL signal is
  carry plus a small value tilt. The tilt is what "boosts" carry:
  it leans long the currencies where the additive sum
  xHL = delta*mis + carry is highest — high-yielding and/or
  undervalued, the sum deciding, not a both-conditions filter —
  and leans short where that sum is lowest, exactly the
  positions where carry's crash risk concentrates. Note: the
  "small delta tilt" story is exact in return space and in the
  linear weighting, where signal magnitude carries through to
  weights; rank and MinMax weightings discard signal magnitude,
  so there the tilt acts only through ordering / basket
  membership. The pure EqER portfolio (misalignment alone)
  cannot beat carry because one month of snail-pace convergence
  is worth less than one month of certain forward premium.

WHEN IT WORKS:
  In long samples where PPP mean reversion actually operates and
  differentials persist without violent unwinds. The paper's
  HL10 PPP is the most time-stable specification (Sharpe 0.47
  full sample, 0.46 in 2010-2020) — the slow half-life makes it
  behave mostly like carry with a value-flavoured tilt, so it
  inherits carry's good decades and softens its bad ones.

WHEN IT DOESN'T:
  In FX crises the HL portfolios crash like carry (skew about
  -1.2, MaxDD ~15-17% in the paper): the value tilt is far too
  small at a one-month horizon to offset a carry unwind. In the
  post-2010 low-rate world the edge over carry mostly vanishes
  for HL3 (Sharpe 0.10 in 2010-2020); only HL10 PPP held up.
  If PPP itself drifts (persistent Balassa-Samuelson trends the
  recursive mean cannot see), the misalignment signal is
  systematically wrong — that is what the BEER model is for, and
  it is NOT built here.

PAPER-UNIQUE ITEMS:
  - PPP equilibrium = recursive expanding mean of the real
    exchange rate, 20-year initial window (1975-1994 in the
    paper; 1971-1990 here), NOT the full-sample mean.
  - BEER spec [eq. 2]: q^BEER = mu_i + a1*gdp + a2*nfa + a3*tot
    (relative per-capita GDP, NFA/GDP, terms of trade), panel
    FMOLS — NOT implemented (see D1).
  - Half-life calibration, not estimation: delta from HL = 3 or
    10 years; carry is the delta = 0 limit case.
  - Rank weights [eq. 8] as baseline; linear [eq. 9] and MinMax
    (3 baskets) as Table 6 robustness checks.
  - Headlines: HL10 Sharpe 0.47 (PPP and BEER alike) vs carry
    0.41; EqER alone 0.24 (PPP) / 0.42 (BEER); 2010-2020 HL10
    PPP Sharpe 0.46 vs carry 0.27.

DRAWDOWN ANATOMY (this build — observed, main() output 2026-10-28):
  - 2007-05 -> 2008-12, the dominant episode for every mode
    (carry rank -29.74%, HL10 rank -30.43%, HL3 rank -22.92%
    peak-to-trough; quarterly-sampled MaxDD is barely shallower,
    -28.78% for carry, so this is NOT a sampling artefact).
    Mechanism: a slow 2007-08 grind (carry equity 3.56 -> 3.40 by
    Jun 2008 as the Aug-2007 quant-crisis unwinds began) then the
    GFC crash leg — worst month Sep 2008 (-10.9% carry,
    -11.7% HL10), worst quarter Q3 2008 (-18.9% carry vs the
    paper's worst quarter -16.74%). The HL value tilt did not
    cushion the crash: at a one-month horizon delta*mis is ~2%
    of the gap, far too small to offset a carry unwind. Recovery:
    trough Dec 2008; the paper's portfolio recovered on a
    similar timescale. Lesson: the paper's MaxDDs (-16.9% carry,
    -15.7% HL10) are roughly HALF ours. Plausible contributors,
    all labeled deviations: (i) monthly vs quarterly rebalancing
    through 2007-08; (ii) the 3M-interbank forward proxy (D3) —
    3M LIBOR spiked during the LIBOR-OIS blowout of late 2008
    while true forwards did not, distorting both signals and
    the rate factor in the crash months; (iii) different window
    (paper starts 1995, ours 1982/1990). The tail gap is real
    and disclosed; means and Sharpes replicate, the tail does
    not. Do not quote the paper's -15% MaxDD for this build.
  - 1992-06 -> 1995-02, HL3's worst (-22.92% peak-to-trough):
    the ERM crisis (GBP/SEK devaluations) plus the 1994 bond
    rout — a grinding bear for the value-flavoured HL3 while
    carry was comparatively steady. Worst month Feb 1995
    (-7.9% HL3). Lesson: HL3's faster mean-reversion loading
    makes it the most ERM-sensitive of the HL modes; HL10's
    slower loading rode through 1992-95 better.
  - 1998-07 -> 1998-11 (LTCM/Russian default): worst month
    Sep 1998 (-7.5% carry, -6.3% HL10); a sharp V (recovered
    within ~2 quarters). Lesson: the 1998 unwind was fast and
    shallow relative to 2008 — the paper's skew story (-1.2)
    is driven by 2008, not by 1998.
  - Post-2010 the drawdowns are shallower (2010-2020 MaxDDs
    -13% to -18% across modes) but so are the returns — the
    edge compresses rather than crashes.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (14 rows, one per mode,
    status labeled reconstruction; rows drafted in the promotion
    report for insertion — this file does not edit the map itself).
  - Strategy-specific: run `python3 strategy_eqercarry.py`
    (per-mode mean / CAGR / Sharpe / skew / MaxDD, full sample and
    the 2010-2020 subsample).
  - Spec: docs/specs/eqercarry.md.
  - Literature: docs/literature/rubaszek_eqer_carry_2025/
    (ECB WP 2731 PDF + source.md).
  - Data: data/countrymom_fx.csv (monthly spot month-end +
    3M rates, 1971-2026) + data/countrymom_macro.csv (OECD MEI
    CPI, foreign G-10) + data/eqercarry_us_cpi.csv (FRED
    CPIAUCSL, built by data/pull_eqercarry_us_cpi.py). Cache
    registration: data/ensure_cache.py lines 181-185 register all
    three CSVs; the strategy itself never calls ensure_cache()
    and loads the CSVs directly (US CPI cache built 2026-10-28).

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
_ROOT = os.path.dirname(os.path.dirname(_HERE)) if os.path.basename(_HERE) == "sandbox" else _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

G10 = ["AUD", "CAD", "CHF", "EUR", "GBP", "JPY", "NZD", "NOK", "SEK", "USD"]
FOREIGN = [c for c in G10 if c != "USD"]

# Underlying FRED spot series (USD per foreign after inversion where
# noted) — documents the data source per currency; the strategy reads
# the repo caches, not FRED directly.
SPOT_FRED = {
    "AUD": "DEXUSAL",
    "CAD": "DEXCAUS",
    "CHF": "DEXSZUS",
    "EUR": "DEXUSEU",
    "GBP": "DEXUSUK",
    "JPY": "DEXJPUS",
    "NZD": "DEXUSNZ",
    "NOK": "DEXNOUS",
    "SEK": "DEXSDUS",
    "USD": None,
}
CPI_COL = {
    "AUD": "AUD_CPI",
    "CAD": "CAD_CPI",
    "CHF": "CHF_CPI",
    "EUR": "EUR_CPI",
    "GBP": "GBP_CPI",
    "JPY": "JPY_CPI",
    "NZD": "NZD_CPI",
    "NOK": "NOK_CPI",
    "SEK": "SEK_CPI",
}

MIN_PPP_OBS = 240  # 20-year initial window for the recursive PPP mean
MIN_CCYS = 9  # trade a month only if >= 9 currencies have a signal;
# this count INCLUDES the USD numeraire leg, so effectively 8 foreign + USD
VALUE_LAG = 60  # 5-year value lookback, monthly (paper: 20 quarters)


def _delta(half_life_years):
    """Monthly mean-reversion speed for a half-life in years:
    delta = 1 - 2^(-1/(12*HL)). HL3 -> 0.01907, HL10 -> 0.00576."""
    return 1.0 - 2.0 ** (-1.0 / (12.0 * half_life_years))


MODE_REGISTRY = {
    "eqer_ppp_rank": {
        "label": "EqER PPP, rank weights (paper eq. 5+8)",
        "signal": "eqer",
        "weighting": "rank",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "eqer_ppp_lin": {
        "label": "EqER PPP, linear weights",
        "signal": "eqer",
        "weighting": "linear",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "eqer_ppp_minmax": {
        "label": "EqER PPP, MinMax weights",
        "signal": "eqer",
        "weighting": "minmax",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "hl3_ppp_rank": {
        "label": "HL3 PPP, rank weights (paper headline)",
        "signal": "hl",
        "weighting": "rank",
        "half_life": 3,
        "tickers": dict(SPOT_FRED),
    },
    "hl3_ppp_lin": {
        "label": "HL3 PPP, linear weights",
        "signal": "hl",
        "weighting": "linear",
        "half_life": 3,
        "tickers": dict(SPOT_FRED),
    },
    "hl3_ppp_minmax": {
        "label": "HL3 PPP, MinMax weights",
        "signal": "hl",
        "weighting": "minmax",
        "half_life": 3,
        "tickers": dict(SPOT_FRED),
    },
    "hl10_ppp_rank": {
        "label": "HL10 PPP, rank weights (paper headline)",
        "signal": "hl",
        "weighting": "rank",
        "half_life": 10,
        "tickers": dict(SPOT_FRED),
    },
    "hl10_ppp_lin": {
        "label": "HL10 PPP, linear weights",
        "signal": "hl",
        "weighting": "linear",
        "half_life": 10,
        "tickers": dict(SPOT_FRED),
    },
    "hl10_ppp_minmax": {
        "label": "HL10 PPP, MinMax weights",
        "signal": "hl",
        "weighting": "minmax",
        "half_life": 10,
        "tickers": dict(SPOT_FRED),
    },
    "carry_rank": {
        "label": "Carry benchmark, rank weights (paper C)",
        "signal": "carry",
        "weighting": "rank",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "carry_lin": {
        "label": "Carry benchmark, linear weights",
        "signal": "carry",
        "weighting": "linear",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "carry_minmax": {
        "label": "Carry benchmark, MinMax weights",
        "signal": "carry",
        "weighting": "minmax",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "value_rank": {
        "label": "Value benchmark, rank weights (paper V)",
        "signal": "value",
        "weighting": "rank",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
    "momentum_rank": {
        "label": "Momentum benchmark, rank weights (paper M)",
        "signal": "momentum",
        "weighting": "rank",
        "half_life": None,
        "tickers": dict(SPOT_FRED),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "EqercarryAlgo": [
        "eqer_ppp_rank",
        "eqer_ppp_lin",
        "eqer_ppp_minmax",
        "hl3_ppp_rank",
        "hl3_ppp_lin",
        "hl3_ppp_minmax",
        "hl10_ppp_rank",
        "hl10_ppp_lin",
        "hl10_ppp_minmax",
        "carry_rank",
        "carry_lin",
        "carry_minmax",
        "value_rank",
        "momentum_rank",
    ],
}

_CACHE = {}


def _load():
    """Monthly panel indexed by month-end formation date:
    spot S (USD per foreign), 3M rates r (fraction p.a.), log real
    exchange rate q, recursive PPP equilibrium qPPP, misalignment
    mis = qPPP - q, and next-month currency excess returns R_i.
    Raises loudly if a required cache file is missing."""
    if "panel" in _CACHE:
        return _CACHE["panel"]
    fx_path = os.path.join(_ROOT, "data", "countrymom_fx.csv")
    macro_path = os.path.join(_ROOT, "data", "countrymom_macro.csv")
    uscpi_path = os.path.join(_ROOT, "data", "eqercarry_us_cpi.csv")
    for p in (fx_path, macro_path, uscpi_path):
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            raise FileNotFoundError(
                f"[eqercarry] required cache missing/empty: {p}. "
                f"For {os.path.basename(uscpi_path)} run "
                f"python3 data/pull_eqercarry_us_cpi.py; for the other "
                f"two run python3 data/pull_countrymom_macro.py --force."
            )
    fx = pd.read_csv(fx_path, parse_dates=["Date"]).set_index("Date").sort_index()
    macro = pd.read_csv(macro_path, parse_dates=["Date"]).set_index("Date").sort_index()
    uscpi = pd.read_csv(uscpi_path, parse_dates=["observation_date"])
    uscpi = uscpi.set_index("observation_date").sort_index()["CPI_US"]
    # Caches are dated the 1st of the month; values are that month's
    # (month-end for spot) observation — shift to month-end.
    fx.index = (fx.index + pd.offsets.MonthEnd(0)).normalize()
    macro.index = (macro.index + pd.offsets.MonthEnd(0)).normalize()
    uscpi.index = (uscpi.index + pd.offsets.MonthEnd(0)).normalize()

    spot = pd.DataFrame(index=fx.index, columns=G10, dtype=float)
    for c in FOREIGN:
        spot[c] = fx[f"SPOT_{c}"]
    spot["USD"] = 1.0
    rates = pd.DataFrame(index=fx.index, columns=G10, dtype=float)
    for c in FOREIGN:
        rates[c] = fx[f"RATE_{c}"] / 100.0
    rates["USD"] = fx["RATE_USA"] / 100.0
    rates = rates.ffill(limit=1)  # panel-wide: fills single-month gaps
    # anywhere in the panel (US Apr 2020 gap plus JPY Jun 1985 and Jun 1986 gaps)

    # CPI panel. EUR: HICP from 1996-12, backcast before that by
    # chaining German CPI growth onto the HICP level (D4).
    cpi = pd.DataFrame(index=macro.index, columns=FOREIGN, dtype=float)
    for c in FOREIGN:
        if c == "EUR":
            continue
        cpi[c] = macro[CPI_COL[c]]
    eur = macro["EUR_CPI"].copy()
    deu = macro["DEU_CPI"]
    first_eur = eur.first_valid_index()
    back = eur.loc[first_eur]
    # walk backwards from the first HICP value using DEU growth rates
    idx = deu.index[deu.index < first_eur]
    vals = {}
    cur = back
    for t in reversed(idx):
        t1 = deu.index[deu.index.get_loc(t) + 1]
        cur = cur / (deu.loc[t1] / deu.loc[t])
        vals[t] = cur
    for t, v in vals.items():
        eur.loc[t] = v
    cpi["EUR"] = eur
    # NOTE: no forward-fill on CPI — the cache's quarterly-repeated
    # legs already carry values across their three months, and any
    # ffill here would extend stale CPI past its last valid month
    # (Dec 2023; JPY Jun 2021) and fabricate signals.

    idx = spot.index.intersection(cpi.index).intersection(uscpi.index)
    spot, rates, cpi = spot.loc[idx], rates.loc[idx], cpi.loc[idx]
    uscpi = uscpi.loc[idx]

    # Log real exchange rate q = log(S) + log(P_f) - log(P_US); USD q = 0.
    q = pd.DataFrame(index=idx, columns=G10, dtype=float)
    for c in FOREIGN:
        q[c] = np.log(spot[c]) + np.log(cpi[c]) - np.log(uscpi)
    q["USD"] = 0.0
    # Recursive PPP equilibrium: expanding mean, 20-year initial window.
    qppp = q.expanding(min_periods=MIN_PPP_OBS).mean()
    mis = qppp - q

    # Next-month excess returns R_i (paper eq. 3, CIP proxy), computed
    # PER CURRENCY: a currency with a missing input that month gets
    # NaN, the rest of the cross-section still trades (an early
    # whole-row skip fabricated USD-only 0.0% returns for months
    # with any missing rate — e.g. all of 1990-1999 for CHF).
    ret = pd.DataFrame(index=idx, columns=G10, dtype=float)
    for i, t in enumerate(idx[:-1]):
        t1 = idx[i + 1]
        r = rates.loc[t]
        x0, x1 = spot.loc[t], spot.loc[t1]
        for c in FOREIGN:
            if pd.isna(r[c]) or pd.isna(r["USD"]) or pd.isna(x0[c]) or pd.isna(x1[c]):
                continue
            ret.loc[t, c] = (x1[c] / x0[c]) * (1 + r[c] / 12.0) / (1 + r["USD"] / 12.0) - 1
    ret["USD"] = 0.0
    _CACHE["panel"] = (spot, rates, q, qppp, mis, ret)
    return _CACHE["panel"]


def _signals(cfg):
    """Signal matrix x_it for one mode (formation month-end rows)."""
    spot, rates, q, qppp, mis, ret = _load()
    sig = cfg["signal"]
    if sig == "eqer":
        return mis
    if sig == "carry":
        return (rates.sub(rates["USD"], axis=0)) / 12.0
    if sig == "hl":
        d = _delta(cfg["half_life"])
        carry = (rates.sub(rates["USD"], axis=0)) / 12.0
        return d * mis + carry
    if sig == "value":
        return -(q.shift(1) - q.shift(VALUE_LAG + 1))
    if sig == "momentum":
        return np.log(spot).diff()
    raise ValueError(f"Unknown eqercarry signal: {sig}")


def _weights(x_row, weighting):
    """Zero-sum weights from one month's signal row. Long side sums
    to +1, short side to -1 (paper sec. 3). Returns None if fewer
    than MIN_CCYS currencies have a signal."""
    s = x_row.dropna()
    if len(s) < MIN_CCYS:
        return None
    if weighting == "rank":
        r = s.rank(method="average")
        dev = r - r.mean()
        c = 1.0 / dev[dev > 0].sum()
        return dev * c
    if weighting == "linear":
        dev = s - s.mean()
        c = 1.0 / dev[dev > 0].sum()
        return dev * c
    if weighting == "minmax":
        srt = s.sort_values(ascending=False)
        k = 3
        w = pd.Series(0.0, index=s.index)
        w[srt.index[:k]] = 1.0 / k
        w[srt.index[-k:]] = -1.0 / k
        return w
    raise ValueError(f"Unknown eqercarry weighting: {weighting}")


def compute_mode_returns(mode):
    cfg = MODE_REGISTRY[mode]
    sig = _signals(cfg)
    _, _, _, _, _, ret = _load()
    out, idx = [], []
    for t in sig.index:
        if t not in ret.index:
            continue
        w = _weights(sig.loc[t], cfg["weighting"])
        if w is None:
            continue
        r = ret.loc[t]
        valid = r.notna() & (w != 0)
        # Require (nearly) all intended trades to have a return:
        # months where only the USD leg has a return (missing
        # rates/CPI) are skipped, not booked as spurious 0.0% months.
        # MinMax intends 6 trades, rank/linear intend 8-10.
        if valid.sum() < (w != 0).sum() - 1:
            continue
        out.append(float((w[valid] * r[valid]).sum()))
        idx.append(t)
    return pd.Series(out, index=pd.DatetimeIndex(idx))


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "mean_mo": np.nan,
            "sharpe": np.nan,
            "skew": np.nan,
            "cagr": np.nan,
            "maxdd": np.nan,
            "mean_ann": np.nan,
            "sd_ann": np.nan,
        }
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    vol = s["Vol"]
    sharpe = s["Sharpe"]
    maxdd = s["MaxDD"]
    return {
        "n": int(len(r)),
        "mean_mo": r.mean(),
        "mean_ann": r.mean() * 12,
        "sd_ann": vol,
        "sharpe": sharpe,
        "skew": r.skew(),
        "cagr": cagr,
        "maxdd": maxdd,
    }


class EqercarryAlgo(Algo):
    """Algo-subclass wrapper."""

    SELF_LOADING = True

    def __init__(self, mode="hl10_ppp_rank", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown eqercarry mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return EqercarryAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("EqercarryResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Oct 30, 2026 fix): run_all_strategies.py
        # recomputes returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (seen in the Oct 30 full run: all
        # 14 eqercarry modes skipped with AttributeError). These modes
        # have no weights panel in the runner's sense (FX/carry returns
        # from FRED data), so B/X carry the mode's own return series on
        # a single synthetic sleeve: runner returns then equal rets
        # (its day-0 row drops via shift, as for every strategy).
        # SYNTH is a representation, not a holding: turnover/tax stats
        # derived from constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        return out


def run_mode(mode):
    return EqercarryAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("EQER CARRY — Rubaszek, Beckmann, Ca' Zorzi & Kwas (2025),")
    print("Open Economies Review 36(4) / ECB WP 2731 (PPP variant only;")
    print("BEER NOT BUILT — see docstring D1). Monthly month-end signals.")
    print("Paper (1995Q1-2021Q1, quarterly, rank wts): C 3.38%/0.41;")
    print("  EqER PPP 1.61%/0.24; HL3 PPP 3.00%/0.39; HL10 PPP 4.03%/0.47.")
    print("=" * 76)
    _, _, _, _, mis, _ = _load()
    # Foreign currencies only: USD misalignment is identically 0,
    # so an all-currency dropna would claim readiness from 1971.
    first_form = mis[FOREIGN].dropna(how="all").index.min()
    print(
        f"PPP recursive mean (20y window) ready from {first_form.date()}; "
        f"EqER/HL sample ends at last CPI month (Dec 2023)."
    )
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        sub = res.returns.loc["2010-01-01":"2020-12-31"]
        st10 = _stats(sub)
        # COMMON window: first full-10 formation month (Jul 1999, CHF
        # rates start) through the paper's end (Dec 2020) — the
        # headline ours-vs-published comparison; FULL rows use
        # different samples per mode and are NOT comparable.
        com = res.returns.loc["1999-07-01":"2020-12-31"]
        stc = _stats(com)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  {res.returns.index.min().date()} -> {res.returns.index.max().date()}  N={st['n']:4d}")
        print(
            f"  FULL  mean {st['mean_ann'] * 100:+6.2f}%/yr  SD {st['sd_ann'] * 100:5.2f}%  "
            f"CAGR {st['cagr'] * 100:6.2f}%  Sharpe {st['sharpe']:5.3f}  "
            f"skew {st['skew']:+5.2f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
        print(
            f"  COMMON 99-20  mean {stc['mean_ann'] * 100:+6.2f}%/yr  "
            f"SD {stc['sd_ann'] * 100:5.2f}%  CAGR {stc['cagr'] * 100:6.2f}%  "
            f"Sharpe {stc['sharpe']:5.3f}  skew {stc['skew']:+5.2f}  "
            f"MaxDD {stc['maxdd'] * 100:6.2f}%  N={stc['n']}"
        )
        print(
            f"  10-20 mean {st10['mean_ann'] * 100:+6.2f}%/yr  SD {st10['sd_ann'] * 100:5.2f}%  "
            f"CAGR {st10['cagr'] * 100:6.2f}%  Sharpe {st10['sharpe']:5.3f}  "
            f"skew {st10['skew']:+5.2f}  MaxDD {st10['maxdd'] * 100:6.2f}%  N={st10['n']}"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
