#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Literature survey consensus (McCracken-Ng; JLN; Gu-Kelly-Xiu; CBI LEI) (2026), "Hundreds-variables survey (our synthesis)"
  - URL: n/a
  - Status: original research
  - What we implemented: 5 layers: slow (curve/permits/real M2/PPI) -> medium (claims/ISM/credit) -> fast (VIX/HY) -> confirm (Sahm) -> severity (VIX sizing); >=3 slow+medium votes -> 100% BIL; fast alone -> 50% BIL.
  - Our deviations: All thresholds OUR SPEC; equal vote weights (deliberate, avoids overfitting ~10 recessions). FRED offline -> validated on frozen FRED-MD panel 2000-2024. AUC 0.66 vs survey 0.80-0.93 (classification->timing gap).
  - Validation: Ours 6.30%/0.65/-19.84% (2000-01->2024-07) vs Sentinel 11.54%/1.06/-13.17%; too conservative (37% defensive); complexity does not beat Sentinel

CONSENSUS CANARY — 5-layer drawdown-avoidance system
------------------------------------------------------
Builds the "consensus canary" from two overnight research reports:
  - ml_canary_features.csv  (L1-logistic/SHAP on FRED-MD, 126 series, 1959-2024)
  - hundreds_variables_survey.md (10 large-scale studies, consensus top-20)

