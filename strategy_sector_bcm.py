#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Beaumont Capital Management, "BCM Sector Rotation
    Portfolios" brochure (~2023, GIPS-verified)
  - URL: https://etf.investbcm.com/hubfs/Brochures/BCM%20Sector%20Brochure.pdf
  - Status: process specified; exact trend parameters not extracted
    (labeled reconstruction of the trend test + tier math)
  - What we implemented: 11 XL* sector ETFs, each trend on/off; equal-weight
    "on" sectors with 20% cap; <5 on -> +25% SPY; <4 on -> SHY in 25% steps;
    long-only, no leverage, monthly
  - Our deviations: trend-on test reconstructed (see PAPER-UNIQUE ITEMS);
    volume component omitted (no volume data in shared panel); tier math
    reconstructed as documented
  - Validation: ours vs brochure (GIPS numbers not extracted in the survey);
    our full-window numbers recorded below honestly

BCM Sector Rotation Portfolios — Beaumont Capital Management
=============================================================
Brochure rule (survey entry #15):
  - 11 sector ETFs, each classified trend-on or trend-off (momentum +
    volatility + volume).
  - Equal-weight the "on" sectors, 20% per-sector cap.
  - Fewer than 5 on -> +25% broad US equity ETF (SPY).
  - Fewer than 4 on -> short-duration bonds (SHY) in 25% steps.
  - 0-11 sectors held; long-only; no leverage.

Reconstructed tier math (documented; brochure gives the words, not the
arithmetic): let n = number of "on" sectors at month-end.
  - n >= 5: 100% in on-sectors, equal-weight (the 20% cap binds exactly at
    n = 5).
  - n <= 4: 25% SPY; on-sectors share 25% x n (equal-weight, 20% cap each,
    any cap leftover goes to SHY); SHY takes the rest
    (75% - 25% x n + cap leftover).
  - n = 0: 25% SPY + 75% SHY.
Every row sums to 1.0; long-only; no leverage.

Modes:
  bcm_sector  - the brochure rule as reconstructed above

ALGORITHM INTUITION:
  Bets that sector trends are persistent enough to ride but fragile enough
  to need a mechanical exit: each sector gets its own on/off switch, and
  the portfolio de-risks in discrete 25% steps as fewer sectors qualify —
  first diluting into broad equity, then into short-duration bonds. It is
  a "dimmer switch" rather than a binary in/out call: participation fades
  as breadth narrows instead of flipping all at once.

WHEN IT WORKS:
  Broad, healthy advances where 8-11 sectors are trend-on (2019, 2021):
  the portfolio is effectively a diversified sector basket capturing
  leadership rotation. Also in slow rolling tops where sectors drop off
  one by one — the stepped de-risking locks in gains progressively.
  Validated: ours printed below (full window 2003-2026).

WHEN IT DOESN'T:
  Correlated crashes (Mar 2020): the 200d/vol trend tests flip late, so
  the portfolio held most sectors through the drawdown and de-risked only
  after. Also whipsaw ranges where sectors flicker on/off monthly,
  generating turnover without direction.

PAPER-UNIQUE ITEMS:
  - Trend-on test is OUR reconstruction (brochure: "momentum + volatility
    + volume", no parameters): close > 200d SMA AND 6m total-return momentum
    > 0 AND 60d realized vol below its trailing-252d median. Documented
    assumption per the survey brief.
  - Volume component OMITTED: the shared sector panel has closes only.
  - Tier arithmetic above is our labeled reconstruction of "<5 on -> +25%
    SPY; <4 on -> SHY in 25% steps". Replication status: specified process,
    reconstructed parameters — do not attribute exact numbers to BCM.
  - 20% cap applied per on-sector before the SHY residual (binds at n<=1).

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (inferred from strategy type): sectors flipped off
    progressively through 2008; by late 2008 n was near 0 -> 25% SPY + 75%
    SHY. The stepped exit cushioned but did not avoid the drawdown, and
    the residual 25% SPY kept equity exposure into the March 2009 low.
    Cause: trend filters exit with a lag; the floor allocation keeps 25%
    equity even at maximum defensiveness.
    Lesson: this is a participation strategy with a dimmer, not a hedge —
    expect equity-like drawdowns, just shallower.
  - Episode: Mar 2020 (inferred): most sectors were trend-on at the Feb
    month-end (200d tests pass near highs); the crash flipped nearly all
    off at once at the Mar month-end, jumping from ~full sector exposure
    to 25% SPY + 75% SHY in one step — after the -34% drawdown.
    Lesson: discrete monthly trend systems exit correlated crashes late;
    the step size of the de-risking doesn't matter when everything flips
    in the same month.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_C.csv (our result vs
    brochure; windows stated; brochure numbers not extracted)
  - Full library run: data/final_summary_report.csv (after merge)
  - Plots: data/plots/ (dashboard PNGs named by strategy)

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
from taa_common.loaders import read_panel_parquet, yf_closes
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "SHY",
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
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
PANEL_11 = os.path.join(REPO_DIR, "data", "sector_etf_prices_11.parquet")

CITATIONS = {
    "BCM": (
        "Beaumont Capital Management. BCM Sector Rotation Portfolios "
        "brochure (~2023, GIPS-verified). "
        "https://etf.investbcm.com/hubfs/Brochures/"
        "BCM%20Sector%20Brochure.pdf"
    ),
}

ASSUMPTIONS = [
    "A1: Trend-on = close > 200d SMA AND 6m momentum > 0 AND 60d vol < its "
    "trailing-252d median (reconstructed; brochure gives no parameters).",
    "A2: Volume component omitted — shared panel has closes only.",
    "A3: Tier math: n>=5 -> 100% on-sectors; n<=4 -> 25% SPY + 25%x n "
    "on-sectors (20% cap each, leftover to SHY) + rest SHY; n=0 -> 25% "
    "SPY + 75% SHY (labeled reconstruction).",
    "A4: Sector eligible only with >=312 trading days of history.",
    "A5: Long-only, no leverage; rows sum to 1.0.",
]

SECTORS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]

SMA_D = 200
MOM_MONTHS = 6
VOL_D = 60
VOL_MED_D = 252
ELIG_DAYS = VOL_D + VOL_MED_D  # 312
SECTOR_CAP = 0.20
COST_BPS = 0.0002  # 2bps on one-way turnover

MODE_REGISTRY = {
    "bcm_sector": {
        "label": "Beaumont Capital Management Sector Rotation",
        "tickers": {
            "equity": "SPY",  # +25% step when <5 sectors on
            "short_bond": "SHY",  # 25% steps when <4 sectors on
        },
        "sectors": list(SECTORS_11),
    },
}


# ============================================================
# DATA LOADERS (in-memory; never write to shared files)
# ============================================================
def load_sector_panel():
    """Daily closes for the 11 XL* sector ETFs (cached parquet)."""
    return read_panel_parquet(PANEL_11)


def load_broad_prices(tickers):
    """Daily closes for broad tickers via yfinance (in-memory only)."""
    return yf_closes(tickers, start="1998-01-01")


# ============================================================
# BCM SECTOR ROTATION
# ============================================================
class BCMSectorRotation(Algo):
    """Beaumont Capital Management sector rotation (reconstructed)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="bcm_sector", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        tickers = self.config["tickers"]
        self.sectors = list(self.config["sectors"])
        self.equity = tickers["equity"]
        self.short_bond = tickers["short_bond"]
        self.tickers = list(self.sectors) + [self.equity, self.short_bond]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="bcm_sector", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown BCM mode: {mode}")
        cfg = {
            k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v)
            for k, v in MODE_REGISTRY[mode].items()
            if k != "label"
        }
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        cols = self.tickers
        px = prices_daily[cols].sort_index()
        sec = self.sectors
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        me_idx = px_m.index

        # --- Trend components (all PIT-safe: use data <= month-end only)
        mom6 = px_m[sec] / px_m[sec].shift(MOM_MONTHS) - 1.0

        sma200 = px[sec].rolling(SMA_D, min_periods=SMA_D).mean()
        above_sma = px[sec] > sma200

        logret = np.log(px[sec] / px[sec].shift(1))
        vol60 = logret.rolling(VOL_D, min_periods=VOL_D).std()
        vol_med = vol60.rolling(VOL_MED_D, min_periods=VOL_MED_D).median()
        calm = vol60 < vol_med

        hist_cnt = px[sec].notna().rolling(ELIG_DAYS, min_periods=ELIG_DAYS).sum()
        eligible_d = hist_cnt >= ELIG_DAYS

        # Sample daily trend booleans at month-ends (last trading day <= me)
        def _at_me(frame):
            return frame.reindex(me_idx, method="ffill")

        on_sma = _at_me(above_sma)[sec]
        on_calm = _at_me(calm)[sec]
        on_elig = _at_me(eligible_d)[sec]

        Bm = pd.DataFrame(np.nan, index=me_idx, columns=cols)

        for me in me_idx:
            m = mom6.loc[me]
            if m.isna().all():
                continue
            on = [
                s
                for s in sec
                if on_elig.loc[me, s]
                and bool(on_sma.loc[me, s])
                and pd.notna(m.get(s))
                and m[s] > 0
                and bool(on_calm.loc[me, s])
            ]
            n = len(on)
            # Need SPY + SHY prices at this month-end to allocate
            if pd.isna(px_m[self.equity].loc[me]) or pd.isna(px_m[self.short_bond].loc[me]):
                continue
            row = pd.Series(0.0, index=cols)
            if n >= 5:
                w = min(1.0 / n, SECTOR_CAP)  # cap binds exactly at n == 5
                row[on] = w
                leftover = 1.0 - w * n
                if leftover > 1e-12:
                    # Cap binding below n==5 cannot happen (1/n <= 20%);
                    # park any dust in SHY.
                    row[self.short_bond] += leftover
            elif n >= 1:
                row[self.equity] = 0.25
                sector_raw = 0.25 * n
                w_each = min(sector_raw / n, SECTOR_CAP)
                row[on] = w_each
                leftover = sector_raw - w_each * n
                row[self.short_bond] = (0.75 - 0.25 * n) + leftover
            else:
                row[self.equity] = 0.25
                row[self.short_bond] = 0.75
            Bm.loc[me] = row

        # Monthly signal at month-end t applies from the next trading day.
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # B_d[t] = target weights decided at close t (Convention A); apply
        # the one-day execution lag here for the file's own net returns
        # (the runner applies it via res.B.shift(1)).
        B_exec = B_d.shift(1).fillna(0.0)
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_exec * (X_d - 1.0)).sum(axis=1) - turnover * COST_BPS

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Direct delegation (no strip): the eligibility filter is the
        # warmup mechanism — sectors join as their history builds
        # (XLRE 2015, XLC 2018). Stripping would discard 15+ years.
        return self.run_daily_direct(S)


def main():
    import matplotlib

    matplotlib.use("Agg")
    from utils_plotting import compute_stats, plot_standard_dashboard

    px_sec = load_sector_panel()
    cfg0 = MODE_REGISTRY["bcm_sector"]
    broad = load_broad_prices([cfg0["tickers"]["equity"], cfg0["tickers"]["short_bond"]])
    broad = broad.reindex(px_sec.index).ffill()
    px = px_sec.join(broad, how="left").sort_index()

    for mode in MODE_REGISTRY:
        algo = BCMSectorRotation.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as exc:
            print(f"{mode}: FAILED ({exc})")
            continue
        port = res.port_rets_.dropna()
        active = res.B.sum(axis=1) > 1e-12
        if not active.any():
            print(f"{mode}: FAILED (no active weights)")
            continue
        first = active.idxmax()
        eq = (1.0 + port).cumprod().loc[first:]
        s = compute_stats(eq)
        print(
            f"{mode:12s} {first.date()} -> {eq.index[-1].date()}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}"
        )

        bench = (1.0 + px[cfg0["tickers"]["equity"]].pct_change().loc[first:].fillna(0.0)).cumprod()
        plot_standard_dashboard(
            equity=eq,
            benchmark=bench,
            port_rets=port.loc[first:],
            weights=res.B.loc[first:],
            title=f"BCM Sector Rotation ({mode})",
        )


if __name__ == "__main__":
    main()
