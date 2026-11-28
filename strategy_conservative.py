#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONSERVATIVE FORMULA (van Vliet & Blitz 2018; Schwartz & Hanauer 2024).
========================================================================
Pim van Vliet and David Blitz's Conservative Formula selects stocks that
are simultaneously low-volatility, high-momentum and high-payout, by a
dead-simple rank-sum: rank every stock on (1) 36-month trailing
volatility (lower better), (2) 12-1 month momentum (higher better),
(3) net payout yield = dividend yield + net share buyback % (higher
better); add the three ranks; the lowest total score wins.

Schwartz & Hanauer (Dec 2024, "Formula Investing") re-tested it against
Piotroski's F-Score, Greenblatt's Magic Formula and Carlisle's
Acquirer's Multiple on all US common shares (NYSE/AMEX/NASDAQ ex
microcaps), Jul 1963-Dec 2022: all four formulas generate significant
raw and risk-adjusted returns via efficient style-factor exposure, but
no single formula dominates every metric — the Acquirer's Multiple had
the highest top-decile return, the Conservative Formula the highest
top-minus-bottom return and CAPM alpha spread, and the Magic Formula
the highest residual alpha. For concentrated 40-stock long-only
portfolios post-2000, "the Magic and Conservative Formulas offered the
highest raw and risk-adjusted performance, respectively" — with
performance decay in the most recent years for all formulas.

