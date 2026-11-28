#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
O'SHAUGHNESSY MARKET LEADERS VALUE — OSAM (composite factsheet, 2021 vintage).

SOURCE:
  - Strategy: O'Shaughnessy Asset Management, "Market Leaders Value"
    (institutional composite; factsheet vintage 3Q21 / 1Q24).
    URL: https://www.osam.com/factsheets/Market Leaders Value - Intermediary Factsheet - 1Q 2024.pdf
  - Status: LABELED RECONSTRUCTION. OSAM discloses the factor families
    (quality, valuation, shareholder yield = dividends + buybacks),
    the large-cap domestic universe, and that stocks are "selected and
    weighted based on conviction" with sector/industry constraints —
    but the exact metrics, the composite weighting, and the
    conviction-weighting scheme are UNDISCLOSED. Every choice below is
    our spec, documented under PAPER-UNIQUE ITEMS.
  - What we implemented: annual (December) composite rank on PIT S&P 500
    members using point-in-time TTM fundamentals:
      QUALITY pillar:    z(ROA) + z(CFO/TA) + z(gross profitability)
      VALUATION pillar:  z(E/P) + z(S/P) + z(EBITDA/EV) + z(B/P)
      SH-YIELD pillar:   z(dividend yield) + z(buyback yield)
    Composite = equal-weight mean of the three pillar z-scores
    (winsorized at +/-3). Buy top decile (oshaughnessy_mlv) or top
    quintile (oshaughnessy_mlv_quintile), equal-weight, next-open
    execution, 2bps half-turnover cost. $500k/day liquidity floor.
  - Deviations from OSAM (undisclosed, so all are our choices):
      * Universe: OSAM "mostly large-cap domestic" (Russell 1000 Value
        benchmark) -> PIT S&P 500 members (investable_universe).
      * Metric selection: OSAM names no metrics; ours are the canonical
        academic proxies for its three families (documented above).
      * Weighting: OSAM conviction-weights (undisclosed) -> we
        equal-weight (the task caveat; a labeled reconstruction).
      * Sector/industry constraints: dropped — no PIT GICS mapping
        exists in the repo for the full panel.
      * Rebalance: annual December (OSAM discloses "periodic"
        rebalancing only).
      * Buyback yield = (shares_{T-12} - shares_T)/shares_{T-12} from the
        PIT shares panel (net buybacks incl. issuance offset).
  - Validation vs OSAM: factsheet (periods ending 03/31/2024, since
    inception 12/01/2001): gross Sharpe 0.58 vs Russell 1000 Value 0.43;
    upside capture 114.4 / downside 97.6. Our PIT window starts Dec-2017
    (fundamentals panel begins Jan-2016; buyback yield needs T-12), so
    no exact replication is possible. Observed 2018-01-2026-10 (total-
    return OHLCV, Nov 2026): top-decile 12.49%/0.69/-35.9%,
    top-quintile 13.20%/0.74/-35.3% vs IWD (Russell 1000 Value ETF)
    10.75%/0.66/-38.5% and SPY 14.59%/0.82/-33.7% — both modes now
    beat the benchmark OSAM uses. Split of the Nov 2026 correction:
    (a) restoring the Dec-2017/2022/2023 rebalances alone (raw panel)
    gave 9.20%/0.54/-35.2% and 10.81%/0.63/-36.9% -- exactly the
    Oct-13 validation figures, which the shipped code had failed to
    reproduce; (b) the total-return panel then added +3.29pp (decile)
    / +2.39pp (quintile) CAGR -- the raw panel had excluded dividends.
    OSAM's numbers are net of a different (undisclosed) weighting and
    a 2001+ window including the value-friendly 2000s.

ALGORITHM INTUITION:
  The bet is O'Shaughnessy's lifelong one: single factors fail because
  cheapness alone buys broken businesses and quality alone buys
  expensive glamour. Forcing the three families to cross-examine each
  other — profitable AND cheap AND returning cash to shareholders —
  selects market leaders whose cheapness is a discount, not a warning.

WHEN IT WORKS:
  - Value rotations and earnings-driven markets (2021-22, 2016-style):
    profitable cash-cows re-rate while speculative growth deflates.
  - Rising-rate regimes: high shareholder yield + low multiples is the
    natural anti-duration equity book.

WHEN IT DOESN'T:
  - Mega-cap growth stampedes (2017-20, 2023-24): the composite
    systematically underweights the expensive winners driving the
    index; expect deep tracking-error drawdowns vs the S&P 500.
  - Profit recessions where "quality" TTM screens are stale: trailing
    profitability ranks peak just as earnings roll over.

