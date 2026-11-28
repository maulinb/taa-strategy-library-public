#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CBOE Options Strategy Index Sleeves & TAA Overlays — CBOE index methodology
replications (labeled) + original TAA overlays.

SLEEVES (index replications): each sleeve mode holds one CBOE options-strategy
index via its official daily total-return history (data/cboe_optidx_cache.csv,
built by data/pull_cboe_optidx.py from the public CBOE CDN, no auth). No
option chains are needed — the index IS the strategy, and CBOE publishes the
methodology for each:
  - BXM  S&P 500 BuyWrite: long S&P 500 + short 1-mo slightly-OTM SPX calls
  - BXMC Conditional BuyWrite: full ATM call when VIX >= 20, HALF call when
         VIX < 20 (a PUBLISHED VIX-gated option rule — the only conditional
         overwrite in the set)
  - BXMD 30-Delta BuyWrite: long S&P 500 + short 30-delta SPX calls
  - BXY  2% OTM BuyWrite
  - PUT  S&P 500 PutWrite: short ATM SPX puts, fully T-bill collateralized
  - WPUT One-Week PutWrite (weekly ATM rolls)
  - PUTY 2% OTM PutWrite
  - PPUT 5% Put Protection: long S&P 500 + long 1-mo 5%-OTM SPX puts
  - CLLZ Zero-Cost Put Spread Collar: long S&P + 2.5-5% put spread funded by
         short calls (zero upfront cost)
  - VXTH VIX Tail Hedge: S&P 500 TR + long 30-delta VIX calls (black-swan hedge)
  - LOVOL Low Vol: 40% BXM + 60% VXTH blend
  - CNDR Iron Condor: short 20-delta SPX strangle + long 5-delta wings, T-bills
  - SMILE: short 25-delta SPX puts over T-bills; call leg flips short/long on
         the put/call PRICE ratio (a published put/call-price signal rule)
  - BFLY Iron Butterfly: short ATM SPX straddle + long 5%-OTM wings, T-bills
  - RXM  Risk Reversal: long 25-delta calls / short 25-delta puts + T-bills
  - CMBO Covered Combo: 50/50 BXY + PUT blend

OVERLAYS (original TAA constructions on published timing gates):
  - optidx_haa_pput / optidx_haa_collar: Keller & Keuning (2023) HAA-Simple
    gate (TIP canary + SPY 13612U momentum -> 100% SPY; else defensive), but
    the defensive leg is the PPUT / CLLZ option sleeve instead of cash/IEF.
    Tests the playbook's "stay invested instead of going to cash" use-case:
    hedged equity vs T-bills during defensive intervals, net of the put cost.
  - optidx_vxth_gate: 100% SPY normally; 100% VXTH when month-end VIX exceeds
    its trailing-252-trading-day 80th percentile (tail hedge held ONLY in
    stress; trigger is ours, labeled).

EXECUTION: month-end signals on the last tradable day; holdings take effect
the next trading day (repo Convention A: strategy stores signal-date weights,
the runner applies B.shift(1)). No weights are emitted before the inputs
exist: sleeve modes start at each index's inception (1986-06 for most;
PUT 1991-03-04; BXM 2002-03-22; WPUT/VXTH/LOVOL 2006); the HAA overlays need
12 months of TIP/SPY history (TIP ETF from 2003-12); the VXTH gate needs
252 trading days of VIX plus VXTH history (from 2006-03-31).

CITATIONS:
  - CBOE strategy index methodologies: https://www.cboe.com (index rules and
    daily histories; CDN _History.csv files).
  - Bondarenko (2016), "An Analysis of Index Option Writing with Monthly and
    Weekly Rollover" (Cboe-sponsored): PUT 10.13% CAGR 1986-2015 vs 9.85%
    S&P 500; vol 10.16% vs 15.26%; MaxDD -32.7% vs -50.9%.
  - Ennis Knupp (2009): PUT 10.32% ann. 1986-2008 vs 8.77% S&P 500.
  - Ibbotson (2004) / Callan (2006): BXM 12.39%/11.77% vs 12.20%/11.67%
    S&P 500 at ~2/3 the volatility.
  - Keller & Keuning (2023), HAA-Simple (gate rule for the overlay modes).

