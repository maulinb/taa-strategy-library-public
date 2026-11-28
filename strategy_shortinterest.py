#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): si_short moved to research/sandbox/sandbox_strategy_shortinterest.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

FINRA SHORT-INTEREST SHORTS on S&P 500 point-in-time members.
--------------------------------------------------------------
Academic basis: Asquith, Pathak & Ritter — short interest as the
short-demand proxy (heavily-shorted stocks underperform); Boehmer,
Jones & Zhang (2008, JFE), "Which Shorts are Informed?": heavily-shorted
stocks underperform (their paper uses short-selling *activity*).
Quantpedia "Short Interest Effect" page: high-short-interest stocks
underperform (anomaly page, long-short construction).

LABEL: RECONSTRUCTION. No single paper specifies this monthly
top-decile short book, the SPY<200dMA gate, or the rebalance rule.
The gating idea is Maulin's opportunistic thesis; all implementation
choices are OURS.

Modes:
  si_short  — unconditional monthly short book: SHORT the top decile
              of S&P 500 PIT members by trailing short intensity,
              equal-weight
  si_gated  — short book ON only when SPY < 200d MA at month-end
              (Maulin's opportunistic thesis); else 100% BIL
  si_ls     — long-short reference: long bottom-decile, short
              top-decile short intensity (dollar-neutral, 50/50 gross)

CITATIONS:
  - Asquith, Pathak & Ritter: short interest as short-demand proxy
    (heavily-shorted stocks underperform).
  - Boehmer, Jones & Zhang (2008, JFE): heavily-shorted stocks
    underperform; their measure is short-selling activity.
  - Quantpedia "Short Interest Effect": high short interest predicts
    low forward returns (anomaly summary, not a strategy spec).
  - The monthly top-decile short book and the SPY gate are our
    construction (no paper claims them).

ASSUMPTIONS (flagged):
  - A1: SHORT-DEMAND PROXY. No free keyless historical per-security
    short-interest *position* feed exists for NMS stocks (FINRA's
    EquityShortInterest API is OTC-scoped — verified live 2026-10-13;
    NYSE publishes only exchange summaries free; NASDAQ bulk is paid).
    We use FINRA Reg SHO daily short-sale *volume* (flow) instead:
    short intensity = trailing-63-trading-day sum(short volume) /
    sum(total volume), sampled monthly. This is the BJZ (2008)
    "heavily-shorted" activity measure, NOT the Asquith et al.
    position measure. See data/pull_finra_shortinterest.py for the
    full source autopsy.
  - A2: PIT discipline: FINRA posts each day's file by 6pm ET on the
    trade date, so at month-end M's close the M file is not yet out.
    The trailing window therefore ends at the last SHO trade date
    strictly before M (PIT lag = 1 trading day). True short-interest
    prints lag ~2 weeks; we do not have them — documented, not fudged.
  - A3: Top decile of candidates by short intensity, equal-weight
    shorts at -1/k each (gross short = 100%). Decile cut is ours;
    the papers sort into portfolios, not deciles.
  - A4: Next-trading-day execution: the book chosen at M's close is
    traded at the NEXT trading day's close (B shifted one day), so no
    same-day lookahead.
  - A5: PAPER SHORT — borrow costs are NOT modeled (borrow_cost_bps=0).
    High-short-intensity names are exactly the hard-to-borrow names:
    real borrow costs run well above average and buy-ins happen.
    Reported returns are gross of borrow; see the illustrative
    borrow-drag sensitivity in the validation output. The short book
    also earns no rebate in the model (implicit cash at 0%).
  - A6: Gated mode parks in 100% BIL when the gate is OFF (BIL = SPDR
    Bloomberg 1-3 Month T-Bill ETF, total-return, via data/bil_cache.csv).
  - A7: Universe = S&P 500 PIT members via members_on(); candidate
    needs 63 trading days of SHO data and positive total volume.
    Minimum 100 candidates or the month holds no position (no
    zero-filling through warmup).
  - A8: si_ls is dollar-neutral (long leg +50%, short leg -50%);
    reference only, not the thesis.

SOURCE:
  - Papers: Asquith, Pathak & Ritter (short interest as short-demand
    proxy); Boehmer, Jones & Zhang (2008, JFE), "Which Shorts are
    Informed?"; Quantpedia "Short Interest Effect" anomaly page.
  - URLs: journal papers (n/a); Quantpedia anomaly page (public).
  - Data: FINRA Reg SHO daily short-sale volume,
    https://cdn.finra.org/equity/regsho/daily/ (free, keyless;
    consolidated CNMS from 2018-08-01, FINRA/NYSE+FINRA/NASDAQ TRFs
    summed before that). Builder: data/pull_finra_shortinterest.py,
    cache data/finra_shortinterest.parquet (daily short_volume /
    total_volume panels).
  - Status: LABELED RECONSTRUCTION — papers document the cross-sectional
    effect; they do NOT specify this monthly top-decile short book,
    the gate, or the rebalance rule. The flow-for-position substitution
    (A1) is ours, forced by data availability.
  - What we implemented: monthly cross-sectional sort of S&P 500 PIT
    members on trailing-63d short-volume share; short top decile
    equal-weight; SPY<200dMA gate with BIL parking; dollar-neutral
    long-short reference mode.
  - Our deviations: short-sale activity (flow) instead of short-interest
    positions (stock); decile (papers: various sorts); monthly
    rebalance (papers: event/formation windows); S&P 500 PIT universe.
  - Validation (measured 2010-04-30 -> 2026-10-09, next-day execution,
    borrow costs NOT modeled):
      si_short: -16.90% CAGR / -0.92 Sharpe / -96.08% MaxDD
      si_gated: -5.19% CAGR / -0.42 Sharpe / -61.95% MaxDD
        (gate ON 17.6% of months; BIL buy-and-hold same window:
        +1.38% / 5.23 / -0.43% — the gate does NOT beat T-bills)
      si_ls:    +0.88% CAGR / 0.24 Sharpe / -12.93% MaxDD
    Crash-leg capture is real (si_short +45.07% in the 2020-02-19 ->
    2020-03-23 fever window; +8.48% in 2022), but the 2022 bear year
    LOST -5.76% for the gated book: the most-shorted large caps in
    2022 were quality names with heavy hedging/market-making short
    flow (AMGN, CLX, DPZ, DRI...), not distressed names — shorting
    them into a bear market hurt. VERDICT: the anomaly does NOT
    replicate in this construction. The unconditional book has
    structurally negative carry (short the 2010-2026 equity risk
    premium); the gate cannot fix it; the long-short is ~flat.
    Kept as a documented negative result.

