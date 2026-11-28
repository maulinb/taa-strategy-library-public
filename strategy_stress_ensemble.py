#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — ensemble market-stress regime detector (Oct 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Daily 0-100 stress score = equal-weight avg of VIX term structure, HY spreads, dollar, yield curve; maps to allocation overlays.
  - Our deviations: n/a - original research
  - Nov 2026 (attempt-34 fix): the HY leg used to fail silently — a stale
    fred_daily_cache.csv tail + a failed live FRED download returned
    all-NaN, _build_stress_frame dropped HY, and the score re-normalised
    over 3 components for the whole history (58 modes wrong in attempt 34).
    _load_inputs now RAISES (naming the component) on any failed fetch or
    stale-cache rejection instead of degrading; see FAIL-LOUD CONTRACT below.
  - Validation: Full-library test: 93/257 improved at 0.5 throttle (+0.05 Sharpe avg, -5.4pp MaxDD avg, ~1% CAGR cost)
  - Nov 24, 2026 correction: the docstring used to say "^VIX3M starts 2009"
    — it starts 2006-07-17 in the price panel (verified in
    data/taa_prices.csv). Corrected wherever it appeared below.
  - Nov 24, 2026 (defensive-extension program): the baseline
    stress_defensive start (2008-07-23) depends on ffilled holiday rows
    surviving prepare_panel's dropna — BIL 2007-05-30 + MIN_HISTORY_DAYS
    = 300 rows lands 2008-07-23 on the runner's ffilled weekday panel
    (on a raw-CSV panel it would be 2008-08-06). A panel-construction
    quirk, not a code bug — but any future panel rebuild that drops
    holiday rows would shift the baseline start to 2008-08-06.

Ensemble market-stress regime detector with allocation overlays.

Builds a daily 0-100 stress score as an equal-weighted average of four
causal components, then maps it to allocations. Research-backed design
choices (see parent discussion, Oct 2026):

  - Spot VIX LEVEL is deliberately NOT a sell signal: the literature
    finds most of the equity premium is earned on the ~20% of days
    following the highest VIX readings (de-risking on high VIX sells
    exactly when expected returns are highest). Instead we use VIX TERM
    STRUCTURE (backwardation = stress).
  - No single indicator works; the papers that show real results use
    ensembles (VIX term structure, HY credit spreads, dollar strength,
    yield curve).
  - Regime detection pays as RISK MANAGEMENT (vol target / defensive
    sleeve), not alpha.

Stress score components (each 0-100, equal-weighted). FAIL-LOUD CONTRACT
(Nov 2026, attempt-34 fix): a component whose fetch fails, or whose cache
is rejected as stale, RAISES (naming the component) instead of degrading
the score — in attempt 34 the HY leg vanished silently and 58 modes ran
on a 3-component score for their whole history. The coverage thresholds
in _build_stress_frame still drop a component for legitimate early-history
reasons only (e.g. VIX3M starts 2006-07-17), and such a drop is logged as a
WARNING naming the component. Under TAA_OFFLINE=1 the HY leg never
attempts a live download: a stale/missing HY cache raises immediately.
  1. VIX term structure: ratio = ^VIX / ^VIX3M. >1 = backwardation.
     Map: 0.85->0, 1.0->50, 1.2->100 (piecewise linear, clipped).
  2. HY credit spread: FRED BAMLH0A0HYM2, z-score vs 252d rolling.
     Map: z=-1->0, z=0->50, z=+2->100 (clipped).
  3. Dollar strength: DX-Y.NYB 60d percent change, z-score vs 252d.
     Map: z=-1->0, z=+2->100 (linear, clipped).
  4. Yield curve: FRED GS10 - TB3MS (10Y-3M, %). Map: +2.0%->0,
     0%->70, -1.0%->100 (piecewise linear, clipped).

All inputs are lagged 1 day: score[t] uses data through t-1 only.

