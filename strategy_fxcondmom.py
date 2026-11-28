#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONDITIONAL CURRENCY MOMENTUM (Iwanaga & Sakemoto, IRFA 2025).

SOURCE:
  - Paper: Yasuhiro Iwanaga & Ryuta Sakemoto, "Conditional currency
    momentum portfolios", International Review of Financial Analysis
    (2025). DOI: https://doi.org/10.1016/j.irfa.2025.103964
    Working-paper version (61 pp., revised Jan 2025): SSRN 4411616,
    https://doi.org/10.2139/ssrn.4411616 — methodology read from the
    full text there.
  - Status: LABELED RECONSTRUCTION (implementable-proxy). The paper uses
    Datastream daily spot + 1-month forward bid/ask quotes; we have
    neither. We replicate the economics with free proxies (details and
    deviations below). Replication status: direction-of-effect check
    only — our sample, data, and cost assumptions differ, so matching the
    paper's point estimates is not expected.
  - What the paper does (1-month formation, our headline case):
      * Universe: 10 most liquid G10 currencies vs USD (AUD, CAD, DKK,
        CHF, GBP, JPY, NOK, NZD, SEK, EUR).
      * Conventional MOM: rank by past 1-month cumulative currency excess
        return r_{i,t+1} = f_{i,t} - s_{i,t+1}; sort into quintiles (P5
        winners - P1 losers), equal weight, monthly rebalance.
      * Three conditioning signals, all PIT at month-end t, position for
        month t+1 is +MOM or -MOM (never flat):
          (a) AFD_t = mean_i (f_{i,t} - s_{i,t}) > 0  -> +MOM else -MOM.
              No percentile cutoff (footnote 14: AFD avoids no crash).
          (b) ORD_t low -> +MOM else -MOM. High-ORD state = ORD_t above
              the 90th percentile of the past 36-month ORD window.
              ORD = cross-sectional return dispersion orthogonalized
              w.r.t. FX volatility (regression residual).
          (c) VOL_t low -> +MOM else -MOM. High-VOL state = VOL_t above
              the 90th percentile of the past 36-month VOL window
              (Mulder & Tims 2018 cutoff).
      * Headline (all three): long MOM only if AFD>0 AND ORD low AND VOL
        low; otherwise SHORT MOM.
  - Published numbers (1m formation, Nov 1983-Jul 2022, with tx costs):
      * Unconditional MOM Sharpe -0.16 -> conditional Sharpe 0.52;
        delta-SR +0.69 (highly significant).
      * Performance fee (Fleming et al. quadratic utility, gamma=2)
        +6.6%/yr; manipulation-proof measure +5.6%/yr.
  - Our deviations (all labeled):
      * Forwards -> FRED 3m interbank-rate differential via covered
        interest parity: fd_{i,t} ~= (r_foreign - r_US). 3m rates stand
        in for 1m forwards; sign (the only thing the AFD gate uses) is
        unaffected. CIP violations post-GFC (paper fn. 11) add noise.
      * Spot -> FRED DEX daily series (free), not Datastream.
      * No transaction costs (no free bid/ask history). Paper nets costs.
      * Monthly-average 3m rates (FRED) vs month-end 1m forwards.
      * ORD orthogonalization: paper gives no regression window; we use
        an expanding OLS of RD on VOL (min 24 obs), PIT. Their 90th-pct
        rule is trailing-36m; ours uses trailing-36m with min 24 obs.
      * Execution: month-end signal, one-day execution lag (Convention A);
        paper assumes month-end close execution.
      * Fix 2026-11-14 (Pattern-B double-lag, cf. #81/PR #83): run()
        built hold_m = B_m.shift(1) and ffilled from month-end labels,
        so the month-t decision only reached B_d from the month-(t+1)
        label and the runner held it from month t+2 — every signal
        traded a month late. B_d is now ffilled directly from B_m
        (decision-date aligned, Convention A as stated above). Runner
        trial (data asof 2026-11-13; window ends 2026-02-27 on FRED
        rates): unconditional -2.49% / -0.25 / -51.26% (was -2.52% /
        -0.25 / -54.58%), conditional 2.11% / 0.22 / -18.69% (was 2.51%
        / 0.25 / -21.83%), fd 1.10% / 0.11 / -24.16% (was 2.68% / 0.27
        / -27.98%), fxvol -1.21% / -0.12 / -42.26% (was -2.96% / -0.30
        / -54.84%), dispersion -0.33% / -0.03 / -30.68% (was -3.09% /
        -0.31 / -58.40%). Note the fd gate's CAGR falls: the month of
        lag had flattered it. Re-measured Nov 19, 2026 after the #208
        fd_d fix (daily carry leg no longer shifted an extra month;
        window 2006-05-31 -> 2026-02-27): unconditional -2.58% / -0.26
        / -53.44%, conditional 2.08% / 0.21 / -20.26%, fd 1.12% / 0.11
        / -25.79%, fxvol -1.19% / -0.12 / -42.50%, dispersion -0.22% /
        -0.02 / -27.21%. The fd_d remainder is numerically negligible
        (conditional moves -0.01pp); the Nov-14 vs Nov-19 level
        differences are data vintage. The forensic-audit MAJOR finding is
        resolved by this fix; the audit verdict flips MAJOR -> CLEAN
        when data/library_ranking_prelim.csv (gitignored, not in the
        repo) is updated at the next site-data rebuild.
      * Sample: common full-coverage window 2002-04 -> 2026-01 (bound by
        JPY 3m rates at the start, GBP/EUR 3m rates — OECD discontinued —
        at the end); first positions 2006-06 after the 49m warmup.
  - Relation to the library's fx_momentum mode (strategy_fx_safehaven.py):
    that mode is a LONG-ONLY 12-1m momentum rank on currency ETFs
    (top-N long, no short leg, no forward-discount gating). This file's
    unconditional mode is the Menkhoff-style long-short 1m P5-P1 on
    spot+carry excess returns — the paper's benchmark — and none of the
    library's FX modes gate on AFD/VOL/dispersion. No duplication.

ALGORITHM INTUITION:
  Plain currency momentum died after the GFC. The paper's bet: momentum
  still works when (a) foreign business conditions beat the US (positive
  average forward discount = foreign rates above US rates, so USD-based
  investors are confident enough to chase foreign FX), and it crashes
  when (b) return dispersion is high (crowded momentum trading pushing
  prices off fundamentals -> reversion, Lou & Polk 2022) or (c) FX
  volatility is high (volatility-managed momentum logic, Moreira & Muir
  2017). The twist vs equity "switch to cash": the strategy never sits
  out — bad states flip it SHORT the momentum portfolio, harvesting the
  reversal instead of dodging it.

WHEN IT WORKS:
  - Low-vol, low-dispersion stretches with foreign rates above US rates
    (e.g. mid-2000s carry regime): stays long MOM and compounds.
  - Momentum-crash episodes (2008-09, sharp reversals): the VOL/ORD
    gates flip the book short and profit from the unwind.

WHEN IT DOESN'T:
  - Whipsaw state flips: gates are backward-looking (36m percentiles);
    a fast regime change can leave the book short into a fresh momentum
    run or long into the crash month itself.
  - Secular USD bull markets with US rates structurally above foreign
    (AFD<0 for years): the AFD gate pins the book short-MOM for long
    stretches, so the mode becomes a persistent short-momentum bet.
  - Our CIP proxy degrades when CIP is violated (post-GFC balance-sheet
    constraints): the AFD sign can misread true forward discounts.

PAPER-UNIQUE ITEMS:
  - Signal set is the paper's: AFD (sign only, no cutoff), ORD and VOL
    (90th pct of trailing 36m, min 24 obs).
  - Position is always +/-MOM (short, not flat) when any gate fails —
    this is the paper's construction, not our choice.
  - Momentum leg: 1m formation, quintiles of 10 (2 per leg), equal
    weight, P5-P1, monthly. (Paper also tests 3m/12m; 1m is the
    headline and our only formation.)
  - Warmup: no weights before month 49 of the panel (48m history for
    ORD regression + percentile windows). All five modes share the
    identical window for comparability; no zero-filling.
  - Economic validation mirrors the paper: delta-SR, delta-CER and the
    Fleming et al. performance fee at gamma=2.

DRAWDOWN ANATOMY:
  (Observed on the 2006-06 -> 2026-02 validation window; post-fix runner
  curves, data asof 2026-11-13.)
  - Unconditional MOM: a single grinding 18-year drawdown, peak
    2007-08-16 -> trough 2025-08-19, -51.3%, still unrecovered at the
    window end. Post-GFC currency momentum never recovered in our
    window — the paper's "no positive returns after the GFC" in the
    flesh. A slow bleed, not a crash.
  - Conditional (3 gates): MaxDD -18.7%, peak 2008-05-01 -> trough
    2008-12-30 (GFC), recovered 2009-10-08. The book was long MOM
    58.3% of 2008-09 (was 62.5% pre-fix), so it ate part of the
    momentum crash before the VOL/ORD gates flipped it short — the
    whipsaw cost of backward-looking 36m percentiles.
  - 2020 COVID: conditional was short MOM all 12 months (0% long),
    dodging the March FX volatility spike the VOL gate was built for.
    [observed post-fix]
  - 2022 dollar bull market: short MOM all year (AFD pinned negative as
    US rates exceeded foreign) — the structurally-short regime working
    as designed. [observed post-fix]
  - Inferred (needs review): gate-by-gate attribution of the 2008-09
    episode; the AFD leg likely did most of the post-2014 work since
    the single-gate runs show VOL/ORD added nothing in this window.
WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_fxcondmom.py")
  - Data builders: data/pull_fx_g10.py (registered in data/ensure_cache.py
    as fx_g10_spot_daily.csv + fx_g10_rates3m.csv)
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    signal gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the gate definitions (percentiles, windows,
    sign rule) in sync with code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.metrics import perf_stats
from trading_calendar import month_end, relabel_month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AUDUSD=X",
        "CAD=X",
        "CHF=X",
        "DKK=X",
        "EURUSD=X",
        "GBPUSD=X",
        "JPY=X",
        "NOK=X",
        "NZDUSD=X",
        "SEK=X",
        "SPY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["fx_g10_rates3m.csv", "fx_g10_spot_daily.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers/universe
# for fxcondmom. Algo logic reads from here; never hardcode currency
# literals in logic.
# Oct 15, 2026 (President): currencies are declared as proper Yahoo FX
# symbols, not bare ISO codes (bare CAD/AUD broke the runner's Yahoo
# download and the ticker preflight). Yahoo quote direction: a pair quoted
# as <ccy>USD=X is USD per ccy; a bare <ccy>=X is ccy per USD (would need
# 1/x for USD-per-foreign).
# This strategy does NOT read Yahoo FX prices: its spot/rates come from the
# FRED fx_g10 caches (already USD per foreign, see _load_fx), whose columns
# are the bare ISO codes, so _ccy() maps each symbol back to its code and
# no inversion is applied anywhere. Results are unchanged.
_TICKERS = {
    "currencies": [
        "EURUSD=X",
        "JPY=X",
        "GBPUSD=X",
        "AUDUSD=X",
        "NZDUSD=X",
        "CAD=X",
        "CHF=X",
        "SEK=X",
        "NOK=X",
        "DKK=X",
    ],
    "us_rate": "USA",  # FRED rates-cache column (not a ticker)
}


def _ccy(sym):
    """Yahoo FX symbol -> ISO code used as the fx_g10 cache column."""
    s = sym.replace("=X", "")
    return s[:3] if s.endswith("USD") and len(s) == 6 else s


MODE_PARAMS = {
    "fxcondmom_unconditional": {
        "label": "Unconditional 1m G10 currency momentum (P5-P1, always long)",
        "gates": [],
        "tickers": dict(_TICKERS),
    },
    "fxcondmom_conditional": {
        "label": "Conditional 1m momentum: +MOM iff AFD>0 & ORD low & VOL low, else -MOM",
        "gates": ["afd", "ord", "vol"],
        "tickers": dict(_TICKERS),
    },
    "fxcondmom_fd": {
        "label": "AFD-gated 1m momentum (+MOM iff avg fwd discount > 0)",
        "gates": ["afd"],
        "tickers": dict(_TICKERS),
    },
    "fxcondmom_fxvol": {
        "label": "VOL-gated 1m momentum (+MOM iff FX vol below 90th pct of 36m)",
        "gates": ["vol"],
        "tickers": dict(_TICKERS),
    },
    "fxcondmom_dispersion": {
        "label": "ORD-gated 1m momentum (+MOM iff dispersion below 90th pct of 36m)",
        "gates": ["ord"],
        "tickers": dict(_TICKERS),
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def

# --- paper parameters -------------------------------------------------
PCTL = 0.90  # high-state cutoff: 90th percentile (Mulder & Tims 2018)
PCTL_WIN = 36  # trailing window (months) for the percentile
PCTL_MIN = 24  # min obs required in the percentile window
ORD_MIN = 24  # min obs for the expanding RD-on-VOL regression
N_LEG = 2  # currencies per quintile leg (10 / 5)
WARMUP_MONTHS = 49  # history-only months before the first signal:
# 24 for the ORD regression + 24 for the 36m
# percentile windows (min obs) + 1


# ============================================================
# DATA
# ============================================================
_fx_cache = {}


def _load_fx():
    """FRED G10 spot (daily, USD/foreign) + 3m rates (monthly, % p.a.)."""
    if "done" in _fx_cache:
        return _fx_cache["spot"], _fx_cache["rates"]
    spot_csv = ensure_cache("fx_g10_spot_daily.csv")
    rates_csv = ensure_cache("fx_g10_rates3m.csv")
    spot = pd.read_csv(spot_csv, index_col=0, parse_dates=True).sort_index()
    rates = pd.read_csv(rates_csv, index_col=0, parse_dates=True).sort_index()
    # Monthly FRED observations are stamped month-start; move to month-end
    # so month t's rate lines up with month t's month-end signal.
    rates.index = rates.index.to_period("M").to_timestamp("M")
    # Isolated release gaps (e.g. 2020-04 OECD vintage): forward-fill up to
    # one month, strictly PIT (only past values). Longer gaps fail loudly
    # in _monthly_panel instead of being papered over.
    rates = rates.ffill(limit=1)
    _fx_cache["spot"], _fx_cache["rates"] = spot, rates
    return spot, rates


# ============================================================
# SIGNALS
# ============================================================
def _monthly_panel(ccys, us_rate):
    """Build the PIT monthly signal panel. Returns dict of Series/DataFrames."""
    spot_d, rates_m = _load_fx()
    # Rates arrive stamped on calendar month-ends; relabel onto the spot
    # panel's last trading days so fd_m.reindex(de_m.index) below aligns
    # exactly with the trading-labeled spot months.
    rates_m = relabel_month_end(rates_m, spot_d.index)
    ccys = [_ccy(c) for c in ccys]
    ccys = [c for c in ccys if c in spot_d.columns]
    if len(ccys) < 8:
        raise RuntimeError(
            f"fx_g10_spot_daily.csv has only {len(ccys)} of the 10 G10 "
            "currencies; refusing to run on a partial universe."
        )
    spot_d = spot_d[ccys]
    # Common window: every currency needs spot AND every currency needs a
    # 3m rate (forward-discount proxy). Slice from the first month where
    # all are valid (binds on JPY 3m rates, 2002-04); fail loudly on any
    # interior hole rather than interpolating economics.
    e_d = np.log(spot_d)  # log USD-per-foreign
    e_m = month_end(e_d, "last")  # month-end log spot
    de_m = e_m.diff()  # monthly log spot change

    # Forward-discount proxy via CIP: fd ~= r_foreign - r_US (decimal p.a.)
    fd_m = rates_m[ccys].sub(rates_m[us_rate], axis=0) / 100.0
    fd_m = fd_m.reindex(de_m.index)  # align to spot months
    ok = de_m.notna().all(axis=1) & fd_m.notna().all(axis=1)
    if not ok.any():
        raise RuntimeError("No month with full spot+rate coverage.")
    start, end = ok.idxmax(), ok[::-1].idxmax()
    e_d = e_d.loc[start:end]
    e_m, de_m, fd_m = e_m.loc[start:end], de_m.loc[start:end], fd_m.loc[start:end]
    if de_m.isna().any().any() or fd_m.isna().any().any():
        raise RuntimeError("Interior NaN in spot/rate panel after slicing; refusing to interpolate.")

    # Monthly currency excess return: spot move + carry known at t-1 (PIT)
    rx_m = de_m.add(fd_m.shift(1) / 12.0, fill_value=0.0)

    # --- momentum ranks (1m formation on excess returns) ----------------
    pmom = rx_m
    ranks = pmom.rank(axis=1, method="first")  # 1..N ascending
    n = len(ccys)
    is_p5 = ranks.gt(n - N_LEG)  # top 2
    is_p1 = ranks.le(N_LEG)  # bottom 2

    # --- return dispersion: cross-sectional std of excess returns ------
    rd = rx_m.std(axis=1, ddof=1)

    # --- FX volatility: mean |daily spot return| (Menkhoff et al. 2012b) -
    abs_de_d = e_d.diff().abs()
    vol = month_end(abs_de_d.mean(axis=1), "mean")

    # --- orthogonalized dispersion: expanding OLS RD ~ VOL --------------
    # ORD_t = residual of RD_t vs the OLS fit on strictly-prior history
    # (PIT). Paper gives no regression window; expanding fit with min 24
    # obs is our spec (Lou & Polk 2022 use full-sample; ours is PIT-safe).
    idx = rx_m.index
    ord_s = pd.Series(np.nan, index=idx)
    rv = pd.DataFrame({"rd": rd, "vol": vol})
    for t in range(len(idx)):
        hist = rv.iloc[:t].dropna()
        if len(hist) < ORD_MIN:
            continue
        x = hist["vol"].to_numpy()
        y = hist["rd"].to_numpy()
        beta, *_ = np.linalg.lstsq(np.vstack([np.ones_like(x), x]).T, y, rcond=None)
        xt, yt = rv["vol"].iloc[t], rv["rd"].iloc[t]
        if np.isfinite(xt) and np.isfinite(yt):
            ord_s.iloc[t] = yt - (beta[0] + beta[1] * xt)

    afd = fd_m.mean(axis=1)  # average forward discount

    # --- high-state flags: value > 90th pct of trailing 36m ------------
    def _high(s):
        q = s.rolling(PCTL_WIN, min_periods=PCTL_MIN).quantile(PCTL).shift(1)
        return s.gt(q)

    high_ord = _high(ord_s)
    high_vol = _high(vol)

    return {
        "rx": rx_m,
        "is_p5": is_p5,
        "is_p1": is_p1,
        "rd": rd,
        "vol": vol,
        "ord": ord_s,
        "afd": afd,
        "high_ord": high_ord,
        "high_vol": high_vol,
        "e_d": e_d,
        "fd_m": fd_m,
    }


def _position_sign(panel, gates):
    """+1/-1 position on MOM for each signal month. Never flat (paper)."""
    idx = panel["rx"].index
    pos = pd.Series(1.0, index=idx)
    if "afd" in gates:
        pos = pos.where(panel["afd"].gt(0), -1.0)
        pos = pos.where(panel["afd"].notna(), np.nan)
    if "ord" in gates:
        s = panel["high_ord"].map({True: -1.0, False: 1.0})
        pos = pos * s
    if "vol" in gates:
        s = panel["high_vol"].map({True: -1.0, False: 1.0})
        pos = pos * s
    if set(gates) == {"afd", "ord", "vol"}:
        # Paper's headline rule: long only if ALL three agree; else short.
        # Unknown gate state -> NaN (never default to short on missing data).
        ok = panel["afd"].notna() & panel["high_ord"].notna() & panel["high_vol"].notna()
        good = panel["afd"].gt(0) & panel["high_ord"].eq(False) & panel["high_vol"].eq(False)
        pos = good.map({True: 1.0, False: -1.0}).where(ok, np.nan)
    # Warmup: no signal before enough history (no zero-filling).
    first = WARMUP_MONTHS
    pos.iloc[:first] = np.nan
    return pos.where(panel["rx"].notna().all(axis=1), np.nan)


# ============================================================
# STRATEGY
# ============================================================
class FXCondMom(Algo):
    """Conditional 1m G10 currency momentum (Iwanaga & Sakemoto 2025)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FXCondMom":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown fxcondmom mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return FXCondMom(**cfg, **kwargs)

    def __init__(self, gates=(), label="", tickers=None, **kwargs):
        super().__init__()
        self.gates = list(gates)
        self.label = label
        self.tickers = dict(tickers or _TICKERS)
        self._pos_path = None

    # --------------------------------------------------------
    def _monthly_weights(self, panel):
        rx, is_p5, is_p1 = panel["rx"], panel["is_p5"], panel["is_p1"]
        pos = _position_sign(panel, self.gates)
        self._pos_path = pos
        w = pd.DataFrame(0.0, index=rx.index, columns=rx.columns)
        w[is_p5] = 0.5  # long $0.50 of each winner
        w[is_p1] = -0.5  # short $0.50 of each loser (dollar-neutral)
        # pos[t]: weights decided at month-end t, held during month t+1
        w = w.mul(pos, axis=0)
        return w

    # --------------------------------------------------------
    def required_tickers(self):
        # run() self-loads its data; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S=None, n_jobs=1, log_progress=True):
        tk = self.tickers
        panel = _monthly_panel(tk["currencies"], tk["us_rate"])
        B_m = self._monthly_weights(panel)

        # Daily backtest: X_d = daily gross excess-return factors
        # (spot move + carry accrued evenly over the holding month).
        e_d, fd_m = panel["e_d"], panel["fd_m"]
        de_d = e_d.diff().fillna(0.0)
        # Carry for the holding month = forward discount known at the prior
        # month-end (PIT). ffill already looks back to the previous
        # month-end label, so no .shift(1) is needed here: the old shift(1)
        # made daily carry one month staler than the monthly panel's rx
        # (same extra-month lag class as #208).
        fd_d = (fd_m / 12.0).reindex(e_d.index, method="ffill")
        ndays = e_d.index.to_series().groupby(e_d.index.to_period("M")).transform("size")
        carry_d = fd_d.div(ndays, axis=0).fillna(0.0)
        X_d = np.exp(de_d + carry_d)

        # B_m[t] holds the weights decided at month-end t, held during
        # month t+1: ffill to daily (Convention A — the one-day execution
        # lag is applied by the runner / AlgoResult via B_d.shift(1),
        # NOT here). Fix 2026-11-14, Pattern-B double-lag (cf. #81/PR
        # #83): the old monthly hold_m = B_m.shift(1) double-lagged —
        # the month-end ffill carried B_m[t-1] through month t+1 and the
        # runner then held it from t+2 (a Jan 31 decision first held
        # Mar 1). B_d is now decision-date aligned.
        B_d = B_m.reindex(X_d.index, method="ffill").fillna(0.0)

        # No weights before data is available: trim the warmup.
        first = B_d.ne(0).any(axis=1).idxmax()
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]

        res = AlgoResult(X_d, B_d, initial_wealth=1.0)
        res.mode = self.label
        res.equity_net = (1 + (B_d.shift(1) * (X_d - 1)).sum(axis=1)).cumprod()
        res.daily_turnover = B_d.diff().abs().sum(axis=1).fillna(0.0)
        self._last_result = res
        return res


MODE_REGISTRY = {k: FXCondMom for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "FXCondMom": [
        "fxcondmom_unconditional",
        "fxcondmom_conditional",
        "fxcondmom_fd",
        "fxcondmom_fxvol",
        "fxcondmom_dispersion",
    ],
}


# ============================================================
# VALIDATION
# ============================================================
def _metrics(equity):
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    r = equity.resample("ME").last().pct_change().dropna()
    years = (r.index[-1] - r.index[0]).days / 365.25
    # Certainty equivalent, gamma=2 (paper eq. 13), annualized
    mu_a, va_a = r.mean() * 12, r.var() * 12
    cer = mu_a - 0.5 * 2.0 * va_a
    return {"cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"], "cer": cer, "years": years, "n": len(r)}


def _perf_fee(r_test, r_bm, gamma=2.0):
    """Fleming et al. (2001) performance fee Phi (paper eq. 12), ann.'d."""
    c = gamma / (2.0 * (1.0 + gamma))

    def _u(r, phi):
        g = 1.0 + r - phi
        return (g - c * g**2).sum()

    target = _u(r_bm.to_numpy(), 0.0)

    def _f(phi):
        return _u(r_test.to_numpy(), phi) - target

    try:
        phi_m = brentq(_f, -0.05, 0.05, maxiter=200)
    except ValueError:
        return np.nan
    return phi_m * 12.0


def main():
    print("=" * 72)
    print("CONDITIONAL CURRENCY MOMENTUM — validation (labeled reconstruction)")
    print("Iwanaga & Sakemoto (2025): unconditional SR -0.16 -> conditional SR 0.52 (dSR +0.69); perf fee +6.6%/yr")
    print("=" * 72)
    eqs, mets = {}, {}
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = FXCondMom.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        m = _metrics(eq)
        eqs[mode], mets[mode] = eq, m
        pos = algo._pos_path.dropna()
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {m['cagr']:.2%}  Sharpe {m['sharpe']:.2f}  "
            f"MaxDD {m['maxdd']:.2%}  CER {m['cer']:.2%}  n={m['n']}",
            flush=True,
        )
        if len(pos):
            print(f"  +MOM months: {(pos > 0).mean():.1%}  (n={len(pos)})", flush=True)

    r_uncond = eqs["fxcondmom_unconditional"].resample("ME").last().pct_change().dropna()
    print("\n--- vs paper targets (unconditional = benchmark) ---")
    for mode in ["fxcondmom_conditional", "fxcondmom_fd", "fxcondmom_fxvol", "fxcondmom_dispersion"]:
        r = eqs[mode].resample("ME").last().pct_change().dropna()
        dsr = mets[mode]["sharpe"] - mets["fxcondmom_unconditional"]["sharpe"]
        dcer = mets[mode]["cer"] - mets["fxcondmom_unconditional"]["cer"]
        pf = _perf_fee(r, r_uncond)
        print(
            f"  {mode:26s} dSR {dsr:+.2f} (paper +0.69)  dCER {dcer:+.2%}/yr  perfFee {pf:+.2%}/yr (paper +6.6%)",
            flush=True,
        )


if __name__ == "__main__":
    main()