ALGORITHM INTUITION:
  Heavy short-selling marks informed pessimism (or crowded negative
  sentiment): shorts pay borrow and face squeeze risk, so persistent
  high short activity should reveal negative information not yet in
  the price. The bet is that the most-shorted decile underperforms
  going forward — but unconditional shorting bleeds in bull markets
  (negative equity risk premium on the short leg), hence the SPY<200dMA
  gate: be short only when the market itself is in a downtrend, sit in
  T-bills otherwise.

WHEN IT WORKS:
  Drawdown legs where heavily-shorted names lead down — crowded shorts
  cover into weakness and the intensity sort points at the weakest
  balance sheets / most-hated stories (e.g. 2020 crash leg, 2022 bear).
  The gated mode is designed to be flat (BIL) in calm markets and
  short only into the stress leg.

WHEN IT DOESN'T:
  - Liquidity-driven rallies where the most-shorted names squeeze
    hardest (the short book's pain trade — e.g. the post-Mar-2020
    rebound; meme-stock episodes). Monthly rebalancing cannot cover
    fast enough.
  - Bull markets: the unconditional book has structurally negative
    carry (short the equity risk premium + borrow costs); the gate
    exists precisely to sit these out in BIL.
  - False gate triggers: SPY dipping below its 200d MA on a growth
    scare that resolves (whipsaw — short into a V-bottom).
  - Crowdedness decay: if the signal is widely traded, the
    underperformance may attenuate out of sample.

