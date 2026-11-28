#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Overnight / Intraday Leg Strategies
====================================

1. Yang & Zhang (2000). "Drift-Independent Volatility Estimation Based on
   High, Low, Open, and Close Prices." Journal of Business 73(3).
   Volatility estimator combining overnight (close-to-open), open-to-close
   and Rogers-Satchell terms; cited efficiency up to ~14x the classical
   close-to-close estimator (the paper's claim, not re-proven here).
   Implemented as _yang_zhang_vol() and used for volatility scaling in
   the yz_volmanaged mode (a Yang-Zhang analogue of the Moreira & Muir
   (2017) mode in strategy_volmanaged.py).

2. Heston, Korajczyk & Sadka (2010). "Intraday Patterns in the
   Cross-section of Stock Returns." Journal of Finance 65(4).
   NOTE: this paper is about *intraday* (same half-hour) return
   persistence, NOT overnight momentum as such. The overnight-momentum
   mode below is a sector-ETF adaptation inspired by the overnight /
   intraday decomposition literature (Lou, Polk & Skouras 2019), not a
   replication of Heston-Korajczyk-Sadka. Status marked accordingly.

3. Lou, Polk & Skouras (2019). "A Tug of War: Overnight Versus Intraday
   Expected Returns." Journal of Financial Economics 134(1).
   Overnight and intraday components each continue, but cross-period
   they reverse (the "tug of war"). Retained here as background for the
   leg decomposition; the associated fade mode was omitted (see below).

4. Haghani, Ragulin & Dewey (2024). "Night Moves: Is the Overnight Drift
   the Grandmother of All Market Anomalies?" Journal of Investment
   Management 22(2); SSRN 2022, DOI 10.2139/ssrn.4139328.
   2024 Harry M. Markowitz Award (presented 2025). The widely quoted
   "~38%/yr, t-stat ~17 since 1995" figure is for their *stock-level
   long-short* overnight portfolio before costs; at index level they
   report a much smaller effect (SPY overnight $1 -> $17.17 over ~30y
   vs intraday $1 -> $1.21, i.e. roughly 9-10%/yr unlevered overnight).
   The haghani_overnight mode here is the unlevered SPY overnight-only
   leg; we do NOT reproduce or claim 38%/yr. See PAPER_MAP_ADDITIONS.md.

5. Sector overnight (MDPI Risks 2026). "A Comparative Analysis of
   Overnight vs. Daytime Static and Momentum Strategies Across Sector
   ETFs." Risks 14, 84 (DOI 10.3390/risks14040084). Sector-by-sector
   overnight vs daytime comparisons (e.g. XLK overnight-dominant,
   growing $100 to roughly $3,165-$31,263 across its strategy grid,
   zero costs). Basis, with our own rule choices, for the sector modes.

Modes retained after the 2026-10-09 evidence screen:
  yz_volmanaged      - Yang-Zhang vol-managed SPY/BIL (target 20% vol,
                       cap 2x, monthly; M&M analogue with YZ vol).
  overnight_momentum - Sectors ranked by 21d compounded overnight
                       return, top-3 equal weight, overnight leg only,
                       rebalanced daily (signal at Close_t holds the
                       overnight leg into Open_{t+1}).
  haghani_overnight  - SPY overnight-only long (buy close, sell open).
  sector_overnight   - All sector ETFs, equal weight, overnight leg only.
  sector_overnight_top - Top-3 sectors by 63d overnight momentum,
                       overnight leg only, monthly rebalance.
  sector_overnight_ls  - Long top-3 / short bottom-3 sectors by 63d
                       overnight momentum, overnight leg only, monthly.
                       Borrow and shorting costs are NOT modelled, so
                       gross returns overstate any net result; MDPI finds
                       pure-short overnight strategies fail.

Omitted modes (2026-10-09 curation):
  tugofwar_fade      - omitted: -3.98% CAGR and -71.47% MaxDD gross in
                       the local 2005-2026 run, and worse at 2-5bp costs.
  spy_intraday_only  - omitted: a benchmark leg, not a retained strategy;
                       2.40% CAGR and -46.67% MaxDD in the same run.

Leg accounting (read before trusting any number):
  overnight leg t  = Open_t / Close_{t-1}   (position decided at Close_{t-1})
  intraday  leg t  = Close_t / Open_t       (position may use gap at Open_t)
  close-to-close   = Open/prevClose leg compounded with intraday leg.
Modes that earn a leg encode that leg's return as the X price relative
and align B[t] to the leg it earns, exactly as strategy_volume.py
aligns its shifted daily weights to close-to-close relatives.

SOURCE:
  - Paper/site: Multiple — see header: Yang & Zhang (2000, JoB) vol estimator; Heston, Korajczyk & Sadka (2010, JF) intraday patterns (background only); Lou, Polk & Skouras (2019, JFE) overnight/intraday tug-of-war (background); Haghani, Ragulin & Dewey (2024, JoIM) "Night Moves" overnight drift; MDPI Risks (2026) sector overnight vs daytime study
  - URL: n/a (see header citations)
  - Status: mixed — haghani_overnight is a direct leg implementation (unlevered SPY overnight only); overnight-momentum/sector modes are labeled adaptations inspired by the literature, not replications; tug-of-war fade and intraday-only benchmark omitted 2026-10-09 after evidence screen
  - What we implemented: Leg-decomposed strategies on OHLC data: yz_volmanaged (Yang-Zhang vol-targeted SPY/BIL, 20% target, 2x cap, monthly); overnight_momentum (sectors ranked by 21d compounded overnight return, top-3 EW, overnight leg only, daily); haghani_overnight (SPY overnight-only long); sector_overnight (all sectors EW, overnight only); sector_overnight_top (top-3 by 63d overnight momentum, monthly); sector_overnight_ls (long top-3/short bottom-3, monthly).
  - Our deviations: Rule choices (lookbacks, top-N, vol target) are ours; shorting costs NOT modeled (gross overstates net); flat-Close fallback when OHLC missing (results meaningless — warned).
  - Validation: Haghani index-level figure: SPY overnight $1 -> $17.17 over ~30y vs intraday $1 -> $1.21 (roughly 9-10%/yr unlevered overnight) — compare our haghani_overnight leg against that, not the 38%/yr stock-level L/S figure.
  - NOTE 2026-10-13: overnight_momentum mode no longer applies an internal .shift(1) (was skipping the first overnight leg after every daily signal under the runner's B.shift(1)). main() now uses B.shift(1).

ALGORITHM INTUITION:
  Bets that returns accrue unevenly across the trading day: the overnight drift anomaly (Haghani et al.) says most of the equity premium arrives while the market is closed. Holding only the overnight leg (buy close, sell open) harvests that drift while dodging intraday drawdowns. The momentum variants bet the overnight leg itself is persistent — sectors with strong overnight runs keep running overnight.

WHEN IT WORKS:
  When the overnight drift is intact — most of modern history for US large-cap: overnight compounding quietly beat buy-and-hold on a risk-adjusted basis. The vol-managed variant smooths the ride; sector momentum adds cross-sectional edge when overnight leadership persists.

WHEN IT DOESN'T:
  Gap risk cuts both ways: overnight holders take the full brunt of bad-news gaps (earnings, geopolitics, 2020's overnight crashes). Intraday-dominant regimes (strong daytime trends) leave overnight-only holders behind. Short legs (sector_overnight_ls) face unmodeled borrow costs — MDPI finds pure-short overnight strategies fail net of costs.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: all rule parameters (21d/63d lookbacks, top-3, 20% vol target) are our choices; no shorting/borrow costs modeled; HKS (2010) cited as background only (intraday patterns, not overnight momentum). Replication status: haghani_overnight = direct leg implementation; others = labeled adaptations. Key parameters from source: the overnight/intraday leg decomposition itself.

DRAWDOWN ANATOMY:
  - Episode: Overnight gap crashes (e.g., 2008, Mar 2020): overnight-only holders take gap losses with no intraday offset
    Cause: gap risk (bad news arrives overnight)
    Mechanism: The strategy is, by construction, always exposed to the open — every gap-down is fully realized, while gap-ups are the return engine. In crash months the asymmetry inverts violently.
    Recovery: With the drift's resumption; the vol-managed variant de-levers into stress.
    Lesson: Overnight drift is a premium for bearing gap risk — don't mistake the smooth backtest for safety. Size for the gap, not the average.
    [inferred from leg construction; needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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
import sys

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "SPY",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "YangZhang": (
        "Yang & Zhang (2000). Drift-Independent Volatility "
        "Estimation Based on High, Low, Open, and Close "
        "Prices. Journal of Business 73(3), 477-492. "
        "https://doi.org/10.1086/209650"
    ),
    "HestonKorajczykSadka": (
        "Heston, Korajczyk & Sadka (2010). Intraday "
        "Patterns in the Cross-section of Stock "
        "Returns. Journal of Finance 65(4), 1369-1407."
    ),
    "LouPolkSkouras": (
        "Lou, Polk & Skouras (2019). A Tug of War: "
        "Overnight Versus Intraday Expected Returns. "
        "Journal of Financial Economics 134(1), 192-213."
    ),
    "HaghaniRagulinDewey": (
        "Haghani, Ragulin & Dewey (2024). Night "
        "Moves: Is the Overnight Drift the "
        "Grandmother of All Market Anomalies? "
        "Journal of Investment Management 22(2), "
        "68-80. SSRN DOI 10.2139/ssrn.4139328."
    ),
    "SectorOvernightMDPI": (
        "A Comparative Analysis of Overnight vs. "
        "Daytime Static and Momentum Strategies "
        "Across Sector ETFs. Risks (MDPI) 2026, 14, 84. "
        "https://doi.org/10.3390/risks14040084"
    ),
    "MoreiraMuir": (
        "Moreira & Muir (2017). Volatility-Managed "
        "Portfolios. Journal of Finance 72(4). (scaling "
        "rule borrowed by yz_volmanaged)"
    ),
}

ASSUMPTIONS = [
    "A1: OHLCV from yfinance with auto_adjust=True applied consistently "
    "to O/H/L/C (never adjusted Close mixed with raw Open). Dividends "
    "and splits therefore sit inside the adjusted price path; the "
    "overnight/intraday split of a dividend is approximate.",
    "A2: Leg identity (1+overnight)*(1+intraday) = 1+close-to-close holds on the adjusted series used here.",
    "A3: Cash earns 0%. In leg modes a zero weight is cash; no BIL leg "
    "is manufactured (BIL appears only in yz_volmanaged). DECIDED "
    "2026-10-09 (round 2): pre-inception BIL weight (before 2007) also "
    "earns 0%, consistent with the repo CASH = flat 1.0 convention; "
    "samples are not truncated to BIL inception.",
    "A4: Borrow, shorting costs, market-on-open/close slippage and "
    "transaction costs are NOT modelled (fee = 0, as elsewhere in the "
    "library). This applies in particular to the retained short leg "
    "of sector_overnight_ls: its gross figures are upper bounds, not "
    "net expectations. Overnight modes trade every day: turnover is "
    "extreme.",
    "A5: Sector universe is the 11 Select Sector SPDRs; XLRE (2015) "
    "and XLC (2018) enter only when their data exists (no backfill).",
    "A6: Rankings use compounded overnight returns over 63 trading "
    "days, rebalanced monthly, following the library's monthly-signal "
    "convention (cf. strategy_volmanaged.py, strategy_volume.py). "
    "The source papers trade at higher frequency; this is a deviation.",
    "A7: If yfinance is unavailable, _get_ohlcv_data falls back to a "
    "flat OHLC frame built from Close (overnight legs = 0) with a "
    "printed warning, mirroring strategy_volume.py's synthetic-volume "
    "fallback. Results from that fallback are meaningless.",
]

SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU", "XLRE", "XLC"]

MODE_PARAMS = {
    "yz_volmanaged": {"tickers": ["SPY", "BIL"]},
    "overnight_momentum": {"tickers": SECTORS},
    "haghani_overnight": {"tickers": ["SPY"]},
    "sector_overnight": {"tickers": SECTORS},
    "sector_overnight_top": {"tickers": SECTORS},
    "sector_overnight_ls": {"tickers": SECTORS},
}

ANN = 252
YZ_WINDOW = 21  # Yang-Zhang estimation window (trading days)
MOM_WINDOW = 63  # overnight-momentum lookback (trading days)
TOP_N = 3  # sectors held in the top / long-short modes


def _yang_zhang_vol(ohlc, window=YZ_WINDOW):
    """Yang-Zhang (2000) annualized volatility from one ticker's OHLC.

    sigma2_YZ = var(overnight) + k*var(open-to-close)
                + (1-k) * mean(Rogers-Satchell),
    k = 0.34 / (1.34 + (n+1)/(n-1)), n = window. This is the single
    Yang-Zhang implementation for this file (no duplicate in a loader).
    """
    o, h, l, c = ohlc["Open"], ohlc["High"], ohlc["Low"], ohlc["Close"]
    prev_c = c.shift(1)
    log_o = np.log(o / prev_c)
    log_c = np.log(c / o)
    u = np.log(h / o)
    d = np.log(l / o)
    cc = np.log(c / o)
    rs = u * (u - cc) + d * (d - cc)
    var_o = log_o.rolling(window).var(ddof=1)
    var_c = log_c.rolling(window).var(ddof=1)
    rs_mean = rs.rolling(window).mean()
    n = float(window)
    k = 0.34 / (1.34 + (n + 1) / (n - 1))
    var_yz = (var_o + k * var_c + (1 - k) * rs_mean).clip(lower=0.0)
    return np.sqrt(var_yz) * np.sqrt(ANN)


class OvernightStrategy(Algo):
    """Overnight / intraday leg strategies (see file header)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="haghani_overnight", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="haghani_overnight", **kwargs):
        return cls(mode=mode, **kwargs)

    # ── data (mirrors strategy_volume.py::_get_volume_data) ──────────
    def _get_ohlcv_data(self, ticker):
        """Get OHLCV for one ticker; flat-Close fallback with warning."""
        try:
            data = yf.download(ticker, start="2005-01-01", auto_adjust=True, progress=False, threads=False)
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)
            data = data[["Open", "High", "Low", "Close", "Volume"]]
            if data.dropna(how="all").empty:
                raise ValueError("empty download")
            return data
        except Exception as _e:
            logging.getLogger(__name__).warning(
                "strategy_overnight.py:266 download swallowed %s: %s", type(_e).__name__, _e
            )
            return None

    def _get_ohlcv_panel(self, ohlcv=None, prices_daily=None):
        """Return {ticker: OHLCV DataFrame} for self.tickers.

        ohlcv may be a dict {ticker: DataFrame} (tests / runner) or a
        yfinance MultiIndex frame. Otherwise each ticker is fetched
        with _get_ohlcv_data, exactly as strategy_volume.py fetches
        volume inside the strategy file (no new shared loader).
        """
        panel = {}
        if isinstance(ohlcv, dict):
            panel = {t: ohlcv[t].copy() for t in self.tickers if t in ohlcv}
        elif isinstance(ohlcv, pd.DataFrame) and isinstance(ohlcv.columns, pd.MultiIndex):
            for t in self.tickers:
                try:
                    panel[t] = ohlcv.xs(t, axis=1, level=-1).copy()
                except KeyError:
                    pass
        for t in self.tickers:
            if t in panel and not panel[t].dropna(how="all").empty:
                continue
            data = self._get_ohlcv_data(t)
            if data is not None:
                panel[t] = data
            elif prices_daily is not None and t in prices_daily.columns:
                # Fallback (strategy_volume.py synthetic-fallback style):
                # flat OHLC from Close; overnight legs are 0. Warning.
                print(f"  Warning: no OHLCV for {t}, using Close-only fallback (overnight returns = 0)")
                close = prices_daily[t].dropna()
                panel[t] = pd.DataFrame(
                    {"Open": close, "High": close, "Low": close, "Close": close, "Volume": 0.0}, index=close.index
                )
            else:
                raise ValueError(f"No OHLCV available for {t}")
        for t in panel:
            panel[t] = panel[t].sort_index()
            panel[t] = panel[t][~panel[t].index.duplicated(keep="first")]
        return panel

    # ── leg builder ──────────────────────────────────────────────────
    @staticmethod
    def _legs(panel, tickers):
        """Overnight / intraday / close-to-close simple returns."""
        on, intra, close = {}, {}, {}
        for t in tickers:
            d = panel[t]
            prev_c = d["Close"].shift(1)
            on[t] = d["Open"] / prev_c - 1.0
            intra[t] = d["Close"] / d["Open"] - 1.0
            close[t] = d["Close"].pct_change(fill_method=None)
        idx = None
        for t in tickers:
            idx = panel[t].index if idx is None else idx.union(panel[t].index)
        idx = idx.sort_values()
        return (pd.DataFrame(on).reindex(idx), pd.DataFrame(intra).reindex(idx), pd.DataFrame(close).reindex(idx))

    def _monthly_to_daily(self, Bm, index):
        combined = Bm.index.union(index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(index).fillna(0.0)
        return B_d

    @staticmethod
    def _month_ends(index):
        s = pd.Series(index, index=index)
        return s.groupby(index.to_period("M")).tail(1).index

    # ── modes ────────────────────────────────────────────────────────
    def _yz_volmanaged(self, panel, close_ret):
        """Moreira-Muir scaling with Yang-Zhang vol instead of RV."""
        yz = _yang_zhang_vol(panel["SPY"])
        month_ends = self._month_ends(close_ret.index)
        Bm = pd.DataFrame(0.0, index=month_ends, columns=["SPY", "BIL"])
        target, cap = 0.20, 2.0
        for me in month_ends:
            v = yz.loc[me] if me in yz.index else np.nan
            lev = target / v if pd.notna(v) and v > 1e-6 else 0.0
            lev = float(np.clip(lev, 0.0, cap))
            Bm.loc[me, "SPY"] = lev
            Bm.loc[me, "BIL"] = max(0.0, 1.0 - lev)
        B_d = self._monthly_to_daily(Bm, close_ret.index)
        X_d = close_ret.add(1.0).fillna(1.0)
        return X_d, B_d, "close_to_close"

    def _ranked_overnight(self, on_ret, long_only_top=True):
        """Monthly weights from 63d compounded overnight momentum."""
        month_ends = self._month_ends(on_ret.index)
        cols = list(on_ret.columns)
        Bm = pd.DataFrame(0.0, index=month_ends, columns=cols)
        mom = (1.0 + on_ret.fillna(0.0)).rolling(MOM_WINDOW).apply(np.prod, raw=True) - 1.0
        for me in month_ends:
            row = mom.loc[me].dropna()
            if len(row) < 2 * TOP_N:
                continue
            ranked = row.sort_values(ascending=False)
            top = ranked.index[:TOP_N]
            if long_only_top:
                Bm.loc[me, top] = 1.0 / TOP_N
            else:
                bottom = ranked.index[-TOP_N:]
                Bm.loc[me, top] = 1.0 / TOP_N
                Bm.loc[me, bottom] = -1.0 / TOP_N
        return self._monthly_to_daily(Bm, on_ret.index)

    # ── main entry (strategy_volume.py run_daily_direct pattern) ─────
    def run_daily_direct(self, prices_daily=None, ohlcv=None, initial_wealth=1.0):
        panel = self._get_ohlcv_panel(ohlcv=ohlcv, prices_daily=prices_daily)
        tickers = [t for t in self.tickers if t in panel]
        on_ret, intra_ret, close_ret = self._legs(panel, tickers)

        if self.mode == "yz_volmanaged":
            X_d, B_d, leg = self._yz_volmanaged(panel, close_ret)
        elif self.mode == "overnight_momentum":
            # Daily version: 21d overnight momentum, top-3. Signal formed
            # at Close_t; Convention A keeps B decision-aligned (B[t] =
            # sig[t]) so the runner's B.shift(1) lets it earn the overnight
            # leg into Open_{t+1}. (An extra .shift(1) here would skip the
            # first overnight leg after every daily signal.)
            mom21 = (1.0 + on_ret.fillna(0.0)).rolling(21).apply(np.prod, raw=True) - 1.0
            sig = pd.DataFrame(0.0, index=on_ret.index, columns=on_ret.columns)
            ranked = mom21.rank(axis=1, ascending=False)
            sig[ranked <= TOP_N] = 1.0 / TOP_N
            sig = sig.where(mom21.notna().sum(axis=1) >= 2 * TOP_N, 0.0)
            B_d = sig.fillna(0.0)
            X_d = on_ret.add(1.0).fillna(1.0)[B_d.columns]
            leg = "overnight"
        elif self.mode == "sector_overnight_top":
            B_d = self._ranked_overnight(on_ret, long_only_top=True)
            X_d = on_ret.add(1.0).fillna(1.0)[B_d.columns]
            leg = "overnight"
        elif self.mode == "sector_overnight_ls":
            B_d = self._ranked_overnight(on_ret, long_only_top=False)
            X_d = on_ret.add(1.0).fillna(1.0)[B_d.columns]
            leg = "overnight"
        elif self.mode == "sector_overnight":
            # Equal weight over the sectors actually trading that day
            # (XLRE/XLC enter at inception, never backfilled - A5).
            avail = pd.DataFrame({t: panel[t]["Close"].reindex(on_ret.index).notna() for t in tickers})
            B_d = avail.div(avail.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
            X_d = on_ret.add(1.0).fillna(1.0)[tickers]
            leg = "overnight"
        elif self.mode == "haghani_overnight":
            B_d = pd.DataFrame(1.0, index=on_ret.index, columns=["SPY"])
            X_d = on_ret.add(1.0).fillna(1.0)[["SPY"]]
            leg = "overnight"
        else:
            raise ValueError(f"Unknown mode {self.mode}")

        # Restrict to dates where the panel actually has prices, and
        # trim the leading no-position stretch like the other files.
        valid = panel[tickers[0]]["Close"].reindex(X_d.index).notna()
        X_d, B_d = X_d.loc[valid], B_d.loc[valid]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.leg = leg
        res.overnight_ret = on_ret.reindex(X_d.index)
        res.intraday_ret = intra_ret.reindex(X_d.index)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Same thin wrapper as strategy_haa3.py: run() delegates to
        # run_daily_direct, so run_all_strategies.py's algo.run(sub)
        # works without any core change. S is the runner's Close frame;
        # OHLCV is fetched inside the file (strategy_volume.py style).
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: OvernightStrategy for k in MODE_PARAMS}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\nRunning {mode}...")
        px = yf.download(tickers, start="2010-01-01", auto_adjust=True, progress=False)
        close = px["Close"]
        if isinstance(close.columns, pd.MultiIndex):
            close.columns = close.columns.get_level_values(-1)
        algo = OvernightStrategy.from_registry(mode)
        try:
            res = algo.run_daily_direct(close.ffill())
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        # Runner convention: B is decision-aligned; shift(1) for next-day
        # execution (same-day would be a 1-day lookahead).
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
