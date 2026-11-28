#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): tco1, tco1_notc moved to research/sandbox/sandbox_strategy_tco.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Transaction Cost Optimization (TCO1 / TCO2) — Online Portfolio Selection.

SOURCE:
  - Paper: "Transaction cost optimization for online portfolio selection"
    (Quantitative Finance, 2017; https://doi.org/10.1080/14697688.2017.1357831).
    The TCO framework integrates the L1 norm of successive allocation
    differences ||b_t - b_{t-1}||_1 with maximizing anticipated log return;
    the resulting convex problem yields two closed-form portfolio update
    formulas, TCO1 and TCO2.
  - Reference implementations (both read 2026-10-10):
      (a) shayandavoodii/onlineportfolioselection.jl, src/Algos/TCO.jl —
          formulas transcribed, BUT carries a bug: implements TCO1's
          forecast as raw x_t (momentum). Corrected per (b) and the paper.
      (b) Marigold/universal-portfolios, universal/algos/tco.py —
          VERIFIED ALIGNED 2026-10-10: single-step update diff = 0.0,
          TCO1 full trajectory diff = 0.0, TCO2 forecast diff = 1e-16.
          This implementation defaults TCO1 to type="reversal" (1/x_t),
          matching the paper's single-period mean reversion.
  - Status: labeled reconstruction (daily OLPS algorithm adapted to our
    backtest harness; universe is index members, not the paper's datasets).
  - Parameters from the APPLU 2024 comparison setup: TCO1: lam=10*gamma,
    eta=10; TCO2: lam=10*gamma, w=4, eta=10.
  - Default transaction cost gamma=2bps (0.0002): realistic large-cap spread.
    The paper evaluated at 0.5%; gamma is a constructor kwarg for sweeps.
  - Execution: execution="open" (default, honest) vs "close" (old behavior).
    Open model needs OHLCV: data/{index}_ohlcv.parquet (FMP
    stable/historical-price-eod/full, ever_members(index), 2015->now),
    regenerable via: python3 data/pull_ohlcv.py --index all
    (gitignored; ~1,700 FMP calls). FMP EOD is split-adjusted (verified on
    AAPL 4:1); dividend ex-dates show as small negative overnight gaps.
    Does NOT touch data/sp500_prices.parquet (close-only panel used by
    other strategies).

ALGORITHM INTUITION:
  TCO answers "how do I chase returns without churning myself to death?"
  Each day it forms a return forecast f, then moves the portfolio toward the
  forecast-implied weights — but through a soft-threshold (L1 proximal step):
  only forecasted moves larger than lam=10*gamma survive; smaller wiggles are
  zeroed out. The surviving adjustments are then projected back onto the
  simplex (long-only, fully invested). Both variants are MEAN-REVERSION
  forecasts: TCO1 predicts single-period reversion (yesterday's losers
  rebound: f = 1/x_t); TCO2 predicts multi-period reversion to a w-day
  simple moving average (f = SMA_t/p_t). The transaction cost never appears
  as a deduction in the update — it appears as the threshold lam that
  suppresses small trades.

  Salvage variants (2026-10-10, all TCO2-based, signal untouched):
  - tco2_maxwt: after the simplex projection, cap each name at 10% via
    water-filling (_cap_weights: sorted threshold search, excess
    redistributed proportionally). Attacks the concentration problem:
    raw TCO2 lets single names dominate, and the -64% to -92% drawdowns
    come largely from concentrated falling-knife bets.
  - tco2_volcap: vol-targeting overlay — scale exposure to 15% annualized
    (trailing 20d vol, s = min(1, target/vol), applied with 1-day lag).
    Both returns and turnover costs scale with exposure.
  - tco2_trendfilter: only hold TCO2 positions when SPY > 200d SMA
    (data/spy_daily.parquet, FMP EOD); otherwise all cash at 0%.
    The idea: don't run mean-reversion against a downtrend tape.

WHEN IT WORKS:
  Choppy mean-reverting markets where daily reversals are real (TCO1 buys
  yesterday's losers; TCO2's SMA-reversion forecast buys dips below trend).
  The paper's headline result is turnover reduction: TCO2 ~155 vs OLMAR
  ~323 on DJIA (1990s-2000s data, where daily mean reversion was stronger).
  tco2_maxwt works best where raw TCO2's concentration is most punishing
  (nasdaq100: the cap turns -80% MaxDD into -40%).

WHEN IT DOESN'T:
  Sharp V-reversals: TCO2's reversion forecast can catch falling knives
  (2020 COVID crash, 2022 bear market). Sustained trends: TCO1's
  mean-reversion forecast fights the tape, bleeding on every up day.
  High lam (high assumed cost) makes the portfolio sticky and slow to
  adapt. On 2015-2026 data the daily mean-reversion edge has largely
  decayed vs the paper's era — both variants underperform buy-and-hold.
  tco2_trendfilter does NOT rescue the signal: gating mean-reversion on
  an uptrend tape leaves you in cash during the rebounds that pay for
  the strategy (2026-10-10: hurts on sp500/nasdaq100).

PAPER-UNIQUE ITEMS:
  Update formulas transcribed from onlineportfolioselection.jl, CORRECTED
  2026-10-10 (Maulin's challenge): the Julia reference implements TCO1's
  forecast as the raw last relative f = x_t (momentum), but the paper and
  the OLPS literature describe TCO1 as SINGLE-PERIOD MEAN REVERSION, i.e.
  f = 1/x_t (predict yesterday's losers rebound). Multiple independent
  sources confirm: the MDPI Genetic Mean Reversion paper states "The TCO-1
  uses the daily returns" for "single-period mean reversion"; the
  universal-portfolios Python implementation defaults TCO1 to
  type="reversal". The Julia package appears to carry this bug. Our TCO1
  now uses f = 1/x_t. TCO2's SMAR forecast was already correct
  (multi-period mean reversion to SMA).
    f       = 1/x_t                    (TCO1, single-period mean reversion)
            = (1/w) * sum_{k=0}^{w-1} p_{t-k}/p_t   (TCO2, SMAR)
    v       = f / sum(b_hat * f);  vbar = mean(v)
    b_tilde = eta * (v - vbar)
    b_{t+1} = b_hat + sign(b_tilde) * max(|b_tilde| - lam, 0)
    b_{t+1} = simplex_project(b_{t+1})
    b_hat   = x_t * b_{t+1} / sum(x_t * b_{t+1})     (price drift)
  Deviations from the reference:
  1. Simplex projection: the Julia code solves a QP (JuMP/Ipopt); we use the
     closed-form Duchi et al. (2008) projection (sort + threshold), which is
     the exact minimizer of the same problem.
  2. The reference does NOT deduct transaction costs from the equity curve
     (gamma enters only via lam); our backtest additionally deducts
     gamma (default 2bps) on half-turnover for honest reporting. The _notc
     modes skip the deduction to isolate the update rule's effect.
  3. Universe: fixed PIT index members at start date intersected with
     tickers having complete price history (the reference uses fixed
     complete datasets like DJIA). Coverage limits are documented per index.
  4. Rebalancing is daily (the paper's native OLPS frequency), via the
     repo's run_daily_direct pattern — not the repo's usual monthly cadence.
  5. Execution model (Maulin's correction, 2026-10-10): the paper and the
     Julia reference assume you trade at the close price you signal on.
     execution="open" (default) implements honest next-open execution:
       - signal/weights computed at close_t (paper's signal untouched);
       - overnight t->t+1: hold the OLD pre-rebalance portfolio, earning
         open_{t+1}/close_t (the overnight gap is borne as implementation
         shortfall, not wished away);
       - at open_{t+1}: trade to new weights, paying
         gamma * ||b_next - b_open||_1/2 where b_open is the
         overnight-drifted old portfolio;
       - intraday: new weights earn close_{t+1}/open_{t+1}.
     Day t+1 net = (b_old . o_{t+1}) * (b_new . c_{t+1}) * (1 - g*to) - 1.
     execution="close" keeps the old fantasy accounting for comparison.
  6. lam override: constructor kwarg lam decouples the update's stickiness
     from the deducted cost (default lam=10*gamma per the paper).
  7. Salvage overlays (2026-10-10, additive modes only):
     - tco2_maxwt: 10% single-name cap via _cap_weights (sorted threshold
       search; proportional redistribution; feasibility guard at 1/n).
     - tco2_volcap: 15% vol target, trailing-20d realized vol, 1-day lag.
     - tco2_trendfilter: SPY > 200d SMA gate (data/spy_daily.parquet,
       FMP EOD pulled 2026-10-10); cash at 0% when off (no T-bill credit).
     - _drift returns zeros (not uniform) for the all-cash state; this
       never triggers in the original modes (positive relatives).

DRAWDOWN ANATOMY:
  Validated 2015-01-02 -> 2026-10-09 on FMP OHLCV (see WHERE TO FIND RESULTS).
  The strategy's worst episodes are cost-driven, not signal-driven:
  - With the paper's 0.5% cost rate, ALL modes bleed catastrophically:
    tco1 net -24% to -52% CAGR / -94% to -99.98% MaxDD across indexes.
    Mechanism: 57-184x/year turnover x 0.5% = 28-92%/year cost drag.
    This is a slow bleed, not a crash — the equity curve grinds down daily.
  - 2026-10-10: two corrections landed the same day. (1) Honest next-open
    execution (Maulin's correction): the close-execution backtest was
    harvesting unharvestable overnight moves. (2) TCO1 forecast fix: the
    implementation had been running MOMENTUM (f=x_t, a Julia-package bug);
    the paper specifies single-period MEAN REVERSION (f=1/x_t). With both
    corrections, sp500 tco1 at 2bp: -8.48% CAGR / -93.7% MaxDD. The
    mean-reversion edge that powered the paper's 1990s-2000s results has
    decayed on modern data — daily reversals in large caps were arbitraged
    away post-decimalization/HFT.
  - Pre-cost (gross), worst drawdowns: tco1 -58% to -92%, tco2 -70% to -91%.
    Both variants' deep drawdowns come from mean-reversion forecasts
    catching falling knives (2020 COVID crash, 2022 bear market).
  Lesson: the L1 soft-threshold does NOT suppress turnover enough on
  volatile modern data (we observe 57-199/year vs the paper's ~10/year on
  DJIA). The paper's edge does not replicate on 2015-2026 data.
  - 2026-10-10 salvage: the concentration diagnosis. Raw TCO2's worst
    drawdowns come from single-name falling-knife bets allowed by the
    unconstrained simplex projection. tco2_maxwt (10% cap) cuts MaxDD
    roughly in half on all indexes (sp500 -91.7% -> -40.8%, nasdaq100
    -80.0% -> -39.5%, dow30 -69.8% -> -36.1%) while RAISING CAGR
    (sp500 0.65% -> 7.43%, nasdaq100 5.58% -> 15.43%). The cap is doing
    the work the L1 threshold was supposed to do. But correlation with
    equal-weight buy-and-hold is 0.91-0.95: this is a better-behaved
    market proxy, not a diversifier. Cap choice is twitchy
    (non-monotonic in sensitivity sweeps) — do not overclaim.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_tco.py")
  - Full library run: data/final_summary_report.csv
  - Validation 2026-10-10, HONEST next-open execution, 2bp costs, FMP OHLCV,
    2015-01-02 -> 2026-10-09 (default settings):
    dow30:      tco1  2.55%/0.23/-62.0% | tco2  5.23%/0.32/-69.8% | to 111/70/yr
                EQW-BH 10.68%/0.69/-36.5%
    nasdaq100:  tco1  2.88%/0.28/-84.8% | tco2 10.42%/0.45/-79.4% | to 159/96/yr
                EQW-BH 15.20%/0.83/-31.3%
    sp500:      tco1  1.01%/0.37/-94.4% | tco2  0.65%/0.34/-91.7% | to 197/116/yr
                EQW-BH 10.15%/0.62/-40.9%
    Close-vs-open at 2bp (the fantasy premium):
                dow30 tco1 10.07% -> 2.55% | nasdaq100 tco1 11.32% -> 2.88%
                sp500 tco1 26.80% -> 1.01% | sp500 tco2 31.44% -> 0.65%
    Cost sweep (open exec, tco1): dow30 0bp 4.83% / 2bp 2.55% / 10bp -5.71%;
      nasdaq100 tco2 0bp 12.54% / 2bp 10.42% / 10bp 2.43%.
    lam override (sticky lam=0.05 + honest 2bp): no rescue —
      dow30 tco1 3.85%, sp500 tco1 2.24%.
    Verdict: NEGATIVE result, stronger than before. TCO does NOT survive
    honest execution at realistic costs: nothing beats buy-and-hold on any
    index (CAGR or Sharpe), and drawdowns are 2-3x worse. The close-execution
    edge was unharvestable overnight momentum. Do NOT promote as a viable
    strategy; kept as a documented negative.
  - Salvage validation 2026-10-10, same setup (open exec, 2bp, FMP OHLCV):
    tco2_maxwt:      sp500  7.43%/0.45/-40.8% | n100 15.43%/0.78/-39.5%
                     dow30  8.73%/0.56/-36.1% | to 84-108/yr
    tco2_volcap:     sp500  1.25%/0.16/-52.4% | n100 -0.84%/0.04/-37.0%
                     dow30  3.64%/0.30/-27.8% | to = base (scaled exposure)
    tco2_trendfilter: sp500 -2.05%/0.20/-89.2% | n100 -2.89%/0.10/-66.2%
                     dow30  3.49%/0.28/-34.9% | to 55-90/yr
    tco2_maxwt yearly (n100): 2016:+10.7% 2017:+31.7% 2018:+5.3%
      2019:+34.8% 2020:+37.3% 2021:+1.8% 2022:-23.2% 2023:+53.3%
      2024:+10.8% 2025:+19.1% 2026:+8.8%. Positive 9/11 years.
    Verdict: tco2_maxwt is the best TCO variant (beats raw tco2 everywhere;
    matches EQW-BH on n100: 15.43%/0.78 vs 15.23%/0.83) but corr 0.91-0.95
    vs buy-and-hold = no diversification value. tco2_volcap halves
    drawdowns at the cost of returns (no Sharpe gain). tco2_trendfilter
    does not help (dropped as an idea; mode kept for the record).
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

import numpy as np
import pandas as pd

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
# The trading universe is PIT index members (dynamic, via members_on), so
# no fixed tickers are declared; price/open/volume data comes from the
# FMP OHLCV parquet panels below.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "spy_daily.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# Paper parameters (APPLU 2024 comparison setup)
# GAMMA default 2bps: realistic large-cap spread cost. The paper evaluated
# at 0.5% (its era's assumption); our sweep keeps gamma as a kwarg.
GAMMA = 0.0002  # default transaction cost rate (2bps)
ETA = 10  # smoothing parameter
W_TCO2 = 4  # SMA window for TCO2

MODE_PARAMS = {
    "tco2": {"variant": 2, "deduct_costs": True},
    "tco2_notc": {"variant": 2, "deduct_costs": False},
    # Salvage variants (2026-10-10): tco2 with risk overlays. All keep the
    # paper's TCO2 signal untouched; overlays act on the resulting weights.
    "tco2_volcap": {"variant": 2, "deduct_costs": True, "volcap": True},
    "tco2_maxwt": {"variant": 2, "deduct_costs": True, "maxwt": True},
    "tco2_trendfilter": {"variant": 2, "deduct_costs": True, "trendfilter": True},
}


def _cap_weights(b, cap):
    """Cap each weight at `cap`, redistributing excess proportionally among
    uncapped names (preserving the signal's relative weights).

    Solved by sorted threshold search: with b sorted descending, if the top
    k names are capped at `cap`, the rest scale by c = (1-k*cap)/tail_sum;
    consistency requires exactly the top k exceed cap/c. The consistent k
    is found by scanning k = 0..n-1. If n*cap < 1 (infeasible), the cap is
    relaxed to 1/n. Returns zeros for zero input.
    """
    b = np.asarray(b, dtype=float).copy()
    s = b.sum()
    if s == 0:
        return b
    b /= s
    n = len(b)
    cap = max(cap, 1.0 / n)  # feasibility guard
    idx = np.argsort(-b)
    bs = b[idx]
    out = b.copy()
    for k in range(n):
        tail_sum = bs[k:].sum()
        rem = 1.0 - k * cap
        if tail_sum <= 0 or rem <= 0:
            continue
        c = rem / tail_sum
        thresh = cap / c
        kc = int((bs > thresh * (1.0 + 1e-12)).sum())
        if kc == k:
            out[idx[:k]] = cap
            out[idx[k:]] = c * bs[k:]
            break
    else:
        # No consistent k (pathological); fall back to uniform.
        return np.full(n, 1.0 / n)
    out /= out.sum()
    return out


def project_simplex(v):
    """Exact Euclidean projection of v onto the probability simplex.

    Duchi et al. (2008) closed form: sort descending, find the threshold
    rho, subtract theta, clip at zero. This is the exact minimizer of the
    QP the Julia reference solves with JuMP/Ipopt.
    """
    n = v.shape[0]
    u = np.sort(v)[::-1]
    cssv = np.cumsum(u)
    cond = u - (cssv - 1.0) / np.arange(1, n + 1) > 0
    rho = np.nonzero(cond)[0][-1]
    theta = (cssv[rho] - 1.0) / (rho + 1.0)
    return np.maximum(v - theta, 0.0)


def smar_forecast(prices, w):
    """SMAR predicted relative prices: (1/w) * sum_{k=0}^{w-1} p_{t-k}/p_t.

    prices: (n_assets, w) array of closes ending at t. Returns (n_assets,)
    predicted relative vector. Transcribed from pred_relpr(::SMAR) in the
    Julia reference (which works in relative-price space; this is the
    algebraically identical price-level form).
    """
    sma = prices.mean(axis=1)
    last = prices[:, -1]
    return sma / last


class TCO(Algo):
    """Transaction Cost Optimization (TCO1/TCO2) online portfolio selection."""

    PRICE_TYPE = "absolute"

    def __init__(
        self,
        mode='tco2',
        index="sp500",
        gamma=GAMMA,
        execution="open",
        lam=None,
        vol_target=0.15,
        max_wt=0.10,
        trend_window=200,
        **kwargs,
    ):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if execution not in ("open", "close"):
            raise ValueError("execution must be 'open' or 'close'")
        self.mode = mode
        self.variant = MODE_PARAMS[mode]["variant"]
        self.deduct_costs = MODE_PARAMS[mode]["deduct_costs"]
        self.index = index
        self.gamma = gamma
        # Paper: soft-threshold lam = 10 * gamma. lam override decouples the
        # update's stickiness from the deducted cost (experiment: sticky
        # portfolio + honest costs).
        self.lam = lam if lam is not None else 10 * gamma
        self.eta = ETA
        self.w = W_TCO2
        self.execution = execution
        # Salvage overlays (additive; only active in their modes)
        self.volcap = MODE_PARAMS[mode].get("volcap", False)
        self.maxwt_cap = max_wt if MODE_PARAMS[mode].get("maxwt", False) else None
        self.trendfilter = MODE_PARAMS[mode].get("trendfilter", False)
        self.vol_target = vol_target  # annualized vol target for volcap
        self.trend_window = trend_window  # SMA window for trendfilter (SPY)

    @classmethod
    def from_registry(cls, mode='tco2', **kwargs):
        return cls(mode=mode, **kwargs)

    def _load_ohlcv(self):
        """Load this index's OHLCV panel (data/{index}_ohlcv.parquet).

        MultiIndex columns (field, ticker); fields include open/high/low/
        close/volume. Regenerable via: python3 data/pull_ohlcv.py --index all
        (FMP stable/historical-price-eod/full, ever_members(index)).
        """
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}. Generate it with:\n  python3 data/pull_ohlcv.py --index {self.index}")
        df = pd.read_parquet(path)
        return df["Open"], df["Close"], df["Volume"]

    def _universe(self, closes, opens=None):
        """PIT index members at the first date, intersected with tickers
        having complete price history from that date (TCO needs a complete
        relative-price matrix, like the paper's fixed datasets). In open
        execution mode, opens must be complete too."""
        start = closes.index[0].date().isoformat()
        members = members_on(self.index, start)
        if not members:
            # Prices predate membership data (starts 1996-01-01): fall back
            # to earliest membership snapshot.
            members = members_on(self.index, "1996-01-01")
        avail = [t for t in members if t in closes.columns]
        sub = closes.loc[:, avail]
        complete = [t for t in avail if sub[t].notna().all()]
        if opens is not None:
            osub = opens.loc[:, [t for t in complete if t in opens.columns]]
            complete = [t for t in osub.columns if osub[t].notna().all()]
        return complete

    def _update_weights(self, b_hat, f):
        """TCO soft-threshold update (transcribed from the Julia reference).

        b_next = simplex_project(b_hat + sign(b_tilde) * max(|b_tilde|-lam, 0))
        with b_tilde = eta * (v - vbar), v = f / (b_hat . f).
        """
        denom = np.dot(b_hat, f)
        v = f / denom if denom != 0 else np.full_like(b_hat, 1.0 / len(b_hat))
        vbar = v.mean()
        b_tilde = self.eta * (v - vbar)
        b_next = b_hat + np.sign(b_tilde) * np.maximum(np.abs(b_tilde) - self.lam, 0.0)
        b_next = project_simplex(b_next)
        if self.maxwt_cap is not None:
            # tco2_maxwt: cap single-name concentration (water-filling).
            b_next = _cap_weights(b_next, self.maxwt_cap)
        return b_next

    @staticmethod
    def _drift(relatives, b):
        """Drift portfolio b by price relatives (transcribed b̂ func).

        Returns zeros if b is all cash (s == 0); cash does not drift.
        (s == 0 with b != 0 would require zero prices, which cannot happen.)
        """
        d = relatives * b
        s = d.sum()
        if s == 0:
            return np.zeros_like(b)
        return d / s

    def _trend_signal(self, index, px=None):
        """SPY trend filter signal: True where SPY close > 200d SMA.

        Returns a boolean Series aligned to `index` (the strategy's trading
        days). Signal at close_t uses data through t only (no lookahead).
        Prefers SPY from the supplied px panel; falls back to
        data/spy_daily.parquet (FMP EOD, pulled 2026-10-10).
        """
        if px is not None and "SPY" in px.columns:
            spy = px["SPY"].dropna().sort_index()
        else:
            path = os.path.join(HERE, "data", "spy_daily.parquet")
            spy = pd.read_parquet(path)["close"].sort_index()
        spy = spy.reindex(index, method="ffill")
        sma = spy.rolling(self.trend_window, min_periods=self.trend_window).mean()
        sig = (spy > sma).fillna(True)  # warmup: default to "on"
        return sig

    def _vol_overlay(self, rets_gross, turnover):
        """Vol-targeting overlay: scale exposure to vol_target annualized.

        s_t = min(1, vol_target / realized_vol_t), realized vol = trailing
        20d std of gross returns (known at close_t, applied to day t+1 via
        shift). Both returns and turnover costs scale with exposure.
        Returns (rets_net_series, exposure_series).
        """
        vol = rets_gross.rolling(20, min_periods=20).std() * np.sqrt(252)
        s = (self.vol_target / vol).clip(upper=1.0).fillna(1.0)
        s_lag = s.shift(1).fillna(1.0)
        if self.deduct_costs:
            rets_net = (1.0 + s_lag * rets_gross) * (1.0 - self.gamma * s_lag * turnover) - 1.0
        else:
            rets_net = s_lag * rets_gross
        return rets_net, s_lag

    def _run_close(self, px, initial_wealth=1.0):
        """Original close-execution engine: trade at close_t, earn the full
        close_t -> close_{t+1} move on the new weights. Kept for comparison;
        execution="open" is the honest default."""
        tickers = self._universe(px)
        if len(tickers) < 2:
            raise ValueError(f"TCO needs >=2 tickers; got {len(tickers)}")
        px = px[tickers].copy()
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T  # (n_assets, n_days)

        # Relative prices x_t = p_t / p_{t-1}
        X = P[:, 1:] / P[:, :-1]

        # Warmup: w days for TCO2's SMA; TCO1 needs 1. Start uniform.
        w = self.w if self.variant == 2 else 1
        b_hat = np.full(n, 1.0 / n)  # b̂_t: drifted portfolio entering day t

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: w + 1, :] = 1.0 / n

        # tco2_trendfilter: SPY 200d SMA gate; signal[t] known at close_t.
        trend_sig = self._trend_signal(px.index, px) if self.trendfilter else None
        if trend_sig is not None:
            # Warmup respects the gate too (cash at 0% when off).
            off = ~trend_sig.iloc[: w + 1].to_numpy()
            B_d.iloc[: w + 1, :] = np.where(off[:, None], 0.0, 1.0 / n)
            if off[0]:
                b_hat = np.zeros(n)

        turnover = np.zeros(n_days)

        # Day indices: at end of day t (0-based into px), using data up to t,
        # choose b for day t+1. X column j corresponds to px day j+1.
        for t in range(w, n_days - 1):
            # --- forecast f (transcribed from x̃ₜ₊₁func) ---
            if self.variant == 1:
                f = 1.0 / X[:, t - 1]  # single-period mean reversion (paper)
            else:
                f = smar_forecast(P[:, t - w + 1 : t + 1], self.w)

            if trend_sig is not None and not trend_sig.iloc[t]:
                b_next = np.zeros(n)  # gate off: all cash
            else:
                b_next = self._update_weights(b_hat, f)

            # --- turnover & costs ---
            # Recorded at day t (end-of-day-t rebalance). B_d[t] = decided at
            # end of day t, held during t+1 via shift(1) in returns (repo
            # convention, cf. strategy_rsi2.py). Fixed 2026-10-10: was t+1,
            # which lagged every decision a day in P&L.
            to = np.abs(b_next - b_hat).sum() / 2.0
            turnover[t] = to

            # --- apply day t+1 return (gross; costs applied in post-processing) ---
            x_next = X[:, t]  # relatives for day t+1

            # --- drift b̂ for next day (transcribed from b̂ₜfunc) ---
            b_hat = self._drift(x_next, b_next)

            B_d.iloc[t, :] = b_next

        # Fill any trailing NaN
        B_d = B_d.ffill().fillna(1.0 / n)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # Gross returns from weights (zero-weight rows = cash at 0%).
        rets_gross = (B_d.shift(1) * (X_d - 1)).sum(axis=1).fillna(0)
        # Net returns: deduct gamma on one-way turnover (standard OLPS accounting:
        # S_{t+1} = S_t * (b_t . x_{t+1}) * (1 - gamma * ||b_{t+1} - bhat_t||_1/2)).
        # NOTE: AlgoResult/B*X is always GROSS of costs. Use equity_net for
        # cost-adjusted performance. The _notc modes match B*X exactly.
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        if self.volcap:
            # tco2_volcap: vol-targeting overlay on gross returns.
            rets_net, _ = self._vol_overlay(rets_gross, to_s)
        elif self.deduct_costs:
            rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        else:
            rets_net = rets_gross
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "close"
        res.daily_turnover = to_s
        res.equity_net = equity_net
        res.tickers_used = tickers
        return res

    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Honest next-open execution (Maulin's correction).

        Signal/weights are computed at close_t exactly as in _run_close
        (same forecast, same soft-threshold update — the paper's signal is
        untouched). Only the accounting changes:
          - overnight t -> t+1: hold the OLD pre-rebalance portfolio b_hat,
            earning open_{t+1} / close_t  (the overnight gap is borne, not
            wished away — this is the implementation shortfall);
          - at open_{t+1}: trade to the new weights b_next, paying
            gamma * ||b_next - b_open||_1 / 2 where b_open is the
            overnight-drifted old portfolio;
          - intraday t+1: hold b_next, earning close_{t+1} / open_{t+1}.
        Day t+1 net = (b_hat . o_{t+1}) * (b_next . c_{t+1})
                      * (1 - gamma * turnover) - 1.
        """
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"TCO needs >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy()
        # Align: same index, same columns, no gaps
        op = op.reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T  # (n_assets, n_days) closes
        O = op.to_numpy().T  # (n_assets, n_days) opens

        # Close-to-close relatives (signal uses these, as in the paper)
        X = P[:, 1:] / P[:, :-1]

        w = self.w if self.variant == 2 else 1
        b_hat = np.full(n, 1.0 / n)

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: w + 1, :] = 1.0 / n

        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)  # overnight wealth relatives
        id_rets = np.ones(n_days)  # intraday wealth relatives

        # tco2_trendfilter: SPY 200d SMA gate; signal[d] known at close_d.
        trend_sig = self._trend_signal(px.index, px) if self.trendfilter else None

        # Warmup days 1..w: hold uniform through overnight + intraday
        # (or cash at 0% when the trend gate is off).
        uni = np.full(n, 1.0 / n)
        for d in range(1, min(w + 1, n_days)):
            if trend_sig is not None and not trend_sig.iloc[d - 1]:
                continue  # cash: on_rets/id_rets stay 1.0
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])
        if trend_sig is not None and not trend_sig.iloc[w - 1] and w >= 1:
            # Enter the main loop in cash if the gate is off at warmup end.
            b_hat = np.zeros(n)
            B_d.iloc[w, :] = 0.0

        for t in range(w, n_days - 1):
            # --- forecast f (same signal as close engine) ---
            if self.variant == 1:
                f = 1.0 / X[:, t - 1]  # single-period mean reversion (paper)
            else:
                f = smar_forecast(P[:, t - w + 1 : t + 1], self.w)

            if trend_sig is not None and not trend_sig.iloc[t]:
                b_next = np.zeros(n)  # gate off: all cash
            else:
                b_next = self._update_weights(b_hat, f)

            # --- overnight: old portfolio earns open_{t+1} / close_t ---
            # (cash sleeve earns 1.0)
            o_next = O[:, t + 1] / P[:, t]
            on_ret = np.dot(b_hat, o_next) + (1.0 - b_hat.sum())
            on_rets[t + 1] = on_ret

            # --- trade at the open from the overnight-drifted portfolio ---
            b_open = self._drift(o_next, b_hat)
            to = np.abs(b_next - b_open).sum() / 2.0
            turnover[t + 1] = to

            # --- intraday: new weights earn close_{t+1} / open_{t+1} ---
            c_next = P[:, t + 1] / O[:, t + 1]
            id_ret = np.dot(b_next, c_next) + (1.0 - b_next.sum())
            id_rets[t + 1] = id_ret

            # --- pre-rebalance portfolio at close_{t+1} ---
            b_hat = self._drift(c_next, b_next)

            # B_d[t] = decided at end of day t (repo convention; P&L uses
            # on_rets/id_rets directly, so this is display-only).
            B_d.iloc[t, :] = b_next

        B_d = B_d.ffill().fillna(1.0 / n)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        if self.volcap:
            # tco2_volcap: vol-targeting overlay on gross returns.
            rets_net, _ = self._vol_overlay(rets_gross, to_s)
        elif self.deduct_costs:
            rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        else:
            rets_net = rets_gross
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
        # NOTE: AlgoResult's internal equity is close-execution based; for
        # execution="open" the honest series is equity_net below.
        res.equity_net = equity_net
        res.tickers_used = tickers
        return res

    def run_daily_direct(self, prices_daily, opens_daily=None, initial_wealth=1.0):
        """Dispatch on execution model.

        execution="close": trade at the signal close (old behavior).
        execution="open": next-open execution. Needs opens: pass opens_daily
          aligned to prices_daily, or omit to auto-load this index's OHLCV
          panel (data/{index}_ohlcv.parquet).
        """
        if prices_daily is None:
            return self._execute(None, opens_daily, initial_wealth)
        else:
            return self._execute(prices_daily, opens_daily, initial_wealth)

    def _execute(self, prices_daily, opens_daily, initial_wealth):
        if self.execution == "open":
            if opens_daily is None:
                opens, closes, _ = self._load_ohlcv()
                return self._run_open(closes, opens, initial_wealth=initial_wealth)
            return self._run_open(prices_daily, opens_daily, initial_wealth=initial_wealth)
        return self._run_close(prices_daily, initial_wealth=initial_wealth)

    def run(self, S, n_jobs=1, log_progress=True, opens=None):
        # Universe selection (PIT members ∩ complete history) happens inside
        # the engines; do NOT strip the full frame (503 columns with
        # ragged history would push the start date to the most recent listing).
        # NOTE: data/sp500_prices.parquet (close-only) is NOT used here and is
        # never modified — open mode reads data/{index}_ohlcv.parquet.
        res = self.run_daily_direct(S, opens_daily=opens)
        self._last_result = res
        return res


MODE_REGISTRY = {k: TCO for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TCO": ["tco2", "tco2_notc", "tco2_volcap", "tco2_maxwt", "tco2_trendfilter"]}

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = TCO.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
