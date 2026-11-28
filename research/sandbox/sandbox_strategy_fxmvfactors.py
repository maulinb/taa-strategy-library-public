#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Minyou Fan, Fearghal Kearney, Youwei Li & Jiadong Liu,
    "Rethinking Currency Factors: The Case for Mean-Variance
    Optimisation", Journal of International Money and Finance 167
    (2026), 103636. SSRN 5240833 (posted 7 May 2025, rev. 10 Jul 2026).
  - Full text: OPEN via the University of Hull repository
    (hull-repository.worktribe.com, OutputFile/5720039). The PDF itself
    returned HTTP 403 to programmatic fetch on 2026-10-22, so the spec
    below was extracted VERBATIM from the search-indexed full text
    (every equation/parameter quoted was read from the indexed text;
    see docs/literature/fan_kearney_currency_mv_2026/source.md).
    Replication status: LABELED RECONSTRUCTION (subset, see below).
  - Paper spec (verbatim from the full text):
    * Universe/sample: the Menkhoff et al. (2012a,b) dataset, 48
      currencies, spot + 1-month forwards (BBI/WMR via Datastream),
      November 1983 -> December 2024.
    * Currency excess return (their Eq. 2):
        rx^k_t = (i^k_{t-1} - i_{t-1}) - D s^k_t  ~=  f^k_{t-1} - s^k_t
      i.e. interest differential minus spot depreciation ~= forward
      discount minus realised spot move.
    * Transaction costs (their Eq. 3): one-way cost = ONE-THIRD of the
      1-month forward bid-ask spread (Neely & Weller 2013). Headline
      Table 1 / Figure 1 numbers are NET of these costs.
    * Factors (their Sec. 2.2):
        carry    = forward discount f - s (Lustig et al. 2011;
                   Menkhoff et al. 2012a). Long high, short low.
        momentum = cumulative excess return over a THREE-MONTH
                   formation period (Menkhoff et al. 2012b). Long past
                   winners, short past losers.
        value    = 5-year real depreciation (Asness et al. 2013;
                   Menkhoff et al. 2017). RER_t = spot_t x P_t / P_f,t
                   (their Eq. 4, P = domestic/US price level, P_f =
                   foreign); value V_t = log RER_t - log RER_{t-60}
                   (their Eq. 5), with spot_{t-60} taken as the AVERAGE
                   of spot rates between 4.5 and 5.5 years ago (noise
                   smoothing) and CPI indices as the price levels. Long
                   the currencies whose RER has FALLEN most over 5y
                   ('cheap' / high-value), short the most appreciated.
    * Naive factors: sort currencies on the characteristic and form
      high-minus-low portfolios using a 50/50 SPLIT (median split --
      50% of the universe in EACH leg), equal weight within leg.
    * MV layer (their Sec. 2.3): the SAME currencies stay in the long
      and short legs as in the naive factor; each leg is optimised
      SEPARATELY. Leg weights sum to +1 (long) / -1 (short); within a
      leg each currency weight is constrained to [0, 0.5]. Objective
      (their Eq. 7):  max_w  w' mu_t - (gamma/2) w' Sigma_t w.
      The paper notes gamma is "less consequential" because the
      portfolio is normalised so weights sum to 1. Our solver reading
      of Eq. 7 (bounded QP; gamma = 5, our calibration) is deviation
      D7 below -- the normalise-the-unconstrained-maximiser reading
      degenerates on roughly half of our subset's leg-months.
    * Bayes-Stein inputs (Jorion 1986, following DeMiguel et al.
      2009b and Platanakis et al. 2021; their Eqs. 8-10):
        Sigma_t = [ sum_{s=t-M}^{t-1} (R_s - mu_hat)(R_s - mu_hat)' ]
                  / (M - N - 2)                                   (8)
        mu_t    = (1 - phi_t) mu_hat_t + phi_t * mu_min_t * 1      (9)
        phi_t   = (N + 2) / [ (N + 2) + M (mu_hat - mu_min)'
                              Sigma_t^{-1} (mu_hat - mu_min) ]    (10)
      where mu_min is the mean return of the sample global-minimum-
      variance portfolio. Following Maurer et al. (2022), mu and Sigma
      are estimated at each month-end from DAILY excess returns over
      the preceding 252 trading days (M = 252); weights are computed
      for the following month.
    * Published numbers (Table 1 / Figure 1, net of costs, Nov 1983 ->
      Dec 2024; Sharpe pairs cross-checked against the QuantSeeker
      weekly recap of the paper):
        carry:    naive Sharpe 0.69 -> MV Sharpe 0.76;
                  cumulative $1 -> over $7.50 (MV) vs below $2.50
                  (naive) by end-2024.
        value:    naive Sharpe 0.19 -> MV Sharpe 0.50;
                  cumulative $1 -> over $3.50 (MV) vs ~flat / marginal
                  positive (naive).
        momentum: cumulative MV ends "significantly" above naive
                  (exact terminal values / Sharpe pair not extractable
                  from the indexed text -- NOT invented here).
      Figure 1 text: MV and naive track closely before 2000; the MV
      divergence is a POST-2000 phenomenon (carry especially post-2003).
      Robustness (their Table 11, 19 liquid currencies, NAIVE only):
      carry 3.539% avg / Sharpe 0.648; value 1.292% / 0.239; momentum
      0.711% (insignificant) -- the paper's own subset shrinks the
      naive premia, which is the right prior for our 10-currency run.
  - Our deviations (LABELED RECONSTRUCTION, all loud):
    D1 SUBSET: 10 G10 currencies (AUD, CAD, CHF, DKK, EUR, GBP, JPY,
       NOK, NZD, SEK vs USD) instead of 48. Median split = 5 long /
       5 short per factor. The paper's mechanism claim (diversification
       + cross-sectional predictability) is breadth-hungry, so our
       levels are expected BELOW the paper's; the testable claim on
       this subset is the ORDERING (MV >= naive per factor).
    D2 FORWARDS -> CIP PROXY: no forward/bid-ask history is freely
       available. Forward discount f - s is proxied by the FRED
       3-month interbank rate differential (foreign - US, monthly
       average), exactly as in root strategy_fxcondmom.py. Carry
       accrual = fd/12 per month. CIP deviations (post-GFC basis)
       add noise to the carry signal and to rx.
    D3 SPOT: FRED DEX daily series (USD per foreign unit), not
       Datastream BBI/WMR.
    D4 COSTS: GROSS of transaction costs (no bid/ask history). The
       paper is NET; MV turnover exceeds naive turnover, so the gross
       comparison FLATTERS MV relative to the paper's net one. This
       is stated wherever the ordering result is reported.
    D5 WINDOW: holding months start 2002-06 (carry/momentum/value
       naive; bound by JPY 3m rates starting Apr 2002), MV from
       2003-04 (252 daily obs). Value runs on 9 currencies at first
       (EUR's averaged-spot window fills ~2005) and loses JPY after
       Jun 2021 (its OECD MEI CPI series ends). Headline validation
       is truncated at Dec 2024 to match the paper's end date. The
       paper's pre-2000 segment (where MV ~= naive) is absent; our
       window is almost entirely the paper's post-2000 divergence
       regime -- which makes the ordering failure below MORE damning,
       not less: this is the window where the paper's MV pulls away.
    D6 VALUE CPI: OECD MEI all-items CPI via FRED (no key), monthly;
       EUR = Eurostat HICP (the EA19 MEI id is dead on FRED); AUD/NZD
       publish only quarterly CPIs, forward-filled to monthly (a 5y
       log difference is insensitive to this). CPI month t is used at
       month-end t (publication lag not modelled -- CPI enters only
       through 5-year log differences, where a 1-month lag is
       second-order). Spot averaging over 4.5-5.5y ago follows the
       paper (monthly closes t-66..t-54).
    D7 MV SOLVER READING: the paper's prose ("gamma less consequential
       ... normalised to sum to 1") describes the unconstrained
       maximiser Sigma^{-1} mu up to scale, but that reading degenerates
       whenever a leg's GMV mean is negative (on our subset: roughly
       half of leg-months, because phi ~ 0.74 makes mu_BS inherit the
       sign of mu_min) -- the normalised direction flips and no
       admissible [0, 0.5] book exists. We therefore solve Eq. 7
       LITERALLY as a bounded QP (sum w = 1, 0 <= w <= 0.5, scipy
       SLSQP) on monthly-scaled moments with gamma = 5 (OUR
       calibration; the paper prints no value). This nests the right
       limiting case: phi -> 1 (no cross-sectional information) yields
       exactly the leg's bounded GMV portfolio. run_validation()
       reports the ordering under gamma in {1, 5, 25}. Equal weight is
       used only on numerical QP failure (counted, printed).
  - Validation: run_validation() tests the paper's central claim on
    the IDENTICAL subset/window for both constructions: per factor,
    MV vs naive CAGR / Sharpe / MaxDD, trunc Dec 2024. PASS criterion
    = the ordering (MV Sharpe >= naive Sharpe), not the paper's
    levels (impossible on 10 currencies gross-vs-net). See WHERE TO
    FIND RESULTS for measured numbers.

