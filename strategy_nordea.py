#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nordea Multi-Asset TAA Models: Duration and Credit (2016).

Implements the two tactical asset allocation models from Nordea Investment
Management's "Nordea 1 - Flexible Fixed Income Fund" deck (Oct 2016,
slides 22-25/30), which times portfolio duration and credit exposure on
probability-weighted value + momentum signals.

Philosophy (deck): "Buy attractive valuation given supportive fundamental
momentum and/or relative price changes" -> probability-weighted
duration/credit timing.

  Duration model (monthly):
    Value    = yield-curve steepness z-score (10Y-2Y spread, z-scored over
               trailing 3 years). Steep curve = high term premium =
               attractive -> higher P(bonds beat cash).
    Momentum = macro / risk-asset momentum confirmation: sign of the
               trailing 3-month SPY return (+1 / -1).
    P(bonds beat cash) = 1 / (1 + exp(-(z_value + z_mom))).
    Position: w_TLT = p, w_cash = 1 - p (BIL; SHY backfill before BIL's
    2007-05 inception). Size of the duration tilt scales with |p - 0.5|.

  Credit model (monthly):
    Value    = HY spread (BAML H0A0 OAS) z-scored over trailing 3 years.
               Wide spread = cheap = attractive -> higher P(credit beats
               govt). The deck nets expected defaults out of the spread;
               no PIT default-expectation series exists in this repo, so
               the raw OAS z-score is used (documented deviation).
    Momentum = momentum in expected defaults, proxied by HY spread
               momentum: z_mom = -sign(spread_M - spread_{M-3}); widening
               spreads = deteriorating credit momentum -> lower p.
    P(credit beats govt) = 1 / (1 + exp(-(z_value + z_mom))).
    Position: w_HYG = p, w_IEF = 1 - p. Size scales with |p - 0.5|.

  Modes: duration_only, credit_only, combined (50/50 of the two sleeves).

Signals are computed at the last tradable day of month M from data
available then (PIT only); positions are held during month M+1. Execution
is modeled at the signal-day close (the repo's adjusted-close panel has
no opens; a one-day execution shift is immaterial at monthly cadence).
No weights are emitted before the full 36-month z-score history, the
3-month momentum history, and the ETF inception all exist.

