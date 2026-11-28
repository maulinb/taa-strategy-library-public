#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DANIEL & MOSKOWITZ (2016, JFE) — DYNAMIC MOMENTUM / MOMENTUM CRASHES.
=====================================================================
Standard 12-1 cross-sectional momentum on PIT S&P 500 stocks (long top
decile, short bottom decile), with exposure DYNAMICALLY SCALED each
month-end from a forecast of the momentum portfolio's mean and variance.

Paper rule (Daniel & Moskowitz, "Momentum Crashes", JFE 122(2), 2016):
  - Momentum crashes are partially forecastable: they cluster in bear
    markets (trailing 24-month market return < 0) when momentum-portfolio
    volatility is high, and coincide with market rebounds (the short losers
    leg explodes upward).
  - Dynamic weight w_t = (1/2λ) · μ̂_t / σ̂²_t, where μ̂ and σ̂² are
    forecasted from a regression on: trailing 126-day realized variance
    of the momentum strategy, past 6-month momentum return, and the bear
    market indicator (plus interactions). Scaled to a target vol.
  - Result (paper, 1934-2013, implementable OOS version): approximately
    DOUBLES the alpha and Sharpe ratio of static WML (static ~0.68 →
    dynamic ~1.2+); robust across periods, international equities, and
    asset classes. (Per AQR's summary of the paper and the Table-7
    replication notes; not re-verified against the paper PDF here.)

OUR IMPLEMENTABLE SIMPLIFICATIONS (labeled — this is NOT the paper's
exact forecasting regression):
  1. Mean forecast replaced by a constant target-volatility rule:
       scale_t = target_vol / forecast_vol_t
     with forecast_vol_t = annualized std of trailing 126 trading days
     of the UN-scaled momentum portfolio's daily returns. This is the
     Barroso & Santa-Clara (2015) constant-volatility baseline, which
     Daniel-Moskowitz themselves use as their starting point.
  2. The paper's bear-market mean interaction ("crashes happen in bear
     markets with high vol" -> forecast mean ~0/negative) is implemented
     as: bear indicator ON (SPY trailing 24m price return < 0) ->
     scale_t = min(scale_t, 0.5). Labeled proxy for the paper's bear
     interaction term; the paper would typically set the weight near 0.
  3. scale_t floored at 0, capped at 1.5x (paper is unbounded in theory;
     the cap is our implementability choice).
  4. Universe: PIT S&P 500 (paper: CRSP all stocks) — large-cap only.
  5. target_vol = 12% annualized (the paper/Barroso-Santa-Clara choice).
  6. 2bps half-turnover cost, next-open execution via stock_pit engine;
     dollar-neutral book earns zero on uninvested cash, no short rebate
     (engine-documented assumption).
  7. Bear indicator uses SPY PRICE return (dividends ignored, ~1.5pp/yr
     conservative bias at the <0 threshold — labeled).

MODES:
  - dyn_longshort  : paper-style. Dynamic scale on the L/S book.
  - dyn_longonly   : dynamic scale on long-only top-decile book
                     (scale<1 -> remainder to BIL; scale>1 -> leverage).
  - constantvol    : Barroso & Santa-Clara (2015) baseline — vol-target
                     scale only, NO bear adjustment. Labeled baseline.
  - static_longshort: plain unscaled 12-1 WML — the comparison leg the
                     paper's "doubling" claim is measured against.
  - static_longonly : plain unscaled long-only top-decile book (added
                     Oct 14, 2026: static_longshort was negative; isolates
                     whether the short leg is the drag).