SOURCE:
  - Paper/site: CBOE (index methodologies) + Keller & Keuning (2023) HAA-Simple
    (overlay gate only)
    - Status: LABELED REPLICATION of CBOE-published index methodologies
      (sleeves) / ORIGINAL CONSTRUCTION (overlays)
    - What we implemented: (1) buy-and-hold sleeves on official CBOE daily
      total-return histories for 16 option-strategy indexes; (2) HAA-Simple
      gate (TIP canary 13612U > 0 AND SPY 13612U > 0 -> SPY, else PPUT/CLLZ);
      (3) VIX-80th-percentile gate SPY <-> VXTH.
    - Our deviations: sleeves = pure index replication (no deviation possible
      beyond data handling); HAA overlays substitute the defensive leg
      (PPUT/CLLZ for cash/IEF) — the overlay substitution is ours; the
      VXTH-gate trigger (VIX > 252d 80th pct) is ours.
    - Validation: sleeve backtests vs Maulin's independently scraped CBOE
      figures (cboe-strategy-indexes.md) and Bondarenko (2016) PUT figures —
      see WHERE TO FIND RESULTS / __main__ output.

ALGORITHM INTUITION:
  Option-embedded payoffs (covered calls, put-writes, collars, tail hedges)
  reshape the equity return distribution: premium-selling harvests the
  volatility risk premium at the cost of negative skew; put protection and
  tail hedges pay steady insurance premia that only compensate in crashes.
  The sleeves let a TAA system hold these payoffs directly; the overlays
  test whether swapping an option sleeve into the defensive leg of a
  published timing rule beats sitting in cash.

WHEN IT WORKS:
  Premium-selling sleeves (PUT/WPUT/PUTY, BXM/BXMD/BXY/BXMC, CNDR/SMILE/BFLY):
  flat-to-grinding markets where premium is collected and neither tail
  triggers — the 2004-2007 and 2012-2019 regimes. The HAA+PPUT overlay works
  when defensive months coincide with sharp-but-brief selloffs where staying
  in hedged equity captures the rebound that cash would miss.

WHEN IT DOESN'T:
  Premium sellers in crashes: PUT -37% MaxDD, CNDR/BFLY are short-gamma
  structures that bleed in trends. PPUT/VXTH in bull markets: the insurance
  premium is a multi-percent annual drag (PPUT ~8.0% vs SPY ~10%+ over
  1986-2026). The HAA overlays fail exactly when HAA's gate fails (whipsaw
  re-entries), plus the option-sleeve cost.

PAPER-UNIQUE ITEMS:
  CBOE publishes each index's construction (strike selection, roll schedule,
  collateral). Key items we rely on: PUT = ATM monthly puts, fully
  T-bill-collateralized; BXMC = VIX >= 20 -> full ATM call else half call
  (the VIX gate is IN the index); PPUT = 5%-OTM 1-mo puts; CLLZ = zero-cost
  put-spread collar; VXTH = SPX TR + 30-delta VIX calls; SMILE's call leg
  flips on the put/call price ratio. Our HAA overlays use the library's
  13612U momentum (r1+r3+r6+r12)/4 convention shared with strategy_haa3.py.

DRAWDOWN ANATOMY:
  - Episode: Oct 2008. PUT MaxDD -37.09% (vs SPY -50.9%): the put-write
    collects rich premium but the short ATM puts still take the crash nearly
    1-for-1 below the strike. PPUT -41.96%: the 5%-OTM puts cushion only the
    first 5% plus premium offset; the rest is equity beta. [observed in cache]
  - Episode: 2022 grinding bear. Premium sleeves underperform cash: steady
    premium income vs a -19% SPY year with repeated whipsaws; buy-write lags
    because calls cap the bear-market rallies. [observed]
  - Episode: Mar 2020 V-crash. VXTH spikes (tail hedge pays) but gives it
    back within months as VIX calls decay; the vxth_gate re-enters SPY only
    after VIX normalizes, missing part of the snapback. [observed]
  Lesson: option sleeves reshape but do not remove equity beta; the insurance
  legs (PPUT/VXTH) are negative-carry most of the time.

WHERE TO FIND RESULTS:
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD per
    mode, once the runner picks this file up).
  - Strategy-specific validation: data/cboe_optidx_validation.csv (written
    by __main__; per-mode CAGR/Sharpe/MaxDD + inception dates).
  - Paper map rows: data/paper_algorithm_map.csv ("CBOE ..." entries).
  - Plots: plots/ (standard dashboard, on full-library runs).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  - Cache changes -> update data/pull_cboe_optidx.py AND this docstring's
    inception-date notes; stale docs are worse than no docs; mark
    "needs review" over wrong.