ALGORITHM INTUITION:
  The three currency premia are real but the naive median-split book
  wastes them: equal weights ignore that currencies in the same leg
  differ hugely in volatility and correlation, and that a leg's
  realised mean is estimated with enormous noise. Bayes-Stein MV
  keeps the signal's cross-sectional SELECTION (same legs) but fixes
  the WEIGHTING: shrink each leg's mean vector toward the leg's
  minimum-variance-portfolio mean (the Jorion prior: 'all assets earn
  the GMV return'), estimate covariance on a year of daily data with
  the (M-N-2) degrees-of-freedom correction, and let the optimiser
  concentrate weight where shrunk return per unit of covariance is
  highest, capped at 50% per currency. The bet: portfolio
  CONSTRUCTION, not forecasting, is where the naive factors leak
  return -- the paper's asset-pricing tests say the MV factors then
  subsume the naive factors' alphas.

WHEN IT WORKS:
  Post-2000 in the paper: a broad, liquid cross-section with stable
  rate differentials, where daily covariance is informative and the
  carry/value cross-section is dispersed. Carry in trending,
  low-funding-stress regimes (2003-2007 in the paper's Fig. 1, where
  MV carry compounds smoothly).

WHEN IT DOESN'T:
  Funding crises: carry legs are short volatility -- 2008-style
  unwinds hit MV and naive alike (the optimiser cannot diversify a
  common dollar/funding factor inside a 5-name leg, and on OUR subset
  the legs are only 5 names to begin with). Estimation windows that
  straddle a regime break (252d of pre-crisis calm into a crisis
  month) make Sigma stale exactly when it matters. Value on any
  subset is hostage to the dollar cycle: a decade of USD strength
  (2011-2021) keeps the 'cheap' leg cheap. On a 10-currency subset
  the whole MV edge can vanish -- breadth is an input to the paper's
  result, not a detail.

PAPER-UNIQUE ITEMS:
  - The optimiser is applied WITHIN factor legs (selection unchanged)
    -- this is a pure construction A/B test, unlike library MV files
    (CAA etc.) that optimise across asset classes.
  - Median (50/50) split legs, not quintiles: each leg holds HALF the
    universe, deliberately maximising estimation-error exposure so
    the Bayes-Stein correction has something to bite on.
  - Bayes-Stein mean shrinkage toward the GMV-portfolio mean with
    the closed-form Jorion phi (Eq. 10) -- no tuned shrinkage
    intensity anywhere; phi is estimated monthly per leg.
  - Estimation on 252 DAILY returns for a MONTHLY rebalance (Maurer
    et al. 2022 convention adopted by the paper).
  - Value = 5y log real depreciation with the Asness et al. smoothed
    (4.5-5.5y averaged) base spot rate.

DRAWDOWN ANATOMY (all OBSERVED in our subset run, 2026-10-22;
common window 2003-04 -> 2024-12 unless noted):
  - Carry, GFC unwind: naive -18.63% (peak Jun 2007 -> trough Jan
    2009; Jan 2008-Mar 2009 cumulative -11.68%; worst month Oct 2008
    -5.97%), recovered Jul 2012. MV carry was WORSE through the same
    episode (-14.55% over Jan 2008-Mar 2009) and its drawdown never
    healed: -31.76% peak Jun 2007 -> trough Oct 2020, still below the
    2007 peak at Dec 2024. Worst MV month: Aug 2007 -7.76% (the
    quant-quake carry unwind) -- the 252d pre-crisis covariance made
    the optimiser CONCENTRATE into the crash. Mechanism: on 5-name
    legs the [0, 0.5] cap binds and MV is a concentration device,
    not a diversification device. Lesson: the paper's diversification
    channel needs its 24-name legs.
  - Momentum, the G10 lost decade: naive momentum's -48.88% is a
    GRIND, not a crash -- peak Apr 2010 -> trough Dec 2024 (the final
    month), worst single month only -3.88% (Jan 2011). 3-month
    formation G10 momentum simply has no premium post-2010 on this
    subset. MV momentum cushions it (-37.61%, trough Dec 2020) by
    tilting within the legs, but cannot manufacture a premium that
    is not there.
  - Value, euro crisis: naive -11.79% (Dec 2009 -> Jul 2012),
    recovered Jan 2014 -- the shallowest drawdown of the six modes.
    MV value DOUBLED it: -23.64% (Oct 2008 -> Jul 2012), recovering
    only in Oct 2022; worst month Dec 2008 -7.61% vs naive -5.47%.
    Same concentration mechanism as carry.
  - Structural: every MV mode has HIGHER volatility than its naive
    twin on this subset (carry 7.27 vs 5.64; mom 7.71 vs 5.34; value
    6.92 vs 5.09) -- the exact opposite of the paper's 48-currency
    result, and the proximate cause of the ordering failure.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_fxmvfactors.py
  - Data: data/fx_g10_spot_daily.csv + data/fx_g10_rates3m.csv (repo
    caches, ensure_cache-registered, builders data/pull_fx_g10.py);
    CPI cached at research/sandbox/data/fxmv_cpi_monthly.csv
    (FRED OECD MEI / Eurostat HICP via fredgraph, no key; downloaded
    once -- FRED throttles bursts, the loader retries with backoff).
  - Paper numbers: see SOURCE (Table 1 Sharpe pairs + Fig. 1 terminal
    wealth; Table 11 subset-naive context).
  - Our run (2026-10-22; COMMON window 2003-04 -> 2024-12 for both
    constructions per factor; GROSS of costs; gamma = 5):
      factor   naive (CAGR/vol/Sharpe/MaxDD/$1)   MV (same order)
      carry    +1.07% / 5.64% / +0.22 / -18.63% / $1.26
               +0.31% / 7.27% / +0.08 / -31.76% / $1.07   ORDERING FAIL
      mom      -2.60% / 5.34% / -0.47 / -48.88% / $0.57
               -1.20% / 7.71% / -0.12 / -37.61% / $0.77   ORDERING PASS
      value    +1.50% / 5.09% / +0.32 / -11.79% / $1.38
               +1.10% / 6.92% / +0.19 / -23.64% / $1.27   ORDERING FAIL
    MV diagnostics: mean phi 0.74-0.76 (heavy Jorion shrinkage, as
    expected on daily data); EW fallbacks 0 (QP always solved);
    mean 1-way turnover: MV carry 0.70 / mom 1.63 / value 0.97 vs
    naive carry 0.07 / mom 1.20 (naive legs change only when the
    median split changes membership) -- net of the paper's bid-ask
    costs the MV gap would WIDEN, so the gross comparison already
    flatters MV.
    Gamma sensitivity (MV Sharpe at gamma = 1 / 5 / 25): carry
    +0.04 / +0.08 / +0.10 (fails at every gamma); mom -0.15 / -0.12 /
    -0.11 (passes at every gamma); value +0.07 / +0.19 / +0.39
    (passes only at gamma = 25, where the QP is closest to GMV --
    i.e. value's MV 'win' at high gamma is a minimum-variance effect,
    not a mean-variance one).
    Full-window (to Jan 2026) mode stats are printed by __main__.
  - VERDICT (2026-10-22): MIXED / LABELED RECONSTRUCTION. The
    ordering claim (MV >= naive per factor) passes 1 of 3 factors at
    the headline gamma (momentum -- where both are negative and MV
    merely loses less). Levels are not comparable to Table 1 (10 vs
    48 currencies, gross vs net, CIP proxy), but the ORDERING was the
    subset-testable claim and it fails for carry and value.
    Mechanism: the paper's MV edge is a DIVERSIFICATION effect that
    needs breadth -- 24-name legs where re-weighting cuts variance.
    On 5-name G10 legs the optimiser concentrates (cap binds, vol
    RISES ~30% vs naive), and G10 premia themselves are compressed
    post-2000 (naive carry Sharpe 0.22 vs the paper's 0.69; naive
    momentum is negative). Bayes-Stein shrinkage is NOT the failure
    point (phi ~ 0.75, sane); breadth is. Do not promote; revisit
    only if a broad (30+) currency spot/rate panel ever lands.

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
import urllib.request
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (style parity with sandbox templates)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401

ensure_cache("fx_g10_spot_daily.csv")
ensure_cache("fx_g10_rates3m.csv")

DATA_DIR = os.path.join(REPO_ROOT, "data")
CPI_CACHE = os.path.join(HERE, "data", "fxmv_cpi_monthly.csv")

# ---------------------------------------------------------------------------
# Universe / paper parameters
# ---------------------------------------------------------------------------
CURR = ["AUD", "CAD", "CHF", "DKK", "EUR", "GBP", "JPY", "NOK", "NZD", "SEK"]
EST_DAYS = 252  # paper: daily estimation window (Maurer et al. 2022)
W_MAX = 0.5  # paper: within-leg weight cap
GAMMA_MV = 5.0  # OUR calibration: Eq. 7 risk aversion on
# monthly-scaled moments (paper prints no value;
# see SOURCE D7 -- validation reports sensitivity
# to gamma in {1, 5, 25})
MOM_FORM_M = 3  # paper: 3-month momentum formation
VAL_MONTHS = 60  # paper: 5-year value window

CPI_FRED = {  # OECD MEI / Eurostat CPI via FRED fredgraph (no key).
    # AUD/NZD publish quarterly CPIs (MEI Q series, forward-filled to
    # monthly in _load_cpi); EUR = Eurostat HICP (EA19 MEI id is dead).
    "AUD": "AUSCPIALLQINMEI",
    "CAD": "CANCPIALLMINMEI",
    "CHF": "CHECPIALLMINMEI",
    "DKK": "DNKCPIALLMINMEI",
    "EUR": "CP0000EZ19M086NEST",
    "GBP": "GBRCPIALLMINMEI",
    "JPY": "JPNCPIALLMINMEI",
    "NOK": "NORCPIALLMINMEI",
    "NZD": "NZLCPIALLQINMEI",
    "SEK": "SWECPIALLMINMEI",
    "USA": "USACPIALLMINMEI",
}


# ============================================================
# MODE REGISTRY -- modes are NEVER collapsed: one row per mode.
# ============================================================
def _mode(label, factor, mv):
    return {
        "label": label,
        "factor": factor,  # carry | mom | value
        "mv": mv,  # False = naive equal weight
        "tickers": {"spot": "fx_g10_spot_daily", "rates": "fx_g10_rates3m", "cpi": "fxmv_cpi_monthly", "base": "USD"},
        "citation": (
            "Fan, Kearney, Li & Liu (2026), JIMF 167, 103636: "
            + ("Bayes-Stein MV-optimised " if mv else "naive (EW, median split) ")
            + factor
            + " factor. Labeled reconstruction on "
            "10 G10 currencies, CIP forward proxy, gross of costs."
        ),
    }


FXMV_MODE_REGISTRY = {
    "naive_carry": _mode("Naive carry: median split on forward discount (CIP proxy), EW legs", "carry", False),
    "mv_carry": _mode("MV carry: same legs as naive_carry, Bayes-Stein MV weights within each leg", "carry", True),
    "naive_mom": _mode("Naive momentum: median split on 3m cumulative excess return, EW legs", "mom", False),
    "mv_mom": _mode("MV momentum: same legs as naive_mom, Bayes-Stein MV weights within each leg", "mom", True),
    "naive_value": _mode("Naive value: median split on 5y real depreciation, EW legs", "value", False),
    "mv_value": _mode("MV value: same legs as naive_value, Bayes-Stein MV weights within each leg", "value", True),
}

MODE_REGISTRY = FXMV_MODE_REGISTRY


# ============================================================
# Data panel
# ============================================================
_PANEL = None


def _load_cpi() -> pd.DataFrame:
    """Monthly CPI (PeriodIndex M columns = currency + USA), cached."""
    if os.path.exists(CPI_CACHE):
        cpi = pd.read_csv(CPI_CACHE, index_col=0)
        cpi.index = pd.PeriodIndex(cpi.index, freq="M")
        return cpi.sort_index()
    frames = {}
    for code, fred_id in CPI_FRED.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred_id}"
        raw = None
        for _attempt in range(4):  # FRED throttles bursts; back off, fail loud
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=60) as fh:  # noqa: S310
                    raw = pd.read_csv(fh)
                break
            except Exception:
                if _attempt == 3:
                    raise
                import time as _time

                _time.sleep(15 * (_attempt + 1))
        raw.columns = ["date", "value"]
        s = pd.to_numeric(raw["value"], errors="coerce")
        s.index = pd.to_datetime(raw["date"]).dt.to_period("M")
        frames[code] = s[~s.index.duplicated(keep="last")]
    cpi = pd.DataFrame(frames).sort_index()
    full = pd.period_range(cpi.index.min(), cpi.index.max(), freq="M")
    cpi = cpi.reindex(full).ffill()  # quarterly AUD/NZD -> monthly
    os.makedirs(os.path.dirname(CPI_CACHE), exist_ok=True)
    out = cpi.copy()
    out.index = out.index.astype(str)
    out.to_csv(CPI_CACHE)
    return cpi