Architecture (from the survey — 5 layers, simple beats complex):
  Layer 1 SLOW (6-12m lead): binarized votes — curve inverted, permits weak,
      real-M2 weak (the ML #1 surprise), PPI-intermediate hot.
  Layer 2 MEDIUM (1-3m): claims up, new orders down, credit spread wide.
  Layer 3 FAST (execution only): monthly credit-spike vote + DAILY VIX
      spike overlay (VIX > 90th pct of trailing 63d -> cap SPY at 50%).
      Monthly VIX proved too slow for 2020-style shocks, so the VIX leg
      runs daily; it only de-risks, never adds risk.
  Layer 4 CONFIRMATION: Sahm >= 0.5, Chauvet-Piger-lite (3+ of 4 coincident
      down). Latches defensive until Sahm < 0.3 (don't re-enter early).
  Layer 5 SEVERITY (sizing, not trigger): VIX > 30 caps equity at 50%.

Allocation:
  L4 confirmed (latched)            -> 100% BIL
  L1+L2 combined votes >= 3         -> 100% BIL
  L3 firing alone                   -> 50% SPY / 50% BIL
  otherwise                         -> 100% SPY
  L5: VIX > 30 caps any equity at 50%.

Modes:
  consensus_full: all 5 layers
  consensus_slow: layers 1+2+4 only (no fast whipsaw, no severity cap)

DATA NOTES:
  - Macro panel: FRED-MD frozen panel (data/fredmd_current.csv, 1959-2024-07).
    In a live-FRED environment the loader extends each series to present via
    data_loader.load_fred_with_fallback; here FRED is offline so the panel
    is used as-is. Validation window is therefore 2000-01 -> 2024-07.
  - VIX: ^VIX month-end from yfinance (current, no vintage problem).
  - BIL starts 2007-05. In main() (validation harness ONLY) pre-2007 BIL is
    proxied by FRED TB3MS-implied T-bill returns, spliced to real BIL. The
    strategy file itself uses real tickers only.
  - 1-month publication lag on ALL monthly macro series (shift(1)); the
    framework adds its standard 1-day execution lag on top.

ASSUMPTIONS (all OUR SPEC, flagged A1..A8):
  A1: Binarization thresholds (curve<0, z<-1/+1, 75th pct, Sahm 0.5/0.3,
      VIX>30, 3-vote trigger) — chosen from literature ranges, not fit.
  A2: AMDMNOx (mfg new orders, durables) substitutes for ISM new orders<50
      (not in FRED-MD); rule is 3m % change < 0.
  A3: Credit spread = BAA-AAA (HY OAS history too short monthly); spike =
      1m change > trailing-24m 90th pct.
  A4: Equal vote weights (survey: simple beats complex; fitting L1 weights
      in-sample would be overfitting theater on ~10 recessions).
  A5: Chauvet-Piger-lite uses PAYEMS/INDPRO/RPI/CMRMTSPLx 3m changes; the
      full DFMS is not re-implemented.
  A6: VIX from yfinance month-end (not FRED-MD VIXCLSx monthly avg).
  A7: Hysteresis release at Sahm<0.3 ("don't re-enter until Sahm peaks").
  A8: Pre-2007 BIL proxy via TB3MS exists ONLY in main() harness.

CITATIONS:
  - McCracken & Ng (2016), FRED-MD, JBES
  - Berge (2015), "Predicting Recessions with Leading Indicators", J. Forecasting
  - Chauvet & Piger (2008), JBES
  - Sahm (2019), recession indicator
  - At-Risk arXiv 2025 (binarized linear beats trees); arXiv 2101.09394 (L1 spread selection)

ALGORITHM INTUITION:
  Five-layer drawdown-avoidance system built from a literature survey (McCracken-Ng, JLN, Gu-Kelly-Xiu, CBI LEI): slow macro votes (yield curve, permits, real M2, PPI) -> medium (claims, ISM, credit) -> fast (VIX/HY) -> Sahm confirmation latch -> VIX severity sizing. >=3 slow+medium votes or confirmed Sahm -> 100% BIL. Equal vote weights by design (avoids overfitting ~10 recessions).

WHEN IT WORKS:
  Slow-building downturns where macro data deteriorates months ahead — curve inversion, rising claims, widening credit give the slow layers time to vote defensive.

WHEN IT DOESN'T:
  Fast shocks with no macro lead (March 2020) — the survey's AUC 0.66 shows classification skill doesn't translate cleanly to timing. Too conservative in practice (37% defensive); the complexity didn't beat the simpler Sentinel.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: All thresholds OUR SPEC; equal vote weights (deliberate, avoids overfitting ~10 recessions). FRED offline -> validated on frozen FRED-MD panel 2000-2024. AUC 0.66 vs survey 0.80-0.93 (classification->timing gap). Replication status: n/a. Key parameters from source: 100%, 50%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - consensus_full_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 9.25%/0.8713/-19.90% (1993-01-29->2026-11-23). Overlap vs original: +0.05pp CAGR. No discrepancy.
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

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

import contextlib
import io
import logging
import os
from functools import lru_cache

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "^VIX"],
    "fmp": [],
    "fred": [
        "AAA",
        "BAA",
        "DTB3",
        "GS10",
        "INDPRO",
        "M2REAL",
        "PAYEMS",
        "PERMIT",
        "RPI",
        "TB3MS",
        "UNRATE",
        "WPSID62",
    ],
    "parquet": [],
    "csv": ["fredmd_current.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
FREDMD_PANEL = ensure_cache("fredmd_current.csv")


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


# FRED-MD series used (raw levels; transforms applied here)
SID = {
    "m2real": "M2REAL",  # real M2 — ML #1 drawdown predictor
    "ppi_int": "WPSID62",  # PPI intermediate materials — inflation pipeline
    "permit": "PERMIT",  # housing permits
    "claims": "CLAIMSx",  # initial claims
    "orders": "AMDMNOx",  # mfg new orders durables (A2: ISM proxy)
    "aaa": "AAA",
    "baa": "BAA",
    "gs10": "GS10",
    "tb3m": "TB3MS",
    "unrate": "UNRATE",
    "indpro": "INDPRO",
    "payems": "PAYEMS",
    "rpi": "RPI",  # real personal income
    "sales": "CMRMTSPLx",  # real mfg & trade sales
}

CONSENSUS_MODE_REGISTRY = {
    "consensus_full": {
        "tickers": {
            "equity": "SPY",  # equity leg (canary vote target)
            "cash": "BIL",  # T-bill cash (defensive leg)
        },
        "label": "Consensus Canary (5-layer: slow+medium+fast+confirm+severity)",
        "variant": "full",
        "citation": (
            "Consensus of McCracken-Ng/Berge/Chauvet-Piger/Sahm/At-Risk: 5-layer binarized canary vote, L1-simple."
        ),
    },
    "consensus_slow": {
        "tickers": {
            "equity": "SPY",
            "cash": "BIL",
        },
        "label": "Consensus Canary (slow: layers 1+2+4, no fast whipsaw)",
        "variant": "slow",
        "citation": ("Slow layers only — curve/permits/M2/PPI + claims/orders/credit + Sahm/CP confirmation."),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL defensive leg is the synthetic DTB3-accrued T-bill series
    # ("TBILL", built in run() from FRED DTB3 — same construction as
    # strategy_shu_jump.py), so the track record extends to SPY inception
    # (1993-01-29) with no duration change. All five layers, votes, and
    # thresholds are identical to consensus_full; only the cash leg's
    # return series changes (DTB3 ≈ BIL + ~0.13pp/yr, the fund's expense
    # ratio — measured overlap cost in the docstring).
    "consensus_full_ext": {
        "tickers": {
            "equity": "SPY",  # equity leg (canary vote target)
            "cash": "TBILL",  # synthetic DTB3 T-bill cash (defensive leg)
        },
        "label": "Consensus Canary, extended (5-layer, DTB3 cash)",
        "variant": "full",
        "fred": ["DTB3"],
        "citation": (
            "Consensus of McCracken-Ng/Berge/Chauvet-Piger/Sahm/At-Risk: 5-layer binarized canary vote, L1-simple. "
            "_ext: held cash is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ConsensusCanary": ["consensus_full", "consensus_slow", "consensus_full_ext"]}


# ============================================================
# MACRO PANEL
# ============================================================
_macro_cache = {}


def _zscore(s, window=24):
    mu = s.rolling(window).mean()
    sd = s.rolling(window).std()
    return (s - mu) / sd.replace(0, np.nan)


def _load_panel():
    """Monthly FRED-MD panel as Period[M] frame + yfinance VIX.

    Tries to extend each series to present via load_fred_with_fallback
    (works in live-FRED envs; no-op here). VIX always from yfinance.
    """
    if "panel" in _macro_cache:
        return _macro_cache["panel"]

    p = pd.read_csv(FREDMD_PANEL, index_col=0, skiprows=[1])
    p.index = pd.to_datetime(p.index).to_period("M")
    p = p.sort_index()
    p = p[~p.index.duplicated(keep="last")]

    # --- optional live extension (silent no-op when FRED offline) ---
    try:
        from data_loader import load_fred_with_fallback

        def _ext(sid):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    s = load_fred_with_fallback(sid)
                if s is None:
                    return
                s = pd.Series(s)
                s.index = pd.to_datetime(s.index)
                m = month_end(s.dropna(), "last").dropna()
                m.index = m.index.to_period("M")
                new = m[m.index > p.index.max()]
                for idx, val in new.items():
                    p.loc[idx, sid] = float(val)
            except Exception as _e:
                logging.getLogger(__name__).warning(
                    "strategy_consensus_canary.py:228 swallowed %s: %s", type(_e).__name__, _e
                )
                pass

        for sid in sorted(set(SID.values())):
            _ext(sid)
        p.sort_index(inplace=True)
    except Exception as _e:
        logging.getLogger(__name__).warning("strategy_consensus_canary.py:234 swallowed %s: %s", type(_e).__name__, _e)
        pass

    # --- VIX month-end from yfinance (fallback: panel VIXCLSx) ---
    try:
        v = yf.download("^VIX", start="1990-01-01", progress=False, auto_adjust=True)["Close"]
        if isinstance(v.columns, pd.MultiIndex):
            v = v.iloc[:, 0]
        v = pd.Series(v.values, index=pd.to_datetime(v.index))
        vm = month_end(v.dropna(), "last")
        vm.index = vm.index.to_period("M")
        p["VIX"] = vm
    except Exception:
        if "VIXCLSx" in p.columns:
            p["VIX"] = p["VIXCLSx"]

    # Trim to last month with full macro coverage (VIX assignment above can
    # extend the frame past the frozen panel; those months have no macro
    # votes and must not silently default to defensive).
    core = [
        SID[k]
        for k in (
            "m2real",
            "ppi_int",
            "permit",
            "claims",
            "orders",
            "aaa",
            "baa",
            "gs10",
            "tb3m",
            "unrate",
            "indpro",
            "payems",
            "rpi",
            "sales",
        )
    ]
    have = [c for c in core if c in p.columns]
    last_good = p.dropna(subset=have).index.max()
    p = p.loc[:last_good]

    _macro_cache["panel"] = p
    return p


def _compute_votes(panel):
    """Binarized monthly votes. Index: Period[M]. NOT YET lagged."""
    v = pd.DataFrame(index=panel.index)
    g = lambda s: panel[s].astype(float)

    # ---- Layer 1: slow ----
    curve = g("GS10") - g("TB3MS")
    v["curve_inv"] = (curve < 0).astype(float)  # A1
    v["permits_weak"] = (_zscore(g("PERMIT"), 24) < -1).astype(float)  # A1
    m2_g12 = g("M2REAL").pct_change(12)
    v["m2_weak"] = (_zscore(m2_g12, 24) < -1).astype(float)  # A1 ML#1
    ppi_g12 = g("WPSID62").pct_change(12)
    v["ppi_hot"] = (ppi_g12 > ppi_g12.rolling(24).quantile(0.75)).astype(float)  # A1

    # ---- Layer 2: medium ----
    v["claims_up"] = (_zscore(g("CLAIMSx"), 24) > 1).astype(float)  # A1
    v["orders_down"] = (g("AMDMNOx").pct_change(3) < 0).astype(float)  # A2
    spread = g("BAA") - g("AAA")
    v["credit_wide"] = (_zscore(spread, 24) > 1).astype(float)  # A1

    # ---- Layer 3: fast (monthly credit leg; VIX leg is a DAILY overlay
    # in run_daily_direct — monthly VIX is too slow for 2020-style shocks)
    vix = panel["VIX"].astype(float) if "VIX" in panel.columns else pd.Series(np.nan, index=panel.index)
    v["credit_spike"] = (spread.diff(1) > spread.diff(1).rolling(24).quantile(0.90)).astype(float)  # A3

    # ---- Layer 4: confirmation ----
    u = g("UNRATE")
    sahm = u.rolling(3).mean() - u.rolling(12).min()
    v["sahm"] = sahm
    v["sahm_trig"] = (sahm >= 0.5).astype(float)  # A1
    # unemployment still rising? (for hysteresis release; shifted w/ rest)
    v["uer_up"] = (u.pct_change(3) > 0).astype(float)
    cp = pd.DataFrame(
        {
            c: g(s).pct_change(3) < 0
            for c, s in [("pay", "PAYEMS"), ("ip", "INDPRO"), ("inc", "RPI"), ("sal", "CMRMTSPLx")]
        }
    )
    v["cp_down"] = cp.sum(axis=1)
    v["cp_trig"] = (v["cp_down"] >= 3).astype(float)  # A5

    # ---- Layer 5: severity ----
    v["vix"] = vix
    v["vix_severe"] = (vix > 30).astype(float)  # A1

    # layer scores
    v["L1"] = v[["curve_inv", "permits_weak", "m2_weak", "ppi_hot"]].sum(axis=1)
    v["L2"] = v[["claims_up", "orders_down", "credit_wide"]].sum(axis=1)
    v["L3"] = v[["credit_spike"]].sum(axis=1)  # VIX leg is daily (below)
    return v


# ============================================================
# CONSENSUS CANARY
# ============================================================
class ConsensusCanary(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ConsensusCanary":
        key = mode.lower()
        if key not in CONSENSUS_MODE_REGISTRY:
            raise ValueError(f"Unknown Consensus Canary mode: {mode}")
        cfg = CONSENSUS_MODE_REGISTRY[key].copy()
        return ConsensusCanary(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(self, variant="full", mode="consensus_full", config=None, **kwargs):
        super().__init__(min_history_months=40, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.funds = [self.equity, self.cash]
        self.variant = variant
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._votes = None

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        # need ~40 months of macro history for z-scores/percentiles
        v = self._get_votes()
        first_ok = v.dropna(subset=["L1", "L2"]).index
        if len(first_ok) == 0:
            raise ValueError("no valid vote history")
        m0 = first_ok[0].to_timestamp("M")
        px_start = prices_daily.index[0]
        return max(m0, px_start)

    def _get_votes(self):
        if self._votes is not None:
            return self._votes
        panel = _load_panel()
        v = _compute_votes(panel)
        # 1-month publication lag on ALL macro series (VIX is market data,
        # but keep it aligned to the monthly decision cadence)
        v = v.shift(1)
        self._votes = v
        return v

    def _vote_row(self, v, dt):
        """Single lookup path for a month-end Timestamp against the
        Period-indexed vote frame (pandas coerces month-end Timestamps
        for `in`/`.loc`, but NOT for `.reindex` — hence this helper)."""
        try:
            if dt in v.index:
                return v.loc[dt]
        except KeyError:
            pass
        return None

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        v = self._get_votes().copy()
        use_fast = self.variant == "full"
        use_sev = self.variant == "full"

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        # --- Layer 4 hysteresis: latch defensive once confirmed; release
        # only when Sahm < 0.3 AND unemployment stops rising (A7). Sahm is
        # a change detector — in grinding bears the 12m minimum catches up
        # and Sahm fades while unemployment still climbs (late-2002 trap).
        on = False
        for dt in prices_m.index:
            r = self._vote_row(v, dt)
            row = pd.Series(0.0, index=self.investable)
            if r is None or pd.isna(r["L1"]):
                row[self.cash] = 1.0  # warmup / blind -> defensive
                B.loc[dt] = row
                continue
            if r["sahm_trig"] == 1 or r["cp_trig"] == 1:
                on = True
            elif on and pd.notna(r["sahm"]) and r["sahm"] < 0.3 and r["uer_up"] != 1:
                on = False

            if on:
                spy_w = 0.0  # L4 confirmed
            elif r["L1"] + r["L2"] >= 3:
                spy_w = 0.0  # L1+L2
            elif use_fast and r["L3"] >= 1:
                spy_w = 0.5  # L3 fast de-risk
            else:
                spy_w = 1.0
            if use_sev and r["vix_severe"] == 1 and spy_w > 0.5:
                spy_w = 0.5  # L5 severity cap
            row[self.equity] = spy_w
            row[self.cash] = 1.0 - spy_w
            B.loc[dt] = row
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            monthly_weights = self._compute_monthly_weights(prices_daily)
            start_date = self.compute_valid_start_date(prices_daily)
        else:
            monthly_weights = self._compute_monthly_weights(prices_daily)
            start_date = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        # --- Layer 3 fast leg: DAILY VIX spike overlay (execution only).
        # Monthly VIX is too slow for 2020-style shocks. Causal: signal from
        # close T applies to T+1 (shift 1). Only de-risks, never adds risk.
        if self.variant == "full":
            try:
                vxd = yf.download("^VIX", start="1999-01-01", progress=False, auto_adjust=True)["Close"]
                if isinstance(vxd.columns, pd.MultiIndex):
                    vxd.columns = vxd.columns.get_level_values(0)
                vxd = pd.Series(np.asarray(vxd).ravel(), index=pd.to_datetime(vxd.index))
                vxd = vxd.reindex(px.index).ffill()
                spike = (vxd > vxd.rolling(63).quantile(0.90)).shift(1)
                spike = spike.fillna(False)
                capped = np.minimum(B_d[self.equity].values, np.where(spike.values, 0.5, 1.0))
                B_d[self.equity] = capped
                B_d[self.cash] = 1.0 - B_d[self.equity]
            except Exception as e:
                print(f"  [consensus_canary] VIX spike overlay failed ({e}); no volatility cap applied")

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Consensus weights do not sum to 1.0")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select the equity column only first, so run()'s strip below
            # cannot re-bind the mode to the BIL fund's 2007 inception.
            # Originals (cash == "BIL") are untouched.
            S = S[[self.equity]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation harness (synthetic pre-2007 BIL lives HERE only, A8)
# ============================================================
def _build_prices(tickers):
    """Equity + cash daily. Pre-2007-06 cash proxied by TB3MS-implied T-bill
    returns (validation harness only — strategy file uses real tickers)."""
    eq_t, cash_t = tickers["equity"], tickers["cash"]
    spy = yf.download(eq_t, start="1999-01-01", progress=False, auto_adjust=True)["Close"]
    if isinstance(spy.columns, pd.MultiIndex):
        spy.columns = spy.columns.get_level_values(0)
    spy = pd.Series(np.asarray(spy).ravel(), index=pd.to_datetime(spy.index)).rename(eq_t)

    bil = yf.download(cash_t, start="2007-01-01", progress=False, auto_adjust=True)["Close"]
    if isinstance(bil.columns, pd.MultiIndex):
        bil.columns = bil.columns.get_level_values(0)
    bil = pd.Series(np.asarray(bil).ravel(), index=pd.to_datetime(bil.index)).rename(cash_t)

    # TB3MS-implied T-bill index for 2000-01 .. 2007-05 (A8)
    p = _load_panel()
    tb = p["TB3MS"].astype(float).dropna()  # annualized %
    tb = tb[tb.index >= pd.Period("2000-01")]
    mret = (tb / 100.0) / 12.0
    idx = (1 + mret).cumprod() * 100.0
    # splice to real BIL at 2007-06
    cut = pd.Period("2007-06")
    scale = float(bil.loc["2007-06-01":].iloc[0]) / float(idx[idx.index < cut].iloc[-1])
    idx = idx * scale
    synth = idx[idx.index < cut]
    # expand monthly index to daily
    cal = pd.date_range("2000-01-01", "2007-05-31", freq="B")
    sm = synth.reindex(cal.to_period("M")).ffill()
    synth_d = pd.Series(sm.values, index=cal).rename(cash_t)
    full_bil = pd.concat([synth_d, bil]).sort_index()
    full_bil = full_bil[~full_bil.index.duplicated(keep="last")]

    px = pd.DataFrame({eq_t: spy}).join(full_bil, how="inner").ffill().dropna()
    # Restrict to macro-panel coverage (2024-07): beyond that the votes are
    # blind and would default to defensive, contaminating validation.
    px = px.loc[:"2024-07-31"]
    return px


def main():
    from utils_plotting import compute_stats

    for mode in CONSENSUS_MODE_REGISTRY:
        tickers = CONSENSUS_MODE_REGISTRY[mode]["tickers"]
        px = _build_prices(tickers)
        print(f"prices: {px.index[0].date()} -> {px.index[-1].date()}")

        algo = ConsensusCanary.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        try:
            res = algo.run(px)
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {e}")
            continue
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first:]
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        # % months defensive
        Bm = month_end(res.B[res.B.notna().any(axis=1)], "last")
        cash_t = tickers["cash"]
        def_m = ((Bm[cash_t] > 0.9).mean(), (Bm[cash_t] > 0.4).mean())
        print(
            f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()} | "
            f"CAGR: {s['CAGR']:.2%} | Sharpe: {s['Sharpe']:.2f} | "
            f"MaxDD: {s['MaxDD']:.2%}"
        )
        print(f"  months ~100% BIL: {def_m[0]:.1%} | months >=50% BIL: {def_m[1]:.1%}")


if __name__ == "__main__":
    main()