SOURCE:
  - Paper/site: Kent Daniel & Tobias Moskowitz (2016), "Momentum Crashes",
    Journal of Financial Economics 122(2), pp. 221-247. Baseline:
    Pedro Barroso & Pedro Santa-Clara (2015), "Momentum Has Its Moments",
    Journal of Financial Economics 116(1), pp. 111-120.
  - URL: https://doi.org/10.1016/j.jfineco.2016.03.003 (Daniel & Moskowitz);
    https://doi.org/10.1016/j.jfineco.2015.07.004 (Barroso & Santa-Clara)
  - Status: labeled reconstruction. The file itself labels the
    simplifications: this is NOT the paper's exact forecasting regression
    (mean forecast from a regression on realized variance, past momentum
    return, and the bear indicator with interactions). It implements the
    paper's observable mechanics — scale exposure to forecasted Sharpe
    (mean/vol), with the crash-risk reduction concentrated in bear-market
    high-vol months — via an implementable constant-vol rule plus a bear
    override.
  - What we implemented: standard 12-1 cross-sectional momentum on PIT
    S&P 500 stocks (long top decile, short bottom decile), exposure
    scaled each month-end as scale_t = target_vol / forecast_vol_t with
    forecast_vol_t = annualized std of trailing 126 trading days of the
    un-scaled momentum book's daily returns (the Barroso & Santa-Clara
    constant-vol baseline, which Daniel-Moskowitz use as their starting
    point). Bear indicator: SPY trailing 24m (504 trading day) price
    return < 0 -> scale capped at 0.5x.
  - Our deviations: (1) mean forecast replaced by the vol-target constant
    (paper uses a regression forecast of mean and variance); (2) the
    paper's bear-market mean interaction is proxied by the 0.5x bear cap
    (labeled); (3) scale floored at 0, capped at 1.5x (paper unbounded in
    theory); (4) universe PIT S&P 500 large-cap only (paper: CRSP all
    stocks); (5) target_vol = 12% annualized (our specification, following
    the paper/BSC choice); (6) bear indicator on SPY PRICE return
    (dividends ignored, ~1.5pp/yr conservative bias at the <0 threshold).
  - Validation (measured 2026-10-11, PIT S&P 500, 2016-02-01->2026-10-09,
    next-open, 2bps): dyn_longshort 1.88% CAGR / 0.21 Sharpe / -23.34%
    MaxDD; constantvol 1.87% / 0.21 / -23.34% (bear fired once ->
    ~identical); static_longshort 0.15% / 0.08 / -31.90%;
    dyn_longonly 8.00% / 0.60 / -30.71%. Dynamic/static Sharpe ratio =
    2.6x — directionally the paper's "doubling", but absolute levels far
    below the paper's 0.68->1.2+ because (a) the 2016-2026 large-cap
    momentum premium itself was near zero, (b) the window has no true
    momentum crash, and (c) PIT S&P 500 != CRSP all-stocks. The doubling
    claim is NOT validated here; only the mechanism (scale cuts exposure
    in high-vol/bear months) is confirmed to operate as specified.
    CAGRs are UPPER BOUNDS (price panel covers ~672 of 1177 ever-members).
  - FIX 2026-11-14 (#17, MONTHEND): `months`/`closes_m` moved from
    `stock_pit.monthly_index()` / `resample("ME").last()` (calendar month-ends) to
    `trading_calendar.last_trading_days` / `month_end(..., "last")`. Runner trial,
    frozen Nov 10, 2026 snapshot (2016-02-01 -> 2026-10-09): dyn_longshort 1.59% ->
    1.54% / 0.12 / -24.50% -> -23.57% MaxDD; dyn_longonly 8.50% -> 8.58% / 0.58 /
    -30.61% -> -30.48%; constantvol 1.63% -> 1.58% / 0.13 -> 0.12 / -24.50% ->
    -23.57%; static_longshort -0.02% -> -0.09% / -0.00 -> -0.01 / -32.70% -> -32.58%;
    static_longonly 15.23% -> 15.33% / 0.67 / -37.05% -> -36.74%; static_reframed
    0.51% -> 0.44% / 0.04 -> 0.03 / -32.70% -> -32.58%. The Oct-11 validation figures
    above are pre-fix; re-measure at the next validation run.
  - EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware, min-norm
    generalization of the darvas pattern — X_i - 1 = R * b_i / sum(b_j^2), exact
    for ANY sign pattern. The uniform darvas encoding (X-1 = R / sum(b)) fails
    here: the long-short book sums to ~0 net, so the divisor vanishes. The
    abs-sum test delays all-zero month-end rows in B_d by one day (a plain sum
    cannot tell an all-zero row from a live L/S row). Verified Nov 14 (Nov 11
    data vintage): dyn_longshort 1.88% / 0.15 / -23.34%, dyn_longonly 8.00% /
    0.55 / -30.71%, constantvol 1.87% / 0.15 / -23.34%, static_longshort 0.15% /
    0.01 / -31.90%, static_longonly 15.09% / 0.66 / -36.69%, static_reframed
    1.28% / 0.09 / -31.90% — the runner now reproduces equity_net to machine
    precision on all six modes (max|dret| <= 1.2e-16, 0 bad days). The CAGRs
    and MaxDDs match the Oct-11 standalone figures (above) to 0.02pp / exactly.
    Before the fix the runner UNDERSTATED the L/S modes (dyn_longshort 1.59%,
    constantvol 1.63%, static_longshort -0.02%, static_reframed 0.51%) and
    OVERSTATED the long-only modes slightly (dyn_longonly 8.50%,
    static_longonly 15.23%). The #17 trial figures above are superseded.

ALGORITHM INTUITION:
  Momentum's return is the premium for holding a portfolio with terrible
  left-tail optionality: after long bear markets the short leg is full of
  distressed losers, and when the market snaps back those losers rebound
  hardest — the classic momentum crash (1932, 2009). Both the bear state
  and the momentum portfolio's own realized variance are observable
  BEFORE the crash month. Scaling exposure to the forecasted Sharpe
  (mean/vol) means the strategy is small exactly when the crash
  distribution is fattest, and full-size when momentum is calm and the
  premium is cleanest. The bet: crash risk is forecastable, so you can
  keep the premium and dodge the tail.

WHEN IT WORKS:
  Volatile bear markets and sharp rebounds: the scale cuts exposure in
  high-vol bear months (e.g. 2008-09, Mar 2020 in our window) and rides
  full-size through calm trends. The doubling result comes from avoiding
  a handful of catastrophic months, not from better average months.

WHEN IT DOESN'T:
  Calm bear markets: the bear override caps exposure at 0.5x even when
  momentum vol is low and the premium is intact — a drag if the crash
  never comes. Fast V-reversals in NON-bear regimes are not predicted by
  the indicators (the model only knows bear+high-vol). Low-vol regimes:
  scale caps at 1.5x, so the strategy cannot fully exploit very calm
  high-Sharpe stretches the way an unbounded rule could.

PAPER-UNIQUE ITEMS:
  - Bear indicator: trailing 24-month (504 trading day) market return < 0
    (paper's I_B definition; ours on SPY price return).
  - Variance forecast: trailing 126 trading-day realized variance of the
    momentum strategy's own daily returns (paper's exact window).
  - Dynamic weight form w ∝ μ̂/σ̂² (paper); our μ̂ is proxied by the
    vol-target constant plus the bear override (labeled simplification).
  - Target vol 12% (paper / Barroso-Santa-Clara).
  - Static WML comparison leg included to test the "doubles Sharpe"
    claim in-sample on our window.
  - REFRAMED MODE `static_reframed` (our addition, Oct 2026; approach B
    -- crash-gated short): identical to `static_longshort` except the
    short leg is zeroed on months where SPY's trailing 24m return <= 0
    at month-end (PIT) -- the paper's own bear indicator I_B. Daniel &
    Moskowitz show momentum crashes concentrate after bear markets when
    past losers rebound violently; the gate keeps the strategy out of
    the short leg exactly then. Long leg untouched; gated-off short
    notional sits in implicit cash.

DRAWDOWN ANATOMY (observed, validation run 2026-10-11, 2016-02->2026-10):
  - Episode: Jan 2022 - Feb 2023 momentum whipsaw. Dynamic long-short
    MaxDD -23.3% (trough 2022-01-21) vs static -31.9% (trough
    2023-02-02). Cause: 2022 bear-market leadership rotation.
    Mechanism: the 126d vol forecast had the book at 1.31x entering
    Jan 2022 — vol targeting levered INTO the drawdown after the calm
    2021 (the classic vol-targeting failure: scale reacts to trailing
    vol, so it is always late to vol spikes). The dynamic leg still
    lost less than static because scale decayed as vol rose.
    Lesson: vol scaling trims slow-burn drawdowns but not the entry.
    [observed]
  - Episode: Mar 2020 COVID crash. Scale stayed ~1.0x through the crash
    month: bear indicator was OFF (SPY trailing-24m return ~0, not <0)
    and the 126d vol forecast had not spiked at the Feb month-end.
    Scale fell to 0.50 only by Jun 2020 — after the fact.
    Cause/mechanism: a 4-week crash is too fast for both indicators.
    Lesson: the Daniel-Moskowitz hedge is built for 2009-style grinding
    bear-market crashes, not flash crashes. [observed]
  - The bear override (scale capped at 0.5x) fired exactly once in the
    whole window: Oct 2023. The 2016-2026 window contains no sustained
    bear market and no true momentum crash, so the paper's core
    mechanism is only partially tested here. [observed]

VALIDATION (measured 2026-10-11, PIT S&P 500, 2016-02-01->2026-10-09,
next-open, 2bps):
  - dyn_longshort    1.88% CAGR / 0.21 Sharpe / -23.34% MaxDD
  - constantvol      1.87% / 0.21 / -23.34% (bear fired once -> ~identical)
  - static_longshort 0.15% / 0.08 / -31.90%
  - dyn_longonly     8.00% / 0.60 / -30.71% (avg scale 0.64)
  Dynamic/static Sharpe ratio = 2.6x — directionally the paper's
  "doubling", but absolute levels are far below the paper's 0.68->1.2+
  because (a) the 2016-2026 large-cap momentum premium itself was near
  zero, (b) the window has no true momentum crash, and (c) PIT S&P 500
  != CRSP all-stocks. The doubling claim is NOT validated here; only
  the mechanism (scale cuts exposure in high-vol/bear months, e.g. down
  to 0.50 by Jun 2020 and capped 0.5x in Oct 2023) is confirmed to
  operate as specified. CAGRs are UPPER BOUNDS (PIT membership but the
  price panel covers ~672 of 1177 ever-members; see strategy_piotroski
  for the measured impact on the sibling stock-picker family).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "dynmom")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/dynmom_validation.csv (written by __main__)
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
from trading_calendar import last_trading_days, month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["dynmom_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Daniel-Moskowitz / Barroso-Santa-Clara parameters
TARGET_VOL = 0.12  # annualized target vol for the scaled book
VOL_WINDOW = 126  # trading days for the variance forecast
BEAR_WINDOW = 504  # trading days (~24m) for the bear indicator
SCALE_CAP = 1.5  # max leverage
BEAR_SCALE_CAP = 0.5  # bear-regime scale ceiling (labeled proxy for the
# paper's bear-mean interaction)

MODE_PARAMS = {
    # Paper-style: dynamic scale on the long/short WML book.
    "dyn_longshort": {"book": "longshort", "scale": "dynamic", "tickers": {"cash": "BIL", "market": "SPY"}},
    # Dynamic scale on the long-only top-decile book.
    "dyn_longonly": {"book": "longonly", "scale": "dynamic", "tickers": {"cash": "BIL", "market": "SPY"}},
    # Barroso & Santa-Clara (2015) baseline: vol-target scale only,
    # no bear adjustment. Labeled baseline for comparison.
    "constantvol": {"book": "longshort", "scale": "volonly", "tickers": {"cash": "BIL", "market": "SPY"}},
    # Static unscaled 12-1 WML: the comparison leg for the paper's
    # "doubles Sharpe" claim.
    "static_longshort": {"book": "longshort", "scale": "none", "tickers": {"cash": "BIL", "market": "SPY"}},
    # Static unscaled long-only top-decile book: isolates whether the
    # short leg (not the scaling) is what drags static_longshort.
    "static_longonly": {"book": "longonly", "scale": "none", "tickers": {"cash": "BIL", "market": "SPY"}},
    # Reframed static book (our addition, Oct 2026; approach B): the
    # short leg is skipped whenever SPY's trailing 24m return <= 0 at
    # month-end (PIT) -- Daniel & Moskowitz (2016) show momentum crashes
    # concentrate after bear markets, when past losers rebound violently.
    # Long leg identical to static_longshort every month; the gated-off
    # short notional sits in implicit cash.
    "static_reframed": {"book": "reframed", "scale": "none", "tickers": {"cash": "BIL", "market": "SPY"}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class DynMom(Algo):
    """Daniel & Moskowitz (2016) dynamic momentum scaling on PIT SP500."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DynMom":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown dynmom mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return DynMom(mode=key, book=cfg["book"], scale=cfg["scale"], tickers=tickers, **kwargs)

    def __init__(self, mode="dyn_longshort", book="longshort", scale="dynamic", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=20, **kwargs)
        self.mode = mode
        self.book = book
        self.scale_kind = scale
        self.gamma = float(gamma)
        self.tickers = dict(tickers or {"cash": "BIL", "market": "SPY"})
        self.cash = self.tickers["cash"]
        self.market = self.tickers["market"]
        self._diag = {}

    # ---------- base (unscaled) monthly weights ----------
    def _base_monthly_weights(self, months, closes_m):
        cols = list(closes_m.columns)
        B_ls = pd.DataFrame(0.0, index=months, columns=cols)
        B_lo = pd.DataFrame(0.0, index=months, columns=cols)
        mom = closes_m.shift(1) / closes_m.shift(12) - 1.0  # 12-1
        n_long, n_short = [], []
        for T in months[12:]:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes_m.columns]
            m = mom.loc[T, members].dropna()
            if len(m) < 20:
                continue
            dec = max(1, int(len(m) * 0.10))
            longs = m.sort_values(ascending=False).head(dec).index.tolist()
            shorts = m.sort_values().head(dec).index.tolist()
            n_long.append(len(longs))
            n_short.append(len(shorts))
            for t in longs:
                B_ls.loc[T, t] = 0.5 / len(longs)
                B_lo.loc[T, t] = 1.0 / len(longs)
            for t in shorts:
                B_ls.loc[T, t] = -0.5 / len(shorts)
        self._diag["avg_longs"] = float(np.mean(n_long)) if n_long else 0.0
        self._diag["avg_shorts"] = float(np.mean(n_short)) if n_short else 0.0
        return B_ls, B_lo

    # ---------- dynamic scale series ----------
    def _scale_series(self, base_rets_daily, spy_daily, months, volonly=False):
        """scale(T) for each month-end T from info available at T."""
        vol = base_rets_daily.rolling(VOL_WINDOW, min_periods=100).std() * np.sqrt(252)
        spy_ret24 = spy_daily / spy_daily.shift(BEAR_WINDOW) - 1.0
        scales, bears, vols = {}, {}, {}
        for T in months:
            # last trading day <= T with data
            hist = vol.loc[:T]
            if len(hist) == 0:
                continue
            v = hist.iloc[-1]
            hist.index[-1]
            b = spy_ret24.loc[:T]
            bear = bool(b.iloc[-1] < 0) if len(b) and np.isfinite(b.iloc[-1]) else False
            s = TARGET_VOL / v if np.isfinite(v) and v > 1e-8 else 1.0
            s = float(np.clip(s, 0.0, SCALE_CAP))
            if bear and not volonly:
                s = min(s, BEAR_SCALE_CAP)
            scales[T] = s
            bears[T] = bear
            vols[T] = float(v) if np.isfinite(v) else np.nan
        return scales, bears, vols

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        # Month labels are last TRADING days (§2.2; fixed 2026-11-14, #17):
        # the old sp.monthly_index() returned calendar month-ends. Same
        # month coverage as before (Jan 2015 onward), labels moved.
        months = last_trading_days(closes.index)
        months = months[months >= pd.Timestamp("2015-01-01")]
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")

        # cash leg (BIL) appended to the stock panel for the long-only
        # residual; opens for BIL := closes (T-bill has no intraday move)
        bil = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.cash].astype(float)
        bil = bil.reindex(closes.index).ffill()
        closes = closes.copy()
        opens = opens.copy()
        closes[self.cash] = bil
        opens[self.cash] = bil
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")

        spy = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.market].astype(float)
        spy = spy.reindex(closes.index).ffill()

        B_ls, B_lo = self._base_monthly_weights(months, closes_m)
        if self.book == "reframed":
            # Crash-gated short: zero the short leg on months where SPY's
            # trailing 24m return <= 0 (PIT). Long leg untouched.
            spy_m = month_end(spy, "last")
            ret24 = (spy_m / spy_m.shift(24) - 1.0).reindex(months)
            B_base = B_ls.copy()
            for T in B_base.index:
                g = ret24.loc[T] if T in ret24.index else np.nan
                if pd.notna(g) and g <= 0:
                    B_base.loc[T] = B_base.loc[T].clip(lower=0.0)
        else:
            B_base = B_ls if self.book == "longshort" else B_lo

        # Base (unscaled) equity -> daily returns for the variance forecast.
        # The long-short base run doubles as the static_longshort mode.
        eq_base, to_base = sp.execute_next_open(closes, opens, B_base, self.gamma)
        base_rets = eq_base.pct_change(fill_method=None)

        if self.scale_kind == "none":
            eq, to = eq_base, to_base
            B_final = B_base
            scales, bears = {}, {}
        else:
            volonly = self.scale_kind == "volonly"
            scales, bears, vols = self._scale_series(base_rets, spy, months, volonly=volonly)
            B_final = B_base.copy()
            for T, s in scales.items():
                if T not in B_final.index:
                    continue
                row = B_base.loc[T]
                if self.book == "longshort":
                    B_final.loc[T] = row * s
                else:
                    # long-only: scaled longs + BIL residual (leverage if s>1)
                    w = row * s
                    resid = 1.0 - min(s, 1.0)
                    w[self.cash] = w.get(self.cash, 0.0) + resid
                    B_final.loc[T] = w
            eq, to = sp.execute_next_open(closes, opens, B_final, self.gamma)

        self._diag["bear_months"] = int(sum(bears.values()))
        self._diag["n_scaled_months"] = len(scales)
        if scales:
            sv = np.array(list(scales.values()))
            self._diag["avg_scale"] = float(sv.mean())
            self._diag["min_scale"] = float(sv.min())
            self._diag["frac_scale_lt_half"] = float((sv < 0.5).mean())

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_final.reindex(closes.index, method="ffill").fillna(0.0)
        # Delay all-zero month-end rows by one day: on a trade-to-cash
        # day the honest return is the overnight gap on the OLD position
        # plus exit costs, but B.shift(1)[trade day] would be the NEW
        # (all-zero) weights, leaving the fill-aware X below nothing to
        # attach that day's return to. Recording the old weights on the
        # month-end row itself (the zero takes effect on the trade day,
        # when the exit actually happens) closes that gap without touching
        # re-entry days, where the NEW weights are what B.shift(1) must
        # carry. (#100 Pattern-A refinement of #177.) The abs-sum test is
        # REQUIRED here: the long-short book is signed with net ~0, so a
        # plain sum cannot tell an all-zero row from a live L/S row.
        for T in B_final.index:
            if float(B_final.loc[T].abs().sum()) == 0.0 and T in B_d.index:
                pos = closes.index.get_loc(T)
                if pos > 0:
                    B_d.loc[T] = B_d.iloc[pos - 1].values

        # Fill-aware X, min-norm generalization of the darvas pattern
        # (fixed 2026-11-14 per #100 Pattern-A; same issue class as #177
        # darvas / #178 defabsret / #165 nr7). The honest engine
        # compounds overnight (close->open) and intraday (open->close)
        # separately, and trades at the OPEN of the day after month-end T
        # (overnight gap belongs to the OLD position, new position earns
        # intraday only, minus 2bps costs). The runner always computes
        # (B.shift(1)*(X-1)) with X as close-to-close, which (a) credits
        # the new position with the overnight gap it never earned, and (b)
        # misses the overnight/intraday compounding split. Instead, encode
        # the EXACT honest daily return R[d] into X_d[d] so that
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision. The
        # uniform darvas encoding (X-1 = R / sum(b)) fails here: the
        # long-short book sums to ~0 net, so the divisor vanishes. Use the
        # min-norm encoding X_i - 1 = R * b_i / sum(b_j^2), exact for ANY
        # sign pattern (signed L/S, simplex long-only, leveraged s > 1):
        # sum(b_i * (X_i-1)) = R * sum(b_i^2)/sum(b_j^2) = R.
        honest_rets = eq.pct_change(fill_method=None).fillna(0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in eq.index:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            ss = float((b * b).sum())
            if ss > 1e-24:
                X_d.loc[day] = 1.0 + R * b / ss
            elif abs(R) > 1e-12:
                # b = 0 (all cash) so the runner records 0, but the honest
                # return is non-zero. Cannot be encoded with zero weights;
                # the runner will miss it. (Rare; the zero-row delay above
                # closes trade-to-cash days, so this is only the very first
                # trade day, which the runner drops anyway.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: DynMom for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "DynMom": [
        "dyn_longshort",
        "dyn_longonly",
        "constantvol",
        "static_longshort",
        "static_longonly",
        "static_reframed",
    ],
}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = DynMom.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            d = a._diag
            print(
                f"  CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
            print(
                f"  avg longs {d.get('avg_longs', 0):.1f}  "
                f"avg shorts {d.get('avg_shorts', 0):.1f}  "
                f"bear months {d.get('bear_months', 0)}/"
                f"{d.get('n_scaled_months', 0)}  "
                f"avg scale {d.get('avg_scale', float('nan')):.2f}"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "avg_longs": round(d.get("avg_longs", 0), 1),
                    "avg_shorts": round(d.get("avg_shorts", 0), 1),
                    "bear_months": d.get("bear_months", 0),
                    "n_scaled_months": d.get("n_scaled_months", 0),
                    "avg_scale": round(d.get("avg_scale", float("nan")), 3),
                    "min_scale": round(d.get("min_scale", float("nan")), 3),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "dynmom_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Paper claim: dynamic WML approximately doubles static Sharpe "
        "(0.68 -> ~1.2+, 1934-2013). Compare dyn_longshort vs "
        "static_longshort Sharpe above."
    )


if __name__ == "__main__":
    main()