def _get_panel() -> dict:
    """Assemble spot/rates/CPI panels and derived return series.

    Monthly timing convention (no look-ahead): a signal computed from
    month-t data selects the book held over month t+1; the excess
    return earned over holding month m is
        rx_m = D log spot_m + fd_{m-1} / 1200
    (fd = annualised % rate differential known at the end of m-1).
    Daily rx (for Bayes-Stein estimation) accrues the same month's
    fd evenly over that month's business days.
    """
    global _PANEL
    if _PANEL is not None:
        return _PANEL
    spot_d = pd.read_csv(os.path.join(DATA_DIR, "fx_g10_spot_daily.csv"), index_col=0, parse_dates=True)[CURR]
    spot_d.index = pd.to_datetime(spot_d.index).astype("datetime64[ns]")
    spot_d = spot_d.sort_index()

    rates = pd.read_csv(os.path.join(DATA_DIR, "fx_g10_rates3m.csv"), index_col=0, parse_dates=True)
    rates.index = pd.to_datetime(rates.index).to_period("M")
    rates = rates[~rates.index.duplicated(keep="last")].sort_index()
    fd_m = rates[CURR].sub(rates["USA"], axis=0)  # annualised % diff

    # Monthly spot (last daily obs of the month), PeriodIndex M.
    spot_m = spot_d.resample("ME").last()
    spot_m.index = spot_m.index.to_period("M")
    log_spot_m = np.log(spot_m)

    months = log_spot_m.index
    rx_m = log_spot_m.diff().add(fd_m.reindex(months).shift(1) / 1200.0, fill_value=np.nan)
    # Panel months: all 10 currencies have spot + a lagged fd.
    ok = rx_m.notna().all(axis=1) & fd_m.reindex(months).notna().all(axis=1)
    months = months[ok]
    rx_m = rx_m.reindex(months)
    fd_m = fd_m.reindex(months)
    log_spot_m = log_spot_m.reindex(months)

    # Daily excess returns (log spot change + even carry accrual).
    dlog = np.log(spot_d).diff()
    per = spot_d.index.to_period("M")
    bdays = pd.Series(1, index=spot_d.index).groupby(per).transform("sum")
    fd_d = fd_m.shift(1).reindex(per).reset_index(drop=True)
    fd_d.index = spot_d.index
    rx_d = dlog + (fd_d / 1200.0).div(bdays, axis=0)
    rx_d = rx_d.dropna(how="any")

    _PANEL = {
        "spot_m": spot_m.reindex(months),
        "log_spot_m": log_spot_m,
        "spot_m_full": spot_m,
        "log_spot_m_full": np.log(spot_m),
        "fd_m": fd_m,
        "rx_m": rx_m,
        "rx_d": rx_d,
        "cpi": None,
        "months": months,
    }
    return _PANEL