SOURCE:
  - Source: Nordea Investment Management, "Nordea 1 - Flexible Fixed
      Income Fund" deck, Oct 2016, slides 22-25/30 (duration and credit
      TAA models).
      https://www.slideshare.net/slideshow/presentacin-nordea-funds-experience-2016/67334287
  - Data: FRED monthly (DGS10, DGS2 for the 10Y-2Y curve; BAMLH0A0HYM2
      for the HY OAS), Yahoo adjusted closes (SPY/TLT/IEF/BIL/SHY/HYG),
      frozen into the linked cache data/nordea_cache.parquet (builder
      data/pull_nordea_prices.py, registered in data/ensure_cache.py;
      in-progress month dropped).
  - Replication status: LABELED RECONSTRUCTION. The philosophy, the
    model inputs, and the logistic-style probability mapping are public;
    the exact probability calibration is proprietary. Every mapping
    choice below (logistic form, z-score windows, sign conventions,
    ETF proxies, cash backfill) is ours and is documented as an
    assumption, not as Nordea's specification.
  - What was implemented:
    - Duration: p = logistic(z_36m(10Y-2Y) + sign(SPY 3m ret));
      w_TLT = p, w_cash = 1 - p (BIL, SHY before 2007-05-30).
    - Credit: p = logistic(z_36m(HY OAS) - sign(OAS_M - OAS_{M-3}));
      w_HYG = p, w_IEF = 1 - p. Exactly-flat 3m momentum is treated as
      neutral (value-only) rather than no-signal.
    - Combined: 0.5 * duration sleeve + 0.5 * credit sleeve.
    - Monthly month-end signals, 2 bps on traded value, no lookahead.
    - NOTE 2026-10-13: W is now decision-aligned (W[i] = target decided
      at month-end i; was stored at row i+1, which made the runner's
      B.shift(1) use 2-month-stale signals). Internal port now uses
      W.shift(1) to match.
  - Our deviations:
    - Credit value uses the RAW HY OAS z-score; the deck's expected-
      default adjustment is omitted (no PIT default-expectation series
      available). This overstates "cheapness" inside default spikes
      (2008, 2020): the model buys HY aggressively when spreads blow
      out rather than netting out expected losses.
    - Cash leg spliced BIL/SHY at BIL's 2007-05-30 inception (both are
      T-bill ETFs; the seam is economically negligible).
    - Execution at signal-day close (no opens in the adjusted panel)
      instead of next-day open.
    - The deck's backtests are Nordea's internal model portfolios with
      much lower vol (2.36% / 4.98%) than any 0-100% TLT/BIL or HYG/IEF
      allocation can produce; they read like active-timing overlays
      with bounded tracking error. Our reconstruction implements the
      public spec as a probability-weighted allocation, so vol is
      structurally higher (TLT/HYG-driven). Return and hit rate are
      the comparable diagnostics.
  - Validation (see __main__ output; PIT timing: signal at month-end M-1
    held during month M):
    - Duration 2002-08 -> 2011-12 (113 months): 12m-forward hit 68.9%
      vs deck 67% -- the key match; 1m hit 42.9% (month-to-month
      direction is near a coin flip). Ann. return 4.79% vs deck 2.79%;
      vol 8.93% vs 2.36%; IR 0.54 vs 1.18. The vol/IR gap is the
      documented construction difference (deck = low-vol internal
      model portfolio; ours = 0-100% probability-weighted allocation).
    - Credit 2007-05 -> 2011-12 (56 months; HYG starts 2007-04-11, so
      the deck's full 2002-2011 window is not replicable with public
      ETFs): 1m hit 50.0% / 3m hit 61.1% / 12m hit 53.3% vs deck 68%;
      ann. return 9.05% vs deck 6.72%; vol 13.73% vs 4.98%;
      IR 0.66 vs 1.35. The 2007-2011 window is GFC-dominated and the
      raw-OAS value signal (no expected-default netting) buys into the
      2008 default wave, which explains the hit-rate shortfall.
    - Full history: duration_only 2002-08-31->2026-09-30: 2.64% /
      7.90% / Sharpe 0.37 / -21.71%; credit_only 2007-05-31->2026-09-30:
      4.43% / 8.53% / 0.55 / -25.50%; combined 2007-05-31->2026-09-30
      (starts when HYG data begins): 3.60% / 6.63% / 0.57 / -17.00%.

ALGORITHM INTUITION:
  A value investor with a momentum filter, expressed as a probability.
  The curve/OAS z-score says whether duration/credit is "cheap"; the
  momentum sign confirms the macro backdrop is supportive rather than
  deteriorating. The logistic turns the two standardized views into a
  probability, and the portfolio simply holds the risky leg in proportion
  to that probability - high conviction means a big tilt, a coin-flip
  read means a neutral 50/50 stance. It never makes binary all-in bets
  on weak signals.

WHEN IT WORKS:
  When valuation extremes mean-revert over the subsequent year and the
  momentum filter keeps the model out of value traps: steep curves ahead
  of easing cycles (2008, 2019-2020) for duration; wide spreads that do
  not end in default waves (2009, 2016, 2020 rebounds) for credit. The
  12-month-forward hit rate (~68% duration 2002-2011) is where the edge
  shows; month-to-month direction is close to a coin flip.
WHEN IT DOESN'T:
  When the value read is wrong about why spreads/curves moved: inverted
  curves that stay inverted while the Fed hikes (2004-2006) punish long
  duration; spread widening that precedes actual default waves makes the
  raw-OAS value signal buy too early (late 2008). Monthly hit rates near
  50% mean most of the return comes from a few big correct calls, and
  the probability weighting mutes but does not remove drawdowns.