PAPER-UNIQUE ITEMS:
  - Short intensity = sum(short_volume, 63 trading days) /
    sum(total_volume, 63 trading days) from FINRA Reg SHO (A1, A2).
  - PIT S&P 500 membership via members_on(); PIT SHO window ending
    the trading day before the signal month-end (A2).
  - Top-decile equal-weight short book (A3); next-trading-day
    execution (A4); SPY<200dMA gate with BIL parking (A6);
    dollar-neutral long-short reference (A8).

DRAWDOWN ANATOMY (measured 2010-04-30 -> 2026-10-09; SHORT books —
their "drawdowns" are equity rallies / short squeezes, not market
crashes; market crashes are their profit episodes):
  - si_short episode 1 (observed): peak 2010-07-02, trough 2026-08-24,
    -96.08%, NEVER recovered. Cause: 16 years of mostly-bull market —
    a structurally negative-carry trade (short the equity risk
    premium, gross of borrow). Brief crash-leg rallies (+45% in the
    COVID fever window) never offset the bleed.
    Mechanism: unconditional shorting compounds losses in up months;
    monthly rebalance re-shorts into strength. [observed]
  - si_gated episode 1 (observed): peak 2010-07-02, trough 2023-11-30,
    -61.95%, never recovered. Cause: the gate was ON only 17.6% of
    months, but the ON periods still lost net — notably 2022
    (-5.76% in a bear year): the top-decile shorts were quality names
    with heavy hedging short flow, not distressed names.
    Mechanism: in large-cap land, high short *volume* often marks
    hedging/market-making flow, not informed pessimism — the BJZ
    "heavily-shorted" signal is diluted vs the paper's setting.
    [observed]
  - si_ls episode 1 (observed): peak 2018-10-09, trough 2021-08-05,
    -12.93%, recovered 2025-03-18. Cause: the 2020-2021 liquidity
    rally — most-shorted names squeezed hardest on stimulus while
    quality-of-balance-sheet was ignored.
    Mechanism: classic short-squeeze pain trade; the long leg could
    not offset it. [observed]
  Lesson: with free data the only feasible short-demand proxy is
  short-sale *flow*, and in the S&P 500 that flow is dominated by
  hedging — the informed-pessimism component the papers document does
  not survive this construction. Borrow costs (A5) deepen every
  episode; real-world borrow on these names runs well above the 3%
  illustrative rate.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_shortinterest.py" —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: validation printed by `python3 strategy_shortinterest.py`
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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
SHO_CACHE = ensure_cache("finra_shortinterest.parquet")  # FINRA Reg SHO panel
SPY_CACHE = ensure_cache("spy_daily.parquet")
BIL_CACHE = ensure_cache("bil_cache.csv")

SI_WINDOW = 63  # trailing trading days for the intensity window (A1)
MIN_NAMES = 100  # (A7) minimum candidates or no position
SMA_WINDOW = 200  # SPY < 200d MA at month-end -> gate ON
BORROW_ILLUSTRATIVE = 0.03  # 3%/yr on short notional: sensitivity only (A5)


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. The strategy self-loads its panels (SPY/BIL from their own
# caches); the S&P 500 constituent panel comes from sp500_prices.parquet
# and the signal from the FINRA Reg SHO parquet.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["finra_shortinterest.parquet", "sp500_prices.parquet", "spy_daily.parquet"],
    "csv": ["bil_cache.csv"],
}


# ============================================================
# MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Algo logic reads tickers from config, never ticker literals.
_TICKERS = {
    "cash": "BIL",  # parking leg when the gate is OFF (A6)
    "signal": "SPY",  # gate signal asset (200d MA)
}