# ============================================================
# Signals (at month-end t; book held over t+1)
# ============================================================
def _signals(panel: dict, t: pd.Period, factor: str = None) -> dict:
    months = panel["months"]
    if t not in months:
        return {}
    i = months.get_loc(t)
    out = {}
    if factor in (None, "carry"):
        out["carry"] = panel["fd_m"].loc[t]
    if factor in (None, "mom") and i >= MOM_FORM_M - 1:
        out["mom"] = panel["rx_m"].iloc[i - MOM_FORM_M + 1 : i + 1].sum()
    # Value: 5y log real depreciation. log RER (foreign, USD-per-fx) =
    # log spot + log P_US - log P_f; rise = real appreciation. Uses the
    # FULL spot history (not the rx-truncated panel) for the 5y window.
    # CPI is loaded lazily so carry/momentum never touch FRED.
    if factor not in (None, "value"):
        return out
    if panel["cpi"] is None:
        panel["cpi"] = _load_cpi()
    cpi = panel["cpi"]
    full = panel["log_spot_m_full"]
    if t in full.index and t in cpi.index and (t - VAL_MONTHS) in cpi.index:
        j = full.index.get_loc(t)
        if j >= VAL_MONTHS + 6:
            spot_win = panel["spot_m_full"].iloc[j - 66 : j - 53]  # t-66..t-54
            if (spot_win.notna().sum() >= 8).any():
                log_rer_now = full.loc[t] + np.log(cpi.loc[t, "USA"]) - np.log(cpi.loc[t, CURR])
                base = np.log(spot_win.mean())
                base = base.where(spot_win.notna().sum() >= 8)
                log_rer_5y = base + np.log(cpi.loc[t - VAL_MONTHS, "USA"]) - np.log(cpi.loc[t - VAL_MONTHS, CURR])
                out["value"] = -(log_rer_now - log_rer_5y)
    return out


