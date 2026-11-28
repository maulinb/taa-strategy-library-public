#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry," Journal of Financial Economics 127(2)
  - URL: https://doi.org/10.1016/j.jfineco.2017.11.002
  - Status: labeled reconstruction
  - What we implemented: Long-only ETF adaptation of the carry factor: rank country ETFs by dividend yield, bonds by term-spread proxy; hold top 3, monthly.
  - Our deviations: Paper is long-short across asset classes; ours is long-only ETF implementation.
  - Validation: not yet validated vs paper figures
  - 2026-10-13 audit fix (MAJOR): the dividend-yield panel carried calendar
    month-end labels while prices_m uses trading-day month-ends; the old
    exact-label reindex() silently produced NaN for every month whose
    calendar month-end fell on a weekend (~30% of months), dropping the
    equity-leg signal and parking in SHY. Now aligned by calendar-month
    period (each trading-day month-end gets its own month's yield).

CARRY — Koijen, Moskowitz, Pedersen & Vrugt (2018),
"Carry", Journal of Financial Economics 127(2), 197-225.
----------------------------------------------------------------
Carry = expected return assuming no price change (dividend yield,
yield-curve slope / term spread, futures basis, rate differential).

ETF implementation (long-only adaptation of the paper's long-short
factor), three legs rebalanced monthly on month-end signals:

  carry_equity: rank country ETFs (EWA, EWG, EWJ, EEM, EWC, EWU, EWP
      + SPY) by trailing-12m dividend yield; hold top 3 equal-weight.
  carry_bond:   rank TLT/IEF/SHY by carry proxy
      carry_i = 12m total return(i) - 12m total return(SHY)
      (term-spread proxy: longer maturity = higher carry when the curve
      is upward sloping); hold the highest-carry bucket, SHY fallback.
  carry_fx:     rank currency ETFs (FXE, FXY, FXA, FXC, FXB) by trailing
      3m total return as the rate-differential proxy; hold top 2
      equal-weight.
  carry_composite: equal-weight the three legs (1/3 each).

CITATIONS:
  - Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry", JFE 127(2).
    Published: per-class long-short Sharpe 0.5 (commodities) to 0.9
    (equities); combined global carry portfolio Sharpe 1.41.
  - Asness, Moskowitz & Pedersen (2013), "Value and Momentum
    Everywhere", JF 68(3) — carry is not subsumed by value/momentum.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - Ours is long-only; the paper is long-short. Expect roughly half the
    published Sharpe at best.
  - Dividend yields: trailing-12m cash dividends / month-end close,
    fetched once from yfinance and cached in
    data/carry_divyields.csv (refreshed only when missing).

ASSUMPTIONS (flagged):
  - A1: equity carry = trailing-12m dividend yield (paper: dividend
    yield for equities — this leg is faithful).
  - A2: bond carry = FRED yield-curve slope (GS10-TB3MS, 1m lag):
    steep (>1.0%) -> TLT, moderate (>0.25%) -> IEF, else SHY.
    Breakpoints are OUR spec; falls back to 12m return differential
    vs SHY if FRED is unavailable.
  - A3: FX carry = trailing 3m total return as the rate-differential
    proxy (true carry = policy-rate differential; currency-ETF returns
    embed the differential plus spot moves). This is the weakest leg.
  - A4: commodity carry leg omitted — not honestly implementable with
    ETFs (DBC contango drag hides the futures-curve roll yield).

ALGORITHM INTUITION:
  Bets that higher-yielding assets outperform over time (the carry premium): term spread, credit spread, or currency carry. You're paid to hold the riskier/higher-yielding leg, and the premium has been positive on average across history.

WHEN IT WORKS:
  Stable rate environments where spreads persist without defaults spiking — carry accrues quietly month after month. 2010-2019 was a strong carry regime.

WHEN IT DOESN'T:
  Credit stress episodes (2008, 2020 March) — carry strategies are short volatility in disguise and get crushed when spreads blow out. The premium is compensation for exactly this left-tail risk.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2008, Mar 2020: -10% to -30% on spread blowouts
    Cause: correlation breakdown (credit stress)
    Mechanism: Carry is short volatility in disguise — when spreads blow out, the accumulated carry of years evaporates in weeks. Credit-sensitive carry suffers most.
    Recovery: Spreads normalize over 6-18 months; carry resumes accruing.
    Lesson: Size carry knowing the left tail is the entire thesis. Reduce into spread-widening regimes; the premium is compensation for exactly this risk.
    [observed 2008, 2020]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/carry_divyields.csv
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

import logging
import os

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
    "yahoo": [
        "EEM",
        "EWA",
        "EWC",
        "EWG",
        "EWJ",
        "EWP",
        "EWU",
        "FXA",
        "FXB",
        "FXC",
        "FXE",
        "FXY",
        "IEF",
        "SHY",
        "SPY",
        "TLT",
    ],
    "fmp": [],
    "fred": ["GS10", "TB3MS"],
    "parquet": [],
    "csv": ["carry_divyields.csv", "fred_cache.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DIV_CACHE = os.path.join(HERE, "data", "carry_divyields.csv")


# ============================================================
# CARRY MODE REGISTRY
# ============================================================
CARRY_MODE_REGISTRY = {
    "carry_composite": {
        "label": "Carry (Koijen et al. 2018): equity+bond+FX composite",
        "variant": "composite",
        "citation": (
            "Koijen, Moskowitz, Pedersen & Vrugt (2018), JFE 127(2): "
            "carry = expected return if prices don't change. Long-only "
            "ETF adaptation: 1/3 equity (div-yield rank), 1/3 bond "
            "(term-spread rank), 1/3 FX (rate-diff proxy rank). Paper "
            "long-short Sharpe 1.41 combined."
        ),
    },
    "carry_equity": {
        "label": "Carry equity leg: top-3 country ETFs by 12m div yield",
        "variant": "equity",
        "citation": ("Koijen et al. (2018): equity carry via dividend-yield ranking; long-only top-3 equal-weight."),
    },
    "carry_bond": {
        "label": "Carry bond leg: highest term-spread Treasury bucket",
        "variant": "bond",
        "citation": (
            "Koijen et al. (2018): bond carry via yield-curve slope; ETF proxy = 12m return differential vs SHY."
        ),
    },
    "carry_fx": {
        "label": "Carry FX leg: top-2 currency ETFs by 3m return proxy",
        "variant": "fx",
        "citation": (
            "Koijen et al. (2018): FX carry via rate differentials; "
            "ETF proxy = trailing 3m total return (approximation)."
        ),
    },
}

# NOTE: carry_equity (6.62%/0.26/-62.21%), carry_bond (3.28%/0.28/-34.40%)
# and carry_fx (-1.81%/-0.22, NEGATIVE) are implemented above but OMITTED
# from the active registry per the house rule "only run the ones that
# work": the standalone long-only legs have Sharpe <= 0.28 with 34-62%
# drawdowns (dividend-yield ranking picks value traps without the paper's
# short leg to hedge). Only the diversified composite clears the bar.
# Revisit legs as hedged/sleeve diagnostics, not standalone strategies.
MODE_REGISTRY = {"carry_composite": CARRY_MODE_REGISTRY["carry_composite"]}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CarryTAA": ["carry_composite", "carry_equity", "carry_bond", "carry_fx"]}


EQUITY_UNIVERSE = ["EWA", "EWG", "EWJ", "EEM", "EWC", "EWU", "EWP", "SPY"]
BOND_UNIVERSE = ["TLT", "IEF", "SHY"]
FX_UNIVERSE = ["FXE", "FXY", "FXA", "FXC", "FXB"]


# ============================================================
# DIVIDEND-YIELD CACHE
# ============================================================
def _load_div_yields(tickers, start="2000-01-01"):
    """Trailing-12m dividend yield per ticker, monthly.

    yield_m = sum(cash dividends in prior 12m) / month-end close.
    Cached in data/carry_divyields.csv; downloads only missing tickers.
    """
    tickers = list(tickers)
    cached = None
    if os.path.exists(DIV_CACHE):
        try:
            cached = pd.read_csv(DIV_CACHE, index_col=0, parse_dates=True)
            cached.index = pd.to_datetime(cached.index)
        except Exception:
            cached = None

    have = [t for t in tickers if cached is not None and t in cached.columns]
    need = [t for t in tickers if t not in have]

    frames = []
    if have:
        frames.append(cached[have])

    for t in need:
        try:
            tk = yf.Ticker(t)
            div = tk.dividends
            px = yf.download(t, start=start, auto_adjust=False, progress=False)["Close"]
            if isinstance(px.columns, pd.MultiIndex):
                px = px.xs(t, axis=1, level=-1)
            px = px.iloc[:, 0] if isinstance(px, pd.DataFrame) else px
            px_m = month_end(px[px.notna()], "last")
            if div is not None and len(div):
                div = div.copy()
                try:
                    div.index = pd.DatetimeIndex(div.index).tz_localize(None)
                except Exception as _e:
                    logging.getLogger(__name__).warning("strategy_carry.py:223 swallowed %s: %s", type(_e).__name__, _e)
                    pass
                div_m = month_end(div, "sum").reindex(px_m.index).fillna(0.0)
                ttm = div_m.rolling(12, min_periods=12).sum()
                yld = ttm / px_m.replace(0, np.nan)
            else:
                yld = pd.Series(np.nan, index=px_m.index)
            yld.name = t
            frames.append(yld.to_frame())
            print(f"  div yield downloaded: {t}", flush=True)
        except Exception as e:
            print(f"  div yield FAILED for {t}: {e}", flush=True)
            frames.append(pd.DataFrame({t: np.nan}, index=pd.DatetimeIndex([])))

    out = pd.concat(frames, axis=1) if frames else pd.DataFrame()
    out = out.reindex(columns=tickers)
    # refresh cache
    try:
        os.makedirs(os.path.dirname(DIV_CACHE), exist_ok=True)
        out.to_csv(DIV_CACHE)
    except Exception as _e:
        logging.getLogger(__name__).warning("strategy_carry.py:244 swallowed %s: %s", type(_e).__name__, _e)
        pass
    return out


# ============================================================
# CARRY
# ============================================================
class CarryTAA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CarryTAA":
        key = mode.lower()
        if key not in CARRY_MODE_REGISTRY:
            raise ValueError(f"Unknown Carry registry mode: {mode}")
        cfg = CARRY_MODE_REGISTRY[key].copy()
        return CarryTAA(
            variant=kwargs.pop("variant", cfg["variant"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, variant="composite", mode="carry_composite", top_n_equity=3, top_n_fx=2, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        if variant not in ("composite", "equity", "bond", "fx"):
            raise ValueError(f"Unknown Carry variant: {variant}")
        self.variant = variant
        self.mode = mode
        self.top_n_equity = int(top_n_equity)
        self.top_n_fx = int(top_n_fx)
        self.investable = sorted(
            set(
                {
                    "composite": EQUITY_UNIVERSE + BOND_UNIVERSE + FX_UNIVERSE,
                    "equity": EQUITY_UNIVERSE,
                    "bond": BOND_UNIVERSE,
                    "fx": FX_UNIVERSE,
                }[variant]
            )
        )
        self._start_date = None
        self._divy = None  # lazy-loaded dividend yields

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        need = {
            "composite": EQUITY_UNIVERSE + BOND_UNIVERSE + FX_UNIVERSE,
            "equity": EQUITY_UNIVERSE,
            "bond": BOND_UNIVERSE,
            "fx": FX_UNIVERSE,
        }[self.variant]
        missing = [a for a in need if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[need].groupby(prices_daily.index.to_period("M")).tail(1)
        valid = []
        for asset in need:
            s = prices_m[asset].dropna()
            # equity leg needs 12m of dividend history on top of prices
            extra = 12 if self.variant in ("composite", "equity") else 0
            if len(s) < 13 + extra:
                raise ValueError(f"{asset}: only {len(s)} monthly obs")
            valid.append(s.index[12 + extra])
        return max(valid)

    # --------------------------------------------------------
    # LEG WEIGHTS (monthly)
    # --------------------------------------------------------
    def _equity_leg(self, prices_m, divy_m):
        """Top-3 country ETFs by trailing-12m dividend yield."""
        w = pd.Series(0.0, index=EQUITY_UNIVERSE)
        row = divy_m.loc[divy_m.index[divy_m.index <= self._cur]]
        if row.empty:
            return w
        yld = row.iloc[-1].dropna()
        yld = yld[yld.index.isin(EQUITY_UNIVERSE)]
        if yld.empty:
            return w
        picks = yld.sort_values(ascending=False).index[: self.top_n_equity]
        w[picks] = 1.0 / len(picks)
        return w

    def _bond_leg(self, prices_m, slope_m=None):
        """Highest term-spread-carry Treasury bucket (SHY fallback).

        Primary: FRED yield-curve slope (GS10-TB3MS, 1m reporting lag):
        steep -> TLT, moderate -> IEF, flat/inverted -> SHY.
        Fallback (no FRED): 12m return differential vs SHY.
        """
        w = pd.Series(0.0, index=BOND_UNIVERSE)
        idx = prices_m.index[prices_m.index <= self._cur]
        if slope_m is not None:
            s = slope_m.loc[slope_m.index <= self._cur]
            if len(s) >= 2:
                slope = float(s.iloc[-2])  # 1m reporting lag
                if not np.isnan(slope):
                    # [OUR SPEC] slope breakpoints
                    w["TLT" if slope > 1.0 else "IEF" if slope > 0.25 else "SHY"] = 1.0
                    return w
        # fallback: 12m return differential vs SHY
        if len(idx) < 13:
            return w
        px = prices_m.loc[idx]
        ret12 = px.pct_change(12).iloc[-1]
        carry = {b: ret12[b] - ret12["SHY"] for b in BOND_UNIVERSE}
        carry["SHY"] = 0.0
        best = max(carry, key=lambda b: carry[b])
        w[best] = 1.0
        return w

    def _fx_leg(self, prices_m):
        """Top-2 currency ETFs by trailing-3m return (rate-diff proxy)."""
        w = pd.Series(0.0, index=FX_UNIVERSE)
        idx = prices_m.index[prices_m.index <= self._cur]
        if len(idx) < 4:
            return w
        ret3 = prices_m.loc[idx].pct_change(3).iloc[-1]
        ret3 = ret3.dropna()
        ret3 = ret3[ret3.index.isin(FX_UNIVERSE)]
        if ret3.empty:
            return w
        picks = ret3.sort_values(ascending=False).index[: self.top_n_fx]
        w[picks] = 1.0 / len(picks)
        return w

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        need = {
            "composite": EQUITY_UNIVERSE + BOND_UNIVERSE + FX_UNIVERSE,
            "equity": EQUITY_UNIVERSE,
            "bond": BOND_UNIVERSE,
            "fx": FX_UNIVERSE,
        }[self.variant]
        prices_m = prices_daily[need].groupby(prices_daily.index.to_period("M")).tail(1)
        # month-end timestamps for alignment (already DatetimeIndex)

        divy_m = None
        if self.variant in ("composite", "equity"):
            divy = _load_div_yields(EQUITY_UNIVERSE)
            # FIX (2026-10-13): divy carries CALENDAR month-end labels while
            # prices_m uses TRADING-DAY month-ends. The old exact-label
            # reindex() silently produced NaN for every month whose calendar
            # month-end fell on a weekend (~30% of months), dropping the
            # equity-leg signal and parking in SHY. Align by calendar month
            # period instead: each trading-day month-end gets its own
            # calendar month's trailing-12m yield (knowable at that close).
            divy_m = divy.copy()
            divy_m.index = pd.to_datetime(divy_m.index).to_period("M")
            divy_m = divy_m.reindex(prices_m.index.to_period("M"))
            divy_m.index = prices_m.index

        # FRED yield-curve slope (GS10 - TB3MS) for the bond leg
        slope_m = None
        if self.variant in ("composite", "bond"):
            try:
                fred = pd.read_csv(ensure_cache("fred_cache.csv"), index_col=0, parse_dates=True)
                fred.index = pd.to_datetime(fred.index)
                gs = fred["GS10"].astype(float)
                tb = fred["TB3MS"].astype(float)
                sl = month_end(gs - tb, "last")
                sl.index = sl.index.to_period("M").to_timestamp("M")
                slope_m = sl.reindex(prices_m.index).ffill()
            except Exception:
                slope_m = None

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            self._cur = date
            row = pd.Series(0.0, index=self.investable)
            if self.variant == "composite":
                legs = [
                    (1 / 3, self._equity_leg(prices_m, divy_m)),
                    (1 / 3, self._bond_leg(prices_m, slope_m)),
                    (1 / 3, self._fx_leg(prices_m)),
                ]
                # renormalize over legs that have signal yet
                active = [(lw, leg) for lw, leg in legs if leg.sum() > 1e-12]
                if active:
                    tot = sum(lw for lw, _ in active)
                    for lw, leg in active:
                        for t, wt in leg.items():
                            if wt and t in row.index:
                                row[t] += (lw / tot) * wt
            elif self.variant == "equity":
                leg = self._equity_leg(prices_m, divy_m)
                for t, wt in leg.items():
                    row[t] = wt
            elif self.variant == "bond":
                leg = self._bond_leg(prices_m, slope_m)
                for t, wt in leg.items():
                    row[t] = wt
            else:  # fx
                leg = self._fx_leg(prices_m)
                for t, wt in leg.items():
                    row[t] = wt
            # park pre-signal months in a safe ticker (stripped by run() anyway)
            if row.sum() < 1e-12:
                row["SHY" if "SHY" in row.index else self.investable[0]] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Carry weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"Daily Carry weights do not sum to 1.0. First bad date: {daily_sums.loc[active].index[bad][0]}"
                )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in CARRY_MODE_REGISTRY:
        algo = CarryTAA.from_registry(mode)
        need = {
            "carry_composite": EQUITY_UNIVERSE + BOND_UNIVERSE + FX_UNIVERSE,
            "carry_equity": EQUITY_UNIVERSE,
            "carry_bond": BOND_UNIVERSE,
            "carry_fx": FX_UNIVERSE,
        }[mode]
        print(f"\n>>> Running: {mode}")
        prices = yf.download(need, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
