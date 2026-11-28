#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Zarattini & Antonacci (Jun 2024), "A Century of Profitable Industry
    Trends", SSRN 4857230 — 2025 Dow Award.
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4857230
  - Replication status: labeled reconstruction — MONTHLY DUAL-MOMENTUM
    APPROXIMATION ONLY. The paper's actual system (per the SSRN abstract and
    the detailed methodology summary in Massaad et al. 2024, arXiv 2412.14361
    sec. 3) is a DAILY per-industry CTA trend system: Keltner/Donchian
    channel-breakout entries per industry, trailing-stop exits, volatility-
    scaled position sizing (weight = TargetVol / 14-day industry vol), 200%
    gross exposure cap, idle cash in 1-month T-bills. That daily system is NOT
    implemented here (exact channel parameters n/k and TargetVol were not
    recoverable; no daily French-48 panel locally; no public code exists).
  - What was implemented: long-only MONTHLY dual momentum — rank industries
    on trailing 12-month returns (relative momentum); hold the top-5
    industries whose 12m return also beats the T-bill (absolute-momentum
    gate); if none pass, hold cash. Applied to (a) the 48 French industries
    and (b) the 11 SPDR sector ETFs (paper's ETF replication used 31 SSGA
    sector ETFs over the last ~20 years; we use the 11 SPDR panel —
    documented substitution).
  - Deviations: 12-month formation window and top-5 count are OUR documented
    assumptions (the paper does not use 12m formation / top-5 selection at
    all — see above). T-bill series from FF monthly RF (1963-07 on);
    pre-1963 the absolute gate uses 0% (documented). 2 bps transaction
    costs applied.
  - Validation: Ours (labeled monthly approximation, 1927-07->2026-08):
    17.18% / 0.83 / -76.54% vs paper 18.2% / 1.39 / ~-33% (1926-2024).
    CAGR matches; our vol is far higher (22.4% vs 12.6%).
    FIX Oct 13 2026: Bm converted to Convention A (decision-date weights;
    was hold-during-m, which the runner's B.shift(1) held a month stale).
    Pre-fix numbers above are from the file's own (correct) backtest;
    the runner's library numbers were a month stale — re-run pending.
  - Forensic vol-gap investigation (Oct 2026, all hypotheses tested, none
    force-fit):
      * Window mismatch? NO — truncated to the paper's 1926-2024 window:
        17.21% / 22.35% / 0.83 / -76.54% (unchanged).
      * Equal-weight industries? NO — same rule on the EW panel:
        20.11% / 25.57% / 0.85 / -72.70% (vol WORSE). Paper uses VW.
      * Universe mismatch? NO — paper uses the French 48, same as here.
      * Sharpe convention? NO — 18.2/12.6 = 1.44 ~= 1.39 and
        17.18/22.4 = 0.77 ~= 0.83: same total-return/vol convention.
      * Construction mismatch? YES — the gap is structural. Monthly test
        holding ALL industries passing the 12m>T-bill gate (the paper's
        "each industry independently gated" at monthly frequency):
        14.15% / 16.66% / 0.88 / -38.19% — closes ~half the vol gap and
        lands MaxDD near the paper's ~-33%. Adding vol-targeting
        (inverse-12m-vol sizing, 12.6% portfolio vol target, 200% cap):
        13.13% / 15.27% / 0.89 / -33.65%. The remainder is the paper's
        DAILY timing (their system sits in cash ~47% of days; ours sits
        in cash ~2% of months) plus exact channel parameters — neither
        recoverable/testable with monthly data.
    Conclusion: the vol gap is a construction gap, not a window/universe/
    convention gap. This file stays as the monthly dual-momentum
    approximation; rebuilding the true daily CTA system needs daily data
    and the paper's exact parameters.

ALGORITHM INTUITION:
  Dual momentum on industries: relative momentum picks the leading industries
  (business-cycle winners keep winning for months), absolute momentum cuts
  equity exposure in downtrends by moving to cash when nothing beats T-bills.
  Porting Antonacci's GEM from asset classes to 48 industries gives finer
  cross-sectional dispersion to harvest while the trend filter handles the
  industry momentum crash problem.

WHEN IT WORKS:
  Persistent industry trends with occasional market-wide drawdowns — the
  relative leg harvests leadership rotation (energy 2003-08, tech 2020-21),
  the absolute gate steps aside in crashes (2008, 2022, Mar 2020).

WHEN IT DOESN'T:
  Choppy, range-bound markets where the gate whipsaws in and out of cash
  (2015-16, 2018): the strategy pays turnover without trend payoff. Also
  lags in V-recoveries because the absolute gate re-enters late.

PAPER-UNIQUE ITEMS:
  - Universe (a): 48 French industries, value-weighted, 1926 -> 2024 in paper
    (data/french_48_industry_vw.parquet; sentinel -99.99 -> missing).
  - Universe (b): 31 SSGA sector ETFs over ~20 years in paper -> substituted
    with the 11 SPDR panel (XLU XLP XLV XLK XLY XLI XLB XLC XLE XLF XLRE;
    data/sector_etf_prices_11.parquet; XLRE starts 2015 — ranked among
    available ETFs, min 6).
  - Rule: long-only dual momentum; relative momentum selects strongest
    industries; absolute momentum vs T-bill cuts equity exposure in downtrends.
  - Our parameters (ASSUMED, documented): 12-month formation; top-5 among
    gate-passers, equal-weight; cash if none pass; monthly rebalance,
    next-month execution; 2 bps costs.
  - T-bill: French FF monthly RF series (data/french_ff5_monthly.parquet,
    1963-07 -> 2026-08); pre-1963 gate = 0% (documented approximation).
  - Paper headline (1926-2024): 18.2% avg ann. return, 12.6% vol,
    Sharpe 1.39, maxDD ~-33% (drawdown reduced BY ~60% vs -84% passive —
    not -60% absolute), vs market 9.7%/17.1%/0.63; alpha 10.9%.
  - Paper's construction (NOT implemented here): daily per-industry CTA —
    Keltner/Donchian breakout entries, trailing-stop exits, vol-scaled
    sizing (TargetVol/14d vol), 200% gross cap, T-bill cash.
    (Massaad et al. 2024, arXiv 2412.14361 sec. 3; SSRN abstract.)
  - Replication status: labeled monthly dual-momentum approximation.

DRAWDOWN ANATOMY:
  - Episode: Aug 1929 - Feb 1933: -76.5% (peak-to-trough)
    Cause: Great Depression grinding bear.
    Mechanism: the 12-month formation gate re-enters on every bear-market
    rally (1930, 1931 bounces) because 12m industry returns turn positive
    relative to T-bills, then the portfolio rides the next leg down fully
    invested in the highest-beta winners. Dual momentum's absolute gate was
    designed for this, but a 12m window is slow to recognize a secular bear.
    [observed]
  - Episode: Oct 1987: -28.6% in a single month
    Cause: Black Monday flash crash.
    Mechanism: fully invested in momentum winners; the gate is monthly and
    cannot react intra-month. [observed]
  - Episode: Oct 2007 - Oct 2009 (ETF mode): -31.7%
    Cause: GFC; the gate moved to cash late as 12m industry returns stayed
    positive into mid-2008, then re-entered during the volatile 2009 recovery.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_A.csv (our result vs the
    source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD)
  - Strategy-specific: plots/strategy_sector_zarattini_<mode>.png dashboards

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and ~/workspace/sector_build/map_rows_A.csv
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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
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
    "parquet": [
        "french_48_industry_vw.parquet",
        "french_ff5_monthly.parquet",
        "sector_etf_prices_11.parquet",
    ],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_PATH = os.path.join(HERE, "data", "french_48_industry_vw.parquet")
ETF_PATH = os.path.join(HERE, "data", "sector_etf_prices_11.parquet")
FF5_PATH = os.path.join(HERE, "data", "french_ff5_monthly.parquet")

FORM_MONTHS = 12  # formation window — OUR ASSUMPTION (paper value not extracted)
N_SELECT = 5  # top-5 among gate passers — OUR ASSUMPTION
MIN_VALID = 6  # min ranked industries/ETFs to form a signal
COST_BPS = 0.0002  # 2 bps on traded value

SECTORS = ["XLU", "XLP", "XLV", "XLK", "XLY", "XLI", "XLB", "XLC", "XLE", "XLF", "XLRE"]

CITATIONS = {
    "Zarattini": (
        "Zarattini & Antonacci (2024), 'A Century of Profitable Industry Trends', SSRN 4857230. 2025 Dow Award."
    ),
}

ASSUMPTIONS = [
    "A1: 12-month formation window (paper's exact lookback not extracted).",
    "A2: hold top-5 industries passing the T-bill gate, equal-weight.",
    "A3: absolute-momentum gate vs T-bill (FF RF; 0% before 1963-07).",
    "A4: ETF replication on the 11 SPDR panel (paper used 31 SSGA ETFs).",
    "A5: 2 bps costs; monthly rebalance; next-month execution.",
]

MODE_REGISTRY = {
    "zarattini_dualmom": {
        "mode": "zarattini_dualmom",
        "tickers": {
            "universe": "French-48 VW industry panel (data/french_48_industry_vw.parquet)",
            "cash": "T-bill (FF RF series from 1963-07; 0% before, documented)",
        },
    },
    "zarattini_etf": {
        "mode": "zarattini_etf",
        "tickers": {
            "universe": "11 SPDR sector ETFs (XLU XLP XLV XLK XLY XLI XLB XLC XLE XLF XLRE)",
            "cash": "0% cash leg (no BIL series in shared data; documented)",
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ZarattiniDualMomentum": ["zarattini_dualmom", "zarattini_etf"]}

MODE_PARAMS = list(MODE_REGISTRY)


def load_french48_vw():
    rets_pct = pd.read_parquet(PANEL_PATH)
    return (rets_pct.replace(-99.99, np.nan) / 100.0).sort_index()


def load_ff_rf():
    ff = pd.read_parquet(FF5_PATH)
    return (ff["RF"] / 100.0).sort_index()


def load_etf_monthly():
    px = pd.read_parquet(ETF_PATH).sort_index()
    px_m = month_end(px[px.notna().any(axis=1)], "last")
    return px_m.pct_change()


from taa_common.metrics import monthly_stats_v3 as monthly_stats


class ZarattiniDualMomentum(Algo):
    """Zarattini & Antonacci (2024): dual-momentum industry trend-following.

    Modes:
      - "zarattini_dualmom": French 48 panel; top-5 passing the T-bill gate.
      - "zarattini_etf": 11 SPDR ETFs; same rule; cash leg earns 0%.
    """

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="zarattini_dualmom", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.universe_label = tickers["universe"]
        self.cash_role = tickers["cash"]
        self.mode = mode
        self._rets = None
        self._rf = None

    @classmethod
    def from_registry(cls, mode="zarattini_dualmom", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown Zarattini mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _load(self, prices_daily=None):
        if self._rets is None:
            if prices_daily is not None:
                self._rets = prices_daily
                self._rf = None
            elif self.mode == "zarattini_etf":
                self._rets = load_etf_monthly()
                self._rf = None
            else:
                self._rets = load_french48_vw()
                self._rf = load_ff_rf()
        return self._rets, self._rf

    def _monthly_weights(self, rets, rf):
        """Decision-month weights: B[m] = formation through m; gate vs
        T-bill (or 0%). Library Convention A: B[t] is the decision at
        close t; the runner/execution holds it from t+1 via B.shift(1).
        (Fixed Oct 2026: was hold-during-m at Bm[m] with formation at
        m-1, which the runner's shift then held a month stale.)"""
        cols = list(rets.columns)
        arr = rets.values
        n = len(rets)
        Bm = pd.DataFrame(0.0, index=rets.index, columns=cols)
        for m in range(FORM_MONTHS, n):
            f = m - 1
            window = arr[f - FORM_MONTHS + 1 : f + 1, :]
            valid = ~np.isnan(window).any(axis=0)
            if valid.sum() < MIN_VALID:
                continue
            cum = np.prod(1.0 + window[:, valid], axis=0) - 1.0
            gate = 0.0
            if rf is not None:
                fdate = rets.index[f]
                if fdate in rf.index:
                    gate = float(rf.loc[fdate])
            order = np.argsort(-cum)
            vcols = [cols[i] for i in np.flatnonzero(valid)]
            ranked = [(vcols[i], cum[i]) for i in order]
            passing = [s for s, c in ranked if c > gate][:N_SELECT]
            if not passing:
                continue  # 100% cash this month (zero equity weights)
            # Decision recorded at the formation month-end f (= m-1):
            # Bm[f] uses data through f and is held from f+1.
            Bm.iloc[f, [cols.index(s) for s in passing]] = 1.0 / len(passing)
        first = next((m for m in range(n) if Bm.iloc[m].abs().sum() > 1e-12), None)
        if first is None:
            return Bm.iloc[0:0]
        return Bm.iloc[first:]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        rets, rf = self._load(prices_daily=prices_daily)
        Bm = self._monthly_weights(rets, rf)
        r = rets.loc[Bm.index]
        # Bm[t] = decision at close t (formation through t); earns from t+1
        # via the single execution shift (Convention A).
        Bexec = Bm.shift(1)
        gross = (Bexec * r.fillna(0.0)).sum(axis=1)
        # Cash leg: FF RF for French mode (0% pre-1963); 0% for ETF mode.
        # w_cash aligned to the executed portfolio (Bexec).
        w_cash = 1.0 - Bexec.fillna(0.0).sum(axis=1)
        if rf is not None:
            rf_m = rf.reindex(Bm.index).fillna(0.0)
            gross = gross + w_cash * rf_m
        traded = Bexec.diff().abs().sum(axis=1).fillna(Bexec.abs().sum(axis=1))
        net = gross - COST_BPS * traded
        equity = initial_wealth * (1.0 + net).cumprod()
        X = (1.0 + r).fillna(1.0)
        res = AlgoResult(X, Bm, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Zarattini & Antonacci (2024) dual-momentum industry trends")
    rets48 = load_french48_vw()
    bench48 = (1.0 + rets48.mean(axis=1)).cumprod()
    etf_m = load_etf_monthly()
    bench_etf = (1.0 + etf_m[SECTORS].mean(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = ZarattiniDualMomentum.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        cash_share = 1.0 - res.B.sum(axis=1).mean()
        print(
            f"{mode:18s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%} "
            f"(cash {cash_share:.0%} of months)"
        )
        bench = bench_etf if mode == "zarattini_etf" else bench48
        out = os.path.join(HERE, "plots", f"strategy_sector_zarattini_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Zarattini {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print(
        "Paper headline (1926-2024): 18.2% ann., 12.6% vol, Sharpe 1.39, maxDD ~-33% (drawdown reduced BY ~60% vs passive)."
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
