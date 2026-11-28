#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optimal Trend-Following Portfolios — Valeyre (2022, JOIS 2024) 4-component
decomposition.

SOURCE:
  - Paper: Sebastien Valeyre, "Optimal trend following portfolios",
    arXiv:2201.06635 [q-fin.PM] (Jan 2022); Journal of Investment Strategies
    2024, 12(3). DOI 10.21314/JOIS.2023.008.
  - Replication status: LABELED RECONSTRUCTION. The paper's theory is
    implemented from the open arXiv text, but the empirical setting is
    heavily adapted (see deviations). There is no way to verify against the
    paper's futures universe, so our numbers stand alone.
  - What the paper derives: under a Gaussian autocorrelation model for
    returns (drift mu = risk premia, trend covariance C_xi), the
    Sharpe-optimal trend-following portfolio decomposes into four basic
    portfolios, each optimal under a specific assumption on the covariance
    matrix of trends:
      (1) RP  (risk parity):      Pi ~ C^{-1} Sigma 1        [drift only]
      (2) NM  (naive Markowitz):  Pi ~ C^{-1} s              [C_xi ~ C]
      (3) ARP (agnostic risk parity):
                                  Pi ~ Sigma^{-1} Ctilde^{-1/2} Sigma^{-1} s
                                  [trend concentrated on one UNKNOWN factor]
      (4) ToRP (trend on risk parity):
                                  Pi ~ ((Sigma 1)' C^{-1} s) * (C^{-1} Sigma 1)
                                  [trend concentrated on the KNOWN RP factor]
    where s is the EMA(eta=1/100) trend signal on volatility-resized returns,
    C = Sigma Ctilde Sigma is the return covariance, and Ctilde its
    correlation matrix. The optimal portfolio is a linear combination of the
    four; the paper's empirical optimum (47 futures, 1993-2020, daily, no
    costs) is 19.5% ARP + 51% RP + 30% ToRP -> Sharpe 1.37 (component
    Sharpes: RP 1.24-1.32, ToRP 1.13-1.19, ARP 0.75-0.76, NM 0.51-0.52;
    ARP+ToRP-only optimum 28%/72% -> 1.18; robust compromise 75%/25%).
  - What we implemented: mode `opttrend` = the paper's optimal blend
    0.195*ARP + 0.51*RP + 0.30*ToRP, each leg normalized to unit gross
    exposure before blending, final portfolio re-normalized to gross 1.0.
    Signals are month-end (library Convention A); components are long-short
    (paper short, no borrow costs).
  - Our deviations (all labeled): (a) universe: 47 global futures ->
    10 liquid ETF proxies (SPY/VEA/EEM equity, TLT/IEF bonds, HYG credit,
    GLD gold, DBC commodities, VNQ REIT, UUP USD) — the futures history is
    not available to us; (b) daily rebalance -> MONTHLY rebalance at
    month-end (library convention); the EMA(1/100) signal and EMA(1/750)
    covariance are still estimated on daily/weekly data, causally;
    (c) the paper's rotational-invariant covariance cleaner ->
    Ledoit-Wolf shrinkage on trailing 260 weeks of vol-normalized returns
    (labeled proxy); (d) the blend uses the paper's optimal 19.5/51/30
    weights; NM (naive Markowitz) is computed for diagnostics but excluded
    from the blend exactly as in the paper's optimum; (e) each leg is
    vol-scaled to unit gross exposure rather than the paper's equal
    conditional-volatility targeting — same spirit, investable units.
  - PAPER-CHECK FIXED (2026-11-17, verdict batch E2; flagged
    2026-11-14 against arXiv:2201.06635): the ToRP/NM formulas were
    missing an inner vol-normalization. The paper's s is the EMA signal
    on volatility-resized returns (§2.1 fn 1, eq 6) and
    C = Sigma*Ctilde*Sigma (eq 17), so NM eq (14) Pi ~ C^-1 s expands to
    (Ctilde^-1 (s/sig))/sig, and the ToRP scalar eq (26)
    ((Sigma 1)' C^-1 s) expands to 1' Ctilde^-1 (s/sig). The code now
    computes nm = (Cinv @ (s_vol/sig))/sig and
    a = one @ Cinv @ (s_vol/sig). ARP (eq 25) and RP (eq 13) already
    matched the paper. NM is diagnostic-only (excluded from the blend),
    so its correction has NO effect on the opttrend mode; the ToRP
    scalar enters the 30% ToRP leg through its SIGN (legs are
    gross-normalized before blending). Measured effect (runner trial,
    Nov-13-vintage panel, 2011-05-31 -> 2026-11-13): CAGR 4.33% ->
    4.11%, Sharpe 1.22 -> 1.13, MaxDD -6.48% -> -7.22% — the
    paper-faithful form is slightly WORSE on our ETF adaptation; the
    fix is kept per the paper-results rule (fix toward the paper,
    disclose the cost). The same fix batch also wired the FX proxy
    through the registry "fx" ticker role (was a hardcoded "UUP"
    literal in _compute_monthly_weights; no behavior change).
  - Execution accounting (fixed 2026-11-14, #177 pattern): this file
    has no separate open-price engine — the honest return IS the
    single-shift close-to-close return (B.shift(1)*(X-1)).sum() on the
    monthly weights. Two gaps existed: (1) no equity_net was defined,
    so nothing stated the honest equity; (2) standalone main() read
    the RAW taa_prices panel while the runner loads it forward-filled
    (data_loader forced-local mode returns prices.ffill(); holidays
    carry the last close), drops weekend rows, and trims to the common
    valid period — so main() printed 3.98% / 1.03 / -5.00% while the
    runner printed 4.33% / 1.22 / -6.48% (fresh panel). The standalone
    path now replicates the runner's panel construction exactly, and
    the exact honest daily return is encoded into X (fill-aware X)
    with res.equity_net set. Verified: standalone on the runner panel
    reproduces the runner's stored equity curve to machine precision
    (max daily-return difference 0.0). Runner numbers are unchanged
    by either change; main() now agrees with the runner.

ALGORITHM INTUITION:
  Trend-following profits come from autocorrelated "trend shocks", but the
  covariance of those shocks is unobservable. Valeyre's trick: instead of
  estimating it, note that three canonical assumptions about it make three
  famous portfolios optimal — naive Markowitz (trends spread like returns),
  agnostic risk parity (trends concentrated on one unknown herding factor),
  trend-on-risk-parity (trends concentrated on the risk-parity factor) —
  plus a risk-parity drift leg for the risk premia. The optimal portfolio is
  then just a mix of these four. Empirically the risk-premia leg (RP) does
  most of the work and the trend legs add diversification; ARP is the most
  decorrelated from RP, ToRP the strongest pure-trend leg.

WHEN IT WORKS:
  In the paper's backtest the blend's Sharpe (1.37) beats every component
  because RP harvests the multi-asset risk premium while ARP/ToRP add
  crisis-alpha-style trend diversification (ToRP loads the intermediate
  eigenmodes, ARP equalizes risk across all eigenmodes). Works when trends
  are broad/cross-asset (herding on the market factor) rather than
  idiosyncratic.
  [paper-observed on futures; ETF behavior measured standalone]

WHEN IT DOESN'T:
  The paper is explicit that the optimal weights "are not so robust and are
  very sensitive to the estimation of the Sharpe ratio of each strategy".
  NM is weak (0.51) because its optimality assumption (trends on small
  eigenvectors) is unrealistic; ToRP has a shorter holding period and higher
  market impact; RP is "very sensitive to the estimation of the correlation
  matrix" — poor cleaning produces fictitious long-short positions. In our
  monthly ETF adaptation, expect the RP leg to dominate and the monthly
  cadence to blunt the faster ToRP dynamics.
  [paper-observed + inferred for our adaptation]

PAPER-UNIQUE ITEMS:
  - Signal: causal EMA(eta=1/100) on daily volatility-resized returns
    (paper eq. 27); vol via causal EMA(1/100) of squared daily returns.
  - Correlation: trailing 260 weeks of vol-normalized weekly returns ->
    Ledoit-Wolf shrinkage (labeled stand-in for the paper's rotationally
    invariant cleaner).
  - Four legs exactly per paper eqs. 12/13 (RP), 14 (NM), 25 (ARP), 26
    (ToRP); blend weights 0.195/0.51/0.30 = the paper's empirical optimum.
  - 10-ETF cross-asset proxy universe (labeled); monthly month-end signals,
    next-trading-day execution (Convention A, no pre-shift inside).
  - Prices: data/taa_prices.csv daily closes.
  - Optimizer-failure contract (issue #25, QF-03): a failed month leaves its
    B row NaN so the forward-fill carries the prior month's weights — never a
    silent all-cash month. Failures are counted (res.opt_failures /
    res.opt_failure_dates); the run raises if the first rebalance fails or
    >25% of rebalances fail (OPT_FAIL_MAX_RATE).
  - Execution accounting (#177 pattern, 2026-11-14): the honest return is
    the single-shift close-to-close return on the monthly weights; the
    EXACT honest daily return is encoded uniformly into X (fill-aware X)
    and res.equity_net carries the honest equity. Long-short note: the
    blend is gross-1 normalized, so the net weight sum varies (observed
    0.29..1.00, never negative); the encoding divides by the net sum, so
    it uses an |w_sum| > 1e-12 guard (the long-only w_sum > 1e-12 guard
    would misfire on a negative-net day). Days with |net| <= 1e-12 and
    non-zero honest return are counted in n_cash_mismatch_days (none
    observed).
  - PAPER-CHECK FIXED (2026-11-17, see SOURCE): NM and the ToRP scalar
    now carry the inner vol-normalization of paper eqs (14)/(26).
    NM is diagnostic-only; the
    ToRP scalar affects the 30% ToRP leg.
  - Panel contract: DEFAULT trim to the common valid period, applied
    both by the runner (via Algo.prepare_panel) and by the standalone
    path — which additionally replicates the runner's loader
    (forward-fill, then drop weekend rows) before trimming; before
    2026-11-14 the standalone path used the raw panel and main()
    disagreed with the runner (3.98% vs 4.33%). NOTE: a freshness
    top-up can leave some columns un-filled in the runner's panel, so
    a run that tops up may print slightly different figures (observed
    4.3342%/-6.4206% vs 4.3287%/-6.4787% fresh) — runner-level quirk,
    not this file's.

DRAWDOWN ANATOMY:
  - Episode: May-Oct 2013 (observed). MaxDD -4.66% (trough 2013-10-09);
    worst month 2013-05 (-2.26%, the "taper tantrum" bond selloff). The
    51% RP leg is structurally long duration via IEF/TLT, so a rate shock
    hits the blend's core directly; the trend legs (ARP/ToRP) were too
    slow at monthly cadence to offset.
    Cause: rates shock.
    Mechanism: RP leg harvests the bond risk premium and therefore wears
    duration risk; monthly EMA signals flip late.
    Lesson: the blend's diversification is cross-sectional (ARP vs RP),
    not a rates hedge — expect drawdowns exactly when bonds and the USD
    sell off together.
    [observed 2011-2026 backtest]
  - Episode: Mar 2026 (-2.19% month), Nov 2016 (-1.86%), Feb 2018 (-1.26%)
    (observed). Short whipsaw months: fast reversals in rates/FX against
    the EMA(1/100) signal; the monthly rebalance holds the wrong tilt for
    the full month.
    [observed 2011-2026 backtest]
  - Episode: [to be observed]
    [to be observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "opttrend") — DO NOT EDIT
    (maintained by the map tooling).
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/opttrend_validation.csv (written by __main__)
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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "GLD",
        "HYG",
        "IEF",
        "SPY",
        "TLT",
        "UUP",
        "VEA",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["opttrend_validation.csv", "taa_prices.csv"],
}

logger = logging.getLogger(__name__)

# QF-03: optimizer-failure contract. A failed month is marked NaN so the
# forward-fill in run_daily_direct carries the prior month's weights —
# never a silent all-cash month. Failures are counted; the run raises if
# the first attempted rebalance fails (no prior weights exist) or if more
# than this share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# OPTTREND MODE REGISTRY
# ============================================================
OPTTREND_MODE_REGISTRY = {
    "opttrend": {
        "label": "Valeyre optimal TF: 19.5% ARP + 51% RP + 30% ToRP (arXiv:2201.06635, ETF proxies, monthly)",
        "tickers": {"cash": "BIL", "fx": "UUP"},
        "universe": ["SPY", "VEA", "EEM", "TLT", "IEF", "HYG", "GLD", "DBC", "VNQ", "UUP"],
        "w_arp": 0.195,
        "w_rp": 0.51,
        "w_torp": 0.30,
        "eta": 0.01,  # signal EMA rate (paper: 1/100 daily)
        "lw_weeks": 260,  # Ledoit-Wolf window on weekly normalized returns
        "citation": (
            "Valeyre (2022) arXiv:2201.06635 / JOIS 2024: optimal TF "
            "portfolio = linear combination of RP, naive Markowitz, "
            "agnostic risk parity, trend-on-risk-parity; empirical optimum "
            "19.5%/51%/30% (ARP/RP/ToRP) -> Sharpe 1.37 on 47 futures "
            "1993-2020. Rebuilt here on 10 ETF proxies, monthly signals."
        ),
    },
}

MODE_REGISTRY = OPTTREND_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OptimalTrend": ["opttrend"]}


def _gross1(w):
    g = np.abs(w).sum()
    if not np.isfinite(g) or g < 1e-12:
        return None
    return w / g


class OptimalTrend(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OptimalTrend":
        key = mode.lower()
        if key not in OPTTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown opttrend mode: {mode}")
        cfg = OPTTREND_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return OptimalTrend(
            tickers=tickers,
            mode=key,
            universe=kwargs.pop("universe", cfg["universe"]),
            w_arp=kwargs.pop("w_arp", cfg["w_arp"]),
            w_rp=kwargs.pop("w_rp", cfg["w_rp"]),
            w_torp=kwargs.pop("w_torp", cfg["w_torp"]),
            eta=kwargs.pop("eta", cfg["eta"]),
            lw_weeks=kwargs.pop("lw_weeks", cfg["lw_weeks"]),
            **kwargs,
        )

    def __init__(
        self,
        tickers,
        mode="opttrend",
        universe=None,
        w_arp=0.195,
        w_rp=0.51,
        w_torp=0.30,
        eta=0.01,
        lw_weeks=260,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.universe = list(universe)
        self.w_arp, self.w_rp, self.w_torp = w_arp, w_rp, w_torp
        self.eta = eta
        self.lw_weeks = lw_weeks
        self.cash = self.tickers["cash"]
        self.fx = self.tickers.get("fx", "UUP")
        self.investable = []

    # ---- component legs (paper eqs. 13/14/25/26, vol-normalized form) ----
    # Paper: mu_i = sigma_i for stock/bond indices, mu_i = 0 for FX
    # (FX is a "completely neutral investment"); the ToRP factor direction
    # 1 is likewise 1 for non-FX, 0 for FX. The FX proxy is the registry
    # "fx" ticker role (UUP).
    @staticmethod
    def _legs(Cinv, Cinv_sqrt, sig, s_vol, one, mu):
        # RP:  C^{-1} mu
        rp = (Cinv @ (mu / sig)) / sig
        # NM:  C^{-1} s
        # FIXED (2026-11-17, verdict batch E2): with s the signal on
        # volatility-resized returns and C = Sigma*Ctilde*Sigma, eq (14)
        # C^-1 s expands to (Cinv @ (s_vol/sig))/sig — the inner /sig was
        # missing before (OPEN PAPER-CHECK 2026-11-14, arXiv:2201.06635).
        # Diagnostic-only (excluded from the blend).
        nm = (Cinv @ (s_vol / sig)) / sig
        # ARP: Sigma^{-1} Ctilde^{-1/2} Sigma^{-1} s
        arp = (Cinv_sqrt @ (s_vol / sig)) / sig
        # ToRP: ((Sigma 1)' C^{-1} s) * (C^{-1} Sigma 1)
        # FIXED (2026-11-17, verdict batch E2): the scalar eq (26)
        # expands to one @ Cinv @ (s_vol/sig) — the inner /sig was
        # missing before. The vector part (Cinv @ one)/sig already
        # matched the paper. The scalar enters the 30% ToRP leg through
        # its sign (legs are gross-normalized before blending).
        a = float(one @ Cinv @ (s_vol / sig))
        torp = a * (Cinv @ one) / sig
        return rp, nm, arp, torp

    def _compute_monthly_weights(self, px_daily):
        uni = [t for t in self.universe if t in px_daily.columns]
        px = px_daily[uni].dropna(how="all").sort_index()
        # common history: all ETFs must be present
        start = max(px[c].dropna().index.min() for c in uni)
        px = px.loc[start:]
        rets = px.pct_change(fill_method=None)

        eta = self.eta
        var = (rets**2).ewm(alpha=eta, adjust=False).mean()
        sig = np.sqrt(var)  # causal vol
        s_vol = rets.div(sig).ewm(alpha=eta, adjust=False).mean()  # signal

        # weekly vol-normalized returns for the correlation estimate
        px_w = px.resample("W-FRI").last()
        rw = px_w.pct_change(fill_method=None)
        sig_w = sig.reindex(rw.index).ffill()
        rn = rw.div(sig_w)

        td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        cols = uni + [self.cash]
        B = pd.DataFrame(0.0, index=td, columns=cols)
        self.investable = cols
        # FX proxy gets zero drift and zero factor loading (paper rule)
        is_fx = np.array([t == self.fx for t in uni], dtype=float)
        one = np.ones(len(uni)) * (1.0 - is_fx)

        from sklearn.covariance import LedoitWolf

        first = None
        # QF-03: optimizer failures are counted and explicit (see
        # OPT_FAIL_MAX_RATE). A failed month is marked NaN so the
        # forward-fill in run_daily_direct carries the prior month's
        # weights — never a silent all-cash month.
        attempts = 0
        failures = []

        def _fail(rdate, why):
            failures.append(rdate)
            if first is None:
                raise RuntimeError(
                    f"[opttrend] optimizer failed on the first attempted rebalance "
                    f"({rdate.date()}) ({why}); no prior weights to carry (QF-03)"
                )
            logger.warning(f"[opttrend] optimizer failed for {rdate.date()} ({why}); carrying prior weights (counted)")
            B.loc[rdate] = np.nan

        for rdate in td:
            hist = rn.loc[:rdate].dropna(how="all").iloc[-self.lw_weeks :]
            if len(hist) < 200:
                continue  # warmup / data gate — not an optimizer failure
            sv = s_vol.loc[:rdate].iloc[-1].to_numpy(dtype=float)
            sg = sig.loc[:rdate].iloc[-1].to_numpy(dtype=float)
            if not (np.isfinite(sv).all() and np.isfinite(sg).all() and (sg > 0).all()):
                continue  # data gate — not an optimizer failure
            hh = hist.dropna(axis=1)
            if hh.shape[1] < len(uni):
                continue  # data gate — not an optimizer failure
            attempts += 1
            try:
                cov = LedoitWolf().fit(hh.to_numpy()).covariance_
            except Exception as e:  # noqa: BLE001 - counted failure, see _fail
                _fail(rdate, f"LedoitWolf fit failed ({e})")
                continue
            d = np.sqrt(np.clip(np.diag(cov), 1e-12, None))
            Ctilde = cov / np.outer(d, d)
            Ctilde = (Ctilde + Ctilde.T) / 2
            try:
                Cinv = np.linalg.inv(Ctilde + 1e-6 * np.eye(len(uni)))
                w_, V = np.linalg.eigh(Ctilde)
                Cinv_sqrt = (V / np.sqrt(np.clip(w_, 1e-12, None))) @ V.T
            except np.linalg.LinAlgError as e:
                _fail(rdate, f"matrix inversion failed ({e})")
                continue
            rp, nm, arp, torp = self._legs(Cinv, Cinv_sqrt, sg, sv, one, mu=sg * (1.0 - is_fx))
            legs = {"rp": rp, "arp": arp, "torp": torp}
            if any(_gross1(v) is None for v in legs.values()):
                _fail(rdate, "a leg produced no usable weights (degenerate gross exposure)")
                continue
            w = (
                self.w_rp * _gross1(legs["rp"])
                + self.w_arp * _gross1(legs["arp"])
                + self.w_torp * _gross1(legs["torp"])
            )
            w = _gross1(w)
            if w is None:
                _fail(rdate, "blended weights degenerate (zero gross exposure)")
                continue
            if first is None:
                first = rdate
            for t, x in zip(uni, w, strict=False):
                B.loc[rdate, t] = x

        if failures:
            logger.warning(
                f"[opttrend] optimizer failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed months carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[opttrend] optimizer failed on {len(failures)}/{attempts} rebalances "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-03"
                )
        self._opt_failures = failures
        self._opt_attempts = attempts

        if first is not None:
            B = B.loc[first:]
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px = prices_daily
        else:
            px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
            # Standalone path replicates the runner's panel construction
            # exactly, otherwise main() validates a different panel than
            # the runner runs. The runner loads taa_prices via
            # data_loader.load_prices_with_fallback(force_local=True),
            # which returns prices.ffill() (holidays carry the last
            # close), then drops weekend rows, then Algo.prepare_panel
            # trims to the common valid period. Fixed 2026-11-14: the
            # raw panel let NaN rows propagate through the EMA/vol
            # estimates and skip months, so main() printed 3.98% while
            # the runner printed 4.33%. Restrict to the strategy's own
            # columns first — prepare_panel on the full 237-column panel
            # would trim to the common period of every ticker.
            # NOTE (runner-level quirk, not this file's): a freshness
            # top-up joins raw (un-filled) series for topped-up tickers,
            # so a run that tops up can see holiday-NaN rows and drop
            # them in prepare_panel — the first worktree trial printed
            # 4.3342%/-6.4206% that way vs 4.3287%/-6.4787% fresh.
            cols = [t for t in list(self.universe) + [self.cash] if t in px.columns]
            px = px[cols].ffill()
            px = px[px.index.dayofweek < 5]
            px = self.prepare_panel(px)
        B_m = self._compute_monthly_weights(px)
        px = px.loc[B_m.index.min() :].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        # Fill-aware X (#177 pattern, fixed 2026-11-14): the honest return
        # here IS the single-shift close-to-close return on the monthly
        # weights (no separate open-price engine exists for this file).
        # Encode the EXACT honest daily return R[d] uniformly into X_d[d]
        # so the runner's (B.shift(1)*(X-1)) reproduces the honest equity
        # to machine precision, and state the honest equity explicitly in
        # res.equity_net. Long-short note: the blend is gross-1
        # normalized, so the net weight sum varies (observed 0.29..1.00);
        # divide by the net sum whenever |w_sum| > 1e-12 — the guard is on
        # |w_sum|, not w_sum, because a negative-net day would otherwise
        # be misreported as a cash mismatch.
        honest_rets = (B_d.shift(1) * (X_d - 1.0)).sum(axis=1).fillna(0.0)
        equity_net = (1.0 + honest_rets).cumprod() * initial_wealth
        honest_rets = equity_net.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in X_d.index:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # |net| ~ 0 so the runner records ~0, but the honest
                # return is non-zero. Cannot be encoded with ~zero net
                # weights; the runner will miss it. (Rare; none observed.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[equity_net.index], B_d.loc[equity_net.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(getattr(self, "_opt_failures", []))
        res.opt_failure_dates = [d.date() for d in getattr(self, "_opt_failures", [])]
        # True execution: monthly month-end signals, positions earn from
        # the next trading day's close-to-close return; the ETF panel has
        # no opens, so there is no open-price engine here (unlike sts).
        res.execution = "next-close (opens:=closes; ETF panel has no opens)"
        res.equity_net = equity_net
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in OPTTREND_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = OptimalTrend.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "opttrend_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print(
        "Note: paper's Sharpe 1.37 is 47 futures / daily / 1993-2020; "
        "ours is 10 ETF proxies / monthly and stands alone as a labeled "
        "reconstruction."
    )


if __name__ == "__main__":
    main()
