#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Neely, Rapach, Tu & Zhou (2010), "Out-of-Sample Equity
    Premium Prediction: Fundamental vs. Technical Analysis," Federal
    Reserve Bank of St. Louis Working Paper 2010-008A (fully open text);
    published as Neely, Rapach, Tu & Zhou (2014), "Forecasting the Equity
    Risk Premium: The Role of Technical Indicators," Management Science
    60(7), pp. 1772-1791.
  - URL: https://fraser.stlouisfed.org/title/9029/item/716554
         (FRB St. Louis WP 2010-008H, revised Aug 2013)
  - Status: verified replication of the 2010 working-paper spec
    (12 technical rules, simple-average pooling, Campbell-Thompson
    restrictions, gamma=5 mean-variance allocation). The 2014 published
    version uses the same architecture; its indicator menu differs
    slightly (documented below) and is offered as a labeled variant.
  - What we implemented: 12 binary monthly technical signals on SPY --
    MA(1,3/6/9/12), MOM(3/6/9/12), VOL(1,3/6/9/12) on on-balance volume --
    each mapped to a 1-month-ahead excess-return forecast via recursively
    estimated OLS with Campbell-Thompson restrictions (wrong-sign slope
    -> 0, negative forecast -> 0); POOL-TECH = simple average of the 12
    forecasts; mean-variance weight w = (1/5)*(f_hat/sigma2_hat) with
    sigma2_hat = trailing 60m variance of monthly excess returns,
    clipped to [0, 1.5] (paper) or [0, 1] (long-only variant).
  - Our deviations: SPY total-return (1993+) vs S&P 500 index (1927+);
    SPY share volume vs index volume for OBV; OOS window 2004-2026 vs
    paper 1960-2008; T-bill leg = BIL (from 2007-08; Fama-French daily
    RF used for excess-return econometrics throughout); initial
    estimation window 60 months (paper: 1927-1959).
  - Validation: Paper (2010 WP, 1960:01-2008:12): POOL-TECH R2_OS
    positive full-period (n.s.), 2.02% in recessions (sig. 5%), -0.52%
    in expansions; MA(1,12) CER gain (gamma=5) 3.07% full / 0.97%
    expansions / 14.97% recessions; POOL-ALL 1.97% full. Ours: see
    main() output and WHERE TO FIND RESULTS.

NEELY-RAPACH-TU-ZHOU TECHNICAL-INDICATOR EQUITY-PREMIUM TIMING
=============================================================
Puts practitioner technical rules (moving-average, momentum, volume)
through the same econometric machinery academics use for macro
predictors: each binary rule becomes a regressor in a recursively
estimated predictive regression for next month's equity premium, with
Campbell-Thompson economic restrictions, and the 12 individual
forecasts are pooled by simple averaging. A mean-variance investor
(gamma=5) then sizes equity exposure from the pooled forecast.

ALGORITHM INTUITION:
  Bets that trend-following technical rules detect the typical decline
  in the equity premium near business-cycle peaks -- the paper's core
  finding is that technical rules and macro fundamentals capture
  complementary pieces of return predictability, with technicals
  working best when prices are breaking down. Pooling 12 rules by
  simple average acts as shrinkage: no single rule has to be right.

WHEN IT WORKS:
  Recessions and late-cycle breakdowns -- the paper shows R2_OS of
  1.5-3% and CER gains above 10% concentrated in NBER recessions.
  Technical forecasts fall below the historical mean during downturns,
  cutting equity exposure before the worst months.

WHEN IT DOESN'T:
  Expansions -- the paper's POOL-TECH R2_OS is -0.52% in expansions;
  eleven of twelve individual rules have negative R2_OS outside
  recessions. In steady bull markets the pooled forecast hugs the
  historical mean and the strategy behaves like a de-levered index.

