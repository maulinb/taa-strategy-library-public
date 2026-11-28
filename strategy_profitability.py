#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Profitability Retrospective — Novy-Marx & Medhat (2025).

SOURCE:
  - Paper: Novy-Marx, R. & Medhat, M. (2025), "Profitability Retrospective",
    NBER Working Paper 33601.
  - URL: https://www.nber.org/papers/w33601
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's core
    finding. The paper revisits profitability measures and finds that
    (Gross Profit + R&D) / Total Assets dominates plain Gross Profit /
    Assets as a predictor of returns. R&D is capitalized (added back to
    profits) rather than expensed.
  - What we implemented: Annual sorts of S&P 500 members on profitability.
    Three modes: (1) opinc_assets: plain Operating Income / Total Assets
    (the baseline profitability measure); (2) oird_assets: (Operating
    Income + R&D) / Total Assets (the paper's preferred measure — R&D
    add-back corrects accounting conservatism); (3) oird_ls:
    long-short (top quintile - bottom quintile) on the OI+R&D measure.
    Top quintile long-only, equal weight, annual June rebalance (Fama-
    French timing), next-open execution.
  - Deviations: (1) paper uses CRSP/Compustat universe; we use PIT S&P 500
    (large-cap only, survivorship-controlled via investable_universe);
    (2) paper's R&D capitalization uses a more complex amortization; we
    use the simple add-back (OI+R&D), which the paper shows captures most
    of the improvement; (3) annual June rebalance matches Fama-French;
    (4) price panel is unadjusted (dividends missing ~1.5-2pp/yr);
    (5) MEASURE PROXY (disclosed Nov 2026): the annual PIT cache
    (data/fundamentals_pit_annual.csv) carries no operatingIncome field,
    so both measures are computed on NET INCOME — opinc_assets sorts on
    NI / Assets and the oird modes on (NI + R&D) / Assets — as proxies
    for the Operating Income measures named above. Net income is after
    interest and taxes, so sort levels differ from a true OI sort; the
    R&D add-back comparison (the paper's core test) is preserved. This
    was previously disclosed only in a code comment in _load_fund().
    NOTE (2026-10-11): initial build used (GP+R&D)/Assets, which is
    wrong — R&D sits below the gross-profit line, so adding it to GP
    double-counts. Corrected to (OI+R&D)/Assets.
  - Validation: paper reports the GP+R&D measure generates significant
    alpha over the plain GP measure. Our measured numbers by __main__.

ALGORITHM INTUITION:
  Profitable firms earn higher returns — but accounting understates the
  profitability of R&D-intensive firms (tech, pharma) because R&D is
  expensed immediately rather than capitalized as an investment. Adding
  R&D back to gross profit corrects this distortion, revealing the true
  economic profitability of innovation-heavy companies. The market
  underprices this corrected profitability, creating the anomaly.

WHEN IT WORKS:
  Periods when R&D-intensive sectors (tech, biotech) are undervalued
  relative to their true profitability. The measure shines in
  innovation-driven markets where accounting conservatism is most
  distorting.

WHEN IT DOESN'T:
  Value-driven markets where cheap, low-R&D firms (utilities, banks)
  outperform. The R&D adjustment adds little in sectors with minimal
  R&D spending. Also: the large-cap S&P 500 universe is less
  mispriced than small caps, dampening the anomaly.

PAPER-UNIQUE ITEMS:
  - (GP+R&D)/Assets vs plain GP/Assets — the paper's core contribution
    is showing the R&D add-back dominates.
  - Annual June rebalance (Fama-French convention).
  - Quintile sorts (not deciles — appropriate for the smaller S&P 500
    universe vs CRSP).
  - R&D field backfilled 2026-10-11 via FMP (data/pull_rnd_field.py);
    99.3% match rate on the PIT annual cache.

DRAWDOWN ANATOMY:
  - First full run (2015-06-30 -> 2026-10-09, 2026-10-12): opinc_assets
    -4.94% CAGR / -0.10 Sharpe / -55.28% MaxDD; oird_assets -2.94% /
    -0.01 / -48.67%; oird_ls -1.13% / -0.06 / -32.12%. Negative across
    all three modes. The screen is drawn from a sparse PIT subset (~75
    names pass the filters per rebalance vs ~500 S&P 500 members;
    fundamentals_pit_annual.csv covers only 330 symbols), so each
    "quintile" is a concentrated 13-15 stock portfolio, not a broad
    factor — single-name risk dominates.
    [observed]
  - Re-run (2015-06-30 -> 2026-10-09, 2026-10-18): opinc_assets 11.36%
    CAGR / 0.61 Sharpe / -34.13% MaxDD; oird_assets 14.06% / 0.74 /
    -32.17%; oird_ls 3.48% / 0.51 / -20.14%. All three modes positive.
    The PIT coverage gap behind the 2026-10-12 print is closed
    (fundamentals_pit_annual.csv now covers 909 symbols vs 330), and the
    PR-#53 declare-then-use panel regression was fixed the same day
    (run() self-loads the candidate panel from the declared parquet
    source). The 2026-10-12 negative print is superseded: it was the
    data-coverage artifact flagged above, not a verdict on the measure.
    [observed]
  - Lesson: the economics cannot be judged until the PIT coverage gap is
    closed; treat the current numbers as a data-coverage artifact, not a
    verdict on the Novy-Marx & Medhat measure. Expected failure modes
    once coverage is fixed: sharp value rallies (unprofitable "junk"
    rallies) and tech busts (R&D-heavy names collapse).
    [inferred]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "profitability")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/profitability_validation.csv (written by __main__)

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

