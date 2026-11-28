#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TREND-FOLLOWING BETA — clean replication (Braun, Hoffstein & Jablecki 2025).

SOURCE:
  - Paper: Braun, Hoffstein & Jablecki, "In Pursuit of Trend-Following
    Beta: The Promise and Pitfalls of Replication", Journal of Alternative
    Investments 27(4), Spring 2025 (SSRN 4990063, posted Dec 2024).
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4990063
  - Status: LABELED RECONSTRUCTION of the paper's baseline concept. The
    paper's exact ensemble specification (lookbacks, weighting, vol
    target) is not recoverable from the abstract/open metadata, and the
    full text is paywalled — so the parameters below are OUR transparent
    spec of what the paper describes in words: "an ensemble of generic
    trend-following strategies" as the idealized replication vehicle for
    trend-following beta (their live-fund test used the BarclayHedge
    BTOP50 index with regularized regression; we replicate the idealized
    ensemble leg, not the regression leg). Do not attribute our numbers
    to the paper.
  - What we implemented: a simple, transparent multi-asset time-series
    momentum ensemble (4 speeds, vol-scaled, lagged 10% vol target) with
    the paper's three replication pitfalls implemented as VALIDATED
    GUARDS (see below), plus gross-vs-fee-drag reporting (the paper's
    fee-savings-vs-skill-leakage trade-off).
  - Validation: no published baseline figures recoverable; we sanity-
    check against live managed-futures ETFs in the repo panel (DBMF,
    KMLM) as a "beta check", not a replication claim.
    Measured 2026-10-13: tfbeta 4.83% CAGR / 0.42 Sharpe / -34.08% MaxDD
    (2007-06-01 -> 2026-10-13, next-close, 2bps); fee-adjusted (1%/yr
    drag) 3.90%. G1 no-lookahead self-test: PASS. Beta check:
    corr 0.36 vs DBMF (tfbeta 10.76% vs DBMF 9.97%, 2019-05-10 ->
    2026-10-13); corr 0.30 vs KMLM (12.51% vs 7.30%, 2020-12-04 ->
    2026-10-13).
  - 2026-10-13: built as a labeled reconstruction at the build spec's
    direction.

THE PAPER'S THREE PITFALLS, IMPLEMENTED AS GUARDS:
  G1. Lookahead in vol estimation. Vol-scaled trend systems are the
      classic place where future data leaks in (vol window that includes
      the signal month, or full-sample standardization). Guard: every
      volatility estimate used for position sizing is computed on data
      strictly <= the signal month-end T. A no-lookahead SELF-TEST runs
      in main(): weights recomputed on data truncated at a mid-sample cut
      must be identical to full-sample weights for all dates <= cut.
  G2. Survivorship in futures rolls. Academic CTA replication often uses
      continuous futures histories stitched with back-adjustment choices
      that bake in survivorship/selection. Guard: we use only ETF total-
      return proxies with their ACTUAL listing dates — no synthetic
      pre-inception histories, no backfilled rolls. Assets phase in when
      they have enough history; the backtest simply starts later.
  G3. Fee drag. The paper's central trade-off: replication saves fees but
      leaks skill; naive gross figures overstate the case. Guard: the
      engine charges 2bps half-turnover on every trade, and we report an
      additional fee-drag line (1%/yr management-fee assumption,
      documented) so the reader sees gross -> net-of-trading -> fee-
      adjusted. No short rebate anywhere (shared engine convention).

