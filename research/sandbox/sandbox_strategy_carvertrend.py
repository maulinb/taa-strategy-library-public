"""Rob Carver systematic trend — Starter System + EWMAC forecast framework.

SOURCE:
  Rob Carver (former Man AHL), "Systematic Trading" (Harriman House,
  2015), "Leveraged Trading" (2019), blog "This Blog is Systematic"
  (qoppac.blogspot.com), and his open-source pysystemtrade (GPL-3.0,
  github.com/pst-group/pysystemtrade). Captures saved in
  docs/literature/web/carver/ (source.md indexes them):
    * Starter System — blog, Dec 2020 archive: the system from
      Leveraged Trading ch. 6 specified in prose AND in published
      pysystemtrade code (single MAV rule, binary forecast, trailing
      stop, anti-whipsaw rule).
    * System archetypes / 20% vol target — blog, June 2022 archive
      (1E1S = starter system; FV = the continuous forecast system).
    * Chapter-15 fixed system — pysystemtrade
      systems/provided/futures_chapter15/futuresconfig.yaml:
      EWMAC scalars, forecast weights, FDM 1.31, vol target 20%,
      instrument weights, IDM 1.89 (verbatim copy in the literature
      folder).
    * EWMAC forecast scalars — "table 49 of the book", from Carver's
      own systematictradingexamples code: 2/8: 10.6, 4/16: 7.5,
      8/32: 5.3, 16/64: 3.75, 32/128: 2.65, 64/256: 1.87.
  Replication status: VERIFIED RULES, ADAPTED UNIVERSE. Every rule
  parameter below is pinned to the public artifacts above; the
  universe is adapted (see deviations). There is no vendor track
  record for an ETF version to validate against — Carver's published
  numbers are for futures portfolios (e.g. ch. 15 system account
  curve Sharpe 0.48 in pysystemtrade's own demo; June 2022 blog
  futures results at a 20% target). Validation here is therefore
  internal consistency (forecast calibration: mean |F| ~ 10, cap
  frequency, turnover) plus headline figures vs SPY buy-and-hold and
  a plain 10-month trend control on the same universe.
  DEVIATIONS (each labeled, none silent):
    D1 Universe: his ch. 15 futures (SOFR, US10, EUROSTX, V2X, MXP,
       CORN) mapped to panel ETFs SHY, IEF, IEV, VIXY, CORN. MXP
       (Mexican peso futures) has no series in our panel and is
       DROPPED; the remaining published weights are renormalised
       (divide by 0.765). VIXY (US VIX futures ETN) stands in for
       V2X (European vol futures) — different vol market, labeled.
    D2 Carry rule EXCLUDED. It is half the published ch. 15 forecast
       weight, but it needs futures roll yield, which does not exist
       in an ETF adjusted-close panel. The ch. 15 mode therefore
       runs the three EWMAC rules with their published weights
       renormalised to sum to 1 (0.42 / 0.16 / 0.42); the published
       FDM 1.31 (computed for the 4-rule blend incl. carry) is
       retained unchanged rather than re-estimated.
    D3 Vol estimate: Carver's robust/mixed vol — EWMA (span 35) of
       squared daily returns blended 70/30 with a 10-year EWMA vol
       (his Dec 2021 system description). Implemented on returns;
       his code works in price units, which is algebraically the
       same normalisation for the EWMAC rule.
    D4 Equal weights for the six-EWMAC blend (carver_ewmac_multi):
       Carver's own joint EWMACX system equally weights the
       individual forecasts (blog, June 2022). Its FDM is computed
       once by his formula 1/sqrt(w'Rw) from the pooled correlation
       of the six scaled forecasts across our universe and frozen
       (see EWMAC_MULTI_FDM) — his estimation method, not a fit to
       portfolio returns.
    D5 Starter-system position size: the blog code takes the size
       from the standard position-sizing stage with a binary
       forecast ("the binary position scaled for vol"). We size a
       trade exactly as the continuous system sizes a |F| = 10
       forecast (instrument weight x IDM x vol target / ann. vol),
       frozen at entry — the published "preliminary position".
    D6 No buffering, no trading-cost model, no position rounding:
       gross figures, matching the gross convention of the source
       posts' system comparisons. Turnover is reported so the cost
       exposure is visible.
    D7 His "reduce momentum forecasts when vol is above its historic
       level" overlay (Dec 2021 system) is NOT implemented; it is
       part of his current production system, not of either system
       built here.

ALGORITHM INTUITION:
  Two published systems, one philosophy: never bet on direction
  alone — scale every view by how risky the market is right now.
  (a) carver_simple, the Starter System: a binary 16/64 moving-
  average crossover opens a trade sized by entry-day volatility;
  the trade then lives or dies by a trailing stop 0.5 x annual vol
  from its best price. The signal is deliberately crude; the risk
  machinery (vol-sized entry, hard trailing exit, no same-direction
  re-entry after a stop-out) does the work.
  (b) The continuous framework (carver_ewmac_multi,
  carver_ch15_trend): each EWMAC horizon produces a forecast —
  (fast EWMA - slow EWMA) / volatility x scalar — calibrated so an
  average |forecast| is 10 and capped at +/-20. Forecasts are
  blended (diversification multiplier corrects for their mutual
  correlation), and the position in each instrument is
  (forecast/10) x instrument weight x IDM x 20% vol target /
  instrument vol. Stronger trend -> bigger position; riskier
  market -> smaller position; the portfolio targets 20% annual
  volatility by construction.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: sustained multi-month trends in any asset class (2008-style
  bond/equity divergence, 2022 rates selloff), where vol scaling
  keeps the book alive through the choppy start of a trend and the
  slow horizons (64/256) harvest the fat middle. Diversification
  across rates/equity/vol/commodity sleeves is the main engine —
  Carver's whole framework is built on it.
  Doesn't: range-bound, mean-reverting markets (2011-2015 style
  chop whipsaws the fast horizons and bleeds the starter system
  through repeated stop-outs); sudden V-shaped reversals (positions
  are largest exactly at trend peaks, by construction); and any
  period where the vol sleeve (VIXY) decays structurally — a long
  VIXY position in contango is a slow bleed that no trend signal
  fully offsets. The starter system additionally suffers when a
  trend reverses without first retracing 0.5 annual vol: it holds
  against its own flipped signal until the stop is hit (published
  behaviour — Oct 2021 example in the June 2022 post).

PAPER-UNIQUE ITEMS:
  - Forecast scalars are NOT fitted per instrument: one universal
    ladder (10.6 / 7.5 / 5.3 / 3.75 / 2.65 / 1.87, each a 1/sqrt(2)
    step) for every market, from the book's table 49.
  - Forecast cap +/-20 and target mean |F| = 10 — the entire
    position-sizing algebra keys off the forecast being on this
    scale (a forecast of 10 = "average conviction").
  - Vol target 20% and IDM 1.89 are the ch. 15 system's published
    constants, used for all modes (the starter included, via D5).
  - Instrument weights are the ch. 15 handcrafted weights
    (renormalised per D1), NOT equal weights and NOT optimised.
  - Starter stop: 0.5 x annual SD = 8 x daily vol (Xfactor 8 =
    0.5 x sqrt(256)); vol and stop gap frozen at entry; exits are
    stop-only; no re-entry in the direction of the previous trade.

DRAWDOWN ANATOMY:
  (Observed from the first build run, 2026-11-24: panel
  2011-01-04 -> 2026-11-19, trading from 2012-03-14 after the
  300-session warmup. Dates/depths observed; mechanisms inferred
  from the rule structure and per-instrument attribution.)
  - carver_ewmac_multi, -45.3%: peak 2014-10-15 -> trough
    2018-11-09. A four-year GRIND, not a crash: the trendless
    mid-2010s (oil bust, Aug-2015 break, Brexit, 2018 chop)
    whipsawed the fast horizons while slow horizons sat through
    repeated false starts; yearly -19% (2015) and -11% (2016).
    Lesson: the blend's enemy is chop duration, not gap risk —
    realised vol stayed on target (19.2%) while returns bled.
  - carver_ch15_trend, -38.3%: peak 2018-01-22 -> trough
    2018-11-07. Slow horizons (the only ones this mode holds)
    stayed long through Volmageddon and the Q4-2018 flush and
    were stopped out only by the trend itself reversing; -33.5%
    episode 2014-10-01 -> 2016-10-14 is the same mechanism in the
    mid-2010s chop. Realised vol 23.6% overshoots the 20% target —
    the retained carry-blend FDM (D2) inflates trend-only sizing.
  - carver_simple, -33.1%: peak 2022-07-22 -> trough 2023-07-06,
    and -32.1% peak 2014-10-15 -> trough 2016-11-04. Mechanism:
    repeated 0.5-annual-vol stop-outs in range-bound rates/equity
    (each stop costs ~0.5 sigma by design), plus the stop-only
    exit holding positions against flipped signals in slow
    reversals. The binary system's realised vol (15.0%) undershoots
    the 20% target because stopped-out capital sits flat — the
    same undershoot Carver reports for 1E1S (June 2022 post).

WHERE TO FIND RESULTS:
  Build report: goals/full-strategy-library-run-and-ranked-results/
  hidden_files/carver_build_2026-11-24.md (rules as pinned,
  forecast diagnostics, figures vs controls).
  Spec: docs/specs/strategy_carvertrend.md.
  Literature: docs/literature/web/carver/.
  Paper map row: added only if/when promoted to
  strategy_carvertrend.py.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe,
  rebalance rules, or data sources, you MUST update the
  documentation sections above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and
    PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new
    file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT
    DOESN'T
  - Source correction -> update SOURCE block and
    paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its
  code is worse than a file with no docs. When in doubt, mark a
  section "needs review" rather than leaving it wrong.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401

# ------------------------------------------------------------------
# Published constants (pinned — see SOURCE; do not retune)
# ------------------------------------------------------------------
LAST_CLOSE = "2026-11-19"  # Nov 20 rows are partial intraday bars.
VOL_TARGET = 0.20  # ch. 15 percentage_vol_target; June 2022 blog.
IDM = 1.89  # ch. 15 instrument_div_multiplier.
FORECAST_CAP = 20.0  # ch. 15 forecast_cap.
BUSINESS_DAYS = 256  # Carver's convention: annual vol = daily x 16.

# Chapter-15 futures -> panel ETF mapping (D1). MXP dropped (no
# panel series); weights renormalised over the kept 0.765.
CH15_INSTRUMENTS = {
    "SHY": ("SOFR", 0.117),
    "IEF": ("US10", 0.117),
    "IEV": ("EUROSTX", 0.20),
    "VIXY": ("V2X", 0.098),
    "CORN": ("CORN", 0.233),
}
_KEPT = sum(w for _, w in CH15_INSTRUMENTS.values())
INSTRUMENT_WEIGHTS = {t: w / _KEPT for t, (_, w) in CH15_INSTRUMENTS.items()}
UNIVERSE = list(CH15_INSTRUMENTS)

# EWMAC rules: (Lfast, Lslow, forecast scalar) — book table 49.
EWMAC_RULES = [
    (2, 8, 10.6),
    (4, 16, 7.5),
    (8, 32, 5.3),
    (16, 64, 3.75),
    (32, 128, 2.65),
    (64, 256, 1.87),
]
RULE_NAMES = [f"ewmac{lf}_{ls}" for lf, ls, _ in EWMAC_RULES]

# carver_ewmac_multi FDM (D4): 1/sqrt(w'Rw), w = 1/6 each, R = the
# pooled correlation matrix of the six scaled (capped) forecasts
# across the adapted universe over the build window. Computed once
# at build time (2026-11-24) by Carver's formula and frozen here;
# the build report shows the matrix (adjacent horizons ~0.9,
# fastest-vs-slowest 0.21; w'Rw = 0.677, FDM = 1.215 -> 1.22).
# Estimated by his method, never fitted to returns.
EWMAC_MULTI_FDM = 1.22

# carver_ch15_trend: published ch. 15 EWMAC forecast weights
# (0.21 / 0.08 / 0.21 of a blend whose other 0.50 was carry, D2),
# renormalised to the EWMAC-only blend; published FDM retained.
CH15_EWMAC_WEIGHTS = {"ewmac16_64": 0.42, "ewmac32_128": 0.16, "ewmac64_256": 0.42}
CH15_FDM = 1.31

WARMUP_SESSIONS = 300  # > 256 (slowest EWMA) + vol stabilisation.


def _load_panel(tickers) -> pd.DataFrame:
    """Adjusted closes from the repo panel, truncated to the last
    settled close. The panel index carries weekend/holiday rows
    where every ticker is NaN — dropped, then forward-filled."""
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    ).sort_index()
    px = px[tickers].loc[:LAST_CLOSE]
    px = px.dropna(how="all").ffill()
    return px


def _daily_vol(rets: pd.DataFrame) -> pd.DataFrame:
    """Carver's robust/mixed daily return volatility (D3):
    0.7 x EWMA(span 35) vol + 0.3 x EWMA(span 2560) vol of daily
    returns, min 10 observations."""
    sq = rets**2
    fast = np.sqrt(sq.ewm(span=35, min_periods=10).mean())
    slow = np.sqrt(sq.ewm(span=2560, min_periods=10).mean())
    return 0.7 * fast + 0.3 * slow


def _ewmac_scaled(price: pd.Series, vol_d: pd.Series, lfast: int, lslow: int, scalar: float) -> pd.Series:
    """One capped, scaled EWMAC forecast (book Appendix B):
    (EWMA_fast - EWMA_slow) / price / daily vol x scalar, cap +/-20.
    Vol here is in return units; Carver's code divides the price
    difference by vol in price units — the same ratio (D3)."""
    diff = price.ewm(span=lfast).mean() - price.ewm(span=lslow).mean()
    raw = (diff / price) / vol_d
    return (raw * scalar).clip(-FORECAST_CAP, FORECAST_CAP)


def _combine(scaled: pd.DataFrame, weights: dict, fdm: float) -> pd.Series:
    """Weighted average of capped rule forecasts x FDM, re-capped."""
    w = pd.Series(weights, dtype=float)
    comb = scaled[list(w.index)].mul(w, axis=1).sum(axis=1) * fdm
    return comb.clip(-FORECAST_CAP, FORECAST_CAP)


# ============================================================
# MODE REGISTRY
# ============================================================
CARVER_MODE_REGISTRY = {
    "carver_simple": {
        "label": "Carver Starter System (Leveraged Trading ch. 6): binary 16/64 SMA crossover, vol-sized entry, 0.5x annual-vol trailing stop, stop-only exit",
        "kind": "starter",
        "citation": (
            "Blog Dec 2020 (prose + published code) and June 2022 "
            "(1E1S archetype). Deviations D1, D5, D6 in the docstring."
        ),
    },
    "carver_ewmac_multi": {
        "label": "Carver EWMAC framework: six EWMAC horizons (2/8..64/256), book scalars, equal forecast weights, FDM, 20% vol target",
        "kind": "ewmac_multi",
        "citation": (
            "Systematic Trading ch. 7/8/10/11 + ch. 15 config constants. Deviations D1, D3, D4, D6 in the docstring."
        ),
    },
    "carver_ch15_trend": {
        "label": "Carver ch. 15 trend sleeve: EWMAC 16/64, 32/128, 64/256 at published weights (renormalised, carry excluded), FDM 1.31, 20% vol target",
        "kind": "ch15",
        "citation": (
            "pysystemtrade futures_chapter15 config, verbatim in "
            "docs/literature/web/carver/. Deviations D1, D2, D3, D6."
        ),
    },
}

MODE_REGISTRY = CARVER_MODE_REGISTRY


@dataclass
class CarverResults:
    B: pd.DataFrame  # daily exposures (applied t -> t+1)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    forecasts: pd.DataFrame | None  # combined forecast per instrument
    trades: pd.Series | None  # starter: closed-trade count per instrument


class CarverTrend(Algo):
    """Rob Carver's published trend systems, ETF-panel adaptation."""

    def __init__(self, kind="ewmac_multi", mode="carver_ewmac_multi", **kwargs):
        super().__init__(**kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CarverTrend":
        key = mode if mode in CARVER_MODE_REGISTRY else mode.lower()
        if key not in CARVER_MODE_REGISTRY:
            raise ValueError(f"Unknown Carver mode: {mode}")
        cfg = CARVER_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return CarverTrend(kind=cfg["kind"], mode=key, **kwargs)

    # ----------------------------------------------------------
    def _starter_weights(self, price: pd.Series, vol_d: pd.Series, instr_w: float) -> tuple[pd.Series, int]:
        """Starter System for one instrument (see docstring D5).

        Binary SMA(16)/SMA(64) crossover opens a trade sized as the
        continuous system sizes |F| = 10, frozen at entry. Exit is
        stop-only: 8 x entry-day daily vol (price points) from the
        high/low-water mark. After a stop-out, no re-entry in the
        same direction as the previous trade (published code).
        """
        px = price.to_numpy(dtype=float)
        vd = vol_d.to_numpy(dtype=float)
        sma_f = price.rolling(16).mean().to_numpy(dtype=float)
        sma_s = price.rolling(64).mean().to_numpy(dtype=float)
        w = np.zeros(len(px))
        in_trade = False
        dirn = 0
        size = 0.0
        hwm = 0.0  # best price since entry (max if long, min if short)
        gap = 0.0  # stop distance in price points, frozen at entry
        prev_dir = 0
        trades = 0
        for t in range(len(px)):
            if np.isnan(sma_s[t]) or np.isnan(vd[t]) or vd[t] <= 0:
                continue
            if in_trade:
                if dirn > 0:
                    hwm = max(hwm, px[t])
                    stopped = px[t] < hwm - gap
                else:
                    hwm = min(hwm, px[t])
                    stopped = px[t] > hwm + gap
                if stopped:
                    in_trade = False
                    prev_dir = dirn
                    dirn = 0
                    trades += 1
                    w[t] = 0.0
                else:
                    w[t] = dirn * size
                continue
            sig = np.sign(sma_f[t] - sma_s[t])
            if sig != 0 and sig != prev_dir:
                dirn = int(sig)
                sigma_ann = vd[t] * np.sqrt(BUSINESS_DAYS)
                size = IDM * instr_w * VOL_TARGET / sigma_ann
                gap = 8.0 * vd[t] * px[t]
                hwm = px[t]
                in_trade = True
                w[t] = dirn * size
        return pd.Series(w, index=price.index), trades

    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> CarverResults:
        prices = _load_panel(UNIVERSE).replace(0, np.nan)
        # Common valid period only (VIXY, last to launch, starts
        # 2011-01-04) — no zero-filling through warmup.
        prices = prices.dropna()
        rets = prices.pct_change()
        vol_d = _daily_vol(rets)

        B = pd.DataFrame(0.0, index=prices.index, columns=UNIVERSE)
        forecasts = None
        trades = None

        if self.kind == "starter":
            counts = {}
            for tkr in UNIVERSE:
                w, n = self._starter_weights(prices[tkr], vol_d[tkr], INSTRUMENT_WEIGHTS[tkr])
                B[tkr] = w
                counts[tkr] = n
            trades = pd.Series(counts)
        else:
            scaled = {}
            for (lf, ls, sc), name in zip(EWMAC_RULES, RULE_NAMES, strict=True):
                scaled[name] = pd.DataFrame(
                    {tkr: _ewmac_scaled(prices[tkr], vol_d[tkr], lf, ls, sc) for tkr in UNIVERSE}
                )
            if self.kind == "ewmac_multi":
                weights = {name: 1.0 / len(RULE_NAMES) for name in RULE_NAMES}
                fdm = EWMAC_MULTI_FDM
            else:  # ch15
                weights = CH15_EWMAC_WEIGHTS
                fdm = CH15_FDM
            forecasts = pd.DataFrame(
                {tkr: _combine(pd.DataFrame({n: scaled[n][tkr] for n in weights}), weights, fdm) for tkr in UNIVERSE}
            )
            sigma_ann = vol_d * np.sqrt(BUSINESS_DAYS)
            for tkr in UNIVERSE:
                B[tkr] = (forecasts[tkr] / 10.0) * IDM * INSTRUMENT_WEIGHTS[tkr] * VOL_TARGET / sigma_ann[tkr]

        # Warmup: no positions until every rule and the vol blend
        # have real history behind them.
        B.iloc[:WARMUP_SESSIONS] = 0.0
        B = B.replace([np.inf, -np.inf], np.nan).fillna(0.0)

        port_rets = (B.shift(1) * rets).sum(axis=1)
        equity = (1.0 + port_rets).cumprod()
        first = B.abs().sum(axis=1).gt(0).idxmax()
        equity = equity.loc[first:]
        return CarverResults(B=B, X=rets, equity=equity, forecasts=forecasts, trades=trades)


__all__ = [
    "CARVER_MODE_REGISTRY",
    "MODE_REGISTRY",
    "CarverResults",
    "CarverTrend",
    "EWMAC_RULES",
    "INSTRUMENT_WEIGHTS",
    "UNIVERSE",
]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    def _turnover(B: pd.DataFrame) -> float:
        """One-way annualised turnover, fraction of capital traded."""
        return float(B.diff().abs().sum(axis=1).mean() * 252.0 / 2.0)

    print("Carver trend systems — ETF adaptation, gross (0 bps), next-close")
    _window = None
    for _mode in CARVER_MODE_REGISTRY:
        _res = CarverTrend.from_registry(_mode).run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        _window = (_a, _b)
        print(f"{_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(
            f"  turnover={_turnover(_res.B):.2f}x/yr  mean gross exposure={float(_res.B.abs().sum(axis=1).mean()):.2f}"
        )
        if _res.forecasts is not None:
            _f = _res.forecasts.iloc[WARMUP_SESSIONS:]
            _cap = float((_f.abs() >= FORECAST_CAP - 1e-9).mean().mean())
            print(f"  mean |combined F|={float(_f.abs().mean().mean()):.2f}  cap-bound days={_cap:.1%}")
        if _res.trades is not None:
            print(f"  starter trades closed: {int(_res.trades.sum())} total {_res.trades.to_dict()}")

    # Controls on the same window: SPY buy-and-hold; plain 10-month
    # trend, equal weight over the adapted universe, long/flat.
    _px = _load_panel(UNIVERSE + ["SPY"]).dropna()
    _lo, _hi = _window
    _spy = _px["SPY"].loc[str(_lo) : str(_hi)]
    _spy_eq = _spy / _spy.iloc[0]
    _c, _s, _d, _a, _b = _stats(_spy_eq)
    print(f"CONTROL spy_buyhold: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")

    _uni = _px[UNIVERSE]
    _sma10 = _uni.resample("ME").last().rolling(10).mean()
    _me = _uni.resample("ME").last()
    _sig = (_me > _sma10).astype(float) / len(UNIVERSE)
    _B10 = _sig.reindex(_uni.index, method="ffill").shift(1).fillna(0.0)
    _r10 = _uni.pct_change()
    _eq10 = (1.0 + (_B10.shift(1) * _r10).sum(axis=1)).cumprod().loc[str(_lo) : str(_hi)]
    _eq10 = _eq10 / _eq10.iloc[0]
    _c, _s, _d, _a, _b = _stats(_eq10)
    print(f"CONTROL trend10m_universe: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