PAPER-UNIQUE ITEMS:
  - Probability-weighted (not binary) duration/credit timing: position
    size = p itself, so conviction directly sets exposure.
  - Duration value = 10Y-2Y steepness z-score (36m); momentum = sign of
    SPY 3m return, added directly inside the logistic.
  - Credit value = HY OAS z-score (36m) net of expected defaults (deck);
    momentum = momentum in expected defaults, proxied here by
    -sign(3m spread change).
  - Deck backtests (2002-2011): duration hit 67%, 2.79%/2.36%/IR 1.18;
    credit hit 68%, 6.72%/4.98%/IR 1.35.

DRAWDOWN ANATOMY (all [observed]; full-history run, see __main__):
  - Duration-only: Jul 2020 - Sep 2026 episode, -21.7% (trough Oct
    2022). Cause: 2022 inflation bear - fastest hiking cycle in
    decades. Mechanism: deeply inverted curve pushed p below 0.5
    (correct underweight direction), but probability weighting cannot
    go short, so a ~30-40% TLT stub rode the drawdown; recovery took
    until Sep 2026.
  - Duration-only: Dec 2008 - Dec 2011 episode, -13.9% (trough Dec
    2009). Cause: 2009 whipsaw. Mechanism: long duration into the 2008
    rally (correct), then a steep curve kept p high while TLT sold off
    -21% in 2009 on the risk rebound; the momentum term flipped too
    late at monthly cadence.
  - Duration-only: Apr 2013 - Jul 2014 episode, -10.6% (trough Dec
    2013). Cause: taper tantrum. Mechanism: curve steepness read as
    value while the Fed repriced; monthly signals lagged the tantrum.
  - Credit-only: Apr 2008 - Jul 2009 episode, -25.5% (trough Nov
    2008). Cause: GFC default wave. Mechanism: the raw-OAS value signal
    (no expected-default netting - documented deviation) read blown-out
    spreads as extreme cheapness and held high HYG weight into the
    wave; the spread-momentum term leaned against it but the z-score
    dominated. This is the cost of the omitted default adjustment.
  - Credit-only: Jul 2021 - Sep 2024 episode, -16.4% (trough Sep 2022).
    Cause: 2022 bear (rates + spreads). Mechanism: both legs fell;
    probability weighting stayed near 50/50 with no short leg.
  - Credit-only: Jan 2020 - Jul 2020 episode, -8.4% (trough Mar 2020).
    Cause: COVID flash crash. Mechanism: monthly cadence cannot react
    intra-month; spreads gapped wider after the signal date.
  - Combined: worst is Jul 2020 - Sep 2026, -17.0% (trough Sep 2022) -
    the 50/50 blend halves the GFC credit drawdown but inherits the
    2022 duration episode; second/third are the GFC credit aftershocks
    (-10.0%, -8.3%, both recovered by mid-2009).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename -
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: plots/strategy_nordea_<mode>.png dashboards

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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "HYG", "IEF", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": ["nordea_cache.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_NAME = "nordea_cache.parquet"  # data/nordea_cache.parquet via ensure_cache

Z_MONTHS = 36  # trailing window for value z-scores (spec: 3 years)
MOM_MONTHS = 3  # momentum lookback in months (spec: 3m)
COST_BPS = 0.0002  # 2 bps on traded value
BIL_START = "2007-05-30"  # BIL inception; SHY backfills the cash leg before