Modes:
  stress_voltarget - SPY weight = (0.15 / realized_vol_21d) *
                     (1 - 0.7*stress/100), clipped [0,1]; remainder BIL.
  stress_defensive - stress<30 -> 100% SPY; 30-60 -> 50/50 SPY/BIL;
                     60-80 -> 100% BIL; >80 -> 50% GLD / 50% BIL.
  stress_overlay   - DERIVATIVE mode: base 100% SPY scaled by
                     (1 - stress/100); remainder BIL. Preserves the base.

CITATIONS / SOURCES
- CBOE VIX term structure (backwardation as stress): practitioner +
  MDPI JRFM "VIX Futures as a Market Timing Indicator" (term structure
  as contrarian signal).
- Quantpedia "Time-Varying Equity Premia with a High-VIX Threshold"
  (post-spike premium; do not de-risk on spot VIX).
- SAA Forum regime-detection survey (VIX level/growth, HY spread growth,
  Dollar index growth as top S&P 500 regime factors).
- FactSet "Timing Signal Composites with Macro Regime Predictions"
  (regime-aware allocation: risk-management value, IR 0.85->0.93).

ASSUMPTIONS / DEVIATIONS (flagged):
- A1: Equal component weights (no fitted weighting; avoids overfit).
- A2: Piecewise-linear maps are our choice; thresholds (0.85/1.0/1.2,
  z=-1/+2, curve +2/0/-1) are round-number heuristics, not fitted.
- A3: FRED BAMLH0A0HYM2 currently serves ~3y of daily history via the
  API path used here; the HY component's z-score is skipped until 252d
  of history exist (~Oct 2024). Term-structure/dollar/curve components
  cover 2006+.
- A4: GS10/TB3MS are monthly; forward-filled to daily (standard).
- A5: stress_overlay is a derivative of 100% SPY (the "base").
- A6: FAIL-LOUD (Nov 2026): a failed fetch raises instead of degrading
  the score; see FAIL-LOUD CONTRACT above. The ^VIX/^VIX3M/DX-Y.NYB legs
  have no local cache read here (data/vix_cache.csv ends Oct 30 and
  vix3m_cache.csv ends Oct 9, 2026 — stale vs a Nov-20 panel), so under
  TAA_OFFLINE=1 those downloads are still attempted (yfinance bypasses
  the socket block taa_testdata installs, and the full-library runs rely
  on that) and any failure raises.

ALGORITHM INTUITION:
  Bets that combining multiple signals/models (Bates-Granger weighting, Bayesian averaging, voting) is more robust than any single one. Diversification applies to models too — the ensemble smooths individual model errors.

WHEN IT WORKS:
  Regime changes where single models fail but the ensemble adapts — the combination shifts weight to whatever's working. More stable than any constituent alone.

WHEN IT DOESN'T:
  When all constituent models share the same blind spot (e.g., all momentum-based in a whipsaw). Ensemble adds complexity and can dilute the best model's edge into mediocrity. Harder to diagnose when it underperforms.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: Shared-blind-spot failures: ensemble fails when all models fail together
    Cause: correlation breakdown (model correlation)
    Mechanism: If all constituent models are momentum-based, the ensemble is just momentum with extra steps — it fails in exactly the whipsaws that kill momentum. Diversification across models only helps if the models are genuinely different.
    Recovery: With the constituent models.
    Lesson: Audit the ensemble's model diversity, not just its backtest. An ensemble of correlated models gives false confidence. The failure mode is overconfidence in robustness that isn't there.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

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

