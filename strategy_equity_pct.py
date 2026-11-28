#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Solow, Kitces & Locatelli (2011), "Improving Risk-Adjusted Returns Using Market-Valuation-Based TAA"
  - URL: https://www.financialplanningassociation.org/
  - Status: verified replication
  - What we implemented: Base 60/40; CAPE >90th pct of trailing 30y -> cut equity 20pp (to 40%); CAPE <10th pct -> add 20pp (to 80%); annual January check.
  - Our deviations: CAPE from multpl.com cross-validated vs Shiller ie_data.xls (mean abs diff 0.25). Fires only 4-6x per window. Kitces +50bps/yr claim does NOT replicate (+1bp).
  - Validation: Ours 8.68%/0.85/-31.39% (2002-07->2026-10, 4 trades) vs 60/40 8.67%/0.80/-31.39%; smoother 60/40, no CAGR edge
  - Paper/site: Research Affiliates, "Market Timing: Back in the Hunt" (Arnott, Beck, Kalesnik; Institutional Investor, Nov 2015)
  - URL: https://www.institutionalinvestor.com/article/2bsveqbi3jymvik6quz9c/portfolio/market-timing-is-back-in-the-hunt-for-investors
  - Status: verified replication (exact published formula; stock sleeve only)
  - What we implemented: Monthly equity% = 100% + (trimmed E/P - median E/P)/(p95 E/P - p5 E/P), E/P=1/CAPE winsorized at 5th/95th pct of rolling 60y history, clamped [50%,150%]; rest in T-bills. Negative cash weight when >100% (borrow at T-bill rate).
  - Our deviations: Paper tests 1900-2014 on index data with a 20y ramp to the 60y window; we use real ETFs/mutual funds (no backfill) so our window starts 1991/2007. Paper's headline +80bp/yr is for the 4-way combo (stock+ bond contrarian + both trends); we implement the stock contrarian sleeve only.
  - Validation: EXTENDED (VFINX/VFISX, 1991-10->2026-10): ours 10.09%/0.69/-50.94% vs 100% equity 10.95%/0.61/-55.25% vs 60/40 8.31%/0.77/-34.12%. CLEAN (SPY/BIL, 2007-05->2026-10): ours 10.01%/0.59/-51.47% vs 100% SPY 10.77%/0.55/-55.19%. Trails buy-and-hold on CAGR (as the paper's framework predicts for a sustained high-CAPE era) but beats it on Sharpe with a smaller MaxDD. Avg equity 77-84%; leverage to 122% used in 2009-2012.

VALUATION-BASED EQUITY % — graduated equity exposure from Shiller CAPE.
--------------------------------------------------------------------------
NOT binary switches: these strategies hold a *percentage* of equity that
moves with valuation, the rest in bonds.

Mode 1 — kitces_cape (Solow, Kitces & Locatelli 2011, Journal of Financial
  Planning, "Improving Risk-Adjusted Returns Using Market-Valuation-Based
  Tactical Asset Allocation Strategies"):
    Base 60% equity / 40% bonds. Each January, compute CAPE percentile vs
    its own trailing 30-year history:
      CAPE > 90th pct -> cut equity 20pp  (60% -> 40%)
      CAPE < 10th pct -> add  20pp        (60% -> 80%)
    Paper claims ~+50bps/yr, ~2 trades per decade.

Mode 2 — kingham_continuous (John Kingham, UK Value Investor, practitioner):
    Stock % = 100 - (CAPE - AvgCAPE/2) / (AvgCAPE*2 - AvgCAPE/2),
    AvgCAPE = trailing 30yr mean. Continuous monthly. Clamped [25%, 85%].
    At CAPE == AvgCAPE -> 66.7%; CAPE == 2*Avg -> 25% (floor);
    CAPE == AvgCAPE/2 -> 85% (cap). No peer-reviewed backtest — labeled
    practitioner rule.

Mode 3 — graham_2575 (Benjamin Graham, The Intelligent Investor, 1949/1973):
    Hard bounds: never <25% or >75% in stocks. Default 50/50.
    Tilt: stock % = min(75%, max(25%, 20/CAPE)).
    (K=20: CAPE 20 -> 50%, CAPE 27 -> 37%, CAPE 15 -> 67%.)
    Annual January check. No backtest in the book — a principle, formalized.

Mode 4 — ra_contrarian_cape (Research Affiliates, "Back in the Hunt", 2015):
    Monthly. Work in E/P = 1/CAPE over a rolling 60-year history:
      trimmed E/P = prior-month E/P winsorized at 5th/95th pct of the 60y window
      equity% = 100% + (trimmed E/P - median E/P) / (p95 E/P - p5 E/P)
      clamped to [50%, 150%]; remainder in T-bills (BIL/VFISX).
    Equity >100% is implemented as a negative cash weight (borrow at T-bill).
    Cheap markets (high E/P) -> overweight stocks; expensive -> underweight.
    This is the STOCK sleeve only; the paper also times bonds (real yield)
    and adds 12m trend on both, whose +80bp/yr headline is for the 4-way combo.

CAPE SOURCE:
  Primary: multpl.com Shiller-PE monthly table (cached to
  data/cape_monthly.csv, refreshed when >45 days stale), cross-validated
  against Robert Shiller's own ie_data.xls spreadsheet (mean abs diff 0.25
  over 1559 common months; spot checks 1999-12: 44.19 vs 44.20 published).

ASSUMPTIONS (flagged):
  - A1: 1-month publication lag on CAPE (month-end signal uses prior-month
    CAPE) — covers Shiller earnings reporting lag + multpl timing ambiguity.
  - A2: trailing 30y (360m) window for percentile/mean; our spec, matches
    the papers' "vs history" framing.
  - A3: annual modes rebalance in January on December's (lagged) CAPE.
  - A4: remainder always in the bond leg (IEF, or VFITX in long-window
    validation). No cash sleeve.
  - A5: Kingham clamp [25%, 85%] and Graham K=20 are our spec.

ALGORITHM INTUITION:
  Bets that valuation is destiny over multi-year horizons: buy when cheap (high earnings yield / low CAPE), reduce when expensive. Mean reversion of valuations is one of the most documented effects in finance, but it operates on 5-10 year cycles.

WHEN IT WORKS:
  Major valuation extremes — buying after crashes (2009, 2020) when CAPE is low, reducing into bubbles (1999-2000). Adds value as a contrarian anchor over full cycles. Best as a slow strategic tilt, not a tactical timer. Validated: Ours 8.68%/0.85/-31.39% (2002-07->2026-10, 4 trades) vs 60/40 8.67%/0.80/-31.39%; smoother 60/40, no CAGR edge

WHEN IT DOESN'T:
  Extended momentum-driven markets where 'expensive gets more expensive' — valuation timing underperformed through most of 2013-2021 as CAPE stayed elevated. Can sit underweight equities for years waiting for mean reversion that keeps not coming. Does not protect against fast crashes (valuation changes slowly).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: CAPE from multpl.com cross-validated vs Shiller ie_data.xls (mean abs diff 0.25). Fires only 4-6x per window. Kitces +50bps/yr claim does NOT replicate (+1bp). Replication status: verified. Key parameters from source: 40%, 80%.
  RA contrarian CAPE (mode 4): exact published formula incl. 60y rolling window, E/P winsorization at 5th/95th pct, [50%,150%] clamp. Paper uses 1900-2014 index data; we use real funds (window starts 1991/2007). Paper's +80bp/yr headline is the 4-way combo (stock+bond contrarian + both trends) — we implement the stock sleeve only, which the paper's own framework expects to trail 100% equities in sustained high-CAPE eras while improving Sharpe. Leverage >100% implemented as negative T-bill weight (borrow at T-bill rate); observed max 122% (2009-2012).

DRAWDOWN ANATOMY:
  - Episode: 1998-2000: multi-year underperformance, -20% to -40% relative
    Cause: regime change (bubble: expensive kept getting more expensive)
    Mechanism: Valuation signals reduce equity exposure as CAPE rises, but momentum-driven bubbles can persist for years. The strategy sits underweight through the strongest rally phase.
    Recovery: Vindicated eventually (2000-2002), but the tracking-error pain lasts years.
    Lesson: Valuation timing requires multi-year patience. Turn OFF if you cannot tolerate 3+ years of underperformance — the signal is right on 10-year horizons, wrong on 2-year ones.
    [well-documented; CAPE timing 1998-2000]
  - Episode: Fast crashes (1987, 2020 Mar): no protection
    Cause: flash crash
    Mechanism: Valuation changes slowly — CAPE barely moves in a 30% monthly crash. The strategy stays fully invested through the event.
    Recovery: N/A — no defensive action taken.
    Lesson: Valuation is not a crash hedge. Pair with a faster signal if drawdown protection is needed.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/cape_monthly.csv (CAPE source data)
      data/equity_curves.parquet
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
import re
import time

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY", "VFINX", "VFISX", "VFITX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["cape_monthly.csv"],
}

