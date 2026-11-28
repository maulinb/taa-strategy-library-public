#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — 13612 component-scaling experiment, follow-up to strategy_adapmom.py (Oct 10, 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Equal-weight 13612 score (r1+r3+r6+r12)/4 on SPY; score>0 → 100% SPY else 100% BIL; quarterly signal clock.
  - Our deviations: Quarterly clock inherited from strategy_adapmom.py 13612 modes; Keller 13612 convention (no month skip).
  - Validation: Ours 9.13%/0.61/-33.72% (2011-07-01→2026-10-09) and 8.73%/0.61/-33.72% (2008-07-02→2026-10-09). Byte-identical to adapmom_13612_fixed (consistency check).

MOMENTUM-SCORE SCALING — 1m/3m/6m/12m component scaling variants
------------------------------------------------------------------
ORIGINAL RESEARCH (no paper). Follow-up to the adaptive-momentum
experiment (strategy_adapmom.py): earlier, adaptive 13612 WEIGHTING
(adapmom_13612_adaptive) HURT (-0.73pp CAGR vs fixed equal-weight).
The user now asks whether different SCALINGS of the 1m/3m/6m/12m
momentum components beat equal-weighting.

BASE SPECIFICATION (all modes):
  - Composite score from r1, r3, r6, r12 trailing SPY returns at
    month-end (Keller 13612 convention: NO month skip, matches haa3).
  - Quarterly signal clock (same as strategy_adapmom.py's 13612 modes:
    signal evaluated monthly, kept at Mar/Jun/Sep/Dec quarter-ends,
    carried forward between). This makes scale_equal a byte-for-byte
    reproduction of adapmom_13612_fixed — an internal consistency check.
  - Binary SPY/BIL: score > 0 -> 100% SPY, else 100% BIL.
  - No weights emitted before all four legs are valid.