def _legs(signal: pd.Series):
    """Median (50/50) split: top half long, bottom half short."""
    s = signal.dropna()
    if len(s) < 8:
        return None, None
    order = s.sort_values(ascending=False, kind="mergesort")
    half = len(order) // 2
    return list(order.index[:half]), list(order.index[-half:])


def _bs_mv_weights(
    rx_window: pd.DataFrame, members: list, short: bool, stats: dict, gamma: float = GAMMA_MV
) -> np.ndarray:
    """Bayes-Stein (Jorion 1986) MV weights for ONE leg (paper Eqs. 7-10).

    rx_window: trailing EST_DAYS daily excess returns ending at the
    signal month-end. Moments are scaled x21 (monthly), shrunk per
    Eqs. 8-10, and Eq. 7 is solved as a bounded QP (sum w = 1,
    0 <= w <= W_MAX) with scipy SLSQP. The short leg optimises the
    short basket (returns -rx, covariance unchanged). Limiting case:
    phi -> 1 makes mu_BS constant across the leg and the QP solution
    is exactly the leg's bounded GMV portfolio -- the Bayes-Stein
    prior portfolio. Falls back to equal weight only on numerical
    failure (counted in stats).
    """
    R = rx_window[members].dropna(how="any")
    M, N = R.shape
    if M < 200 or N < 2:
        stats["fallback"] += 1
        return np.full(N, 1.0 / N)
    X = R.to_numpy()
    mu_hat = X.mean(axis=0)
    SS = (X - mu_hat).T @ (X - mu_hat)
    Sigma = SS / max(M - N - 2, 1)  # Eq. 8
    try:
        Sinv = np.linalg.pinv(Sigma)
    except np.linalg.LinAlgError:
        stats["fallback"] += 1
        return np.full(N, 1.0 / N)
    ones = np.ones(N)
    w_gmv = Sinv @ ones
    w_gmv = w_gmv / (ones @ w_gmv)
    mu_min = float(w_gmv @ mu_hat)  # GMV mean
    d = mu_hat - mu_min
    quad = float(d @ Sinv @ d)
    phi = (N + 2) / ((N + 2) + M * max(quad, 0.0))  # Eq. 10
    phi = float(np.clip(phi, 0.0, 1.0))
    mu_bs = (1.0 - phi) * mu_hat + phi * mu_min  # Eq. 9
    stats["phi"].append(phi)
    if short:
        mu_bs = -mu_bs
    mu_m, Sig_m = 21.0 * mu_bs, 21.0 * Sigma
    from scipy.optimize import minimize

    def neg_util(w):
        return float(-(w @ mu_m) + 0.5 * gamma * (w @ Sig_m @ w))

    def neg_grad(w):
        return -mu_m + gamma * (Sig_m @ w)

    res = minimize(
        neg_util,
        np.full(N, 1.0 / N),
        jac=neg_grad,
        method="SLSQP",
        bounds=[(0.0, W_MAX)] * N,
        constraints=[{"type": "eq", "fun": lambda w: float(w.sum() - 1.0), "jac": lambda w: np.ones(N)}],
        options={"maxiter": 200, "ftol": 1e-12},
    )
    if not res.success or not np.isfinite(res.x).all():
        stats["fallback"] += 1
        return np.full(N, 1.0 / N)
    w = np.clip(res.x, 0.0, W_MAX)
    return w / w.sum()