import ast
import logging
import os
import sys

import numpy as np
import pandas as pd

from trading_calendar import month_end

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache
from taa_common.metrics import perf_stats

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Screen candidates come from the PIT OHLCV panel; the only common-panel
# ticker needed is the SHY cash leg.
DATA_SOURCES = {
    "yahoo": ["SHY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["fundamentals_pit_annual.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PIT_FUND = os.path.join(DATA, "fundamentals_pit_annual.csv")
OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")

_PANEL_TICKERS = None


def _panel_tickers():
    """Ticker list of the PIT S&P 500 OHLCV panel (cheap schema-only read).

    Used for runner ticker discovery: the screen can pick any S&P 500
    member, so the price panel must contain every candidate.
    """
    global _PANEL_TICKERS
    if _PANEL_TICKERS is None:
        import pyarrow.parquet as pq

        tickers = set()
        for name in pq.read_schema(OHLCV).names:
            try:
                field, ticker = ast.literal_eval(name)
            except Exception as _e:
                logging.getLogger(__name__).warning(
                    "strategy_profitability.py:138 swallowed %s: %s", type(_e).__name__, _e
                )
                continue
            if field == "Close":
                tickers.add(ticker)
        _PANEL_TICKERS = sorted(tickers)
    return _PANEL_TICKERS


_panel_cache = {}


def _load_panel():
    """Full PIT S&P 500 daily Close panel (self-loaded, memoized).

    Post-PR-#53 (declare-then-use) the runner filters the price panel to
    the declared yahoo/fmp names (SHY only here), so run() loads its own
    candidate panel from the declared parquet source instead of relying on
    the runner's panel. Mirrors strategy_52wkhigh._load_panel().
    """
    if "closes" not in _panel_cache:
        px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
        if isinstance(px.columns, pd.MultiIndex):
            closes = px["Close"].astype(float)
        else:
            closes = px.astype(float)
        _panel_cache["closes"] = closes
    return _panel_cache["closes"]


PROFIT_MODE_REGISTRY = {
    "opinc_assets": {
        "label": "Novy-Marx & Medhat (2025): Operating Income / Assets, top quintile (computed as Net Income / Assets — see SOURCE deviation 5)",
        "tickers": {"cash": "SHY"},
        "measure": "oi",
        "long_short": False,
        "citation": ("Novy-Marx & Medhat (2025), NBER 33601. Baseline: OI/Assets profitability sort."),
    },
    "oird_assets": {
        "label": "Novy-Marx & Medhat (2025): (OI+R&D) / Assets, top quintile (computed as (Net Income + R&D) / Assets — see SOURCE deviation 5)",
        "tickers": {"cash": "SHY"},
        "measure": "oird",
        "long_short": False,
        "citation": ("Novy-Marx & Medhat (2025), NBER 33601. Preferred: (OI+R&D)/Assets dominates plain OI/Assets."),
    },
    "oird_ls": {
        "label": "Novy-Marx & Medhat (2025): (OI+R&D)/Assets long-short quintiles (computed on Net Income — see SOURCE deviation 5)",
        "tickers": {"cash": "SHY"},
        "measure": "oird",
        "long_short": True,
        "citation": ("Novy-Marx & Medhat (2025), NBER 33601. Long-short version."),
    },
}
MODE_REGISTRY = PROFIT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ProfitabilityScreen": ["opinc_assets", "oird_assets", "oird_ls"]}


class ProfitabilityScreen(Algo):
    """Novy-Marx & Medhat (2025) profitability sorts."""

    PRICE_TYPE = "absolute"
    # This strategy manages its own PIT universe via investable_universe.members_on();
    # the runner must NOT apply the common-valid-period dropna(how="any") filter.
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ProfitabilityScreen":
        key = mode.lower()
        if key not in PROFIT_MODE_REGISTRY:
            raise ValueError(f"Unknown profitability mode: {mode}")
        cfg = PROFIT_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ProfitabilityScreen(
            tickers=tickers,
            mode=key,
            measure=kwargs.pop("measure", cfg["measure"]),
            long_short=kwargs.pop("long_short", cfg["long_short"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="oird_assets", measure="oird", long_short=False, **kwargs):
        super().__init__(min_history_months=15, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.measure = measure
        self.long_short = long_short
        self.cash = self.tickers["cash"]
        # The screen can pick any S&P 500 member; self.investable documents
        # the full candidate universe for ticker discovery (run() self-loads
        # the panel — post-PR-#53 the runner only passes declared names).
        self.investable = _panel_tickers() + [self.cash]
        self._picks = {}

    def required_tickers(self):
        """Full candidate panel + cash leg.

        NOTE (post-PR-#53 declare-then-use): the runner filters the price
        panel to the declared yahoo/fmp names (SHY only), so these candidate
        tickers are NOT unioned into the runner panel. run() self-loads the
        candidate panel from the declared parquet source instead; this list
        only documents the candidate universe for discovery/diagnostics.
        """
        return list(self.investable)

    def _load_fund(self):
        df = pd.read_csv(ensure_cache(os.path.basename(PIT_FUND)))
        # Pivot: each (symbol, date, fyear) has separate rows per stmt type.
        # Merge income-statement (netIncome, R&D) with balance-sheet (totalAssets).
        # NOTE: Annual cache lacks operatingIncome; we use (Net Income + R&D)/Assets.
        # Net income is after ALL expenses incl. R&D, so the add-back is valid.
        # This NI-for-OI proxy is disclosed in the docstring (SOURCE deviation 5).
        # (GP+R&D) would double-count since R&D sits below the GP line.
        df["netIncome"] = pd.to_numeric(df["netIncome"], errors="coerce")
        df["researchAndDevelopmentExpenses"] = pd.to_numeric(
            df["researchAndDevelopmentExpenses"], errors="coerce"
        ).fillna(0.0)
        df["totalAssets"] = pd.to_numeric(df["totalAssets"], errors="coerce")
        df["fyear"] = pd.to_numeric(df["fiscalYear"], errors="coerce")
        inc = (
            df[df["stmt"] == "income-statement"]
            .sort_values("date")
            .dropna(subset=["netIncome"])
            .drop_duplicates(["symbol", "fyear"], keep="last")[
                ["symbol", "fyear", "netIncome", "researchAndDevelopmentExpenses"]
            ]
        )
        bal = (
            df[df["stmt"] == "balance-sheet-statement"]
            .sort_values("date")
            .dropna(subset=["totalAssets"])
            .drop_duplicates(["symbol", "fyear"], keep="last")[["symbol", "fyear", "totalAssets"]]
        )
        merged = inc.merge(bal, on=["symbol", "fyear"], how="inner")
        if merged.empty:
            raise RuntimeError(
                f"[profitability] {PIT_FUND} has no usable netIncome/"
                "totalAssets rows; rebuild with "
                "data/build_fundamentals_pit_annual.py"
            )
        return merged

    def _screen(self, fund, members, fyear):
        f = fund[(fund["fyear"] == fyear) & (fund["symbol"].isin(members))]
        f = f.dropna(subset=["netIncome", "totalAssets"])
        f = f[f["totalAssets"] > 0]
        if len(f) < 20:
            return [], []
        if self.measure == "oird":
            f = f.copy()
            # (Net Income + R&D) / Assets — R&D add-back corrects
            # accounting conservatism for innovation-heavy firms
            f["score"] = (f["netIncome"] + f["researchAndDevelopmentExpenses"]) / f["totalAssets"]
        else:
            f = f.copy()
            f["score"] = f["netIncome"] / f["totalAssets"]
        f = f.dropna(subset=["score"])
        # Sanity filter: profitability ratios outside [-0.5, 1.0] are data errors
        f = f[(f["score"] >= -0.5) & (f["score"] <= 1.0)]
        if len(f) < 20:
            return [], []
        f = f.sort_values("score", ascending=False)
        n = len(f)
        n_q = max(5, n // 5)
        longs = list(f.head(n_q)["symbol"].unique())
        shorts = list(f.tail(n_q)["symbol"].unique()) if self.long_short else []
        return longs, shorts

    def run(self, prices, initial_wealth=10000.0):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        prices: daily close-price panel (flat ticker columns, as passed by
        the runner; a MultiIndex OHLCV frame also works). Post-PR-#53 the
        runner filters the panel to the declared yahoo/fmp names (SHY cash
        leg only), so the S&P 500 candidate panel is self-loaded from the
        declared parquet source (see _load_panel()).
        """
        # Declare-then-use (PR #53): the panel passed in holds only the SHY
        # cash leg. Self-load the ~909-ticker PIT candidate panel and attach
        # the cash leg from the runner panel.
        panel = _load_panel()
        if self.cash not in prices.columns:
            raise RuntimeError(f"[profitability:{self.mode}] cash leg {self.cash} missing from the runner panel")
        closes = panel.join(prices[[self.cash]].reindex(panel.index))
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        months = months[months >= "2015-01-31"]
        fund = self._load_fund()

        all_tickers = sorted(set(closes.columns) - {self.cash})
        cols = all_tickers + [self.cash]
        B = pd.DataFrame(np.nan, index=months, columns=cols)
        self.investable = cols

        # Annual June rebalance (Fama-French)
        rdates = [d for d in months if d.month == 6]
        for rdate in rdates:
            fyear = rdate.year - 1
            try:
                members = set(members_on("sp500", rdate.date().isoformat()))
            except FileNotFoundError:
                continue
            longs, shorts = self._screen(fund, members, fyear)
            # Filter to tickers with price data
            longs = [t for t in longs if t in cols]
            shorts = [t for t in shorts if t in cols]
            if not longs:
                continue
            self._picks[rdate] = longs
            B.loc[rdate] = 0.0
            if self.long_short:
                # Dollar-neutral: longs sum to +0.5, shorts to -0.5, cash
                # 1.0 -> net 1.0 even when the long/short counts differ
                # after price-availability filtering.
                if not longs:
                    continue
                wl = 0.5 / len(longs)
                ws = -0.5 / len(shorts) if shorts else 0.0
                for t in longs:
                    B.loc[rdate, t] = wl
                for t in shorts:
                    B.loc[rdate, t] = ws
                B.loc[rdate, self.cash] = 1.0
            else:
                w = 1.0 / len(longs)
                for t in longs:
                    B.loc[rdate, t] = w

        if not self._picks:
            # QF-11: never report a silent 0.00% "pass". No rebalance picked
            # a single priced name (missing fundamentals, or a price panel
            # without the S&P 500 candidates).
            n_sp = len(set(cols) & set(fund["symbol"]))
            raise RuntimeError(
                f"[profitability:{self.mode}] no rebalance produced holdings "
                f"({len(rdates)} June rebalances; {n_sp} of {len(fund['symbol'].unique())} "
                "fundamentals symbols have prices in the panel passed in)"
            )
        # Forward-fill between rebalances
        B = B.ffill().fillna(0.0)
        # No weights before first rebalance
        first_r = next((d for d in rdates if d in self._picks), None)
        if first_r is not None:
            B.loc[B.index < first_r] = 0.0

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Use daily reindex with ffill for B
        B_d = B.reindex(closes.index, method="ffill").fillna(0.0)
        X_d = X_d.loc[B_d.index]

        # Start at first valid signal
        first_ok = B[B.sum(axis=1).abs() > 0].index.min()
        if pd.notna(first_ok):
            X_d = X_d.loc[X_d.index >= first_ok]
            B_d = B_d.loc[B_d.index >= first_ok]

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


def _stats(res):
    eq = res.equity
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    return s["CAGR"], s["Sharpe"], s["MaxDD"], s["Start"], s["End"]


if __name__ == "__main__":
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float)
    # run() requires the SHY cash leg in the passed panel (the runner
    # supplies it from its taa_prices panel). Attach SHY here so this
    # documented validation entry point works standalone.
    _taa = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    closes = closes.join(_taa["SHY"].reindex(closes.index), how="left")
    rows = []
    for mode in PROFIT_MODE_REGISTRY:
        print(f"Running {mode}...")
        algo = ProfitabilityScreen.from_registry(mode)
        res = algo.run(closes)
        cagr, sharpe, dd, d0, d1 = _stats(res)
        print(f"  {mode}: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={dd:.2%} [{d0} -> {d1}]")
        rows.append({"mode": mode, "cagr": cagr, "sharpe": sharpe, "maxdd": dd, "start": str(d0), "end": str(d1)})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "profitability_validation.csv"), index=False)
    print("wrote data/profitability_validation.csv")
