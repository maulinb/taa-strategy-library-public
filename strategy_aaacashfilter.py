#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: PortfoliosLab, "Adaptive Asset Allocation with Cash Filter"
    (standing tool page, NOT a dated publication — no paper, no
    author, no publication year to cite; page last updated Oct 30,
    2026, read in full 2026-10-30).
  - URL: https://portfolioslab.com/portfolio/adaptive-asset-allocation-cash-filter
  - Status: LABELED RECONSTRUCTION of a fully specified practitioner
    rule as stated on the page. The ranking, selection, cash-filter
    and rebalancing rules are stated exactly on the page; the
    min-volatility implementation details it leaves open are
    inferences, labeled D1-D3 below — they are not PortfoliosLab's
    words.
  - What was implemented: At every month-end, rank 9 ETFs (SPY, QQQ,
    IWM, IYR, EFA, EEM, GLD, DBC, TLT) by 6-month total return
    (126 trading days, as in the library AAA); hold the top 5;
    drop any top-5 pick whose 6-month return is not positive and
    move its share to cash; weight the picks to minimize volatility
    over the trailing 3 months (63 trading days of daily returns).
    Monthly rebalancing; positions applied to the next month
    (Convention A, no lookahead).
  - Published numbers (page, as of Oct 30, 2026; dividend-adjusted
    daily data since Feb 3, 2006): all-time CAGR 10.47%; 10-year
    CAGR 12.58%; YTD 17.14%; maximum drawdown -17.55% on Mar 18,
    2020 (COVID crash; recovery 91 trading sessions). Worst month
    May 2010 (-7.7%); best month Nov 2020 (+9.9%).
  - Validation (ours vs published, smoke run 2026-10-30, Yahoo
    adjusted daily closes via yfinance, Convention A execution,
    library compute_stats Sharpe = CAGR/vol): primary mode
    12.52% CAGR / 1.15 Sharpe / -19.68% MaxDD / 10.87% vol on
    Dec 3, 2007 -> Oct 30, 2026, vs published 10.47% CAGR /
    -17.55% MaxDD on Feb 2006 -> Oct 2026. Point-matching is NOT
    expected and NOT achieved: our window excludes Feb 2006 -
    Nov 2007 (BIL history, see D3), our cash leg is BIL not
    ^CASHX, and D1/D2 are inferences. The comparison is
    approximate in both directions: CAGR 2.05pp ABOVE published
    on a shorter, later window (which excludes the weak early
    history and includes the strong 2025-26 run), MaxDD 2.13pp
    DEEPER — but a different episode: ours peaks Dec 30, 2008
    and troughs Jul 8, 2009 (-19.68%, after a +13.73% 2008
    calendar year that set the new high), while the page's worst
    is Mar 2020 (-17.55%); our Mar 2020 trough drawdown is only
    -12.33% (Mar 2020 month return -1.58%, cash weight 0% at both
    Feb and Mar 2020 month-ends — the 6-month returns of the top
    picks were still positive, so the filter never fired into the
    crash; min-volatility composition, not the filter, softened
    March). Calendar check: our 2022 -7.87% vs published -9.31%
    (same direction, close). Cash filter fired in 63 of 227
    month-ends (max cash weight 100% at Aug 2015 month-end; 30%
    Oct 2008, 21% Dec 2018). Sensitivity mode (survivors-only):
    11.90% / 0.95 / -28.58% — materially worse drawdown, which
    supports the D1 transfer reading over survivors-only
    weighting. Zero optimizer fallbacks in either mode; monthly
    weights sum to 1.0 to machine precision.
  - Deviations / inferences (all labeled):
    (D1) MIN-VOL-THEN-TRANSFER. The page states the order as
    rank -> select top 5 -> drop non-positive picks to cash ->
    weight remaining picks to minimize volatility, but does not say
    whether min-volatility weights are computed before or after
    dropping. The primary mode ("transfer") computes min-volatility
    weights over the top 5 and then moves each dropped pick's
    weight to cash — the literal reading of "its share goes to
    cash", and the only reading under which the portfolio actually
    "moves toward cash when most asset classes fall together"
    (under survivors-only weighting, cash would be zero unless
    all five picks were negative). A "survivors" mode computing
    min-volatility over survivors only is included as a labeled
    sensitivity, not as the published rule.
    (D2) MIN-VOLATILITY DEFINITION. "Weighted to minimize
    volatility over the trailing 3 months" is implemented as
    long-only, fully-invested minimum-variance on the 63-trading-
    day covariance of daily returns of the picks. The page does
    not state a covariance estimator, a return frequency, or a
    shrinkage/regularization choice; this differs deliberately
    from the library AAA's 126-day correlation x 20-day volatility
    construction (see PAPER-UNIQUE ITEMS).
    (D3) CASH PROXY. The page's cash leg is ^CASHX, a money-market
    index, not a tradable ETF and not downloadable as an ETF price
    series. This build uses BIL (SPDR Bloomberg 1-3 Month T-Bill
    ETF) as the cash proxy, the library's standard cash leg. BIL
    starts May 2007, which is why the evaluation window starts
    ~Nov 2007 rather than Feb 2006. Using BIL slightly understates
    money-market yield (expense ratio, T-bill-only) and, before
    May 2007, no cash leg exists at all — hence the later start,
    not a zero-filled cash series.
    (D4) 6-MONTH RETURN = 126 trading days. The page says
    "6-month total return" without a day count; 126 days matches
    the library AAA convention and the PortfolioDB AAA spec.
    A calendar-6-month reading would shift month-end signals by
    a few days and change no conclusion.
  - Non-duplication (verified 2026-10-30): the library already
    holds the no-cash-filter AAA as strategy_adaptiveaa.py, and
    this file is its cash-filter VARIANT, not a new base family.
    Differences from strategy_adaptiveaa.py, confirmed by reading
    it: (a) universe — 9 ETFs here (SPY, QQQ, IWM, IYR, EFA, EEM,
    GLD, DBC, TLT) vs 10 there (SPY, VGK, EWJ, EEM, VNQ, RWX, IEF,
    TLT, DBC, GLD) — this variant drops European/Japanese equity
    and both REIT sleeves plus IEF, and adds Nasdaq-100, US small
    caps, US real estate and developed markets; (b) cash filter —
    present here, explicitly absent there ("No cash filter — the
    top five are always held"); (c) weighting — min-variance on a
    trailing-63-day daily-return covariance here vs min-variance
    on 126-day correlations combined with 20-day volatilities
    there. No sandbox file matching *aaacashfilter* or
    *cash-filter* AAA existed before this file (grep of
    research/sandbox, 2026-10-30; the only near match,
    sandbox_strategy_adaptivehedge.py, is a different strategy).

ADAPTIVE ASSET ALLOCATION WITH CASH FILTER — PortfoliosLab variant
-------------------------------------------------------------------
A version of Adaptive Asset Allocation that moves to cash when
momentum turns negative. It uses the same 9 global asset-class
ETFs: US large caps (SPY), Nasdaq-100 (QQQ), US small caps (IWM),
US real estate (IYR), developed markets (EFA), emerging markets
(EEM), gold (GLD), commodities (DBC) and long-term Treasuries
(TLT). Every month-end each ETF is ranked by its 6-month total
return, the top 5 are kept, a pick whose 6-month return is not
positive is dropped with its share going to cash (^CASHX on the
page; BIL here, see D3), and the remaining picks are weighted to
minimize volatility over the trailing 3 months.

ALGORITHM INTUITION:
  Cross-sectional momentum picks the current leaders, and the
  absolute-momentum cash filter adds the one thing ranking alone
  cannot do: refuse to hold a leader that is itself falling. In a
  dispersed market the filter is dormant (all five picks positive)
  and the strategy is just AAA; in a correlated selloff it converts
  the portfolio, sleeve by sleeve, into cash instead of rotating
  among losers. Minimum-volatility weighting then sizes the
  survivors by how they actually co-move over the last quarter,
  rather than equal-weighting into the most volatile winner.

WHEN IT WORKS:
  Dispersed leadership regimes (commodities 2021-22, equities
  2019, gold 2025) where the top 5 are genuinely positive and the
  filter stays out of the way; and slow joint declines where the
  filter has time to step sleeves into cash month by month before
  the worst of the fall (the page's 2022 calendar year, -9.31%
  vs -18.18% for SPY alone, is the template — painful, but roughly
  half the equity loss).

WHEN IT DOESN'T:
  Fast crashes: the monthly cadence is fully invested into the
  crash and only steps out at the next month-end, so Mar 2020
  still produced the strategy's worst drawdown (-17.55% on the
  page) even with the filter. V-recoveries: sleeves dropped to
  cash at a month-end trough miss the first month of the rebound
  (the filter's whipsaw tax). Joint stock-bond drawdowns where
  the only positive sleeves are gold/commodities: the filter
  concentrates the portfolio into whatever is still rising,
  which is a concentrated bet, not diversification.

PAPER-UNIQUE ITEMS:
  - Standing tool page, not a paper: no lookback, threshold or
    universe choice here comes from an academic source; the
    spec is the page's rule text, quoted in SOURCE above.
  - 9-ETF universe with NO bond sleeve except TLT and NO separate
    European/Japanese/REIT sleeves — unlike the library AAA's
    10-asset universe. The defensive asset is cash itself, not
    a bond rotation.
  - Cash filter hurdle is exactly zero on the 6-month return
    ("not positive is dropped") — no T-bill hurdle, no moving-
    average hurdle, no partial scaling: a pick is either held at
    its min-volatility weight or fully in cash.
  - Min-volatility window is 3 months (63 trading days), shorter
    than the 6-month ranking window — weights adapt faster than
    selection does.
  - Documented deviations from source: D1 (min-vol-then-transfer
    ordering), D2 (63-day daily-return covariance), D3 (BIL for
    ^CASHX), D4 (126 trading days for 6 months). Replication
    status: labeled reconstruction of a practitioner rule.

DRAWDOWN ANATOMY (page figures, observed on PortfoliosLab's window
since Feb 2006; our-window worst episode differs — see the SOURCE
validation paragraph: Dec 2008 -> Jul 2009, -19.68%):
  1. Mar 2020 — -17.55%, peak Feb 2020 to trough Mar 18, 2020,
     recovery 91 trading sessions (underwater Feb-Jul 2020).
     Cause: COVID crash — correlated selloff across equities,
     REITs and commodities in days, not months.
     Mechanism: monthly cadence cannot step out intra-month;
     the filter only reallocated at the March month-end, after
     the trough. Minimum-volatility weighting softened the fall
     vs equities but could not prevent it.
     Lesson: this filter protects against grinding joint
     declines, not flash crashes — expect the worst drawdown to
     still be a crash month.
  2. Jul 2009 — -13.87% (underwater Nov 2007 - Sep 2009, financial
     crisis). Cause: the long GFC drawdown predates most of the
     filter's protection — early history ranks fewer funds until
     younger ETFs have enough data (page note).
     Mechanism: sustained multi-asset decline with repeated
     negative-momentum months; the filter did move toward cash
     but the survivors kept falling.
     Lesson: in a 18-month crisis the filter reduces, not
     eliminates, drawdown; underwater duration (~22 months) is
     the cost to quote alongside depth.
  3. Dec 2018 — -11.86% (underwater Jan 2018 - Aug 2019, rate-hike
     selloff). Cause: equities and REITs fell together into
     year-end 2018 while TLT had not yet rallied enough to offset.
     Mechanism: several top-5 picks went negative together, so
     cash weight rose, but the remaining equity sleeves still
     carried the portfolio down into December.
     Lesson: when the filter fires on several sleeves at once,
     the portfolio becomes concentrated in the one or two
     survivors — check the cash weight AND the survivor count,
     not just the headline allocation.

WHERE TO FIND RESULTS:
  - This file's main() output (run: python3
    strategy_aaacashfilter.py).
  - Promoted to the repo root 2026-10-31 from
    research/sandbox/sandbox_strategy_aaacashfilter.py (sandbox
    copy retained as a record; paper-map row and PROMOTED.md entry
    pending coordinator staging — do not add them from this file
    alone).
  - Full-library run context: the Oct 31, 2026 post-split
    full-library run (data_as_of 2026-10-30,
    data/final_summary_report.csv, RUN COMPLETENESS 1683 ran /
    0 omitted / 25 quarantined) predates this promotion, so this
    strategy's mode rows first appear in the NEXT full-library run
    after promotion; until then the validated numbers are the
    standalone figures in the SOURCE validation paragraph above.
  - Literature: no paper PDF exists for this standing tool page
    (PortfoliosLab web source, not an academic paper); no
    docs/literature/ folder or PDF was found for it as of
    2026-10-31 — none fabricated here.
  - _ext MODES (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): aaacashfilter_ext /
    aaacashfilter_survivors_ext hold the synthetic DTB3 T-bill series
    (TBILL) as the cash leg instead of the BIL fund; ranking,
    min-variance and cash-filter rules unchanged. BIL is HELD (the
    cash-filter destination). Cash-leg construction:
    _synthetic_tbill_prices (this file; ivy / kalmantrend
    construction — monthly DTB3/12 accrued at the prior month-end
    rate, spread geometrically over the month's trading days). Seam:
    none — TBILL is a series, not a splice. KNOWN DISCREPANCY vs
    the build list: the _ext modes start ~2006-08, not 2005-05-31 —
    the build-list date assumed a DBC->PCRIX commodity swap that is
    NOT part of batch D1 (cash-only scope); DBC stays DBC and binds
    via compute_valid_start_date (first valid 2006-02-06 + 131
    trading days). D3 in the docstring is superseded for the _ext
    modes only: cash is DTB3 TBILL, not BIL. Measured overlap cost
    and full-window figures: see the batch-D1 report
    (lowdd_ext_batch_D1_2026-11-25.md) and docs/specs/
    strategy_aaacashfilter.md. No stress throttle on either mode.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs; mark
  "needs review" over wrong. In particular: if PortfoliosLab's page
  ever states its min-volatility estimator or its cash-filter
  ordering explicitly, D1/D2 must be replaced with the stated rule
  (not patched around); if the cash proxy ever changes from BIL,
  D3 and the evaluation window must be rewritten; and any new
  validation run must update the SOURCE validation paragraph with
  its window, data source and measured-vs-published numbers.
"""

import os
import sys
from functools import lru_cache

import numpy as np
import pandas as pd

# Repo-root anchoring (promoted 2026-10-31): this file lives at the repo
# root, so the repo root is simply this file's own directory. (The
# sandbox copy needed three dirname() calls to climb out of
# research/sandbox/; that anchor would resolve above the repo here.)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.optimize import _min_variance_weights

DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "EEM", "EFA", "GLD", "IWM", "IYR", "QQQ", "SPY", "TLT"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

# ============================================================
# AAA CASH-FILTER MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "aaacashfilter": {
        "label": "AAA with cash filter (PortfoliosLab; min-vol then transfer to cash)",
        "tickers": {
            "SPY": "SPY",
            "QQQ": "QQQ",
            "IWM": "IWM",
            "IYR": "IYR",
            "EFA": "EFA",
            "EEM": "EEM",
            "GLD": "GLD",
            "DBC": "DBC",
            "TLT": "TLT",
        },
        "cash": "BIL",
        "top_n": 5,
        "mom_days": 126,
        "vol_days": 63,
        "cash_mode": "transfer",
    },
    "aaacashfilter_survivors": {
        "label": "AAA cash filter, sensitivity: min-vol over survivors only",
        "tickers": {
            "SPY": "SPY",
            "QQQ": "QQQ",
            "IWM": "IWM",
            "IYR": "IYR",
            "EFA": "EFA",
            "EEM": "EEM",
            "GLD": "GLD",
            "DBC": "DBC",
            "TLT": "TLT",
        },
        "cash": "BIL",
        "top_n": 5,
        "mom_days": 126,
        "vol_days": 63,
        "cash_mode": "survivors",
    },
    # _ext modes (low-drawdown extension, Nov 25 2026): cash leg TBILL
    # (synthetic DTB3 T-bill series; see _synthetic_tbill_prices below)
    # instead of the BIL fund. Ranking, min-variance and cash-filter
    # rules unchanged. DBC stays DBC (no DBC->PCRIX swap in batch D1),
    # so DBC (first valid 2006-02-06) binds the _ext start via
    # compute_valid_start_date — NOT the build list's 2005-05-31.
    "aaacashfilter_ext": {
        "label": "AAA with cash filter, DTB3 cash (PortfoliosLab; min-vol then transfer to cash)",
        "tickers": {
            "SPY": "SPY",
            "QQQ": "QQQ",
            "IWM": "IWM",
            "IYR": "IYR",
            "EFA": "EFA",
            "EEM": "EEM",
            "GLD": "GLD",
            "DBC": "DBC",
            "TLT": "TLT",
        },
        "cash": "TBILL",
        "top_n": 5,
        "mom_days": 126,
        "vol_days": 63,
        "cash_mode": "transfer",
    },
    "aaacashfilter_survivors_ext": {
        "label": "AAA cash filter, DTB3 cash, sensitivity: min-vol over survivors only",
        "tickers": {
            "SPY": "SPY",
            "QQQ": "QQQ",
            "IWM": "IWM",
            "IYR": "IYR",
            "EFA": "EFA",
            "EEM": "EEM",
            "GLD": "GLD",
            "DBC": "DBC",
            "TLT": "TLT",
        },
        "cash": "TBILL",
        "top_n": 5,
        "mom_days": 126,
        "vol_days": 63,
        "cash_mode": "survivors",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "AAACashFilter": ["aaacashfilter", "aaacashfilter_survivors", "aaacashfilter_ext", "aaacashfilter_survivors_ext"]
}

FUNDS = ["SPY", "QQQ", "IWM", "IYR", "EFA", "EEM", "GLD", "DBC", "TLT"]
CASH_TICKER = "BIL"


# ============================================================
# SYNTHETIC T-BILL CASH LEG (low-drawdown _ext, Nov 25, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized %)
# / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1 — the rate
# actually known when month m begins. Validated Nov 2026 (ivy):
# 1.52% CAGR vs BIL's 1.39% over 2007-05-30 -> 2026-11-10 (gap ~
# BIL's expense ratio; the synthetic series carries no fund fee).
# The _ext modes hold TBILL, never VFISX (VFISX is 1-3y duration,
# not cash — audit §3.1 rule 4 / §4).


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series (see above)."""
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


# ============================================================
# ADAPTIVE ASSET ALLOCATION WITH CASH FILTER
# ============================================================
class AAACashFilter(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AAACashFilter":
        key = mode.lower()

        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown AAACashFilter registry mode: {mode}")

        cfg = MODE_REGISTRY[key].copy()
        tickers = cfg["tickers"]

        return AAACashFilter(
            funds=kwargs.pop("funds", sorted(tickers.values())),
            cash=kwargs.pop("cash", cfg["cash"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            mom_days=kwargs.pop("mom_days", cfg["mom_days"]),
            vol_days=kwargs.pop("vol_days", cfg["vol_days"]),
            cash_mode=kwargs.pop("cash_mode", cfg["cash_mode"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        cash=CASH_TICKER,
        top_n=5,
        mom_days=126,
        vol_days=63,
        cash_mode="transfer",
        mode="aaacashfilter",
        **kwargs,
    ):
        super().__init__(min_history_months=8, **kwargs)

        self.funds = list(funds)
        self.cash = cash
        self.top_n = int(top_n)
        self.mom_days = int(mom_days)
        self.vol_days = int(vol_days)
        self.cash_mode = cash_mode
        self.mode = mode

        self.investable = sorted(set(self.funds) | {self.cash})
        self._start_date = None
        self.fallback_months = []
        self.cash_months = []

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = max(self.mom_days, self.vol_days) + 5
        valid_dates = []
        for asset in self.investable:
            s = prices_daily[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} daily observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds]
        non_empty = px.dropna(how="all")
        month_ends = non_empty.groupby(non_empty.index.to_period("M")).tail(1).index

        rets_d = px.pct_change(fill_method=None)

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        self.fallback_months = []
        self.cash_months = []

        for date in month_ends:
            hist = px.loc[:date]
            if len(hist) < self.mom_days + 1:
                continue

            # 126-day (6-month) momentum ranking.
            mom = hist.iloc[-1] / hist.iloc[-self.mom_days - 1] - 1.0
            mom = mom.dropna()
            if len(mom) < self.top_n:
                continue
            selected = mom.sort_values(ascending=False).index[: self.top_n].tolist()

            # Cash filter: a pick whose 6-month return is not positive
            # is dropped; its share goes to cash (primary mode D1).
            survivors = [a for a in selected if mom[a] > 0]
            dropped = [a for a in selected if mom[a] <= 0]

            row = pd.Series(0.0, index=self.investable)
            if not survivors:
                row[self.cash] = 1.0
                self.cash_months.append(str(date.date()))
                B.loc[date] = row
                continue

            if self.cash_mode == "survivors":
                opt_assets = survivors
            else:
                opt_assets = selected

            rets_sel = rets_d[opt_assets].loc[:date]
            cov = rets_sel.tail(self.vol_days).cov()
            if cov.isna().any().any() or (np.diag(cov.values) <= 0).any():
                w = np.full(len(opt_assets), 1.0 / len(opt_assets))
                self.fallback_months.append(str(date.date()))
            else:
                try:
                    w = _min_variance_weights(cov)
                except RuntimeError:
                    w = np.full(len(opt_assets), 1.0 / len(opt_assets))
                    self.fallback_months.append(str(date.date()))

            weights = dict(zip(opt_assets, w, strict=False))
            if self.cash_mode == "transfer" and dropped:
                cash_w = sum(weights[a] for a in dropped)
                row[self.cash] = cash_w
                for a in survivors:
                    row[a] = weights[a]
                self.cash_months.append(str(date.date()))
            else:
                for a in survivors:
                    row[a] = weights[a]
            B.loc[date] = row

        # Drop leading months with no signal yet.
        B = B.loc[(B.sum(axis=1) > 1e-12)]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly AAACashFilter weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        # _ext modes: the runner's panel carries no TBILL column (it is
        # a synthetic series, not a ticker) — build it on the handed
        # index from FRED DTB3 before any leg is selected. Fails loudly
        # if DTB3 is unavailable; never silently degrades to 0% cash.
        if self.cash == "TBILL":
            prices_daily = prices_daily.copy()
            prices_daily["TBILL"] = _synthetic_tbill_prices(prices_daily.index, _load_dtb3())
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (as in strategy_adaptiveaa.py): B_d[t] = weights
        # decided at close t; the runner's B.shift(1) applies the
        # one-day execution lag.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily AAACashFilter weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Strip on the mode's own investable set only: the runner may hand
        # extra columns (e.g. BIL, kept by row-scoped panel prep), and
        # stripping on those would re-bind an _ext mode to BIL inception.
        cols = [c for c in self.investable if c in S.columns]
        S_clean, _ = self.strip_until_all_tickers_valid(S[cols])
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    import yfinance as yf

    from utils_plotting import compute_stats

    tickers = sorted(set(FUNDS) | {CASH_TICKER})
    cache = "/tmp/aaacashfilter_daily.parquet"
    if os.path.exists(cache):
        prices = pd.read_parquet(cache)
    else:
        df = yf.download(tickers, start="2005-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(-1)
        prices = df.ffill()
        prices.to_parquet(cache)

    for mode in ["aaacashfilter", "aaacashfilter_survivors"]:
        print(f"\n>>> Running: {mode}")
        algo = AAACashFilter.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"Window: {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )
        print(
            f"Cash-filter months (cash weight > 0): {len(algo.cash_months)} of {len(res.B.resample('ME').last())} month-ends"
        )
        print(f"Final cash weight: {res.B.iloc[-1][CASH_TICKER]:.2%}")
        if algo.fallback_months:
            print(f"Optimizer fallbacks: {len(algo.fallback_months)} months")


if __name__ == "__main__":
    main()