SOURCE:
  - van Vliet, P. & Blitz, D. (2018), "The Conservative Formula:
    Quantitative Investing Made Easy", Journal of Portfolio Management
    (SSRN 3145152): 100 stocks, equal weight, quarterly rebalance.
  - Schwartz, M. & Hanauer, M. (Dec 2024), "Formula Investing"
    (fa-mag.com / Morningstar coverage): DIY/retail perspective —
    long-only 40-stock portfolios, quarterly rebalance, value-weighted
    capped at the 80th percentile of NYSE market value.
  - Status: labeled reconstruction (rank definitions are the papers';
    weighting/rebalance cadence choices documented below).
  - What we implemented (two modes):
      * conservative40:  top 40 by rank-sum, equal weight (the 2024
        paper's DIY spec, weighting simplified — see deviation).
      * conservative100: top 100 by rank-sum, equal weight (the 2018
        paper's original spec).
    Quarterly anchors at Mar/Jun/Sep/Dec month-ends, next-open
    execution, buy-and-hold between anchors (anchor rows only in B_m).
    Legs at each anchor T, PIT S&P 500 members:
      vol36  = std of daily returns over trailing 756 trading days
               (lower better);
      mom12_1 = close[T-1mo]/close[T-12mo] - 1 (higher better);
      npy    = trailing-12m dividend yield + net buyback %,
               buyback % = (shares[T-4q] - shares[T])/shares[T-4q]
               from PIT share counts (higher better).
    Rank-sum with rank 1 = best per leg; lowest total wins; top N
    equal-weight. Ties broken deterministically (ticker order).
  - Deviations from the papers:
      * Universe is PIT S&P 500 (large-cap, ~500 names) vs the papers'
        broad US universe ex microcaps — our NPY/vol/momentum ranks
        are computed within large caps only.
      * Equal weighting in both modes; the 2024 DIY spec is
        value-weighted capped at the 80th NYSE percentile (we keep the
        library's equal-weight convention for stock screens).
      * Dividend yield from FMP cash-dividend history
        (data/divyield_ttm.csv, built by data/build_divyield_cache.py,
        registered in data/ensure_cache.py); buyback % from PIT
        diluted shares outstanding (lvl_shares/lag4_shares panels).
      * Costs: the 2024 paper's DIY section states no cost assumption;
        we use the library standard gamma=0.0002 (2bps half-turnover).
      * Price panel starts 2015-01-02, so the 36m vol leg is only valid
        from Jan 2018: backtest starts at the Mar-2018 anchor.
  - Published numbers we validate against:
      * 40-stock long-only, quarterly, value-weighted capped,
        Jan 2000-Dec 2022 (quant-investing.com summary of the paper):
        11.4% average annual return, Sharpe 0.78, CAPM alpha 5.8%,
        much lower drawdown than the market in crashes (2000-02,
        2008, 2020).
      * Decile analysis 1963-2022: Conservative Formula has the
        highest top-minus-bottom return and CAPM alpha spread of the
        four formulas.
  - Validation (measured) 2026-10-11, PIT S&P 500, Mar 2018 -> Oct 2026,
    quarterly anchors, next-open execution, 2bps half-turnover cost,
    PRICE-ONLY returns (dividends missing, ~1.5-2pp/yr):
      conservative40  8.55% CAGR / 0.56 Sharpe / -39.83% MaxDD / 1.8x TO
      conservative100 9.08% CAGR / 0.59 Sharpe / -39.87% MaxDD / 1.3x TO
    Gap vs published (11.4%/0.78/5.8% CAPM alpha, 2000-2022): window —
    ours is 2018-2026 (COVID crash + 2022 bear + mega-cap growth
    leadership, hostile to low-vol/value tilt; published window holds
    two full value-friendly crashes) — plus price-only vs total return,
    equal-weight vs value-weighted-capped, and S&P 500-only vs broad
    US. Screen verified working: Sep-2026 vintage = TRV/BNY/XOM/PFG/
    AFL/PRU/FTV/STT/VZ/HSIC (insurers/energy/telecom — textbook
    low-vol high-payout). CAGRs are UPPER BOUNDS (coverage caveat).
    See data/conservative_validation_20261011.csv.
  - FIX 2026-11-14 (#17, MONTHEND): the monthly index moved from
    `stock_pit.monthly_index()` (calendar month-ends) to
    `trading_calendar.last_trading_days(closes.index)`; the dividend-yield panel is
    relabelled to the same trading-day labels via `relabel_month_end`, and 12-month
    lookups are now positional. Runner trial, frozen Nov 10, 2026 snapshot:
    conservative40 8.83% -> 8.97% / 0.51 -> 0.52 / -39.99% MaxDD; conservative100
    9.46% -> 9.48% / 0.55 / -40.11% unchanged (2018-04-02 -> 2026-10-09). The Oct-11
    validation figures above are pre-fix; re-measure at the next validation run.
  - EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware —
    each day's X_d encodes the EXACT honest next-open daily return
    (overnight on the old position + intraday on the new, minus 2bps
    costs) uniformly, so the runner's close-to-close recomputation
    (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
    Verified Nov 14 (Nov 11 data vintage): conservative40 8.59% /
    0.50 / -39.83%, conservative100 9.13% / 0.53 / -39.87% — the MaxDDs
    match the Oct-11 standalone figures exactly, and the CAGRs are
    within 0.05pp of them. Before the fix the runner reported 8.83% /
    0.51 / -39.99% (40) and 9.46% / 0.55 / -40.11% (100) — the old
    close-to-close X overstated both modes by ~0.4pp. The #17 trial
    figures (8.97%/9.48%) above are superseded.

SURVIVORSHIP/DATA-COVERAGE WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the
  price panel covers 786 tickers and the PIT fundamentals file misses
  many delisted ever-members. The backtest can only trade names with
  price + fundamental coverage, so measured CAGRs are UPPER BOUNDS
  (same caveat as the sibling stock-picker family; see
  strategy_acquirers_multiple.py).

ALGORITHM INTUITION:
  Each leg removes a different way to lose money: low volatility avoids
  the lottery tickets, momentum avoids catching falling knives, and net
  payout yield (dividends + buybacks) selects firms returning cash
  rather than empire-building. The rank-sum integration is the point —
  van Vliet & Blitz show the formula beats each leg alone by 2-3pp/yr
  on an equal-risk basis purely from diversification across the three
  weakly-correlated signals.

WHEN IT WORKS:
  Crashes and grinding bears: the low-vol leg dominates and the
  portfolio draws down far less than the market (2000-02, 2008, 2020
  in the published record). Stable trending markets where momentum
  and payout compound quietly.

WHEN IT DOESN'T:
  Sharp V-recoveries led by the highest-beta junk (the low-vol leg
  lags the rebound — Q1 2020 COVID rebound in the published
  critique); narrow mega-cap growth leadership where 40-100
  diversified names can't keep up with concentration; the "Quant
  Winter" 2018-2020 value/momentum slump hit all four formulas.

PAPER-UNIQUE ITEMS:
  - PIT discipline: share counts and dividend history use only
    information available at T (stock_pit.build_panels with
    acceptedDate <= T; dividends are cash events, never revised).
  - vol36: trailing 756-trading-day std of daily simple returns,
    min_periods = 756 (full 3y required) — first valid Jan 2018.
  - mom12_1 at anchor T: closes_m[T-1mo]/closes_m[T-12mo] - 1
    (11-month return ending one month before formation).
  - npy: divyield_ttm panel (TTM cash dividends / month-end close)
    + (lag4_shares - lvl_shares)/lag4_shares; members missing any
    leg are ineligible that quarter.
  - Rank-sum: per-leg rank (1 = best, ties by ticker order), summed;
    lowest total wins; top 40 / top 100 equal-weight.
  - Quarterly anchors only in B_m (Mar/Jun/Sep/Dec); the engine drifts
    holdings daily between anchors = buy-and-hold vintages.
  - Turnover: one reselection per quarter; reported explicitly per mode.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - Expect the worst episode at COVID (Mar 2020) or the 2022 bear, but
    markedly shallower than the market — the published 2000-2022
    record shows the formula protecting capital in 2000-02, 2008 and
    2020. Observed vs inferred: MaxDD depth observed; episode
    attribution inferred — needs review via holdings-level
    decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "conservative")
  - Strategy-specific: data/conservative_validation_20261011.csv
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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import last_trading_days, month_end, relabel_month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Universe is dynamic (PIT S&P 500 screen); SPY is the declared runner-frame
# ticker (required_tickers). Panels come from sp500_ohlcv.parquet + the PIT
# fundamentals file via stock_pit helpers.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["divyield_ttm.csv", "fundamentals_pit_q.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

VOL_DAYS = 756  # 36 months of trading days

MODE_PARAMS = {
    # Schwartz & Hanauer (2024) DIY spec: 40-stock long-only.
    "conservative40": {"top_n": 40, "tickers": {}},
    # van Vliet & Blitz (2018) original spec: 100-stock.
    "conservative100": {"top_n": 100, "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class ConservativeFormula(Algo):
    """Conservative Formula: low-vol + momentum + net payout rank-sum."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    def required_tickers(self):
        # Self-loads its own panel; give the runner a non-empty SPY frame
        # (source scan otherwise picks up strings like "CAGR" as tickers
        # and skips the PIT SPY injection -> "insufficient data (0 tickers)").
        return ["SPY"]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ConservativeFormula":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown conservative mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return ConservativeFormula(mode=key, **cfg, **kwargs)

    def __init__(self, mode="conservative40", top_n=40, gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.top_n = int(top_n)
        self.gamma = float(gamma)
        self.tickers = tickers or {}
        self._picks = {}
        self._coverage = {}

    @staticmethod
    def _vol36_panel(closes):
        rets = closes.pct_change(fill_method=None)
        vol = rets.rolling(VOL_DAYS, min_periods=VOL_DAYS).std()
        # Last-TRADING-day month labels (§2.2; fixed 2026-11-14, #17).
        return month_end(vol[vol.notna().any(axis=1)], "last")

    def _monthly_weights(self, months, panels, closes_m, vol_m, divy):
        shares = panels["lvl_shares"]
        lag4 = panels["lag4_shares"]
        buyback = (lag4 - shares) / lag4  # + = net buyback (PIT)

        B = pd.DataFrame(0.0, index=months, columns=list(closes_m.columns))
        anchors = [T for T in months if T.month in (3, 6, 9, 12)]
        for T in anchors:
            tstr = T.date().isoformat()
            # need 12m of monthly closes for mom12_1 (vol36 handled by dropna).
            # Positional lookups: T - MonthEnd(k) is a calendar month-end that
            # no longer exists in the relabelled (last-trading-day) index.
            if T not in closes_m.index:
                continue
            pos = closes_m.index.get_loc(T)
            if pos < 12:
                continue
            members = sorted(sp.pit_members(members_on("sp500", tstr), closes_m, panels))
            if not members:
                continue
            v = -vol_m.loc[T, members]  # lower better
            m = closes_m.loc[closes_m.index[pos - 1], members] / closes_m.loc[closes_m.index[pos - 12], members] - 1.0
            npy = divy.loc[T, members] + buyback.loc[T, members]
            legs = pd.DataFrame({"vol": v, "mom": m, "npy": npy})
            legs = legs.dropna()
            self._coverage[T] = (len(members), len(legs))
            if len(legs) == 0:
                continue
            ranks = legs.rank(axis=0, ascending=False, method="first")
            total = ranks.sum(axis=1).sort_values(kind="mergesort")
            picks = total.head(self.top_n).index.tolist()
            self._picks[T] = picks
            B.loc[T, picks] = 1.0 / len(picks)
        return B.loc[(B != 0).any(axis=1)]

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        # Month labels are last TRADING days (§2.2; fixed 2026-11-14, #17):
        # the old sp.monthly_index() returned calendar month-ends. Same
        # month coverage as before (Jan 2015 onward), labels moved.
        months = last_trading_days(closes.index)
        months = months[months >= pd.Timestamp("2015-01-01")]
        panels = sp.build_panels(sp.full_panel_specs(), months=months)
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        # reindex: the 36m vol panel starts ~3y after closes; anchors before
        # that raised KeyError instead of being dropped by legs.dropna().
        vol_m = self._vol36_panel(closes).reindex(months)
        divy = pd.read_csv(ensure_cache("divyield_ttm.csv"), index_col=0, parse_dates=True)
        # divyield is indexed by calendar month-ends; relabel to the same
        # last-trading-day labels so reindex(months) aligns.
        divy = relabel_month_end(divy, closes.index)
        divy = divy.reindex(months).fillna(0.0)
        B_m = self._monthly_weights(months, panels, closes_m, vol_m, divy)
        eq, to = sp.execute_next_open(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Delay all-zero (trade-to-cash) month-end rows by one day: on a
        # trade-to-cash day the honest return is the overnight gap on the
        # OLD position plus exit costs, but B.shift(1)[trade day] would
        # be the NEW (all-zero) weights, leaving the fill-aware X below
        # nothing to attach that day's return to. Recording the old
        # weights on the month-end row itself (the zero takes effect on
        # the trade day, when the exit actually happens) closes that gap
        # without touching re-entry days, where the NEW weights are what
        # B.shift(1) must carry. (#100 Pattern-A refinement of #177.)
        # _monthly_weights drops all-zero anchor rows, so this is a
        # no-op safety net here; the abs-sum test is used (a signed book
        # would also sum to ~0 on a live row).
        for T in B_m.index:
            if float(B_m.loc[T].abs().sum()) == 0.0 and T in B_d.index:
                pos = closes.index.get_loc(T)
                if pos > 0:
                    B_d.loc[T] = B_d.iloc[pos - 1].values

        # Fill-aware X (fixed 2026-11-14 per #100 Pattern-A; same issue
        # class as #177 darvas / #178 defabsret / #165 nr7). The honest
        # engine compounds overnight (close->open) and intraday
        # (open->close) separately, and trades at the OPEN of the day
        # after month-end T (overnight gap belongs to the OLD position,
        # new position earns intraday only, minus 2bps costs). The runner
        # always computes (B.shift(1)*(X-1)) with X as close-to-close,
        # which (a) credits the new position with the overnight gap it
        # never earned, and (b) misses the overnight/intraday compounding
        # split. Instead, encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so that B.shift(1)[d] @ (X_d[d]-1) == R[d]
        # to machine precision.
        honest_rets = eq.pct_change(fill_method=None).fillna(0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in eq.index:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 (all cash) so the runner records 0, but the honest
                # return is non-zero (e.g., cash-entry day: overnight gap
                # on the old position plus exit costs). Cannot be encoded
                # with zero weights; the runner will miss it. (Rare; the
                # zero-row delay above closes trade-to-cash days, so this
                # is only the very first trade day, which the runner drops
                # anyway.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: ConservativeFormula for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ConservativeFormula": ["conservative40", "conservative100"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = ConservativeFormula.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        avg_names = float(np.mean([len(p) for p in a._picks.values()]))
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_eligible": round(float(np.mean([c[1] for c in cov])), 1),
                "avg_names": round(avg_names, 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:16s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"elig {np.mean([c[1] for c in cov]):6.0f}"
        )
    out = os.path.join(DATA, "conservative_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
