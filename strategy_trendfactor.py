#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TREND FACTOR — Han, Zhou & Zhu (2016), Review of Financial Studies.

SOURCE:
  - Paper: Yufeng Han, Guofu Zhou & Yingzi Zhu (2016), "A Trend Factor:
    Any Economic Gains from Using Information over Investment Horizons?",
    Review of Financial Studies 29(5), 1155-1196. (Working-paper version:
    Han & Zhou (2012), SSRN 2182667 — construction verified against the
    working paper's Section 2, equations (1)-(4).)
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's portfolio
    construction on a different universe. We did not copy any code; we
    re-implemented equations (1)-(4) from the paper text and validated
    against the paper's published factor statistics.
  - What we implemented:
      * Trend signals: on the second-to-last trading day d of each month
        t, for lags L in {3,5,10,20,50,100,200} trading days,
        A(j,t,L) = mean of daily closes over the L days ending at d,
        then normalized: A~(j,t,L) = A(j,t,L) / P(j,d)  [paper eq. (1)-(2)].
        (The paper also lists a 1-day lag; it is identically 1.0 for every
        stock and is absorbed by the regression intercept, so it cannot
        affect rankings — omitted, documented.)
      * Each month t: cross-sectional OLS of month-t returns r(j,t) on
        the 7 end-of-(t-1) signals + intercept -> coefficients b(i,t)
        [paper eq. (3)]. Only information from month t or earlier is used.
      * Forecast at end of month t: E[r(j,t+1)] = sum_i bbar(i,t) *
        A~(j,t,L_i), where bbar(i,t) = mean of b(i,.) over months t-11..t
        (12-month average, the Haugen & Baker (1996) estimator)
        [paper eq. (4)]. No intercept (common to all stocks in a
        cross-section, irrelevant for ranking).
      * Sort PIT S&P 500 members into QUINTILES on the forecast (paper
        uses quintiles, equal-weighted). tf_ls: long top quintile /
        short bottom quintile, 0.5/0.5 gross, dollar-neutral — the paper's
        trend-factor spread analog. tf_long: long top quintile only.
        Monthly rebalance; signal at month-end close, position earns from
        the next trading day (no lookahead).
  - Our deviations: (D1) Universe is S&P 500 PIT large-caps 1995+
        (paper: all CRSP domestic common stocks 1926-2012). (D2) Paper
        sorts NYSE-breakpoint quintiles value-weighted; we equal-weight
        within quintile on S&P 500 PIT. (D3) Signals computed on the
        second-to-last trading day per the paper (footnote 4 notes last-
        day signals are even stronger — we keep the paper's conservative
        choice). (D4) Gross of costs in the headline engine; turnover
        reported so the cost drag can be judged.
  - Validation: paper (1926-09 -> 2012-12, long-short quintile spread):
        1.61%/month average (~19.3%/yr), monthly Sharpe 0.29 (~1.0 ann.),
        MaxDD -58.8%, positive skew 1.80; crisis (2007-09): +1.65%/month
        while momentum (UMD) lost -1.33%/month; correlation with UMD 0.02.
        Ours on S&P 500 PIT (first forecast 1996-11 -> 2026-10, gross,
        next-trading-day execution): tf_ls -1.47% CAGR / -0.18 Sharpe /
        -44.37% MaxDD (documented negative — the LS premium does not
        survive the large-cap filter); tf_long 15.59% / 0.69 / -53.09%
        vs PIT equal-weight 14.56% / 0.77 (mild long-leg tilt, lower
        Sharpe than the benchmark); same-universe 12-1 momentum LS
        ablation -1.61% / -0.16 / -64.10% (the paper's RELATIVE edge over
        momentum also fails on this universe — both spreads are ~zero,
        though the trend spread is markedly less crash-prone: -44% vs
        -64% MaxDD, consistent with the paper's lower-tail-risk claim).
        Full table: data/trendfactor_validation.csv.

ALGORITHM INTUITION:
  A stock's trend is not one number — it is a stack of trends on
  different horizons. A 3-day moving average captures the daily wiggle,
  a 200-day average the yearly drift. Raw 12-1 momentum uses only two
  price points (a year ago, a month ago) and so mistakes a dead trend
  for a live one: a stock can be down 30% from its peak yet still show
  a high 12-month return. The trend factor lets the data decide, each
  month, which horizons matter: it regresses this month's returns on
  last month's seven MA/price ratios across all stocks, averages those
  horizon weights over the past year, and scores each stock by its
  current multi-horizon trend profile. Short-horizon signals typically
  get negative weight (short-term reversal), medium horizons positive
  weight (momentum), long horizons negative (long-term reversal) — the
  regression rediscovers the three classic effects and blends them into
  one forecast. It is momentum with a memory of what momentum is doing.

WHEN IT WORKS:
  Trending markets where trends persist across horizons (the paper's
  crisis result: +1.65%/month in 2007-09 while momentum crashed —
  because the short-horizon signals ejected reversing stocks from the
  long book before the crash). Works when the 12-month coefficient
  averages are stable, i.e. when the horizon weights the market rewards
  don't flip sign month to month.

WHEN IT DOESN'T:
  Violent V-reversals: the forecast is a 12-month average of backward
  regressions, so it adapts slowly — a sharp regime flip leaves it
  holding yesterday's winning horizons (the paper's MaxDD is still
  -58.8%: the factor is crash-RESISTANT, not crash-proof). Sideways
  chop with no persistent trends starves every horizon at once; the
  long-short spread then grinds on noise. Small-sample months (early
  panel, few eligible names) make the cross-sectional regression noisy.

PAPER-UNIQUE ITEMS:
  - Signals use the SECOND-TO-LAST trading day of the month (paper
    footnote 4: avoids any real-time implementation concern; last-day
    signals test even stronger).
  - Normalization A~/P makes signals stationary across price levels —
    the paper's core trick: it measures trend STRENGTH, not direction
    alone (Zhou & Zhu 2013 derive the same functional form in
    equilibrium).
  - 12-month moving average of cross-sectional coefficients (Haugen &
    Baker 1996) — the forecast never uses a single month's noisy betas.
  - Quintile sort (not decile), equal-weighted legs, monthly rebalance.
  - The paper's headline spread is long-short; our tf_long mode is the
    long-only adaptation (keeps full market beta — the crisis alpha of
    the paper belongs to the spread, not the long leg alone).
  - REFRAMED MODE `tf_reframed` (our addition, Oct 2026; approach B --
    crash-gated short): the short bottom-quintile leg is taken only
    when SPY's trailing 24-month return > 0 at month-end (PIT). Daniel
    & Moskowitz (2016) show momentum crashes concentrate right after
    bear markets, when past losers rebound violently -- the gate keeps
    the short leg off exactly when crash risk is elevated. Long leg
    (0.5 gross) identical to tf_ls in every month; gated-off short
    notional sits in implicit cash.

DRAWDOWN ANATOMY (observed, 1996-10-31 -> 2026-10-09, gross):
  - tf_ls (-44.37%, peak 2000-03-07 -> trough 2024-09-06, NEVER
    recovered): not a crash but a 24-year bleed. Cause: structural, not
    episodic. Mechanism: on S&P 500 large caps the 12-month-averaged
    cross-sectional betas are noise (every lag's sign-positive fraction
    ~0.47-0.52), so the forecast ranks on noise and the quintile spread
    earns ~zero gross for three decades. Lesson: the paper's 1.61%/mo
    premium is a CRSP-all-stocks (micro-cap-inclusive) 1927-2012
    phenomenon; the large-cap-filtered, post-1996 version keeps none of
    it. The spread is a documented negative — kept next to the keepers.
  - tf_long (-53.09%, peak 2007-07-13 -> trough 2009-03-06, recovered
    2009-08-21): GFC. Cause: exogenous crash. Mechanism: the long-only
    leg carries full market beta — the paper's crisis alpha (+1.65%/mo)
    belongs to the LONG-SHORT spread's short leg, which our dead spread
    cannot reproduce on this universe. Lesson: tf_long is a mild
    stock-tilt (15.59% vs 14.56% PIT-EW), not a hedge.
  - tf_long dot-com (-43.81%, peak 2002-03-28 -> trough 2002-10-09,
    recovered 2003-10-14): same mechanism — full-beta long book in a
    grinding bear; the multi-horizon forecast did not de-risk.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "trendfactor")
  - Full-library run: data/final_summary_report.csv
  - Strategy-specific: data/trendfactor_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections (SOURCE deviations, PAPER-UNIQUE ITEMS,
  DRAWDOWN ANATOMY). Stale docs are worse than no docs. If a change
  makes any section wrong and you cannot verify the new facts, mark the
  section "needs review" rather than leaving it silently stale.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on  # noqa: E402
