#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: HEC Lausanne, "Macro-Driven Sector Rotation Strategy"
    (flashlasagna, Fall 2025, Advanced Data Analytics course project)
  - URL: https://github.com/flashlasagna/alternative-investments-sector-rotation-strategy
  - Status: VERIFIED NEGATIVE. Forensic replication (Oct 2026) diffed our
    implementation line-by-line against the strategy's ACTUAL published
    code (config.py / backtest.py / portfolio_construction.py /
    signal_processing.py / crisis_filter.py) — not just its README — and
    found 8 README-vs-code contradictions, all corrected here:
      1. Vol scaler: np.clip(scale, 0.25, 4.0) on the RAW scaler (README only
         documented the 1.0x crisis cap; our builder had invented a 2.0x cap).
      2. Transaction costs: TCOST_BPS = 0 in their code ("you set to 0").
         Kept at 0 per their convention (documented; our house 2bps would
         be a deviation).
      3. DIFF1/DIFF3 features are on RAW series, not log-diffs; there are NO
         level features. True feature set: 11 raw + 7 LOG + 9 raw-1m-diffs
         + 9 raw-3m-diffs + 6 yield-curve regime dummies = 42 features
         (builder had 19, with invented d1_log_* and lvl_* features).
      4. 6 yield-curve regime dummies added unconditionally
         (YC_EXPANSION / CONTRACTION / DEEP_INVERSION / MILD_INVERSION /
         FLAT / STEEP), computed on the 1-month-lagged spread, NOT z-scored.
      5. Crisis filter: percentile computed EXCLUDING current month t;
         strict `>` comparison (not >=); smoothing min_periods=1; z-scores
         min_periods=12; dense ranking (not ordinal); neutrality fill that
         excludes sectors already in EITHER bucket (fixed a long/short
         double-count bug in the builder's version).
      6. Beta/exposure window INCLUDES month t (df.loc[:end].tail(36);
         the builder was one month stale).
      7. Ridge(4.0), 36m lookback / 24m min observations — kept (confirmed).
      8. Pipeline kept: hysteresis entry 3 / exit 6 / dwell 2 / min bucket 4;
         water-fill 25% long / 15% short caps, 20% gross each side; 12% vol
         target, 12m trailing + 3m smoothing (min_periods=1), scaler capped
         1.0x in crisis; crisis = VIX & HY-IG >= 70th pct of trailing 120m,
         AND logic, 1m on / 3m off, 50% cut.
  - What we implemented: the full pipeline above, faithful to their code.
  - Deviations: FRED macro series assembled locally (see ASSUMPTIONS A2-A4);
    monthly month-end signals + next-open execution per house convention
    (their code trades at month-end close — same signal timing, execution
    convention differs); universe-aware NaN handling (XLRE pre-2015);
    ZERO costs per their code (house 2bps NOT applied — their convention).
  - Known unfixable data deviations: UMICH headline sentiment (theirs:
    Expectations sub-index); INDPRO 12m % change proxy for PMI (theirs:
    ISM PMI diffusion; NAPM removed from FRED Jun 2016, so their PMI xlsx
    is unverifiable); HY OAS spliced series (theirs: HY-minus-IG two-leg
    spread — IG leg unavailable on FRED with history).
  - Validation: VERIFIED NEGATIVE. The macro engine shows no out-of-sample
    predictive power: rank-IC ~0.0075, t-stat 0.27 over 210 months. Their
    claimed 3.17% / 0.7082 / -6.72% (Mar 2010-Dec 2024) does NOT replicate.
    Faithful-code replication on the same window, re-measured 2026-11-14
    (data to 2026-10-29; Convention-A Bm relabel below):
    monthly-sampled 0.22% / 0.04 / -17.65% (our 11-ticker universe;
    daily-sampled 0.22% / 0.04 / -18.78%); full window 2009-03-31 ->
    2026-10-29: 0.23% / 0.04 / -18.78%. The previously recorded
    0.68% / 0.16 / -8.30% (monthly) and 0.68% / 0.11 / -12.45% (daily)
    do NOT reproduce from the current code on the stated window — the
    true old code (pre-fix, calendar labels) gives 0.23% / 0.04 /
    -18.71% daily and 0.23% / 0.04 / -17.58% monthly, so the gap is
    pre-existing, not caused by the timing fix (which moves the paper
    window by ~0.01pp). The forensic reference implementation
    (/tmp/hec/hec_faithful.py) is no longer available to re-derive the
    0.68% figure from. (An interim 2.11%/0.37/-17.53% figure from the
    forensic handoff was not reproducible from the final faithful code
    and is superseded.)
    Kept as a DOCUMENTED NEGATIVE — do not delete; the failure mode
    (data-snooped 42-feature macro model, 24-36m windows) is instructive.

Macro-Driven Sector Rotation (HEC Lausanne, Fall 2025)
======================================================
Student project (flashlasagna): trade SPDR sector ETFs long/short,
market-neutral, driven by macro-factor exposures estimated with rolling
Ridge regressions.

Pipeline (per their actual code):
  1. 9 macro signals -> 42 engineered features (11 raw + 7 logs + 9 raw
     1m diffs + 9 raw 3m diffs + 6 yield-curve dummies), 1-month
     availability lag, 24m rolling z-score (min_periods=12; dummies not
     z-scored).
  2. Per-sector Ridge (alpha=4.0, 36m lookback incl. month t, 24m min) of
     sector monthly returns on factors -> forecast r_hat = a + b'z.
  3. Dense-rank hysteresis -> 20% gross long / 20% gross short,
     water-filled caps (25% long / 15% short single-sector).
  4. 12% vol target (12m trailing monthly, 3m smoothing min_periods=1,
     raw scaler clipped [0.25, 4.0]).
  5. Crisis filter: 50% cut when VIX AND credit spread > 70th pct of
     trailing 120m EXCLUDING current month (1m entry, 3m exit); vol scaler
     capped at 1.0x in crisis.

Modes:
  hec_macro  - full construction above

ALGORITHM INTUITION:
  Sectors have stable macro betas; ridge-estimated exposures map the current
  macro state into expected sector returns. Hysteresis ranking and
  water-filling keep turnover tradable; the crisis filter and vol target keep
  the market-neutral book alive through stress. It bets macro regimes are
  persistent enough that trailing-36m betas predict next month.
  FORENSIC NOTE: the bet does not pay — rank-IC ~0.0075 over 210 months
  means the forecasts are noise; the 42-feature / 24-36m-window design
  smells of data-snooping on the 2010-2024 window.

WHEN IT WORKS:
  In principle: trending macro regimes where sector factor exposures stay
  stable (e.g. sustained hiking/easing cycles, energy shocks).

WHEN IT DOESN'T:
  In practice (verified negative): regime breaks invalidate trailing betas;
  long flat-macro stretches where forecasts are noise; the 2011-2015
  commodity-bear and 2022 hiking cycle both produced deep drawdowns
  (-18.78% faithful replication on the paper window vs -6.72% claimed).

PAPER-UNIQUE ITEMS:
  Ridge alpha=4.0, 36m/24m beta window (incl. month t), dense-rank
  hysteresis entry<=3 / exit>=6, dwell>=2 months, min bucket 4, 20/20 gross,
  25%/15% caps, 12% vol target, raw scaler clip [0.25, 4.0], crisis = VIX &
  credit spread > 70th pct of 120m EXCLUDING t, AND logic, 1m in / 3m out,
  50% cut, scaler capped 1.0x in crisis, TCOST_BPS = 0. Their backtest:
  Mar 2010-Dec 2024, 3.17% ann, vol 4.78%, Sharpe 0.7082, MaxDD -6.72%,
  beta -0.05 — NOT replicated by faithful code (see SOURCE).

DRAWDOWN ANATOMY:
  - Episode: 2011-2015 commodity bear (our faithful replication)
    Cause: grinding bear in energy/materials; macro forecasts noise
    Mechanism: L/S book bled on both legs as trailing betas lagged
    Depth: part of the -18.78% full-window MaxDD (2009-2026, daily)
    Lesson: [observed] macro timing adds no protection in slow grinds.
  - Episode: 2020 COVID crash
    Cause: exogenous shock, factor exposures whipsawed
    Mechanism: crisis filter cut positions 50%; vol targeting prevented
      re-leveraging into the spike
    Lesson: the crisis filter is the drawdown control, not the ranking.
    [their claimed -6.72% not reproduced; our drawdown deeper]
  - Episode: 2022 hiking cycle (our faithful replication)
    Cause: abrupt policy pivot; trailing-36m betas invalidated
    Mechanism: inflation-beta ranking chased energy too late, short leg
      hurt by the bear-market rally structure
    Lesson: [observed] 36m lookback is too slow for policy pivots.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Strategy-specific: data/hec_validation_20261011.csv
  - Runner validation (trial 2026-11-14, 9 modes, 0 omitted):
    hec_macro 2020-06-30 -> 2026-11-13: -1.12% / -0.13 / -19.71%
    (was -1.20% / -0.14 / -19.39% on the Nov 11 run; fix moves
    ~+0.08pp). Runner window starts 2020-06-30 (panel trim to the
    declared 11-ETF universe + beta warmup) vs standalone
    2009-03-31 — a pre-existing runner-window difference, identical
    pre/post fix, so the before/after is apples-to-apples.
  - Forensic notes: /tmp/hec/ (hec_faithful.py reference implementation)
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
"""

import os

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": ["hec_macro_fred.csv"],
}

CITATIONS = {
    "HECMacro": (
        "HEC Lausanne Fall 2025 student project "
        "(flashlasagna). Macro-driven L/S sector rotation. "
        "https://github.com/flashlasagna/"
        "alternative-investments-sector-rotation-strategy"
    ),
}

ASSUMPTIONS = [
    "A1: Full pipeline per their ACTUAL CODE (not README): ridge(4.0, "
    "36m/24m, window incl. month t), dense-rank hysteresis rank<=3 in / "
    ">=6 out, dwell>=2, min bucket 4, 20/20 gross, 25%/15% caps, 12% vol "
    "target (12m trailing monthly, 3m smoothing min_periods=1, raw scaler "
    "clipped [0.25, 4.0]), crisis filter (VIX & spread > 70th pct of 120m "
    "EXCLUDING t, AND, 1m in / 3m out, 50% cut, scaler capped at 1.0x), "
    "TCOST_BPS = 0.",
    "A2: Macro series from FRED (VIXCLS, T10Y2Y, UMCSENT, PCOPPUSDM, "
    "DCOILWTICO, DTWEXBGS, WRESBAL) + Yahoo GC=F/HG=F for gold and the "
    "copper/gold ratio; cached in data/hec_macro_fred.csv (monthly, "
    "used as-is, not regenerated).",
    "A3: Credit spread = BAML HY OAS (2023+) spliced onto Moody's BAA minus "
    "10Y Treasury before (repo convention); their 'HY-IG' two-leg spread "
    "is unbuildable (IG leg unavailable on FRED with history).",
    "A4: PMI proxied by INDPRO 12m % change (theirs: ISM PMI diffusion; "
    "FRED NAPM removed Jun 2016, so their PMI xlsx is unverifiable); "
    "UMICH uses headline sentiment (theirs: Expectations sub-index).",
    "A5: Monthly month-end signals, next-open execution (their code trades "
    "at month-end close - same signal timing, execution differs); ZERO "
    "costs per their code (house 2bps NOT applied - their convention); "
    "no zero-filling through warmup.",
    "A6: Interior <=2-month gaps in macro series linearly interpolated "
    "(scattered Yahoo futures gaps); trailing-edge NaNs NOT filled. "
    "Ridge uses the common dropna(how='any') regression sample each month "
    "(>=24 of 36m; structural start-date gaps, e.g. DXY from 2006, "
    "handled honestly).",
    "A7: Feature set faithful to their signal_processing.py: 11 raw + "
    "7 LOG + 9 raw-1m-diffs + 9 raw-3m-diffs + 6 yield-curve regime "
    "dummies = 42 features; dummies computed on the 1m-lagged spread and "
    "NOT z-scored; z-scores use 24m window with min_periods=12.",
]

HERE = os.path.dirname(os.path.abspath(__file__))
MACRO_CSV = os.path.join(HERE, "data", "hec_macro_fred.csv")
SECTOR_PARQUET = os.path.join(HERE, "data", "sector_etf_prices_11.parquet")

HEC_MODE_REGISTRY = {
    "hec_macro": {
        # Per-algorithm ticker roles - logic reads tickers ONLY via
        # self.config["tickers"]; no ticker literals in Algo logic.
        "tickers": {
            "materials": "XLB",
            "energy": "XLE",
            "financials": "XLF",
            "industrials": "XLI",
            "technology": "XLK",
            "staples": "XLP",
            "utilities": "XLU",
            "healthcare": "XLV",
            "discretionary": "XLY",
            "realestate": "XLRE",
            "comms": "XLC",
            # NOTE: theirs uses 9 core only (XLRE/XLC commented out in
            # their config.py); we keep 11 for comparability with the
            # rest of the library.
        },
        "ridge_alpha": 4.0,
        "beta_lookback": 36,
        "beta_min": 24,
        "z_window": 24,
        "z_min_periods": 12,
        "entry_rank": 3,
        "exit_rank": 6,
        "dwell_min": 2,
        "min_bucket": 4,
        "gross_long": 0.20,
        "gross_short": 0.20,
        "cap_long": 0.25,
        "cap_short": 0.15,
        "vol_target": 0.12,
        "vol_lookback_months": 12,
        "vol_smooth_months": 3,
        "vol_clip_lo": 0.25,
        "vol_clip_hi": 4.0,
        "crisis_pct": 0.70,
        "crisis_window": 120,
        "crisis_min_on": 1,
        "crisis_min_off": 3,
        "crisis_cut": 0.50,
        "tcost_bps": 0.0,  # their code: TCOST_BPS = 0 ("you set to 0")
        "label": "HEC Lausanne macro-driven L/S sector rotation",
        "citation": (
            "HEC Lausanne Fall 2025 (flashlasagna); verified "
            "against their published code Oct 2026 - documented "
            "negative (no OOS predictive power)."
        ),
    },
}

# ---- Faithful feature set (from their signal_processing.py + config.py) ----
# 11 raw levels + 7 LOG_ + 9 D1_ (RAW diffs) + 9 D3_ (RAW diffs) + 6 YC dummies = 42
RAW_COLS = ["vix", "hy_ig", "y10_2y", "umich", "copper", "oil", "dxy", "fedres", "gold", "cg_ratio", "pmi_proxy"]
LOG_COLS_F = ["copper", "gold", "oil", "dxy", "vix", "fedres", "cg_ratio"]
DIFF_COLS_F = [
    "umich",
    "pmi_proxy",
    "y10_2y",
    "hy_ig",
    "oil",
    "dxy",
    "vix",
    "fedres",
    "cg_ratio",
]  # NOTE: raw diffs, NOT log diffs


def _engineer_features_faithful(macro):
    """Faithful to their signal_processing.py: raw levels + safe logs + raw
    1m/3m diffs + yield-curve regime dummies, then 1m availability lag."""
    m = macro.copy()
    feats = pd.DataFrame(index=m.index)
    for c in RAW_COLS:
        if c in m.columns:
            feats[c] = m[c]
    for c in LOG_COLS_F:
        s = m[c].copy()
        s[~(s > 0)] = np.nan  # _safe_log: NaN where not strictly positive
        feats[f"LOG_{c}"] = np.log(s)
    for c in DIFF_COLS_F:
        feats[f"D1_{c}"] = m[c].diff(1)
        feats[f"D3_{c}"] = m[c].diff(3)
    # yield-curve regime dummies on the (pre-lag) spread; shift(1) below
    # lags them exactly like theirs
    yc = m["y10_2y"]
    feats["YC_EXPANSION"] = (yc > 0).astype(int)
    feats["YC_CONTRACTION"] = (yc <= 0).astype(int)
    feats["YC_DEEP_INVERSION"] = (yc <= -0.50).astype(int)
    feats["YC_MILD_INVERSION"] = ((yc > -0.50) & (yc <= 0)).astype(int)
    feats["YC_FLAT"] = ((yc > 0) & (yc <= 0.50)).astype(int)
    feats["YC_STEEP"] = (yc > 0.50).astype(int)
    # 1-month availability lag on EVERYTHING (theirs shifts post-dummy too)
    return feats.shift(1)


def _zscore_faithful(feats, window=24, min_periods=12):
    """Their zscore_signals: 24m window, min_periods=12, binary dummies
    NOT z-scored."""

    def _is_binary(s):
        vals = s.dropna().unique()
        return len(vals) <= 2 and set(np.round(vals, 0)).issubset({0, 1})

    mu = feats.rolling(window, min_periods=min_periods).mean()
    sd = feats.rolling(window, min_periods=min_periods).std()
    z = (feats - mu) / sd.replace(0.0, np.nan)
    bincols = [c for c in feats.columns if _is_binary(feats[c])]
    if bincols:
        z[bincols] = feats[bincols]
    return z.replace([np.inf, -np.inf], np.nan)


def _water_fill(members, gross, cap):
    """Iterative water-filling: equal weights capped at `cap`, exact gross."""
    members = list(members)
    if not members or gross <= 0:
        return {}
    w = {s: gross / len(members) for s in members}
    for _ in range(50):
        over = [s for s in members if w[s] > cap + 1e-12]
        if not over:
            break
        excess = sum(w[s] - cap for s in over)
        for s in over:
            w[s] = cap
        rest = [s for s in members if s not in over]
        if not rest:
            break
        add = excess / len(rest)
        for s in rest:
            w[s] += add
    # renormalize to exact gross (float dust)
    tot = sum(w.values())
    if tot > 0:
        w = {s: v / tot * gross for s, v in w.items()}
    return w


class HECMacroSector(Algo):
    """HEC Lausanne macro-driven long/short sector rotation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="hec_macro", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = dict(HEC_MODE_REGISTRY[mode])
        tickers = self.config["tickers"]
        self.tickers = list(tickers.values())
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="hec_macro", **kwargs):
        return cls(mode=mode, **kwargs)

    def _load_macro(self):
        if not os.path.exists(MACRO_CSV):
            raise FileNotFoundError(f"HEC macro cache missing: {MACRO_CSV}")
        m = pd.read_csv(MACRO_CSV, index_col=0, parse_dates=True)
        return m

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        cfg = self.config
        tickers = self.tickers
        px = prices_daily[tickers].dropna(how="all")
        px_m = px[px.notna().any(axis=1)].resample("ME").last()
        rets_m = px_m.pct_change()

        macro = self._load_macro()
        feats = _engineer_features_faithful(macro)
        z = _zscore_faithful(feats, window=cfg["z_window"], min_periods=cfg["z_min_periods"])
        feat_cols = list(z.columns)

        # --- crisis filter (faithful compute_crisis_flag: trailing 120m
        # percentile EXCLUDING current t, strict > comparison, AND logic,
        # 1m on / 3m off, counters reset on transition) ---
        def _rolling_pct_excl(x, window, p):
            vals = []
            arr = x.values
            for i in range(len(arr)):
                hist = arr[max(0, i - window) : i]  # up to t-1, NOT including t
                if len(hist) == 0 or np.all(np.isnan(hist)):
                    vals.append(np.nan)
                else:
                    vals.append(np.nanpercentile(hist, p * 100.0))
            return pd.Series(vals, index=x.index)

        vix = macro["vix"].copy()
        cs = macro["hy_ig"].copy()
        vix_thr = _rolling_pct_excl(vix, cfg["crisis_window"], cfg["crisis_pct"])
        cs_thr = _rolling_pct_excl(cs, cfg["crisis_window"], cfg["crisis_pct"])
        raw = (vix > vix_thr) & (cs > cs_thr)  # strict >, theirs
        raw = raw.fillna(False)
        # hysteresis state machine (1m on / 3m off), counters reset on transition
        crisis_vals, in_crisis, on_c, off_c = [], False, 0, 0
        for flag in raw:
            if in_crisis:
                if flag:
                    on_c += 1
                    off_c = 0
                else:
                    off_c += 1
                    if off_c >= cfg["crisis_min_off"]:
                        in_crisis = False
                        on_c = off_c = 0
            else:
                if flag:
                    on_c += 1
                    if on_c >= cfg["crisis_min_on"]:
                        in_crisis = True
                        on_c = off_c = 0
                else:
                    off_c += 1
                    on_c = 0
            crisis_vals.append(in_crisis)
        crisis = pd.Series(crisis_vals, index=raw.index).fillna(False).astype(bool)

        # --- monthly signal loop ---
        month_ends = px_m.index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=tickers)
        bucket = {s: "none" for s in tickers}  # long / short / none
        dwell = {s: 0 for s in tickers}
        lb, bmin = cfg["beta_lookback"], cfg["beta_min"]

        for me in month_ends:
            # investable universe this month (NaN-aware, e.g. XLRE pre-2015)
            zrow = z.loc[me] if me in z.index else None
            if zrow is None or zrow.isna().any():
                continue
            # trailing lb months INCLUDING me (theirs: df.loc[:end].tail(lb))
            hist = rets_m.loc[:me].iloc[-lb:]
            avail = [s for s in tickers if hist[s].count() >= bmin and not pd.isna(rets_m[s].loc[me])]
            if len(avail) < 2 * cfg["min_bucket"]:
                continue
            # feature-adaptive: use features with valid z-scores this month
            # (macro panel has structural start-date gaps, e.g. DXY from 2006)
            ok_cols = [c for c in feat_cols if not pd.isna(zrow[c])]
            if len(ok_cols) < 10:
                continue
            # ridge forecasts (their exposure_model: dropna(how='any') over
            # y+X, 36m trailing window, min 24 obs, Ridge(4.0))
            fc = {}
            reg = pd.concat([hist[avail], z.loc[hist.index][feat_cols]], axis=1).dropna(how="any")
            if len(reg) < bmin:
                continue
            Xw = reg[feat_cols].values
            for s in avail:
                yw = reg[s].values
                model = Ridge(alpha=cfg["ridge_alpha"])
                model.fit(Xw, yw)
                fc[s] = float(model.intercept_ + model.coef_ @ zrow[feat_cols].values)
            if len(fc) < 2 * cfg["min_bucket"]:
                continue
            fser = pd.Series(fc)
            # their dense ranking (ties share ranks); deterministic order
            fser = fser.sort_values(ascending=False, kind="mergesort")
            drank = fser.rank(method="dense", ascending=False).astype(int)
            ranked = list(fser.index)  # rank 1 = best
            rank = drank.to_dict()
            n = len(ranked)
            # hysteresis updates
            for s in tickers:
                if s not in rank:
                    if bucket[s] != "none":
                        bucket[s] = "none"
                        dwell[s] = 0
                    continue
                r = rank[s]
                b = bucket[s]
                if b == "long":
                    if r >= cfg["exit_rank"] and dwell[s] >= cfg["dwell_min"]:
                        bucket[s] = "none"
                        dwell[s] = 0
                    else:
                        dwell[s] += 1
                elif b == "short":
                    if r <= n - cfg["exit_rank"] + 1 and dwell[s] >= cfg["dwell_min"]:
                        bucket[s] = "none"
                        dwell[s] = 0
                    else:
                        dwell[s] += 1
                else:
                    if r <= cfg["entry_rank"]:
                        bucket[s] = "long"
                        dwell[s] = 1
                    elif r >= n - cfg["entry_rank"] + 1:
                        bucket[s] = "short"
                        dwell[s] = 1
            longs = [s for s in tickers if bucket[s] == "long"]
            shorts = [s for s in tickers if bucket[s] == "short"]
            # minimum bucket sizes for neutrality (fill by rank, excluding
            # sectors already in EITHER bucket -- theirs checks both)
            longset, shortset = set(longs), set(shorts)
            for s in ranked:
                if len(longs) >= cfg["min_bucket"]:
                    break
                if s not in longset and s not in shortset:
                    longs.append(s)
                    longset.add(s)
            for s in reversed(ranked):
                if len(shorts) >= cfg["min_bucket"]:
                    break
                if s not in longset and s not in shortset:
                    shorts.append(s)
                    shortset.add(s)
            wl = _water_fill(longs, cfg["gross_long"], cfg["cap_long"])
            ws = _water_fill(shorts, cfg["gross_short"], cfg["cap_short"])
            row = pd.Series(0.0, index=tickers)
            for s, wv in wl.items():
                row[s] = wv
            for s, wv in ws.items():
                row[s] -= wv
            # crisis cut
            if me in crisis.index and crisis.loc[me]:
                row *= 1.0 - cfg["crisis_cut"]
            Bm.loc[me] = row

        # --- vol targeting (faithful scale_to_target_vol: 12% target, 12m
        # trailing monthly window, raw scaler clipped [0.25, 4.0], 3m
        # smoothing with min_periods=1, scaler capped at 1.0x in crisis) ---
        scale_factors = []
        for me in Bm.index:
            win = rets_m.loc[:me].tail(cfg["vol_lookback_months"])
            w = Bm.loc[me].reindex(win.columns).fillna(0.0)
            port_hist = win.dot(w)
            realized = float(port_hist.std() * np.sqrt(12))
            scale = cfg["vol_target"] / realized if realized > 1e-12 else 1.0
            scale_factors.append(float(np.clip(scale, cfg["vol_clip_lo"], cfg["vol_clip_hi"])))
        f = pd.Series(scale_factors, index=Bm.index)
        f_sm = f.rolling(cfg["vol_smooth_months"], min_periods=1).mean()  # theirs: min_periods=1
        crisis_m = crisis.reindex(Bm.index).fillna(False).astype(bool)
        f_sm = f_sm.where(~crisis_m, np.minimum(f_sm, 1.0))  # crisis cap 1.0
        Bm = Bm.mul(f_sm, axis=0)

        # Convention A (fixed 2026-11-14, forensic audit batch 2): Bm is
        # labeled by CALENDAR month-ends (resample("ME").last() above), so
        # the runner's single shift would land new weights one trading day
        # late per month. Remap each label to the last trading day
        # at/before it, so the decision is recorded at the signal close
        # and the runner's shift executes from the next trading day.
        # (Signal computation above is untouched — only the labels move.)
        t_sig = [px.index[px.index <= me][-1] for me in Bm.index]
        Bm.index = pd.DatetimeIndex(t_sig)

        # --- to daily, next-open execution ---
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index)
        valid = B_d.abs().sum(axis=1) > 1e-12
        B_d = B_d.where(valid, 0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.fee = cfg["tcost_bps"] / 10000.0  # theirs: TCOST_BPS = 0
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Direct delegation (no strip): the monthly loop is NaN-aware
        # (XLRE pre-2015 etc.); stripping would discard history.
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: HECMacroSector for k in HEC_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HECMacroSector": ["hec_macro"]}


def _load_sector_prices():
    px = pd.read_parquet(SECTOR_PARQUET)
    return px


def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    print("Loading sector prices + HEC macro cache...")
    px = _load_sector_prices()
    for mode in HEC_MODE_REGISTRY:
        algo = HECMacroSector.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Convention-A port: B holds decision weights, so the single
        # execution shift puts positions on from the next trading day
        # (fixed 2026-11-14: Bm relabeled to last trading days; the old
        # unshifted (res.B * (res.X - 1)) port would now earn the decision
        # day at the new weights). res.equity is the same Convention-A
        # series (fees, if any, already applied inside AlgoResult).
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = res.equity
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
        # 1/N sector benchmark (NaN-aware: XLRE starts 2015)
        bench_rets = px.pct_change(fill_method=None).mean(axis=1, skipna=True)
        bench = (1 + bench_rets.fillna(0.0)).cumprod().loc[first:]
        try:
            plot_standard_dashboard(
                equity, bench, port.loc[first:], res.B.loc[first:], title=f"HEC Macro Sector Rotation ({mode})"
            )
        except Exception as e:
            # numpy>=2 compat (matplotlib fill_between vs np.row_stack) is
            # handled centrally in utils_plotting; this is a last-resort guard.
            print(f"  [plot skipped: {type(e).__name__}]")


if __name__ == "__main__":
    main()