RULES (mode: tfbeta — the paper's recommended clean baseline):
  Universe (multi-asset ETF proxies): SPY, VEA, VWO (equities); TLT, IEF
      (rates); DBC, GLD (commodities); FXE, FXY (currencies). Cash: BIL.
  At each month-end T (all inputs use prices <= T):
    For each speed in {1m, 3m, 6m, 12m-skip-1m} (trading-day equivalents
    21/63/126/252d; the 12m sleeve uses the standard 12-1 construction):
      sig_i = sign(ret(i) - ret(BIL))               # time-series momentum
      vol_i = trailing-63d annualized vol of i, window ending at T
              (G1 guard), floored at 5% ann.; assets with <63d of
              history (non-finite vol) are excluded, never admitted at
              the floor.
      raw_i = sig_i / vol_i
      sleeve weights w_i^s = raw_i / sum(|raw|)  # unit-gross per sleeve
    Portfolio = equal-weight average of the 4 sleeves (the "ensemble of
    generic trend-following strategies"), then normalized for the shared
    execution engine: two-sided months -> dollar-neutral +/-0.5 legs;
    one-sided months -> unit net in the signal direction (gross stays 1.0;
    without this the engine's unit-net normalization would lever small-net
    months ~1/|net|x).
    Vol target: the raw ensemble's daily returns are scaled to a 10%
    annualized target using a LAGGED trailing-252d vol estimate (strictly
    historical, capped to [0.5x, 2.0x]) — the standard CTA-beta vol
    target, with the G1 guard applying to the target as well.
  Monthly month-end signals; execution via stock_pit.execute_next_open
  with opens := closes (ETF panel has no opens), i.e. next-close execution
  under Convention A (signals are NOT pre-shifted inside). The shared
  engine normalizes each month's signed book to unit NET exposure
  (documented engine convention); relative positions come from the
  vol-scaled ensemble.

ASSUMPTIONS (flagged):
  - A1: ETF total-return proxies stand in for futures; no term-structure
    or roll modeling. This deliberately avoids the paper's G2 pitfall at
    the cost of missing genuine roll effects.
  - A2: speeds {21, 63, 126, 252-21} and the 10% vol target are OUR spec
    of "generic trend-following strategies", not the paper's parameters.
  - A3: 1%/yr fee-drag line is a stylized CTA-fee assumption (the paper's
    point is fee savings vs managers; our line quantifies it, it does not
    measure any real manager's fee).
  - A4: the DBMF/KMLM comparison is a sanity check on live managed-
    futures ETFs (short history: DBMF from 2019), not a BTOP50 replication.

ALGORITHM INTUITION:
  Trend-following beta is the common return stream underneath CTA
  managers: be long what has been going up, short what has been going
  down, across many markets, sized by inverse volatility so no single
  market dominates. Averaging four speeds (1m/3m/6m/12-1) smooths the
  whipsaw of any single lookback — that ensemble average IS the
  replicable beta; everything else a manager adds is either skill or
  noise. The paper's contribution is showing that this beta can be
  captured cheaply and transparently, provided the replication avoids the
  three pitfalls — which is exactly what the guards above enforce.

WHEN IT WORKS:
  Sustained multi-asset trends with low correlation across markets —
  the ensemble diversifies across speeds and markets, so it works when
  several complexes trend at once (2022: short bonds, long energy,
  long dollar). Vol-scaling keeps any single blow-up from dominating.

WHEN IT DOESN'T:
  Trendless chop and sharp V-reversals (Mar 2020, late 2018): every speed
  is long into the reversal and the vol target scales UP into the spike
  only after the fact. Crowded CTA unwinds hurt precisely because the
  beta is what everyone holds. Fee drag matters most in flat years when
  gross returns are near zero.

PAPER-UNIQUE ITEMS:
  - Four-speed time-series-momentum ensemble as the replication vehicle
    (paper's idealized baseline concept; speeds {1m, 3m, 6m, 12-1} are
    our spec, measured on month-end closes).
  - G1/G2/G3 implemented as validated guards: lagged-only vol windows +
    a no-lookahead self-test; ETF proxies with real listing dates and no
    backfilled histories; 2bps turnover costs plus a reported 1%/yr
    fee-drag line.
  - Vol target 10% ann. via lagged trailing-252d estimate, capped
    [0.5x, 2.0x].
  - Engine-compatibility normalization (documented): the shared engine
    normalizes non-neutral books to unit net, which would lever small-net
    months ~1/|net|x; we normalize first — two-sided months to
    dollar-neutral +/-0.5 legs, one-sided months to unit net (gross 1.0)
    — so gross exposure stays bounded and explicit.
  - Beta sanity check vs live managed-futures ETFs (DBMF/KMLM) in the
    validation output — correlation and common-window CAGR, not a claim.
  - Execution accounting (fixed 2026-11-14 per #177): the honest equity
    is the vol-target-scaled, costed series (not the raw engine output).
    The runner-facing X_d encodes the EXACT honest daily return into
    X_d so the library runner's (B.shift(1)*(X-1)) reproduces the
    simulated equity to machine precision. Uniform encoding on
    one-sided/cash months; on dollar-neutral months (net exposure 0,
    ~85% of days) a uniform X contributes exactly 0 to the runner's
    weighted sum, so the minimum-norm B-proportional encoding
    X_i = 1 + R*b_i/sum(b_j^2) is used instead — same issue class as
    #165 (nr7 fill-aware X), generalized for a zero-net book.

DRAWDOWN ANATOMY (observed, validation run 2026-10-13,
2007-06-01 -> 2026-10-13, next-close, 2bps, lagged 10% vol target):
  - Episode: peak 2015-01-30 -> trough 2016-11-11, -34.08%,
    recovered 2022-03-04 (6+ years to new highs). Cause: trendless chop
    2015-2016 (post-QE whipsaw, China deval, Brexit) — all four speeds
    whipsawed simultaneously. Mechanism: with no sustained trends the
    sign-based sleeves flip monthly; the lagged vol target scales UP
    exposure after volatility has already spiked, compounding the chop.
    Lesson: generic trend beta's worst enemy is not the crash (it usually
    catches the big move) but the multi-year trendless grind; the vol
    target helps in trends and hurts in chop. [observed]
  - Episode: peak 2022-06-13 -> trough 2022-10-20, -19%,
    recovered 2024-02-29. Cause: 2022's clean trends (short bonds, long
    energy/dollar) reversed violently in Q4 bear-market rallies.
    Mechanism: every speed was positioned for the YTD trend and got
    caught by the V-reversal. Lesson: the ensemble diversifies across
    speeds, not across reversal risk. [observed]
  - Episode: peak 2013-12-31 -> trough 2014-08-06, -17%,
    recovered 2014-12-18. Cause: 2014 chop (taper tantrum aftershocks,
    oil collapse starting). Same whipsaw mechanism on a smaller scale.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "tfbeta")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/tfbeta_validation.csv (written by __main__)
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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "DBMF",
        "FXE",
        "FXY",
        "GLD",
        "IEF",
        "KMLM",
        "SPY",
        "TLT",
        "VEA",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "tfbeta_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

UNIVERSE = ["SPY", "VEA", "VWO", "TLT", "IEF", "DBC", "GLD", "FXE", "FXY"]
CASH = "BIL"

SPEEDS = [21, 63, 126, 252]  # trading days; 252 skips the last 21d
VOL_WIN = 63  # trailing window for position vol (ends at T)
TARGET_VOL = 0.10  # annualized vol target (lagged estimate)
VOL_FLOOR = 0.05  # annualized vol floor per asset
TARGET_WIN = 252  # trailing window for the vol target (ends at T)
SCALE_CAP = (0.5, 2.0)  # clamp on the vol-target scaler
FEE_DRAG = 0.01  # stylized 1%/yr management-fee line (A3)

MODE_PARAMS = {
    "tfbeta": {
        "label": "Clean trend-following beta replication: 4-speed "
        "time-series momentum ensemble, vol-scaled, lagged 10% "
        "vol target, pitfall guards (Braun/Hoffstein/Jablecki 2025)",
        "style": "tfbeta",
        "tickers": {"cash": CASH, "universe": UNIVERSE},
        "citation": (
            "Braun, Hoffstein & Jablecki (2025), J. Alternative Investments "
            "27(4): replication of trend-following beta is possible via an "
            "ensemble of generic trend-following strategies; simple "
            "regression replication adds tracking risk (fee-savings vs "
            "skill-leakage trade-off), improved by regularization. "
            "LABELED RECONSTRUCTION of the baseline concept; speeds, vol "
            "target and guards are our transparent spec."
        ),
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


class TFBeta(Algo):
    """Clean multi-asset trend-following beta with pitfall guards."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TFBeta":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown tfbeta mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TFBeta(mode=key, tickers=tickers, **kwargs)

    def __init__(self, mode="tfbeta", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=16, **kwargs)
        self.mode = mode
        self.gamma = float(gamma)
        self.tickers = dict(tickers or MODE_PARAMS[mode]["tickers"])
        self.universe = list(self.tickers["universe"])
        self.cash = self.tickers["cash"]
        self._diag = {}

    # --------------------------------------------------------
    # SIGNALS (strictly PIT: everything ends at month-end T)
    # --------------------------------------------------------
    # Speeds mapped to whole months (21d~=1m, 63d~=3m, 126d~=6m,
    # 252d~=12m); the 12m sleeve skips the most recent month (12-1).
    SPEED_MONTHS = [(1, 0), (3, 0), (6, 0), (12, 1)]

    def _precompute(self, px: pd.DataFrame):
        """Monthly closes + trailing-63d daily vol panel (both PIT-safe:
        every lookup below uses .loc[:T] only)."""
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        dr = px.pct_change(fill_method=None)
        vol_d = dr.rolling(VOL_WIN).std() * np.sqrt(252)
        return px_m, vol_d

    def _sleeve_weights(self, px_m: pd.DataFrame, vol_d: pd.DataFrame, T):
        """Ensemble target weights at month-end T (inputs end <= T)."""
        w = pd.Series(0.0, index=self.universe)
        n_speeds = 0
        d = vol_d.index[vol_d.index <= T].max()
        for s_m, lag_m in self.SPEED_MONTHS:
            raw = {}
            for t in self.universe:
                s = px_m[t].loc[:T].dropna()
                c = px_m[self.cash].loc[:T].dropna()
                need = s_m + lag_m + 1
                if len(s) < need or len(c) < need:
                    continue
                p_now, p_then = s.iloc[-1 - lag_m], s.iloc[-1 - lag_m - s_m]
                c_now, c_then = c.iloc[-1 - lag_m], c.iloc[-1 - lag_m - s_m]
                if p_then <= 0 or c_then <= 0:
                    continue
                xs_ret = (p_now / p_then - 1.0) - (c_now / c_then - 1.0)
                # G1: vol window ends at T (trailing-63d, lagged lookup)
                vol = vol_d[t].loc[:d].iloc[-1]
                if not np.isfinite(vol):
                    # <63 trading days of history: no vol estimate yet.
                    # Exclude the asset — admitting it at the 5% floor
                    # would size it at ~3-4x its proper weight for the
                    # first ~2 months (fast sleeves only).
                    continue
                vol = max(vol, VOL_FLOOR)
                raw[t] = np.sign(xs_ret) / vol
            if not raw:
                continue
            r = pd.Series(raw)
            gross = r.abs().sum()
            if gross > 1e-12:
                w = w.add(r / gross, fill_value=0.0)
                n_speeds += 1
        if n_speeds:
            w = w / n_speeds  # equal-weight the speed sleeves
        # Engine compatibility: stock_pit.execute_next_open normalizes any
        # non-neutral book to unit NET exposure, which would lever a
        # small-net book up ~1/|net|x. Normalize here instead, so gross
        # stays bounded and explicit:
        #   two-sided book -> dollar-neutral legs, +0.5 / -0.5
        #   one-sided book -> unit net in the signal direction (gross 1.0)
        gross = w.abs().sum()
        if gross > 1e-12:
            pos = w[w > 0]
            neg = w[w < 0]
            if len(pos) and len(neg):
                w[pos.index] = pos / pos.sum() * 0.5
                w[neg.index] = neg / neg.sum() * -0.5
            else:
                w = w / abs(w.sum())
        return w

    def _monthly_weights(self, px: pd.DataFrame):
        px_m, vol_d = self._precompute(px)
        cols = self.universe + [self.cash]
        months = px_m.index
        B = pd.DataFrame(0.0, index=months, columns=cols)
        bil_px = px[self.cash]
        for T in months:
            d = px.index[px.index <= T].max()
            sw = self._sleeve_weights(px_m, vol_d, T)
            if sw.abs().sum() < 1e-12:
                # Pre-history rows stay all-zero (deliberate cash; the
                # engine trims the leading pre-signal period) — do not
                # park in BIL before BIL itself is listed.
                if np.isfinite(bil_px.loc[d]):
                    B.loc[T, self.cash] = 1.0
            else:
                for t, wt in sw.items():
                    B.loc[T, t] = wt
        return B

    def _no_lookahead_selftest(self, px: pd.DataFrame) -> bool:
        """G1 guard: weights <= cut must not change when future data is
        appended. Returns True if the invariant holds."""
        B_full = self._monthly_weights(px)
        cut = px.index[int(len(px) * 0.6)]
        cut_m = B_full.index[B_full.index <= cut]
        if len(cut_m) < 12:
            return False
        cut = cut_m[-1]
        px_cut = px.loc[: px.index[px.index <= cut].max()]
        B_cut = self._monthly_weights(px_cut)
        left = B_full.loc[:cut].fillna(0.0)
        right = B_cut.loc[:cut].fillna(0.0)
        common = left.index.intersection(right.index)
        if len(common) == 0:
            return False
        return bool(np.allclose(left.loc[common].values, right.loc[common].values, atol=1e-12))

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.universe + [self.cash]]
        px = px.astype(float).sort_index().ffill()
        # G2 guard: no backfilled pre-inception histories — ffill only,
        # assets simply have NaN before listing and phase in via the
        # history-length checks in _sleeve_weights.
        B_m = self._monthly_weights(px)
        # No opens in the ETF panel: opens := closes reduces the shared
        # engine to next-close (T+1 close) execution. Documented above.
        eq_raw, to = sp.execute_next_open(px, px, B_m, self.gamma)

        # Lagged 10% vol target (G1: trailing window ends at T).
        r = eq_raw.pct_change(fill_method=None)
        pred_vol = r.rolling(TARGET_WIN).std() * np.sqrt(252)
        scale = (TARGET_VOL / pred_vol).clip(*SCALE_CAP).fillna(1.0)
        # scale for day d estimated from returns strictly before d
        scale = scale.shift(1).fillna(1.0)
        r_scaled = r.mul(scale.values, axis=0)
        eq = (1.0 + r_scaled.fillna(0.0)).cumprod()
        eq = eq / eq.iloc[0]

        # G3: fee-drag line (stylized 1%/yr, documented assumption A3).
        fee_line = (1.0 - FEE_DRAG) ** (np.arange(len(eq)) / 365.25)
        eq_feeadj = eq * fee_line
        # align fee line to the equity start (fee accrues from day 1)
        eq_feeadj = eq_feeadj / eq_feeadj.iloc[0]

        self._diag["g1_selftest_pass"] = self._no_lookahead_selftest(px)
        self._diag["mean_scale"] = float(scale.mean())

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index, method="ffill").fillna(0.0)
        # Fill-aware X (#177 pattern; cf. strategy_darvas.py _run_open),
        # generalized for the dollar-neutral book. Encode the EXACT honest
        # daily return R[d] — vol-target-scaled, net of 2bps costs — into
        # X_d[d] so the runner's (B.shift(1)*(X-1)) reproduces the honest
        # equity to machine precision. Uniform encoding X = 1 + R/sum(B)
        # applies on one-sided months (net +/-1) and cash months (BIL).
        # On two-sided (dollar-neutral) months sum(B) == 0, so a uniform
        # X contributes exactly 0 to the runner's weighted sum whatever
        # its value — uniform encoding is mathematically impossible
        # there. Fall back to the minimum-norm encoding
        # X_i = 1 + R * b_i / sum(b_j^2), which satisfies
        # sum(b_i * (X_i - 1)) == R exactly for any non-zero b.
        idx = eq.index
        X_d = X_d.loc[idx]
        B_d = B_d.loc[idx]
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in idx:
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].fillna(0.0)
            w_sum = float(b.sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                ss = float((b * b).sum())
                if ss > 1e-12:
                    # Dollar-neutral day: B-proportional encoding.
                    X_d.loc[day] = 1.0 + R * b / ss
                else:
                    # B=0 but honest return non-zero; the runner will
                    # miss it. (Rare.)
                    n_cash_mismatch += 1
        res = AlgoResult(X_d, B_d)
        res.mode = self.mode
        res.execution = "next-close (opens:=closes; ETF panel has no opens)"
        res.equity_net = eq
        res.equity_feeadj = eq_feeadj
        res.equity_raw = eq_raw
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: TFBeta for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TFBeta": ["tfbeta"]}


# ============================================================
# VALIDATION
# ============================================================
def _beta_check(eq: pd.Series):
    """Sanity check vs live managed-futures ETFs in the panel."""
    out = {}
    try:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
        for bench in ("DBMF", "KMLM"):
            if bench not in px.columns:
                continue
            b = px[bench].dropna()
            common = eq.index.intersection(b.index)
            if len(common) < 252:
                continue
            e = eq.loc[common]
            r_e = e.pct_change(fill_method=None).dropna()
            r_b = b.loc[r_e.index].pct_change(fill_method=None).dropna()
            idx = r_e.index.intersection(r_b.index)
            if len(idx) < 252:
                continue
            corr = float(r_e.loc[idx].corr(r_b.loc[idx]))
            yrs = (idx[-1] - idx[0]).days / 365.25
            c_e = (e.loc[idx[-1]] / e.loc[idx[0]]) ** (1 / yrs) - 1
            c_b = (b.loc[idx[-1]] / b.loc[idx[0]]) ** (1 / yrs) - 1
            out[bench] = {
                "corr": round(corr, 3),
                "cagr_tfbeta": round(c_e, 4),
                "cagr_bench": round(c_b, 4),
                "start": str(idx[0].date()),
                "end": str(idx[-1].date()),
            }
    except Exception as ex:
        out["error"] = str(ex)
    return out


def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = TFBeta.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            d = a._diag
            # fee-adjusted line
            ef = res.equity_feeadj
            cagr_f = (ef.iloc[-1] / ef.iloc[0]) ** (1 / ((ef.index[-1] - ef.index[0]).days / 365.25)) - 1
            print(
                f"  CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
            print(
                f"  G1 no-lookahead self-test: "
                f"{'PASS' if d.get('g1_selftest_pass') else 'FAIL'}; "
                f"mean vol-target scale {d.get('mean_scale', float('nan')):.2f}x"
            )
            print(f"  fee-adjusted CAGR (1%/yr drag): {cagr_f:.2%}")
            bench = _beta_check(eq)
            for b, v in bench.items():
                if b != "error":
                    print(
                        f"  beta check vs {b} ({v['start']}->{v['end']}): "
                        f"corr {v['corr']:.2f}, tfbeta {v['cagr_tfbeta']:.2%} "
                        f"vs {b} {v['cagr_bench']:.2%}"
                    )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "CAGR_feeadj": round(cagr_f, 4),
                    "g1_selftest_pass": bool(d.get("g1_selftest_pass")),
                    "dbmf_corr": bench.get("DBMF", {}).get("corr"),
                    "kmlm_corr": bench.get("KMLM", {}).get("corr"),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "tfbeta_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: labeled reconstruction of the paper's baseline concept; "
        "parameters are our transparent spec. DBMF/KMLM comparison is a "
        "beta sanity check, not a BTOP50 replication claim."
    )


if __name__ == "__main__":
    main()