PAPER-UNIQUE ITEMS:
  - 12 binary signals, monthly: MA(1,l): 1 if short MA >= long MA;
    MOM(m): 1 if P_t >= P_{t-m}; VOL(1,l): 1 if short MA of on-balance
    volume >= long MA of OBV; l, m in {3,6,9,12}. OBV_t = sum of
    signed monthly share volume.
  - Recursive (expanding) OLS of log excess return on lagged signal;
    Campbell-Thompson restrictions: slope set to 0 when negative,
    forecast floored at 0.
  - POOL-TECH = simple average of the 12 forecasts (paper's "simple
    pooling"; elaborate weighting underperforms per Timmermann 2006).
  - Mean-variance weight w = (1/5)*(f_hat/sigma2_hat), sigma2_hat =
    trailing 60-month variance of monthly log excess returns, w in
    [0, 1.5] (paper spec; "pooltech_mv", "ma112_mv") or [0, 1]
    ("pooltech_longonly").
  - The 2014 published version's indicator menu is {(1,9),(1,12),
    (2,9),(2,12),(3,9),(3,12)} MA, {(9),(12)} MOM, same six pairs for
    VOL; offered as mode "pooltech_2014menu" (labeled reconstruction
    of the menu; pooling/weighting per the 2010 spec).
  - Replication status: verified (2010 spec).

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (out-of-sample for us, in-sample tail for paper)
    Cause: grinding bear with technical signals whipsawing
    Mechanism: binary signals flip as oversold bounces trigger MA
    crosses; the pooled forecast stays near zero and the CT floor
    keeps weights low -- the strategy de-risks but slowly.
    Recovery: re-risks as the pooled forecast turns positive on the
    sustained 2009 uptrend.
    Lesson: the CT floor (forecast >= 0) makes this a "cautious bull"
    timer: it cuts exposure fast in breakdowns but needs a confirmed
    trend to rebuild it.
    [inferred from paper Figures 3-4; observed behavior on our window]
  - Episode: 2020 COVID crash + V-recovery
    Cause: one-month crash followed by immediate rebound
    Mechanism: March 2020 collapse drives forecasts to the CT floor
    (weight -> 0); the April-June rebound happens while the pooled
    forecast is still pinned down -- classic timer's whipsaw.
    Recovery: weights rebuild over 2-3 months as MAs turn up.
    Lesson: monthly technical timing structurally misses V-shaped
    recoveries; the paper's gains come from prolonged recessions,
    not sharp shocks.
    [observed on our window]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: research/academic_pre2024_hunt_20261012.md
    (R2_OS and CER-gain validation table vs paper Tables I-II)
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.signals import _last_tradable_day_index

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["SPY", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["spy_ohlc_daily.parquet", "french_rf_daily.parquet"],
    "csv": [],
}

# ---------------------------------------------------------------------------
# Paper spec constants (Neely, Rapach, Tu & Zhou 2010 WP 2010-008A)
# ---------------------------------------------------------------------------
LOOKBACKS = [3, 6, 9, 12]  # l, m in {3,6,9,12}
GAMMA = 5.0  # risk aversion (paper: 5)
W_MAX_PAPER = 1.5  # paper: equity weight in [0%, 150%]
W_MAX_LONGONLY = 1.0
VAR_WIN = 60  # 5-year rolling window for variance (paper)
INIT_MONTHS = 60  # initial estimation window (paper: 1927-1959)

# 2010 WP rule menu: MA(1,l), MOM(m), VOL(1,l) on OBV  -> 12 rules
RULES_2010 = [("MA", 1, l) for l in LOOKBACKS] + [("MOM", m) for m in LOOKBACKS] + [("VOL", 1, l) for l in LOOKBACKS]
# 2014 published-version menu: (s,l) in {1,2,3}x{9,12}, MOM 9/12
RULES_2014 = (
    [("MA", s, l) for s in (1, 2, 3) for l in (9, 12)]
    + [("MOM", m) for m in (9, 12)]
    + [("VOL", s, l) for s in (1, 2, 3) for l in (9, 12)]
)

# Ticker roles live in MODE_REGISTRY["tickers"] (per-algorithm);
# Algo logic reads them from config, never ticker literals.


