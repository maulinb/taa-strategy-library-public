#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIX Burst System, Mulvaney-style (long-volatility via VIXY).

SOURCE:
  - Paper/site: Concretum Group (Substack), "You Can Trade (Almost)
    Like Mulvaney" (2026-05-02).
  - URL: https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney
  - Saved: docs/literature/web/vixburst-concretum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: LABELED RECONSTRUCTION (NOT "verified replication"). The
    article's body is paywalled; only the framework is visible in the
    fetched text: (1) a VIX-based signal identifies volatility bursts,
    (2) position sizing exploits prolonged weakness, (3) exit criteria
    capture rebounds. Reported: 10.8% CAGR net of fees 2007-2026,
    active only 14% of days. No thresholds are published.
  - What we implemented: burst signal = VIX close above its trailing
    252-day 90th percentile. Position sizing: 50% VIXY when VIX is
    between its 90th and 95th percentile, 100% VIXY above the 95th
    ("scale into prolonged weakness"). Exit: VIX below its trailing
    63-day median (normalization) -> flat to T-bills. VIXY is the
    long-vol proxy (available from 2011-01-04); before that, burst
    signals earn T-bills (documented). Cash = BIL (SHY pre-2007-05).
    Daily signals, next-day execution.
  - Our deviations: ALL thresholds (252d/90th/95th/63d-median, 50%/100%
    sizing) are OUR documented defaults; the article publishes none.
    The article's "net of fees" and 2007 start cannot be matched:
    no retail VIX ETP existed before VXX (2009-01) / VIXY (2011-01),
    so our window starts 2011 and is gross of fees.
  - Validation: OURS (gross, 2011-01-04 -> 2026-10-14, VIXY vehicle) =
    -1.01% CAGR / -0.04 Sharpe / -81.50% MaxDD, active 9.0% of days,
    96 bursts. The article's headline -- 10.8% CAGR net of fees
    2007-2026, active 14% -- does NOT replicate with a retail VIX ETP:
    only 21% of round trips are winners; by the time VIX crosses its
    90th percentile VIXY has usually already spiked, and contango plus
    spot mean-reversion erase the edge. Sensitivity (documented Oct 14
    2026): 100%-size-only (no 50% tier) = -4.88% CAGR, confirming the
    tiered sizing helps but cannot fix the vehicle; 95th-pctile-only
    entry = -3.69%; faster 21d-median exit = -3.93%. The article's
    vehicle is undisclosed (no VIX ETP existed in 2007-2010) and is
    likely NOT buy-and-hold VIXY -- probably VIX futures with active
    roll management or long VIX calls. Kept as a labeled reconstruction
    with a DOCUMENTED NEGATIVE validation; the contango caveat above
    is the binding constraint.

ALGORITHM INTUITION:
  Volatility is the only asset class that reliably spikes when
  everything else crashes, and VIX futures (what VIXY holds) price
  that spike violently and briefly. The bet: most of the time
  volatility is cheap and decaying (contango eats VIXY alive, so you
  hold nothing), but when the VIX prints in the top decile of its
  yearly range, a burst is underway -- fear is compounding, and the
  long-vol position pays multiples in days. Sizing up as the burst
  extends (90th -> 95th percentile) leans into prolonged weakness,
  and the median-reversion exit takes you out once the panic
  normalizes, before contango resumes its grind. It is a
  lottery-ticket portfolio: lose a little on false alarms, win big
  on the real bursts (2020-03, 2025-04).

WHEN IT WORKS:
  Genuine volatility explosions with follow-through -- Mar 2020
  (VIX 85), Aug 2015, Feb 2018 Volmageddon, Apr 2025 tariff shock.
  Any episode where the VIX stays in its yearly top decile for more
  than a few days while spot VIX keeps climbing.

WHEN IT DOESN'T:
  Slow-grind bear markets where the VIX never spikes into the top
  decile (2022: -25% drawdown, VIX barely cracked 35) -- the system
  never fires and sits in T-bills. False alarms: a 1-2 day VIX pop
  that mean-reverts immediately -- you buy VIXY at the top of the
  spike and contango plus spot-decay hand you a quick -10%. And the
  permanent headwind: every day you HOLD VIXY in a non-burst, the
  futures roll bleeds you.