from taa_common.signals import month_ends_from_index as _month_ends

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["taa_prices.csv", "trendfactor_validation.csv"],
}

DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes

# Paper's lag lengths (trading days). The paper lists 1-day too; it is
# identically 1.0 for every stock and is absorbed by the intercept, so it
# cannot change rankings — omitted.
LAGS = [3, 5, 10, 20, 50, 100, 200]
BETA_WINDOW = 12  # 12-month average of cross-sectional coefficients

# ============================================================
# TREND FACTOR MODE REGISTRY
# ============================================================
TRENDFACTOR_MODE_REGISTRY = {
    "tf_ls": {
        "label": "Trend factor L/S (Han-Zhou-Zhu 2016): quintile spread, monthly",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "long_only": False,
        "citation": (
            "Han, Zhou & Zhu (2016, RFS): 1.61%/mo 1927-2012, monthly "
            "Sharpe 0.29, crisis +1.65%/mo vs UMD -1.33%/mo. Faithful "
            "reconstruction on S&P 500 PIT 1995+."
        ),
    },
    "tf_long": {
        "label": "Trend factor long-only: top forecast quintile, monthly",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "long_only": True,
        "citation": (
            "Han, Zhou & Zhu (2016, RFS) long leg: top forecasted-return "
            "quintile. Long-only adaptation on S&P 500 PIT 1995+."
        ),
    },
    "tf_reframed": {
        "label": "Trend factor crash-gated spread (reframed)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "long_only": "gated",
        "citation": (
            "Our reframe of tf_ls (approach B, Oct 2026): the short "
            "bottom-quintile leg is taken only when SPY's trailing 24m "
            "return > 0 at month-end (PIT). Rationale: Daniel & "
            "Moskowitz (2016) show momentum crashes concentrate after "
            "bear markets, when past losers rebound violently; the gate "
            "keeps the strategy out of the short leg exactly when crash "
            "risk is elevated. Long leg identical to tf_ls in all months."
        ),
    },
}

