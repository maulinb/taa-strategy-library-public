#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markov-Switching Volatility Timing — Bulla et al. (2010).

SOURCE:
  - Paper: Bulla, J., Mergner, S., Bulla, I., Sesboue, A. & Chesneau, C.
    (2010), "Markov-switching Asset Allocation: Do Profitable Strategies
    Exist?", MPRA Paper No. 21154.
  - URL: https://mpra.ub.uni-muenchen.de/21154/
  - Also: Grobys, K. (2011), "The less likely the better: An empirical
    analysis of trading strategies accounting for the presence of stock
    market regimes," Journal of Applied Finance & Banking, 1(4), 125-136.
  - URL (Grobys): http://www.scienpress.com/upload/jafb/Vol%201_4_5.pdf
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's trading
    rule. The paper's econometrics (2-state Markov-switching on daily
    returns) are fully specified; we implement their allocation rule
    exactly: low-volatility regime -> stocks, high-volatility regime ->
    cash. We use a Gaussian HMM (equivalent to the paper's 2-state MS
    model with Gaussian errors) fit by EM, with the causal forward filter
    (Hamilton filter) for the regime probability — never Viterbi/smoothed
    probabilities (those look ahead).
  - What we implemented: monthly signals. Each month-end, fit a 2-state
    Gaussian HMM on the trailing 5 years (1260 trading days) of daily log
    returns of the equity leg. Identify the high-volatility state as the
    one with larger fitted variance. Compute the filtered (causal)
    probability of being in the high-vol state at month-end via the
    forward filter. If P(high-vol) > 0.5 -> 100% SHY next month; else ->
    100% equity. Positions for t+1, no lookahead. Refit monthly
    (walk-forward).
  - Our deviations: (1) paper studies US/Japan/Germany indices over 40
    years; we apply the identical rule to SPY and QQQ (US only) — the
    method is market-agnostic; (2) paper's estimation uses the full
    MS likelihood; ours uses EM on a Gaussian HMM, the standard
    equivalent; (3) 5-year trailing window is our choice (paper uses long
    histories; exact window not fixed for the trading rule).
  - Validation: paper reports, out-of-sample after transaction costs:
    volatility reduced on average by 41% across the three regional
    markets; annualized excess returns of 18.5 to 201.6 bps vs buy-and-
    hold. Our measured numbers are reported by __main__ below.

ALGORITHM INTUITION:
  Volatility clusters: calm months tend to follow calm months, turbulent
  months follow turbulent months. A 2-state model formalizes this —
  the market is either in a low-vol or high-vol regime, with sticky
  transitions. Because high-vol regimes coincide with drawdowns (vol is
  asymmetric — it spikes when prices fall), simply stepping aside when
  the model says "high-vol" cuts the left tail. The edge is not predicting
  returns; it is predicting the variance of returns, which is far more
  persistent and estimable.

WHEN IT WORKS:
  Prolonged volatility regimes (2008 GFC, 2022 bear): the model locks
  into high-vol and stays defensive for months, sidestepping the grind.
  Any episode where the high-vol state persists long enough for the
  monthly refit to catch it.

WHEN IT DOESN'T:
  V-shaped shocks (2020 COVID): the model needs several weeks of high-vol
  data before the filtered probability crosses 0.5 — by then much of the
  crash has happened, and the exit can coincide with the rebound
  (whipsaw). Low-volatility drawdowns (slow bleeds where daily variance
  never spikes enough to flip the state).

