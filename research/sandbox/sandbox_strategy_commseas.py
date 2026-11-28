#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Cyril Dujava (Quant Analyst, Quantpedia), "Trader's Guide to
    Front-Running Commodity Seasonality" (Dec 2024).
    https://quantpedia.com/traders-guide-to-front-running-commodity-seasonality/
  - Status: RULE REPLICATION of the three published models from the page
    text (no code was published; the page gives complete rules).
  - What we implemented:
    Universe: 4 commodity sector ETFs — DBA (agriculture), DBB (base
    metals), DBE (energy), DBP (precious metals). Data: repo panel
    data/taa_prices.csv (all four start 2007-01-05, matching the paper's
    "data analysis starts in January 2007").
    Monthly signal at month-end close M; T+1 execution; 0.1%/trade on
    gross turnover; cash earns 0%.
    Model 2 (commseas_frontrun, the headline): at month-end M, for each
    sector take the total return of month (M+2) one year earlier
    (X-11 lag vs the holding month M+1), percentile-rank it against the
    sector's own last 12 monthly returns; long 25% each at/above the
    50th percentile, short 25% each below it. Hold through month M+1.
    Net exposure ranges -100% to +100%.
    Model 2 + corr filter (commseas_frontrun_corr): take the Model 2
    positions only when mean 20-day pairwise correlation < mean 250-day
    pairwise correlation across the 4 ETFs (daily returns); else cash.
    Model 1 (commseas_naive, negative control): same but X-12 lag —
    signal = month (M+1) one year earlier, no front-run.
  - Our deviations:
    (a) D1 start date: paper reports 2007 -> 2024-06, but the 12-month
        percentile ranking needs 12 monthly returns and the ETFs only
        exist from 2007-01-05, so the paper cannot have computed a real
        12-month rank at end-Jan 2007 either (they do not disclose the
        warmup convention — likely min-periods ranks on partial windows).
        We require the full 12 months: first signal month-end 2008-01-31,
        first position held through Feb 2008. Expect our measured window
        to start ~2008-02 vs their 2007-01.
    (b) D2 percentile convention: p = 100 * mean(last12 <= signal)
        (>=50th -> long). Matches the paper's worked example (10/12 =
        83% in their January-end illustration).
    (c) D3 cash earns 0% (paper silent); short leg pays 1%/yr borrow
        (our assumption, paper silent on short financing).
    (d) D4 correlation windows use simple daily returns; warmup 250
        trading days (binding constraint is D1's seasonality warmup).
    (e) D5 month-end snap: pd.DateOffset(months=k) preserves day-of-month
        (2008-02-29 minus 10 -> 2007-04-29, missing the month-end index
        and silently skipping ~25% of signal months into cash); fixed
        with a MonthEnd(0) re-snap during validation.
    (f) D6 panel hygiene: data/taa_prices.csv carries a union calendar —
        pre-2007 rows and US market holidays are all-NaN for these
        tickers; dropped via dropna(how="all") (no partial-NaN rows
        exist). Without this, holiday NaNs propagated through
        pct_change(fill_method=None) and poisoned the 20d/250d
        correlation filter into permanent cash.
  - Validation targets (paper, 2007 -> 2024-06):
    Model 2:      CAR 6.71%, vol 12.10%, Sharpe 0.55, MaxDD -20.43%
    Model 2+corr: CAR 7.62%, vol  9.43%, Sharpe 0.81, MaxDD -11.98%
    Model 1:      CAR -4.54%, vol 11.26%, Sharpe -0.40, MaxDD -60.26%
    (Paper Sharpe = CAR/vol, no risk-free subtraction: 6.71/12.10 =
    0.5546. Our smoke stats use the same convention.)

ALGORITHM INTUITION:
  Commodity sectors have calendar seasonality (planting/harvest cycles,
  winter heating demand, ...). Naive traders buy the seasonal month
  itself, but the paper's hypothesis is that sophisticated players buy
  one month EARLY, so the seasonal move leaks into month M+1 instead of
  M+2. The X-11 lag is a one-month front-run of the classic X-12
  seasonal signal: you hold during the month the crowd is quietly
  accumulating, not the month the seasonality "should" pay. Judging
  each sector against its own history (time-series, not cross-sectional)
  lets the book go net long when most sectors have good seasonality and
  net short when most are bad — net exposure -100%..+100%. The
  correlation filter is a dispersion gate: when the 4 sectors move
  together (high short-term correlation), the seasonal signal drowns in
  common-factor noise; when dispersion is high (short corr < long corr),
  the sector-specific seasonal bet is cleaner.

WHEN IT WORKS:
  Persistent, calendar-stable seasonal patterns in the front-run month:
  energy into winter-demand accumulation, agriculture around
  planting/harvest anticipation. The paper's 2007-2024 window shows the
  front-run leg earning while the naive X-12 leg loses, i.e. it works
  when the crowd's front-running is the dominant flow.

WHEN IT DOESN'T:
  Regime changes that break the seasonal calendar (e.g. 2020 demand
  shock, 2022 energy dislocation): the prior-year month is then a
  misleading anchor. High-correlation regimes (all commodities trending
  together on macro/risk flows) — hence the corr filter. And the naive
  X-12 version is a documented loser: if the front-running crowd is not
  active, you are just buying last year's seasonality one month late.

PAPER-UNIQUE ITEMS:
  - The X-11 "front-run" lag: signal month = holding month minus 11
    months (i.e. the month AFTER next, one year earlier), vs the classic
    X-12 seasonal lag. The paper's whole contribution is this one-month
    shift.
  - Time-series percentile construction: each sector ranked only
    against its own last 12 monthly returns; >=50th percentile -> long
    25%, else short 25%. Net exposure is a free variable (-100%..+100%),
    not a cross-sectional long/short pair.
  - The 20d-vs-250d mean-pairwise-correlation dispersion gate (borrowed
    from the author's earlier commodity-momentum article) as an
    on/off switch for the seasonal book.

DRAWDOWN ANATOMY:
  - Episode: paper Model 1 MaxDD -60.26% (2007->2024-06). [observed by
    source] The naive X-12 leg has a persistent negative drift — the
    paper reads this as seasonality REVERSAL caused by front-running:
    buying last year's seasonal month one month late means buying the
    unwind.
  - Episode: paper Model 2 MaxDD -20.43%. [observed by source] Much
    shallower than Model 1, but the front-run still suffers when the
    seasonal calendar breaks (commodity-wide macro shocks override
    sector seasonality).
  - Episode: paper Model 2+corr MaxDD -11.98%. [observed by source] The
    dispersion gate roughly halves the worst loss by sitting out
    high-correlation regimes.
  - Episode: our frontrun run, -30.30%, peak 2010-10-26 -> trough
    2023-03-23. [observed] A 12.5-year underwater stretch, not a crash:
    the front-run edge decayed after 2010 and the book ground sideways
    through the 2011-2023 commodity bear/sideways regime. Lesson: the
    seasonal signal is weak and slow; most of the damage is
    opportunity-cost grind, not event loss.
  - Episode: our corr-filter run, -22.86%, peak 2017-10-31 -> trough
    2019-11-08. [observed] The 2018-2019 commodity drawdown (trade-war
    demand fears + 2018 Q4 risk-off): the filter stayed invested through
    a correlated selloff it was designed to avoid — short-term corr did
    not exceed long-term corr fast enough at the onset.
  - Episode: our naive run, -70.95%, peak 2008-09-22, still underwater
    at 2026-10-16. [observed] Matches the paper's verdict: the X-12 leg
    is a persistent bleeder — buying last year's seasonal month one
    month late means systematically buying the unwind.
  - Our-run episodes: appended to WHERE TO FIND RESULTS after the smoke
    run (marked observed).

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_commseas.py (this file).
  - Data: repo panel data/taa_prices.csv, DBA/DBB/DBE/DBP daily
    (2007-01-05 -> present).
  - Literature: docs/literature/web/commseas-quantpedia/ (source.md,
    paper-page.md, paper-page.pdf).
  - Paper targets (2007 -> 2024-06): Model 2: 6.71%/0.55/-20.43%;
    Model 2+corr: 7.62%/0.81/-11.98%; Model 1: -4.54%/-0.40/-60.26%.
  - Our smoke run 2026-10-18 (paper window 2008-02 -> 2024-06, with
    0.1%/trade + 1%/yr short borrow, cash 0%, Sharpe = ann mean/vol):
      commseas_frontrun:      1.86% CAGR / 0.21 Sharpe / -30.30% MaxDD
      commseas_frontrun_corr: 4.44% CAGR / 0.50 Sharpe / -22.86% MaxDD
      commseas_naive:        -4.64% CAGR / -0.30 Sharpe / -63.20% MaxDD
    Full window (2008-02 -> 2026-10-16):
      commseas_frontrun:      1.95% / 0.22 / -30.30%
      commseas_frontrun_corr: 4.47% / 0.51 / -22.86%
      commseas_naive:        -5.34% / -0.37 / -70.95%
    VERDICT: PARTIAL replication. commseas_naive VALIDATES near-exactly
    (-4.64% vs -4.54%, Sharpe -0.30 vs -0.40, MaxDD -63% vs -60%).
    All three qualitative claims replicate: front-run beats naive,
    and the corr filter improves the front-run leg (CAGR 1.86%->4.44%,
    Sharpe 0.21->0.50, MaxDD -30.3%->-22.9%). But the front-run LEVELS
    fall short of published (6.71%/7.62%). Diagnosed gap, honest:
    (a) costs explain ~1.5-1.8pp (no-cost rerun: frontrun 3.64%/0.35,
    corr 5.70%/0.63 — paper discloses no costs, likely zero);
    (b) warmup: paper starts 2007-01 (needs undisclosed partial-window
    ranks; ETFs only exist from 2007-01-05) vs our strict 12-month
    warmup starting 2008-02 (no-cost + partial warmup: frontrun
    4.11%/0.39, corr 5.99%/0.66);
    (c) cash treatment undisclosed (we use 0%; the corr book sits in
    cash ~55% of days, so T-bill crediting could add ~0.5-1pp);
    (d) data vendor (EODHD vs our Yahoo-adjusted panel) and exact
    percentile/correlation conventions (no code published). Residual
    gap after (a)-(c) is unattributable without their code — not
    fudged. Two implementation bugs were caught and fixed during
    validation: DateOffset month-end snap (skipped ~25% of signal
    months) and holiday-row NaNs poisoning the correlation filter
    (see D1/D2 deviations in SOURCE).
  - Paper map row: added only if/when promoted to strategy_commseas.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# Per-algorithm parameters — the single place to update rules.
TICKERS = ["DBA", "DBB", "DBE", "DBP"]  # agriculture / base metals / energy / precious metals
WEIGHT = 0.25  # +/-25% per sector
PCT_THRESHOLD = 50.0  # >= 50th percentile -> long, else short
RANK_WINDOW = 12  # percentile ranked against own last 12 monthly returns
COST = 0.001  # 0.1% per trade on gross turnover
SHORT_BORROW = 0.01  # 1%/yr borrow cost on the short leg (our assumption)
CORR_SHORT = 20  # short-term correlation window (trading days)
CORR_LONG = 250  # long-term correlation window (trading days)
# Signal lag in months BEFORE month-end M. The paper's X-11 / X-12 lags are
# stated relative to the HOLDING month (M+1): X-11 = (M+1)-11 = M-10
# (front-run: e.g. at end-January, signal = March of the prior year);
# X-12 = (M+1)-12 = M-11 (naive: at end-January, signal = February of
# the prior year). So SIGNAL_LAG = 10 for Model 2, 11 for Model 1.
SIGNAL_LAG_FRONTRUN = 10
SIGNAL_LAG_NAIVE = 11


def _load_panel() -> pd.DataFrame:
    """Daily closes for the 4 commodity sector ETFs from the repo panel.

    The repo panel carries a union calendar: pre-2007 rows and US market
    holidays are all-NaN for these tickers, so drop them for a clean
    trading-day index (all four ETFs start 2007-01-05; no partial-NaN
    rows exist).
    """
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + TICKERS, parse_dates=["Date"]
    )
    px = df.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan)
    px = px[px.index.dayofweek < 5]
    return px.dropna(how="all")