# ============================================================
# Strategy
# ============================================================
@dataclass
class FxMvResults:
    monthly: pd.DataFrame  # holding month -> factor simple return, legs
    equity: pd.Series
    mode: str = ""
    mv_stats: dict = field(default_factory=dict)


class FxMvFactors(Algo):
    """Fan-Kearney-Li-Liu (2026) currency factors, naive vs Bayes-Stein MV."""

    PIT_MANAGED_UNIVERSE = True  # self-loads FX panels; ignores price panel

    def __init__(self, factor="carry", mv=False, mode="naive_carry", gamma=GAMMA_MV, **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.factor = factor
        self.mv = mv
        self.mode = mode
        self.gamma = gamma
        self.tickers = dict(FXMV_MODE_REGISTRY[mode]["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FxMvFactors":
        key = mode if mode in FXMV_MODE_REGISTRY else mode.lower()
        if key not in FXMV_MODE_REGISTRY:
            raise ValueError(f"Unknown fxmv mode: {mode}")
        cfg = FXMV_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return FxMvFactors(factor=cfg["factor"], mv=cfg["mv"], mode=key, **kwargs)

    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> FxMvResults:
        panel = _get_panel()
        months, rx_m, rx_d = panel["months"], panel["rx_m"], panel["rx_d"]
        stats = {"phi": [], "fallback": 0}
        rows = {}
        prev_w = pd.Series(0.0, index=CURR)
        turnover = []
        for j, t in enumerate(months[:-1]):
            sig = _signals(panel, t, self.factor).get(self.factor)
            if sig is None:
                continue
            longs, shorts = _legs(sig)
            if longs is None:
                continue
            hold = months[j + 1]
            w = pd.Series(0.0, index=CURR)
            if self.mv:
                end = t.to_timestamp("M")
                win = rx_d.loc[:end].tail(EST_DAYS)
                if len(win) < 200:
                    continue
                w[longs] = _bs_mv_weights(win, longs, False, stats, gamma=self.gamma)
                w[shorts] = -_bs_mv_weights(win, shorts, True, stats, gamma=self.gamma)
            else:
                w[longs] = 1.0 / len(longs)
                w[shorts] = -1.0 / len(shorts)
            simple = np.expm1(rx_m.loc[hold])  # Eq. 3-style conversion
            rows[hold] = {"ret": float(w @ simple), "longs": ",".join(longs), "shorts": ",".join(shorts)}
            turnover.append(float((w - prev_w).abs().sum()))
            prev_w = w
        monthly = pd.DataFrame(rows).T
        monthly.index = pd.PeriodIndex(monthly.index, freq="M")
        monthly["ret"] = monthly["ret"].astype(float)
        equity = (1.0 + monthly["ret"]).cumprod()
        equity.name = self.mode
        stats["mean_phi"] = float(np.mean(stats["phi"])) if stats["phi"] else float("nan")
        stats["mean_turnover"] = float(np.mean(turnover)) if turnover else float("nan")
        return FxMvResults(monthly=monthly, equity=equity, mode=self.mode, mv_stats=stats)


# ============================================================
# Stats / validation
# ============================================================
def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    n = len(r)
    if n == 0:
        return {
            "ann_ret": float("nan"),
            "ann_vol": float("nan"),
            "sharpe": float("nan"),
            "maxdd": float("nan"),
            "n": 0,
            "first": "-",
            "last": "-",
            "terminal": float("nan"),
        }
    ann_ret = float((1.0 + r).prod() ** (12.0 / n) - 1.0)
    ann_vol = float(r.std() * np.sqrt(12.0)) if n > 1 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if n > 1 and r.std() > 0 else 0.0
    eq = (1.0 + r).cumprod()
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "ann_ret": ann_ret,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "n": n,
        "first": str(r.index.min()),
        "last": str(r.index.max()),
        "terminal": float(eq.iloc[-1]),
    }


PAPER = {  # Table 1 / Fig. 1 (net of costs, Nov 1983 - Dec 2024, 48 ccy)
    "carry": {"naive_sharpe": 0.69, "mv_sharpe": 0.76, "naive_term": "<2.50", "mv_term": ">7.50"},
    "value": {"naive_sharpe": 0.19, "mv_sharpe": 0.50, "naive_term": "~1.0 (flat)", "mv_term": ">3.50"},
    "mom": {"naive_sharpe": None, "mv_sharpe": None, "naive_term": "lower (n/a)", "mv_term": "significantly higher"},
}


def run_validation() -> dict:
    print("=== fxmvfactors validation -- Fan et al. (2026) Table 1 claim: MV >= naive per factor ===")
    print(
        "ours: 10 G10 currencies, CIP forward proxy, GROSS of costs, "
        "truncated at Dec 2024 (paper: 48 ccy, forwards, NET)"
    )
    out = {}
    end = pd.Period("2024-12", freq="M")
    for factor in ("carry", "mom", "value"):
        res_by = {}
        for mv in (False, True):
            mode = ("mv_" if mv else "naive_") + factor
            res_by["mv" if mv else "naive"] = FxMvFactors.from_registry(mode).run()
        # Common window: months where BOTH constructions hold a book,
        # truncated at the paper's Dec-2024 end.
        common = res_by["naive"].monthly.index.intersection(res_by["mv"].monthly.index)
        common = common[common <= end]
        pair = {}
        for k, res in res_by.items():
            r = res.monthly.loc[common, "ret"]
            pair[k] = _stats(r)
            pair[k]["mv_stats"] = res.mv_stats
        out[factor] = pair
        p = PAPER[factor]
        ns, ms = pair["naive"], pair["mv"]
        pns = p["naive_sharpe"] if p["naive_sharpe"] is not None else "n/a"
        pms = p["mv_sharpe"] if p["mv_sharpe"] is not None else "n/a"
        print(f"\n[{factor}] paper: naive Sharpe {pns} -> MV {pms}; terminal {p['naive_term']} -> {p['mv_term']}")
        for k in ("naive", "mv"):
            s = pair[k]
            print(
                f"  ours {k:<5}: CAGR {s['ann_ret']:+.2%} vol "
                f"{s['ann_vol']:.2%} Sharpe {s['sharpe']:+.2f} MaxDD "
                f"{s['maxdd']:.2%} terminal ${s['terminal']:.2f} "
                f"({s['first']}..{s['last']}, n={s['n']})"
            )
            if k == "mv":
                st = pair[k]["mv_stats"]
                print(
                    f"        MV diag: mean phi {st['mean_phi']:.3f}, "
                    f"EW fallbacks {st['fallback']}, mean 1-way "
                    f"turnover {st['mean_turnover']:.2f}"
                )
        ok = ms["sharpe"] >= ns["sharpe"]
        print(
            f"  ORDERING (MV Sharpe >= naive Sharpe): "
            f"{'PASS' if ok else 'FAIL'} "
            f"({ms['sharpe']:+.2f} vs {ns['sharpe']:+.2f}); CAGR ordering: "
            f"{'PASS' if ms['ann_ret'] >= ns['ann_ret'] else 'FAIL'}"
        )
        out[factor]["ordering_sharpe"] = bool(ok)
    # Gamma sensitivity (D7): the paper prints no gamma; check the
    # ordering is not an artefact of our gamma = 5 calibration.
    print("\ngamma sensitivity of MV Sharpe (months from the gamma=5 MV start per factor, Dec-2024 trunc):")
    sens = {}
    for g in (1.0, 25.0):
        row = {}
        for factor in ("carry", "mom", "value"):
            res = FxMvFactors.from_registry("mv_" + factor, gamma=g).run()
            r = res.monthly.loc[res.monthly.index <= end, "ret"]
            # intersect with the gamma=5 MV window for comparability
            base = out[factor]["mv"]
            r = r.loc[(r.index >= pd.Period(base["first"], freq="M"))]
            row[factor] = _stats(r)["sharpe"]
        sens[g] = row
        print(
            f"  gamma={g:>4.0f}: "
            + "  ".join(f"{f} {row[f]:+.2f}" for f in row)
            + "   (naive: "
            + "  ".join(f"{f} {out[f]['naive']['sharpe']:+.2f}" for f in ("carry", "mom", "value"))
            + ")"
        )
    out["gamma_sensitivity"] = sens
    n_pass = sum(out[f]["ordering_sharpe"] for f in ("carry", "mom", "value"))
    print(
        f"\nverdict: ordering passes {n_pass}/3 factors (levels are NOT comparable: 10 vs 48 currencies, gross vs net)"
    )
    out["n_ordering_pass"] = n_pass
    return out


__all__ = ["FxMvFactors", "FXMV_MODE_REGISTRY", "MODE_REGISTRY", "FxMvResults", "run_validation"]


if __name__ == "__main__":
    print(
        "Paper Table 1 (48 ccy, net): carry Sharpe 0.69 -> MV 0.76, "
        "terminal <$2.50 -> >$7.50; value 0.19 -> 0.50, ~$1 -> >$3.50; "
        "momentum MV >> naive."
    )
    print("Ours: LABELED RECONSTRUCTION, 10 G10, CIP proxy, gross. Testing the ORDERING per factor.\n")
    for _mode in FXMV_MODE_REGISTRY:
        _res = FxMvFactors.from_registry(_mode).run()
        _s = _stats(_res.monthly["ret"])
        print(
            f"{_mode:<12}: CAGR {_s['ann_ret']:+.2%} vol "
            f"{_s['ann_vol']:.2%} Sharpe {_s['sharpe']:+.2f} MaxDD "
            f"{_s['maxdd']:.2%} terminal ${_s['terminal']:.2f} "
            f"({_s['first']}..{_s['last']}, n={_s['n']})"
        )
    print()
    run_validation()