PAPER-UNIQUE ITEMS:
  - Exactly 2 states (the paper's specification), identified by fitted
    variance — NOT by mean return. The state labels are "low-vol" and
    "high-vol", and the allocation keys off variance only.
  - Causal forward-filter probability > 0.5 as the trigger (the paper's
    out-of-sample discipline). Smoothed/Viterbi probabilities would
    leak future information.
  - Walk-forward monthly refits on a trailing 5-year window — the model
    is re-estimated every month, so regime definitions adapt over time.
  - Implementation detail: EM is warm-started from the prior month's fit
    (the 5y window shifts only ~21 days/month); first month uses 3 random
    restarts. Pure speed optimization, no effect on the rule.
  - Binary allocation (100% equity / 100% cash). The paper's rule has no
    partial positions.

DRAWDOWN ANATOMY (observed, bulla_spy 1998-03-31 -> 2026-10-11):
  - HONEST NEGATIVE: this replication does NOT reproduce the paper's
    outperformance. bulla_spy: 4.30% CAGR / 0.46 Sharpe / -43.97% MaxDD vs
    SPY buy-and-hold ~10% CAGR over the same window. bulla_qqq: 6.27% /
    0.57 / -24.43% — also well behind QQQ buy-and-hold.
    [observed]
  - Mechanism: the 2-state HMM correctly identifies high-vol regimes
    (defensive in 2008, Mar-Apr 2020, all of 2022 — 19% of months), but
    the timing is systematically adverse: the model needs weeks of
    realized high volatility before P(high-vol) crosses 0.5, so it eats
    the first leg of every crash, then sits in cash during the rebound.
    Classic volatility-timing whipsaw: late out, late back in.
    [observed]
  - Possible gaps vs paper: (1) paper studies US/Japan/Germany over 40y
    ending ~2010 — our 1998-2026 US-only window includes the long 2009-2020
    low-vol bull market where false defensive flips bleed return; (2) the
    paper's exact MS specification/estimation may differ from our EM-HMM;
    (3) 0.5 threshold may be suboptimal for this sample (see Grobys 2011
    queued modes for threshold variants).
    [inferred]
  Lesson: keep as a documented negative. Do NOT promote this approach
  without resolving the replication gap.
  - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
    only, originals unchanged): bulla_spy_ext — cash leg SHY→VFISX
    labeled proxy (1-5y vs 1-3y Treasuries; same short-Treasury family,
    slightly longer duration). Seam: VFISX first valid 1991-10-28; _ext
    window starts 1997-11-28 (SPY 1993-01-29 + 1260d HMM fit window;
    runner-verified).
    Measured overlap cost (total-return legs, 2002-07-30→2026-11-23):
    VFISX exceeds SHY by +0.18pp/yr CAGR, monthly-return corr 0.963.
    The high-vol probability cache is shared with bulla_spy by design
    (probabilities depend only on SPY). Runner-verified window/figures
    (paper map): Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026,
    EXIT=0, 79 runs, 0 omitted): bulla_spy_ext 1997-11-28→2026-11-23,
    7.28%/0.61/MaxDD-d −42.53% (MaxDD-m −34.57%), daily leg. Overlap vs
    bulla_spy (2002-07-31→2026-11-23) +0.13pp CAGR — PASS (bar 0.30pp);
    overlap MaxDDs IDENTICAL to the original (−18.76% daily, −16.22%
    monthly). The full-window MaxDD −42.53% is the 2000-01-19→2002-07-23
    dot-com drawdown inside the PRE-2002 extension window (the mode held
    SPY through it while the HMM said low-vol) — NOT the VFISX swap.
    SHARED-CACHE NOTE (Nov 25, 2026): this trial's _ext run filled 16
    gaps in the shared HMM probability cache (gitignored), months present
    only under a calendar month-end date (e.g. 2002-08-31) that the code
    looks up by last trading day (2002-08-30). The original bulla_spy
    could not fit those months itself (panel starts 2002-07-30, <1260d
    history) and sat FLAT (0% invested) in them, so its attempt-39
    8.64% rested on 16 flat months; with the filled cache it prints
    9.31% in this trial (SPY in 15 of the 16 months, SHY in 2002-08).
    The overlap verdict above is against the trial-run original
    (9.31%); against attempt-39's 8.64% the gap would be +0.80pp. The
    filled cache does NOT travel with the PR (gitignored) — attempt-40
    reproduces 9.31% only with the filled cache, or if bulla_spy_ext
    runs before bulla_spy in the same run.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "bulla")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/bulla_ms_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from regime_models import fit_gaussian_hmm, forward_filter
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["QQQ", "SHY", "SPY", "VFISX"],
    "fmp": [],
    "fred": [],
    "parquet": [".parquet"],
    "csv": ["bulla_ms_validation.csv", "taa_prices.csv"],
}

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

