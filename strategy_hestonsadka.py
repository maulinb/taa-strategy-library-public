#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SAME-CALENDAR-MONTH SEASONALITY — Heston & Sadka (2008), J. Financial Economics.

SOURCE:
  - Paper: Steven L. Heston & Ronnie Sadka (2008), "Seasonality in the
    Cross Section of Stock Returns," Journal of Financial Economics
    87(2), 418-445.
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's portfolio
    sort on a different universe. We re-implemented the sort rule from
    the paper's description (verified against the paper's abstract and
    two independent secondary summaries) and validated against the
    paper's qualitative claims.
  - What we implemented: at each month-end t, for each stock compute
    the average return earned in the UPCOMING calendar month m(t+1)
    over the prior K years — i.e. mean of month-t+1 returns at lags
    12, 24, ..., 12K months (all K required valid). Sort PIT S&P 500
    members into DECILES on that signal; hs_ls: long top decile / short
    bottom decile, 0.5/0.5 gross, dollar-neutral (the paper's seasonal
    spread analog); hs_long: long top decile only; hs_ls_10y: same with
    K=10 (the paper documents the pattern out to 20 annual lags);
    hs_long_10y: K=10 long-only (added Oct 14, 2026 for symmetry with
    hs_ls_10y).
    Monthly rebalance; signal at month-end close, position earns from
    the next trading day (no lookahead).
  - Our deviations: (D1) Universe is S&P 500 PIT large-caps 1995+
    (paper: CRSP 1963-2002, all stocks). (D2) Paper's headline sorts are
    value-weighted deciles; we equal-weight within decile. (D3) Gross of
    costs in the headline engine — and costs are THE issue for this
    strategy (see below); turnover is reported.
  - Validation: paper (1963-2002 CRSP): stocks with relatively high
    (low) same-calendar-month returns have high (low) returns in that
    month in subsequent years — pattern significant out to 20 annual
    lags, independent of size, industry, earnings announcements,
    dividends, and fiscal year. Follow-up "Return Seasonalities"
    (Heston & Sadka): a same-calendar-month strategy earns ~13%/yr
    1963-2011. Ours on S&P 500 PIT (2000-01 -> 2026-10, gross,
    next-trading-day execution): hs_ls -0.08% CAGR / -0.01 Sharpe /
    -43.77% MaxDD, 21x annual turnover (the spread is dead money gross,
    negative net — the paper's own cost warning realized); hs_long
    15.76% / 0.67 / -55.22% vs PIT equal-weight 14.56% / 0.77 (a ~1pp
    stock-picking kicker, but lower Sharpe than the benchmark —
    concentration without compensation); hs_ls_10y 0.66% / 0.11 /
    -20.77% (a longer echo smooths the bleed but does not resurrect
    the edge). Full table: data/hestonsadka_validation.csv.
    NOTE (Oct 14, 2026 fix): these figures previously read
    +0.56%/+0.08/-36.72%, +16.61%/+0.70/-54.68%, +1.24%/+0.20/-16.35%
    — main() had measured res.equity unshifted (same-day execution, a
    1-day lookahead). Re-measured with the runner's B.shift(1)
    convention; the runner's official library numbers were always
    clean. Conclusion unchanged: the seasonal spread is ~zero gross.

ALGORITHM INTUITION:
  Some stocks are "January stocks" and some are "October stocks" — not
  because of anything fundamental happening that month, but because of
  a persistent seasonal rhythm in who buys and sells them (tax-loss
  harvesting flows, institutional rebalancing calendars, bonus-season
  risk appetite, fund fiscal-year ends). The signal is dead simple:
  average what the stock did in past Januarys to predict this January.
  It works precisely because it is NOT momentum (which looks at the
  last 12 months) and NOT reversal — it is a 12-month-lagged echo that
  survives even after controlling for size, value, industry, and
  earnings news. You are betting that the calendar, not the news cycle,
  drives a slice of the cross-section.

WHEN IT WORKS:
  When institutional calendar flows are stable year to year (tax-loss
  season, January effect flows, quarter-end window dressing). The paper
  finds the effect in every subperiod 1963-2002 and internationally
  (Heston & Sadka 2010: Canada, Japan, 12 European countries, seasonal
  strategies beat non-seasonal by >1%/month). Works best as a RELATIVE
  bet within a diversified book — the seasonal component is a small
  slice of each stock's return.

WHEN IT DOESN'T:
  Regime breaks in calendar flows (tax-law changes, the long decay of
  the January effect itself). Single-name shocks swamp the seasonal
  echo — the signal is a 5-year average, so a stock undergoing real
  fundamental change keeps its stale seasonal label. And above all:
  COSTS. The whole book turns over every month (the paper's own
  Section 5.5 warning) — at real-world spreads the paper's edge can
  vanish, which is why the authors suggest using seasonality as an
  EXECUTION OVERLAY (delay a planned sale/purchase by a month) rather
  than a standalone strategy.

PAPER-UNIQUE ITEMS:
  - Signal = average SAME-calendar-month return over the prior K years
    (lags 12/24/.../12K), NOT trailing returns — a stock's January
    signal uses only past Januarys.
  - All K lags required valid (no partial averages): a stock with 4 of
    5 Januarys gets no signal that month.
  - Decile sorts (top/bottom decile), monthly rebalance, full-book
    turnover by construction.
  - The 2008 paper's pattern extends to 20 annual lags; our hs_ls_10y
    mode tests whether a longer echo helps or just adds staleness.
  - REFRAMED MODE `hs_reframed` (our addition, Oct 2026; approach B --
    conviction-gated short): the short bottom-decile leg is taken only
    when that month's seasonal signal gap (top-decile mean minus
    bottom-decile mean) is at/above its trailing 36m median (PIT, min
    12 obs). Shorting a weak signal just pays turnover on a ~zero edge;
    the gate keeps the short leg for months when the echo is actually
    discriminating. Long leg identical to hs_ls every month.