MODE_REGISTRY = TRENDFACTOR_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendFactor": ["tf_ls", "tf_long", "tf_reframed"]}


def _signal_days(closes: pd.DataFrame, month_ends: pd.DatetimeIndex) -> dict:
    """Second-to-last trading day of each month (paper footnote 4)."""
    pos = {d: i for i, d in enumerate(closes.index)}
    out = {}
    for me in month_ends:
        i = pos.get(me)
        if i is not None and i >= 1:
            out[me] = closes.index[i - 1]
    return out


class TrendFactor(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrendFactor":
        key = mode.lower()
        if key not in TRENDFACTOR_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendFactor mode: {mode}")
        cfg = TRENDFACTOR_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TrendFactor(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="tf_ls", index="sp500", long_only=False, **kwargs):
        super().__init__(min_history_months=3, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        # "gated" = crash-gated short (reframed mode): short leg only when
        # the Daniel-Moskowitz crash-risk gate is clear.
        self.gated = long_only == "gated"
        self.long_only = bool(long_only) if not self.gated else False
        self.investable = []
        self._picks = {}
        self._betas = None  # monthly cross-sectional coefficients (diagnostic)

    @staticmethod
    def _crash_gate(month_ends: pd.DatetimeIndex, closes: pd.DataFrame = None) -> pd.Series:
        """PIT gate: True iff SPY trailing 24m return > 0 at month-end.

        Daniel & Moskowitz (2016): momentum crashes follow bear markets,
        when past losers (the short leg) rebound violently. The gate
        keeps the short leg off exactly when crash risk is elevated.

        Prefers SPY from the supplied closes panel; falls back to disk.
        """
        if closes is not None and "SPY" in closes.columns:
            spy = closes["SPY"].dropna()
        else:
            spy = pd.read_csv(os.path.join(DATA, "taa_prices.csv"), index_col=0, parse_dates=True)["SPY"].dropna()
        spy = spy[spy.index.weekday < 5]  # trading days only: NaN
        # weekend/holiday rows would corrupt the 24m trailing return
        spy_m = month_end(spy, "last")
        ret24 = spy_m / spy_m.shift(24) - 1.0
        return pd.Series(
            {
                me: bool(ret24.loc[:me].iloc[-1] > 0) if me in ret24.index and ret24.loc[:me].notna().any() else True
                for me in month_ends
            }
        )

    # ---------------- core machinery ----------------
    def _compute_monthly_weights(self, closes: pd.DataFrame) -> pd.DataFrame:
        closes = closes.sort_index()
        month_ends = _month_ends(closes.index)
        sig_day = _signal_days(closes, month_ends)
        cols = list(closes.columns)

        # --- signals: A~(j,t,L) = MA_L(closes up to 2nd-to-last day) / close ---
        # sig_mat[(me, L)] -> Series over tickers
        sig = {}
        for me, d in sig_day.items():
            i = closes.index.get_loc(d)
            row = {}
            px_d = closes.iloc[i]
            ok_base = px_d.notna() & (px_d > 0)
            for L in LAGS:
                if i + 1 < L:
                    continue
                win = closes.iloc[i - L + 1 : i + 1]
                ma = win.mean()
                s = (ma / px_d).where(ok_base)
                # require a full L-day window of valid closes
                full = win.notna().all(axis=0)
                s = s.where(full)
                row[L] = s
            sig[me] = pd.DataFrame(row)

        # --- monthly returns (last trading day -> last trading day) ---
        me_px = closes.loc[month_ends]
        mret = me_px.pct_change(fill_method=None)

        # --- cross-sectional regressions: r(t) on signals(t-1) ---
        betas = {}  # me -> np.array([intercept, b_3, b_5, ...])
        for k in range(1, len(month_ends)):
            me, me_prev = month_ends[k], month_ends[k - 1]
            if me_prev not in sig:
                continue
            y = mret.loc[me]
            X = sig[me_prev]
            if X.shape[1] != len(LAGS):
                continue  # incomplete lag set in the early warmup
            common = y.dropna().index.intersection(X.dropna(how="any").index)
            if len(common) < 50:
                continue
            Xd = X.loc[common].to_numpy(float)
            yd = y.loc[common].to_numpy(float)
            Xd1 = np.column_stack([np.ones(len(Xd)), Xd])
            coef, *_ = np.linalg.lstsq(Xd1, yd, rcond=None)
            betas[me] = coef
        self._betas = pd.DataFrame(betas).T  # rows=months, cols=[const, L...]

        # --- forecasts + quintile sorts ---
        B = pd.DataFrame(0.0, index=month_ends, columns=cols)
        beta_months = list(betas.keys())
        gate = self._crash_gate(month_ends, closes) if self.gated else None
        for k in range(BETA_WINDOW, len(month_ends)):
            me = month_ends[k]
            if me not in sig or sig[me].shape[1] != len(LAGS):
                continue
            # need 12 months of coefficients ending at me (regression months)
            reg_window = [m for m in beta_months if m <= me][-BETA_WINDOW:]
            if len(reg_window) < BETA_WINDOW:
                continue
            bbar = np.mean([betas[m] for m in reg_window], axis=0)
            f = sig[me].to_numpy(float) @ bbar[1:]  # skip intercept
            f = pd.Series(f, index=sig[me].index).dropna()
            try:
                members = set(members_on(self.index, me.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            cand = f.loc[[c for c in f.index if c in members]]
            if len(cand) < 50:
                continue
            ranked = cand.sort_values(ascending=False)
            n = max(1, len(ranked) // 5)
            top = ranked.index[:n].tolist()
            bot = ranked.index[-n:].tolist()
            short_on = True if gate is None else bool(gate.loc[me])
            self._picks[me] = {"long": top, "short": [] if (self.long_only or not short_on) else bot}
            if self.long_only:
                B.loc[me, top] = 1.0 / len(top)
            elif self.gated and not short_on:
                # Reframed: long leg identical to the L/S version; the
                # gated-off short notional sits in implicit cash.
                B.loc[me, top] = 0.5 / len(top)
            else:
                B.loc[me, top] = 0.5 / len(top)
                B.loc[me, bot] = -0.5 / len(bot)
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            B_m = self._compute_monthly_weights(prices_daily)
        else:
            B_m = self._compute_monthly_weights(prices_daily)
        self._B_m = B_m
        if B_m.empty:
            raise ValueError("No valid trend-factor signals in sample.")
        px = prices_daily.sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Signal at month-end close earns from the NEXT trading day.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        first = B_d.abs().sum(axis=1).gt(1e-12).idxmax()
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        self.investable = list(B_m.columns)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True) -> AlgoResult:
        px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
        return self.run_daily_direct(px)


def _annual_turnover(B_m: pd.DataFrame) -> float:
    if B_m is None or len(B_m) < 2:
        return float("nan")
    dW = B_m.diff().abs().sum(axis=1)
    # monthly signal dates -> ~12 per year
    per_year = 12.0 / (len(B_m) / ((B_m.index[-1] - B_m.index[0]).days / 365.25))
    return float(dW.mean() * per_year)


def _momentum_ablation(prices_daily) -> pd.DataFrame:
    """Same-universe 12-1 momentum long/short quintile spread (paper's UMD
    comparison leg, labeled reconstruction)."""
    px = prices_daily.sort_index()
    me = _month_ends(px.index)
    me_px = px.loc[me]
    mom = me_px.shift(1) / me_px.shift(13) - 1.0  # 12-1
    B = pd.DataFrame(0.0, index=me, columns=list(px.columns))
    for t in me:
        try:
            pit = set(members_on("sp500", t.date().isoformat()))
        except FileNotFoundError:
            continue
        srow = mom.loc[t].dropna()
        cand = srow.loc[[c for c in srow.index if c in pit]]
        if len(cand) < 50:
            continue
        ranked = cand.sort_values(ascending=False)
        n = max(1, len(ranked) // 5)
        top, bot = ranked.index[:n], ranked.index[-n:]
        B.loc[t, top] = 0.5 / len(top)
        B.loc[t, bot] = -0.5 / len(bot)
    return B.loc[B.abs().sum(axis=1) > 1e-12]


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    rows = []
    for mode in TRENDFACTOR_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = TrendFactor.from_registry(mode)
            res = algo.run_daily_direct(px)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            to_ann = _annual_turnover(algo._B_m)
            print(
                f"  GROSS CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  turnover {to_ann:.1f}x/yr  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "turnover_x": to_ann,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})

    # 12-1 momentum ablation on the same universe
    print("\n--- ablation: 12-1 momentum L/S quintiles (same universe) ---", flush=True)
    try:
        Bm = _momentum_ablation(px)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = Bm.reindex(px.index).ffill().fillna(0.0)
        first = B_d.abs().sum(axis=1).gt(1e-12).idxmax()
        res_m = AlgoResult(X_d.loc[first:], B_d.loc[first:])
        sm = compute_stats(res_m.equity)
        print(
            f"  GROSS CAGR {sm['CAGR']:.2%}  Sharpe {sm['Sharpe']:.2f}  "
            f"MaxDD {sm['MaxDD']:.2%}  ({sm['Start']} -> {sm['End']})"
        )
        rows.append(
            {
                "mode": "ablation_mom12_1_ls",
                "CAGR": sm["CAGR"],
                "Sharpe": sm["Sharpe"],
                "MaxDD": sm["MaxDD"],
                "start": str(sm["Start"]),
                "end": str(sm["End"]),
            }
        )
    except Exception as e:
        print(f"  FAIL: {type(e).__name__}: {e}")

    out = os.path.join(DATA, "trendfactor_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")
    print(
        "Paper: Han-Zhou-Zhu (2016): trend factor 1.61%/mo (1927-2012), "
        "monthly Sharpe 0.29, MaxDD -58.8%, crisis +1.65%/mo vs UMD "
        "-1.33%/mo, corr(UMD)=0.02. Ours: S&P 500 PIT large-cap 1996+; "
        "expect weaker absolute premium, test is the RELATIVE edge over "
        "same-universe 12-1 momentum."
    )


if __name__ == "__main__":
    main()
