#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MSCI MOMENTUM with CONDITIONAL (ADHOC) REBALANCING.

Implements the MSCI Momentum Indexes construction (MSCI Inc., "MSCI Momentum
Indexes Methodology", April 2025) including Appendix III's volatility-triggered
adhoc rebalancing rule, on a US large-cap proxy universe (S&P 500 PIT members).

Standard construction (Sections 2-3, simplified):
  - Semi-annual scheduled reviews (May and November).
  - At each review: 6-month and 12-month price momentum values (most recent
    month excluded), cross-sectionally standardized (z-scores, winsorized at
    +/-3); momentum score = 0.5 * z6 + 0.5 * z12.
  - Select the top 30% of eligible parent members by momentum score;
    weights proportional to max(score, 0).

Conditional (adhoc) rebalancing (Appendix III):
  - At every T-9 date (T = month-end), compute annualized parent-index
    volatility Vt = sqrt(250) * std(daily returns over trailing 3 months),
    measured as of the PREVIOUS month-end.
  - Monthly vol change: delta = Vt / Vt-1 - 1.
  - If delta > 95th percentile of historical monthly vol changes (expanding,
    point-in-time), an adhoc rebalance is triggered that month.
  - At adhoc dates only the 6-month price momentum value feeds the momentum
    score (instead of the 6m+12m blend used at scheduled reviews).

Modes:
  msci_condrebal — full Appendix III rule (scheduled + volatility-triggered
                   adhoc rebalances)
  msci_plain    — scheduled-only baseline (May/November, 6m+12m scores);
                   isolates the adhoc trigger's marginal effect

DEVIATIONS from the MSCI methodology (all documented, none silent):
  - D1: Universe is S&P 500 PIT members (data/sp500_prices.parquet); the
    methodology's parent is MSCI USA (large + mid cap, ~600 names). Ours is
    slightly narrower and large-cap-tilted.
  - D2: Parent index for the Vt trigger is SPY daily closes
    (data/turtle_etf_ohlc.parquet) rather than the MSCI USA index itself.
    Same information (cap-weighted US large cap); the trigger percentile is
    computed on the same SPY series, so the rule is self-consistent.
  - D3: Selection is top 30% BY COUNT of eligible members. MSCI's Appendix I
    uses a dynamic target-count rule; the 30% figure mirrors the index's
    long-run coverage and keeps the rule parameter-free.
  - D4: Weights are proportional to max(momentum score, 0) (floored,
    normalized). MSCI weights by momentum score x free-float market cap; no
    PIT market-cap panel exists in this repo, so the mcap leg is dropped.
  - D5: T-9 decision dates are evaluated with calendar T-9 snapped back to
    the prior trading day; the resulting adhoc portfolio is APPLIED at the
    month-end row (the monthly framework's granularity), i.e. up to ~9
    trading days after the methodology's pro-forma date. Conservative lag,
    documented here.
  - D6: Momentum values use trading-day offsets (6m = 126 trading days,
    12m = 252, 1m skip = 21) rather than calendar-month endpoints. Same
    skip-the-most-recent-month construction as the methodology.
  - D7: The 95th-percentile threshold needs history; no adhoc trigger fires
    until 12 monthly vol changes are observed (expanding window, strictly
    point-in-time). Backtest starts at the first scheduled review on/after
    24 months of panel data so the threshold is never computed on a stub
    history.
  - D8 (CORRECTED Nov 2026): the scheduled path used to compute z6/z12
    over the FULL panel (all ever-members, including stocks not in the
    index at the review and delisted names) and PIT-filter afterwards,
    so non-members' momentum polluted the standardization. It now
    standardizes over PIT members only, matching the adhoc path (which
    was always PIT-first). Effect: -0.11pp CAGR (condrebal) / -0.18pp
    (plain), -0.3pp MaxDD; the shipped numbers were slightly flattered
    by the lookahead.

SOURCE:
  - MSCI Inc. (2025), "MSCI Momentum Indexes Methodology", April 2025.
    https://www.msci.com/documents/10199/698e8a1a-541f-84e0-ea6c-d6fb22146e1f
    Sections 2-3 (construction, May/November reviews) and Appendix III
    (Conditional Rebalancing: Vt, delta, 95th-percentile trigger, 6m-only
    scores at adhoc dates) — rule text verified against the public
    methodology document, Oct 13 2026.
  - Status: methodology implementation (labeled). The methodology document
    publishes construction rules, not a single backtest figure, so there is
    no published CAGR/Sharpe/MaxDD to replicate. Validation is internal:
    (a) msci_plain vs msci_condrebal isolates the adhoc rule's marginal
    effect (expected: shallower drawdowns in vol-spike episodes at the cost
    of extra turnover); (b) both modes vs SPY buy-and-hold on the same
    window.
  - Our deviations: D1-D7 above. No transaction costs (MSCI index levels
    are gross of costs too at the construction layer; real implementation
    would pay the adhoc turnover).

ALGORITHM INTUITION:
  Standard cross-sectional momentum (winners keep winning) with a
  crash-brake: momentum's worst failure mode is holding stale winners into
  a volatility spike (2008, 2020). The Appendix III trigger detects the
  spike from the parent index's own volatility (delta > 95th percentile of
  history) and forces an early rebalance on FRESH 6-month momentum only —
  the 12-month leg would still be polluted by pre-crash winners. It is a
  volatility-conditioned refresh rate, not a timing overlay: the book stays
  fully invested in momentum stocks throughout.

WHEN IT WORKS:
  The trigger fires at genuine volatility spikes (2008-10, 2011-09,
  2020-03, 2018-03 all triggered in our backtest), delivering a fresher
  book months before the next scheduled review. In principle that
  freshness should cut the stale-winner drag in crashes; on our
  1997-2026 window the freshness was real but the payoff was not —
  condrebal trails plain by 0.85pp CAGR, so treat the "works" case as
  hypothesis, not evidence.

WHEN IT DOESN'T:
  V-shaped whipsaws: a vol spike that mean-reverts quickly triggers an
  adhoc rebalance into defensive 6m winners just before the snap-back —
  2020-04 (delta +238%) is the observed canonical case, and the 2001-10 /
  2002-08 triggers extended the dot-com drawdown vs plain. Slow grinds
  without vol spikes (2022) never trigger at all. In calm trending
  markets the trigger never fires and condrebal == plain by construction.
  High turnover in choppy regimes is the structural cost.

PAPER-UNIQUE ITEMS:
  - The Appendix III trigger itself: Vt from trailing-3m daily parent
    returns as of the previous month-end, delta = Vt/Vt-1 - 1, 95th
    percentile of the expanding monthly-delta history, evaluated at T-9.
  - Adhoc dates use 6-month-ONLY momentum scores (z6), scheduled reviews
    use the 0.5*z6 + 0.5*z12 blend — the asymmetry is the methodology's,
    not ours.
  - Semi-annual scheduled reviews in May and November (not quarterly).
  - Most-recent-month exclusion in both momentum values (short-term
    reversal guard), z-score standardization with +/-3 winsorization.

DRAWDOWN ANATOMY (msci_condrebal, measured 1997-05-30 -> 2026-10-09):
  - Episode 1: peak 2007-12-26, trough 2009-03-09, -53.87%, recovered
    2013-01-15. Cause: GFC momentum crash — pre-crisis winners
    (financials/energy) kept falling; the 2009 rebound favored prior
    losers the long-only book could not own. Mechanism: classic momentum
    reversal; the 2008-10 adhoc trigger (delta +56.7%) rotated to
    defensive 6m winners but the book still carried full equity beta
    into the March-2009 trough. [observed]
  - Episode 2: peak 2000-09-01, trough 2002-07-23, -50.28%, recovered
    2005-06-13. Cause: dot-com unwind — top momentum names were tech,
    the bust's epicenter. Mechanism: semi-annual scheduled reviews were
    too slow; the 2001-10 and 2002-08 adhoc triggers fired mid-decline
    and rotated into "less-bad" 6m winners, extending the episode vs the
    plain mode (whose trough came 2002-10-09 at -49.28%). [observed]
  - Episode 3: peak 2020-02-19, trough 2020-03-23, -35.74%, recovered
    2020-07-22. Cause: COVID crash — the fastest vol spike on record
    (delta +238% in April) fired back-to-back adhoc rebalances at the
    bottom on 6m-only scores, whipsawing into the snap-back. Mechanism:
    the trigger reacts to realized vol; a V-bottom punishes the refresh.
    [observed]
  Lesson: on this window the Appendix III brake does not buy crash
  protection for a long-only book — it buys freshness at the cost of
  whipsaw (condrebal trails plain by 0.85pp CAGR and draws down 1.3pp
  deeper). The trigger fires at the right moments (2008-10, 2020-03);
  the 6m-only rotation just cannot outrun equity beta.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    methodology source vs our construction, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: run `python3 strategy_msci_condrebal.py`
    (per-mode validation output below)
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
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from taa_common.signals import month_ends_from_panel as _month_ends
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
TURTLE_CACHE = os.path.join(DATA, "turtle_etf_ohlc.parquet")  # SPY daily, 1993+

# Methodology parameters
SKIP_M = 1  # most recent month excluded from momentum values (D6)
MOM6_M = 6  # 6-month momentum value
MOM12_M = 12  # 12-month momentum value
TD_PER_M = 21  # trading days per month (D6)
WINZ = 3.0  # z-score winsorization (methodology)
SELECT_FRAC = 0.30  # top 30% by count (D3)
SCHED_MONTHS = (5, 11)  # May / November semi-annual reviews
VOL_WINDOW = 63  # trailing 3 months of daily returns for Vt
TRIG_PCTL = 0.95  # 95th percentile of monthly vol changes
MIN_DELTA_HIST = 12  # delta observations before the trigger can fire (D7)
WARMUP_MONTHS = 24  # panel months before the backtest starts (D7)


# ============================================================
# MODE REGISTRY
# ============================================================
MSCI_CONDREBAL_MODE_REGISTRY = {
    "msci_condrebal": {
        "label": "MSCI momentum (6m+12m, May/Nov) + Appendix III "
        "volatility-triggered adhoc rebalances (6m-only scores)",
        "citation": "MSCI Inc. (2025), MSCI Momentum Indexes Methodology, "
        "Sections 2-3 and Appendix III (Conditional "
        "Rebalancing).",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0
        "use_adhoc": True,
    },
    "msci_plain": {
        "label": "ABLATION: MSCI momentum scheduled-only baseline (May/November, 6m+12m scores, no adhoc trigger)",
        "citation": "Ablation mode: isolates the Appendix III adhoc trigger's marginal effect vs msci_condrebal.",
        "tickers": {"cash": None},
        "use_adhoc": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MsciCondRebalAlgo": ["msci_condrebal", "msci_plain"]}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    tq = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
    spy = tq["SPY"]["Close"].sort_index()
    _panel_cache["panels"] = (px, spy)
    return _panel_cache["panels"]


def _monthly_closes(px_daily):
    months = _month_ends(px_daily)
    px_m = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
    px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(months.to_period("M"))
    px_m.index = months
    return px_m


def _zscore_winsorized(df):
    """Cross-sectional z-scores, winsorized at +/-WINZ (methodology)."""
    mu = df.mean(axis=1)
    sd = df.std(axis=1).replace(0.0, np.nan)
    z = df.sub(mu, axis=0).div(sd, axis=0)
    return z.clip(-WINZ, WINZ)


# ============================================================
# STRATEGY
# ============================================================
class MsciCondRebalAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MsciCondRebalAlgo":
        key = mode.lower()
        if key not in MSCI_CONDREBAL_MODE_REGISTRY:
            raise ValueError(f"Unknown MSCI condrebal mode: {mode}")
        cfg = MSCI_CONDREBAL_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return MsciCondRebalAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="msci_condrebal", tickers=None, use_adhoc=True, index="sp500", **kwargs):
        # Longest lookback: 12m momentum + 1m skip; the 24m data-driven
        # start (D7) is stricter and applied in compute_valid_start_date.
        super().__init__(min_history_months=18, **kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.use_adhoc = bool(use_adhoc)
        self.index = index
        self.investable = []
        self._diag = {}  # month -> dict (rebalance type, delta, threshold, ...)

    # --------------------------------------------------------
    def _scheduled_weights(self, m, px_m, m6, m12):
        """May/November review: 0.5*z6 + 0.5*z12, top 30%, score-weighted.

        PIT-first z-scores (fixed Nov 2026): standardize each momentum
        value over PIT members only, matching the adhoc path. The old
        code standardized over the FULL panel (all ever-members,
        including stocks not in the index at m and delisted names)
        and PIT-filtered afterwards, so non-members' momentum
        polluted the standardization mean/sd. Effect: -0.11pp
        (condrebal) / -0.18pp (plain) CAGR, -0.3pp MaxDD.
        """
        pit = set(members_on(self.index, m.date()))
        v6 = m6.loc[m].dropna()
        v12 = m12.loc[m].dropna()
        cand6 = [c for c in v6.index if c in pit]
        cand12 = [c for c in v12.index if c in pit]
        if not cand6 or not cand12:
            return None
        z6 = _zscore_winsorized(v6.loc[cand6].to_frame().T).iloc[0]
        z12 = _zscore_winsorized(v12.loc[cand12].to_frame().T).iloc[0]
        score = (0.5 * z6 + 0.5 * z12).dropna()
        if score.empty:
            return None
        return self._select(score)

    def _adhoc_weights(self, m, px):
        """Appendix III adhoc date: 6-month-ONLY momentum scores at T-9."""
        t9_target = m - pd.Timedelta(days=9)
        t9 = px.index[px.index <= t9_target].max()
        if pd.isna(t9):
            return None
        pos = px.index.get_loc(t9)
        need = (SKIP_M + MOM6_M) * TD_PER_M  # 147 trading days
        if pos < need:
            return None
        p_now = px.iloc[pos - SKIP_M * TD_PER_M]
        p_old = px.iloc[pos - need]
        v6 = p_now / p_old - 1.0
        pit = set(members_on(self.index, t9.date()))
        v6 = v6.dropna()
        cand = [c for c in v6.index if c in pit]
        if not cand:
            return None
        z6 = _zscore_winsorized(v6.loc[cand].to_frame().T).iloc[0]
        w = self._select(z6)
        return w, t9

    @staticmethod
    def _select(score):
        """Top SELECT_FRAC by score; weights proportional to max(score, 0)."""
        s = score.sort_values(ascending=False)
        n = max(1, int(round(SELECT_FRAC * len(s))))
        picks = s.head(n)
        w = picks.clip(lower=0.0)
        if w.sum() <= 0:
            w = pd.Series(1.0 / len(picks), index=picks.index)
        else:
            w = w / w.sum()
        return w

    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily):
        px, spy = _load_panels()
        months = _month_ends(px)
        px_m = _monthly_closes(px)

        # --- momentum values: most recent month excluded (methodology) ---
        # z-scores are computed per review over PIT members only (see
        # _scheduled_weights); m6/m12 are kept raw here (no full-panel
        # standardization -- the old code standardized over all
        # ever-members, fixed Nov 2026).
        m6 = px_m.shift(SKIP_M) / px_m.shift(SKIP_M + MOM6_M) - 1.0
        m12 = px_m.shift(SKIP_M) / px_m.shift(SKIP_M + MOM12_M) - 1.0

        # --- Appendix III trigger series: parent (SPY) vol, monthly ---
        spy_ret = spy.pct_change()
        vol63 = spy_ret.rolling(VOL_WINDOW, min_periods=VOL_WINDOW).std() * np.sqrt(250)
        V = pd.Series({m: vol63.loc[:m].iloc[-1] for m in months})
        delta = {}
        for i in range(2, len(months)):
            vt, vt1 = V.iloc[i - 1], V.iloc[i - 2]
            if pd.notna(vt) and pd.notna(vt1) and vt1 > 0:
                delta[months[i]] = vt / vt1 - 1.0
        delta = pd.Series(delta).sort_index()

        tickers = list(px.columns)
        self.investable = tickers
        # NaN (not 0.0) on non-rebalance months: run_daily_direct ffill's
        # the last rebalance's weights forward, so a 0.0 row would wrongly
        # zero the book at every non-rebalance month-end.
        B = pd.DataFrame(np.nan, index=months, columns=tickers)
        self._diag = {}

        for i, m in enumerate(months):
            rtype, w, t9 = None, None, None
            trig_delta, trig_thr = np.nan, np.nan
            if m.month in SCHED_MONTHS:
                rtype = "scheduled"
                w = self._scheduled_weights(m, px_m, m6, m12)
            elif self.use_adhoc and m in delta.index:
                hist = delta.loc[: months[i - 1]].dropna()
                if len(hist) >= MIN_DELTA_HIST:
                    thr = hist.quantile(TRIG_PCTL)
                    trig_delta, trig_thr = delta[m], thr
                    if delta[m] > thr:
                        rtype = "adhoc"
                        out = self._adhoc_weights(m, px)
                        if out is not None:
                            w, t9 = out
            if rtype is not None and w is not None and len(w):
                # Full row: weights for picks, 0.0 elsewhere (a partial row
                # would let ffill stack the prior portfolio underneath).
                row = pd.Series(0.0, index=tickers)
                row[w.index] = w.values
                B.loc[m] = row.values
                self._diag[m] = {
                    "type": rtype,
                    "delta": float(trig_delta),
                    "threshold": float(trig_thr),
                    "t9": (t9.date().isoformat() if t9 is not None else m.date().isoformat()),
                    "n_names": int(len(w)),
                }
        return B

    def compute_valid_start_date(self, prices_daily):
        px, _ = _load_panels()
        months = _month_ends(px)
        # First month with valid 12m momentum values: 13 monthly closes.
        first_score = months[SKIP_M + MOM12_M]
        floor = months[min(WARMUP_MONTHS, len(months) - 1)]
        earliest = max(first_score, floor)
        for m in months:
            if m >= earliest and m.month in SCHED_MONTHS:
                start_m = m
                break
        months_d = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index
        return max(start_m, months_d[0])

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-sleeve strategy: load constituent panel internally
        px, _ = _load_panels()
        return self.run_daily_direct(px)

    def required_tickers(self):
        # Self-contained S&P 500 PIT panel strategy: ignores the runner's
        # price frame. Return a benign ticker so the runner's non-empty
        # panel gate passes (the frame itself is unused).
        return ["SPY"]


def _spy_benchmark(px):
    _, spy = _load_panels()
    eq = spy / spy.iloc[0]
    return eq


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("MSCI MOMENTUM + APPENDIX III CONDITIONAL REBALANCING")
    print("Methodology: MSCI Inc. (2025), Sections 2-3 + Appendix III.")
    print("No published backtest figure in the methodology doc: validation")
    print("is internal (condrebal vs plain ablation, both vs SPY).")
    print("=" * 72)
    spy_eq = _spy_benchmark(None)
    for mode in MSCI_CONDREBAL_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = MsciCondRebalAlgo.from_registry(mode)
        res = algo.run(None)
        # Convention A: signal at t applies from t+1. res.equity uses
        # same-day B (1-day lookahead in the smoke-test printout), so
        # recompute shift-based here.
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        stats = compute_stats(eq)
        diag = algo._diag
        n_adhoc = sum(1 for d in diag.values() if d["type"] == "adhoc")
        n_sched = sum(1 for d in diag.values() if d["type"] == "scheduled")
        avg_names = np.mean([d["n_names"] for d in diag.values()]) if diag else float("nan")
        s_stats = compute_stats(spy_eq.loc[eq.index[0] : eq.index[-1]].dropna())
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}",
            flush=True,
        )
        print(f"  rebalances: {n_sched} scheduled + {n_adhoc} adhoc  avg names {avg_names:.0f}", flush=True)
        print(
            f"  SPY same window: CAGR {s_stats['CAGR']:.2%}  "
            f"Sharpe {s_stats['Sharpe']:.2f}  MaxDD {s_stats['MaxDD']:.2%}",
            flush=True,
        )
        if n_adhoc:
            trig = [
                (m.date().isoformat(), d["delta"], d["threshold"])
                for m, d in sorted(diag.items())
                if d["type"] == "adhoc"
            ]
            print("  adhoc trigger months (m, delta, 95th-pct thr):", flush=True)
            for t in trig:
                print(f"    {t[0]}  delta {t[1]:+.2%}  thr {t[2]:+.2%}", flush=True)
    print("\nTest = adhoc trigger's marginal effect (condrebal vs plain) and level vs SPY buy-and-hold.")


if __name__ == "__main__":
    main()