DRAWDOWN ANATOMY (observed, gross; re-measured Oct 14, 2026 with the
runner's B.shift(1) convention — see the SOURCE Validation note):
  - hs_ls (-43.77%, peak 2006-01-30 -> trough 2026-04-29, NEVER
    recovered): a 20-year bleed. Cause: structural decay, not an event.
    Mechanism: the same-calendar-month echo has no premium left on S&P
    500 large caps 2000+ — the decile spread earns -0.08%/yr gross with
    21x annual turnover, i.e. negative net of any realistic cost. This
    is the paper's own Section 5.5 warning realized: full monthly
    turnover for a ~zero gross edge. Lesson: on large caps the
    seasonality is an execution-timing overlay at best, not a
    standalone spread. Documented negative — kept next to the keepers.
  - hs_long (-55.22%, peak 2007-07-13 -> trough 2008-11-20, recovered
    2010-04-05): GFC. Cause: exogenous crash. Mechanism: concentrated
    top-decile long book with full market beta and no hedge; the
    seasonal tilt (15.76% vs 14.56% PIT-EW) is a return kicker, not
    protection. Lesson: the edge, such as it is, is all in stock
    selection — drawdowns mirror the market.
  - hs_long COVID (-44.99%, peak 2018-08-29 -> trough 2020-03-23,
    recovered 2020-11-09): same mechanism — fast crash, full beta.
  - hs_ls_10y (-20.77%, peak 2021-11-08 -> trough 2026-07-29, not
    recovered): the 10-year echo spread is calmer (lower vol) but still
    ~zero premium (0.66%/yr gross, 21x turnover) — a longer echo does
    not resurrect the edge, it just smooths the bleed.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "hestonsadka")
  - Full-library run: data/final_summary_report.csv
  - Strategy-specific: data/hestonsadka_validation.csv (written by __main__)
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

import pandas as pd

from algo import Algo
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on  # noqa: E402
from taa_common.signals import month_ends_from_index as _month_ends

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["hestonsadka_validation.csv"],
}

DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes

# ============================================================
# HESTON-SADKA MODE REGISTRY
# ============================================================
HESTONSADKA_MODE_REGISTRY = {
    "hs_ls": {
        "label": "Heston-Sadka (2008) seasonal L/S: 5y same-month decile spread",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "years": 5,
        "long_only": False,
        "citation": (
            "Heston & Sadka (2008, JFE): same-calendar-month returns "
            "predict, significant to 20 annual lags. Faithful "
            "reconstruction on S&P 500 PIT 1995+."
        ),
    },
    "hs_long": {
        "label": "Heston-Sadka (2008) seasonal long-only: 5y top decile",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "years": 5,
        "long_only": True,
        "citation": (
            "Heston & Sadka (2008, JFE) long leg: top same-calendar-month "
            "decile. Long-only adaptation on S&P 500 PIT 1995+."
        ),
    },
    "hs_ls_10y": {
        "label": "Heston-Sadka seasonal L/S: 10y same-month decile spread",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "years": 10,
        "long_only": False,
        "citation": (
            "Heston & Sadka (2008, JFE) robustness: pattern persists to 20 "
            "annual lags; 10y echo variant on S&P 500 PIT 1995+."
        ),
    },
    "hs_long_10y": {
        "label": "Heston-Sadka seasonal long-only: 10y same-month top decile",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "years": 10,
        "long_only": True,
        "citation": (
            "Heston & Sadka (2008, JFE) 10y echo long leg: top "
            "same-calendar-month decile, short-leg capital in BIL. "
            "Long-only adaptation on S&P 500 PIT 1995+."
        ),
    },
    "hs_reframed": {
        "label": "Heston-Sadka seasonal, conviction-gated spread (reframed)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "years": 5,
        "long_only": "gated",
        "citation": (
            "Our reframe of hs_ls (approach B, Oct 2026): the short "
            "bottom-decile leg is taken only when the seasonal signal "
            "gap (top-decile mean minus bottom-decile mean same-month "
            "signal) is at or above its trailing 36m median (PIT). "
            "Rationale: the echo's premium on large caps is ~zero; "
            "shorting a weak/negative signal just pays turnover. Long "
            "leg identical to hs_ls every month."
        ),
    },
}