PAPER-UNIQUE ITEMS:
  - The three-part framework (burst signal / sized entries /
    normalization exit) and the 14%-active / 10.8%-CAGR headline are
    the article's stated items; all parameter values are our defaults.
  - Article window (2007-2026) predates any long-VIX ETP; their
    implementation vehicle is undisclosed (likely synthetic VIX
    futures or options backtest). Ours uses VIXY from 2011.
  - CONTANGO CAVEAT: VIXY holds front-month VIX futures and loses
    ~50-90% per year to roll decay in calm markets. A long-VIXY
    system MUST be right about timing to overcome this; our measured
    numbers include the full decay on every holding day.

DRAWDOWN ANATOMY:
  - Episode: 2017-2019 low-vol grind (expected, inferred).
    Cause: contango bleed on false-alarm holdings + no real bursts.
    Mechanism: VIX popped into the 90th percentile on scares
    (Feb 2018 Volmageddon -- actually profitable; but the many
    smaller pops of 2017/2019) that faded in days; each entry paid
    the spike top and decayed.
    Recovery: with the next real burst.
    Lesson: the system's edge is entirely in burst SELECTION; the
    95th-percentile full-size tier exists to concentrate on the
    bursts that matter.
  - Episode: Mar 2020 exit timing (inferred risk).
    Cause: exiting on normalization vs holding through the spike top.
    Mechanism: the median-exit sells the rebound early by design
    ("capture rebounds") -- it leaves the blow-off top on the table
    in exchange for not riding VIXY back down.
    Lesson: documented trade-off of the normalization exit.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row strategy_vixburst.py)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run python3 strategy_vixburst.py (prints
    CAGR/Sharpe/MaxDD, active-day fraction, burst count)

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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SHY", "VIXY"],
    "fmp": [],
    "fred": [],
    "parquet": ["substack_ohlc.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


_ohlc_cache = {}
_px_cache = {}

CASH, CASH_FALLBACK = "BIL", "SHY"

# Per-algorithm ticker roles: vol proxy + signal index + cash leg.
VIXBURST_MODE_REGISTRY = {
    "vixburst_base": {"label": "VIX burst (VIXY, sized)", "tickers": {"vol": "VIXY", "signal": "VIX", "cash": CASH}},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VixBurst": ["vixburst_base"]}

LOOKBACK = 252  # trailing window for the burst percentiles
BURST_PCT = 0.90  # VIX above this quantile -> burst regime (half size)
FULL_PCT = 0.95  # VIX above this quantile -> full size
EXIT_MED_N = 63  # exit when VIX < trailing median over this window


def _load_ohlc():
    if "ohlc" in _ohlc_cache:
        return _ohlc_cache["ohlc"]
    ohlc = pd.read_parquet(ensure_cache("substack_ohlc.parquet")).sort_index()
    _ohlc_cache["ohlc"] = ohlc
    return ohlc


def _load_px():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", CASH, CASH_FALLBACK]
    )
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index()
    _px_cache["px"] = px
    return px


class VixBurst(Algo):
    """Long-volatility burst system: sized VIXY on VIX percentile breaks."""

    def __init__(
        self,
        tickers=None,
        lookback=LOOKBACK,
        burst_pct=BURST_PCT,
        full_pct=FULL_PCT,
        exit_med_n=EXIT_MED_N,
        name="VixBurst",
        mode="vixburst_base",
        **kwargs,
    ):
        super().__init__(min_history_days=lookback + 10, **kwargs)
        self.config = {"tickers": dict(tickers or VIXBURST_MODE_REGISTRY["vixburst_base"]["tickers"])}
        self.vol = self.config["tickers"]["vol"]
        self.signal = self.config["tickers"]["signal"]
        self.cash = self.config["tickers"]["cash"]
        self.lookback = int(lookback)
        self.burst_pct = float(burst_pct)
        self.full_pct = float(full_pct)
        self.exit_med_n = int(exit_med_n)
        self.mode = mode
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "VixBurst":
        key = mode.lower()
        if key not in VIXBURST_MODE_REGISTRY:
            raise ValueError(f"Unknown VixBurst registry mode: {mode}")
        cfg = VIXBURST_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, mode=key, **cfg, **kwargs)

    def required_tickers(self):
        # self.signal ("VIX") is the index itself, loaded from parquet in
        # run() — it can never come from the Yahoo price panel, so it is
        # intentionally not listed here (discovery would drop it anyway).
        return [self.vol, self.cash, CASH_FALLBACK]

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        ohlc = _load_ohlc()
        px = _load_px()
        idx = ohlc.index.intersection(px.index).sort_values()
        # VIX signal from the OHLC cache (taas_prices' "VIX" column is
        # empty; "^VIX" is the populated one -- the cache's Close_VIX
        # is the same series, kept as the single source).
        vix = ohlc["Close_VIX"].reindex(idx).astype(float)
        vixy = ohlc[f"Close_{self.vol}"].reindex(idx).astype(float)
        # trading-days-only: real VIX quotes
        valid = vix.notna()
        idx, vix, vixy = idx[valid], vix[valid], vixy[valid]

        # PIT: quantiles/medians use closes through day t only.
        q90 = vix.rolling(self.lookback).quantile(self.burst_pct)
        q95 = vix.rolling(self.lookback).quantile(self.full_pct)
        med = vix.rolling(self.exit_med_n).median()

        first_sig = q90.dropna().index[0]
        vix, vixy = vix.loc[first_sig:], vixy.loc[first_sig:]
        q90, q95, med = q90.loc[first_sig:], q95.loc[first_sig:], med.loc[first_sig:]
        idx = vix.index

        cols = [self.vol, self.cash, CASH_FALLBACK]
        W = pd.DataFrame(0.0, index=idx, columns=cols)
        in_burst = False
        n_bursts = 0
        for d in idx:
            vx = vix.loc[d]
            if np.isnan(vx):
                in_burst = False
            elif not in_burst and vx > q90.loc[d]:
                in_burst = True
                n_bursts += 1
            elif in_burst and vx < med.loc[d]:
                in_burst = False
            if in_burst:
                # size exploits prolonged weakness: full size in the
                # top 5%, half size in the 90-95th band
                W.loc[d, self.vol] = 1.0 if vx > q95.loc[d] else 0.5 if vixy.notna().loc[d] else 0.0
            # else: flat -> cash below
        # VIXY did not exist before 2011-01: burst weight with no VIXY
        # quote falls back to cash (documented).
        vixy_ok = vixy.notna()
        W.loc[~vixy_ok, self.vol] = 0.0
        cash_w = 1.0 - W[self.vol]
        cash_px = px[self.cash].reindex(idx).ffill()
        cash_ok = cash_px.notna()
        W.loc[cash_ok, self.cash] = cash_w[cash_ok]
        W.loc[~cash_ok, CASH_FALLBACK] = cash_w[~cash_ok]

        # B holds DECISION-date weights; runner's shift(1) executes next day.
        X_d = pd.DataFrame(index=idx, columns=cols, dtype=float)
        X_d[self.vol] = vixy.pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[self.cash] = cash_px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[CASH_FALLBACK] = px[CASH_FALLBACK].reindex(idx).ffill().pct_change(fill_method=None).add(1.0).fillna(1.0)

        res = AlgoResult(X_d, W, initial_wealth=1.0)
        res.mode = self.mode
        res.active_frac = float((W[self.vol] > 1e-12).mean())
        res.n_bursts = n_bursts
        return res


__all__ = ["VixBurst", "VIXBURST_MODE_REGISTRY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("VIX BURST SYSTEM, Mulvaney-style (labeled reconstruction of")
    print("Concretum May 2026: VIX > 252d 90th pct -> 50% VIXY, > 95th ->")
    print("100% VIXY; exit on VIX < 63d median; daily, next-day)")
    print("Article claim: 10.8% CAGR net of fees 2007-2026, active 14% of days")
    print("CONTANGO CAVEAT: VIXY bleeds in calm markets; expect ours lower.")
    print("=" * 72)
    for mode in VIXBURST_MODE_REGISTRY:
        algo = VixBurst.from_registry(mode)
        res = algo.run()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode}: [{eq.index[0].date()} -> {eq.index[-1].date()}] "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  active {res.active_frac:.1%}  "
            f"bursts {res.n_bursts}"
        )


if __name__ == "__main__":
    for _smoke_mode in VIXBURST_MODE_REGISTRY:
        _smoke_algo = VixBurst.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    main()