SI_MODE_REGISTRY = {
    "si_gated": {
        "label": "Short book gated on SPY < 200d MA at month-end; else 100% BIL",
        "citation": "Gate is our construction (Maulin's opportunistic thesis); intensity sort from BJZ (2008).",
        "tickers": _TICKERS,
        "gate": "spy",
        "long_short": False,
    },
    "si_ls": {
        "label": "Long-short reference: long bottom-decile, short top-decile short intensity (dollar-neutral)",
        "citation": "Reference construction; anomaly literature above.",
        "tickers": _TICKERS,
        "gate": None,
        "long_short": True,
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = SI_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ShortInterestAlgo": ["si_gated", "si_ls"]}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    sho = pd.read_parquet(SHO_CACHE).sort_index()
    sho.columns = pd.MultiIndex.from_tuples(
        [(f, c.replace(".", "-").replace("/", "-")) for f, c in sho.columns],
        names=sho.columns.names,
    )
    spy = pd.read_parquet(SPY_CACHE).sort_index()["close"].astype(float)
    spy.index = pd.to_datetime(spy.index)
    bil = pd.read_csv(BIL_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
    bil.index = pd.to_datetime(bil.index)
    bil = bil.astype(float)
    _panel_cache["panels"] = (px, sho, spy, bil)
    return _panel_cache["panels"]


# ============================================================
# STRATEGY
# ============================================================
class ShortInterestAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ShortInterestAlgo":
        key = mode.lower()
        if key not in SI_MODE_REGISTRY:
            raise ValueError(f"Unknown ShortInterest mode: {mode}")
        cfg = SI_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return ShortInterestAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode='si_gated', tickers=None, gate=None, long_short=False, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.gate = gate
        self.long_short = bool(long_short)
        self.index = index
        self.investable = []
        self._gate_on_frac = {}  # month -> gate state (diagnostic)
        self._n_names = {}  # month -> # names in book (diagnostic)

    # --------------------------------------------------------
    def _intensity_panels(self, sho):
        """Trailing-63d short intensity = sum(sv)/sum(tv), daily."""
        sv = sho["short_volume"]
        tv = sho["total_volume"]
        sv63 = sv.rolling(SI_WINDOW, min_periods=SI_WINDOW).sum()
        tv63 = tv.rolling(SI_WINDOW, min_periods=SI_WINDOW).sum()
        return sv63, tv63

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px, sho, spy, _ = _load_panels()
        cash_ticker = self.tickers.get("cash", "BIL")
        sv63, tv63 = self._intensity_panels(sho)
        sho_dates = sho.index
        # last-tradable-day labels (signal dates must be trading days)
        td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        spy_ma = spy.rolling(SMA_WINDOW).mean()
        tickers = list(px.columns) + [cash_ticker]
        self.investable = tickers
        B = pd.DataFrame(0.0, index=td, columns=tickers)

        for M in td:
            # (A2) PIT-safe: trailing window ends at the last SHO trade
            # date strictly before M (M's file posts 6pm ET, after close).
            past = sho_dates[sho_dates < M]
            if len(past) == 0:
                continue
            end = past[-1]
            srow = sv63.loc[end]
            trow = tv63.loc[end]
            pit = set(members_on(self.index, M.date()))
            valid = (trow > 0) & srow.notna() & trow.notna()
            cand = [t for t in valid.index[valid] if t in pit and t in px.columns]
            if len(cand) < MIN_NAMES:  # (A7) no position without coverage
                continue
            intensity = (srow.loc[cand] / trow.loc[cand]).sort_values(ascending=False)

            on = True
            if self.gate == "spy":
                s, ma = spy.reindex([M]).ffill().iloc[0], spy_ma.reindex([M]).ffill().iloc[0]
                on = bool(np.isfinite(s) and np.isfinite(ma) and s < ma)
            self._gate_on_frac[M] = on

            if not on:
                B.loc[M, cash_ticker] = 1.0  # (A6) park in BIL
                self._n_names[M] = 0
                continue
            k = max(1, int(round(len(intensity) * 0.10)))  # (A3) decile
            shorts = intensity.head(k).index.tolist()
            if self.long_short:  # (A8) dollar-neutral reference
                longs = intensity.tail(k).index.tolist()
                B.loc[M, shorts] = -0.5 / len(shorts)
                B.loc[M, longs] = 0.5 / len(longs)
                self._n_names[M] = len(shorts) + len(longs)
            else:
                B.loc[M, shorts] = -1.0 / len(shorts)  # (A5) paper short
                self._n_names[M] = len(shorts)
        return B

    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: first trading month-end with >= MIN_NAMES
        # candidates (SHO panel starts 2010-01-04 + 63d warmup).
        px, sho, _, _ = _load_panels()
        sv63, tv63 = self._intensity_panels(sho)
        sho_dates = sho.index
        td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        for M in td:
            past = sho_dates[sho_dates < M]
            if len(past) == 0:
                continue
            end = past[-1]
            srow = sv63.loc[end]
            trow = tv63.loc[end]
            valid = (trow > 0) & srow.notna() & trow.notna()
            pit = set(members_on(self.index, M.date()))
            cand = [t for t in valid.index[valid] if t in pit and t in px.columns]
            if len(cand) >= MIN_NAMES:
                return M
        return prices_daily.index[0]

    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px, _, _, bil = _load_panels()
        if prices_daily is not None:
            px = prices_daily
        cash_ticker = self.tickers.get("cash", "BIL")
        B_m = self._compute_monthly_weights(px)
        start = self.compute_valid_start_date(px)
        px = px.loc[start:].sort_index()
        # attach the BIL parking leg (A6)
        frame = px.copy()
        frame[cash_ticker] = bil.reindex(frame.index).ffill()
        X_d = frame.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # (A4) Convention A: B_d[t] = book decided at M's close; the
        # runner's B.shift(1) executes it from the next trading day.
        # (Fixed Oct 13 2026: was pre-shifted, which the runner then
        # shifted a second day.)
        B_d = B_m.reindex(frame.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        return self.run_daily_direct(None)


def _window_return(eq, start, end):
    s = eq.loc[eq.index >= start]
    if len(s) == 0:
        return np.nan
    e = s.loc[s.index <= end]
    if len(e) == 0:
        return np.nan
    return float(e.iloc[-1] / e.iloc[0] - 1.0)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("FINRA SHORT-INTEREST SHORTS — validation (LABELED RECONSTRUCTION)")
    print("=" * 72)
    for mode in SI_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = ShortInterestAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        on_frac = np.mean(list(algo._gate_on_frac.values())) if algo._gate_on_frac else float("nan")
        n_avg = np.mean(list(algo._n_names.values())) if algo._n_names else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  gate-ON frac: {on_frac:.1%}  "
            f"avg names: {n_avg:.0f}",
            flush=True,
        )
        # Thesis test: crash-leg capture
        r_covid = _window_return(eq, "2020-02-19", "2020-03-23")
        r_2022 = _window_return(eq, "2022-01-01", "2022-12-31")
        print(f"  COVID crash leg (2020-02-19 -> 2020-03-23): {r_covid:+.2%}  2022 bear: {r_2022:+.2%}", flush=True)
        # Borrow-cost sensitivity (A5): illustrative, NOT modeled.
        gross = 1.0 if mode == "si_short" else (on_frac if np.isfinite(on_frac) else 0.0)
        if mode == "si_ls":
            gross = 0.5
        drag = BORROW_ILLUSTRATIVE * gross
        print(
            f"  BORROW FLAG (A5): costs NOT modeled. High-short-intensity "
            f"names are the hard-to-borrow names. Illustrative drag at "
            f"3%/yr on short notional x {gross:.0%} exposure "
            f"= ~{drag:.2%}/yr off reported CAGR; real crisis borrow runs "
            f"higher and buy-ins occur.",
            flush=True,
        )
        if mode == "si_gated":
            # T-bill comparison over the same window
            _, _, _, bil = _load_panels()
            b = bil.reindex(eq.index).ffill()
            tb = b.pct_change(fill_method=None).add(1.0).fillna(1.0).cumprod()
            ts = compute_stats(tb)
            print(
                f"  T-BILL (BIL buy-and-hold, same window): "
                f"CAGR {ts['CAGR']:.2%}  Sharpe {ts['Sharpe']:.2f}  "
                f"MaxDD {ts['MaxDD']:.2%}",
                flush=True,
            )
    print(
        "\nThesis test = gated mode's crash-leg capture vs sitting in "
        "T-bills; unconditional mode shows the bull-market bleed the "
        "gate is designed to avoid."
    )


if __name__ == "__main__":
    main()