class NRTZTechTiming(Algo):
    """Neely-Rapach-Tu-Zhou (2010/2014) technical-indicator timing."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="pooltech_mv", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        cfg = config or MODE_REGISTRY[mode]
        self.tickers_cfg = cfg["tickers"]
        self.equity = self.tickers_cfg["equity"]
        self.cash = self.tickers_cfg["cash"]
        if mode == "pooltech_2014menu":
            self.rules = RULES_2014
        else:
            self.rules = RULES_2010
        self.single_rule = ("MA", 1, 12) if mode == "ma112_mv" else None
        self.w_max = W_MAX_LONGONLY if mode == "pooltech_longonly" else W_MAX_PAPER
        self.tickers = [self.equity, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="pooltech_mv", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown NRTZTechTiming mode: {mode}")
        return cls(mode=mode, config=MODE_REGISTRY[mode], **kwargs)

    # ------------------------------------------------------------------
    # Data: monthly SPY closes + SPY volume (OBV) + FF daily RF -> monthly
    # ------------------------------------------------------------------
    def _load_monthly_inputs(self, prices_daily):
        px = prices_daily[[self.equity]].copy()
        px = px.dropna()
        td = _last_tradable_day_index(px.index)
        px_m = px.loc[td, self.equity]

        # Monthly SPY share volume -> on-balance volume (paper: index volume)
        _spy_ohlc = "data/spy_ohlc_daily.parquet"
        if not os.path.exists(_spy_ohlc):
            raise FileNotFoundError(
                f"{_spy_ohlc} missing. Build it with the FMP pull (see strategy_bearfade.py header)."
            )
        vol_d = pd.read_parquet(_spy_ohlc)["volume"]
        vol_d = vol_d[vol_d.index.isin(px.index)]
        vol_m = vol_d.groupby(vol_d.index.to_period("M")).sum()
        vol_m.index = vol_m.index.to_timestamp("M")  # month-end stamps
        # Fama-French daily RF (percent) -> monthly gross RF
        rf_d = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
        rf_d = rf_d[rf_d.index.isin(px.index)]
        rf_m = (1.0 + rf_d).groupby(rf_d.index.to_period("M")).prod() - 1.0
        rf_m.index = rf_m.index.to_timestamp("M")
        # align both to last-tradable-day labels
        month_ends = td.to_period("M").to_timestamp("M")
        vol_m = vol_m.reindex(month_ends)
        vol_m.index = td
        rf_m = rf_m.reindex(month_ends)
        rf_m.index = td
        vol_m = vol_m.reindex(px_m.index).fillna(0.0)
        rf_m = rf_m.reindex(px_m.index).fillna(0.0)

        return px_m, vol_m, rf_m

    # ------------------------------------------------------------------
    # 12 binary technical signals (paper eq. 4, 6, 8)
    # ------------------------------------------------------------------
    def _signals(self, px_m, vol_m):
        S = pd.DataFrame(index=px_m.index)
        for rule in self.rules:
            kind = rule[0]
            if kind == "MA":
                _, s, l = rule
                ma_s = px_m.rolling(s).mean()
                ma_l = px_m.rolling(l).mean()
                S[f"MA({s},{l})"] = (ma_s >= ma_l).astype(float)
            elif kind == "MOM":
                _, m = rule
                S[f"MOM({m})"] = (px_m >= px_m.shift(m)).astype(float)
            else:  # VOL on on-balance volume
                _, s, l = rule
                d = np.sign(px_m.diff()).fillna(0.0)
                obv = (vol_m * d).cumsum()
                ma_s = obv.rolling(s).mean()
                ma_l = obv.rolling(l).mean()
                S[f"VOL({s},{l})"] = (ma_s >= ma_l).astype(float)
        return S

    # ------------------------------------------------------------------
    # Recursive OLS forecasts with Campbell-Thompson restrictions
    # ------------------------------------------------------------------
    def _forecasts(self, S, r_ex):
        """r_ex: monthly log excess returns (r_ex[t] = return FOR month t,
        known at end of month t). At signal date t (end of month t) we
        estimate OLS on pairs (S_{k-1}, r_k), k = 1..t, and forecast
        r_{t+1} using S_t. Forecasts are stored at the signal-date index.
        Campbell-Thompson restrictions: slope set to 0 when negative,
        forecast floored at 0."""
        cols = list(S.columns)
        if self.single_rule is not None:
            cols = [c for c in cols if c == "MA(1,12)"]
        F = pd.DataFrame(index=S.index, columns=cols, dtype=float)
        H = pd.Series(index=S.index, dtype=float)  # historical-mean benchmark
        n = len(S)
        s_vals = S[cols].values
        r_vals = r_ex.values
        for t in range(INIT_MONTHS, n - 1):
            y = r_vals[1 : t + 1]  # r_1 .. r_t  (known at end of t)
            x = s_vals[0:t]  # S_0 .. S_{t-1}
            m = min(len(x), len(y))
            x, y = x[-m:], y[-m:]
            if np.isnan(y).any():
                continue
            H.iloc[t] = y.mean()
            for j, c in enumerate(cols):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                xj = x[:, j] if x.ndim == 2 else x
                # per-rule OLS (paper: one predictive regression per rule)
                Xdj = np.column_stack([np.ones_like(xj), xj])
                bj, *_ = np.linalg.lstsq(Xdj, y, rcond=None)
                aj, bjj = bj[0], bj[1]
                if bjj < 0:  # CT sign restriction
                    bjj = 0.0
                f = aj + bjj * s_vals[t, j]  # forecast r_{t+1} with S_t
                F.iloc[t, j] = max(f, 0.0)  # CT floor at 0
        pool = F.mean(axis=1)
        return F, pool, H

    def _compute_monthly_weights(self, prices_daily):
        px_m, vol_m, rf_m = self._load_monthly_inputs(prices_daily)
        # Monthly log returns / log excess returns (paper: cont. compounded)
        r = np.log(px_m / px_m.shift(1))
        rf_log = np.log(1.0 + rf_m)
        r_ex = r - rf_log

        S = self._signals(px_m, vol_m)
        # Estimation must start where volume (hence VOL/OBV signals) is
        # valid; keep 13m of price history before that for signal lookbacks.
        v0 = vol_m[vol_m > 0].index[0]
        cut = px_m.index.get_loc(v0)
        buf = px_m.index[max(0, cut - 13)]
        S_full, r_ex_full = S, r_ex  # noqa: F841 -- tuple/annotated/multi-target assign; left as-is
        S, r_ex = S.loc[buf:].copy(), r_ex.loc[buf:].copy()
        # rebase: estimation frame starts at v0
        S_e, r_e = S.loc[v0:].copy(), r_ex.loc[v0:].copy()

        F_e, pool_e, hist_e = self._forecasts(S_e, r_e)
        # map back to the full monthly index
        F = pd.DataFrame(index=S_full.index, columns=F_e.columns, dtype=float)
        F.loc[F_e.index] = F_e.values
        pool = pd.Series(index=S_full.index, dtype=float)
        pool.loc[pool_e.index] = pool_e.values
        hist = pd.Series(index=S_full.index, dtype=float)
        hist.loc[hist_e.index] = hist_e.values

        # Mean-variance weight from pooled forecast (paper eq.: w=(1/g)(f/s2))
        sig2 = r_ex.rolling(VAR_WIN).var()
        # R2_OS / CER bookkeeping (diagnostic, stored for main())
        self._diag = {"pool": pool, "hist": hist, "r_ex": r_ex, "sig2": sig2}
        w = (1.0 / GAMMA) * (pool / sig2)
        w = w.clip(0.0, self.w_max).fillna(0.0)

        B_m = pd.DataFrame(0.0, index=px_m.index, columns=self.tickers)
        B_m[self.equity] = w
        B_m[self.cash] = 1.0 - w
        # No allocation before the first OOS forecast exists
        first = pool.first_valid_index()
        if first is not None:
            B_m.loc[:first] = 0.0
            B_m.loc[first:, self.equity] = w.loc[first:]
            B_m.loc[first:, self.cash] = 1.0 - w.loc[first:]
        return B_m

    def r2_os_cer(self):
        """Paper Table I/II diagnostics. Forecasts stored at signal date t
        are for month t+1, so realized values are r_ex shifted by -1.
        R2_OS = 1 - MSE(pool)/MSE(histmean). CER gain = (U_pool - U_hist)
        * 1200 with U = mean - 0.5*gamma*var of the realized OOS
        portfolio excess return (paper's utility metric)."""
        d = self._diag
        pool, hist, r_ex = d["pool"], d["hist"], d["r_ex"]
        re1 = r_ex.shift(-1)  # realized month-t+1 excess, aligned to signal t
        valid = pool.notna() & hist.notna() & re1.notna()
        pool, hist, re1 = pool[valid], hist[valid], re1[valid]
        r2 = 1.0 - ((re1 - pool) ** 2).sum() / ((re1 - hist) ** 2).sum()
        sig2 = d.get("sig2")
        if sig2 is None:
            sig2 = r_ex.rolling(VAR_WIN).var()
        sig2 = sig2.reindex(pool.index).ffill()
        w_pool = ((1.0 / GAMMA) * (pool / sig2)).clip(0.0, self.w_max)
        w_hist = ((1.0 / GAMMA) * (hist / sig2)).clip(0.0, self.w_max)
        rp_pool = w_pool * re1
        rp_hist = w_hist * re1
        u_pool = rp_pool.mean() - 0.5 * GAMMA * rp_pool.var()
        u_hist = rp_hist.mean() - 0.5 * GAMMA * rp_hist.var()
        cer = (u_pool - u_hist) * 1200.0
        vidx = valid[valid].index
        return float(r2), float(cer), vidx[0], vidx[-1]

    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: both SPY and BIL valid (BIL from 2007).
        # B_m is zeros before the first OOS forecast anyway.
        px = prices_daily[self.tickers].dropna()
        return px.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            B_m = self._compute_monthly_weights(prices_daily)
        else:
            B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:, self.tickers].sort_index()
        px = px.dropna(how="all")
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] = target weights decided at close t;
        # the runner/library consumer applies the single execution shift.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {
    "pooltech_mv": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "NRTZ pooled technical-indicator timing, MV [0,150%] (paper spec)",
        "citation": (
            "Neely, Rapach, Tu & Zhou (2010/2014): 12 binary "
            "MA/momentum/OBV-volume rules -> recursive OLS forecasts "
            "(Campbell-Thompson) -> POOL-TECH -> gamma=5 MV weight."
        ),
    },
    "pooltech_longonly": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "NRTZ pooled technical-indicator timing, MV capped [0,100%]",
        "citation": ("Neely, Rapach, Tu & Zhou (2010/2014), long-only variant of the paper's [0,150%] MV rule."),
    },
    "ma112_mv": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "NRTZ best single rule MA(1,12) + MV [0,150%]",
        "citation": ("Neely, Rapach, Tu & Zhou (2010): MA(1,12) was the best single technical rule (CER 3.07%)."),
    },
    "pooltech_2014menu": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "NRTZ 2014 published indicator menu + MV [0,150%]",
        "citation": (
            "Neely, Rapach, Tu & Zhou (2014, Mgmt Sci): published indicator menu on the 2010 econometric chassis."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NRTZTechTiming": ["pooltech_mv", "pooltech_longonly", "ma112_mv", "pooltech_2014menu"]}


def main():
    import tempfile

    from utils_plotting import compute_stats

    _src = os.environ.get("TAA_PRICES_FROZEN", os.path.join(tempfile.gettempdir(), "taa_prices_frozen.csv"))
    px = pd.read_csv(_src, index_col=0, parse_dates=True)
    print("=" * 72)
    print("NEELY-RAPACH-TU-ZHOU (2010/2014) TECHNICAL-INDICATOR TIMING")
    print("Paper: POOL-TECH R2_OS >0 full (2.02% recessions); MA(1,12) CER")
    print("  3.07% full / 14.97% recessions (1960-2008, gamma=5).")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = NRTZTechTiming.from_registry(mode)
        res = algo.run(px)
        r2, cer, d0, d1 = algo.r2_os_cer()
        # strategy CAGR/Sharpe/MaxDD on the traded window (Convention A shift)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + port).cumprod()
        stats = compute_stats(eq)
        print(f"\n--- {mode} ---")
        print(f"  OOS {d0.date()} -> {d1.date()}")
        print(f"  R2_OS (pool vs hist-mean): {r2:.3%}")
        print(f"  CER gain (ann. %, gamma=5): {cer:.2f}%")
        print(f"  traded CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  MaxDD {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
