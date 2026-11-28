#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Source: Prometheus (@AahanPrometheus / @prometheusmacro), "Basic Trend
    Following: Primer", X thread, Feb 7, 2026 (23 tweets). ThreadReader
    unroll (read live 2026-11-08):
    https://threadreaderapp.com/thread/2020234019108266368.html
    (also served as PDF at
    https://github.com/tradingstrategy-ai/docs/raw/refs/heads/master/articles/basic-trend-following-primer.pdf).
    Literature: docs/literature/web/prometheus-basic-trend/ (source.md +
    full thread text; NO full-page PDF — not producible from this
    environment, no live browser; precedent: eomspread / trinitypub).
  - Status: practitioner thread, NOT a paper. No published backtest
    numbers exist — the only performance claim is qualitative (tweet 22):
    "It performs pretty well. Outpaces beta and cuts the drawdowns quite
    a bit." Validation here is therefore against the thread's own
    60/15/15/10 benchmark blend (the prometheus_beta mode) over the same
    window, not against a published figure.
  - What we implemented: the thread's four steps, literally:
      1. Benchmark/beta = 60% stocks / 15% bonds / 15% gold / 10% bitcoin
         (tweet 4).
      2. Two-speed binary trend per asset on 1-month and 6-month
         lookbacks: both rising -> full position; opposed -> half
         position; both negative -> flat. No shorts (tweets 9-10).
         "Rising" = month-end close above the close 1 (resp. 6) months
         ago — the thread says "price are rising over both periods",
         with no moving average mentioned; verified against the thread
         text 2026-11-08.
      3. Risk parity: weight each asset inverse to its volatility,
         equal expected returns assumed ("asset weight = expected/vol
         relative to rest of universe"); the binary trend signal scales
         the risk-parity weight (tweets 13-15).
      4. Dynamic leverage / vol cap: max volatility 15%; target vol
         scaled by breadth — 8 trend signals (2 per asset); all 8
         positive -> 15% vol, 4 positive -> 7.5%, 0 positive -> 0%
         (cash) (tweets 17-20).
  - Universe: SPY (stocks), TLT (bonds), GLD (gold), BTC-USD (bitcoin).
    TLT chosen over AGG for the bond leg (long duration, the more
    trend-sensitive leg; documented builder choice). BTC-USD is the
    spot price from the repo panel (starts 2014-09-17), NOT an ETF —
    the thread says "bitcoin" without naming a vehicle; a spot series
    gives the longest history. BIL is the cash sleeve (monthly return
    used for uninvested weight) and the Sharpe risk-free rate.
  - Validation targets: NONE published. Benchmark comparison over the
    base window (Apr 2015-Oct 2026, 139 months), 0 bps, Sharpe excess
    over monthly BIL; measured 2026-11-08 (this build):
      prometheus_base:  CAGR 12.51%, Vol 9.70%, Sharpe 1.07,
        MaxDD -13.55%, Calmar 0.92.
      prometheus_beta:   CAGR 17.68%, Vol 14.21%, Sharpe 1.08,
        MaxDD -26.27%, Calmar 0.67.
      prometheus_nobtc (Jun 2005-Oct 2026, 257m; GLD inception Nov 2004
        binds the start): CAGR 7.94%, Vol 7.77%, Sharpe 0.81,
        MaxDD -13.19%, Calmar 0.60; on the common 139m window vs beta:
        6.51%/0.59/-10.85% vs beta 17.68%/1.08/-26.27%.
    Verdict: PARTIAL. The drawdown claim is confirmed decisively
    (MaxDD roughly halved: -13.55% vs -26.27%; Calmar 0.92 vs 0.67) but
    the "outpaces beta" claim is NOT confirmed in the unlevered build:
    base trails beta by 5.17pp CAGR at a lower vol (9.70% vs 14.21%),
    Sharpe a dead heat (1.07 vs 1.08). The shortfall is mostly a vol
    effect, not a signal failure — see the levered diagnostic below.
  - LABEL (promotion, 2026-11-08): RISK-MANAGED DIVERSIFIER, NOT a
    beta-beater. This strategy is labeled a risk-managed diversifier in
    the docstring, the spec (docs/specs/strategy_prometheustrend.md),
    and the paper-map row. It halves the benchmark's drawdown at a
    near-identical Sharpe; it does NOT outpace beta on CAGR in either
    the unlevered build or the levered diagnostic. Never describe it
    as outpacing beta.
  - LEVERED DIAGNOSTIC (not a mode; run 2026-11-08 with the same code
    but the step-4 scale uncapped, i.e. the thread's rule as stated):
    CAGR 16.44%, Vol 13.13%, Sharpe 1.08, MaxDD -15.77%, Calmar 1.04;
    mean scale 1.00x, max scale 3.11x, levered in 47% of months. Even
    the author's levered form trails beta on CAGR by 1.24pp
    (16.44% vs 17.68%) at similar vol, with Sharpe identical (1.08 vs
    1.08) and MaxDD still far shallower (-15.77% vs -26.27%). So the
    thread's "outpaces beta" does not hold on CAGR in either form over
    2015-2026; it holds on drawdown and Calmar. The levered form needs
    up to ~3x leverage in calm periods — a real implementation cost
    (borrow, futures margin) not modeled here.
  - DEVIATION (material, library convention): the thread's step 4 is a
    LEVERAGE rule — scale exposure UP to reach the target vol when the
    risk-parity portfolio's vol is below target (in calm periods the
    4-asset RP vol is ~8-10%, so the author's program would run ~1.5x
    levered to reach 15%). This build does NOT lever: the vol scale is
    capped at 1.0 and the remainder sits in BIL. Library convention
    avoids leverage. Consequence: our base mode runs at materially lower
    vol (and lower return) than the author's program, so the "outpaces
    beta" claim is tested here in unlevered form only — a levered
    variant would be needed to test the thread's claim as stated.

ALGORITHM INTUITION:
  A trend overlay stacked on a diversified beta. The 60/15/15/10 blend
  already spans the popular zeitgeist assets (stocks, bonds, gold,
  bitcoin — the Paul Tudor Jones basket plus bonds, per the thread);
  the trend filter then sizes each leg down when its own trend breaks,
  so the portfolio adapts to the macro environment instead of riding
  every leg down. Risk parity replaces the arbitrary 60/15/15/10
  weights with equal risk contribution, so no single volatile leg
  (bitcoin) dominates the portfolio's risk. The vol-target step ties
  position sizing to conviction: the more of the 8 trend signals agree,
  the more diversified and confident the portfolio is, so the more risk
  it takes — up to the 15% cap. The bet: trends persist at 1-6 month
  horizons, assets have upward drift (hence no shorts), and equal risk
  contribution beats arbitrary weights when expected returns are
  unknowable.

WHEN IT WORKS:
  Persistent multi-month trends with broad agreement: e.g. a bull phase
  where stocks, gold and bitcoin all trend up together — all 8 signals
  positive, full risk-parity weights, 15% vol target, full participation.
  Works when trends are clean and breadth is high, and when the trend
  filter exits a leg early in a crash (the 1-month leg "gets you sized
  down", per the thread) while the 6-month leg keeps you participating
  in rallies off the lows. Gold and bonds trending up while stocks fall
  is the diversifying case the risk-parity weighting is built for.

WHEN IT DOESN'T:
  Choppy, whipsaw markets: the 1-month signal flips fast while the
  6-month signal lags, so legs sit at half weight through reversals and
  the portfolio is half-exposed to both the fall and the recovery.
  V-shaped crashes and recoveries are the worst case — the 1-month leg
  exits near the bottom, the 6-month leg exits late, and re-entry lags
  the bounce (both signals must turn positive for full weight). Sharp
  single-asset crashes (bitcoin -50% months) still hurt: risk parity
  caps bitcoin's risk share but does not eliminate it, and the trend
  filter only exits after the damage starts. In a calm, low-vol bull
  market the unlevered build sits below its 15% vol target and
  underperforms the author's (levered) program and possibly beta itself.

PAPER-UNIQUE ITEMS:
  - Two-speed binary trend: exactly two lookbacks (1m, 6m), three
    position states (1.0 / 0.5 / 0.0) per asset. The author states the
    lookbacks are "not optimal in any way" and "not a religion" — they
    reflect common behavioural tendencies, and the reader is invited to
    change them.
  - Risk parity with EQUAL expected returns assumed (weight ∝ 1/vol);
    the thread explicitly allows plugging in personal expected returns
    instead.
  - Vol target scaled LINEARLY by signal breadth: target = 15% x
    (positive signals / 8). Eight discrete vol levels, 0% to 15%.
  - No shorts, ever (cost and management burden; assets have upward
    drift, per the thread).
  - LABELED BUILDER CHOICES (the thread leaves these open):
    (A1) Trend scaling + renormalization: the per-asset risk-parity
      weight is multiplied by the trend factor (1.0/0.5/0.0) and the
      surviving weights are RENORMALIZED to sum to 1, so the trend
      filter reallocates across legs rather than leaving cash; the
      overall exposure level is set by step 4 (vol scaling) alone.
      Without renormalization the trend filter would double-count the
      de-risking (cash from step 3 AND from step 4).
    (A2) Risk-parity vol window: 63 trading days (3 months) trailing
      daily-return volatility per asset, measured at each month-end
      decision from data through that date. The thread gives no window.
    (A3) Portfolio vol for the step-4 scale: trailing 63-day covariance
      of daily returns on the common trading days (weekdays where all
      held assets have prices), annualized with sqrt(252); BTC weekend
      returns are excluded from the covariance (its own vol in A2 uses
      its full daily series). Scale = min(1, target_vol / port_vol).
    (A4) No leverage (see SOURCE deviation): scale capped at 1.0;
      remainder in BIL. The author's program levers up to the target;
      ours does not.
    (A5) Bond leg = TLT (long duration) rather than AGG; bitcoin leg =
      BTC-USD spot rather than an ETF (IBIT history starts Jan 2024,
      too short; BITO starts Oct 2021). Cash sleeve = BIL.
    (A6) Trend definition: close(t) vs close(t-1m) and close(t-6m) on
      month-end closes. The thread says "price are rising over both
      periods" with no moving average; this is the literal reading.
  - Replication status: labeled reconstruction of a practitioner thread
    (no paper, no published numbers). The prometheus_beta mode is the
    thread's own benchmark, implemented as a static 60/15/15/10 monthly
    rebalance over the same window.

DRAWDOWN ANATOMY:
  - Episode: 2022 Fed-tightening / inflation bear — the worst drawdown
    [observed, this build]. Base: peak Aug 2021 -> trough Aug 2022,
    -13.55%, recovery Feb 2024. Beta over the same episode: peak Dec
    2021 -> trough Sep 2022, -26.27%, recovery Dec 2023. Mechanism: the
    trend filter cut the SPY and BTC legs as their 1m/6m signals broke
    and the vol target fell with breadth, and risk parity kept any
    single leg from dominating — but stocks AND bonds fell together
    (the stock-bond correlation flipped), so the filter could only
    dampen the loss, not avoid it; gold did not offset enough. Lesson:
    trend + risk parity roughly halves the bear drawdown versus static
    beta, but a joint stock/bond decline still produces the strategy's
    worst episode. Calendar 2022: base -11.24% vs beta -23.02%.
  - Episode: 2015 China-devaluation / oil slide [observed, this build].
    Base: peak May 2015 -> trough Sep 2015, -8.66%, recovery Feb 2016.
    Mechanism: SPY and BTC trends broke together in the summer selloff;
    the 1-month leg sized down quickly but the 6-month leg held half
    weight through the fall, and TLT's rally only partly offset.
    Lesson: the two-speed design means the slow leg always rides part
    of a fast correction — the price of staying invested for V-shaped
    recoveries.
  - Episode: Q4 2018 selloff [observed, this build]. Base: peak Jan
    2018 -> trough Oct 2018, -7.74%, recovery May 2019 (beta -12.94%
    peak Jan 2018 -> trough Dec 2018). Mechanism: same as 2015 — the
    fast leg exited, the slow leg lagged, and the December flush hit
    the residual half-weights. Lesson [inferred]: in a grinding
    multi-month decline the half-weight state persists for months,
    which is why the drawdown is shallower than beta's but not small.
  - Non-episode: COVID crash, Feb-Mar 2020 [observed, this build].
    Base produced no top-3 drawdown in 2020 (its worst 2020 drawdown
    was shallower than the -7.74% 2018 episode) and finished 2020
    +25.68% — but beta finished 2020 +39.06%, mostly on bitcoin's
    rebound. Mechanism: the 1-month signals flipped in March and cut
    exposure into the crash, then re-entry lagged the V-recovery while
    BTC ripped. Lesson: the filter trades upside for downside
    protection; in a V-shaped crash-and-recovery it wins the crash and
    loses the bounce, which is exactly the CAGR gap vs beta.

WHERE TO FIND RESULTS:
  - Root file: strategy_prometheustrend.py (promoted 2026-11-08).
    The sandbox copy was removed; this root file is the only copy.
  - Spec: docs/specs/strategy_prometheustrend.md (builder-grade; per-mode
    parameter tables; panel contract: SELF_LOADING, runner panel ignored).
  - Paper map: data/paper_algorithm_map.csv, row "strategy_prometheustrend.py"
    (key on the file name, NOT the row number — row numbers shift).
  - Pinned panel: data/prometheustrend_daily.csv (daily closes
    SPY/TLT/GLD/BTC-USD/BIL from data/taa_prices.csv, from 2002-07-01),
    rebuilt by data/pull_prometheustrend_inputs.py and registered in
    data/ensure_cache.py; set PROMETHEUSTREND_REFRESH=1 to re-read the
    repo panel and rewrite it.
  - Literature: docs/literature/web/prometheus-basic-trend/ (source.md +
    full thread text; no full-page PDF — see SOURCE).
  - Smoke output: run `python3 strategy_prometheustrend.py`
    from the repo root; per-mode CAGR/Vol/Sharpe/MaxDD/Calmar print
    against the prometheus_beta benchmark over the same window.
  - CI test: tests/test_prometheustrend.py (constructs all 3 modes,
    runs prometheus_base end-to-end, sane-bounds checks).
  - Measured (first smoke run, 2026-11-08, 0 bps, Sharpe excess over
    monthly BIL; trailing partial month dropped — last complete month
    Oct 2026):
      prometheus_base (Apr 2015-Oct 2026, 139m): CAGR 12.51%,
        Vol 9.70%, Sharpe 1.07, MaxDD -13.55%, Calmar 0.92,
        Total +291.66%. Mean vol scale 0.756; scale < 1 in 53.2% of
        months. Breadth: 8/8 signals positive in 14 months, 0/8 in 3.
        Mean invested weights: SPY 0.385 / TLT 0.224 / GLD 0.267 /
        BTC-USD 0.103.
      prometheus_beta (same 139m): CAGR 17.68%, Vol 14.21%,
        Sharpe 1.08, MaxDD -26.27%, Calmar 0.67, Total +558.92%.
      prometheus_nobtc (Jun 2005-Oct 2026, 257m): CAGR 7.94%,
        Vol 7.77%, Sharpe 0.81, MaxDD -13.19%, Calmar 0.60,
        Total +413.52%. Mean vol scale 0.804.
    Levered diagnostic (same code, step-4 scale uncapped — the thread's
    rule as stated, NOT a mode): 16.44%/13.13%/1.08/-15.77%/1.04,
    max scale 3.11x. See SOURCE for the verdict.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.

  Promotion note (2026-11-08): any change to the lookbacks (1m/6m), trend factors
  (1.0/0.5/0.0), max vol (15%), vol window (63d), leverage cap, or
  universe -> PAPER-UNIQUE ITEMS (A1-A6) + SOURCE + WHERE TO FIND RESULTS;
  any change to the renormalization (A1) or vol-scaling (A3/A4) choice ->
  ALGORITHM INTUITION + PAPER-UNIQUE ITEMS; any change to the bond or
  bitcoin vehicle (A5) -> SOURCE + PAPER-UNIQUE ITEMS; new validation run
  -> WHERE TO FIND RESULTS + DRAWDOWN ANATOMY (replace the measured-numbers
  lines with the new run's figures, do not delete the thread's claim).
  Data refresh (PROMETHEUSTREND_REFRESH=1) re-reads data/taa_prices.csv
  and can move measured figures — re-run the smoke test and update the
  measured numbers whenever the pinned panel changes.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: repo root is HERE.
REPO = HERE
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads the
# pinned daily panel data/prometheustrend_daily.csv (builder
# data/pull_prometheustrend_inputs.py, rebuilt from data/taa_prices.csv).
# SELF_LOADING: the runner's panel is ignored by run().
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["prometheustrend_daily.csv"],
}

# Pinned daily panel (registered in data/ensure_cache.py; if missing the
# builder rebuilds it from data/taa_prices.csv — never silently degrade).
DAILY_CACHE = ensure_cache("prometheustrend_daily.csv")

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals.
# ---------------------------------------------------------------------------
PROMETHEUSTREND_MODE_REGISTRY = {
    "prometheus_base": {
        "label": "Prometheus Basic Trend Program (unlevered, Feb 2026 thread)",
        "tickers": {
            "stocks": "SPY",
            "bonds": "TLT",
            "gold": "GLD",
            "bitcoin": "BTC-USD",
            "cash": "BIL",
        },
        "beta_weights": {"SPY": 0.60, "TLT": 0.15, "GLD": 0.15, "BTC-USD": 0.10},
        "max_vol": 0.15,
        "vol_window": 63,
        "citation": (
            "Prometheus (@AahanPrometheus), 'Basic Trend Following: Primer', "
            "X thread Feb 7, 2026 — two-speed (1m/6m) binary trend, inverse-vol "
            "risk parity, vol target 15% scaled by signal breadth. No published "
            "numbers; validated vs the thread's own 60/15/15/10 beta."
        ),
    },
    "prometheus_beta": {
        "label": "Prometheus beta benchmark — static 60/15/15/10, monthly rebalance",
        "tickers": {
            "stocks": "SPY",
            "bonds": "TLT",
            "gold": "GLD",
            "bitcoin": "BTC-USD",
            "cash": "BIL",
        },
        "beta_weights": {"SPY": 0.60, "TLT": 0.15, "GLD": 0.15, "BTC-USD": 0.10},
        "max_vol": 0.15,
        "vol_window": 63,
        "citation": (
            "Prometheus thread tweet 4 — the benchmark blend the trend program "
            "claims to outpace with smaller drawdowns."
        ),
    },
    "prometheus_nobtc": {
        "label": "Prometheus Basic Trend Program, no bitcoin leg (longer history)",
        "tickers": {
            "stocks": "SPY",
            "bonds": "TLT",
            "gold": "GLD",
            "cash": "BIL",
        },
        "beta_weights": {"SPY": 0.60, "TLT": 0.15, "GLD": 0.15, "BTC-USD": 0.10},
        "max_vol": 0.15,
        "vol_window": 63,
        "citation": (
            "Same rule as prometheus_base on SPY/TLT/GLD only (6 signals, "
            "target vol 15% x breadth/6). Longer window (from Feb 2003) and "
            "cleaner validation without the bitcoin leg."
        ),
    },
}

MODE_REGISTRY = PROMETHEUSTREND_MODE_REGISTRY

# Daily closes, pinned (see _load_daily). Monthly closes are derived from
# this panel (ffill then month-end last). DAILY_CACHE is set above via
# ensure_cache().
PANEL_TICKERS = ["SPY", "TLT", "GLD", "BTC-USD", "BIL"]
DATA_START = "2002-07-01"  # TLT inception; BTC-USD joins 2014-09-17


# ---------------------------------------------------------------------------
# Data loading (repo panel data/taa_prices.csv; pinned daily cache)
# ---------------------------------------------------------------------------
def _download_daily():
    """Daily closes for the 5 panel tickers from data/taa_prices.csv."""
    df = pd.read_csv(
        os.path.join(REPO, "data", "taa_prices.csv"),
        usecols=["Date"] + PANEL_TICKERS,
        parse_dates=["Date"],
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df.index = pd.to_datetime(df.index)
    df = df.loc[DATA_START:]
    return df.replace(0, np.nan)


def _load_daily():
    """Pinned daily closes (set PROMETHEUSTREND_REFRESH=1 to re-read the
    repo panel and rewrite the cache)."""
    if os.path.exists(DAILY_CACHE) and os.environ.get("PROMETHEUSTREND_REFRESH") != "1":
        d = pd.read_csv(DAILY_CACHE, index_col=0, parse_dates=True)
        d.index = pd.to_datetime(d.index)
    else:
        d = _download_daily()
        os.makedirs(os.path.dirname(DAILY_CACHE), exist_ok=True)
        d.to_csv(DAILY_CACHE)
    return d


def _load_monthly(daily):
    """Month-end closes: forward-fill (last traded price) then month-end
    last. BTC's weekend closes make its month-end the last calendar day;
    equities take their last trading day of the month. Drops a trailing
    PARTIAL month: if the last daily observation is more than 2 calendar
    days before its month-end, that month's close is not a month-end
    close (e.g. a mid-month data vintage) and the row is dropped.

    §2.2 treatment (verified at promotion): month-end labels are calendar
    month-ends, NOT relabeled to the last equity trading day — deliberately.
    BTC-USD trades 7 days/week, so for this 4-asset universe the month's
    last trading day IS the last calendar day; relabeling to Friday would
    mislabel Sunday's BTC close as Friday's (2 days of lookahead on the
    BTC leg) or require recomputing BTC closes at Friday (different
    numbers). Equity legs already carry their last-trading-day closes via
    the ffill, and the decision uses only data through the labeled date —
    no lookahead. The synthetic monthly B/X encoding means the runner's
    shift(1) moves to the next monthly row, not a daily lag, so no
    rebalance is skipped or delayed by weekend labels."""
    m = daily.ffill().resample("ME").last()
    m.index = m.index.tz_localize(None)
    last_day = pd.to_datetime(daily.index.max())
    month_end = m.index[-1]
    if last_day < month_end - pd.Timedelta(days=2):
        m = m.iloc[:-1]
    return m


# ---------------------------------------------------------------------------
# Signal / weighting helpers
# ---------------------------------------------------------------------------
def _trend_factors(monthly, assets, i):
    """Binary two-speed trend at decision index i (month-end closes).

    Returns (factors, n_positive): per-asset factor 1.0 (both lookbacks
    rising), 0.5 (opposed), 0.0 (both falling); n_positive counts the
    positive 1m/6m signals across assets (0..2*len(assets)).
    """
    factors = {}
    n_pos = 0
    for a in assets:
        r1 = monthly[a].iloc[i] / monthly[a].iloc[i - 1] - 1.0
        r6 = monthly[a].iloc[i] / monthly[a].iloc[i - 6] - 1.0
        up1, up6 = r1 > 0, r6 > 0
        n_pos += int(up1) + int(up6)
        factors[a] = 1.0 if (up1 and up6) else (0.5 if (up1 or up6) else 0.0)
    return factors, n_pos


def _risk_parity_weights(daily, assets, dec_date, window):
    """Inverse-volatility weights from trailing `window` daily returns per
    asset (each asset on its own trading calendar), normalized to sum 1."""
    inv = {}
    for a in assets:
        s = daily[a].dropna()
        s = s.loc[s.index <= dec_date]
        r = s.pct_change(fill_method=None).dropna().iloc[-window:]
        vol = float(r.std())
        inv[a] = 1.0 / vol if vol > 0 else 0.0
    tot = sum(inv.values())
    if tot <= 0:
        return {a: 1.0 / len(assets) for a in assets}
    return {a: v / tot for a, v in inv.items()}


def _portfolio_vol(daily, assets, weights, dec_date, window):
    """Annualized vol of the weighted portfolio from trailing `window`
    daily returns on common trading days (weekdays where every held asset
    has a price), sqrt(252) annualization."""
    sub = daily[assets].copy()
    sub = sub.loc[sub.index <= dec_date]
    sub = sub.dropna()
    r = sub.pct_change(fill_method=None).dropna().iloc[-window:]
    if len(r) < 20:
        return float("nan")
    w = np.array([weights[a] for a in assets], dtype=float)
    cov = np.cov(r.to_numpy().T)
    var = float(w @ cov @ w)
    return float(np.sqrt(max(var, 0.0)) * np.sqrt(252.0))


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class PrometheusTrend(Algo):
    """Prometheus Basic Trend Program (promoted 2026-11-08).

    Monthly month-end signals per the Feb 7, 2026 thread. See module
    docstring for the full spec and labeled builder choices A1-A6.
    Labeled RISK-MANAGED DIVERSIFIER, NOT a beta-beater (see SOURCE).
    """

    SELF_LOADING = True

    def __init__(self, mode="prometheus_base", **kwargs):
        super().__init__(min_history_months=6, **kwargs)
        self.mode = mode.lower()
        if self.mode not in PROMETHEUSTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown PrometheusTrend mode: {mode}")
        # §2.6 (#193/#194): copy the registry entry AND its nested dicts —
        # never hold a reference to the shared MODE_REGISTRY.
        cfg = PROMETHEUSTREND_MODE_REGISTRY[self.mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["beta_weights"] = cfg["beta_weights"].copy()
        self.config = cfg

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PrometheusTrend":
        key = mode.lower()
        if key not in PROMETHEUSTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown PrometheusTrend mode: {mode}")
        kwargs.pop("mode", None)
        return PrometheusTrend(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        cfg = self.config
        tickers = cfg["tickers"]
        assets = [t for k, t in tickers.items() if k != "cash"]
        cash = tickers["cash"]
        window = cfg["vol_window"]
        max_vol = cfg["max_vol"]

        daily = _load_daily()
        monthly = _load_monthly(daily)
        mret = monthly.pct_change(fill_method=None)

        weights_rows = []
        scale_rows = []
        breadth_rows = []
        port_rows = []

        if self.mode == "prometheus_beta":
            # Static 60/15/15/10, monthly rebalance. Window matched to
            # prometheus_base (first return month Apr 2015) for a fair
            # comparison; BTC history is the binding constraint.
            w = pd.Series(cfg["beta_weights"])
            start = monthly.index.get_loc("2015-03-31")
            for i in range(start, len(monthly) - 1):
                dec = monthly.index[i]
                nxt = monthly.index[i + 1]
                r = float(w @ mret.loc[nxt, assets].to_numpy())
                weights_rows.append(pd.Series(w, name=dec))
                scale_rows.append(pd.Series({"scale": 1.0}, name=dec))
                breadth_rows.append(pd.Series({"breadth": 8}, name=dec))
                port_rows.append(pd.Series({"ret": r}, name=nxt))
        else:
            n_signals = 2 * len(assets)
            for i in range(6, len(monthly) - 1):
                dec = monthly.index[i]
                nxt = monthly.index[i + 1]
                # All assets need a full 6-month lookback; BTC starts
                # 2014-09-17, so the base mode's first decision is
                # Mar 2015 and its first return month Apr 2015.
                if monthly[assets].iloc[i - 6 : i + 1].isna().any().any():
                    continue
                factors, n_pos = _trend_factors(monthly, assets, i)
                rp = _risk_parity_weights(daily, assets, dec, window)
                # A1: trend-scale the RP weights, then renormalize.
                raw = {a: rp[a] * factors[a] for a in assets}
                tot = sum(raw.values())
                if tot <= 0:
                    # All trends negative: flat (100% cash).
                    w = pd.Series(0.0, index=assets)
                    scale = 0.0
                else:
                    w = pd.Series({a: v / tot for a, v in raw.items()})
                    # A3/A4: vol target scaled by breadth, scale capped
                    # at 1.0 (no leverage — library convention).
                    target_vol = max_vol * n_pos / n_signals
                    port_vol = _portfolio_vol(daily, assets, w.to_dict(), dec, window)
                    if not np.isfinite(port_vol) or port_vol <= 0:
                        scale = 1.0
                    else:
                        scale = min(1.0, target_vol / port_vol)
                r_assets = float(w @ mret.loc[nxt, assets].to_numpy())
                r_cash = float(mret.loc[nxt, cash]) if pd.notna(mret.loc[nxt, cash]) else 0.0
                r = scale * r_assets + (1.0 - scale) * r_cash
                weights_rows.append(pd.Series(w, name=dec))
                scale_rows.append(pd.Series({"scale": scale}, name=dec))
                breadth_rows.append(pd.Series({"breadth": n_pos}, name=dec))
                port_rows.append(pd.Series({"ret": r}, name=nxt))

        weights = pd.DataFrame(weights_rows)
        scales = pd.DataFrame(scale_rows)["scale"]
        breadth = pd.DataFrame(breadth_rows)["breadth"]
        port_ret = pd.DataFrame(port_rows)["ret"]
        equity = (1.0 + port_ret).cumprod()

        # RUNNER ENCODING (trinitypub / etfrot precedent): the runner
        # recomputes returns from B/X with no cost term, so run() returns a
        # synthetic single-column B/X (B = 1.0 on the mode column, X = 1 +
        # net monthly return). A leading flat row at the last pre-window
        # month-end makes AlgoResult's B.shift(1) reproduce the standalone
        # equity exactly. 0 bps costs, so gross = net.
        col = self.mode.upper()
        first_dec = weights.index[0]
        x_idx = pd.Index([first_dec]).append(port_ret.index)
        x_vals = np.r_[1.0, (1.0 + port_ret).to_numpy()]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.decision_weights = weights
        res.scales = scales
        res.breadth = breadth
        res.port_ret = port_ret
        res.equity_curve = equity
        self._last_result = res
        return res


__all__ = ["PrometheusTrend", "PROMETHEUSTREND_MODE_REGISTRY", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
def _stats(port_ret, rf_monthly):
    """CAGR / ann vol / Sharpe (excess over monthly BIL) / MaxDD / Calmar."""
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    rf = rf_monthly.reindex(port_ret.index)
    exc = port_ret - rf
    vol = float(port_ret.std() * np.sqrt(12.0))
    sharpe = float(exc.mean() / exc.std() * np.sqrt(12.0)) if exc.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    calmar = cagr / abs(maxdd) if maxdd < 0 else float("nan")
    return {
        "n": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
        "total": float(eq.iloc[-1] - 1.0),
        "final": float(eq.iloc[-1]),
    }


if __name__ == "__main__":
    daily = _load_daily()
    monthly = _load_monthly(daily)
    rf_m = monthly["BIL"].pct_change(fill_method=None)
    print("Prometheus Basic Trend Program — promoted validation (0 bps)")
    print("Thread claim (no published numbers): 'outpaces beta and cuts the drawdowns quite a bit'")
    print("Hurdle = prometheus_beta (static 60/15/15/10) over the same window.\n")
    results = {}
    for _mode in PROMETHEUSTREND_MODE_REGISTRY:
        _algo = PrometheusTrend.from_registry(_mode)
        _res = _algo.run()
        _st = _stats(_res.port_ret, rf_m)
        results[_mode] = (_res, _st)
        _w0d = _res.port_ret.index[0].date()
        _w1d = _res.port_ret.index[-1].date()
        print(f"{_mode}  window {_w0d} -> {_w1d} (n={_st['n']}m)")
        print(
            f"  CAGR={_st['cagr']:6.2%} Vol={_st['vol']:5.2%} Sharpe={_st['sharpe']:5.2f} "
            f"MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f} Total={_st['total']:6.2%}"
        )
        print(
            f"  equity check: AlgoResult final={_res.equity.iloc[-1]:.4f} vs standalone={_st['final']:.4f} (must match)"
        )
        if _mode != "prometheus_beta":
            print(
                f"  mean vol scale={_res.scales.mean():.3f}  (fraction of months at scale<1: {(_res.scales < 1).mean():.1%})"
            )
            print(f"  breadth distribution: {_res.breadth.value_counts().sort_index().to_dict()}")
            print(f"  mean invested weight by asset:\n{_res.decision_weights.mean().round(3).to_string()}")
    # Head-to-head vs beta on the overlapping window.
    _base_res, _base_st = results["prometheus_base"]
    _beta_res, _beta_st = results["prometheus_beta"]
    _common = _base_res.port_ret.index.intersection(_beta_res.port_ret.index)
    _bs = _stats(_base_res.port_ret.loc[_common], rf_m)
    _ts = _stats(_beta_res.port_ret.loc[_common], rf_m)
    print(
        f"\nHead-to-head (common window, n={len(_common)}m): base CAGR={_bs['cagr']:.2%} "
        f"Sharpe={_bs['sharpe']:.2f} MaxDD={_bs['maxdd']:.2%} | beta CAGR={_ts['cagr']:.2%} "
        f"Sharpe={_ts['sharpe']:.2f} MaxDD={_ts['maxdd']:.2%}"
    )
    print(
        f"  base - beta: CAGR {_bs['cagr'] - _ts['cagr']:+.2%}, Sharpe {_bs['sharpe'] - _ts['sharpe']:+.2f}, MaxDD {_bs['maxdd'] - _ts['maxdd']:+.2%}"
    )
    # nobtc vs beta on the nobtc window (beta restricted to same window).
    _nb_res, _nb_st = results["prometheus_nobtc"]
    _common2 = _nb_res.port_ret.index.intersection(_beta_res.port_ret.index)
    _ns = _stats(_nb_res.port_ret.loc[_common2], rf_m)
    _ts2 = _stats(_beta_res.port_ret.loc[_common2], rf_m)
    print(
        f"nobtc vs beta (common window, n={len(_common2)}m): nobtc CAGR={_ns['cagr']:.2%} "
        f"Sharpe={_ns['sharpe']:.2f} MaxDD={_ns['maxdd']:.2%} | beta CAGR={_ts2['cagr']:.2%} "
        f"Sharpe={_ts2['sharpe']:.2f} MaxDD={_ts2['maxdd']:.2%}"
    )
    print("Note: Sharpe is excess over monthly BIL; 0 bps costs; base/beta unlevered (scale capped at 1).")