CAPE_CSV = os.path.join(os.path.dirname(__file__), "data", "cape_monthly.csv")
ROLL_MONTHS = 360  # trailing 30y for percentile / mean (modes 1-3)
ROLL_MONTHS_RA = 720  # trailing 60y for RA contrarian CAPE (mode 4)


# ============================================================
# MODE REGISTRY
# ============================================================
EQUITY_PCT_MODE_REGISTRY = {
    "kitces_cape": {
        "label": "Kitces CAPE ±20pp (annual, 60/40 base)",
        "tickers": {"equity": "SPY", "bond": "IEF"},
        "funds": ["SPY", "IEF"],
        "citation": (
            "Solow/Kitces/Locatelli (2011, JFP): CAPE >90th pct of trailing "
            "30y -> 40% equity; <10th pct -> 80%; else 60%. January check."
        ),
    },
    "kingham_continuous": {
        "label": "Kingham continuous CAPE formula (monthly)",
        "tickers": {"equity": "SPY", "bond": "IEF"},
        "funds": ["SPY", "IEF"],
        "citation": (
            "John Kingham (practitioner): equity% = 100 - (CAPE - Avg/2) / "
            "(1.5*Avg), Avg = trailing 30y mean, clamp [25%, 85%]."
        ),
    },
    "graham_2575": {
        "label": "Graham 25-75 with CAPE tilt (annual)",
        "tickers": {"equity": "SPY", "bond": "IEF"},
        "funds": ["SPY", "IEF"],
        "citation": ("Graham, Intelligent Investor (1949/1973): equity% = min(75%, max(25%, 20/CAPE)), January check."),
    },
    "ra_contrarian_cape": {
        "label": "RA contrarian CAPE timing (monthly, 50-150% equity, rest T-bills)",
        "tickers": {"equity": "SPY", "bond": "BIL"},
        "funds": ["SPY", "BIL"],
        "citation": (
            "Research Affiliates, 'Market Timing: Back in the Hunt' (Arnott et "
            "al., Institutional Investor, Nov 2015): equity% = 100% + "
            "(trimmed E/P - median E/P)/(p95 E/P - p5 E/P), E/P winsorized at "
            "5th/95th pct of rolling 60y history, clamped [50%, 150%], rest cash."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EquityPct": ["kitces_cape", "kingham_continuous", "graham_2575", "ra_contrarian_cape"]}


# ============================================================
# CAPE LOADER
# ============================================================
def _refresh_cape_from_multpl(csv_path: str) -> pd.Series | None:
    """Scrape multpl.com Shiller-PE monthly table. Returns month-start series."""
    if os.environ.get("TAA_OFFLINE", "1").strip().lower() in ("1", "true", "yes", "on"):
        return None  # offline: use the bundled cache
    try:
        import urllib.request

        req = urllib.request.Request(
            "https://www.multpl.com/shiller-pe/table/by-month",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    except Exception as e:
        print(f"  multpl refresh failed: {e}")
        return None
    rows = re.findall(
        r'<tr class="(?:odd|even)">\s*<td>([A-Za-z]+ \d{1,2}, \d{4})</td>'
        r"\s*<td>\s*&#x2002;\s*\n([\d.]+)\n</td>",
        html,
    )
    if len(rows) < 100:
        print(f"  multpl parse found only {len(rows)} rows; keeping cache")
        return None
    s = pd.Series({pd.to_datetime(d): float(v) for d, v in rows}).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    s.name = "CAPE"
    s.to_csv(csv_path, header=True)
    print(f"  multpl refresh: {len(s)} months, {s.index[0].date()} -> {s.index[-1].date()}")
    return s


def load_cape() -> pd.Series:
    """Monthly Shiller CAPE, month-start indexed. Cache-first, refresh if stale."""
    s = None
    if os.path.exists(CAPE_CSV):
        try:
            s = pd.read_csv(CAPE_CSV, index_col=0, parse_dates=True)["CAPE"]
            s = s[~s.index.duplicated(keep="last")].sort_index()
        except Exception as e:
            print(f"  CAPE cache read failed: {e}")
            s = None
    stale = s is None or len(s) == 0 or (pd.Timestamp.now() - s.index[-1]).days > 45
    if stale:
        print("  CAPE cache missing/stale; attempting multpl refresh...")
        fresh = _refresh_cape_from_multpl(CAPE_CSV)
        if fresh is not None:
            return fresh
        if s is None:
            raise RuntimeError("No CAPE data available (cache missing, refresh failed).")
        print("  Using stale cache.")
    return s


# ============================================================
# EQUITY % STRATEGY
# ============================================================
class EquityPct(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EquityPct":
        key = mode.lower()
        if key not in EQUITY_PCT_MODE_REGISTRY:
            raise ValueError(f"Unknown EquityPct registry mode: {mode}")
        cfg = EQUITY_PCT_MODE_REGISTRY[key].copy()
        return EquityPct(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="kitces_cape", config=None, **kwargs):
        super().__init__(min_history_months=0, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.bond = tickers["bond"]
        self.funds = list(funds)
        if len(self.funds) != 2:
            raise ValueError("EquityPct needs exactly [equity, bond] funds.")
        self.mode = mode
        self.investable = list(self.funds)
        self._cape = None

    # --------------------------------------------------------
    def _equity_pct_monthly(self, month_ends: pd.DatetimeIndex) -> pd.Series:
        """Target equity fraction per month-end. 1-month CAPE lag, no lookahead."""
        if self._cape is None:
            self._cape = load_cape()
        cape = self._cape.sort_index()
        # month-end alignment: CAPE dated 1st of month m -> value for month m
        cape_me = cape.copy()
        cape_me.index = cape_me.index + pd.offsets.MonthEnd(0)
        cape_me = cape_me[~cape_me.index.duplicated(keep="last")].sort_index()

        # 1-month publication lag: signal at end of m uses CAPE of m-1
        sig = cape_me.reindex(month_ends).ffill().shift(1)

        roll = cape_me.rolling(ROLL_MONTHS, min_periods=ROLL_MONTHS)
        pct = roll.apply(lambda w: float((w <= w.iloc[-1]).mean()), raw=False)
        avg = roll.mean()
        pct_s = pct.reindex(month_ends).ffill().shift(1)
        avg_s = avg.reindex(month_ends).ffill().shift(1)

        if self.mode == "kitces_cape":
            eq = pd.Series(0.60, index=month_ends)
            eq[pct_s > 0.90] = 0.40
            eq[pct_s < 0.10] = 0.80
            eq[pct_s.isna()] = np.nan  # no signal before 30y history exists
            # annual: January decision carries all year
            eq = eq.where(month_ends.month == 1).ffill()
        elif self.mode == "kingham_continuous":
            eq = 1.0 - (sig - avg_s / 2.0) / (avg_s * 2.0 - avg_s / 2.0)
            eq = eq.clip(0.25, 0.85)
            eq[avg_s.isna() | sig.isna()] = np.nan
        elif self.mode == "graham_2575":
            eq = (20.0 / sig).clip(0.25, 0.75)
            eq[sig.isna()] = np.nan
            eq = eq.where(month_ends.month == 1).ffill()
        elif self.mode == "ra_contrarian_cape":
            # Research Affiliates "Back in the Hunt" (2015), stock sleeve only.
            # Work in E/P = 1/CAPE over a rolling 60y window:
            #   eq = 100% + (trimmed E/P - median E/P) / (p95 E/P - p5 E/P)
            # trimmed E/P = current E/P winsorized at p5/p95 of the window.
            # Clamp [50%, 150%]; >100% => negative cash weight (borrow at T-bill).
            ep = 1.0 / cape_me  # E/P, month-end indexed
            roll_ep = ep.rolling(ROLL_MONTHS_RA, min_periods=ROLL_MONTHS_RA)
            med = roll_ep.median()
            p5 = roll_ep.quantile(0.05)
            p95 = roll_ep.quantile(0.95)
            # 1-month publication lag, aligned to month-ends
            sig_ep = ep.reindex(month_ends).ffill().shift(1)
            med_s = med.reindex(month_ends).ffill().shift(1)
            p5_s = p5.reindex(month_ends).ffill().shift(1)
            p95_s = p95.reindex(month_ends).ffill().shift(1)
            trimmed = sig_ep.clip(lower=p5_s, upper=p95_s)
            denom = (p95_s - p5_s).replace(0.0, np.nan)
            eq = 1.0 + (trimmed - med_s) / denom
            eq = eq.clip(0.50, 1.50)
            eq[sig_ep.isna() | med_s.isna() | denom.isna()] = np.nan
        else:
            raise ValueError(f"Unknown mode: {self.mode}")
        return eq

    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        month_ends = prices_m.index

        eq = self._equity_pct_monthly(month_ends)

        eq_t, bd_t = self.funds[0], self.funds[1]
        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        B[eq_t] = eq.fillna(0.0)
        B[bd_t] = 1.0 - B[eq_t]
        # pre-signal: park in bonds (never emit equity % before history exists)
        B.loc[eq.isna(), bd_t] = 1.0
        B.loc[eq.isna(), eq_t] = 0.0
        return B

    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        price_start = px.index[0]
        cape = load_cape()
        lookback = ROLL_MONTHS_RA if self.mode == "ra_contrarian_cape" else ROLL_MONTHS
        cape_start = cape.index[0] + pd.DateOffset(months=lookback + 2)
        return max(price_start, cape_start)

    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        # pre-signal months sum to 0 -> park in bonds (pre-signal default)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.funds[1]] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def _run_case(funds, start, label, modes=None, alt_funds=None):
    import yfinance as yf

    from utils_plotting import compute_stats

    warnings_filter()
    modes = modes or list(EQUITY_PCT_MODE_REGISTRY)
    print(f"\n=== {label} ===")
    out = {}
    for mode in modes:
        cfg = EQUITY_PCT_MODE_REGISTRY[mode]
        mf = list(alt_funds) if alt_funds else list(cfg["funds"])
        # equity leg must match the requested base (allows VFINX<->SPY swap)
        px = yf.download(mf, start=start, auto_adjust=True, progress=False)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill().dropna()
        eq_t, bd_t = mf[0], mf[1]
        print(f"  [{mode}: {eq_t}/{bd_t}, {px.index[0].date()} -> {px.index[-1].date()}]")

        t0 = time.time()
        algo = EquityPct.from_registry(mode, funds=mf)
        res = algo.run(px)
        B, X = res.B, res.X
        rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        rets = rets.loc[rets.index >= algo.compute_valid_start_date(px)]
        equity = (1 + rets).cumprod()
        st = compute_stats(equity)
        # baselines on same window (X holds gross daily returns)
        w0 = rets.index[0]
        b60 = (0.6 * (X[eq_t] - 1) + 0.4 * (X[bd_t] - 1)).loc[w0:]
        b60_eq = (1 + b60).cumprod()
        s60 = compute_stats(b60_eq)
        bh = X[eq_t].loc[w0:].cumprod()
        sbh = compute_stats(bh)
        n_trades = int((B[eq_t].diff().abs() > 1e-9).sum())
        avg_eq = float(B[eq_t].loc[w0:].mean())
        print(
            f"  {mode:20s} {st['CAGR']:.2%} / {st['Sharpe']:.2f} / {st['MaxDD']:.2%}  "
            f"(trades: {n_trades}, avg_eq: {avg_eq:.0%}, {time.time() - t0:.0f}s)"
        )
        out[mode] = st
        if mode == modes[0]:
            print(f"  {'60/40 baseline':20s} {s60['CAGR']:.2%} / {s60['Sharpe']:.2f} / {s60['MaxDD']:.2%}")
            print(f"  {eq_t + ' buy-hold':20s} {sbh['CAGR']:.2%} / {sbh['Sharpe']:.2f} / {sbh['MaxDD']:.2%}")
    return out


def warnings_filter():
    import warnings

    warnings.filterwarnings("ignore")


def main():
    # Clean window: real ETF data (IEF inception Jul 2002; BIL May 2007)
    _run_case(
        ["SPY", "IEF"], "2002-01-01", "CLEAN (real ETF)", modes=["kitces_cape", "kingham_continuous", "graham_2575"]
    )
    _run_case(["SPY", "BIL"], "2007-01-01", "CLEAN RA (real ETF)", modes=["ra_contrarian_cape"])
    # Extended window: real mutual-fund total-return data
    # (VFITX inception Oct 1991; VFISX Oct 1991)
    _run_case(
        ["SPY", "IEF"],
        "1990-01-01",
        "EXTENDED (mutual-fund TR proxies)",
        modes=["kitces_cape", "kingham_continuous", "graham_2575"],
        alt_funds=["VFINX", "VFITX"],
    )
    _run_case(
        ["SPY", "BIL"],
        "1990-01-01",
        "EXTENDED RA (mutual-fund TR proxies)",
        modes=["ra_contrarian_cape"],
        alt_funds=["VFINX", "VFISX"],
    )


if __name__ == "__main__":
    main()