def _monthly_returns(px: pd.DataFrame) -> pd.DataFrame:
    """Total return per calendar month (month-end close / prior month-end - 1)."""
    me = px.resample("ME").last()
    return me.pct_change()


def _mean_pairwise_corr(rets: np.ndarray) -> float:
    """Mean of the 6 off-diagonal pairwise correlations of (T, 4) returns."""
    if rets.shape[0] < 2:
        return np.nan
    c = np.corrcoef(rets, rowvar=False)
    iu = np.triu_indices(c.shape[0], k=1)
    return float(np.nanmean(c[iu]))


# ============================================================
# COMMSEAS MODE REGISTRY
# ============================================================
COMMSEAS_MODE_REGISTRY = {
    "commseas_frontrun": {
        "label": "Quantpedia Model 2: X-11 front-run commodity seasonality",
        "signal_lag": SIGNAL_LAG_FRONTRUN,
        "use_corr_filter": False,
        "citation": (
            "Dujava (Quantpedia, Dec 2024): at month-end M rank each sector's "
            "return in month M+2 of the prior year vs its own last 12 months; "
            "long 25% >= 50th pct, short 25% below. Paper: CAR 6.71%, Sharpe "
            "0.55, MaxDD -20.43% (2007->2024-06)."
        ),
    },
    "commseas_frontrun_corr": {
        "label": "Quantpedia Model 2 + 20d/250d correlation dispersion filter",
        "signal_lag": SIGNAL_LAG_FRONTRUN,
        "use_corr_filter": True,
        "citation": (
            "Dujava (Quantpedia, Dec 2024), Addendum I: take Model 2 positions "
            "only when mean 20-day pairwise corr < mean 250-day pairwise corr "
            "across the 4 ETFs, else cash. Paper: CAR 7.62%, Sharpe 0.81, "
            "MaxDD -11.98% (2007->2024-06)."
        ),
    },
    "commseas_naive": {
        "label": "Quantpedia Model 1: X-12 naive seasonality (negative control)",
        "signal_lag": SIGNAL_LAG_NAIVE,
        "use_corr_filter": False,
        "citation": (
            "Dujava (Quantpedia, Dec 2024): same construction with X-12 lag "
            "(no front-run). Paper: CAR -4.54%, Sharpe -0.40, MaxDD -60.26% "
            "(2007->2024-06) — documented negative."
        ),
    },
}

