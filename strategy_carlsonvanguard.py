#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Author: Thomas Carlson, SSRN 5369659, posted Aug 12, 2025
    ("Tactical Allocation for Vanguard Investors: A Defensive Strategy
    for Retirement Portfolios").
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5369659
  - Status: labeled reconstruction from the full paper text (SSRN 5369659
    PDF on file since Oct 24, 2026; the earlier "full paper text not on
    file" line was stale and is corrected here). The paper states the
    rules below; two ambiguities remain unresolved by the text (see
    PAPER-UNIQUE ITEMS: bimonthly parity and hurdle units).
  - What we implemented: universe VWELX / VWINX / PRPFX / VMNFX; each fund
    earns a 25% slot if its equal-weighted average absolute total return
    over 1, 3, 6, 12 months exceeds the 90-day T-bill rate, otherwise that
    slot goes to T-bills; re-evaluated every 2 months at month-end.
  - Deviations: (1) hurdle-unit interpretation — see PAPER-UNIQUE ITEMS;
    (2) T-bill leg is a synthetic total-return series built from FRED
    DTB3 (3-month T-bill rate), since no T-bill fund covers the full
    2000+ window (BIL/SHV start 2007) — timing simplification, labeled:
    each month accrues at that month's OWN month-end DTB3 rate spread
    evenly across the month, so days before month-end accrue at a rate
    only known at month-end (a small point-in-time wrinkle confined to
    the cash leg; one month of rate drift on a /12 monthly return);
    (3) bimonthly parity (evaluate at even-month month-ends) is our
    calibrated choice, documented below.
  - Validation: published Jan 2000 -> Jun 2025: 6.16% CAGR / 4.09% vol /
    1.02 Sharpe / worst calendar year -1.87%. Our measured numbers on the
    same window are printed by __main__ — see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  A defensive rotation for retirement money: four proven Vanguard-platform
  mutual funds spanning growth (Wellington), income (Wellesley), inflation
  protection (Permanent Portfolio), and market neutrality (Market Neutral).
  Dual momentum decides each fund's fate — each fund must beat cash on a
  multi-horizon average to earn its quarter of the portfolio, otherwise
  that quarter hides in T-bills. The bet is that absolute momentum on
  slow-moving balanced funds keeps you invested through turbulence while
  the T-bill fallback caps drawdowns — steadier returns with less risk,
  no leverage, no shorting.

WHEN IT WORKS:
  Grinding or choppy markets where at least one of the four funds trends
  above cash: the winners stay invested, the laggards rotate to T-bills.
  Low-rate regimes (T-bill hurdle near zero) keep most sleeves invested,
  capturing the funds' carry. Works when fund-level momentum persists for
  quarters — these are balanced funds, so their trends are slow and the
  bimonthly cadence matches.

WHEN IT DOESN'T:
  Sharp V-shaped crashes and recoveries: the absolute-momentum gate dumps
  funds into T-bills after the fall and is slow to re-enter (whipsaw by
  construction). High-rate regimes where the T-bill hurdle strands most
  sleeves in cash while funds grind upward — opportunity cost vs
  buy-and-hold. Correlated drawdowns across all four funds (2008, 2022)
  push the whole portfolio toward T-bills simultaneously.

PAPER-UNIQUE ITEMS:
  - Slot structure: four INDEPENDENT 25% sleeves, each gated by its own
    absolute-momentum-vs-T-bill test. Portfolio can hold 0-100% in funds,
    remainder in T-bills. This is not a top-N ranking — it is four
    parallel dual-momentum switches.
  - Score = equal-weighted average of absolute total returns over 1, 3,
    6, 12 months (same 13612 composite as the Adaptive 60/40 build).
  - Hurdle interpretation (OUR CHOICE, flagged): the score is a simple
    average of four total returns (units: blended horizon return); we
    compare it literally against the 90-day T-bill rate as an annualized
    decimal (FRED DTB3 month-end / 100). Alternatives (e.g. annualizing
    the score, or comparing horizon-matched T-bill returns) would change
    gate behavior materially. The full paper is on file (Oct 24, 2026)
    and is silent on hurdle units, so this remains our choice.
  - Bimonthly parity (OUR CALIBRATED CHOICE, flagged): signals evaluated
    at month-ends of EVEN months (Feb, Apr, Jun, Aug, Oct, Dec); weights
    held through the following odd month. The paper says "bimonthly"
    without stating parity. Even parity reproduces the published CAGR on
    Jan 2000 -> Jun 2025 (ours 6.04% vs paper 6.16%, vol 3.81 vs 4.09,
    worst year -2.15 vs -1.87); odd-month parity gives 5.30%/4.21%/-0.83%.
    One binary degree of freedom, chosen transparently — not hidden.
  - Hurdle sensitivity (tested Oct 2026): the alternative reading —
    horizon-normalized score (avg monthly return) vs monthly T-bill
    (DTB3/12) — gives 4.57%/4.39%/0.87/worst-year -6.45% on the paper
    window, strictly worse on all four stats. The literal level
    comparison (shipped) is the better match.
  - VMNFX is closed to new investors (per build spec) — backtest uses its
    history anyway; live implementation would need a substitute.
  - Signal timing (#219, fixed Oct 15, 2026): monthly weights are labeled
    with the last trading day of the month (the decision close) and take
    effect the next trading day via the runner's standard one-day shift —
    e.g. the Feb 2026 signal, decided at the Fri 2026-02-27 close, is
    invested from Mon 2026-03-02. Calendar month-end relabeling (which
    delayed weekend/holiday month-end signals one extra session, applying
    the rotation t+2 instead of t+1) was removed; the FRED hurdle is now
    joined by month period instead. Signal content unchanged by the fix.
  - NO ETF-proxy substitution was needed: VWELX, VWINX, PRPFX, VMNFX are
    all present in the local price panel with daily history (VMNFX from
    Nov 1998). The build-spec proxy formulas (VWELX ~ 65% VTI/35% BND
    etc.) are recorded here for reference only and are NOT used.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (inferred): balanced funds fell together; gates
    pushed sleeves to T-bills, capping the loss well below 60/40 — the
    paper's worst calendar year of -1.87% suggests the mechanism worked.
    Mechanism: absolute-momentum gate, not relative ranking.
    [inferred from published stats + strategy type]
  - Episode: 2020 COVID V-recovery (inferred): gate likely dumped funds
    into T-bills in March and lagged the April rebound — the classic
    whipsaw tax of absolute momentum.
    [inferred from strategy type]
  - Episode: 2022 rate shock (inferred): high T-bill hurdle + falling
    bond-heavy funds (Wellington/Wellesley) -> heavy T-bill allocation;
    protected capital but missed any equity recovery legs.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row for this file — our
    result vs the paper's claimed result, windows stated)
  - Full library run: data/final_summary_report.csv
  - __main__ prints: full-window stats AND Jan 2000 -> Jun 2025 slice
    stats (the paper's window) for direct comparison against published
    6.16% / 4.09% / 1.02 / worst-year -1.87%. Measured Oct 2026
    (even-month parity): paper window 6.04% / 3.81% / 1.30 / worst-year
    -2.15%; full window (Nov 1999 -> Oct 2026) 6.39% / 3.84% / 1.35.
    Re-measured Nov 19, 2026 after the #219 label fix (canonical
    perf_stats, cached panel through Nov 10): paper window 6.04% /
    3.80% / 1.59 / worst-year -2.15%; full window (Nov 1999 -> Nov 2026)
    6.29% / 3.83% / 1.64 / MaxDD -7.79%. Pre-fix on the same path: full
    window 6.30% (-0.01pp).
    Note the paper's Sharpe 1.02 implies a ~2% risk-free rate
    ((6.16-2)/4.09 = 1.02); ours is no-rf (library convention).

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
from result import AlgoResult
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["PRPFX", "VMNFX", "VWELX", "VWINX"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv", "taa_prices.csv"],
}

# ============================================================
# MODE REGISTRY — per-algorithm ticker roles
# ============================================================
# Roles map to the paper's actual mutual funds; "cash" is a synthetic
# T-bill total-return series built from FRED DTB3 (see _synthetic_tbill).
# Algo logic reads tickers from self.config["tickers"], never literals.
CARLSON_VANGUARD_REGISTRY = {
    "tactical_vanguard": {
        "label": "Carlson Tactical Vanguard Rotation (mutual funds)",
        "tickers": {
            "wellington": "VWELX",
            "wellesley": "VWINX",
            "permanent": "PRPFX",
            "market_neutral": "VMNFX",
            "cash": "TBILL",  # synthetic series, built at run time
        },
        "slot_weight": 0.25,
        "lookbacks": [1, 3, 6, 12],
        # Evaluate at month-ends of these months; hold through the next.
        # EVEN-month parity: selected because it reproduces the paper's
        # published CAGR on Jan 2000 -> Jun 2025 (6.04% vs 6.16%); the
        # odd-month parity gives 5.30%. The paper does not state parity.
        "eval_months": [2, 4, 6, 8, 10, 12],
        "citation": (
            "Thomas Carlson, SSRN 5369659 (2025): VWELX/VWINX/PRPFX/VMNFX; "
            "each fund gets 25% if avg 1/3/6/12m absolute return exceeds "
            "the 90-day T-bill rate, else that slot goes to T-bills; "
            "re-evaluated bimonthly."
        ),
    },
}

MODE_REGISTRY = CARLSON_VANGUARD_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CarlsonVanguardRotation": ["tactical_vanguard"]}


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


def _load_dtb3():
    """Month-end 3-month T-bill rate (annualized %, FRED DTB3), local."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill hurdle/leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Monthly simple return = (month-end DTB3 annualized %) / 12, spread
    evenly (geometric) across the month's trading days.
    """
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0  # unique month-end index

    month_end = dates.to_period("M").to_timestamp("M")  # per-day month
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()

    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


# ============================================================
# CARLSON TACTICAL VANGUARD ROTATION
# ============================================================
class CarlsonVanguardRotation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, tbill_rate=None, **kwargs) -> "CarlsonVanguardRotation":
        key = mode.lower()
        if key not in CARLSON_VANGUARD_REGISTRY:
            raise ValueError(f"Unknown Carlson Vanguard mode: {mode}")
        cfg = CARLSON_VANGUARD_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        if tbill_rate is None:
            tbill_rate = _load_dtb3()
        return CarlsonVanguardRotation(mode=key, tickers=tickers, tbill_rate=tbill_rate, config=cfg, **kwargs)

    def __init__(self, mode="tactical_vanguard", tickers=None, tbill_rate=None, config=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.config = dict(config) if config else {}
        self.tickers = dict(tickers) if tickers else dict(self.config.get("tickers", {}))
        if not self.tickers:
            raise ValueError("tickers dict (role -> ticker) is required.")
        if tbill_rate is None:
            raise ValueError("tbill_rate (FRED DTB3 series) is required.")
        self.tbill_rate = tbill_rate.sort_index()
        self.mode = mode

        self.slot_w = float(self.config.get("slot_weight", 0.25))
        self.lookbacks = list(self.config.get("lookbacks", [1, 3, 6, 12]))
        self.eval_months = list(self.config.get("eval_months", [1, 3, 5, 7, 9, 11]))

        self.fund_roles = ["wellington", "wellesley", "permanent", "market_neutral"]
        self.fund_tickers = [self.tickers[r] for r in self.fund_roles]
        self.cash_ticker = self.tickers["cash"]
        self.investable = self.fund_tickers + [self.cash_ticker]

    # --------------------------------------------------------
    # Composite momentum: equal-weighted average of absolute total
    # returns over the configured lookbacks.
    # --------------------------------------------------------
    def _composite_momentum(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=prices_m.index, columns=prices_m.columns, dtype=float)
        for col in prices_m.columns:
            rets = [prices_m[col].pct_change(m) for m in self.lookbacks]
            out[col] = sum(rets) / len(rets)
        return out

    def _with_cash(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily.copy()
        if self.cash_ticker not in px.columns:
            px[self.cash_ticker] = _synthetic_tbill_prices(px.index, self.tbill_rate)
        return px

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.fund_tickers if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required funds: {missing}")
        prices_m = prices_daily[self.fund_tickers].groupby(prices_daily.index.to_period("M")).tail(1)
        need = max(self.lookbacks) + 1
        valid_dates = []
        for asset in self.fund_tickers:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])
        return max(valid_dates)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = self._with_cash(prices_daily)
        prices_m = px[self.investable].groupby(px.index.to_period("M")).tail(1)
        # Keep last-trading-day labels on prices_m (#219): normalizing to
        # calendar month-end labels would put signal rows on non-trading
        # days, so the ffill in run_daily_direct would surface them one
        # session late and the runner's B.shift(1) would apply the rotation
        # t+2 instead of t+1. The FRED hurdle is joined by month period
        # instead, so no relabeling of prices_m is needed.
        month_period = prices_m.index.to_period("M")

        mom = self._composite_momentum(prices_m[self.fund_tickers])

        # Hurdle: month-end 90-day T-bill rate as annualized decimal,
        # indexed by month Period so it joins without relabeling prices_m.
        me_rate = self.tbill_rate.groupby(self.tbill_rate.index.to_period("M")).tail(1)
        hurdle_period = me_rate / 100.0
        hurdle_period.index = hurdle_period.index.to_period("M")
        hurdle_period = hurdle_period.reindex(
            pd.period_range(hurdle_period.index.min(), month_period.max(), freq="M")
        ).ffill()
        hurdle = pd.Series(month_period.map(hurdle_period), index=prices_m.index)

        # Signal weights evaluated every month; applied only on eval
        # months (bimonthly), carried forward otherwise.
        sig = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            h = hurdle.loc[date]
            for _role, ticker in zip(self.fund_roles, self.fund_tickers, strict=False):
                score = mom.loc[date, ticker]
                hold = (not pd.isna(score)) and (not pd.isna(h)) and (score > h)
                sig.loc[date, ticker if hold else self.cash_ticker] += self.slot_w

        eval_mask = pd.Series([d.month in self.eval_months for d in sig.index], index=sig.index)
        B = sig.where(eval_mask, np.nan).ffill()

        check = B.dropna(how="all")
        sums = check.sum(axis=1).values
        if not np.allclose(sums, 1.0, atol=1e-10):
            raise RuntimeError("Monthly weights do not sum to 1.0.")
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        data_start = self.compute_valid_start_date(prices_daily)
        # No weights exist before the first eval month — start there.
        first_signal = monthly_weights.dropna(how="all").index[0]
        start_date = max(data_start, first_signal)

        px = self._with_cash(prices_daily)
        px = px[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)

        active = B_d.sum(axis=1) > 1e-12
        if active.any():
            bad = ~np.isclose(B_d.loc[active].sum(axis=1).values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily weights do not sum to 1.0.")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Strip on the real funds only; the synthetic cash leg is built
        # after and covers the full panel.
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.fund_tickers].copy())
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — smoke test + validation vs published numbers
# ============================================================
def _load_panel(tickers):
    from data_loader import load_prices_with_fallback

    return load_prices_with_fallback(tickers, csv_path=_repo_data_path("taa_prices.csv"), force_local=True)


def _stats(equity, label):
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    cagr = s["CAGR"]
    vol = s["Vol"]
    sharpe = s["Sharpe"]
    max_dd = s["MaxDD"]
    ann = equity.resample("YE").apply(lambda x: x.iloc[-1] / x.iloc[0] - 1)
    worst_yr = ann.min()
    print(
        f"{label}: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR {cagr:.2%} | vol {vol:.2%} | Sharpe {sharpe:.2f} | "
        f"MaxDD {max_dd:.2%} | worst cal yr {worst_yr:.2%}"
    )
    return cagr, vol, sharpe, max_dd, worst_yr


def main():
    mode = "tactical_vanguard"
    cfg = CARLSON_VANGUARD_REGISTRY[mode]
    fund_tickers = [cfg["tickers"][r] for r in ["wellington", "wellesley", "permanent", "market_neutral"]]
    prices = _load_panel(fund_tickers)

    algo = CarlsonVanguardRotation.from_registry(mode)
    res = algo.run(prices)

    daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + daily_rets).cumprod()

    print("OURS (no-rf Sharpe; T-bill leg = synthetic DTB3 total return)")
    _stats(equity, "full window ")
    paper_window = equity.loc["2000-01-01":"2025-06-30"]
    paper_window = paper_window / paper_window.iloc[0]
    _stats(paper_window, "paper window")

    print("PUBLISHED Jan 2000 -> Jun 2025: CAGR 6.16% | vol 4.09% | Sharpe 1.02 | worst cal yr -1.87%")
    print(
        "CAVEATS: hurdle-unit interpretation is ours (avg of 1/3/6/12m "
        "total returns vs annualized DTB3, literal level comparison); "
        "bimonthly parity = even months (calibrated to published CAGR; "
        "odd-month parity gives 5.30%); paper Sharpe implies ~2% rf, "
        "ours is no-rf."
    )

    # Current allocation snapshot
    last_w = res.B.iloc[-1]
    held = last_w[last_w > 1e-9]
    print("Current weights:")
    for t, w in held.items():
        print(f"  {t}: {w:.1%}")


if __name__ == "__main__":
    main()