PAPER-UNIQUE ITEMS:
  - The three-pillar structure (quality / valuation / shareholder
    yield) is OSAM's; every metric, the equal pillar weighting, the
    equal-weight portfolio, and the December annual rebalance are OUR
    SPEC (see SOURCE deviations).
  - All fundamentals are point-in-time TTM (data/
    fundamentals_ttm_pit.parquet); membership is PIT
    (data/investable_universe.py). No survivorship bias by
    construction, but delisted ever-members missing from the price
    panel cannot be traded — CAGRs are UPPER BOUNDS (see sibling
    strategy_oshaughnessy.py for the measured impact on this family).
  - Costs: 2bps half-turnover at next open (Maulin's standing cost).

DRAWDOWN ANATOMY:
  (Observed on the Dec-2017-2026 validation window, total-return panel,
  equity_net; episode attribution inferred — needs review via
  holdings-level decomposition.)
  - Mar-2020: observed MaxDD trough 2020-03-23 for both modes
    (-35.9% decile, peak 2020-02-19, recovered 2020-06-08; -35.3%
    quintile, peak 2020-02-12, recovered 2020-07-31). The cheap-
    cyclical/energy loading in the value pillar fell harder than the
    broad market — the classic value-factor crash signature.
  - 2022: second-worst episode, trough 2022-09-30 (-26.4% decile,
    peak 2021-12-29, recovered 2024-01-30; -24.1% quintile, peak
    2022-01-04, recovered 2023-07-31). Rate shock punished
    long-duration growth; the value composite held up relatively
    better than in Mar-2020 but still drew down with the market.
  - 2023-24 mega-cap rally: tracking-error drawdown vs cap-weighted
    benchmarks (not an absolute drawdown) — the cost of avoiding
    expensive winners.
  - Observed vs inferred: MaxDD depth/date observed; pillar-level
    attribution inferred.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search
    "strategy_oshaughnessy_mlv.py")
  - Strategy-specific: data/oshaughnessy_mlv_validation_20261013.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new metric or
    weighting change gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the pillar/metric spec in sync with code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from taa_common.metrics import perf_stats
from trading_calendar import month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

from stock_pit import execute_next_open  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_ohlcv_tr.parquet"],
    "csv": ["divyield_ttm.csv", "oshaughnessy_mlv_validation_20261013.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv_tr.parquet")
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")
try:
    DIVY_CACHE = ensure_cache("divyield_ttm.csv")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    DIVY_CACHE = os.path.join(DATA, "divyield_ttm.csv")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)
WINSOR = 3.0
LIQ_FLOOR = 500_000  # $/day, 20d average

# Per-algorithm ticker roles — the single place to update tickers
# for oshaughnessy_mlv. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # fully-invested screen; empty signal -> cash (0 weight)
}