MODES:
  scale_equal:         (r1 + r3 + r6 + r12) / 4 — baseline.
  scale_recent:        recency-tilted 0.4/0.3/0.2/0.1.
  scale_distant:       distant-tilted 0.1/0.2/0.3/0.4.
  scale_voladj:        each leg divided by its own trailing-12m realized
                       vol (std of the leg's monthly series), then
                       equal-weighted. Intuition: +10% in a calm 1m window
                       means more than +10% in a wild one.
  scale_zscore:        each leg z-scored against its trailing-36m
                       history, then equal-weighted.
  scale_perf_adaptive: weights proportional to each horizon's
                       trailing-12m Sharpe (momentum-of-momentum);
                       floored at 0, normalized to sum 1; falls back to
                       equal weight when all Sharpes <= 0.
  scale_hurdle:        equal-weighted score, but require score > 5% to go
                       long (tests whether the HURDLE, not the scaling,
                       did the work in adapmom_vol).

APPROXIMATIONS / OUR-SPEC LABELS:
  [S1] All thresholds OUR SPEC: 5% hurdle on the score (scale_hurdle),
       12m vol window (scale_voladj), 36m z-score window (scale_zscore),
       12m Sharpe window (scale_perf_adaptive).
  [S2] Quarterly signal clock (inherited from adapmom 13612 modes).
  [S3] Vol/zscore/Sharpe windows use trailing data only (no lookahead);
       pre-history rows emit zero weights (no flat warmup).
  [S4] scale_hurdle applies the 5% threshold to the raw equal-weight
       score (return units), not annualized per-leg.

NO-LOOKAHEAD:
  - Every component uses month-end data known at d; weights apply to
    the following period (shift(1)) in daily execution.
  - rolling windows are trailing (default pandas), min_periods = full
    window (no partial-window estimates).

DATA:
  - SPY, BIL from the shared price frame (runner) or yfinance.

ALGORITHM INTUITION:
  Original-research experiment: does scaling the 1m/3m/6m/12m momentum components differently beat equal-weighting? Composite 13612 score on SPY -> 100% SPY if > 0 else BIL, on a quarterly signal clock. Variants: recency-tilted, distant-tilted, vol-adjusted, z-scored, performance-adaptive (momentum-of-momentum), and a 5% score hurdle.

WHEN IT WORKS:
  Trending markets where the 13612 composite stays positive — all scaling variants ride the same SPY/BIL binary, so the experiment is about which scaling captures the trend cleanest.

WHEN IT DOESN'T:
  Choppy markets where the composite flips sign — every scaling whipsaws together; no weighting scheme fixes a mistimed binary signal.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Quarterly clock inherited from strategy_adapmom.py 13612 modes; Keller 13612 convention (no month skip). Replication status: n/a. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2022: -18.6%, matching buy-hold (adapmom_vol)
    Cause: grinding bear
    Mechanism: The same slowness that dodged 2020's whipsaw was late to exit the slow bleed. Vol stayed in 'normal' regime for much of the decline — the signal never got the volatility spike it needed to slow down and exit. Slow signals trade whipsaw protection for bear-market lag.
    Recovery: Tracked the market down and back up; no permanent impairment.
    Lesson: Vol-adaptive lookback protects against whipsaws, not grinds. In a slow bear with contained volatility, expect full participation. Consider pairing with a valuation or trend overlay for bleed protection.
    [observed in validation (adapmom_vol 2022)]
  - Episode: 2020: +17.2% — the showcase (adapmom_vol)
    Cause: V-shaped recovery (handled correctly)
    Mechanism: Vol spiked in March → signal slowed to 12m → crash was a blip in the long window → stayed long → captured the rebound. This is the regime the adaptation was built for.
    Recovery: N/A — profited.
    Lesson: Keep ON through volatility spikes — the adaptation's edge is exactly in fast-crash/fast-recovery episodes. This is when fixed lookbacks fail and adaptive wins.
    [observed in validation (adapmom_vol 2020)]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — the single place to update tickers for
# MomentumScaling. All modes share this mapping; each registry entry
# references it via "tickers". Algo logic reads tickers from
# self.config["tickers"], never from literals. Role names are momscale-specific.
_TICKERS = {
    "equity": "SPY",  # US equity leg (momentum signal + long asset)
    "cash": "BIL",  # T-bill cash leg
}

# ============================================================
# MODE REGISTRY
# ============================================================
MOMSCALE_MODE_REGISTRY = {
    "scale_equal": {
        "tickers": _TICKERS,
        "label": "Equal-weight 13612 (r1+r3+r6+r12)/4 — baseline",
        "citation": "Keller HAA 13612U convention (strategy_haa3.py); original scaling experiment.",
    },
    "scale_recent": {
        "tickers": _TICKERS,
        "label": "Recency-tilted 13612 [0.4, 0.3, 0.2, 0.1]",
        "citation": "Original research — scaling weights ours.",
    },
    "scale_distant": {
        "tickers": _TICKERS,
        "label": "Distant-tilted 13612 [0.1, 0.2, 0.3, 0.4]",
        "citation": "Original research — scaling weights ours.",
    },
    "scale_voladj": {
        "tickers": _TICKERS,
        "label": "Each leg / own trailing-12m vol, equal-weighted",
        "citation": "Original research — risk-adjusted momentum, ours.",
    },
    "scale_zscore": {
        "tickers": _TICKERS,
        "label": "Each leg z-scored vs trailing-36m, equal-weighted",
        "citation": "Original research — normalization window ours.",
    },
    "scale_perf_adaptive": {
        "tickers": _TICKERS,
        "label": "Weights ∝ trailing-12m leg Sharpe (momentum-of-momentum)",
        "citation": "Original research — adaptive weighting ours.",
    },
    "scale_hurdle": {
        "tickers": _TICKERS,
        "label": "Equal-weight 13612, require score > 5% to go long",
        "citation": "Original research — hurdle test, ours.",
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = MOMSCALE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "MomentumScaling": [
        "scale_equal",
        "scale_recent",
        "scale_distant",
        "scale_voladj",
        "scale_zscore",
        "scale_perf_adaptive",
        "scale_hurdle",
    ],
}

# OUR-SPEC windows [S1]
VOL_WINDOW_M = 12  # trailing months for leg realized vol (scale_voladj)
ZSCORE_WINDOW_M = 36  # trailing months for leg z-score (scale_zscore)
SHARPE_WINDOW_M = 12  # trailing months for leg Sharpe (scale_perf_adaptive)
SCORE_HURDLE = 0.05  # scale_hurdle: score must exceed +5% to go long


# ============================================================
# STRATEGY
# ============================================================
class MomentumScaling(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MomentumScaling":
        key = mode.lower()
        if key not in MOMSCALE_MODE_REGISTRY:
            raise ValueError(f"Unknown momscale mode: {mode}")
        cfg = MOMSCALE_MODE_REGISTRY[key].copy()
        return MomentumScaling(mode=key, config=cfg, **kwargs)

    # Per-mode warmup (months): r12 leg needs 12m prices; voladj/perf need
    # +12m of leg history; zscore needs +36m of leg history. [S3]
    MODE_WARMUP = {
        "scale_equal": 14,
        "scale_recent": 14,
        "scale_distant": 14,
        "scale_hurdle": 14,
        "scale_voladj": 26,
        "scale_perf_adaptive": 26,
        "scale_zscore": 50,
    }

    def __init__(self, mode="scale_equal", config=None, **kwargs):
        super().__init__(min_history_months=self.MODE_WARMUP[mode], **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.funds = [self.equity, self.cash]
        self.investable = list(self.funds)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = self.MODE_WARMUP[self.mode]  # per-mode warmup [S3]
        valid = []
        for a in self.funds:
            s = prices_m[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a}: only {len(s)} months, need {need}")
            valid.append(s.index[need - 1])
        return max(valid)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily
        prices_m = px[self.funds].groupby(px.index.to_period("M")).tail(1)
        spy_m = prices_m[self.equity].astype(float)

        # --- 13612 legs (Keller convention: no skip) ---
        r1 = spy_m.pct_change(1)
        r3 = spy_m.pct_change(3)
        r6 = spy_m.pct_change(6)
        r12 = spy_m.pct_change(12)
        legs = pd.DataFrame({"r1": r1, "r3": r3, "r6": r6, "r12": r12})
        legs_valid = legs.notna().all(axis=1)

        mode = self.mode
        score_m = pd.Series(np.nan, index=prices_m.index, dtype=float)

        if mode == "scale_equal":
            score_m = legs.mean(axis=1)

        elif mode == "scale_recent":
            w = np.array([0.4, 0.3, 0.2, 0.1])
            score_m = (legs * w).sum(axis=1)

        elif mode == "scale_distant":
            w = np.array([0.1, 0.2, 0.3, 0.4])
            score_m = (legs * w).sum(axis=1)

        elif mode == "scale_voladj":
            # Each leg / its own trailing-12m realized vol [S1].
            vols = legs.rolling(VOL_WINDOW_M, min_periods=VOL_WINDOW_M).std()
            scaled = legs / vols.replace(0.0, np.nan)
            score_m = scaled.mean(axis=1)

        elif mode == "scale_zscore":
            # Each leg z-scored vs trailing-36m history [S1].
            mu = legs.rolling(ZSCORE_WINDOW_M, min_periods=ZSCORE_WINDOW_M).mean()
            sd = legs.rolling(ZSCORE_WINDOW_M, min_periods=ZSCORE_WINDOW_M).std()
            z = (legs - mu) / sd.replace(0.0, np.nan)
            score_m = z.mean(axis=1)

        elif mode == "scale_perf_adaptive":
            # Momentum-of-momentum: weight ∝ trailing-12m leg Sharpe.
            mu = legs.rolling(SHARPE_WINDOW_M, min_periods=SHARPE_WINDOW_M).mean()
            sd = legs.rolling(SHARPE_WINDOW_M, min_periods=SHARPE_WINDOW_M).std()
            sharpe = mu / sd.replace(0.0, np.nan)
            wpos = sharpe.clip(lower=0.0)
            wsum = wpos.sum(axis=1)
            # Fall back to equal weight when all Sharpes <= 0 [S1].
            wsum_safe = wsum.replace(0.0, np.nan)
            w = wpos.div(wsum_safe, axis=0)
            w = w.fillna(0.25)  # rows where wsum was 0 -> equal weight
            score_m = (legs * w.values).sum(axis=1)

        elif mode == "scale_hurdle":
            # Equal-weight score, but require > 5% to go long [S1, S4].
            eq = legs.mean(axis=1)
            score_m = eq.where(legs_valid)

        else:
            raise ValueError(f"Unknown momscale mode: {mode}")

        # --- quarterly signal clock [S2] ---
        is_qend = prices_m.index.month % 3 == 0

        def quarterly(sig_monthly: pd.Series) -> pd.Series:
            q = sig_monthly.where(is_qend)
            return q.ffill()

        if mode == "scale_hurdle":
            base = (score_m > SCORE_HURDLE).astype(float)
        else:
            base = (score_m > 0).astype(float)
        sig_m = quarterly(base.where(score_m.notna() & legs_valid))

        # --- assemble weights (no pre-history emission) ---
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        has_sig = sig_m.notna()
        B.loc[has_sig, self.equity] = sig_m[has_sig]
        B.loc[has_sig, self.cash] = 1.0 - sig_m[has_sig]

        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"MomentumScaling weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily MomentumScaling weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation: 7 scaling modes vs adapmom_vol vs buy-hold
# ============================================================
def _run_monthly_to_daily(algo, prices, investable):
    """Run algo -> monthly weights -> daily execution. Returns (B_d, X_d)."""
    res = algo.run(prices)
    B_m = res.B.fillna(0)
    first_sig = B_m[B_m.sum(axis=1) > 1e-12].index[0]
    first_px = prices[investable].dropna().index[0]
    start = max(first_sig, first_px)
    px = prices[investable].loc[start:].sort_index()
    X_d = px.pct_change().add(1.0).fillna(1.0)
    combined = B_m.index.union(px.index).sort_values()
    B_d = B_m.reindex(combined).ffill().shift(1).reindex(px.index).fillna(0.0).reindex(columns=investable)
    X_d = X_d.reindex(B_d.index)
    return B_d, X_d


def _equity_and_stats(B_d, X_d, start, equity_ticker):
    """Equity curve from `start`, stats + trades/yr on that window."""
    from utils_plotting import compute_stats

    B = B_d.loc[start:]
    X = X_d.loc[start:]
    raw = (B * (X - 1)).sum(axis=1, min_count=1)
    rets = raw.dropna()
    eq = (1 + rets).cumprod()
    eq = eq / eq.iloc[0]
    s = compute_stats(eq)
    pos = (B[equity_ticker] > 0.5).astype(int)
    flips = int(pos.diff().abs().sum() / 2)
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    return s, flips / yrs, eq


def main():
    import sys
    import warnings

    warnings.filterwarnings("ignore")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats as cs

    print("Loading prices (SPY, BIL)...")
    prices = load_prices_with_fallback(list(_TICKERS.values()))
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    investable = list(_TICKERS.values())
    equity_ticker = _TICKERS["equity"]

    # --- run all momscale modes; common window = latest first-active date
    # (BIL starts 2007-05, zscore needs 50m warmup -> common start ~2011-07;
    # 2008-07 is unreachable for the deep-history modes on real BIL data) ---
    runs = {}
    print("\n=== MomentumScaling modes ===")
    for mode in MOMSCALE_MODE_REGISTRY:
        algo = MomentumScaling.from_registry(mode)
        print(f">>> Running: {mode}")
        try:
            B_d, X_d = _run_monthly_to_daily(algo, prices, investable)
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            continue
        runs[mode] = (B_d, X_d)

    # --- adapmom_vol + adapmom_13612_fixed for direct comparison ---
    try:
        from strategy_adapmom import AdaptiveMomentum

        for m in ("adapmom_vol", "adapmom_13612_fixed"):
            algo = AdaptiveMomentum.from_registry(m)
            print(f">>> Running: {m}")
            B_d, X_d = _run_monthly_to_daily(algo, prices, investable)
            runs[m] = (B_d, X_d)
    except Exception as e:
        print(f"  FAIL: {type(e).__name__}: {e}")

    def first_active(name):
        B_d = runs[name][0]
        act = B_d[B_d.sum(axis=1) > 1e-12]
        return act.index[0]

    # --- Panel A: common window across ALL modes (zscore needs 50m) ---
    wstart_all = max(first_active(n) for n in runs)
    end = runs["scale_equal"][0].index[-1]
    print(f"\n>>> PANEL A — common window (all modes): {wstart_all.date()} -> {end.date()}")

    all_eq = {}
    for name in runs:
        s, tpy, eq = _equity_and_stats(*runs[name], wstart_all, equity_ticker)
        all_eq[name] = (s, tpy, eq)
        print(f"  {name:24s} CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%} trades/yr={tpy:.1f}")

    # --- Panel B: long window (2008-07) for the 14m-warmup modes +
    # adapmom_vol — includes the GFC, which Panel A misses ---
    simple = ["scale_equal", "scale_recent", "scale_distant", "scale_hurdle", "adapmom_vol", "adapmom_13612_fixed"]
    simple = [n for n in simple if n in runs]
    wstart_long = max(first_active(n) for n in simple)
    print(f"\n>>> PANEL B — long window (14m-warmup modes): {wstart_long.date()} -> {end.date()}")
    long_eq = {}
    for name in simple:
        s, tpy, eq = _equity_and_stats(*runs[name], wstart_long, equity_ticker)
        long_eq[name] = (s, tpy, eq)
        print(f"  {name:24s} CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%} trades/yr={tpy:.1f}")

    # --- SPY buy-hold on both windows ---
    print("\n=== SPY buy-hold ===")
    bh_eq = {}
    for tag, ws in (("Panel A window", wstart_all), ("Panel B window", wstart_long)):
        px = prices[investable].loc[ws:].sort_index()
        bh = px[equity_ticker] / px[equity_ticker].iloc[0]
        bhs = cs(bh)
        bh_eq[tag] = (bhs, bh)
        print(f"  {tag:16s} CAGR={bhs['CAGR']:.2%} Sharpe={bhs['Sharpe']:.2f} MaxDD={bhs['MaxDD']:.2%}")
    all_eq["SPY buy-hold"] = (bh_eq["Panel A window"][0], 0.0, bh_eq["Panel A window"][1])

    # --- consistency check: scale_equal vs adapmom_13612_fixed ---
    print("\n=== Consistency check: scale_equal vs adapmom_13612_fixed ===")
    if "adapmom_13612_fixed" in all_eq and "scale_equal" in all_eq:
        s_a = all_eq["adapmom_13612_fixed"][0]
        s_e = all_eq["scale_equal"][0]
        print(f"  adapmom_13612_fixed: CAGR={s_a['CAGR']:.4%} Sharpe={s_a['Sharpe']:.4f}")
        print(f"  scale_equal:         CAGR={s_e['CAGR']:.4%} Sharpe={s_e['Sharpe']:.4f}")
        if abs(s_a['CAGR'] - s_e['CAGR']) < 1e-6:
            print("  MATCH — scaling harness reproduces the 13612 baseline exactly.")
        else:
            print("  MISMATCH — investigate before trusting scaling comparisons!")

    # --- crisis-year table on the LONG window (includes 2008) ---
    print("\n>>> Calendar-year returns in crisis years (long window)")
    years = [y for y in (2008, 2020, 2022) if wstart_long.year <= y <= end.year]
    crisis_rows = dict(long_eq)
    crisis_rows["SPY buy-hold"] = (bh_eq["Panel B window"][0], 0.0, bh_eq["Panel B window"][1])
    if years:
        print(f"  {'mode':24s}" + "".join(f"{y:>10d}" for y in years))
        for name, (s, tpy, eq) in crisis_rows.items():  # noqa: B007, B007 -- loop var name reused elsewhere in scope; rename not provably neutral
            row = f"  {name:24s}"
            for y in years:
                try:
                    sub = eq[str(y)]
                    r = sub.iloc[-1] / sub.iloc[0] - 1 if len(sub) else float("nan")
                except KeyError:
                    r = float("nan")
                row += f"{r:>10.1%}" if pd.notna(r) else f"{'n/a':>10s}"
            print(row)
    else:
        print("  (no crisis years inside the long window)")

    # --- summary: both panels ---
    print(
        "\n>>> SUMMARY PANEL A — all modes, common window "
        f"{wstart_all.date()}->{end.date()} (CAGR / Sharpe / MaxDD / trades-yr)"
    )
    for name, (s, tpy, eq) in all_eq.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        tpy_s = "--" if name == "SPY buy-hold" else f"{tpy:.1f}"
        print(f"  {name:24s} {s['CAGR']:>7.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:>7.2%} / {tpy_s}")
    print(f"\n>>> SUMMARY PANEL B — 14m-warmup modes, long window {wstart_long.date()}->{end.date()}")
    for name, (s, tpy, eq) in long_eq.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        print(f"  {name:24s} {s['CAGR']:>7.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:>7.2%} / {tpy:.1f}")
    bhs_b = bh_eq["Panel B window"][0]
    print(f"  {'SPY buy-hold':24s} {bhs_b['CAGR']:>7.2%} / {bhs_b['Sharpe']:.2f} / {bhs_b['MaxDD']:>7.2%} / --")


if __name__ == "__main__":
    main()
