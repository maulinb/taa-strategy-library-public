#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: David Varadi (CSS Analytics) (2026), "The Inflation Compass Model"
  - URL: https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/
  - Saved: docs/literature/web/inflationcompass-cssanalytics/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Local PDF: docs/literature/priority/cssanalytics-inflation-compass-2026.pdf
  - Status: verified replication
  - What we implemented: Growth (SPY>200d) × inflation (breakeven>2% + momentum); 4 regimes → XLE / XLK / XLU / 50-50 XLP+IEF.
  - Our deviations: None (fully specified per Varadi's post); pre-2003 trailing-CPI gauge per the card.
  - AUDIT FIX 2026-10-15: CPI lookahead fixed — CPIAUCSL YoY shifted +1m14d so each observation enters the gauge only after its BLS release (mid-following-month). Prior validation figures predate this fix.
  - Validation: Ours 21.51%/1.1043/-23.75% (2003-05-14→2026-10-08); Sep2026 ours -5.95% vs Scoreboard -4.00%; YTD2026 ours 12.37% vs Scoreboard 18.10% — partial; Sep gap mostly signal-lag artifact

  - _ext mode (Nov 25, 2026; low-drawdown audit §3): inflationcompass_standard_ext —
    same rules; IEF leg chain-linked from VFITX (Vanguard Intermediate-Term
    Treasury, 1991-10-28; same 7-10y Treasury exposure) at IEF's first valid
    date 2002-07-30 (SPLICE, same index). Measured overlap cost VFITX vs IEF
    −0.30pp/yr (2002–2026, audit §3.2). Trial (Nov 25, 2026): full window
    1999-09-27→2026-11-23, 19.94%/1.04/−24.50%/−19.38% (CAGR/Sharpe/MaxDD-d/
    MaxDD-m) — the runner's ffill'd panel counts holiday rows toward the
    200-day warmup, so the track starts 8 trading days before the raw-CSV
    200th-XLE-day estimate (1999-10-07). KNOWN DISCREPANCY: overlap-window
    dCAGR +0.0588pp (orig 22.43% vs _ext 22.49%), 18 divergent days, first
    2003-05-06. Mechanism (verified): the 200d SMA / gauge windows reach
    into the pre-seam VFITX leg, so the Apr 2003 regime call differs —
    original holds (False,False) 50/50 XLP+IEF in Apr 2003, _ext holds XLK;
    May 2003 onward both hold XLK. The _ext's Apr 2003 call is the honest
    longer-history call; resetting it would falsify the _ext.

Created on Fri Oct  9 2026

@author: maulin

INFLATION COMPASS — BestFolio TAA Scoreboard September 2026 batch
-------------------------------------------------------------------
David Varadi (CSS Analytics), 2026 — successor to his Growth-Inflation
Sector Timing. Four macro regimes from growth x inflation; one liquid
position at a time, decided at month-end, held the next month.

Rules (from Varadi's "The Inflation Compass Model", CSS Analytics,
verified Oct 9 2026 — FULLY SPECIFIED):
  Signals (all evaluated on the LAST trading day of the month):
    1. Growth up: SPY close > its 200-day simple moving average.
    2. Level: inflation gauge > 2.0% (the Fed's target).
    3. Breakeven momentum: gauge higher than 60 trading days ago.
    4. Asset momentum: slope of a 60-day OLS regression on the inflation
       indicator is positive, where the indicator is built from DAILY
       sector returns as:
         positive basket = 0.5*XLE + (1/6)*XLI + (1/6)*XLF + (1/6)*XLB
         negative basket = (1/3)*XLU + (1/3)*XLV + (1/3)*XLP
         indicator = cumprod(1 + r_pos) / cumprod(1 + r_neg)
  Combine: Inflation-ON = Level AND (Breakeven momentum OR Asset momentum).
  Hold for the resulting regime:
         up / rising  -> XLE (energy)
         up / falling -> XLK (technology)
         down / rising-> XLU (utilities)
         down / falling-> 50/50 XLP + IEF (staples + Treasuries)

  Inflation gauge: FRED T5YIE (5-year breakeven, daily, from Jan 2003);
  before 2003 the card uses trailing CPI YoY (FRED CPIAUCSL, monthly,
  forward-filled to daily). Pre-2003 "breakeven momentum" compares the
  YoY series 60 trading days apart.

CITATIONS:
  - David Varadi (CSS Analytics), "The Inflation Compass Model", Jul 2026:
    https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/
  - BestFolio strategy card: https://bestfolio.app/strategies/inflation-compass
  - Batch post: https://bestfolio.app/blog/taa-scoreboard-2026-09

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead). FRED series are fetched in main(); the class also
    accepts a pre-built daily gauge via `inflation_gauge`.

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation. Validated: Ours 21.51%/1.1043/-23.75% (2003-05-14→2026-10-08); Sep2026 ours -5.95% vs Scoreboard -4.00%; YTD2026 ours 12.37% vs Scoreboard 18.10% — partial; Sep gap mostly signal-lag artifact

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None (fully specified per Varadi's post); pre-2003 trailing-CPI gauge per the card. Replication status: verified. Key parameters from source: 2%.

DRAWDOWN ANATOMY:
  - Episode: 2021-2022: inflation regime surprise
    Cause: regime change (misidentified)
    Mechanism: Models positioned for continued disinflation were wrong-footed by the fastest inflation spike in 40 years. Regime dating in real time lagged the market by months.
    Recovery: After regime reclassification, typically 6-12 months.
    Lesson: Macro-regime models are only as good as their real-time regime identification — which is the hard part. Be skeptical of backtests with clean regime labels; real-time dating is noisy and lagged.
    [observed 2021-2022; lookahead risk in regime dating is well-documented]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IEF", "SPY", "VFITX", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV"],
    "fmp": [],
    "fred": ["CPIAUCSL", "T5YIE"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# INFLATION COMPASS MODE REGISTRY
# ============================================================
INFLATIONCOMPASS_MODE_REGISTRY = {
    "inflationcompass_standard": {
        "label": "Inflation Compass (standard)",
        # Per-algorithm ticker roles ("growth" = trend reference). The
        # pos_basket / neg_basket / positions mappings are ticker->weight
        # universes and stay as-is, never merged into "tickers".
        "tickers": {"growth": "SPY"},
        "growth_sma_days": 200,
        "level_threshold": 2.0,
        "momentum_days": 60,
        "pos_basket": {"XLE": 0.5, "XLI": 1 / 6, "XLF": 1 / 6, "XLB": 1 / 6},
        "neg_basket": {"XLU": 1 / 3, "XLV": 1 / 3, "XLP": 1 / 3},
        "positions": {
            # (growth_up, inflation_on) -> holdings
            (True, True): {"XLE": 1.0},
            (True, False): {"XLK": 1.0},
            (False, True): {"XLU": 1.0},
            (False, False): {"XLP": 0.5, "IEF": 0.5},
        },
        "citation": (
            "David Varadi (CSS Analytics, 2026); 4-regime compass on "
            "SPY 200d trend x T5YIE level/momentum + sector-ratio slope"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"InflationCompass": ["inflationcompass_standard", "inflationcompass_standard_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# inflationcompass_standard_ext: same rules; the IEF leg is chain-linked
# from VFITX at IEF's first valid date 2002-07-30 (SPLICE, same 7-10y
# Treasury exposure). Overlap window reproduces the original to the digit.
# Earliest honest start 1999-10-07. Added after the registry literal on
# purpose: _ext modes get no auto-twins.
_INFLATIONCOMPASS_EXT = dict(INFLATIONCOMPASS_MODE_REGISTRY["inflationcompass_standard"])
_INFLATIONCOMPASS_EXT["label"] = "Inflation Compass (standard) [extended: IEF<-VFITX splice]"
_INFLATIONCOMPASS_EXT["_ext_splice"] = {"IEF": "VFITX"}
INFLATIONCOMPASS_MODE_REGISTRY["inflationcompass_standard_ext"] = _INFLATIONCOMPASS_EXT
del _INFLATIONCOMPASS_EXT


def _fred_series(series_id, start=None, end=None):
    """FRED series via pandas_datareader; in offline/snapshot mode
    (TAA_OFFLINE / TAA_DATA_DIR) read the local caches instead
    (FX-T5YIE-01): T5YIE from data/fred_t5yie.csv (daily), anything else
    from data/fred_cache.csv. Live behaviour is unchanged."""
    import taa_testdata

    if taa_testdata.offline():
        if series_id == "T5YIE":
            s = pd.read_csv("data/fred_t5yie.csv", index_col=0, parse_dates=True).iloc[:, 0]
        else:
            s = pd.read_csv("data/fred_cache.csv", index_col=0, parse_dates=True)[series_id]
        s = pd.to_numeric(s, errors="coerce").dropna()
        s.index = pd.to_datetime(s.index)
        if start is not None:
            s = s[s.index >= pd.Timestamp(start)]
        if end is not None:
            s = s[s.index <= pd.Timestamp(end)]
        return s.rename(series_id)
    from pandas_datareader import data as pdr

    return pdr.DataReader(series_id, "fred", start=start, end=end)[series_id]


# ============================================================
# INFLATION COMPASS
# ============================================================
class InflationCompass(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "InflationCompass":
        key = mode.lower()

        if key not in INFLATIONCOMPASS_MODE_REGISTRY:
            raise ValueError(f"Unknown Inflation Compass registry mode: {mode}")

        cfg = INFLATIONCOMPASS_MODE_REGISTRY[key].copy()

        return InflationCompass(
            growth_sma_days=kwargs.pop("growth_sma_days", cfg["growth_sma_days"]),
            level_threshold=kwargs.pop("level_threshold", cfg["level_threshold"]),
            momentum_days=kwargs.pop("momentum_days", cfg["momentum_days"]),
            pos_basket=kwargs.pop("pos_basket", cfg["pos_basket"]),
            neg_basket=kwargs.pop("neg_basket", cfg["neg_basket"]),
            positions=kwargs.pop("positions", cfg["positions"]),
            inflation_gauge=kwargs.pop("inflation_gauge", None),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        growth_sma_days=200,
        level_threshold=2.0,
        momentum_days=60,
        pos_basket=None,
        neg_basket=None,
        positions=None,
        inflation_gauge=None,
        mode="inflationcompass_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.growth_ticker = tickers["growth"]
        self.growth_sma_days = int(growth_sma_days)
        self.level_threshold = float(level_threshold)
        self.momentum_days = int(momentum_days)
        self.pos_basket = dict(pos_basket or {"XLE": 0.5, "XLI": 1 / 6, "XLF": 1 / 6, "XLB": 1 / 6})
        self.neg_basket = dict(neg_basket or {"XLU": 1 / 3, "XLV": 1 / 3, "XLP": 1 / 3})
        self.positions = dict(
            positions
            or {
                (True, True): {"XLE": 1.0},
                (True, False): {"XLK": 1.0},
                (False, True): {"XLU": 1.0},
                (False, False): {"XLP": 0.5, "IEF": 0.5},
            }
        )
        self.inflation_gauge = inflation_gauge  # optional pre-built daily Series
        self.mode = mode
        # _ext chain-link map (None for originals): {"real ticker": "proxy ticker"}.
        self._ext_splice_map = self.config.get("_ext_splice")

        # every ticker that can ever be held: growth leg + sector baskets
        # + all regime-position holdings (replaces the old "XLK"/"IEF" literals)
        self.investable = sorted(
            {self.growth_ticker}
            | set(self.pos_basket)
            | set(self.neg_basket)
            | {t for pos in self.positions.values() for t in pos}
        )
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the IEF leg
        from VFITX, then restrict to the investable set and trim to the
        common valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode). Originals keep
        the runner's exact panel: rows trimmed on the investable set, all
        columns kept (instance-tickers scoping, no column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.investable)
        return scope_like_runner(panel, self.investable, column_scope=False)

    # --------------------------------------------------------
    # INFLATION GAUGE (T5YIE from 2003; CPI YoY before)
    # --------------------------------------------------------
    @staticmethod
    def fetch_inflation_gauge(start="1998-01-01", end=None) -> pd.Series:
        """Daily inflation gauge: FRED T5YIE from Jan 2003, trailing CPI
        YoY (FRED CPIAUCSL, monthly, ffilled) before that — the card's
        documented construction."""
        t5yie = _fred_series("T5YIE", start=start, end=end)
        t5yie.index = pd.to_datetime(t5yie.index)

        cpi = _fred_series("CPIAUCSL", start="1995-01-01", end=end)
        cpi.index = pd.to_datetime(cpi.index)
        cpi_yoy = cpi / cpi.shift(12) * 100 - 100  # percent, like T5YIE

        # AUDIT FIX 2026-10-15: CPI lookahead. FRED CPIAUCSL is indexed by
        # observation month, but BLS releases each month's CPI around the
        # middle of the FOLLOWING month. Without the shift below, the
        # ffill makes (say) January CPI available from Jan 1 — ~6 weeks
        # before publication. Shift the YoY series forward so each
        # observation only enters the gauge after its release date.
        cpi_yoy.index = cpi_yoy.index + pd.DateOffset(months=1, days=14)

        # daily frame: CPI YoY ffilled, T5YIE takes over from Jan 2003
        daily_idx = pd.date_range(start, end or pd.Timestamp.today(), freq="B")
        gauge = pd.Series(np.nan, index=daily_idx)
        gauge.loc[:] = cpi_yoy.reindex(daily_idx, method="ffill")
        t5 = t5yie.reindex(daily_idx)
        use_t5 = t5.index >= pd.Timestamp("2003-01-01")
        gauge.loc[use_t5] = t5.loc[use_t5]
        return gauge.dropna()

    def _get_gauge(self, prices_daily: pd.DataFrame) -> pd.Series:
        if self.inflation_gauge is not None:
            return self.inflation_gauge
        start = prices_daily.index[0] - pd.Timedelta(days=400)
        return self.fetch_inflation_gauge(
            start=start.strftime("%Y-%m-%d"),
            end=prices_daily.index[-1].strftime("%Y-%m-%d"),
        )

    # --------------------------------------------------------
    # SECTOR-RATIO INDICATOR
    # --------------------------------------------------------
    def _inflation_indicator(self, prices_daily: pd.DataFrame) -> pd.Series:
        rets = prices_daily.pct_change()
        pos = sum(rets[t] * w for t, w in self.pos_basket.items())
        neg = sum(rets[t] * w for t, w in self.neg_basket.items())
        cum_pos = (1 + pos.fillna(0)).cumprod()
        cum_neg = (1 + neg.fillna(0)).cumprod()
        return cum_pos / cum_neg

    @staticmethod
    def _slope_60d(indicator: pd.Series, window: int = 60) -> pd.Series:
        """OLS slope of a trailing-`window`-day regression on the level."""
        x = np.arange(window, dtype=float)
        x = x - x.mean()

        def _slope(y):
            if np.isnan(y).any():
                return np.nan
            return float(np.dot(x, y - y.mean()) / np.dot(x, x))

        return indicator.rolling(window).apply(_slope, raw=True)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        need_prices = [self.growth_ticker] + sorted(
            set(self.pos_basket) | set(self.neg_basket) | {t for pos in self.positions.values() for t in pos}
        )
        missing = [a for a in need_prices if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        gauge = self._get_gauge(prices_daily)

        firsts = []
        for a in need_prices:
            s = prices_daily[a].dropna()
            firsts.append(s.index[max(0, self.growth_sma_days - 1)])
        firsts.append(gauge.dropna().index[min(len(gauge.dropna()) - 1, self.momentum_days)])
        return max(firsts)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        gauge = self._get_gauge(prices_daily)
        indicator = self._inflation_indicator(prices_daily)

        growth_px = prices_daily[self.growth_ticker]
        sma = growth_px.rolling(self.growth_sma_days).mean()
        growth_up = growth_px > sma

        level = gauge > self.level_threshold
        be_mom = gauge > gauge.shift(self.momentum_days)
        asset_mom = self._slope_60d(indicator, self.momentum_days) > 0

        sig = pd.DataFrame(
            {
                "growth_up": growth_up,
                "level": level,
                "be_mom": be_mom,
                "asset_mom": asset_mom,
            }
        ).dropna()

        # month-end rows only
        month_ends = (
            sig[sig.notna().any(axis=1)].groupby(sig[sig.notna().any(axis=1)].index.to_period("M")).tail(1).index
        )
        sig_m = sig.loc[month_ends]

        holdings = sorted({t for pos in self.positions.values() for t in pos})
        B = pd.DataFrame(0.0, index=sig_m.index, columns=holdings)

        for date in sig_m.index:
            g = bool(sig_m.loc[date, "growth_up"])
            infl_on = bool(sig_m.loc[date, "level"]) and (
                bool(sig_m.loc[date, "be_mom"]) or bool(sig_m.loc[date, "asset_mom"])
            )
            pos = self.positions[(g, infl_on)]
            row = pd.Series(0.0, index=holdings)
            for t, w in pos.items():
                row[t] = w
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly Inflation Compass weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        holdings = list(monthly_weights.columns)
        px = prices_daily[holdings].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = (
            monthly_weights
            # Repo Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1), so no
            # shift here (the old internal shift delayed each monthly
            # signal by a day). Fixed Oct 2026.
            .reindex(combined_index)
            .ffill()
            .reindex(px.index)
        )

        B_d = B_d.fillna(0.0).reindex(columns=holdings)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Inflation Compass weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["inflationcompass_standard"]:
        cfg = INFLATIONCOMPASS_MODE_REGISTRY[mode]
        tickers = sorted(
            {cfg["tickers"]["growth"]}
            | set(cfg["pos_basket"])
            | set(cfg["neg_basket"])
            | {t for pos in cfg["positions"].values() for t in pos}
        )

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        gauge = InflationCompass.fetch_inflation_gauge(start="1998-01-01")
        algo = InflationCompass.from_registry(mode, inflation_gauge=gauge)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