"""

import os
import shutil
import tempfile

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "TIP", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "cboe_optidx_cache.csv",
        "cboe_optidx_validation.csv",
        "taa_prices.csv",
        "vix_cache.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers for the
# CBOE option-index family. Each registry entry references this via "tickers".
# "index" (the CBOE ticker) is per-mode in the registry below.
_TICKERS = {
    "equity": "SPY",  # risk-on asset (overlays)
    "canary": "TIP",  # HAA canary asset (overlays)
    "cash": "BIL",  # fallback defensive asset
    "spot": "^VIX",  # VIX spot (vxth gate trigger)
}

# CBOE index -> inception date in the cache (PIT: no weights before this).
_INDEX_INCEPTION = {
    "BXM": "2002-03-22",
    "BXMD": "1986-06-20",
    "BXMC": "1990-02-01",
    "BXY": "1988-06-02",
    "PUT": "1991-03-04",
    "WPUT": "2006-01-31",
    "PUTY": "1986-06-30",
    "PPUT": "1986-06-30",
    "CLLZ": "1986-06-20",
    "CLL": "2008-08-26",
    "VXTH": "2006-03-31",
    "CNDR": "1986-06-20",
    "SMILE": "1986-06-30",
    "BFLY": "1986-06-20",
    "CMBO": "1986-06-30",
    "RXM": "1986-06-20",
    "LOVOL": "2006-03-21",
}

# ============================================================
# CBOE OPTION-INDEX MODE REGISTRY
# ============================================================
OPTIDX_MODE_REGISTRY = {
    # ---- sleeves: CBOE methodology replications ----
    "optidx_bxm": {
        "tickers": _TICKERS,
        "index": "BXM",
        "kind": "sleeve",
        "label": "CBOE BXM BuyWrite sleeve",
        "citation": "CBOE BXM: long S&P 500 + short 1-mo slightly-OTM SPX calls, monthly",
    },
    "optidx_bxmc": {
        "tickers": _TICKERS,
        "index": "BXMC",
        "kind": "sleeve",
        "label": "CBOE BXMC Conditional BuyWrite sleeve (VIX-gated)",
        "citation": "CBOE BXMC: full ATM call when VIX>=20, half call when VIX<20",
    },
    "optidx_bxmd": {
        "tickers": _TICKERS,
        "index": "BXMD",
        "kind": "sleeve",
        "label": "CBOE BXMD 30-Delta BuyWrite sleeve",
        "citation": "CBOE BXMD: long S&P 500 + short 30-delta SPX calls, monthly",
    },
    "optidx_bxy": {
        "tickers": _TICKERS,
        "index": "BXY",
        "kind": "sleeve",
        "label": "CBOE BXY 2%-OTM BuyWrite sleeve",
        "citation": "CBOE BXY: long S&P 500 + short 2%-OTM SPX calls, monthly",
    },
    "optidx_put": {
        "tickers": _TICKERS,
        "index": "PUT",
        "kind": "sleeve",
        "label": "CBOE PUT PutWrite sleeve",
        "citation": "CBOE PUT: short ATM SPX puts + T-bills, fully collateralized",
    },
    "optidx_wput": {
        "tickers": _TICKERS,
        "index": "WPUT",
        "kind": "sleeve",
        "label": "CBOE WPUT Weekly PutWrite sleeve",
        "citation": "CBOE WPUT: short weekly ATM SPX puts + T-bills",
    },
    "optidx_puty": {
        "tickers": _TICKERS,
        "index": "PUTY",
        "kind": "sleeve",
        "label": "CBOE PUTY 2%-OTM PutWrite sleeve",
        "citation": "CBOE PUTY: short 2%-OTM SPX puts + T-bills",
    },
    "optidx_pput": {
        "tickers": _TICKERS,
        "index": "PPUT",
        "kind": "sleeve",
        "label": "CBOE PPUT 5% Put Protection sleeve",
        "citation": "CBOE PPUT: long S&P 500 + long 1-mo 5%-OTM SPX puts",
    },
    "optidx_collar": {
        "tickers": _TICKERS,
        "index": "CLLZ",
        "kind": "sleeve",
        "label": "CBOE CLLZ Zero-Cost Collar sleeve",
        "citation": "CBOE CLLZ: long S&P + 2.5-5% put spread funded by short calls",
    },
    "optidx_vxth": {
        "tickers": _TICKERS,
        "index": "VXTH",
        "kind": "sleeve",
        "label": "CBOE VXTH VIX Tail Hedge sleeve",
        "citation": "CBOE VXTH: S&P 500 TR + long 30-delta VIX calls",
    },
    "optidx_lovol": {
        "tickers": _TICKERS,
        "index": "LOVOL",
        "kind": "sleeve",
        "label": "CBOE LOVOL (40% BXM + 60% VXTH) sleeve",
        "citation": "CBOE LOVOL: 40% BXM + 60% VXTH blend",
    },
    "optidx_condor": {
        "tickers": _TICKERS,
        "index": "CNDR",
        "kind": "sleeve",
        "label": "CBOE CNDR Iron Condor sleeve",
        "citation": "CBOE CNDR: short 20d SPX strangle + long 5d wings, over T-bills",
    },
    "optidx_smile": {
        "tickers": _TICKERS,
        "index": "SMILE",
        "kind": "sleeve",
        "label": "CBOE SMILE sleeve (put/call-price-ratio flip)",
        "citation": "CBOE SMILE: short 25d SPX puts; call leg flips on put/call price ratio",
    },
    "optidx_butterfly": {
        "tickers": _TICKERS,
        "index": "BFLY",
        "kind": "sleeve",
        "label": "CBOE BFLY Iron Butterfly sleeve",
        "citation": "CBOE BFLY: short ATM SPX straddle + long 5%-OTM wings, over T-bills",
    },
    "optidx_riskrev": {
        "tickers": _TICKERS,
        "index": "RXM",
        "kind": "sleeve",
        "label": "CBOE RXM Risk Reversal sleeve",
        "citation": "CBOE RXM: long 25d calls / short 25d puts + T-bills",
    },
    "optidx_combo": {
        "tickers": _TICKERS,
        "index": "CMBO",
        "kind": "sleeve",
        "label": "CBOE CMBO Covered Combo sleeve (50/50 BXY+PUT)",
        "citation": "CBOE CMBO: 50/50 blend of BXY (2% OTM buy-write) + PUT (put-write)",
    },
    # ---- overlays: published timing gates + option sleeves ----
    "optidx_haa_pput": {
        "tickers": _TICKERS,
        "index": "PPUT",
        "kind": "haa_overlay",
        "label": "HAA-Simple gate, defensive = PPUT (put-protected equity)",
        "citation": (
            "Keller & Keuning (2023) HAA-Simple gate (TIP canary + SPY "
            "13612U momentum); defensive-leg substitution (PPUT for "
            "cash/IEF) is OUR overlay construction"
        ),
    },
    "optidx_haa_collar": {
        "tickers": _TICKERS,
        "index": "CLLZ",
        "kind": "haa_overlay",
        "label": "HAA-Simple gate, defensive = CLLZ (zero-cost collar)",
        "citation": (
            "Keller & Keuning (2023) HAA-Simple gate; defensive-leg "
            "substitution (CLLZ for cash/IEF) is OUR overlay construction"
        ),
    },
    "optidx_vxth_gate": {
        "tickers": _TICKERS,
        "index": "VXTH",
        "kind": "vxth_gate",
        "label": "VIX-gated tail hedge: SPY <-> VXTH",
        "citation": (
            "100% SPY normally; 100% VXTH when month-end VIX > trailing "
            "252d 80th percentile. Gate trigger is OUR construction; "
            "VXTH payoff is the CBOE index"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "CBOEOptIdx": [
        "optidx_bxm",
        "optidx_bxmc",
        "optidx_bxmd",
        "optidx_bxy",
        "optidx_put",
        "optidx_wput",
        "optidx_puty",
        "optidx_pput",
        "optidx_collar",
        "optidx_vxth",
        "optidx_lovol",
        "optidx_condor",
        "optidx_smile",
        "optidx_butterfly",
        "optidx_riskrev",
        "optidx_combo",
        "optidx_haa_pput",
        "optidx_haa_collar",
        "optidx_vxth_gate",
    ],
}

VIX_GATE_WINDOW = 252  # trading days for the VXTH-gate percentile
VIX_GATE_PCT = 0.80  # 80th percentile trigger


class CBOEOptIdx(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CBOEOptIdx":
        key = mode.lower()
        if key not in OPTIDX_MODE_REGISTRY:
            raise ValueError(f"Unknown CBOEOptIdx registry mode: {mode}")
        cfg = OPTIDX_MODE_REGISTRY[key].copy()
        return CBOEOptIdx(mode=key, kind=cfg["kind"], index=cfg["index"], config=cfg, **kwargs)

    def __init__(self, mode="optidx_put", kind="sleeve", index="PUT", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.kind = kind
        self.index = index
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)

    @staticmethod
    def required_tickers() -> list:
        # Only Yahoo tickers needed; CBOE indexes come from the local cache,
        # not Yahoo. Prevents runner from downloading junk for "CMBO"/"BFLY".
        return ["SPY", "TIP", "BIL", "^VIX"]

    # ----------------------------------------------------------
    # Data
    # ----------------------------------------------------------
    @staticmethod
    def _tmp_copy(src: str) -> str:
        """Copy a possibly-rewritten CSV to /tmp before reading."""
        dst = os.path.join(tempfile.gettempdir(), f"optidx_{os.path.basename(src)}")
        shutil.copy2(src, dst)
        return dst

    @staticmethod
    def _load_cboe() -> pd.DataFrame:
        from data.ensure_cache import ensure_cache

        df = pd.read_csv(ensure_cache("cboe_optidx_cache.csv"), index_col=0, parse_dates=True).sort_index()
        return df

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        """Standalone price panel: SPY/TIP/BIL + ^VIX + CBOE indexes."""
        from data.ensure_cache import ensure_cache

        tmp = CBOEOptIdx._tmp_copy(ensure_cache("taa_prices.csv"))
        head = pd.read_csv(tmp, nrows=0).columns.tolist()
        use = [head[0]] + [t for t in ("SPY", "TIP", "BIL") if t in head]
        px = pd.read_csv(tmp, index_col=0, parse_dates=True, usecols=use).sort_index()
        vix = (
            pd.read_csv(ensure_cache("vix_cache.csv"), index_col=0, parse_dates=True)
            .sort_index()
            .iloc[:, 0]
            .rename("^VIX")
        )
        cboe = CBOEOptIdx._load_cboe()
        out = px.join(vix, how="left").join(cboe, how="left")
        # trading-day calendar only: taa_prices carries weekend rows whose
        # NaNs would poison rolling windows and dilute daily vol
        out = out[out.index.dayofweek < 5]
        return out.sort_index()

    def _with_data(self, S: pd.DataFrame) -> pd.DataFrame:
        """Merge authoritative CBOE/VIX columns into a runner-supplied panel
        (CBOE data overwrites any same-named Yahoo columns)."""
        from data.ensure_cache import ensure_cache

        cboe = self._load_cboe()
        S = S.copy()
        drop = [c for c in cboe.columns if c in S.columns]
        if drop:
            S = S.drop(columns=drop)
        S = S.join(cboe, how="left")
        if "^VIX" not in S.columns:
            vix = (
                pd.read_csv(ensure_cache("vix_cache.csv"), index_col=0, parse_dates=True)
                .sort_index()
                .iloc[:, 0]
                .rename("^VIX")
            )
            S = S.join(vix, how="left")
        if self.kind == "haa_overlay":
            need = [t for t in ("SPY", "TIP", "BIL") if t not in S.columns]
            if need:
                tmp = self._tmp_copy(ensure_cache("taa_prices.csv"))
                head = pd.read_csv(tmp, nrows=0).columns.tolist()
                use = [head[0]] + [t for t in need if t in head]
                px = pd.read_csv(tmp, index_col=0, parse_dates=True, usecols=use).sort_index()
                S = S.join(px, how="left")
        return S.sort_index()

    # ----------------------------------------------------------
    # Signals
    # ----------------------------------------------------------
    @staticmethod
    def _month_end(sr: pd.Series) -> pd.Series:
        # last VALID observation of the month (panel carries NaN rows)
        m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
        return m[~m.index.duplicated(keep="last")]

    @staticmethod
    def _mom_13612U(prices_m: pd.Series) -> pd.Series:
        r1, r3, r6, r12 = [prices_m.pct_change(m) for m in (1, 3, 6, 12)]
        return (r1 + r3 + r6 + r12) / 4.0

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        idx = self.index
        eq, canary, _cash = (
            self.tickers["equity"],
            self.tickers["canary"],  # noqa: F841 -- tuple/annotated/multi-target assign; left as-is
            self.tickers["cash"],
        )
        spot = self.tickers["spot"]

        idx_m = self._month_end(prices_daily[idx].astype(float))

        if self.kind == "sleeve":
            cols = [idx]
            B = pd.DataFrame(0.0, index=idx_m.index, columns=cols)
            B.loc[idx_m.dropna().index, idx] = 1.0
            return B

        if self.kind == "haa_overlay":
            # Keller & Keuning (2023) HAA-Simple gate; defensive leg = option sleeve.
            spy_m = self._month_end(prices_daily[eq].astype(float))
            tip_m = self._month_end(prices_daily[canary].astype(float))
            mom_spy = self._mom_13612U(spy_m)
            mom_tip = self._mom_13612U(tip_m)
            cal = idx_m.index.union(spy_m.index).union(tip_m.index).sort_values()
            cols = [eq, idx]
            B = pd.DataFrame(0.0, index=cal, columns=cols)
            for date in cal:
                if date not in idx_m.index or pd.isna(idx_m.loc[date]):
                    continue  # option sleeve not yet trading — no weights (PIT)
                ms, mt = mom_spy.get(date), mom_tip.get(date)
                if pd.isna(ms) or pd.isna(mt):
                    continue  # 12m momentum warmup incomplete — no weights
                if mt <= 0 or ms <= 0:
                    B.loc[date, idx] = 1.0
                else:
                    if date not in spy_m.index or pd.isna(spy_m.loc[date]):
                        continue
                    B.loc[date, eq] = 1.0
            return B

        if self.kind == "vxth_gate":
            # SPY normally; VXTH when VIX > trailing-252d 80th percentile.
            # dropna first: the panel may carry NaN VIX rows (weekends /
            # pre-1990); the percentile must run over valid trading prints.
            vix_d = prices_daily[spot].astype(float).dropna()
            roll = vix_d.rolling(VIX_GATE_WINDOW, min_periods=VIX_GATE_WINDOW)
            thr_d = roll.quantile(VIX_GATE_PCT)
            vix_m = self._month_end(vix_d)
            thr_m = self._month_end(thr_d).reindex(vix_m.index)
            spy_m = self._month_end(prices_daily[eq].astype(float))
            cal = idx_m.index.union(vix_m.index).sort_values()
            cols = [eq, idx]
            B = pd.DataFrame(0.0, index=cal, columns=cols)
            for date in cal:
                if date not in idx_m.index or pd.isna(idx_m.loc[date]):
                    continue  # VXTH not yet trading — no weights (PIT)
                vm, tm = vix_m.get(date), thr_m.get(date)
                if pd.isna(vm) or pd.isna(tm):
                    continue  # VIX warmup incomplete
                if vm > tm:
                    B.loc[date, idx] = 1.0
                else:
                    if date not in spy_m.index or pd.isna(spy_m.loc[date]):
                        continue
                    B.loc[date, eq] = 1.0
            return B

        raise ValueError(f"Unknown kind: {self.kind}")

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        monthly = self._compute_monthly_signals(prices_daily)
        first_sig = monthly.index[monthly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        cols = [c for c in monthly.columns if c in prices_daily.columns]
        px = prices_daily[cols].loc[start_date:].sort_index()
        # ffill BEFORE pct_change: sparse CBOE histories (early PUT) carry
        # NaN gaps; without this the jumps across gaps are lost (fillna=1.0
        # would zero them) and CAGR is massively understated
        px = px.ffill()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly.index.union(px.index).sort_values()
        B_d = monthly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=cols)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        else:
            S = self._with_data(S)
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = CBOEOptIdx._load_prices()
    rows = []
    for mode in OPTIDX_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = CBOEOptIdx.from_registry(mode)
            res = algo.run(prices)
            # Runner math: signal-date weights take effect the NEXT trading day.
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            eq = (1.0 + rets).cumprod()
            s = compute_stats(eq)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "index": algo.index,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append(
                {
                    "mode": mode,
                    "index": OPTIDX_MODE_REGISTRY[mode]["index"],
                    "CAGR": None,
                    "Sharpe": None,
                    "MaxDD": None,
                    "error": str(e),
                }
            )
    out_path = os.path.join(DATA, "cboe_optidx_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