MODE_REGISTRY = COMMSEAS_MODE_REGISTRY


@dataclass
class CommSeasResults:
    B: pd.DataFrame  # daily weights (executed, T+1)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class CommSeas(Algo):
    """Quantpedia (Dujava, Dec 2024) commodity seasonality front-run."""

    def __init__(
        self,
        signal_lag: int = SIGNAL_LAG_FRONTRUN,
        use_corr_filter: bool = False,
        mode: str = "commseas_frontrun",
        **kwargs,
    ):
        super().__init__(min_history_days=CORR_LONG + 5, **kwargs)
        self.signal_lag = signal_lag
        self.use_corr_filter = use_corr_filter
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CommSeas":
        key = mode if mode in COMMSEAS_MODE_REGISTRY else mode.lower()
        if key not in COMMSEAS_MODE_REGISTRY:
            raise ValueError(f"Unknown CommSeas mode: {mode}")
        cfg = COMMSEAS_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return CommSeas(signal_lag=cfg["signal_lag"], use_corr_filter=cfg["use_corr_filter"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> CommSeasResults:
        px = _load_panel()
        idx = px.index
        mret = _monthly_returns(px)
        mret = mret.dropna(how="all")
        months = mret.index

        dret = px.pct_change(fill_method=None)  # daily simple returns (corr filter)

        # Month-end signal dates with enough warmup for the 12-month rank.
        # Signal month (M - signal_lag) must exist in mret, and the
        # 12-month window M-11..M must be complete.
        monthly_w = pd.DataFrame(0.0, index=months, columns=TICKERS)
        first_signal = None
        for i, M in enumerate(months):
            if i < RANK_WINDOW - 1:
                continue
            # Month-end snap: DateOffset preserves day-of-month (2008-02-29
            # minus 10 months -> 2007-04-29), so snap back to month-end.
            sig_ts = (M - pd.DateOffset(months=self.signal_lag)) + pd.offsets.MonthEnd(0)
            if sig_ts not in mret.index:
                continue
            window = mret.iloc[i - RANK_WINDOW + 1 : i + 1]
            if window.isna().any().any():
                continue
            r_sig = mret.loc[sig_ts]
            if r_sig.isna().any():
                continue
            # Percentile of the signal return within the sector's own
            # last-12 monthly returns; >= 50th -> long 25%, else short 25%.
            pct = 100.0 * (window.le(r_sig, axis=1)).mean(axis=0)
            w = pd.Series(np.where(pct >= PCT_THRESHOLD, WEIGHT, -WEIGHT), index=TICKERS)

            if self.use_corr_filter:
                j = idx.get_loc(idx[idx <= M].max())
                short_w = dret.iloc[max(0, j - CORR_SHORT + 1) : j + 1].dropna().values
                long_w = dret.iloc[max(0, j - CORR_LONG + 1) : j + 1].dropna().values
                cs_ = _mean_pairwise_corr(short_w) if len(short_w) >= CORR_SHORT // 2 else np.nan
                cl_ = _mean_pairwise_corr(long_w) if len(long_w) >= CORR_LONG // 2 else np.nan
                if not (np.isfinite(cs_) and np.isfinite(cl_) and cs_ < cl_):
                    w[:] = 0.0  # high-correlation regime -> cash
            monthly_w.loc[M] = w
            if first_signal is None and w.abs().sum() > 0:
                first_signal = M

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        if first_signal is not None:
            first_trading = idx[idx >= first_signal].min()
            B = B.loc[first_trading:]  # no zero-filling through warmup

        Xg = px.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        # T+1 execution: weights decided at close t apply from t+1.
        Be = B.shift(1).fillna(0.0)
        turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
        short_gross = Be.where(Be < 0.0, 0.0).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST - short_gross * SHORT_BORROW / 252.0
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return CommSeasResults(B=Be, X=Xg, equity=equity)


__all__ = ["CommSeas", "COMMSEAS_MODE_REGISTRY", "CommSeasResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        yrs = len(eq) / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        # Paper Sharpe = CAR/vol (no risk-free); ann mean/vol matches that.
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    _PUBLISHED = {
        "commseas_frontrun": (6.71, 0.55, -20.43),
        "commseas_frontrun_corr": (7.62, 0.81, -11.98),
        "commseas_naive": (-4.54, -0.40, -60.26),
    }
    print(
        "Paper (2007->2024-06): frontrun 6.71%/0.55/-20.43%; "
        "frontrun+corr 7.62%/0.81/-11.98%; naive -4.54%/-0.40/-60.26%"
    )
    print("Ours: cash 0%, T+1, 0.1%/trade, 1%/yr short borrow; Sharpe = ann mean/vol (paper convention)")
    for _smoke_mode in COMMSEAS_MODE_REGISTRY:
        _smoke_algo = CommSeas.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _pub = _PUBLISHED[_smoke_mode]
        for _tag, _a, _b in (("paper-window 2007->2024-06", "2007-01-01", "2024-06-30"), ("full window", None, None)):
            _eq = _res.equity.loc[_a:_b] if _a else _res.equity
            _c, _s, _d, _sa, _sb = _stats(_eq)
            _yr = _eq.resample("YE").last().pct_change()
            _yr.index = _yr.index.year
            print(
                f"{_smoke_mode} [{_tag}] ({_sa} -> {_sb}): "
                f"CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
                f"| published CAGR={_pub[0]:.2f}% Sharpe={_pub[1]:.2f} "
                f"MaxDD={_pub[2]:.2f}%"
            )
            print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))