MODE_PARAMS = {
    "oshaughnessy_mlv": {
        "label": "O'Shaughnessy Market Leaders Value: composite rank -> top decile, equal weight",
        "frac": 0.10,
        "tickers": _TICKERS,
    },
    "oshaughnessy_mlv_quintile": {
        "label": "O'Shaughnessy Market Leaders Value: composite rank -> top quintile, equal weight",
        "frac": 0.20,
        "tickers": _TICKERS,
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    # Total-return OHLCV (data/build_ohlcv_tr.py): raw FMP OHLCV x Yahoo
    # total-return-close factor, so dividends are INCLUDED in returns.
    # The raw panel (sp500_ohlcv.parquet) excludes dividends and
    # understated this value screen by ~3.3-4.1pp/yr (Nov 2026 fix).
    px = pd.read_parquet(ensure_cache("sp500_ohlcv_tr.parquet")).sort_index()
    return (px["Close"].astype(float), px["Open"].astype(float), px["Volume"].astype(float))


def load_fund_panel():
    """Field -> DataFrame(month-end x ticker) from the shared PIT cache."""
    panel = pd.read_parquet(FUND_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


def load_divyield():
    dy = pd.read_csv(DIVY_CACHE, index_col=0, parse_dates=True)
    dy.index = pd.to_datetime(dy.index)
    return dy


def _zscore(s):
    s = s.dropna()
    if len(s) < 10:
        return pd.Series(np.nan, index=s.index)
    z = (s - s.median()) / s.std()
    return z.clip(-WINSOR, WINSOR)


# ============================================================
# STRATEGY
# ============================================================
class OShaughnessyMLV(Algo):
    """Market Leaders Value composite rank. Annual December rebalance."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OShaughnessyMLV":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown oshaughnessy_mlv mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return OShaughnessyMLV(mode=key, **cfg, **kwargs)

    def __init__(self, mode="oshaughnessy_mlv", frac=0.10, label="", tickers=None, gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.frac = frac
        self.label = label
        self.tickers = dict(tickers or _TICKERS)
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _composite(self, T, members, closes_m, fund, divy_m):
        """Composite z-score Series for members at month-end T (PIT)."""

        def _row(panel, members, when=None):
            """Row for month-end `when` (default T), month-matched.

            Fundamental panels keep calendar month-end labels while T is
            the last trading day (month-end relabel, 9c7781b): match by
            month, never by a later month. Exact-date matching silently
            returns NaN when the target date is a weekend/holiday.
            """
            when = T if when is None else when
            if when in panel.index:
                return panel.loc[when].reindex(members)
            same = panel.index.to_period("M") == when.to_period("M")
            if not same.any():
                return pd.Series(np.nan, index=members)
            return panel.loc[same].iloc[-1].reindex(members)

        px = _row(closes_m, members)
        mktcap = _row(fund["shares"], members) * px
        ta = _row(fund["ta"], members)
        ev = mktcap + _row(fund["debt"], members) - _row(fund["cash"], members)

        # --- Quality pillar ---
        q = pd.DataFrame(
            {
                "roa": _row(fund["ni_ttm"], members) / ta,
                "cfroa": _row(fund["cfo_ttm"], members) / ta,
                "gp": _row(fund["gp_ttm"], members) / ta,
            }
        )
        # --- Valuation pillar ---
        v = pd.DataFrame(
            {
                "ep": _row(fund["eps_ttm"], members) / px,
                "sp": _row(fund["rev_ttm"], members) / mktcap,
                "ebitda_ev": _row(fund["ebitda_ttm"], members) / ev,
                "bp": _row(fund["equity"], members) / mktcap,
            }
        )
        # --- Shareholder-yield pillar ---
        T12 = T - pd.DateOffset(months=12)
        sh_now = _row(fund["shares"], members)
        # Month-matched lookup (fixed Nov 2026): the old exact-date
        # .loc[T12] returned all-NaN when T12 fell on a weekend --
        # Dec-2017/2022/2023 rebalances then had an empty composite
        # and the strategy sat in cash through 2023-24.
        sh_prev = _row(fund["shares"], members, T12)
        buyback_y = (sh_prev - sh_now) / sh_prev
        y = pd.DataFrame(
            {
                "divy": _row(divy_m, members),
                "buyback": buyback_y,
            }
        )

        pillars = {}
        for name, df in (("quality", q), ("value", v), ("sh_yield", y)):
            df = df.replace([np.inf, -np.inf], np.nan)
            zs = pd.DataFrame({c: _zscore(df[c]) for c in df.columns})
            pillars[name] = zs.mean(axis=1, skipna=False)
        comp = pd.DataFrame(pillars).mean(axis=1, skipna=False)
        return comp.dropna()

    # --------------------------------------------------------
    def _annual_weights(self, closes, opens, volumes, fund, divy):
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        divy_m = month_end(divy[divy.notna().any(axis=1)], "last")
        dv20 = month_end(volumes.rolling(20).mean(), "last") * closes_m

        # First viable rebalance is Dec-2017 (buyback yield needs T-12
        # shares; the fundamentals panel begins Jan-2016). Cutoff is
        # 2017-12-01, not 2017-12-31: after the month-end relabel
        # (9c7781b) Dec-2017's label is the last trading day
        # (2017-12-29), which a 2017-12-31 cutoff silently excludes
        # (fixed Nov 2026, same root cause as the sh_prev bug).
        rebals = [T for T in months if T.month == 12 and T >= pd.Timestamp("2017-12-01")]
        B = pd.DataFrame(0.0, index=rebals, columns=list(closes.columns))

        for T in rebals:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns]
            if not members:
                continue
            comp = self._composite(T, members, closes_m, fund, divy_m)
            liq = (dv20.loc[T].reindex(comp.index) > LIQ_FLOOR).fillna(False)
            cand = comp[liq]
            n = max(int(len(cand) * self.frac), 1)
            picks = cand.sort_values(ascending=False).head(n).index.tolist()
            self._coverage[T] = (len(members), len(cand), len(picks))
            if picks:
                B.loc[T, picks] = 1.0 / len(picks)
        return B

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens, volumes = load_ohlcv()
        fund = load_fund_panel()
        divy = load_divyield()
        B_m = self._annual_weights(closes, opens, volumes, fund, divy)
        eq, to = execute_next_open(closes, opens, B_m, gamma=self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(eq.index, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d, initial_wealth=1.0)
        res.mode = self.mode
        res.equity_net = eq / eq.iloc[0]
        res.daily_turnover = to
        self._last_result = res
        return res


MODE_REGISTRY = {k: OShaughnessyMLV for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OShaughnessyMLV": ["oshaughnessy_mlv", "oshaughnessy_mlv_quintile"]}


# ============================================================
# VALIDATION
# ============================================================
def _metrics(equity):
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    return s["CAGR"], s["Sharpe"], s["MaxDD"], years


def main():
    print("=" * 72)
    print("O'SHAUGHNESSY MARKET LEADERS VALUE — validation (labeled reconstruction)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = OShaughnessyMLV.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years else 0.0
        cov = np.mean([c[2] for c in algo._coverage.values()]) if algo._coverage else 0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  avg picks {cov:.0f}  "
            f"rebalances {len(algo._coverage)}",
            flush=True,
        )
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr": round(cagr, 4),
                "sharpe": round(sharpe, 3),
                "maxdd": round(maxdd, 4),
                "years": round(years, 2),
                "annual_turnover": round(to, 2),
                "avg_picks": round(float(cov), 1),
                "rebalances": len(algo._coverage),
            }
        )
    out = os.path.join(DATA, "oshaughnessy_mlv_validation_20261013.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