EXTENDED MODE — stress_defensive_ext (Nov 24, 2026, defensive-extension
program; audit ~/workspace/goals/full-strategy-library-run-and-ranked-
results/hidden_files/defensive_extension_audit_2026-11-24.md §5):
  SOURCE: same original research as stress_defensive. Labeled proxy
  mode, NOT a replacement: the original stress_defensive mode (BIL cash
  leg, 2008-07-23, attempt-37 11.01%/-14.80%) is unchanged.
  Proxy: cash leg BIL -> VFISX (1991-10-28). Next binder GLD
  (2004-11-18) -> earliest start 2006-01-12 (BIL + MIN_HISTORY_DAYS
  = 300 rows arithmetic no longer binds once the panel is scoped to
  the mode's own tickers via PANEL_UNIVERSE). Returns to the GFC set.
  PROMINENT — fidelity is MATERIAL, not negligible: VFISX is ~2y
  duration (1-5y Treasuries) vs BIL 1-3mo T-bills. CAGR 2.00% vs
  1.41%, but worst MaxDD -6.87% vs -0.78% — the "cash" leg itself can
  fall ~7% in a rate shock (2022: VFISX -4.7% while BIL gained +1.4%),
  changing what "defensive" means in 2022-type regimes. The defensive
  sleeve is no longer near-cash.
  Plus the first ~6 months of the extended window (2006-01-12 ->
  2006-07-17) run a 3-component score: VIX term structure is NaN until
  ^VIX3M starts 2006-07-17, so the early score is not the 4-component
  score (a legitimate early-history drop per _build_stress_frame, logged
  as a WARNING naming the component — see FAIL-LOUD CONTRACT).
  Baseline-start quirk: the original mode's 2008-07-23 start depends on
  ffilled holiday rows surviving prepare_panel — a panel-construction
  quirk, not a code bug (see SOURCE notes above); a future panel rebuild
  that drops holiday rows would shift it to 2008-08-06.
  Validation (runner path, prepare_panel -> algo.run, re-verified
  Nov 24, 2026): 10.11%/0.94/-16.69% over 2006-01-12 -> 2026-11-23
  (baseline reproduced: MaxDD -14.80% exact).
  Pre-2004 gold-proxy check (Nov 24, 2026, Maulin amendment): the only
  bullion proxy pre-Nov-2004 in-panel is GC=F gold futures (from
  2000-08-30; IAU starts 2005-01-28, SGOL 2009; SGGDX, from 1993, is
  gold MINERS — corr 0.86 with GLD — not a bullion proxy). A GC=F-spliced
  test (Sadek labeled-inference method) runs 2001-10-24 at 8.96%/0.79/
  -31.69%. HELD at Jan 2006: the splice is real data, but the extension
  would run five years with a 3-component score (^VIX3M absent until Jul
  2006) and the -31.69% MaxDD shows the degraded detector failing to
  protect in the dot-com bear. Jan 2006 is the honest limit for the
  mode as designed; do NOT synthesize gold.
  WHERE TO FIND RESULTS: paper map row for this file
  (stress_defensive_ext row); full library run CSV.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from trading_calendar import month_end

# Per-algorithm ticker roles — the single place to update tickers for the
# stress ensemble. Each registry entry references this via "tickers". Algo
# logic reads tickers from self.config["tickers"], never from literals.
_TICKERS = {
    "equity": "SPY",  # risk asset (vol-target / defensive base)
    "cash": "BIL",  # T-bill cash (de-risked remainder)
    "gold": "GLD",  # tail hedge (deep-stress sleeve)
}

ENSEMBLE_MODE_REGISTRY = {
    "stress_voltarget": {"tickers": _TICKERS, "kind": "voltarget"},
    "stress_defensive": {"tickers": _TICKERS, "kind": "defensive"},
    "stress_overlay": {"tickers": _TICKERS, "kind": "overlay"},
    "stress_defensive_ext": {
        "tickers": {"equity": "SPY", "cash": "VFISX", "gold": "GLD"},
        "kind": "defensive",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"StressEnsemble": ["stress_voltarget", "stress_defensive", "stress_overlay", "stress_defensive_ext"]}
MIN_HISTORY_DAYS = 300  # need 252d z-score + 60d dollar change windows

# Module-level input cache (one download per process).
_INPUT_CACHE = {}


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. BAMLH0A0HYM2/GS10/TB3MS are FRED series, not Yahoo tickers.
# ^VIX/^VIX3M (CBOE indexes) and DX-Y.NYB (dollar index) are index names
# the strategy downloads itself via yfinance — NOT declared here.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "SPY", "VFISX"],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2", "GS10", "TB3MS"],
    "parquet": [],
    "csv": ["fred_daily_cache.csv"],
}


# ------------------------------------------------------------------
# Component maps (0-100)
# ------------------------------------------------------------------
def _map_term_structure(ratio: pd.Series) -> pd.Series:
    r = ratio.clip(lower=0.5, upper=1.5)
    out = pd.Series(np.nan, index=r.index)
    m1 = r <= 0.85
    m2 = (r > 0.85) & (r <= 1.0)
    m3 = (r > 1.0) & (r <= 1.2)
    m4 = r > 1.2
    out[m1] = 0.0
    out[m2] = 50.0 * (r[m2] - 0.85) / 0.15
    out[m3] = 50.0 + 50.0 * (r[m3] - 1.0) / 0.2
    out[m4] = 100.0
    return out.clip(0, 100)


def _map_z_hy(z: pd.Series) -> pd.Series:
    out = pd.Series(np.nan, index=z.index)
    m1 = z <= -1.0
    m2 = (z > -1.0) & (z <= 0.0)
    m3 = (z > 0.0) & (z <= 2.0)
    m4 = z > 2.0
    out[m1] = 0.0
    out[m2] = 50.0 * (z[m2] + 1.0)
    out[m3] = 50.0 + 25.0 * z[m3]
    out[m4] = 100.0
    return out.clip(0, 100)


def _map_z_dollar(z: pd.Series) -> pd.Series:
    # linear: z=-1 -> 0, z=+2 -> 100
    return (100.0 * (z + 1.0) / 3.0).clip(0, 100)


def _map_curve(spread_pct: pd.Series) -> pd.Series:
    s = spread_pct
    out = pd.Series(np.nan, index=s.index)
    m1 = s >= 2.0
    m2 = (s > 0.0) & (s < 2.0)
    m3 = (s > -1.0) & (s <= 0.0)
    m4 = s <= -1.0
    out[m1] = 0.0
    out[m2] = 70.0 * (1.0 - s[m2] / 2.0)
    out[m3] = 70.0 + 30.0 * (-s[m3] / 1.0)
    out[m4] = 100.0
    return out.clip(0, 100)


def _zscore(x: pd.Series, window: int = 252) -> pd.Series:
    mu = x.rolling(window).mean()
    sd = x.rolling(window).std()
    return (x - mu) / sd.replace(0, np.nan)


# ------------------------------------------------------------------
# Input loading
# ------------------------------------------------------------------
def _offline_or_snapshot():
    """True when live downloads are forbidden (offline/snapshot mode).

    Mirrors data_loader._offline_or_snapshot / taa_testdata.offline():
    TAA_OFFLINE set -> its value decides ("1"/"true"/"yes"/"on");
    unset + TAA_DATA_DIR set -> offline. TAA_OFFLINE=0 allows network
    even with a snapshot.
    """
    v = os.environ.get("TAA_OFFLINE")
    if v is not None:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(os.environ.get("TAA_DATA_DIR"))


def _load_inputs(start: str, end: str):
    """Fetch and align all stress inputs. Cached per (start, end).

    FAIL-LOUD (Nov 2026, attempt-34 fix): every fetch below raises
    RuntimeError naming the component on failure instead of returning
    an all-NaN series. The old silent chain — bare ``except`` -> all-NaN
    -> _build_stress_frame drops the component -> score re-normalises
    over the survivors — let the HY leg vanish for the whole history in
    attempt 34 with no log trace. Nothing is cached on failure, so a
    failed download no longer poisons _INPUT_CACHE for the process.
    """
    key = (start, end)
    if key in _INPUT_CACHE:
        return _INPUT_CACHE[key]

    import yfinance as yf

    from data_loader import load_fred_with_fallback

    idx = pd.date_range(start=start, end=end, freq="B")

    def _yahoo(ticker):
        # No local ^VIX/^VIX3M/DX-Y.NYB cache is read here (the repo's
        # data/vix_cache.csv and vix3m_cache.csv end Oct 30 / Oct 9, 2026
        # — stale against a Nov-20 panel), so under TAA_OFFLINE=1 the
        # download is still attempted: yfinance bypasses the socket block
        # taa_testdata installs, and the full-library runs (incl. attempt
        # 35) rely on that. Any failure is fatal instead of degrading.
        # The all-NaN check runs on the DOWNLOADED series, before
        # reindex: a legitimately early window (e.g. VIX3M before 2006-07-17)
        # reindexes to leading NaN, which is early history, not a failed
        # fetch, and must not raise.
        try:
            d = yf.download(
                ticker,
                start=start,
                end=(pd.Timestamp(end) + pd.Timedelta(days=5)).strftime("%Y-%m-%d"),
                progress=False,
                auto_adjust=True,
            )
        except Exception as e:
            raise RuntimeError(
                f"[stress_score] Yahoo download failed for {ticker} "
                f"(window {start}..{end}, "
                f"TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); aborting "
                f"instead of dropping the component: {e}"
            ) from e
        if d is None or len(d) == 0:
            raise RuntimeError(
                f"[stress_score] Yahoo download for {ticker} returned no data "
                f"(window {start}..{end}, "
                f"TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); aborting "
                "instead of dropping the component."
            )
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        if "Close" not in d.columns:
            raise RuntimeError(
                f"[stress_score] Yahoo download for {ticker} returned no "
                f"'Close' column (window {start}..{end}); aborting instead "
                "of dropping the component."
            )
        raw = d["Close"]
        if isinstance(raw, pd.DataFrame):
            raw = raw.iloc[:, 0]
        if raw.notna().sum() == 0:
            raise RuntimeError(
                f"[stress_score] Yahoo download for {ticker} returned only "
                f"NaN closes (window {start}..{end}); aborting instead of "
                "dropping the component."
            )
        return raw.reindex(idx).ffill()

    vix = _yahoo("^VIX")
    vix3m = _yahoo("^VIX3M")
    dxy = _yahoo("DX-Y.NYB")

    def _fred(sid):
        # load_fred_with_fallback (forced-local by default, FORCE_LOCAL=True
        # in data_loader) already raises RuntimeError when no data can be
        # obtained; the old bare except swallowed that into an all-NaN
        # series and the curve component vanished silently. Let it raise,
        # naming the leg.
        try:
            s = load_fred_with_fallback(sid)
        except Exception as e:
            raise RuntimeError(
                f"[stress_score] FRED {sid} (yield-curve leg) unavailable; aborting instead of dropping the component."
            ) from e
        if s is None:
            raise RuntimeError(
                f"[stress_score] FRED {sid} (yield-curve leg) returned no "
                "data; aborting instead of dropping the component."
            )
        s = pd.Series(s).reindex(idx).ffill()
        if s.notna().sum() == 0:
            raise RuntimeError(
                f"[stress_score] FRED {sid} (yield-curve leg) is all-NaN "
                f"over {start}..{end}; aborting instead of dropping the "
                "component."
            )
        return s

    def _fred_daily(sid, idx, cache="./data/fred_daily_cache.csv"):
        """Daily FRED fetch bypassing the monthly-resampled shared cache.

        Fail-loud contract (Nov 2026, attempt-34 fix): the HY leg is
        served from ``cache`` only while its tail is fresh (< 10 days
        before the panel end). A stale/missing cache used to fall through
        to a live FRED download whose failure was swallowed into an
        all-NaN series — the whole HY component then vanished from the
        score for the entire history. Now:
        - fresh cache -> use it (no network), as before;
        - stale/missing cache + offline (TAA_OFFLINE / TAA_DATA_DIR) ->
          raise immediately WITHOUT attempting a download (under offline
          the socket block makes a pandas_datareader download fail
          deterministically, so attempting it could only fail);
        - stale/missing cache + online -> attempt the download; on
          failure raise naming the series, the cache staleness, and the
          download error instead of degrading.
        """
        import pandas_datareader.data as web

        last_cached = None
        gap_days = None
        try:
            if os.path.exists(cache):
                c = pd.read_csv(cache, index_col=0, parse_dates=True)
                if sid in c.columns:
                    s = c[sid].dropna()
                    if len(s) > 0:
                        last_cached = s.index[-1]
                        gap_days = (idx[-1] - s.index[-1]).days
                    if len(s) > 200 and gap_days is not None and gap_days < 10:
                        return s.reindex(idx).ffill()
        except Exception as e:
            raise RuntimeError(
                f"[stress_score] cannot read HY cache {cache} for {sid}; aborting instead of dropping the HY component."
            ) from e
        last_str = last_cached.date().isoformat() if last_cached is not None else "none"
        if _offline_or_snapshot():
            raise RuntimeError(
                f"[stress_score] HY component {sid} unavailable offline: "
                f"cache {cache} has no fresh tail (last value {last_str}, "
                f"gap {gap_days} days vs panel end {idx[-1].date()}); "
                "TAA_OFFLINE forbids the live FRED download, so the run "
                "aborts instead of dropping the HY component."
            )
        try:
            d = web.DataReader(sid, "fred", start="1990-01-01")
            s = d[sid].dropna()
            if os.path.exists(cache):
                c = pd.read_csv(cache, index_col=0, parse_dates=True)
                full = c.index.union(s.index).sort_values()
                c = c.reindex(full)
                c[sid] = s.reindex(full).combine_first(c[sid] if sid in c.columns else None)
            else:
                c = pd.DataFrame({sid: s})
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            c.to_csv(cache)
            return s.reindex(idx).ffill()
        except Exception as e:
            raise RuntimeError(
                f"[stress_score] HY component {sid} unavailable: cache "
                f"{cache} is stale (last value {last_str}, gap {gap_days} "
                f"days vs panel end {idx[-1].date()}) and the live FRED "
                f"download failed ({e}); aborting instead of dropping "
                "the HY component."
            ) from e

    hy = _fred_daily("BAMLH0A0HYM2", idx)

    # Monthly FRED legs: 1-month publication lag (the month-M average is
    # published in early M+1; the docstring's "data through t-1" must
    # respect that). Same treatment as strategy_sentinel.py [A4].
    def _fred_lag1m(sid):
        s = _fred(sid)
        if s.notna().sum() == 0:
            return s
        m = month_end(s.dropna(how="all"), "last").shift(1)
        return m.reindex(idx).ffill()

    gs10 = _fred_lag1m("GS10")
    tb3m = _fred_lag1m("TB3MS")

    out = {"vix": vix, "vix3m": vix3m, "dxy": dxy, "hy": hy, "gs10": gs10, "tb3m": tb3m, "index": idx}
    _INPUT_CACHE[key] = out
    return out


def _build_stress_frame(inp) -> pd.DataFrame:
    """Component 0-100 frames (unlagged; lag applied in stress_score).

    The coverage thresholds below are for legitimate early-history gaps
    only (e.g. VIX3M starts 2006-07-17, HY z-scores need 252d of history):
    fetch failures never reach here — _load_inputs raises first. Any
    component dropped here is therefore logged as a WARNING naming it,
    so a future drop path is visible in the shard log instead of silent.
    """
    idx = inp["index"]
    comps = {}

    # 1. VIX term structure
    ratio = inp["vix"] / inp["vix3m"].replace(0, np.nan)
    c1 = _map_term_structure(ratio)
    if c1.notna().sum() > 100:
        comps["term"] = c1
    else:
        print(
            "[stress_score] WARNING: term component dropped "
            f"(mapped non-NaN: {int(c1.notna().sum())} of {len(c1)}; "
            "expected only for windows ending before ~2006, when VIX3M "
            "history starts)",
            flush=True,
        )

    # 2. HY spread z-score (needs 252d history)
    hy = inp["hy"]
    if hy.notna().sum() > 300:
        z = _zscore(hy, 252)
        c2 = _map_z_hy(z)
        if c2.notna().sum() > 30:
            comps["hy"] = c2
        else:
            print(
                "[stress_score] WARNING: hy component dropped "
                f"(mapped non-NaN: {int(c2.notna().sum())} of {len(c2)} "
                f"from {int(hy.notna().sum())} raw HY obs)",
                flush=True,
            )
    else:
        print(
            "[stress_score] WARNING: hy component dropped "
            f"(raw non-NaN: {int(hy.notna().sum())} of {len(hy)}; needs >300)",
            flush=True,
        )

    # 3. Dollar strength: 60d pct change, z vs 252d
    dxy = inp["dxy"]
    if dxy.notna().sum() > 400:
        chg = dxy.pct_change(60)
        z = _zscore(chg, 252)
        c3 = _map_z_dollar(z)
        if c3.notna().sum() > 30:
            comps["dxy"] = c3
        else:
            print(
                "[stress_score] WARNING: dxy component dropped "
                f"(mapped non-NaN: {int(c3.notna().sum())} of {len(c3)} "
                f"from {int(dxy.notna().sum())} raw DXY obs)",
                flush=True,
            )
    else:
        print(
            "[stress_score] WARNING: dxy component dropped "
            f"(raw non-NaN: {int(dxy.notna().sum())} of {len(dxy)}; needs >400)",
            flush=True,
        )

    # 4. Yield curve (monthly FRED, ffilled)
    if inp["gs10"].notna().sum() > 12 and inp["tb3m"].notna().sum() > 12:
        spread = inp["gs10"] - inp["tb3m"]
        c4 = _map_curve(spread)
        if c4.notna().sum() > 30:
            comps["curve"] = c4
        else:
            print(
                "[stress_score] WARNING: curve component dropped "
                f"(mapped non-NaN: {int(c4.notna().sum())} of {len(c4)})",
                flush=True,
            )
    else:
        print(
            "[stress_score] WARNING: curve component dropped "
            f"(GS10 non-NaN: {int(inp['gs10'].notna().sum())}, TB3MS "
            f"non-NaN: {int(inp['tb3m'].notna().sum())}; each needs >12)",
            flush=True,
        )

    return pd.DataFrame(comps, index=idx)


class StressEnsemble(Algo):
    """Ensemble market-stress detector with allocation overlays."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "stress_defensive", min_history_days: int = MIN_HISTORY_DAYS, config=None, **kwargs):
        super().__init__(min_history_days=min_history_days, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.kind = ENSEMBLE_MODE_REGISTRY[mode]["kind"]
        # Per-mode panel scope (Nov 24, 2026, defensive-extension program):
        # the runner hands the module panel (all DATA_SOURCES tickers) and
        # prepare_panel dropna-trims it, so without this BIL (2007) would
        # bind stress_defensive_ext's window even though that mode never
        # holds it. Scoping to the mode's own tickers is behavior-identical
        # for the original modes (their tickers are the module panel minus
        # VFISX, which they never hold) and lets the ext mode start
        # 2006-01-12 (GLD binds, MIN_HISTORY_DAYS=300 rows).
        _tk = (self.config.get("tickers") if isinstance(self.config, dict) else None) or ENSEMBLE_MODE_REGISTRY[mode][
            "tickers"
        ]
        self.PANEL_UNIVERSE = {_tk["equity"], _tk["cash"], _tk["gold"]}

    @classmethod
    def from_registry(cls, mode: str = "stress_defensive", **kwargs):
        # Explicit MODE_REGISTRY reference: the runner greps from_registry
        # source text to associate registries with classes.
        _ = ENSEMBLE_MODE_REGISTRY
        if mode not in ENSEMBLE_MODE_REGISTRY:
            raise ValueError(f"Unknown stress-ensemble mode: {mode}")
        cfg = ENSEMBLE_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    # -- public stress score ------------------------------------------
    def stress_score(
        self, prices: pd.DataFrame = None, start: str = None, end: str = None, smooth: bool = True
    ) -> pd.Series:
        """Daily 0-100 stress series. score[t] uses data through t-1 only.

        Other strategies may call this to read the regime.

        smooth=True (default): applies 5-day moving average to suppress
        single-day flicker around thresholds. Causal (uses data <= t only).
        """
        if prices is not None:
            idx = prices.index
            start = idx[0].strftime("%Y-%m-%d")
            end = idx[-1].strftime("%Y-%m-%d")
        inp = _load_inputs(start, end)
        comps = _build_stress_frame(inp)
        if comps.empty or len(comps.columns) == 0:
            raise RuntimeError(
                "[stress_score] no stress component survived for "
                f"{start}..{end} (term/hy/dxy/curve all dropped); aborting "
                "instead of returning an all-NaN score."
            )
        # equal-weight the available components, then lag 1 day
        score = comps.mean(axis=1, skipna=True)
        n_comp = comps.notna().sum(axis=1)
        score[n_comp == 0] = np.nan
        score = score.shift(1)
        if smooth:
            score = self._hysteresis_smooth(score)
        return score

    @staticmethod
    def _hysteresis_smooth(score: pd.Series, smooth_n: int = 5) -> pd.Series:
        """5-day moving average to kill single-day flicker. Causal
        (uses only data <= t)."""
        return score.rolling(smooth_n, min_periods=1).mean()

    # -- Algo interface ------------------------------------------------
    def weights(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        tickers = self.config["tickers"]
        eq, cash, gold = tickers["equity"], tickers["cash"], tickers["gold"]
        cols = [eq, cash, gold]
        avail = [c for c in cols if c in X.columns]
        B = pd.DataFrame(0.0, index=X.index, columns=cols)

        score = self.stress_score(prices=X)
        # never emit before sufficient history
        ok = pd.Series(True, index=X.index)
        ok.iloc[:MIN_HISTORY_DAYS] = False
        s = score.where(ok)

        spy_px = X[eq] if eq in X.columns else X.iloc[:, 0]
        rvol = spy_px.pct_change().rolling(21).std() * np.sqrt(252)

        if self.kind == "voltarget":
            w_spy = (0.15 / rvol.replace(0, np.nan)) * (1.0 - 0.7 * s / 100.0)
            w_spy = w_spy.clip(0, 1).fillna(0.0)
            B[eq] = w_spy
            B[cash] = 1.0 - w_spy
        elif self.kind == "defensive":
            w_spy = pd.Series(1.0, index=X.index)
            w_spy[s >= 30] = 0.5
            w_spy[s >= 60] = 0.0
            w_bil = pd.Series(0.0, index=X.index)
            w_bil[(s >= 30) & (s < 60)] = 0.5
            w_bil[(s >= 60) & (s <= 80)] = 1.0
            w_bil[s > 80] = 0.5
            w_gld = pd.Series(0.0, index=X.index)
            w_gld[s > 80] = 0.5
            # default (score NaN or <30): 100% SPY
            m_nan = s.isna()
            w_spy[m_nan] = 1.0
            w_bil[m_nan] = 0.0
            B[eq], B[cash], B[gold] = w_spy.fillna(1.0), w_bil.fillna(0.0), w_gld.fillna(0.0)
        else:  # overlay: derivative of 100% SPY base
            scale = (1.0 - s / 100.0).clip(0, 1).fillna(1.0)
            B[eq] = scale
            B[cash] = 1.0 - scale

        # zero before min history
        B.loc[~ok] = 0.0
        # keep only available columns nonzero
        for c in cols:
            if c not in avail:
                B[c] = 0.0
        return B


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    _tk = ENSEMBLE_MODE_REGISTRY["stress_defensive"]["tickers"]
    _cols = [_tk["equity"], _tk["cash"], _tk["gold"]]
    prices = load_prices_with_fallback(_cols)
    px = prices[_cols].dropna()

    # spot-check the stress score at known dates
    probe = StressEnsemble.from_registry("stress_defensive")
    sc = probe.stress_score(prices=px)
    for d, label in [
        ("2008-10-10", "GFC crash"),
        ("2008-09-15", "Lehman"),
        ("2020-03-23", "COVID bottom"),
        ("2022-06-16", "2022 bear"),
        ("2017-06-01", "2017 calm"),
        ("2019-12-01", "2019 calm"),
        ("2025-04-08", "2025 selloff"),
    ]:
        try:
            v = float(sc.loc[d])
            print(f"  stress {d} ({label}): {v:.0f}")
        except KeyError:
            print(f"  stress {d} ({label}): n/a")

    for mode in ENSEMBLE_MODE_REGISTRY:
        algo = StressEnsemble.from_registry(mode)
        res = algo.run(px)
        r = res.B.shift(1)
        rets = (r * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        st = compute_stats(eq)
        print(f"{mode}: CAGR={st['CAGR']:.2%} Sharpe={st['Sharpe']:.2f} MaxDD={st['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