NORDEA_MODE_REGISTRY = {
    "nordea_duration_only": {
        "label": "Nordea TAA duration model: P(bonds beat cash) -> TLT vs BIL",
        "which": "duration",
        "tickers": {
            "duration": "TLT",
            "cash": "BIL",
            "cash_backfill": "SHY (before BIL inception 2007-05-30)",
            "momentum": "SPY",
            "curve": "FRED DGS10-DGS2 (monthly)",
        },
    },
    "nordea_credit_only": {
        "label": "Nordea TAA credit model: P(credit beats govt) -> HYG vs IEF",
        "which": "credit",
        "tickers": {"credit": "HYG", "govt": "IEF", "spread": "FRED BAMLH0A0HYM2 (monthly)"},
    },
    "nordea_combined": {
        "label": "Nordea TAA combined: 50% duration model + 50% credit model",
        "which": "combined",
        "tickers": {
            "duration": "TLT",
            "cash": "BIL",
            "cash_backfill": "SHY (before BIL inception 2007-05-30)",
            "momentum": "SPY",
            "curve": "FRED DGS10-DGS2 (monthly)",
            "credit": "HYG",
            "govt": "IEF",
            "spread": "FRED BAMLH0A0HYM2 (monthly)",
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NordeaTAA": ["nordea_duration_only", "nordea_credit_only", "nordea_combined"]}

MODE_PARAMS = list(NORDEA_MODE_REGISTRY)


def _logit(x):
    return 1.0 / (1.0 + np.exp(-x))


def _zscore(s, window=Z_MONTHS):
    return (s - s.rolling(window).mean()) / s.rolling(window).std(ddof=1)


def load_nordea_cache(prices_daily=None):
    """Month-end inputs from the linked cache (auto-built on first use).

    Returns (m, curve, oas): m = month-end adjusted closes for
    SPY/TLT/IEF/BIL/SHY/HYG; curve = 10Y-2Y spread; oas = HY OAS.
    The cache is registered in data/ensure_cache.py and regenerates via
    data/pull_nordea_prices.py if missing/empty - never silently
    degraded. A missing builder fails loudly by design.
    """
    import sys as _sys

    _sys.path.insert(0, HERE)
    from data.ensure_cache import ensure_cache

    path = ensure_cache(CACHE_NAME)
    c = pd.read_parquet(path)
    tickers = ["SPY", "TLT", "IEF", "BIL", "SHY", "HYG"]
    if prices_daily is not None:
        m = prices_daily[[t for t in tickers if t in prices_daily.columns]]
        m = month_end(m[m.notna().any(axis=1)], "last")
    else:
        m = c[[f"px_{t}" for t in tickers]].rename(columns={f"px_{t}": t for t in tickers})
    curve = c["fred_DGS10"] - c["fred_DGS2"]
    oas = c["fred_BAMLH0A0HYM2"]
    return m, curve, oas


from taa_common.metrics import monthly_stats_v2 as monthly_stats


class NordeaTAA(Algo):
    """Nordea (2016): probability-weighted duration / credit TAA models."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="nordea_duration_only", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.which = self.config.get("which", "duration")
        self._m = None
        self._curve = None
        self._oas = None

    @classmethod
    def from_registry(cls, mode="nordea_duration_only", **kwargs):
        key = mode.lower()
        if key not in NORDEA_MODE_REGISTRY:
            raise ValueError(f"Unknown Nordea mode: {mode}")
        cfg = NORDEA_MODE_REGISTRY[key].copy()
        cfg.update(kwargs)
        return cls(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        return []

    def _load(self, prices_daily=None):
        if prices_daily is not None:
            self._m, self._curve, self._oas = load_nordea_cache(prices_daily)
            return self._m, self._curve, self._oas
        if self._m is None:
            self._m, self._curve, self._oas = load_nordea_cache()
        return self._m, self._curve, self._oas

    # ----------------------------------------------------------
    # Signals (PIT: everything used at month-end M is known at M)
    # ----------------------------------------------------------
    def _duration_probability(self, m, curve):
        z = _zscore(curve)
        mom = np.sign(m["SPY"] / m["SPY"].shift(MOM_MONTHS) - 1.0)
        # exactly-flat momentum is neutral: fall back to value-only
        p = _logit(z + mom.fillna(0.0))
        p = p.where(mom.notna())
        return p

    def _credit_probability(self, oas):
        z = _zscore(oas)
        mom = -np.sign(oas - oas.shift(MOM_MONTHS))  # widening = bad
        # exactly-flat spread momentum is neutral: fall back to value-only
        p = _logit(z + mom.fillna(0.0))
        p = p.where(mom.notna())
        return p

    def _monthly_weights(self, m, curve, oas):
        r = m.pct_change(fill_method=None)
        idx = m.index
        cols = ["TLT", "BIL", "SHY", "HYG", "IEF", "SPY"]
        W = pd.DataFrame(0.0, index=idx, columns=cols)

        p_dur = self._duration_probability(m, curve).reindex(idx)
        p_cred = self._credit_probability(oas).reindex(idx)

        for i, dt in enumerate(idx):
            if i == 0:
                continue  # no signal before the first month
            sig_dt = idx[i - 1]  # signal formed at prior month-end
            # Convention A (runner): W is decision-aligned — the weights
            # decided at month-end sig_dt are stored AT sig_dt (row i-1),
            # so the runner's B.shift(1) lets signal_{i-1} earn month i's
            # return. (Storing at row i double-lags by a full month.)
            w = {}
            # No weights before sufficient history. A sleeve is "ready"
            # only when its signal exists AND both legs have a realized
            # return for the holding month. The combined mode requires
            # BOTH sleeves ready, so it starts when HYG data begins
            # (2007-05).
            sig_dur = p_dur.get(sig_dt, np.nan)
            cash_col = "BIL" if np.isfinite(r["BIL"].get(dt, np.nan)) else "SHY"
            dur_ready = (
                np.isfinite(sig_dur)
                and np.isfinite(r["TLT"].get(dt, np.nan))
                and np.isfinite(r[cash_col].get(dt, np.nan))
            )
            sig_cred = p_cred.get(sig_dt, np.nan)
            cred_ready = (
                np.isfinite(sig_cred)
                and np.isfinite(r["HYG"].get(dt, np.nan))
                and np.isfinite(r["IEF"].get(dt, np.nan))
            )
            if self.which == "duration" and dur_ready:
                w["TLT"] = sig_dur
                w[cash_col] = 1.0 - sig_dur
            elif self.which == "credit" and cred_ready:
                w["HYG"] = sig_cred
                w["IEF"] = 1.0 - sig_cred
            elif self.which == "combined" and dur_ready and cred_ready:
                w["TLT"] = 0.5 * sig_dur
                w[cash_col] = 0.5 * (1.0 - sig_dur)
                w["HYG"] = 0.5 * sig_cred
                w["IEF"] = 0.5 * (1.0 - sig_cred)
            if w:
                for col, val in w.items():
                    W.iloc[i - 1, W.columns.get_loc(col)] = val

        # no weights before sufficient history: drop leading AND trailing
        # all-zero rows (the in-progress month has no signal yet)
        held = W.abs().sum(axis=1) > 1e-12
        if not held.any():
            return W.iloc[0:0]
        W = W.loc[held.idxmax() : held[::-1].idxmax()]
        # keep only assets actually used
        used = [c for c in W.columns if (W[c].abs() > 1e-12).any()]
        return W[used]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        if prices_daily is None:
            m, curve, oas = self._load(None)
        else:
            m, curve, oas = self._load(prices_daily)
        W = self._monthly_weights(m, curve, oas)
        r = m.pct_change(fill_method=None).reindex(W.index)
        # Convention A: W is decision-aligned, so the portfolio return for
        # month i uses the target decided at month-end i-1 (mirror the
        # runner's B.shift(1)).
        port = pd.Series(0.0, index=W.index)
        Ws = W.shift(1)
        for col in W.columns:
            port = port + Ws[col] * r[col].fillna(0.0)
        port = port.fillna(0.0)
        traded = W.diff().abs().sum(axis=1)
        traded = traded.copy()
        traded.iloc[0] = float(W.abs().sum(axis=1).iloc[0])  # entry turnover
        # The rebalance to W[i] trades at end of month i; charge it against
        # month i+1, the first month the new target earns.
        net = port - COST_BPS * traded.shift(1).fillna(0.0)
        equity = initial_wealth * (1.0 + net.fillna(0.0)).cumprod()
        X = (1.0 + r[W.columns]).fillna(1.0)
        res = AlgoResult(X, W, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        res._p_dur = self._duration_probability(m, curve)
        res._p_cred = self._credit_probability(oas)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=None)
        else:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


__all__ = ["NordeaTAA", "NORDEA_MODE_REGISTRY"]


def _hit_rates(p, r_risky, r_safe):
    """1m / 3m / 12m-forward hit rates of the directional call."""
    p = p.dropna()
    ex = (r_risky - r_safe).reindex(p.index)
    out = {}
    for fwd, name in ((1, "1m"), (3, "3m"), (12, "12m")):
        o = ex.rolling(fwd).sum().shift(-fwd + 1) if fwd > 1 else ex
        df = pd.DataFrame({"p": p, "o": o}).dropna()
        df = df[df["p"] != 0.5]
        out[name] = (float(np.mean(np.sign(df["p"] - 0.5) == np.sign(df["o"]))), len(df))
    return out


def main():
    from utils_plotting import plot_standard_dashboard

    print("Nordea (2016) Multi-Asset TAA models: duration / credit [LABELED RECONSTRUCTION]")
    results = {}
    algos = {}
    for mode in MODE_PARAMS:
        algo = NordeaTAA.from_registry(mode)
        algos[mode] = algo
        try:
            res = algo.run_monthly_direct()
        except Exception as e:
            print(f"{mode:22s} FAILED: {e}")
            continue
        results[mode] = res
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:22s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%}"
        )

    # ---- validation vs deck backtests (pure sleeves) ----
    def _validate(res, m, p, r_risky, r_safe, win, deck_label):
        m.pct_change(fill_method=None)
        hits = _hit_rates(p.reindex(win), r_risky.reindex(win), r_safe.reindex(win))
        rp = res._port_net.reindex(win).dropna()
        ann = (1 + rp).prod() ** (12 / len(rp)) - 1
        vol = rp.std() * np.sqrt(12)
        print(
            f"  {deck_label} (n={len(rp)}): "
            f"hit1m={hits['1m'][0]:.1%} hit3m={hits['3m'][0]:.1%} "
            f"hit12m={hits['12m'][0]:.1%} | ret={ann:.2%} vol={vol:.2%} "
            f"IR={ann / vol:.2f}"
        )

    if "nordea_duration_only" in results:
        algo = algos["nordea_duration_only"]
        res = results["nordea_duration_only"]
        m = algo._m
        r = m.pct_change(fill_method=None)
        cash_r = r["SHY"].where(m.index < BIL_START, r["BIL"])
        _validate(
            res,
            m,
            res._p_dur,
            r["TLT"],
            cash_r,
            pd.date_range("2002-08-31", "2011-12-31", freq="ME"),
            "duration 2002-08->2011-12  [deck: hit 67% / 2.79% / 2.36% / IR 1.18]",
        )
    if "nordea_credit_only" in results:
        algo = algos["nordea_credit_only"]
        res = results["nordea_credit_only"]
        m = algo._m
        r = m.pct_change(fill_method=None)
        _validate(
            res,
            m,
            res._p_cred,
            r["HYG"],
            r["IEF"],
            pd.date_range("2007-05-31", "2011-12-31", freq="ME"),
            "credit 2007-05->2011-12  [deck: hit 68% / 6.72% / 4.98% / IR 1.35 on 2002-2011; HYG starts 2007-04]",
        )

    # ---- plots ----
    for mode, res in results.items():
        algo = algos[mode]
        m = algo._m
        r = m.pct_change(fill_method=None)
        equity = res._equity
        # benchmark: SPY total return (util labels it "Benchmark (S&P 500)")
        bench = (1.0 + r["SPY"]).cumprod()
        out = os.path.join(HERE, "plots", f"strategy_nordea_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Nordea TAA {mode} [reconstruction]",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot -> {out}")
        except Exception as e:
            print(f"  plot skipped: {e}")
    sys.exit(0)


if __name__ == "__main__":
    main()