MODE_REGISTRY = HESTONSADKA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HestonSadka": ["hs_ls", "hs_long", "hs_ls_10y", "hs_long_10y", "hs_reframed"]}


class HestonSadka(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HestonSadka":
        key = mode.lower()
        if key not in HESTONSADKA_MODE_REGISTRY:
            raise ValueError(f"Unknown HestonSadka mode: {mode}")
        cfg = HESTONSADKA_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return HestonSadka(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            years=kwargs.pop("years", cfg["years"]),
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="hs_ls", index="sp500", years=5, long_only=False, **kwargs):
        super().__init__(min_history_months=3, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.years = years
        # "gated" = conviction-gated short (reframed mode).
        self.gated = long_only == "gated"
        self.long_only = bool(long_only) if not self.gated else False
        self.investable = []
        self._picks = {}
        self._B_m = None

    def _compute_monthly_weights(self, closes: pd.DataFrame) -> pd.DataFrame:
        closes = closes.sort_index()
        me = _month_ends(closes.index)
        R = closes.loc[me].pct_change(fill_method=None)  # monthly returns
        K = self.years
        # Signal at end of month t for holding month t+1:
        #   mean of R at months (t+1)-12k, k=1..K  ==  R.shift(12k-1)[t]
        parts = [R.shift(12 * k - 1) for k in range(1, K + 1)]
        S = sum(parts) / K
        nvalid = sum(p.notna() for p in parts)
        S = S.where(nvalid == K)  # all K lags required
        cols = list(closes.columns)
        B = pd.DataFrame(0.0, index=me, columns=cols)
        # Pre-pass (reframed mode): seasonal signal gap per month for the
        # conviction gate. gap[t] = mean top-decile signal - mean
        # bottom-decile signal; the short leg is taken only when the gap
        # is at/above its trailing 36m median (PIT, min 12 obs).
        picks, gaps = {}, {}
        for t in me:
            srow = S.loc[t].dropna()
            if len(srow) < 50:
                continue
            try:
                members = set(members_on(self.index, t.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            cand = srow.loc[[c for c in srow.index if c in members]]
            if len(cand) < 50:
                continue
            ranked = cand.sort_values(ascending=False)
            n = max(1, len(ranked) // 10)
            top = ranked.index[:n].tolist()
            bot = ranked.index[-n:].tolist()
            picks[t] = (top, bot)
            if self.gated:
                gaps[t] = float(srow.loc[top].mean() - srow.loc[bot].mean())
        gate = {}
        if self.gated and gaps:
            gser = pd.Series(gaps).sort_index()
            for t in gser.index:
                hist = gser.loc[:t].iloc[:-1]  # strictly before t (PIT)
                gate[t] = True if len(hist) < 12 else bool(gser.loc[t] >= hist.tail(36).median())
        for t, (top, bot) in picks.items():
            short_on = True if not self.gated else gate.get(t, True)
            self._picks[t] = {"long": top, "short": [] if (self.long_only or not short_on) else bot}
            if self.long_only:
                B.loc[t, top] = 1.0 / len(top)
            elif self.gated and not short_on:
                # Reframed: long leg identical to hs_ls; the gated-off
                # short notional sits in implicit cash.
                B.loc[t, top] = 0.5 / len(top)
            else:
                B.loc[t, top] = 0.5 / len(top)
                B.loc[t, bot] = -0.5 / len(bot)
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        self._B_m = B_m
        if B_m.empty:
            raise ValueError("No valid Heston-Sadka signals in sample.")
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
    yrs = (B_m.index[-1] - B_m.index[0]).days / 365.25
    return float(dW.mean() * (len(B_m) / yrs))


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    rows = []
    for mode in HESTONSADKA_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = HestonSadka.from_registry(mode)
            res = algo.run_daily_direct(px)
            # Runner Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1).
            # Fixed Oct 14, 2026: main() previously used res.equity
            # unshifted (same-day execution) — a 1-day lookahead that
            # flattered the validation figures (hs_ls +0.56% -> -0.08%
            # honest). The runner's official numbers were always clean.
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            eq = (1 + rets).cumprod()
            s = compute_stats(eq / eq.iloc[0])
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
    out = os.path.join(DATA, "hestonsadka_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")
    print(
        "Paper: Heston & Sadka (2008, JFE): same-calendar-month "
        "seasonality significant to 20 annual lags; follow-up reports "
        "~13%/yr 1963-2011. Authors' own warning (Sec 5.5): full monthly "
        "turnover may make it unprofitable net of costs — suggested as "
        "an execution overlay, not a standalone strategy."
    )


if __name__ == "__main__":
    main()
