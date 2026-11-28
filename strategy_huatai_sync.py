#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Huatai Global Synchronized Timing Allocation (2017).

Implements the "global synchronized timing allocation" (全球同步择时配置)
strategy from Huatai Securities' quant team (华泰证券金工): Lin Xiaoming
(林晓明) & Liu Zhicheng (刘志成), "A Preliminary Study on Global
Multi-Market Timing Allocation" (《全球多市场择时配置初探》), Huatai
Securities "cycle timing" research series (华泰周期择时研究系列),
2017-06-13.

SOURCE:
  - Paper/report: 林晓明, 刘志成 (2017), 《全球多市场择时配置初探》,
    "A Preliminary Study on Global Multi-Market Timing Allocation",
    华泰证券研究所 金工研究/深度研究, 2017-06-13.
  - URL: https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf
  - Related: 华泰金工 "再论A股择时：多维度融合" (2025-05-29) extends the
    timing framework to a 4-dimension (flows/technical/valuation/sentiment)
    system; the 2017 report is used here because it states an exact,
    implementable rule.
  - Replication status: LABELED RECONSTRUCTION + ADAPTATION. The report's
    rule is public and exact (see below); we adapt it in three documented
    ways: (1) universe: the report times 11 global indexes, one of which
    (深证成指 Shenzhen Component) has no US-listed ETF proxy in the
    library's price file, so we run 10 directly-mappable ETFs and keep the
    paper's absolute breadth threshold (>=5 bullish); (2) frequency: the
    report is ambiguous on bar frequency for the YoY series (its MA tests
    are daily, its cycle research monthly) -- we implement the monthly
    library convention (last-tradable-day signals); (3) cash leg: Wind
    index backtests assume zero-rate cash; we park in BIL.
  - What was implemented (report p.24, p.29):
    - Per-index YoY timing signal: let A_n be the index's log YoY series
      (对数同比序列). Bullish (开仓) when
      A_n > mean(A_{n-1}, A_{n-2}, A_{n-3}); otherwise flat (反之平仓).
    - Global sync allocation: count bullish signals across the index
      universe; when >=5 of the indexes are bullish, equal-weight all
      indexes (等权配置); otherwise sit in cash. Rationale (p.29): catch
      the common global up-leg, dodge the common drawdown, and diversify
      single-market risk ("寻找多样性中的共性，用共性盈利，用多样性分散
      风险").
    - Unified-signal single-index timing (report section 4): apply the
      same global breadth signal to one index at a time (in/out of that
      index vs cash).
  - Our deviations: 10-ETF proxy universe {FXI(上证综指 proxy), EWH(恒生),
    SPY(标普500), DIA(道琼斯), QQQ(纳斯达克), EWJ(日经225), EWU(富时100),
    EWQ(CAC40), EWG(DAX), EWA(澳洲标普)}; monthly bars; A_n =
    ln(P_n / P_{n-12}); signal needs 12m YoY + 3m MA warmup (16 months, no
    zero-filling); next-day-open execution via the library's single-shift
    convention; BIL cash.
  - Validation: report (1996->2017, 11 price indexes, Wind):
      global sync   7.32% CAGR / 8.75% vol / -26.62% MaxDD / Sharpe 0.8359
      equal-weight  4.73% / 13.81% / -54.27% / 0.3428 (benchmark)
      risk parity   4.37% / 12.96% / -51.78% / 0.3375
      unified signal on SPX: 6.61% / 12.01% / -30.03% / 0.5502
        vs SPX 6.53% / 19.42% / -56.78% / 0.3364
    The per-index YoY rule transcription above was VERIFIED against the
    report's full text (p.24: "An > mean(An-1, An-2, An-3)时开仓，反之平仓").
    Ours (10-ETF total-return universe, 2007-05-30->2026-10-12, BIL cash,
    fresh Yahoo download Oct 12 2026 -- see data caveat below):
      huatai_sync      5.75% / 0.50 / -22.13% (risk-on 131/250 months)
      huatai_sync_spy  7.36% / 0.71 / -17.00%
      EW10 benchmark on our window: 8.74% / 0.43 / -58.36%
    Windows and universes differ, so this is a mechanism check, not a
    number match -- and the signature holds: Sharpe 0.50 vs 0.43,
    MaxDD -22.1% vs -58.4% (paper: -26.62% vs -54.27%). The breadth
    filter quarters the global drawdown at a ~3pp CAGR cost on this
    US-bull-market-heavy window (paper's 1996-2017 window: no CAGR
    cost). Breadth reaches 10/10 and 0/10 -- the vote really does detect
    synchronized regimes.
  - DATA CAVEAT (Oct 12 2026): the library's data/taa_prices.csv had
    EWH/EWU/EWQ/EWA/DIA truncated at 2001-01-17 (bad Yahoo merge while
    run_all_strategies.py was refreshing the cache). With those columns
    dead, breadth can never reach 5 on recent data and the strategy
    degenerates to 100% BIL. The numbers above use a fresh direct Yahoo
    pull (/tmp/huatai_etf.csv -- ephemeral; re-pull if reproducing).
    Do NOT trust huatai_sync results computed from the truncated panel.

ALGORITHM INTUITION:
  Global equity markets share a ~42-month cycle component (the report's
  cycle research) and their log YoY series move in sync; the YoY series
  also slightly leads the price level (cross-correlation peaks with YoY
  leading). A single market's timing signal is noisy and parameter-fragile
  (the report shows MA/MACD/turtle parameters don't transfer across the 11
  indexes), but requiring breadth -- 5+ of 10 markets agreeing -- turns 10
  weak noisy signals into one robust regime vote. When the world agrees
  it's an uptrend, own everything equally; when it doesn't, hide in cash.
  The bet is on commonality of the global equity cycle, not on any single
  market's trend.

WHEN IT WORKS:
  Synchronized global bull/bear phases (2003-07, 2009-19, 2020-21): breadth
  confirms quickly, the strategy rides the common up-leg at full weight and
  exits before the synchronized drawdown. Any episode where most markets
  trend together -- the signal's confirmation logic is exactly a
  cross-market trend filter.
WHEN IT DOESN'T:
  Divergent markets (one region booms while others flatline): breadth never
  reaches 5, the strategy sits in cash and misses the lone bull market
  (e.g. a US-only rally with weak Asia/Europe). Whipsaw at turning points:
  YoY-vs-its-3m-mean flips late on V-shaped shocks (Mar 2020: YoY still
  positive into the crash, then negative through the rebound). Single-index
  YoY timing alone is weak -- the report itself shows SPX YoY timing
  2.89% vs 6.53% buy-and-hold; the breadth vote is the whole edge.

PAPER-UNIQUE ITEMS:
  - The timing primitive is momentum-of-YoY: A_n = log YoY, bullish when
    A_n > mean(A_{n-1}, A_{n-2}, A_{n-3}). Not price-vs-MA (that's the
    report's rejected baseline); not 12-1 momentum. The YoY transform is
    doing the cycle detrending.
  - The breadth rule (>=5 of 11 bullish -> equal-weight everything) with
    NO relative timing between indexes ("放弃各指数之间的相对择时").
    Deliberately anti-stock-picking: confirmation across markets, then
    naive equal weight.
  - The unified signal reused as a single-index timer (section 4): the same
    global vote times each index individually, beating every index on
    Sharpe with lower vol/DD (even Nikkei, negative over the window).
  - Reported 20y (1996-2017): 7.32%/0.8359/-26.62% vs EW 4.73%/0.3428/
    -54.27% and risk parity 4.37%/0.3375/-51.78%.

DRAWDOWN ANATOMY (all [observed], 10-ETF universe, 2007-05->2026-10,
fresh Yahoo panel):
  - huatai_sync: Apr 2015 - Jan 2016: -22.1% (recovered Oct 2017). Cause:
    divergent-markets grind (2015-16 China/EM bear while US/Europe flat).
    Mechanism: breadth oscillated around the 5-vote threshold, whipsawing
    between EW10 and cash instead of committing defensively -- the failure
    mode the report warns about (no synchronized trend to confirm).
  - huatai_sync: Jul 2023 - Sep 2024: -14.1% (recovered Jun 2025). Cause:
    2023-24 divergence (US mega-cap rally, weak Asia/Europe). Mechanism:
    breadth stayed below 5 through a US-led rally the EW10 rode -- the
    anti-divergence cost of the breadth rule.
  - huatai_sync_spy: Apr 2015 - Jan 2016: -17.0% (recovered Oct 2017).
    Cause: 2015-16 divergence again.
  - huatai_sync_spy: Jul 2007 - Mar 2009: -15.4% (recovered Jun 2009).
    Cause: GFC. Mechanism: global breadth vote went defensive early enough
    to dodge most of the -56% SPX drawdown -- the strategy working as
    designed.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: research/china_hunt_20261012.md (validation table
    vs report tables p.28/p.30/p.35)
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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DIA",
        "EWA",
        "EWG",
        "EWH",
        "EWJ",
        "EWQ",
        "EWU",
        "FXI",
        "QQQ",
        "SPY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ---------------------------------------------------------------------------
# Report spec constants (Huatai 2017-06-13)
# ---------------------------------------------------------------------------
# 11 report indexes -> 10 US-listed ETF proxies. 深证成指 (Shenzhen
# Component) has no US-listed ETF in the library price file, so it is
# omitted and the report's absolute breadth threshold (>=5) is kept.
UNIVERSE = [
    "FXI",  # 上证综指 (SSE Composite) proxy: China large-cap
    "EWH",  # 恒生指数 (Hang Seng)
    "SPY",  # 标普500 (S&P 500)
    "DIA",  # 道琼斯工业 (DJIA)
    "QQQ",  # 纳斯达克 (Nasdaq)
    "EWJ",  # 日经225 (Nikkei 225)
    "EWU",  # 富时100 (FTSE 100)
    "EWQ",  # 法国CAC40 (CAC 40)
    "EWG",  # 德国DAX (DAX)
    "EWA",  # 澳洲标普 (S&P/ASX)
]
CASH = "BIL"
YOY = 12  # log YoY lookback, months (对数同比)
MA_WIN = 3  # signal: A_n > mean(A_{n-1..n-3})
BULL_MIN = 5  # >=5 bullish of 10 -> risk-on (report: 5 of 11)
SINGLE = "SPY"  # unified-signal single-index mode target


def _last_tradable_day_index(daily_index):
    """Last tradable day of each calendar month present in a daily index."""
    td = daily_index.to_series().groupby(daily_index.to_period("M")).tail(1).index
    return td


class HuataiSyncTiming(Algo):
    """Huatai (2017) global synchronized YoY-breadth timing."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="huatai_sync", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Both modes declare the full 10-ETF signal universe: the breadth
        # vote needs all 10 indexes even in the SPY-only trading mode
        # (huatai_sync_spy). The runner passes self.tickers as the price
        # panel; declaring only [SPY, BIL] for the spy mode starved
        # _breadth() of its inputs (KeyError, Oct 12 2026 fix).
        self.tickers = list(UNIVERSE) + [CASH]
        if mode not in ("huatai_sync", "huatai_sync_spy"):
            raise ValueError(f"Unknown HuataiSyncTiming mode: {mode}")
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="huatai_sync", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown HuataiSyncTiming mode: {mode}")
        return cls(mode=mode, **kwargs)

    # ------------------------------------------------------------------
    # Monthly YoY-breadth signal (report p.24): A_n = ln(P_n/P_{n-12});
    # bullish iff A_n > mean(A_{n-1}, A_{n-2}, A_{n-3})
    # ------------------------------------------------------------------
    def _breadth(self, prices_daily):
        px = prices_daily[UNIVERSE].copy()
        td = _last_tradable_day_index(px.index)
        px_m = px.loc[td].ffill()
        a = np.log(px_m / px_m.shift(YOY))
        a_ma = a.shift(1).rolling(MA_WIN).mean()
        sig = (a > a_ma).astype(float)
        sig = sig.where(a.notna() & a_ma.notna(), np.nan)
        breadth = sig.sum(axis=1)  # NaN where any index lacks signal
        breadth = breadth.where(sig.notna().all(axis=1))
        return breadth, px_m

    def _compute_monthly_weights(self, prices_daily):
        breadth, px_m = self._breadth(prices_daily)
        risk_on = (breadth >= BULL_MIN).fillna(False)
        first = breadth.first_valid_index()
        # No allocation before the first valid breadth reading (16m warmup:
        # 12m YoY + 3m MA + 1m shift). No zero-filling.
        B_m = pd.DataFrame(0.0, index=px_m.index, columns=self.tickers)
        if first is None:
            return B_m
        idx = B_m.index[B_m.index >= first]
        on = risk_on.loc[idx].values
        if self.mode == "huatai_sync":
            w = 1.0 / len(UNIVERSE)
            B_m.loc[idx, UNIVERSE] = on[:, None] * w
            B_m.loc[idx, CASH] = (~on).astype(float)
        else:  # huatai_sync_spy: unified signal -> SPY vs BIL
            B_m.loc[idx, SINGLE] = on.astype(float)
            B_m.loc[idx, CASH] = (~on).astype(float)
        return B_m

    def compute_valid_start_date(self, prices_daily):
        # ffill first: BIL (and some ETFs) start later than the panel;
        # plain dropna() on rows emptied the frame -> IndexError (Oct 12
        # 2026 fix). Leading NaNs (pre-inception) are still dropped.
        px = prices_daily[self.tickers].ffill().dropna()
        if len(px) == 0:
            raise ValueError(f"HuataiSyncTiming: no overlapping valid prices for {self.tickers}")
        return px.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:, self.tickers].sort_index()
        px = px.dropna(how="all")
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] = target weights decided at close t;
        # the runner/library consumer applies the single execution shift.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {
    "huatai_sync": HuataiSyncTiming,  # 10-ETF sync: >=5 bullish -> EW 10; else BIL
    "huatai_sync_spy": HuataiSyncTiming,  # unified breadth signal -> SPY vs BIL
}


def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    print("=" * 72)
    print("HUATAI GLOBAL SYNCHRONIZED TIMING (Lin Xiaoming et al., 2017-06-13)")
    print("Report (1996-2017, 11 indexes): sync 7.32%/Sharpe 0.8359/DD -26.62%")
    print("  vs EW 4.73%/0.3428/-54.27%; unified signal on SPX 6.61%/0.5502.")
    print("Ours: 10-ETF proxies, monthly, >=5/10 bullish -> EW10 else BIL.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = HuataiSyncTiming.from_registry(mode)
        res = algo.run(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + port).cumprod()
        stats = compute_stats(eq)
        n_on = (
            int((res.B[algo.tickers[0]] > 0).sum())
            if mode == "huatai_sync_spy"
            else int((res.B[UNIVERSE].sum(axis=1) > 0.5).sum())
        )
        print(f"\n--- {mode} ---")
        print(f"  traded {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  MaxDD {stats['MaxDD']:.2%}")
        print(f"  days risk-on: {n_on} / {len(res.B)} ({n_on / len(res.B):.1%})")


if __name__ == "__main__":
    main()
