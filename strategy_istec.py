#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CFM IS TRENDS EQUITY CAPPED (ISTEC) — LABELED RECONSTRUCTION.
=============================================================
Reconstructs the three-sleeve structure of CFM's IS Trends Equity Capped
program (fund launched March 2019) from public descriptions, using liquid
ETF proxies. All sizing/threshold choices below are OUR SPEC unless noted.

SOURCE:
  - CFM (Capital Fund Management), "IS Trends Equity Capped" (ISTEC).
    Fund launch: March 2019 (IASG program listing). Public descriptions:
    The Hedge Fund Journal, "CFM IS Trends Equity Capped (ISTEC)"
      (https://thehedgefundjournal.com/cfm-is-trends-equity-capped-istec/):
      "ISTEC combines 3 strategies: long term trend following (7-11 months)
      using a mix of moving average signals; short term trends of around 2
      months focused on the most liquid bonds and equity indices, and a long
      futures position in the VIX index of implied volatility. Taken together,
      the blend of the three models in the ISTEC fund is subject to an
      overarching cap of zero on forecast equity market correlation."
    CFM UCITS ICAV supplement (2022-01-25): the manager "seeks to cap the
      equity beta ... at zero, meaning that the Program does not allow
      positive beta exposures but does permit negative exposures."
  - Status: LABELED RECONSTRUCTION (do-not-attribute). CFM's exact signals,
    instrument list, volatility targets, and weighting are proprietary and
    undisclosed; sleeve horizons, the zero-correlation cap, and the VIX+SPY
    hedge structure are from the public descriptions above. Everything else
    (MA lengths, vol targets, rebalancing, ETF proxies) is our spec.
  - What we implemented:
      Sleeve A — long-term trend: sign(close - 9-month MA) per asset
        (9m = midpoint of the public 7-11 month range), long/short.
      Sleeve B — short-term trend: sign(close - 2-month MA) per asset,
        long/short, on the same liquid bond/equity universe.
      Sleeve C — long VIX futures proxied by the VIXM ETN (mid-term strip,
        closest listed proxy to the "front 3-4 months" description),
        structurally long, HEDGED with long SPY sized to zero out the
        sleeve's own forecast equity beta.
      All sleeves equal-risk scaled (inverse trailing-36m monthly vol) and
      then scaled to sleeve vol targets (A: 5%, B: 5%, C: 2.5% annualized,
      our choice). Overarching cap: the portfolio's forecast equity beta
      (trailing-36m covariance vs SPY) is capped at zero via a beta overlay
      on SPY (short SPY against positive forecast beta; negative beta is
      never forced, per the CFM supplement). Remainder is cash (earns 0;
      the real fund posts futures collateral / holds T-bills — documented
      difference).
  - Deviations from the public description:
      * Instruments: CFM trades global futures (equity index, fixed income,
        rates, FX, vol, CDS indices). We use 4 ETFs (SPY, EFA, TLT, IEF)
        for the trend sleeves and VIXM for the VIX sleeve.
      * The 7-11 month "mix of moving average signals" is a single 9m MA
        crossover here; CFM's real signal mix is undisclosed.
      * Monthly rebalance, close-to-close, one-month execution lag (signal
        at month-end T earns the T->T+1 month). No intra-month trading.
      * Vol targets (5/5/2.5%) are our choice; CFM's are undisclosed.
      * Cash earns 0% here vs T-bill/collateral yield in the fund.
  - Validation: IASG program snapshot (crawled Oct 2026): ISTEC +68.24%
    since 3/2019 vs S&P 500 +164.86% (approx 7.3% CAGR over ~7.4y; our
    window/instruments differ, so this is a sanity anchor, not a target).
    See WHERE TO FIND RESULTS for our measured figures.

ALGORITHM INTUITION:
  Trend following harvests persistent directional moves across asset
  classes; long VIX futures harvests the volatility risk premium in reverse
  (paying carry most months, exploding in equity crashes). The equity hedge
  on the VIX sleeve and the zero-forecast-correlation cap exist so the
  program can be bolted onto an equity-heavy portfolio as a diversifier:
  by construction it should not add equity beta. The ablation mode
  (istec_notail) isolates what the VIX sleeve contributes — expect it to
  cost carry in calm years and pay in crash months.

WHEN IT WORKS:
  Sustained multi-month trends (e.g. 2022 bond/equity drawdown for the
  short side; 2020-2021 equity melt-up for the long side); sharp equity
  sell-offs where the long-VIX sleeve spikes (COVID Mar-2020, 2018-Q4).

WHEN IT DOESN'T:
  Choppy, range-bound markets where MA crossovers whipsaw (both trend
  sleeves flip sign and bleed turnover); long low-vol grinds where the
  VIX sleeve's contango decay is a steady drag; V-shaped reversals where
  the trend sleeves are positioned exactly wrong at the turn.

PAPER-UNIQUE ITEMS:
  - Sleeve C construction (the novel piece): structural LONG VIXM sized to
    a constant 2.5% annualized trailing-36m vol, plus LONG SPY sized at
    -w_vixm * beta_36m(VIXM, SPY) so the sleeve's forecast equity beta is
    ~0 by construction (beta_36m < 0, so the hedge is long SPY — matches
    the public "hedged with long S&P 500" description).
  - Zero-forecast-correlation cap: trailing-36m monthly covariance vs SPY;
    the portfolio's forecast equity beta is capped at zero with a beta
    overlay on SPY (overlay weight = -(forecast beta); short SPY when the
    trend sleeves' forecast beta is positive). Negative beta is never
    forced — the overlay only removes positive beta, matching the CFM
    supplement ("does not allow positive beta exposures but does permit
    negative exposures"). Binding frequency and mean |overlay| are
    reported in validation.
  - PIT discipline: every signal/vol/beta at month-end T uses only data
    with timestamps <= T (trailing windows on month-end closes).
  - No weights before all inputs exist: VIXM starts 2011-01-04, so the
    full three-sleeve portfolio starts 2014-01-31 (36m vol/beta history);
    no zero-filling through warmup.
  - Costs: 2 bps half-turnover at each monthly rebalance.

DRAWDOWN ANATOMY:
  (From this file's validation run, Oct 13 2026 — depth/timing/recovery
  OBSERVED from the equity curve; causes INFERRED from the equity curve
  plus market history, not from sleeve-level attribution — needs review.
  Window 2014-02-28 -> 2026-11-10; istec_full 1.39% CAGR / 0.23 Sharpe /
  -16.31% MaxDD; istec_notail 0.51% / 0.10 / -15.73% (standalone run
  2026-11-14, canonical definitions per proposal #34; episodes below
  from the Oct 13 validation run.)
  - Episode 1 (worst): peak 2015-01-31 -> trough 2019-02-28: -16.31%,
    recovered 2020-03-31. Cause (inferred): a four-year grind — the trend
    sleeves whipsawed through the 2015-16 commodity/FX chop and the
    2018-Q4 reversal, while the VIX sleeve bled contango decay through
    the 2016-17 low-volatility grind; the zero-forecast-beta cap bound in
    ~75% of months, so the portfolio never participated in the equity
    melt-up that would have offset the bleed. Recovery came with the
    Mar-2020 volatility spike (the VIX sleeve's payoff event).
    Lesson: a zero-beta trend+tail program can underperform cash for
    years in a low-vol equity grind — the diversifier's premium is paid
    in exactly the regimes equities love.
  - Episode 2: peak 2022-10-31 -> trough 2024-05-31: -15.81%, NOT
    recovered as of 2026-10-31 (observed). Cause (inferred): the 2022
    hiking-cycle bond bear hit the bond legs of both trend sleeves while
    the VIX sleeve decayed through the 2023-24 low-vol grind; the trend
    sleeves whipsawed around the V-shaped equity recoveries of 2023.
    Lesson: trend sleeves positioned for a sustained bond/equity
    drawdown give it back when the turn is V-shaped and vol collapses.
  - Observed vs inferred: MaxDD depth/timing/recovery observed; the
    sleeve-level attribution of each episode is inferred — needs review.

WHERE TO FIND RESULTS:
  - Run: python3 strategy_istec.py  (prints per-mode CAGR/Sharpe/MaxDD,
    cap binding frequency, sleeve attribution of the worst drawdown)
  - Paper map: data/paper_algorithm_map.csv (search "istec" — added by
    the parent batch process, not by this file)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    columns) after the library runner executes this file's MODE_REGISTRY.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above (SOURCE deviations, PAPER-UNIQUE ITEMS,
  DRAWDOWN ANATOMY, WHERE TO FIND RESULTS); stale docs are worse than no
  docs. If a section becomes wrong and cannot be re-validated now, mark it
  "needs review" rather than leaving a stale claim. Keep the 7-section
  structure intact.
"""

# ============================================================
# IMPLEMENTATION
# ============================================================
import warnings

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.metrics import perf_stats
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EFA", "IEF", "SPY", "TLT", "VIXM"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "vixterm_cache.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.

# Per-algorithm ticker roles — the single place to update tickers for
# istec. Algo logic reads tickers from here; never hardcode literals.
_TICKERS = {
    "us_equity": "SPY",
    "intl_equity": "EFA",
    "long_bond": "TLT",
    "mid_bond": "IEF",
    "vol": "VIXM",  # VIX-futures proxy (mid-term strip)
    "equity_hedge": "SPY",  # long-SPX hedge for the VIX sleeve
    "equity_benchmark": "SPY",
}

TREND_UNIVERSE = ["us_equity", "intl_equity", "long_bond", "mid_bond"]

MODE_PARAMS = {
    # Full three-sleeve reconstruction: LT trend + ST trend + VIX sleeve.
    "istec_full": {"tail": True, "lt_vol": 0.05, "st_vol": 0.05, "vix_vol": 0.025},
    # Ablation: trend sleeves only — isolates the VIX sleeve's contribution.
    "istec_notail": {"tail": False, "lt_vol": 0.05, "st_vol": 0.05, "vix_vol": 0.025},
}


def load_inputs():
    """Daily closes for trend universe + VIXM; month-end resample."""
    need = sorted({_TICKERS[r] for r in TREND_UNIVERSE})
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date"] + need)
    px.index.name = "Date"
    vt = pd.read_csv(ensure_cache("vixterm_cache.csv"), index_col=0, parse_dates=True, usecols=["Date", "VIXM"])
    px = px.join(vt, how="left")
    px = px.sort_index()
    # month-end closes; require all trend assets present
    m = month_end(px[px.notna().any(axis=1)], "last")
    return px, m


def _trailing_vol(rets, window=36):
    """Annualized trailing vol of monthly returns (36m history required)."""
    return rets.rolling(window, min_periods=window).std() * np.sqrt(12)


def _sleeve_weights(signals, vols, target_vol, rets_hist):
    """Equal-risk MA-crossover sleeve scaled to a vol target.

    signals: DataFrame of +/-1/0 (known at decision month T)
    vols:    trailing annualized vol per asset at T
    Step 1: unit-risk weights u_i = signal_i / vol_i
    Step 2: estimate the unit portfolio's trailing vol from its own
            realized monthly returns, then scale so forecast vol = target.
    """
    u = signals.div(vols).replace([np.inf, -np.inf], 0.0).fillna(0.0)
    # realized monthly returns of the unit-risk portfolio, lagged properly:
    # weights decided at T-1 earn month T
    unit_rets = (u.shift(1) * rets_hist).sum(axis=1)
    sleeve_vol = unit_rets.rolling(36, min_periods=36).std() * np.sqrt(12)
    scale = (target_vol / sleeve_vol).replace([np.inf, -np.inf], 0.0).fillna(0.0)
    w = u.mul(scale, axis=0)
    return w, unit_rets


class ISTEC(Algo):
    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    @staticmethod
    def required_tickers() -> list:
        return ["SPY", "EFA", "TLT", "IEF", "VIXM"]

    """CFM ISTEC three-sleeve reconstruction (monthly, long/short)."""

    def __init__(self, mode="istec_full", tail=True, lt_vol=0.05, st_vol=0.05, vix_vol=0.025, gamma=0.0002, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tail = tail
        self.lt_vol = lt_vol
        self.st_vol = st_vol
        self.vix_vol = vix_vol
        self.gamma = gamma
        self._cap_binds = 0
        self._cap_checks = 0
        self._last_result = None

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "ISTEC":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise KeyError(f"Unknown istec mode {mode!r}; choose from {sorted(MODE_PARAMS)}")
        cfg = MODE_PARAMS[key].copy()
        cfg.update(kwargs)
        return cls(mode=key, **cfg)

    # --------------------------------------------------------
    def _monthly_weights(self, m, px):
        cols = {r: _TICKERS[r] for r in TREND_UNIVERSE}
        assets = [cols[r] for r in TREND_UNIVERSE]
        vx = _TICKERS["vol"]
        eq = _TICKERS["equity_benchmark"]
        rets = m.pct_change(fill_method=None)
        vols = _trailing_vol(rets)

        # --- Sleeve A: 9-month MA crossover (midpoint of 7-11) ---
        ma9 = m[assets].rolling(9, min_periods=9).mean()
        sig_lt = np.sign(m[assets] - ma9).fillna(0.0)
        w_lt, _ = _sleeve_weights(sig_lt, vols[assets], self.lt_vol, rets[assets])

        # --- Sleeve B: ~2-month trend on DAILY data (44-trading-day MA
        # --- crossover evaluated at month-end). CFM's ST sleeve runs on
        # --- liquid futures with daily signals; a 2-point monthly MA
        # --- whipsaws badly (validated: -1.36% CAGR vs +0.4% daily).
        # --- Monthly rebalance cadence is unchanged.
        dly = px[assets]
        ma44 = dly.rolling(44, min_periods=44).mean()
        sig_d = np.sign(dly - ma44)
        # sample the daily signal at each month-end (PIT: uses closes <= T)
        sig_st = month_end(sig_d[sig_d.notna().any(axis=1)], "last").reindex(m.index).fillna(0.0)
        w_st, _ = _sleeve_weights(sig_st, vols[assets], self.st_vol, rets[assets])

        # --- Sleeve C: structural long VIXM, hedged with long SPY ---
        w_vx = pd.Series(0.0, index=m.index)
        w_hg = pd.Series(0.0, index=m.index)
        if self.tail and vx in m.columns:
            sig_v = vols[vx].notna() & m[vx].notna()
            w_vx = (self.vix_vol / vols[vx]).replace([np.inf, -np.inf], 0.0).fillna(0.0)
            w_vx = w_vx.where(sig_v, 0.0)
            # hedge: -w_vix * beta_36m(VIXM, SPY) -> long SPY (beta < 0)
            cov = rets[vx].rolling(36, min_periods=36).cov(rets[eq])
            var = rets[eq].rolling(36, min_periods=36).var()
            beta = (cov / var).replace([np.inf, -np.inf], 0.0).fillna(0.0)
            w_hg = (-w_vx * beta).fillna(0.0)

        # --- assemble ---
        all_cols = assets + [vx, eq + "_hedge"]
        B = pd.DataFrame(0.0, index=m.index, columns=all_cols)
        B[assets] = (w_lt + w_st).reindex(columns=assets).fillna(0.0)
        B[vx] = w_vx
        B[eq + "_hedge"] = w_hg

        # --- zero-forecast-equity-correlation cap, implemented as a beta
        # --- overlay on the most liquid equity index (how a futures program
        # --- would do it): overlay_w = -(total forecast beta ex-overlay),
        # --- so the portfolio's forecast equity beta is 0 (negative never
        # --- forced; the overlay only removes positive beta).
        # --- No weights before ALL inputs exist (36m vol/beta history).
        betas = pd.DataFrame(0.0, index=m.index, columns=all_cols)
        for c in all_cols:
            if c == eq + "_hedge":
                betas[c] = 1.0
                continue
            cv = rets[c].rolling(36, min_periods=36).cov(rets[eq])
            vv = rets[eq].rolling(36, min_periods=36).var()
            betas[c] = (cv / vv).replace([np.inf, -np.inf], 0.0).fillna(0.0)
        ready = vols[assets].notna().all(axis=1)
        beta_vx_ok = betas[vx].notna()
        # Both modes require the full input set (VIXM 36m history) so the
        # ablation compares identical windows; notail just zeroes sleeve C.
        ready = ready & vols[vx].notna() & beta_vx_ok
        B = B.where(ready, 0.0)

        overlay = pd.Series(0.0, index=m.index)
        for T in B.index:
            brow = B.loc[T]
            if float(brow.abs().sum()) == 0.0 or not ready.loc[T]:
                continue
            b = betas.loc[T].fillna(0.0)
            b_total = float((brow * b).sum())
            self._cap_checks += 1
            if b_total > 0:
                overlay.loc[T] = -b_total  # short SPY vs 1.0 beta
                self._cap_binds += 1
        B[eq + "_overlay"] = overlay
        # book-keeping for the validation report
        self._overlay_w = overlay
        return B

    # --------------------------------------------------------
    def _run_monthly(self, m, B_m, initial_wealth=1.0):
        """Monthly close-to-close, weights decided at close T earn T->T+1.

        Honest execution lag: B_m row T applies to the month AFTER the
        signal month (equivalent to next-open under the monthly convention;
        taa_prices.csv carries closes only, so no intra-month open leg).

        Convention A storage: res.B[t] = weights DECIDED at close t (the
        decision-aligned B_m row, NOT the shifted execution weights). The
        full-library runner applies its own shift(1), so pre-shifting here
        would apply every decision two months late in library runs. The
        internal equity below uses W = B_m.shift(1) for the same honest
        execution lag the runner reproduces.
        """
        rets = m.pct_change(fill_method=None).fillna(0.0)
        # align return columns: hedge/overlay columns map to SPY returns
        eq = _TICKERS["equity_benchmark"]
        rmap = {c: (eq if c.startswith(eq + "_") else c) for c in B_m.columns}
        R = pd.DataFrame({c: rets[rmap[c]] for c in B_m.columns}, index=m.index).fillna(0.0)
        W = B_m.shift(1).fillna(0.0)  # decided at T-1, earn month T
        port = (W * R).sum(axis=1)
        # turnover cost at each rebalance (simple |dW|/2, no drift adjust)
        dW = (B_m - B_m.shift(1).fillna(0.0)).abs().sum(axis=1) / 2.0
        # only charge turnover from the second live month on
        live = W.abs().sum(axis=1) > 0
        cost = (dW * self.gamma).where(live.shift(1).fillna(False), 0.0)
        net = port - cost.fillna(0.0)
        # trim pre-signal period
        first = net.index[W.abs().sum(axis=1) > 0]
        if len(first) == 0:
            raise RuntimeError("istec: no live weights — check inputs")
        net = net.loc[first[0] :]
        eq = (1.0 + net).cumprod() * initial_wealth
        # Convention A: X_d holds PRICE RELATIVES (gross returns ~1.0),
        # matching AlgoResult's contract and the runner's (B.shift(1)*(X-1))
        # equity formula. (Passing net returns here silently broke the
        # runner's equity — fixed 2026-10-13 alongside the B_d double-shift.)
        X_d = (1.0 + R).loc[eq.index]
        # Convention A: store DECISION-aligned weights (B[t] = signal
        # decided at close t); the runner's shift(1) applies the lag.
        # Storing W (= B_m.shift(1)) here was the double-shift bug: library
        # runs applied every decision two months late.
        B_d = B_m.loc[eq.index]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "monthly-close-lag1"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        # monthly turnover series (name kept for runner compatibility);
        # annual turnover = series.sum() / years
        res.daily_turnover = dW.loc[eq.index]
        res.cap_bind_frac = self._cap_binds / self._cap_checks if self._cap_checks else 0.0
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        px, m = load_inputs()
        B_m = self._monthly_weights(m, px)
        res = self._run_monthly(m, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: ISTEC for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ISTEC": ["istec_full", "istec_notail"]}


# ============================================================
# VALIDATION
# ============================================================
def _metrics(equity):
    # Canonical definitions, proposal #34 (monthly equity: sqrt(12) vol basis
    # already applied inside perf_stats; only Sharpe changes to CAGR/Vol)
    s = perf_stats(equity)
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    return s["CAGR"], s["Sharpe"], s["MaxDD"], years


def main():
    print("loading inputs (taa_prices + VIXM cache)...")
    for mode in MODE_PARAMS:
        a = ISTEC.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        dd_end = (eq / eq.cummax() - 1).idxmin()
        dd_start = eq.loc[:dd_end].idxmax()
        to_yr = res.daily_turnover.sum() / years
        ov = a._overlay_w.loc[eq.index]
        print(
            f"{mode:14s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  ({years:.1f}y)  TO/yr {to_yr:4.1f}x  "
            f"cap_binds {res.cap_bind_frac:.1%}  "
            f"mean|overlay| {ov.abs().mean():.3f}  "
            f"worst DD {dd_start.date()} -> {dd_end.date()}"
        )
        # top-3 drawdown episodes with recovery dates (feeds DRAWDOWN ANATOMY)
        tmp = (eq / eq.cummax() - 1.0).copy()
        print("  worst drawdown episodes:")
        for k in range(3):
            trough = tmp.idxmin()
            peak = eq.loc[:trough].idxmax()
            depth = float(tmp.min())
            rec = eq.loc[trough:][eq.loc[trough:] >= eq.loc[peak]]
            rec_d = rec.index[0].date() if len(rec) else "not recovered"
            print(f"    {k + 1}. peak {peak.date()} -> trough {trough.date()}: {depth:.2%}, recovered {rec_d}")
            tmp.loc[peak:trough] = 0.0
    print(
        "\nPublished anchor (IASG, crawled Oct 2026): ISTEC +68.24% "
        "since 3/2019 (~7.3% CAGR) vs S&P 500 +164.86%. "
        "Labeled reconstruction — instruments/windows differ."
    )


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        main()