BULLA_MS_MODE_REGISTRY = {
    "bulla_spy": {
        "label": "Bulla et al. (2010) Markov-switching vol timing: SPY vs SHY",
        "tickers": {"risk": "SPY", "cash": "SHY"},
        "fit_window_days": 1260,
        "prob_threshold": 0.5,
        "citation": (
            "Bulla, Mergner, Bulla, Sesboue & Chesneau (2010) 'Markov-switching "
            "Asset Allocation: Do Profitable Strategies Exist?', MPRA 21154: "
            "2-state MS on daily returns; low-vol regime -> stocks, high-vol "
            "regime -> cash. OOS: vol -41% avg, +18.5-201.6 bps excess after "
            "costs (US/Japan/Germany, 40y)."
        ),
    },
    "bulla_qqq": {
        "label": "Bulla et al. (2010) Markov-switching vol timing: QQQ vs SHY",
        "tickers": {"risk": "QQQ", "cash": "SHY"},
        "fit_window_days": 1260,
        "prob_threshold": 0.5,
        "citation": ("Bulla et al. (2010), MPRA 21154. Same 2-state rule applied to QQQ."),
    },
    "grobys_spy_0075": {
        "label": "Grobys (2011) low-threshold MS timing: SPY vs SHY, P(bull)<0.075 -> cash",
        "tickers": {"risk": "SPY", "cash": "SHY"},
        "fit_window_days": 1260,
        "prob_threshold": 0.925,
        "citation": (
            "Grobys, K. (2011) 'The less likely the better', JAFB 1(4): "
            "2-state MS on S&P 500, OOS Jan 2008-Dec 2010. Counterintuitive: "
            "LOW bull-probability thresholds (0.075, 0.050) optimal — "
            "P(bull)<0.075 -> risk-free. 69% invested, +34.35% total vs "
            "S&P -8.07%. Implemented as P(high-vol)>0.925 on our HMM."
        ),
    },
    "grobys_spy_0050": {
        "label": "Grobys (2011) low-threshold MS timing: SPY vs SHY, P(bull)<0.050 -> cash",
        "tickers": {"risk": "SPY", "cash": "SHY"},
        "fit_window_days": 1260,
        "prob_threshold": 0.95,
        "citation": (
            "Grobys (2011), JAFB 1(4). Stricter variant: P(bull)<0.050 -> "
            "cash. 88% invested, +6.01% total vs S&P -8.07% (2008-2010 OOS). "
            "Implemented as P(high-vol)>0.95."
        ),
    },
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Labeled proxy extension: cash leg SHY→VFISX (Vanguard
# Short-Term Treasury Fund, 1991; 1-5y Treasuries vs SHY's 1-3y — same
# short-Treasury exposure family, slightly longer duration band, so a
# labeled PROXY, not a same-index splice). The cash leg IS held (100%
# in high-vol months); the audit's method for this mode is the VFISX
# swap (not the DTB3 synthetic series — that rule covers BIL-held legs).
# Seam: VFISX first valid 1991-10-28; the _ext window starts 1997-11-28
# (SPY 1993-01-29 + 1260-trading-day HMM fit window). Measured overlap
# cost (total-return legs, 2002-07-30→2026-11-23): VFISX exceeds SHY by
# +0.18pp/yr CAGR, monthly-return corr 0.963. The high-vol probability
# cache (data/bulla_ms_phigh_SPY_1260.parquet) is shared with bulla_spy
# by design — probabilities depend only on SPY returns, not the cash
# leg. Original modes untouched. No PANEL_UNIVERSE needed: run() does
# not blanket-strip (month-ends come from rows where ANY ticker is
# valid; the runner's per-mode row scoping via the `tickers` attribute
# keeps SHY from binding the trim).
BULLA_MS_MODE_REGISTRY["bulla_spy_ext"] = {
    "label": "Bulla et al. (2010) Markov-switching vol timing: SPY vs VFISX [extended: SHY→VFISX proxy]",
    "tickers": {"risk": "SPY", "cash": "VFISX"},
    "fit_window_days": 1260,
    "prob_threshold": 0.5,
    "citation": (
        "Bulla, Mergner, Bulla, Sesboue & Chesneau (2010) 'Markov-switching "
        "Asset Allocation: Do Profitable Strategies Exist?', MPRA 21154: "
        "2-state MS on daily returns; low-vol regime -> stocks, high-vol "
        "regime -> cash. OOS: vol -41% avg, +18.5-201.6 bps excess after "
        "costs (US/Japan/Germany, 40y)."
    ),
}

MODE_REGISTRY = BULLA_MS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BullaMS": ["bulla_spy", "bulla_qqq", "grobys_spy_0075", "grobys_spy_0050", "bulla_spy_ext"]}


class BullaMS(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BullaMS":
        key = mode.lower()
        if key not in BULLA_MS_MODE_REGISTRY:
            raise ValueError(f"Unknown BullaMS mode: {mode}")
        cfg = BULLA_MS_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return BullaMS(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="bulla_spy", **kwargs):
        super().__init__(min_history_months=64, **kwargs)
        cfg = BULLA_MS_MODE_REGISTRY[mode]
        self.tickers = dict(tickers)
        self.mode = mode
        self.risk = self.tickers["risk"]
        self.cash = self.tickers["cash"]
        self.fit_window_days = int(cfg["fit_window_days"])
        self.prob_threshold = float(cfg["prob_threshold"])
        self.investable = []

    def run(self, S, initial_wealth=10000.0):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        S is the daily close-price panel; it must contain the risk leg
        and the cash leg.
        """
        taa_daily = S.sort_index()
        need = {self.risk, self.cash}
        missing = [t for t in need if t not in taa_daily.columns]
        if missing:
            raise ValueError(f"BullaMS: missing tickers in price panel: {missing}")
        logret = np.log(taa_daily[self.risk] / taa_daily[self.risk].shift(1))

        month_ends = month_end(taa_daily[taa_daily.notna().any(axis=1)], "last").index
        cols = [self.risk, self.cash]
        # Cache the expensive part (HMM fits -> high-vol probabilities).
        # Weights are computed from the mode's threshold at runtime, so all
        # thresholds share one probability cache per risk ticker + window.
        # Cached months are reused; only months missing from the cache are
        # fit, so a longer/fresher price panel never silently drops signals.
        prob_cache = os.path.join(DATA, f"bulla_ms_phigh_{self.risk}_{self.fit_window_days}.parquet")
        p_hi = pd.Series(np.nan, index=month_ends)
        _cached = pd.Series(dtype=float)
        if os.path.exists(prob_cache):
            try:
                _cached = pd.read_parquet(prob_cache)["p_high"]
                p_hi.update(_cached)
            except Exception as e:
                logger.warning(
                    f"[bulla_ms] corrupt probability cache {os.path.basename(prob_cache)} ignored ({e}); refitting"
                )
        # Warm-start EM from the previous month's fit: the 5y window
        # shifts by only ~21 days per month, so parameters barely move.
        prev_init = None
        for me in month_ends:
            if pd.notna(p_hi.get(me)):
                continue  # reuse cached probability
            hist = logret.loc[:me].dropna().iloc[-self.fit_window_days :]
            if len(hist) < self.fit_window_days:
                continue  # no signal until 5y of daily history
            X = hist.values.reshape(-1, 1) * 100.0  # scale for numerics
            if prev_init is None:
                fit = fit_gaussian_hmm(X, n_states=2, n_restarts=3, seed=42)
            else:
                fit = fit_gaussian_hmm(X, n_states=2, init=prev_init)
            prev_init = {k: fit[k] for k in ("pi", "A", "means", "covs")}
            # high-vol state = larger fitted variance
            vols = np.array([fit["covs"][k][0, 0] for k in range(2)])
            hi_state = int(np.argmax(vols))
            filt = forward_filter(X, fit["pi"], fit["A"], fit["means"], fit["covs"])
            p_hi.loc[me] = float(filt[-1, hi_state])
        # Merge with previously cached months (never shrink the cache when
        # the passed panel is shorter than the cached history).
        _merged = pd.concat([_cached.dropna(), p_hi.dropna()])
        _merged = _merged[~_merged.index.duplicated(keep="last")].sort_index()
        _merged.to_frame("p_high").to_parquet(prob_cache)
        self._highvol_prob = p_hi.dropna().to_dict()
        # Weights from this mode's threshold (cheap)
        Bm = pd.DataFrame(0.0, index=month_ends, columns=cols)
        for me in month_ends:
            if pd.isna(p_hi.get(me)):
                continue
            if p_hi.loc[me] > self.prob_threshold:
                Bm.loc[me, self.cash] = 1.0
            else:
                Bm.loc[me, self.risk] = 1.0
        self.investable = cols

        X_d = taa_daily.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = Bm.reindex(taa_daily.index, method="ffill").fillna(0.0)
        # Start the backtest at the first signal date — no flat pre-history
        # (per the no-zero-filling rule: no weights before data supports them)
        first_ok = Bm[Bm.sum(axis=1) > 0].index.min()
        if pd.notna(first_ok):
            X_d = X_d.loc[X_d.index >= first_ok]
            B_d = B_d.loc[B_d.index >= first_ok]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.highvol_prob = pd.Series(self._highvol_prob)
        return res


from taa_common.metrics import stats_9abae25 as _stats

if __name__ == "__main__":
    taa_daily = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    rows = []
    for mode in BULLA_MS_MODE_REGISTRY:
        print(f"Running {mode} (monthly HMM refits — this takes a few minutes)...")
        algo = BullaMS.from_registry(mode)
        res = algo.run(taa_daily)
        cagr, sharpe, dd, d0, d1 = _stats(res)
        print(f"{mode}: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={dd:.2%} [{d0} -> {d1}]")
        rows.append({"mode": mode, "cagr": cagr, "sharpe": sharpe, "maxdd": dd, "start": str(d0), "end": str(d1)})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "bulla_ms_validation.csv"), index=False)
    print("wrote data/bulla_ms_validation.csv")
